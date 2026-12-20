from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run_benchmark
from common import (
    normalize_dead_findings,
    normalize_deadcode_findings,
    normalize_dlint_findings,
    normalize_go_deadcode_findings,
    normalize_pylint_unused_import_findings,
)
from cwe_matching import finding_cwe_families
from groundtruth.score import GROUP_OF_KIND
from labeling.make_packet import normalize_kind

_SOURCE = textwrap.dedent(
    """
    import os
    from typing import List as L


    class Unused:
        def m(self):
            return 1


    def dead_func():
        return eval(input())


    @staticmethod
    def decorated():
        return 2


    VALUE = 3
    """
).lstrip()


class ParserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        (self.root / "pkg").mkdir()
        (self.root / "pkg" / "a.py").write_text(_SOURCE, encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.root)

    def test_deadcode_lines_keep_code_symbol_and_relative_path(self) -> None:
        raw = (
            f"{self.root}/pkg/a.py:1:7: DC07 Import `os` is never used\n"
            "pkg/a.py:5:0: DC03 Class `Unused` is never used\n"
            "pkg/a.py:6:4: DC04 Method `m` is never used\n"
            "not a finding\n"
        )
        findings = normalize_deadcode_findings(raw, self.root)
        self.assertEqual([(f.rule_id, f.file, f.line, f.symbol) for f in findings], [
            ("DC07", "pkg/a.py", 1, "os"), ("DC03", "pkg/a.py", 5, "Unused"), ("DC04", "pkg/a.py", 6, "m"),
        ])
        self.assertEqual([GROUP_OF_KIND[normalize_kind(f.rule_id)] for f in findings], ["import", "definition", "definition"])

    def test_dead_reads_the_kind_from_the_reported_source_line(self) -> None:
        raw = (
            "Unused is never read, defined in pkg/a.py:5\n"
            "dead_func is never read, defined in pkg/a.py:10\n"
            "decorated is unused, defined in pkg/a.py:15\n"
            "VALUE is never read, defined in pkg/a.py:19\n"
        )
        findings = normalize_dead_findings(raw, self.root)
        self.assertEqual([f.rule_id for f in findings], ["dead:class", "dead:function", "dead:function", "dead:name"])
        self.assertEqual([normalize_kind(f.rule_id) for f in findings], ["class", "function", "function", "other"])
        self.assertNotIn(normalize_kind("dead:name"), GROUP_OF_KIND)

    def test_pylint_keeps_only_unused_imports_and_uses_the_bound_name(self) -> None:
        payload = [
            {"message-id": "W0611", "path": "pkg/a.py", "line": 1, "message": "Unused import os"},
            {"message-id": "W0611", "path": "pkg/a.py", "line": 2, "message": "Unused List imported from typing as L"},
            {"message-id": "W0611", "path": "pkg/b.py", "line": 3, "message": "Unused numpy imported as np"},
            {"message-id": "W0611", "path": "pkg/b.py", "line": 4, "message": "Unused Dict imported from typing"},
            {"message-id": "W0611", "path": "pkg/b.py", "line": 5, "message": "Unused import urllib.request"},
            {"message-id": "E0001", "path": "pkg/c.py", "line": 1, "message": "Parsing failed"},
        ]
        findings = normalize_pylint_unused_import_findings(payload, self.root)
        self.assertEqual([f.symbol for f in findings], ["os", "L", "np", "Dict", "urllib.request"])
        self.assertTrue(all(normalize_kind(f.rule_id) == "import" for f in findings))

    def test_dlint_lines_map_to_weakness_families(self) -> None:
        raw = (
            f"{self.root}/pkg/a.py:11:12: DUO104 use of \"eval\" is insecure\n"
            "./pkg/a.py:3:1: DUO138 catastrophic \"re\" usage - denial-of-service possible\n"
            "./pkg/a.py:4:1: E501 line too long\n"
        )
        findings = normalize_dlint_findings(raw, self.root)
        self.assertEqual([(f.rule_id, f.file, f.line) for f in findings], [("DUO104", "pkg/a.py", 11), ("DUO138", "pkg/a.py", 3)])
        self.assertEqual(finding_cwe_families(findings[0].to_dict()), {"code_injection"})
        self.assertEqual(finding_cwe_families(findings[1].to_dict()), set())

    def test_an_unused_property_counts_as_a_method(self) -> None:
        self.assertEqual(normalize_kind("vulture:property"), "method")
        self.assertEqual(normalize_kind("DC08"), "method")

    def test_existing_bandit_and_ruff_families_are_unchanged(self) -> None:
        self.assertEqual(finding_cwe_families({"rule_id": "B202"}), {"path_traversal"})
        self.assertEqual(finding_cwe_families({"rule_id": "S301"}), {"deserialization"})


def _tool(name: str) -> str | None:
    return shutil.which(name)


class GoDeadcodeTest(unittest.TestCase):
    """`deadcode -json` (golang.org/x/tools v0.54.0) output, as published in go-2026-12 raw.tar.gz."""

    PACKAGES = textwrap.dedent(
        """
        [{"Name": "client", "Path": "example.com/m/internal/client", "Funcs": [
          {"Name": "Client.AddLine", "Position": {"File": "internal/client/cart.go", "Line": 116, "Col": 18},
           "Generated": false, "Marker": false}]}]
        """
    )

    def _run(self, stdout: str, modules: tuple[str, ...] = (".",)) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for module in modules:
                (repo / module).mkdir(parents=True, exist_ok=True)
                (repo / module / "go.mod").write_text("module example.com/m\n", encoding="utf-8")
            done = SimpleNamespace(stdout=stdout, stderr="", returncode=0)
            with mock.patch.object(run_benchmark, "run_process_group", return_value=done):
                return run_benchmark._run_go_deadcode(repo, repo / "raw" / "out.json", timeout=60)

    def test_every_reported_function_becomes_a_finding(self) -> None:
        run = self._run(self.PACKAGES)
        self.assertEqual(run["status"], "ok")
        self.assertEqual(
            [(f["file"], f["line"], f["symbol"]) for f in run["findings"]],
            [("internal/client/cart.go", 116, "AddLine")],
        )

    def test_files_in_a_nested_module_are_relative_to_the_repository(self) -> None:
        run = self._run(self.PACKAGES, modules=("svc",))
        self.assertEqual([f["file"] for f in run["findings"]], ["svc/internal/client/cart.go"])

    def test_a_project_that_only_builds_for_linux_without_cgo_is_analyzed_for_linux(self) -> None:
        def deadcode(cmd: list[str], *, cwd: Path, env: dict[str, str], timeout: float) -> SimpleNamespace:
            on_linux = env.get("GOOS") == "linux" and env["CGO_ENABLED"] == "0"
            return SimpleNamespace(stdout=self.PACKAGES if on_linux and builds else "", stderr="undefined: setDockIcon", returncode=0 if on_linux and builds else 1)

        for builds, status, found in ((True, "ok", 1), (False, "error", 0)):
            with tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp)
                (repo / "go.mod").write_text("module example.com/m\n", encoding="utf-8")
                with mock.patch.object(run_benchmark, "run_process_group", side_effect=deadcode):
                    run = run_benchmark._run_go_deadcode(repo, repo / "raw" / "out.json", timeout=60)
            self.assertEqual((run["status"], run["finding_count"], "go_modules_analyzed_for_linux" in run), (status, found, builds))

    def test_null_means_nothing_is_dead_not_an_error(self) -> None:
        run = self._run("null")
        self.assertEqual((run["status"], run["error"], run["finding_count"]), ("ok", None, 0))

    def test_an_unreadable_entry_fails_instead_of_disappearing(self) -> None:
        with self.assertRaises(ValueError):
            normalize_go_deadcode_findings([{"Funcs": [{"Name": "F", "Position": {"Filename": "a.go", "Line": 1}}]}], Path("/r"))


@unittest.skipUnless(all(map(_tool, ("deadcode", "dead", "pylint", "flake8", "git"))), "scanner binaries not on PATH")
class EndToEndTest(unittest.TestCase):
    def test_each_new_scanner_runs_and_reports_the_planted_items(self) -> None:
        from run_benchmark import run_single_scanner

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / "pkg").mkdir(parents=True)
            (repo / "pkg" / "a.py").write_text(_SOURCE, encoding="utf-8")
            env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
            for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
                subprocess.run(["git", *args], cwd=repo, check=True, env=env)
            raw = Path(tmp) / "raw"
            got = {}
            for category, scanner in (("dead_code", "deadcode"), ("dead_code", "dead"), ("dead_code", "pylint_dead"), ("security", "dlint")):
                run = run_single_scanner(scanner, repo, raw / f"{scanner}.txt", category=category, timeout=120, language="python")
                self.assertEqual(run["status"], "ok", run)
                got[scanner] = {(f["rule_id"], f["symbol"]) for f in run["findings"]}
            self.assertIn(("DC02", "dead_func"), got["deadcode"])
            self.assertIn(("DC07", "os"), got["deadcode"])
            self.assertIn(("dead:function", "dead_func"), got["dead"])
            self.assertEqual({s for _, s in got["pylint_dead"]}, {"os", "L"})
            self.assertIn(("DUO104", ""), got["dlint"])


if __name__ == "__main__":
    unittest.main()
