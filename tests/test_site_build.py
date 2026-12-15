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

_SPEC = importlib.util.spec_from_file_location("site_build", ROOT / "site" / "build.py")
assert _SPEC is not None and _SPEC.loader is not None
site_build = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(site_build)


class SecurityPrecisionViewsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bench = Path(tmp.name)
        self.security = self.bench / "security"
        (self.security / "merged").mkdir(parents=True)
        self.overview = site_build.overview

    def write_round(self, policy, own_sample=None):
        from labeling.make_packet import build_packet

        def finding(line, rule, listed=True):
            return {"file": "a.js", "line": line, "rule_id": rule, "listed": listed}

        hits = [finding(1, "SKY-D226"), finding(1, "SKY-D228", False),
                finding(2, "SKY-D226", False), finding(3, "SKY-D292"), finding(4, "SKY-D226")]
        case = dict(case_id="case", repo="sample/project", track="unseen_repo_cohort",
                    language="typescript", commit_sha="a" * 40, checkout_status="ok")
        runs = {"skylos": {"status": "ok", "findings": hits},
                "other": {"status": "ok", "findings": [finding(2, "SKY-D226")]}}
        packet, key, _ = build_packet({"case_results": [dict(case, security_runs=runs)]},
                                      {"repo_cases": [case]}, seed="sample", per_tool=20)
        ids = {x["line"]: x["item_id"] for x in packet}
        if own_sample is not None:
            stratum = next(s for s in key["strata"] if s["scanner"] == "skylos")
            stratum["item_ids"] = [ids[line] for line in own_sample]
            stratum["sampled"] = len(own_sample)
            key["items"][ids[2]]["sampled_in"].remove(stratum["stratum"])
        final = [{"item_id": ids[line], "label": label,
                  "provenance": "unanimous_ai" if label else "pending_adjudication"}
                 for line, label in enumerate(["true_positive", "false_positive", "false_positive", None], 1)]
        for name, rows in [("packet.jsonl", packet), ("merged/final_labels.jsonl", final)]:
            (self.security / name).write_text("".join(json.dumps(x) + "\n" for x in rows))
        (self.security / "key.json").write_text(json.dumps(key))
        (self.bench / "plan.json").write_text(json.dumps({"scoring": {"security": policy}}))
        return key

    def test_listed_policy_works_independently_of_tag_policy(self):
        from types import SimpleNamespace
        self.write_round("listed findings only")
        lang = SimpleNamespace(benches=[self.bench])
        counts = self.overview.round_security_counts(self.bench)
        self.assertEqual(counts["skylos"], {"real": 1, "false": 1})
        self.assertEqual(counts["other"], {"real": 0, "false": 1})
        items = list(self.overview._skylos_items([lang]))
        self.assertEqual([rules for _, _, rules, real, _ in items if real], [{"SKY-D226"}])
        self.assertEqual(len(list(self.overview._skylos_items([lang], include_open=True))), 3)
        views = self.overview._action_totals([lang])["skylos"]
        self.assertEqual(views["published"], counts["skylos"])
        self.assertEqual(views["without_action_tags"], {"real": 1, "false": 0})
        self.assertEqual(views["action_tags_all_real"], {"real": 2, "false": 0})

    def test_table_and_interval_use_the_filtered_sample_even_with_a_stale_cache(self):
        self.write_round("listed findings only, without action-tag findings")
        view = dict(tp=1, fp=2, precision=1/3, ci95_low=0.06, ci95_high=0.79, excluded={"unsure": 1})
        stratum = dict(category="security", scanner="skylos", distinct_claims=4, views={"with_adjudication": view})
        (self.security / "precision.json").write_text(json.dumps({"strata": [stratum]}))
        (self.security / "action-tags.json").write_text(json.dumps({
            "tools": {"skylos": {"without_action_tags": [1, 2], "action_tag_items": 0}}, "labelers": {}
        }))
        html = site_build._security(self.bench, "waiting", [], {"skylos": "Skylos"})
        self.assertIn("Unlisted claims excluded by the round plan", html)
        self.assertEqual(self.overview.round_security_views(self.bench)["skylos"]["unlisted"]["fp"], 1)
        self.assertIn("1/1 · 21%–100%", html)
        self.assertIn("1 of 1 · 95% interval 21%–100%", html)
        self.assertNotIn("1/3 ·", html)
        self.assertEqual(self.overview.round_security_counts(self.bench)["skylos"], {"real": 1, "false": 0})

    def test_fully_excluded_sample_has_no_precision(self):
        self.write_round("listed findings only")
        view = self.overview.round_security_views(self.bench)
        self.assertEqual(view["other"]["fp"], 1)
        key = json.loads((self.security / "key.json").read_text())
        for item in key["items"].values():
            for flag in item["flagged_by"]:
                if flag["scanner"] == "other":
                    flag["unlisted"] = True
        (self.security / "key.json").write_text(json.dumps(key))
        after = self.overview.round_security_views(self.bench)
        self.assertEqual(after["skylos"], view["skylos"])
        self.assertEqual(after["other"]["sampled"], 0)
        self.assertIsNone(after["other"]["precision"])
        self.assertIsNone(after["other"]["ci95_low"])
        self.assertEqual(after["other"]["unlisted"]["fp"], 1)

    def test_shared_claim_counts_only_in_its_own_sample(self):
        from groundtruth.action_tag_view import action_tag_view
        from types import SimpleNamespace
        self.write_round("without action-tag findings", own_sample=[1, 3, 4])
        tools = action_tag_view(self.security)["tools"]
        self.assertEqual(tools["skylos"]["without_action_tags"], [1, 1])
        self.assertEqual(tools["other"]["published"], [0, 1])
        split = self.overview.round_security_split(self.bench, (".js",))
        self.assertEqual(split[("skylos", "code")], {"real": 1})
        self.assertEqual(split[("other", "code")], {"false": 1})
        lang = SimpleNamespace(benches=[self.bench])
        self.assertEqual(len(list(self.overview._skylos_items([lang]))), 1)

    def test_listing_does_not_reclassify_a_tag_claim_as_a_different_kind(self):
        from groundtruth.action_tag_view import action_tag_view, tool_samples
        key = self.write_round("listed findings only, without action-tag findings")
        tag = next(item for item in key["items"].values() if item["flagged_by"][0]["rule_ids"] == ["SKY-D292"])
        tag["flagged_by"][0].update(rule_ids=["SKY-D292", "SKY-D308"], listed_rule_ids=["SKY-D308"],
                                    findings=2, unlisted_findings=1)
        (self.security / "key.json").write_text(json.dumps(key))
        full = tool_samples(key, skip_tags=True)["skylos"]
        visible = tool_samples(key, skip_tags=True, listed_only=True)["skylos"]
        self.assertLessEqual(visible.keys(), full.keys())
        self.assertEqual(action_tag_view(self.security, listed_only=True)["tools"]["skylos"]["without_action_tags"], [1, 1])

    def test_hidden_duplicates_preserve_the_sample_and_listed_rule(self):
        from common import normalize_skylos_findings
        from labeling.make_packet import build_packet
        case = dict(case_id="one", repo="sample/project", track="unseen_repo_cohort",
                    language="python", commit_sha="b" * 40, checkout_status="ok")
        result = dict(file="sample.py", line=1, rule_id="A")
        hidden = dict(result, listing={"listed": False})

        def collect(rows):
            hits = [f.to_dict() for f in normalize_skylos_findings({"danger": rows}, self.bench)]
            runs = {"tool": {"status": "ok", "findings": hits}}
            packet, key, _ = build_packet({"case_results": [dict(case, security_runs=runs)]},
                                          {"repo_cases": [case]}, seed="sample", per_tool=20)
            return packet, key["items"][packet[0]["item_id"]]["flagged_by"][0]

        packet, mixed = collect([result, hidden])
        self.assertEqual(collect([hidden, result]), (packet, mixed))
        self.assertEqual(collect([hidden])[0], packet)
        self.assertEqual(mixed["listed_rule_ids"], ["A"])
        self.assertEqual(mixed["unlisted_findings"], 1)
        self.assertNotIn("unlisted", mixed)
        self.assertTrue(collect([hidden])[1]["unlisted"])
        self.assertEqual(collect([result])[1], {"scanner": "tool", "findings": 1, "rule_ids": ["A"]})


class SiteBuildTest(unittest.TestCase):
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
        version, languages = site_build._languages(json.loads((ROOT / "site" / "status.json").read_text()))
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

    def test_every_tab_and_local_link_has_a_target(self) -> None:
        html = site_build.render()
        ids = re.findall(r'\bid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(re.findall(r'href="#([^"]+)"', html)) - set(ids), set())
        old_links = {"round-1", "round-2", "round-3", "ts-2026-12", "go-2026-12", "rs-2026-12", "grading", "grading-stats", "verify"}
        old_links |= {"typescript", "go", "rust", "python"}
        self.assertEqual(old_links - set(ids), set())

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
