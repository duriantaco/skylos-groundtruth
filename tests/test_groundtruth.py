from __future__ import annotations

import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collect_blind_set import cohort_rank
from groundtruth import draw as draw_module
from groundtruth.universe import build_universe, definitions, packet_items, repo_definitions
from labeling.schema import read_packet

_SOURCE = textwrap.dedent(
    """
    from __future__ import annotations
    import os.path
    import json as j
    from typing import (
        Any,
        Optional as Opt,
    )
    from pkg import *

    def top():
        import re
        def inner():
            pass

    async def run():
        pass

    class Box:
        if True:
            def guarded(self):
                pass
        try:
            from a import b
        except ImportError:
            b = None

        class Inner:
            def deep(self):
                pass

        async def fetch(self):
            pass
    """
)


class DefinitionsTest(unittest.TestCase):
    def test_lists_every_def_class_and_imported_name(self) -> None:
        found = definitions(_SOURCE)

        self.assertEqual(
            sorted((kind, symbol) for _line, kind, symbol in found),
            sorted(
                [
                    ("import", "os.path"),
                    ("import", "j"),
                    ("import", "Any"),
                    ("import", "Opt"),
                    ("function", "top"),
                    ("import", "re"),
                    ("function", "inner"),
                    ("function", "run"),
                    ("class", "Box"),
                    ("method", "guarded"),
                    ("import", "b"),
                    ("class", "Inner"),
                    ("method", "deep"),
                    ("method", "fetch"),
                ]
            ),
        )

    def test_names_in_a_multiline_import_keep_their_own_lines(self) -> None:
        lines = {symbol: line for line, kind, symbol in definitions(_SOURCE) if kind == "import"}

        self.assertEqual(lines["Opt"], lines["Any"] + 1)

    def test_a_def_line_is_the_def_keyword_not_the_decorator(self) -> None:
        found = definitions("@decorator\ndef handler():\n    pass\n")

        self.assertEqual(found, [(2, "function", "handler")])


class RepoDefinitionsTest(unittest.TestCase):
    def test_skips_environment_folders_and_records_unparsed_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "mod.py").write_text("def used():\n    pass\n", encoding="utf-8")
            (root / "pkg" / "broken.py").write_text("def broken(:\n", encoding="utf-8")
            (root / ".venv" / "lib").mkdir(parents=True)
            (root / ".venv" / "lib" / "dep.py").write_text("def dep():\n    pass\n", encoding="utf-8")

            found, unparsed = repo_definitions(root)

        self.assertEqual(found, [{"file": "pkg/mod.py", "line": 1, "kind": "function", "symbol": "used"}])
        self.assertEqual([u["file"] for u in unparsed], ["pkg/broken.py"])


class PacketItemsTest(unittest.TestCase):
    def test_items_are_valid_deterministic_and_unique(self) -> None:
        entries = [
            {"file": "a.py", "line": 3, "kind": "function", "symbol": "f"},
            {"file": "a.py", "line": 3, "kind": "function", "symbol": "f"},
            {"file": "a.py", "line": 1, "kind": "import", "symbol": "os"},
        ]

        first = packet_items("seed", "o/r", "a" * 40, entries)
        second = packet_items("seed", "o/r", "a" * 40, list(reversed(entries)))

        self.assertEqual(first, second)
        self.assertEqual(len(first), 2)
        self.assertEqual({i["claim"] for i in first if i["kind"] == "import"},
                         {"The import of `os` at a.py:1 is never used, so it can be removed."})


def _fake_clone(sizes: dict[str, int]):
    def clone(slug: str, sha: str, dest: Path) -> Path:
        dest.mkdir(parents=True, exist_ok=True)
        body = "".join(f"def f{i}():\n    pass\n" for i in range(sizes[slug]))
        (dest / "m.py").write_text(body, encoding="utf-8")
        return dest

    return clone


class DrawTest(unittest.TestCase):
    def test_takes_ranked_repos_inside_the_window_and_records_every_skip(self) -> None:
        sizes = {"a/one": 5, "b/two": 50, "c/three": 7, "d/four": 6, "e/used": 6, "f/fork": 6}
        population = [{"full_name": slug, "default_branch": "main", "fork": slug == "f/fork"} for slug in sizes]

        cases, skipped = draw_module.draw(
            seed="s",
            population=population,
            count=2,
            min_items=5,
            max_items=10,
            contaminated=frozenset(),
            used=frozenset({"e/used"}),
            head_of=lambda slug, branch: {"sha": "b" * 40},
            clone=_fake_clone(sizes),
        )

        eligible = sorted(["a/one", "b/two", "c/three", "d/four"], key=lambda s: cohort_rank("s", "python", s))
        expected = [s for s in eligible if sizes[s] <= 10][:2]
        self.assertEqual([c["repo"] for c in cases], expected)
        reasons = {s["repo"]: s["reason"] for s in skipped}
        self.assertEqual(reasons["e/used"], "used_in_earlier_benchmark_or_development")
        self.assertEqual(reasons["f/fork"], "fork_or_archived")
        if eligible.index("b/two") < eligible.index(expected[-1]):
            self.assertEqual(reasons["b/two"], "definitions_outside_window")


    def test_a_copy_of_a_drawn_repo_is_skipped(self) -> None:
        sizes = {"a/app": 9, "b/mirror": 9, "c/other": 6}
        cases, skipped = draw_module.draw(
            seed="s",
            population=[{"full_name": slug, "default_branch": "main"} for slug in sizes],
            count=2,
            min_items=5,
            max_items=10,
            contaminated=frozenset(),
            used=frozenset(),
            head_of=lambda slug, branch: {"sha": "b" * 40},
            clone=_fake_clone(sizes),
        )

        kept = {c["repo"] for c in cases}
        self.assertIn("c/other", kept)
        self.assertEqual(len(kept & {"a/app", "b/mirror"}), 1)
        self.assertTrue(all(s["reason"].startswith("copy_of:") for s in skipped))


class BuildUniverseTest(unittest.TestCase):
    def test_writes_a_packet_and_a_commitment_that_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(
                json.dumps({"cases": [{"case_id": "gt-python-o__r", "repo": "o/r", "commit_sha": "c" * 40}]}),
                encoding="utf-8",
            )
            out = Path(tmp) / "out"

            commitment = build_universe(manifest, out, clone=_fake_clone({"o/r": 3}))
            items = read_packet(out / "packet.jsonl")

        self.assertEqual(commitment["items"], 3)
        self.assertEqual([i["symbol"] for i in sorted(items, key=lambda i: i["line"])], ["f0", "f1", "f2"])
        self.assertEqual(commitment["repos"][0]["by_kind"], {"function": 3})



def _item(item_id: str, kind: str, symbol: str, line: int, file_path: str = "m.py") -> dict:
    return {"item_id": item_id, "repo": "o/r", "file": file_path, "line": line, "kind": kind, "symbol": symbol}


def _finding(rule_id: str, symbol: str, line: int, message: str = "", file_path: str = "m.py") -> dict:
    return {"rule_id": rule_id, "symbol": symbol, "line": line, "file": file_path, "message": message}


class ExportFindingsTest(unittest.TestCase):
    def test_both_tools_export_findings_are_scored_as_definitions(self) -> None:
        from common import normalize_skylos_dead_code_findings
        from groundtruth.score import GROUP_OF_KIND
        from labeling.make_packet import normalize_kind

        payload = {"unused_exports": [{"file": "/r/a.ts", "name": "helper", "line": 4}]}
        (finding,) = normalize_skylos_dead_code_findings(payload, Path("/r"))

        for rule in (finding.rule_id, "knip:exports"):
            message = finding.message if rule == finding.rule_id else "unused exports: helper"
            self.assertEqual(GROUP_OF_KIND.get(normalize_kind(rule, message)), "definition", rule)


class SignFlipTest(unittest.TestCase):
    def test_whole_numbers_give_the_same_result_as_trying_every_sign(self) -> None:
        from groundtruth.significance import sign_flip

        for differences in ([3], [1, 1, 1], [15, -2, 4, 0, 1], [2, 2, -2, 5, -1, 7], [1] * 10):
            self.assertAlmostEqual(sign_flip(differences), sign_flip([float(d) for d in differences]), places=12, msg=str(differences))


class ScoreTest(unittest.TestCase):
    def _score(self, findings: list[dict], status: str = "ok", skip_kinds: frozenset[str] = frozenset()) -> dict:
        from groundtruth.score import score

        packet = [
            _item("000000000001", "function", "helper", 10),
            _item("000000000002", "method", "run", 20),
            _item("000000000003", "import", "os.path", 1),
            _item("000000000004", "import", "c", 2),
            _item("000000000005", "class", "Gone", 30),
            _item("000000000006", "function", "maybe", 40),
        ]
        labels = {"000000000001": "dead", "000000000002": "alive", "000000000003": "dead",
                  "000000000004": "dead", "000000000005": "dead", "000000000006": "unsure"}
        run_results = {
            "dead_code_scanners": ["tool"],
            "case_results": [{"repo": "o/r", "dead_code_runs": {"tool": {"status": status, "findings": findings}}}],
        }
        return score(run_results, packet, labels, skip_kinds)

    def test_export_findings_can_be_left_out_for_every_tool(self) -> None:
        findings = [_finding("knip:exports", "helper", 10), _finding("SKY-E004", "run", 20), _finding("SKY-U001", "Gone", 30)]

        every = self._score(findings)["results"]["tool"]["definition"]["all"]
        without = self._score(findings, skip_kinds=frozenset({"export"}))["results"]["tool"]["definition"]["all"]

        self.assertEqual((every["reported_dead"], every["reported_alive"]), (2, 1))
        self.assertEqual((without["reported_dead"], without["reported_alive"]), (1, 0))

    def test_matches_by_symbol_and_line_and_counts_each_item_once(self) -> None:
        scored = self._score(
            [
                _finding("vulture:function", "helper", 11),
                _finding("vulture:function", "helper", 10),
                _finding("vulture:method", "Box.run", 20),
                _finding("F401", "os.path", 1),
                _finding("F401", "a.b", 2),
                _finding("vulture:variable", "x", 5),
                _finding("vulture:function", "elsewhere", 99),
            ]
        )

        definition = scored["results"]["tool"]["definition"]["all"]
        imports = scored["results"]["tool"]["import"]["all"]
        self.assertEqual((definition["reported_dead"], definition["reported_alive"]), (1, 1))
        self.assertEqual(definition["recall"]["total"], 2)
        self.assertEqual(imports["reported_dead"], 2)
        self.assertEqual(scored["runs"]["tool"][0]["other_kind"], 1)
        self.assertEqual(scored["runs"]["tool"][0]["unmatched"], 1)
        self.assertEqual(scored["excluded_labels"], {"o/r:unsure": 1})

    def test_a_definition_too_far_from_the_reported_line_does_not_match(self) -> None:
        scored = self._score([_finding("vulture:function", "helper", 13)])

        self.assertEqual(scored["results"]["tool"]["definition"]["all"]["reported_dead"], 0)

    def test_a_failed_run_finds_nothing_but_still_counts_for_recall(self) -> None:
        scored = self._score([_finding("vulture:function", "helper", 10)], status="timeout")

        cell = scored["results"]["tool"]["definition"]["all"]
        self.assertEqual((cell["reported_dead"], cell["labeled_dead"]), (0, 2))

    def test_the_table_lists_a_tool_only_under_the_groups_it_checks(self) -> None:
        from groundtruth.score import render_markdown

        scored = self._score([_finding("F401", "os.path", 1)])
        scored["tools"] = ["ruff_dead"]
        scored["results"] = {"ruff_dead": scored["results"]["tool"]}
        definitions, imports = render_markdown(scored).split("## Imports")[0], render_markdown(scored).split("## Imports")[1]

        self.assertNotIn("ruff_dead", definitions)
        self.assertIn("| ruff_dead |", imports.split("## Runs")[0])


class AuditSampleTest(unittest.TestCase):
    def test_by_label_draws_rare_labels_as_often_as_common_ones(self) -> None:
        from labeling.merge_labels import audit_sample

        items = [{"item_id": f"{i:012d}", "category": "dead_code", "language": "python"} for i in range(40)]
        labels = {item["item_id"]: {"valid": True, "label": "dead" if i < 4 else "alive"} for i, item in enumerate(items)}
        plain = audit_sample(items, labels, "seed", 10)
        stratified = audit_sample(items, labels, "seed", 3, by_label=True)
        self.assertEqual(len(plain), 10)
        self.assertEqual(sorted(labels[i]["label"] for i in stratified), ["alive"] * 3 + ["dead"] * 3)
        self.assertEqual(audit_sample(items, labels, "seed", 10), plain)


class SignificanceTest(unittest.TestCase):
    def test_exact_tests_match_known_values(self) -> None:
        from groundtruth.significance import fisher_exact, mcnemar_exact

        self.assertAlmostEqual(mcnemar_exact(13, 0), 2 / 2**13)
        self.assertAlmostEqual(mcnemar_exact(4, 1), 0.375)
        self.assertEqual(mcnemar_exact(0, 0), 1.0)
        self.assertAlmostEqual(fisher_exact(3, 1, 1, 3), 34 / 70, places=6)
        self.assertEqual(fisher_exact(0, 0, 2, 3), 1.0)

    def test_sign_flip_needs_wins_across_repositories(self) -> None:
        from groundtruth.significance import sign_flip

        self.assertEqual(sign_flip([3, 1, 9]), 0.25)
        self.assertEqual(sign_flip([2, 2, 2, 2, 2]), 2 / 32)
        self.assertEqual(sign_flip([0, 0]), 1.0)
        self.assertEqual(sign_flip([5, -5]), 1.0)

    def test_holm_is_monotone_and_capped(self) -> None:
        from groundtruth.significance import holm

        self.assertEqual(holm([0.01, 0.04, 0.03, 0.5]), [0.04, 0.09, 0.09, 0.5])
        self.assertEqual(holm([0.6, 0.9]), [1.0, 1.0])

    def test_dead_code_pairs_on_items_where_exactly_one_tool_is_right(self) -> None:
        from groundtruth.significance import analyze

        packet = [
            _item("000000000001", "function", "a", 10),
            _item("000000000002", "function", "b", 20),
            _item("000000000003", "function", "c", 30),
            _item("000000000004", "import", "os", 1),
        ]
        labels = {"000000000001": "dead", "000000000002": "alive", "000000000003": "dead", "000000000004": "alive"}
        run = {"case_results": [{"repo": "o/r", "dead_code_runs": {
            "skylos": {"status": "ok", "findings": [_finding("SKY-U001", "a", 10)]},
            "vulture": {"status": "ok", "findings": [_finding("vulture:function", "a", 10), _finding("vulture:function", "b", 20)]},
            "ruff_dead": {"status": "ok", "findings": [_finding("F401", "os", 1)]},
        }}]}
        rows = analyze(run, packet, labels, None)["comparisons"]
        by_key = {(r["group"], r["tool"]): r for r in rows}
        self.assertEqual(set(by_key), {("definition", "vulture"), ("import", "vulture"), ("import", "ruff_dead")})
        self.assertEqual((by_key[("definition", "vulture")]["only_skylos_right"], by_key[("definition", "vulture")]["only_other_right"]), (1, 0))
        self.assertEqual((by_key[("import", "ruff_dead")]["only_skylos_right"], by_key[("import", "ruff_dead")]["only_other_right"]), (1, 0))
        self.assertEqual(by_key[("import", "vulture")]["only_skylos_right"] + by_key[("import", "vulture")]["only_other_right"], 0)

    def test_a_plan_makes_its_claims_their_own_family(self) -> None:
        from groundtruth.significance import analyze

        plan_path = Path(__file__).resolve().parent.parent / "groundtruth" / "py-2026-12-r2" / "plan.json"
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        packet = [_item(f"{n:012d}", "import", f"m{n}", n) for n in range(1, 9)]
        labels = {item["item_id"]: "alive" for item in packet}
        run = {"case_results": [{"repo": "o/r", "dead_code_runs": {
            "skylos": {"status": "ok", "findings": []},
            "vulture": {"status": "ok", "findings": [_finding("vulture:import", "m1", 1)]},
            "ruff_dead": {"status": "ok", "findings": [_finding("F401", f"m{n}", n) for n in range(1, 9)]},
        }}]}
        result = analyze(run, packet, labels, None, plan=plan)
        rows = {(r["group"], r["tool"]): r for r in result["comparisons"]}
        h2, vulture = rows[("import", "ruff_dead")], rows[("import", "vulture")]
        self.assertEqual((h2["family"], h2["hypothesis"], h2["better"]), ("primary", "H2", "skylos"))
        self.assertEqual(vulture["family"], "secondary")
        self.assertEqual(rows[("definition", "vulture")]["hypothesis"], "H1")
        self.assertAlmostEqual(h2["p_holm"], 2 * (2 / 2**8))
        self.assertTrue(h2["significant"])
        self.assertFalse(h2["holds"])
        self.assertAlmostEqual(vulture["p_holm"], 1.0)
        self.assertEqual(result["primary_missing"], ["H3"])
        self.assertEqual([r["hypothesis"] for r in result["comparisons"][:2]], ["H1", "H2"])

    def test_a_plan_whose_claims_do_not_name_the_mapped_tools_is_refused(self) -> None:
        from groundtruth.significance import primary_hypotheses

        plan = {"hypotheses": {"primary": [{"id": "H1", "claim": "Skylos makes fewer mistakes than deadcode"}]}}
        with self.assertRaises(ValueError):
            primary_hypotheses(plan)


class EvidenceTest(unittest.TestCase):
    def test_same_file_uses_come_first_even_in_a_test_file(self) -> None:
        from labeling.build_evidence import MAX_OCCURRENCE_LINES, RepoIndex, _occurrence_section

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            filler = "".join(f"def test_{n}():\n    helper()\n" for n in range(MAX_OCCURRENCE_LINES + 5))
            (root / "tests" / "test_a.py").write_text(filler, encoding="utf-8")
            (root / "tests" / "test_b.py").write_text("from x import helper\n\n\ndef test_b():\n    helper()\n", encoding="utf-8")
            item = {"file": "tests/test_b.py", "line": 1, "kind": "import", "symbol": "helper"}
            section = _occurrence_section(RepoIndex(root, "python"), item)
            self.assertIn("tests/test_b.py:5:", section.lines[0])

    def test_uses_in_build_folders_are_shown_last_and_their_definitions_stay_unlabeled(self) -> None:
        from labeling.build_evidence import RepoIndex, _occurrence_section

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("build", "pkg/dist", "tests"):
                (root / folder).mkdir(parents=True)
            (root / "lib.py").write_text("def helper():\n    pass\n", encoding="utf-8")
            (root / "build" / "ci.py").write_text("from lib import helper\nhelper()\n", encoding="utf-8")
            (root / "pkg" / "dist" / "copy.py").write_text("helper()\n", encoding="utf-8")
            (root / "tests" / "test_lib.py").write_text("from lib import helper\n", encoding="utf-8")
            index = RepoIndex(root, "python")
            item = {"file": "lib.py", "line": 1, "kind": "function", "symbol": "helper"}
            section = _occurrence_section(index, item)
            self.assertEqual([line.split(":")[0] for line in section.lines],
                             ["[test] tests/test_lib.py", "[out]  build/ci.py", "[out]  build/ci.py", "[out]  pkg/dist/copy.py"])
            self.assertIn("0 non-test occurrences", section.note)
            self.assertIn("3 in folders named build", section.note)
            self.assertEqual([rel for rel, _kind in index.files()], ["lib.py", "tests/test_lib.py"])


class SensitivityListsTest(unittest.TestCase):
    def test_lists_come_from_source_and_docs(self):
        from groundtruth.sensitivity_lists import documented_names, duplicate_imports

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "o__r"
            root.mkdir()
            (root / "m.py").write_text(textwrap.dedent(
                """
                import json
                import torch
                import torch.nn

                def f():
                    import json
                    return json

                def g():
                    import os
                    return os

                class Shown:
                    pass

                class Hidden:
                    pass
                """
            ))
            (root / "README.md").write_text("Use `Shown(x)` to draw. Hidden is mentioned in prose only.\n")

            def item(i, kind, line, symbol):
                return {"item_id": i, "repo": "o/r", "file": "m.py", "kind": kind, "line": line, "symbol": symbol}

            packet = [item("a", "import", 2, "json"), item("b", "import", 3, "torch"), item("c", "import", 4, "torch.nn"),
                      item("d", "import", 7, "json"), item("e", "import", 11, "os"),
                      item("f", "class", 14, "Shown"), item("g", "class", 17, "Hidden")]
            dups = {x["item_id"]: x["also_bound_at"] for x in duplicate_imports(packet, Path(tmp))}
            self.assertEqual(dups, {"b": [4], "c": [3], "d": [2]})
            self.assertEqual([x["item_id"] for x in documented_names(packet, Path(tmp))], ["f"])


if __name__ == "__main__":
    unittest.main()
