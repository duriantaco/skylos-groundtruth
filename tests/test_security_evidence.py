import tempfile
import unittest
from pathlib import Path

from labeling.build_evidence import RepoIndex, render_item_evidence


def _evidence(language: str, files: dict[str, str], path: str, line: int) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items():
            target = Path(tmp) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        item = {"item_id": "000000000001", "category": "security", "language": language, "repo": "o/r",
                "commit_sha": "a" * 40, "file": path, "line": line, "family": "path_traversal",
                "claim": "c", "permalink": "p"}
        return render_item_evidence(RepoIndex(Path(tmp), language), item)[0]


class SecurityEvidenceTest(unittest.TestCase):
    def test_shows_the_callers_and_the_imports(self) -> None:
        cases = {
            "python": ("store.py", "import os\n\n\ndef load(name):\n    return open(name)\n", 5,
                       "app.py", "@app.get('/f')\ndef view(request):\n    return load(request.args['n'])\n", "request.args"),
            "typescript": ("store.ts", "import fs from 'fs';\n\nexport const load = (name: string) => {\n  return fs.readFileSync(name);\n};\n", 4,
                           "app.ts", "export function view(req: Request) {\n  return load(req.query.n);\n}\n", "req.query.n"),
            "go": ("store.go", "package a\n\nfunc (s *S) load(name string) {\n\tos.Open(name)\n}\n", 4,
                   "app.go", "package a\n\nfunc view(r *http.Request) {\n\ts.load(r.FormValue(\"n\"))\n}\n", "r.FormValue"),
            "rust": ("store.rs", "use std::fs;\n\npub fn load(name: &str) {\n    fs::read(name);\n}\n", 4,
                     "app.rs", "fn view(q: Query) {\n    load(&q.n);\n}\n", "load(&q.n)"),
        }
        for language, (path, text, line, caller, caller_text, wanted) in cases.items():
            with self.subTest(language=language):
                evidence = _evidence(language, {path: text, caller: caller_text}, path, line)
                callers = evidence.split("## Callers of the enclosing function")[1]
                self.assertIn(wanted, callers)
                self.assertIn("## Start of the file", evidence)

    def test_application_code_comes_before_tests_and_the_size_is_bounded(self) -> None:
        body = "    x = 1\n" * 400
        files = {"store.py": "def load(name):\n    return open(name)\n", "tests/test_store.py": "def test_a():\n    load('a')\n"}
        files |= {f"mod{i}.py": f"def use{i}(v):\n{body}    load(v)\n{body}" for i in range(20)}
        evidence = _evidence("python", files, "store.py", 2)
        self.assertIn("-- mod0.py", evidence)
        self.assertNotIn("test_store.py", evidence)
        self.assertLessEqual(len(evidence.encode()), 41_000)

    def test_module_level_code_has_no_caller_search(self) -> None:
        evidence = _evidence("python", {"a.py": "import os\nos.system('ls')\n"}, "a.py", 2)
        self.assertIn("No named enclosing function", evidence)


if __name__ == "__main__":
    unittest.main()
