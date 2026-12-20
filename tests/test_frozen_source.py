import contextlib
import io
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from groundtruth.frozen_source import main


class FrozenSourceTest(unittest.TestCase):
    def test_lists_a_checkout_and_names_what_a_wheel_changed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp) / "repo"
            (checkout / "skylos").mkdir(parents=True)
            for name in ("a.py", "b.py", "c.py"):
                (checkout / "skylos" / name).write_text(name, encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=checkout, check=True)
            subprocess.run(["git", "add", "."], cwd=checkout, check=True)
            frozen = Path(tmp) / "frozen.txt"
            main(["write", str(checkout), "-o", str(frozen)])

            def check(files: dict[str, str]) -> tuple[int, str]:
                wheel = Path(tmp) / "skylos.whl"
                with zipfile.ZipFile(wheel, "w") as archive:
                    for name, text in files.items():
                        archive.writestr(name, text)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    return main(["check", str(frozen), str(wheel)]), out.getvalue()

            same = {f"skylos/{name}": name for name in ("a.py", "b.py", "c.py")}
            self.assertEqual(check({**same, "skylos-1.dist-info/METADATA": "x"}), (0, "identical\n"))
            code, text = check({"skylos/a.py": "a.py", "skylos/b.py": "changed", "skylos/d.so": "x"})
            self.assertEqual(code, 1)
            self.assertEqual(text.splitlines(), ["different: skylos/b.py", "not in the wheel: skylos/c.py", "only in the wheel: skylos/d.so"])


if __name__ == "__main__":
    unittest.main()
