from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import normalize_skylos_findings
from groundtruth.significance import _per_repo_precision
from labeling.make_packet import build_packet
from labeling.score_precision import score

_SPEC = importlib.util.spec_from_file_location("site_build", ROOT / "site" / "build.py")
assert _SPEC is not None and _SPEC.loader is not None
site_build = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(site_build)


class SiteBuildTest(unittest.TestCase):
    def test_listed_scoring_uses_each_tools_own_listing_status(self) -> None:
        overview = site_build.overview
        with tempfile.TemporaryDirectory() as tmp:
            bench = Path(tmp)
            security = bench / "security"
            (security / "merged").mkdir(parents=True)
            claims = [
                {"line": 1, "listing": {"listed": False}},
                {"line": 2, "listing": {"listed": False}},
                {"line": 2, "listing": {"listed": True}},
                {"line": 3, "rule_id": "SKY-D292"},
                {"line": 4},
            ]
            payload = {"danger": [{"file": "app.py", "rule_id": "SKY-D215", "cwe": "CWE-22", **row}
                                  for row in claims]}
            findings = [finding.to_dict() for finding in normalize_skylos_findings(payload, bench)]
            self.assertEqual([finding.get("listed") for finding in findings], [False, False, None, None, None])
            case = {"case_id": "example", "track": "unseen_repo_cohort", "repo": "owner/example",
                    "commit_sha": "a" * 40, "language": "python"}
            runs = {"skylos": {"status": "ok", "findings": findings}, "semgrep": {"status": "ok", "findings": [
                {"file": "app.py", "line": line, "rule_id": "path-check", "cwes": ["CWE-22"]} for line in (1, 2)
            ]}}
            packet, key, _ = build_packet({"case_results": [{**case, "checkout_status": "ok", "security_runs": runs}]},
                                          {"repo_cases": [case]}, seed="example", per_tool=20)
            self.assertEqual(len(packet), 4)
            self.assertTrue(all("listing" not in row and "flagged_by" not in row for row in packet))
            shared_id = next(row["item_id"] for row in packet if row["line"] == 2)
            semgrep_stratum = "security/python/semgrep"
            key["items"][shared_id]["sampled_in"].remove(semgrep_stratum)
            next(row for row in key["strata"] if row["stratum"] == semgrep_stratum)["item_ids"].remove(shared_id)
            verdicts = {1: "false_positive", 2: "true_positive", 3: "true_positive", 4: "false_positive"}
            final = {row["item_id"]: {"item_id": row["item_id"], "label": verdicts[row["line"]],
                                      "provenance": "unanimous_ai"} for row in packet}
            (security / "packet.jsonl").write_text("\n".join(map(json.dumps, packet)))
            (security / "key.json").write_text(json.dumps(key))
            (security / "merged" / "final_labels.jsonl").write_text("\n".join(map(json.dumps, final.values())))

            for policy, expected_true in [("listed findings only", 2), ("listed findings only without action-tag findings", 1)]:
                with self.subTest(policy=policy):
                    plan = {"scoring": {"security": policy}}
                    (bench / "plan.json").write_text(json.dumps(plan))
                    counts = overview.round_security_counts(bench)
                    expected = {"skylos": {"real": expected_true, "false": 1}, "semgrep": {"real": 0, "false": 1}}
                    self.assertEqual(counts, expected)
                    self.assertEqual(overview.round_tool_counts(bench), counts)
                    self.assertEqual(overview.round_repo_counts(bench), {case["repo"]: counts})
                    self.assertEqual(overview.round_security_split(bench, (".py",)),
                                     {(tool, "code"): value for tool, value in counts.items()})
                    report = score(key, final, {}, {}, plan=plan)
                    views = {row["scanner"]: row["views"]["with_adjudication"] for row in report["strata"]}
                    self.assertEqual([(views[tool]["tp"], views[tool]["fp"]) for tool in expected],
                                     [(expected_true, 1), (0, 1)])
                    self.assertEqual(_per_repo_precision(key, {i: row["label"] for i, row in final.items()},
                                                         {i: case["repo"] for i in final}, scope=report["security_scope"]),
                                     {tool: {case["repo"]: [expected_true, expected_true + 1] if tool == "skylos" else [0, 1]}
                                      for tool in expected})

    def test_current_status_renders_rounds_1_and_2_cleanly(self) -> None:
        html = site_build.render()
        self.assertIn("Skylos vs other static analysis tools", html)
        self.assertIn("Skylos 5.11.0", html)
        self.assertIn("Ruff 0.17.6 (F401)", html)
        self.assertIn("Semgrep 1.188.0 (p/default)", html)
        self.assertIn("CodeQL 2.27.6", html)
        self.assertIn('id="round-2"', html)
        self.assertIn('id="round-1"', html)

    def test_security_under_review_keeps_the_published_numbers(self) -> None:
        status = json.loads((ROOT / "site" / "status.json").read_text())
        round_3 = next(rnd for rnd in status["additional_rounds"] if rnd["name"] == "py-2026-12-r3")
        self.assertTrue(round_3["security_under_review"])
        benches = [("Round 3", ROOT / "groundtruth" / round_3["name"], round_3)]
        plan = json.loads((benches[0][1] / "plan.json").read_text())
        self.assertIn("Under review", site_build._claims(plan, benches[0][1], security_under_review=True))
        self.assertNotIn("Under review", site_build._claims(plan, benches[0][1]))
        html = site_build.render()
        self.assertIn(round_3["security_caution"], html)
        self.assertIn("2/127", html)
        self.assertIn("6/147", html)

    def test_totals_add_up_the_published_language_scores(self) -> None:
        status = json.loads((ROOT / "site" / "status.json").read_text())
        newer = {"py-2026-12-r6", "ts-2026-12-r4", "go-2026-12-r4", "rs-2026-12-r4"}
        for key in ("additional_rounds", "other_languages"):
            status[key] = [rnd for rnd in status[key] if rnd["name"] not in newer]
        version, languages = site_build._languages(status)
        self.assertEqual(version, "5.12.1")
        self.assertEqual([(lang.label, lang.repos) for lang in languages],
                         [("Python", 8), ("TypeScript", 6), ("Go", 6), ("Rust", 6)])
        overview = site_build.overview
        self.assertEqual(dict(overview._skylos_dead(languages)), {"right": 82, "wrong": 27, "missed": 6})
        self.assertEqual(dict(overview._security_total(languages, "skylos")), {"real": 30, "false": 198})
        items = list(overview._skylos_items(languages))
        self.assertEqual((sum(real for *_, real, _ in items), len(items)), (30, 228))
        self.assertEqual(len(list(overview._skylos_items(languages, include_open=True))), 299)
        for lang in languages:
            for tool in ("skylos", "semgrep"):
                split = [lang.security_where.get((tool, where), overview.Counter()) for where, _ in overview.WHERE]
                self.assertEqual(split[0] + split[1], lang.security.get(tool, overview.Counter()), (lang.label, tool))
        where = {lang.label: {k: (c["real"], c.total()) for k, c in lang.security_where.items() if k[0] == "skylos"} for lang in languages}
        self.assertEqual(where["Python"], {("skylos", "code"): (4, 17), ("skylos", "other"): (5, 119)})
        self.assertEqual(where["Rust"], {("skylos", "code"): (1, 8), ("skylos", "other"): (17, 32)})
        views = overview._action_totals(languages)["skylos"]
        self.assertEqual(views["without_action_tags"], overview._security_total(languages, "skylos"))
        self.assertEqual([(views[v]["real"], views[v].total()) for v in ("published", "action_tags_all_real")],
                         [(41, 239), (92, 290)])

    def test_the_combined_claim_is_shown_with_its_result(self) -> None:
        result = json.loads((ROOT / "groundtruth" / "COMBINED-2026-12-17-result.json").read_text())
        section = site_build._combined("COMBINED-2026-12-17")
        self.assertIn(f"{result['only_skylos_right']} vs {result['only_other_right']}", section)
        self.assertEqual(section.count('class="verdict yes"'), int(result["holds"]))
        self.assertEqual(section.count('class="verdict no"'), int(not result["holds"]))
        self.assertEqual(site_build._combined("COMBINED-that-was-never-run"), "")

    def test_every_tab_and_local_link_has_a_target(self) -> None:
        html = site_build.render()
        ids = re.findall(r'\bid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(re.findall(r'href="#([^"]+)"', html)) - set(ids), set())
        old_links = {"round-1", "round-2", "round-3", "ts-2026-12", "go-2026-12", "rs-2026-12", "grading", "grading-stats", "verify"}
        old_links |= {"typescript", "go", "rust", "python"}
        self.assertEqual(old_links - set(ids), set())

    def test_the_overview_shows_its_graphs_and_statistics_without_a_click(self) -> None:
        html = site_build.render()
        panel = html.split('id="overview"', 1)[1].split('<section role="tabpanel"', 1)[0]
        self.assertNotIn("<details", panel)
        for title in ("Security: how often is each tool right?", "Security: is the lead proven?", "Dead code: how much of it does each tool find?",
                      "Dead code: is the lead proven?", "95% interval", "p by repository"):
            self.assertIn(title, panel)
        status = json.loads((ROOT / "site" / "status.json").read_text())
        secured = site_build._languages(status, security=True)[1]
        for lang in secured:
            counted = {tool: site_build.overview.Counter(real=c["real"], false=c["false"]) for tool, c in site_build.newest_round._counts(lang).items()}
            self.assertEqual(counted, lang.security, lang.label)

    def test_all_rounds_total_is_the_sum_of_its_rounds_and_keeps_the_rival_ahead_visible(self) -> None:
        html = site_build.render()
        section = html.split('id="all-rounds"', 1)[1].split('<section role="tabpanel"', 1)[0]
        views = [v for v in site_build._round_views(json.loads((ROOT / "site" / "status.json").read_text()))
                 if site_build.overview.round_tool_counts(v.bench)]
        for tool in ("skylos", "semgrep"):
            rounds = [site_build.overview.round_tool_counts(v.bench, skip_tags=True).get(tool, {}) for v in views]
            real, false = (sum(c.get(key, 0) for c in rounds) for key in ("real", "false"))
            self.assertIn(f"{real} of {real + false}<", section, tool)

    def test_a_drawn_round_counts_its_repositories_before_the_tools_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bench = Path(tmp)
            self.assertEqual(site_build._repo_count(bench), 0)
            (bench / "manifest.json").write_text(json.dumps({"cases": [{}, {}, {}]}))
            self.assertEqual(site_build._repo_count(bench), 3)
            (bench / "run-manifest.json").write_text(json.dumps({"repo_cases": [{}, {}]}))
            self.assertEqual(site_build._repo_count(bench), 2)

    def test_round_3_addendum_and_version_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            for name in ("py-2026-12", "py-2026-12-r2"):
                (tmp_root / "groundtruth").mkdir(parents=True, exist_ok=True)
                (tmp_root / "groundtruth" / name).symlink_to(ROOT / "groundtruth" / name)
            r3 = tmp_root / "groundtruth" / "py-2026-12-r3"
            (r3 / "labeling").mkdir(parents=True)
            (r3 / "results").mkdir(parents=True)
            (r3 / "security").mkdir(parents=True)
            (r3 / "plan.json").write_text((ROOT / "groundtruth" / "py-2026-12-r3" / "plan.json").read_text())
            (r3 / "manifest.json").write_text((ROOT / "groundtruth" / "py-2026-12-r3" / "manifest.json").read_text())
            (r3 / "run-manifest.json").write_text((ROOT / "groundtruth" / "py-2026-12-r3" / "run-manifest.json").read_text())
            (r3 / "labeling" / "commitment.json").write_text(
                (ROOT / "groundtruth" / "py-2026-12-r3" / "labeling" / "commitment.json").read_text()
            )
            (r3 / "TOOLS-ADDENDUM.json").write_text(
                json.dumps(
                    {
                        "benchmark": "py-2026-12-r3",
                        "decided_before_any_tool_run": True,
                        "skylos": {
                            "version": "5.12.0",
                            "wheel_sha256": "a" * 64,
                            "tag_commit": "b" * 40,
                        },
                        "codeql": {
                            "version": "2.27.6",
                            "python_queries": "codeql/python-queries@1.9.2",
                            "bundle_sha256": "7240fa82b9ec43d0dc6d00a59f457e639b891f7ec5bc11409d77cf6506a6255f",
                        },
                        "note": "Switched to PyPI skylos 5.12.0 and added CodeQL 2.27.6 before any scanner ran.",
                    }
                )
            )
            status = json.loads((ROOT / "site" / "status.json").read_text())
            status.pop("other_languages", None)
            status["additional_rounds"] = [
                {
                    "number": 3,
                    "anchor": "round-3",
                    "name": "py-2026-12-r3",
                    "skylos_version": "5.12.0",
                    "summary": "Eight fresh Python repositories with two-vendor blind labels (Codex + Claude).",
                    "steps": [
                        {"name": "Plan fixed", "state": "done", "time": "2026-12-11T05:57:00Z", "release": "py-2026-12-r3-plan", "detail": "Plan committed."},
                        {"name": "Two-vendor AI labeling", "state": "in_progress", "detail": "Codex done, Claude resuming."},
                    ],
                }
            ]
            (tmp_root / "site").mkdir()
            (tmp_root / "site" / "status.json").write_text(json.dumps(status))

            with mock.patch.object(site_build, "ROOT", tmp_root), mock.patch.object(
                site_build, "ROUND_1", tmp_root / "groundtruth" / "py-2026-12"
            ):
                html_in_progress = site_build.render()
                self.assertIn('id="round-3"', html_in_progress)
                self.assertIn("Skylos 5.11.0 on 8 random GitHub repositories", html_in_progress)
                self.assertIn("Round 3 (Skylos 5.12.0) is in progress", html_in_progress)
                self.assertIn("nolangz/pixel2motion", html_in_progress)
                self.assertIn("2.27.6", html_in_progress)
                self.assertIn("aaaaaaaaaaaaaaa", html_in_progress)

                dead_names, sec_names = site_build._round_tool_names(r3)
                self.assertEqual(dead_names["skylos"], "Skylos 5.12.0")
                self.assertEqual(dead_names["ruff_dead"], "Ruff 0.17.7 (F401)")
                self.assertEqual(dead_names["pylint_dead"], "pylint 4.2.0 (W0611)")
                self.assertEqual(sec_names["codeql"], "CodeQL 2.27.6")
                self.assertEqual(sec_names["semgrep"], "Semgrep 1.189.0 (p/default)")

                # Now simulate Round 3 scored and verify headline flips to 5.12.0 without blending 5.11.0
                (r3 / "results" / "deadcode-score.json").write_text(
                    json.dumps(
                        {
                            "tools": ["skylos", "vulture", "ruff_dead"],
                            "runs": {"skylos": [{}] * 8, "vulture": [{}] * 8, "ruff_dead": [{}] * 8},
                            "results": {
                                "skylos": {
                                    "definition": {"all": {"reported_dead": 20, "reported_alive": 2, "labeled_dead": 25, "precision": {"successes": 20, "total": 22, "rate": 20 / 22, "ci95": [0.7, 0.98]}, "recall": {"successes": 20, "total": 25, "rate": 0.8, "ci95": [0.6, 0.92]}}},
                                    "import": {"all": {"reported_dead": 15, "reported_alive": 0, "labeled_dead": 16, "precision": {"successes": 15, "total": 15, "rate": 1.0, "ci95": [0.79, 1.0]}, "recall": {"successes": 15, "total": 16, "rate": 15 / 16, "ci95": [0.71, 0.99]}}},
                                },
                                "vulture": {
                                    "definition": {"all": {"reported_dead": 18, "reported_alive": 10, "labeled_dead": 25, "precision": {"successes": 18, "total": 28, "rate": 18 / 28, "ci95": [0.46, 0.8]}, "recall": {"successes": 18, "total": 25, "rate": 0.72, "ci95": [0.52, 0.86]}}},
                                    "import": {"all": {"reported_dead": 0, "reported_alive": 0, "labeled_dead": 16, "precision": {"successes": 0, "total": 0, "rate": None, "ci95": None}, "recall": {"successes": 0, "total": 16, "rate": 0.0, "ci95": [0.0, 0.2]}}},
                                },
                                "ruff_dead": {
                                    "import": {"all": {"reported_dead": 15, "reported_alive": 5, "labeled_dead": 16, "precision": {"successes": 15, "total": 20, "rate": 0.75, "ci95": [0.53, 0.89]}, "recall": {"successes": 15, "total": 16, "rate": 15 / 16, "ci95": [0.71, 0.99]}}},
                                },
                            },
                        }
                    )
                )
                (r3 / "security" / "precision.json").write_text(
                    json.dumps(
                        {
                            "strata": [
                                {
                                    "category": "security",
                                    "scanner": "skylos",
                                    "distinct_claims": 12,
                                    "views": {"with_adjudication": {"tp": 8, "fp": 4, "precision": 8 / 12, "ci95_low": 0.39, "ci95_high": 0.86, "excluded": {}}},
                                },
                                {
                                    "category": "security",
                                    "scanner": "semgrep",
                                    "distinct_claims": 10,
                                    "views": {"with_adjudication": {"tp": 4, "fp": 6, "precision": 0.4, "ci95_low": 0.17, "ci95_high": 0.69, "excluded": {}}},
                                },
                            ]
                        }
                    )
                )
                html_scored = site_build.render()
                self.assertIn("Skylos 5.12.0 on 8 random GitHub repositories", html_scored)
                self.assertIn("Skylos 5.11.0", html_scored)


if __name__ == "__main__":
    unittest.main()
