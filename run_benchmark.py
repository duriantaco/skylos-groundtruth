#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common import (
    clone_repo_at_commit,
    count_source_loc,
    normalize_scanner_findings,
    sanitized_scanner_env,
    sha256_file,
)
from terraform_hcl import annotate_block_lines

SECURITY_SCANNERS = (
    "skylos", "semgrep", "semgrep_audit", "codeql", "ruff", "bandit", "dlint", "gosec", "bearer", "checkov", "trivy",
)
DEAD_CODE_SCANNERS = ("skylos", "vulture", "ruff_dead", "deadcode", "dead", "pylint_dead", "knip", "go_deadcode")

_ALL_LANGUAGES = frozenset({"python", "typescript", "javascript", "go", "rust", "java", "php", "ruby"})
# Infrastructure-as-code rounds. Only security scanners run on them.
CLOUD_LANGUAGES = frozenset({"terraform"})

SCANNER_SUPPORTED_LANGUAGES: dict[tuple[str, str], frozenset[str]] = {
    ("security", "skylos"): _ALL_LANGUAGES | CLOUD_LANGUAGES,
    ("security", "semgrep"): _ALL_LANGUAGES | CLOUD_LANGUAGES,
    ("security", "semgrep_audit"): _ALL_LANGUAGES | CLOUD_LANGUAGES,
    ("security", "codeql"): frozenset({"python", "typescript", "javascript"}),
    ("security", "ruff"): frozenset({"python"}),
    ("security", "bandit"): frozenset({"python"}),
    ("security", "dlint"): frozenset({"python"}),
    ("security", "gosec"): frozenset({"go"}),
    ("security", "bearer"): frozenset({"python", "typescript", "javascript", "go", "java", "php", "ruby"}),
    ("security", "checkov"): CLOUD_LANGUAGES,
    ("security", "trivy"): CLOUD_LANGUAGES,
    ("dead_code", "skylos"): _ALL_LANGUAGES,
    ("dead_code", "vulture"): frozenset({"python"}),
    ("dead_code", "ruff_dead"): frozenset({"python"}),
    ("dead_code", "deadcode"): frozenset({"python"}),
    ("dead_code", "dead"): frozenset({"python"}),
    ("dead_code", "pylint_dead"): frozenset({"python"}),
    ("dead_code", "knip"): frozenset({"typescript", "javascript"}),
    ("dead_code", "go_deadcode"): frozenset({"go"}),
}

TEXT_OUTPUT_EXIT_CODES: dict[str, tuple[int, ...]] = {
    "vulture": (0, 3),
    "deadcode": (0, 1),
    "dead": (0, 1),
    "dlint": (0, 1),
}
PYLINT_USAGE_ERROR = 32

SCANNER_BINARY_MAP: dict[str, str] = {
    "skylos": "skylos",
    "semgrep": "semgrep",
    "semgrep_audit": "semgrep",
    "codeql": "codeql",
    "ruff": "ruff",
    "ruff_dead": "ruff",
    "bandit": "bandit",
    "dlint": "flake8",
    "gosec": "gosec",
    "bearer": "bearer",
    "checkov": "checkov",
    "trivy": "trivy",
    "vulture": "vulture",
    "deadcode": "deadcode",
    "dead": "dead",
    "pylint_dead": "pylint",
    "knip": "knip",
    "go_deadcode": "deadcode",
}

SCANNER_SCOPES: dict[tuple[str, str], str] = {
    ("security", "skylos"): "Multi-language SAST + secrets (`--danger --secrets --no-dead-code`)",
    ("security", "semgrep"): "Multi-language SAST, Semgrep's default registry ruleset (`p/default`, OSS engine)",
    ("security", "semgrep_audit"): "Multi-language SAST, broad audit ruleset (`p/security-audit`, OSS engine)",
    ("security", "codeql"): (
        "CodeQL `security-extended` suites, Python and JS/TS with `--build-mode=none` "
        "(Go needs a build of the target, which this harness never runs)"
    ),
    ("security", "ruff"): "Python flake8-bandit lint rules (`--select S`)",
    ("security", "bandit"): "Python AST security checks (defaults)",
    ("security", "dlint"): "Python security lint rules (flake8 plugin, `--select=DUO --isolated`)",
    ("security", "gosec"): "Go security checks (`gosec -no-fail -fmt=json ./...`)",
    ("security", "bearer"): "Multi-language SAST (`bearer scan`)",
    ("security", "checkov"): "Infrastructure-as-code checks of every framework Checkov detects (`checkov -d <repo> -o json --quiet`, defaults)",
    ("security", "trivy"): (
        "Misconfiguration checks (`trivy config --format json`) with the checks built into the binary and no network, "
        "so remote Terraform modules are not downloaded"
    ),
    ("dead_code", "skylos"): "Multi-language dead code (default confidence 60, framework-aware)",
    ("dead_code", "vulture"): "Python unused code (`--min-confidence 60`)",
    ("dead_code", "ruff_dead"): "Python unused imports (F401) & locals (F841) only",
    ("dead_code", "deadcode"): "Python unused code (`deadcode . --no-color`, defaults)",
    ("dead_code", "dead"): "Python unused definitions over git-tracked files (`dead`, defaults; no imports)",
    ("dead_code", "pylint_dead"): "Python unused imports only (pylint W0611, empty rcfile, so pylint skips `__init__.py` imports)",
    ("dead_code", "knip"): "TS/JS unused files, exports, types, class/enum members",
    ("dead_code", "go_deadcode"): "Go unreachable functions via RTA (`deadcode -json ./...` in each Go module)",
}

_ECOSYSTEM_LANG_FALLBACK = {
    "pip": "python",
    "npm": "typescript",
    "go": "go",
    "rust": "rust",
    "maven": "java",
    "composer": "php",
    "rubygems": "ruby",
}


def _scanner_version(scanner: str) -> str | None:
    binary_name = SCANNER_BINARY_MAP.get(scanner, scanner)
    binary = shutil.which(binary_name)
    if not binary:
        return None
    if scanner in ("go_deadcode", "gosec"):
        return _go_binary_version(binary, binary_name)
    if scanner == "dead":
        return _python_package_version(binary, "dead")
    if scanner == "codeql":
        version_cmd = [binary, "version", "--format=terse"]
    else:
        version_cmd = [binary, "-version" if scanner == "gosec" else "--version"]
    try:
        proc = subprocess.run(
            version_cmd,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = (proc.stdout or proc.stderr or "").strip()
    first = output.splitlines()[0] if output else "unknown"
    if scanner == "checkov":
        return f"checkov {first}"
    if scanner == "trivy":
        version = first.removeprefix("Version:").strip()
        return f"trivy {version}, checks built into the binary, binary sha256 {sha256_file(Path(binary).resolve())}"
    return first


def _python_package_version(binary_path: str, package: str) -> str:
    """Version of a console script without a --version flag, read with the interpreter its shebang names."""
    try:
        first_line = Path(binary_path).read_text(encoding="utf-8", errors="replace").splitlines()[0]
    except (OSError, IndexError):
        return "unknown"
    interpreter = first_line[2:].strip() if first_line.startswith("#!") else ""
    if not interpreter or not Path(interpreter).exists():
        return "unknown"
    try:
        proc = subprocess.run(
            [interpreter, "-c", f"import importlib.metadata as m; print('{package}', m.version('{package}'))"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return (proc.stdout or "").strip() or "unknown"


def _go_binary_version(binary_path: str, label: str) -> str:
    go_bin = shutil.which("go")
    if go_bin:
        try:
            proc = subprocess.run(
                [go_bin, "version", "-m", binary_path],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            for line in (proc.stdout or "").splitlines():
                stripped = line.strip()
                if stripped.startswith("mod\t"):
                    parts = stripped.split("\t")
                    if len(parts) >= 3:
                        return f"{label} {parts[2]}"
        except (OSError, subprocess.SubprocessError):
            pass
    return f"{label} (installed)"


# Trivy downloads the remote Terraform modules a configuration calls and has no option to stop it. Every proxy points at
# a closed local port and git may use no transport, so those downloads fail and only the checked-out files are read, as for
# every other tool. With --skip-check-update and an empty cache folder Trivy uses the checks built into the binary, so
# the rules are pinned with the binary instead of the newest bundle on the day of the run.
_CLOSED_PROXY = "http://127.0.0.1:9"
TRIVY_NO_NETWORK_ENV: dict[str, str] = {
    **{name: _CLOSED_PROXY for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")},
    "NO_PROXY": "",
    "no_proxy": "",
    "GIT_ALLOW_PROTOCOL": "none",
    "GIT_TERMINAL_PROMPT": "0",
}


def _trivy_command(repo_dir: Path, home: Path) -> tuple[list[str], Path | None, dict[str, str]]:
    """`home` is a fresh folder per run: Trivy's check cache and, through TMPDIR, its module cache start empty."""
    cmd = ["trivy", "config", "--format", "json", "--skip-check-update", "--cache-dir", str(home / "cache"), str(repo_dir)]
    return cmd, None, {**TRIVY_NO_NETWORK_ENV, "TMPDIR": str(home)}


def _security_scanner_command(
    scanner: str,
    repo_dir: Path,
) -> tuple[list[str], Path | None, dict[str, str]]:
    table: dict[str, tuple[list[str], Path | None, dict[str, str]]] = {
        "skylos": (["skylos", str(repo_dir), "--danger", "--secrets", "--no-dead-code", "--format", "json"], None, {}),
        "bandit": (["bandit", "-r", str(repo_dir), "-f", "json", "-q"], None, {}),
        "semgrep": (["semgrep", "scan", "--config", "p/default", "--json", "--quiet", "--metrics=off", str(repo_dir)], None, {}),
        "semgrep_audit": (["semgrep", "scan", "--config", "p/security-audit", "--json", "--quiet", "--metrics=off", str(repo_dir)], None, {}),
        "ruff": (["ruff", "check", "--select", "S", "--output-format", "json", "--isolated", "--no-cache", str(repo_dir)], None, {}),
        "gosec": (["gosec", "-no-fail", "-fmt=json", "./..."], repo_dir, {"CGO_ENABLED": "0"}),
        "bearer": (["bearer", "scan", str(repo_dir), "--format", "json", "--quiet", "--disable-domain-resolution"], None, {}),
        "dlint": (["flake8", "--select=DUO", "--isolated", str(repo_dir)], None, {}),
        "checkov": (["checkov", "-d", str(repo_dir), "-o", "json", "--quiet"], None, {}),
        "trivy": _trivy_command(repo_dir, Path("<TRIVY_HOME>")),
    }
    if scanner not in table:
        raise ValueError(f"Unsupported security scanner {scanner!r}")
    return table[scanner]


def _dead_code_scanner_command(
    scanner: str,
    repo_dir: Path,
) -> tuple[list[str], Path | None, dict[str, str]]:
    table: dict[str, tuple[list[str], Path | None, dict[str, str]]] = {
        "skylos": (["skylos", str(repo_dir), "--format", "json"], None, {}),
        "vulture": (["vulture", str(repo_dir), "--min-confidence", "60"], None, {}),
        "ruff_dead": (["ruff", "check", "--select", "F401,F841", "--output-format", "json", "--isolated", "--no-cache", str(repo_dir)], None, {}),
        "knip": (["knip", "--reporter", "json", "--no-exit-code", "--no-config-hints"], repo_dir, {}),
        "go_deadcode": (["deadcode", "-json", "./..."], repo_dir, {"CGO_ENABLED": "0"}),
        "deadcode": (["deadcode", ".", "--no-color"], repo_dir, {}),
        "dead": (["dead"], repo_dir, {}),
        "pylint_dead": (
            ["pylint", "--rcfile=/dev/null", "--disable=all", "--enable=W0611", "--output-format=json", "--recursive=y", "."],
            repo_dir,
            {},
        ),
    }
    if scanner not in table:
        raise ValueError(f"Unsupported dead-code scanner {scanner!r}")
    return table[scanner]


def _scanner_command(
    category: str,
    scanner: str,
    repo_dir: Path,
) -> tuple[list[str], Path | None, dict[str, str]]:
    if category == "security":
        return _security_scanner_command(scanner, repo_dir)
    if category == "dead_code":
        return _dead_code_scanner_command(scanner, repo_dir)
    raise ValueError(f"Unsupported category {category!r}")


def _command_template(category: str, scanner: str) -> str:
    if category == "security" and scanner == "codeql":
        return (
            "codeql database create <DB> --language=<python|javascript> --build-mode=none "
            "--source-root=<REPO_DIR> --threads=0 && codeql database analyze <DB> "
            "codeql/<lang>-queries:codeql-suites/<lang>-security-extended.qls --format=sarif-latest"
        )
    if category == "dead_code" and scanner == "go_deadcode":
        return "deadcode -json ./...  (run in every directory that has a go.mod)"
    cmd, _, extra_env = _scanner_command(category, scanner, Path("<REPO_DIR>"))
    if category == "security" and scanner == "trivy":
        settings = " ".join(f"{k}={v}" if v else f"{k}=''" for k, v in sorted(extra_env.items()))
        return f"{settings} {' '.join(cmd)}  (<TRIVY_HOME> is a new empty folder for every run)"
    return " ".join(cmd)


def _parse_json_stdout(raw_stdout: str) -> tuple[Any | None, str | None]:
    text = raw_stdout.strip()
    if not text:
        return None, "empty_stdout"
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        obj_start, obj_end = text.find("{"), text.rfind("}")
        arr_start, arr_end = text.find("["), text.rfind("]")
        candidates: list[tuple[int, int]] = []
        if obj_start != -1 and obj_end > obj_start:
            candidates.append((obj_start, obj_end))
        if arr_start != -1 and arr_end > arr_start:
            candidates.append((arr_start, arr_end))
        candidates.sort(key=lambda pair: pair[0])
        parsed = None
        for start, end in candidates:
            try:
                parsed = json.loads(text[start : end + 1])
                break
            except json.JSONDecodeError:
                continue
        if parsed is None:
            return None, "invalid_json_stdout"
    if not isinstance(parsed, (dict, list)):
        return None, "json_root_not_object_or_array"
    return parsed, None


def _case_language(case: dict[str, Any]) -> str:
    lang = str(case.get("language") or "").lower().strip()
    if lang:
        return lang
    eco = str(case.get("ecosystem") or "").lower().strip()
    return _ECOSYSTEM_LANG_FALLBACK.get(eco, "")


_GO_MODULE_SKIP_DIRS = frozenset({".git", "vendor", "testdata", "node_modules", "third_party"})


def go_module_dirs(repo_dir: Path) -> list[Path]:
    modules: list[Path] = []
    for current, dirnames, filenames in os.walk(repo_dir):
        dirnames[:] = sorted(
            d for d in dirnames if d not in _GO_MODULE_SKIP_DIRS and not d.startswith(".")
        )
        if "go.mod" in filenames:
            modules.append(Path(current))
    return modules


def _maybe_download_go_modules(repo_dir: Path, timeout: int) -> None:
    go_bin = shutil.which("go")
    if not go_bin:
        return
    for module_dir in go_module_dirs(repo_dir):
        try:
            subprocess.run(
                [go_bin, "mod", "download"],
                cwd=str(module_dir),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                env=sanitized_scanner_env({"CGO_ENABLED": "0"}),
                timeout=min(timeout, 120),
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue


def _build_error_result(
    scanner: str,
    category: str,
    status: str,
    elapsed: float,
    error: str,
    *,
    exit_code: int | None = None,
    stderr_tail: str = "",
    raw_path: Path | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "scanner": scanner,
        "category": category,
        "status": status,
        "elapsed_seconds": elapsed,
        "exit_code": exit_code,
        "error": error,
        "raw_output_path": str(raw_path) if raw_path else None,
        "finding_count": 0,
        "findings": [],
    }
    if stderr_tail:
        result["stderr_tail"] = stderr_tail
    return result


class _Completed:
    def __init__(self, returncode: int, stdout: str, stderr: str) -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def run_process_group(
    cmd: list[str],
    *,
    cwd: Path | None,
    env: dict[str, str],
    timeout: float,
) -> _Completed:
    """Run a scanner in its own process group and kill the whole group on timeout.

    Scanners fork workers (semgrep-core, CodeQL's JVM, skylos workers); killing
    only the parent leaves them running and slows every later measurement.
    """
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        proc.communicate()
        raise
    finally:
        _kill_group(proc)
    return _Completed(proc.returncode, stdout or "", stderr or "")


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


CODEQL_EXTRACTORS: dict[str, str] = {
    "python": "python",
    "typescript": "javascript",
    "javascript": "javascript",
}
CODEQL_SUITES: dict[str, str] = {
    "python": "codeql/python-queries:codeql-suites/python-security-extended.qls",
    "javascript": "codeql/javascript-queries:codeql-suites/javascript-security-extended.qls",
}


def _run_codeql(
    repo_dir: Path,
    raw_out_path: Path,
    *,
    language: str,
    timeout: int,
) -> dict[str, Any]:
    extractor = CODEQL_EXTRACTORS.get(language)
    if not extractor:
        return _build_error_result(
            "codeql", "security", "skipped_unsupported_language", 0.0, f"codeql_does_not_support_{language}"
        )
    env = sanitized_scanner_env()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="codeql-db-") as tmp:
        db_dir = Path(tmp) / "db"
        sarif_path = Path(tmp) / "results.sarif"
        steps = [
            [
                "codeql", "database", "create", str(db_dir),
                f"--language={extractor}", "--build-mode=none",
                f"--source-root={repo_dir}", "--threads=0", "--overwrite",
            ],
            [
                "codeql", "database", "analyze", str(db_dir), CODEQL_SUITES[extractor],
                "--format=sarif-latest", f"--output={sarif_path}", "--threads=0",
            ],
        ]
        for step in steps:
            remaining = timeout - (time.monotonic() - started)
            if remaining <= 0:
                elapsed = round(time.monotonic() - started, 3)
                return _build_error_result("codeql", "security", "timeout", elapsed, f"timeout_after_{timeout}s")
            try:
                proc = run_process_group(step, cwd=None, env=env, timeout=remaining)
            except subprocess.TimeoutExpired:
                elapsed = round(time.monotonic() - started, 3)
                return _build_error_result("codeql", "security", "timeout", elapsed, f"timeout_after_{timeout}s")
            except OSError as exc:
                elapsed = round(time.monotonic() - started, 3)
                return _build_error_result("codeql", "security", "error", elapsed, str(exc))
            if proc.returncode != 0:
                elapsed = round(time.monotonic() - started, 3)
                return _build_error_result(
                    "codeql", "security", "error", elapsed, f"codeql_exit_{proc.returncode}",
                    exit_code=proc.returncode, stderr_tail=proc.stderr[-500:],
                )
        raw = sarif_path.read_text(encoding="utf-8")
    elapsed = round(time.monotonic() - started, 3)
    raw_out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_out_path.write_text(raw, encoding="utf-8")
    payload, parse_err = _parse_json_stdout(raw)
    if parse_err or not isinstance(payload, dict):
        return _build_error_result(
            "codeql", "security", "error", elapsed, parse_err or "sarif_not_object", raw_path=raw_out_path
        )
    findings = normalize_scanner_findings("codeql", payload, repo_dir, category="security")
    return {
        "scanner": "codeql",
        "category": "security",
        "status": "ok",
        "elapsed_seconds": elapsed,
        "exit_code": 0,
        "error": None,
        "raw_output_path": str(raw_out_path),
        "finding_count": len(findings),
        "findings": [f.to_dict() for f in findings],
    }


def _run_go_deadcode(repo_dir: Path, raw_out_path: Path, *, timeout: int) -> dict[str, Any]:
    """Run deadcode once per Go module; `./...` at a root without go.mod finds nothing."""
    module_dirs = go_module_dirs(repo_dir) or [repo_dir]
    env = sanitized_scanner_env({"CGO_ENABLED": "0"})
    started = time.monotonic()
    packages: list[Any] = []
    other_target: list[str] = []
    for module_dir in module_dirs:
        remaining = timeout - (time.monotonic() - started)
        if remaining <= 0:
            return _build_error_result(
                "go_deadcode", "dead_code", "timeout", round(time.monotonic() - started, 3), f"timeout_after_{timeout}s"
            )
        try:
            proc = run_process_group(["deadcode", "-json", "./..."], cwd=module_dir, env=env, timeout=remaining)
            if proc.returncode != 0:  # cgo is off for every Go tool, and some projects need it on macOS but not on Linux
                again = run_process_group(["deadcode", "-json", "./..."], cwd=module_dir, env={**env, "GOOS": "linux"},
                                          timeout=max(1.0, timeout - (time.monotonic() - started)))
                if again.returncode == 0:
                    proc = again
                    other_target.append(module_dir.relative_to(repo_dir).as_posix() or ".")
        except subprocess.TimeoutExpired:
            return _build_error_result(
                "go_deadcode", "dead_code", "timeout", round(time.monotonic() - started, 3), f"timeout_after_{timeout}s"
            )
        except OSError as exc:
            return _build_error_result("go_deadcode", "dead_code", "error", round(time.monotonic() - started, 3), str(exc))
        if proc.returncode == 0 and (proc.stdout or "").strip() in ("", "null"):
            continue  # deadcode prints `null` when every function is reachable
        payload, parse_err = _parse_json_stdout(proc.stdout or "")
        if parse_err or not isinstance(payload, list):
            rel = module_dir.relative_to(repo_dir).as_posix() or "."
            return _build_error_result(
                "go_deadcode",
                "dead_code",
                "error",
                round(time.monotonic() - started, 3),
                f"{parse_err or 'json_root_not_array'} in module {rel}",
                exit_code=proc.returncode,
                stderr_tail=(proc.stderr or "")[-500:],
            )
        for package in payload:
            for func in package.get("Funcs") or []:
                # deadcode names files relative to the module it ran in
                func["Position"]["File"] = (module_dir / func["Position"]["File"]).relative_to(repo_dir).as_posix()
        packages.extend(payload)
    elapsed = round(time.monotonic() - started, 3)
    raw_out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_out_path.write_text(json.dumps(packages), encoding="utf-8")
    findings = normalize_scanner_findings("go_deadcode", packages, repo_dir, category="dead_code")
    return {
        "scanner": "go_deadcode",
        "category": "dead_code",
        "status": "ok",
        "elapsed_seconds": elapsed,
        "exit_code": 0,
        "error": None,
        "raw_output_path": str(raw_out_path),
        "finding_count": len(findings),
        "findings": [f.to_dict() for f in findings],
        "go_modules": [m.relative_to(repo_dir).as_posix() or "." for m in module_dirs],
        **({"go_modules_analyzed_for_linux": other_target} if other_target else {}),
    }


def run_single_scanner(
    scanner: str,
    repo_dir: Path,
    raw_out_path: Path,
    *,
    category: str = "security",
    timeout: int = 600,
    language: str = "",
) -> dict[str, Any]:
    if category == "security" and scanner == "codeql":
        return _run_codeql(repo_dir, raw_out_path, language=language, timeout=timeout)
    if category == "dead_code" and scanner == "go_deadcode":
        return _run_go_deadcode(repo_dir, raw_out_path, timeout=timeout)
    if category == "security" and scanner == "trivy":
        with tempfile.TemporaryDirectory(prefix="trivy-home-") as home:
            cmd, cwd, extra_env = _trivy_command(repo_dir, Path(home))
            return _run_command(scanner, category, cmd, cwd, extra_env, repo_dir, raw_out_path, timeout)
    cmd, cwd, extra_env = _scanner_command(category, scanner, repo_dir)
    return _run_command(scanner, category, cmd, cwd, extra_env, repo_dir, raw_out_path, timeout)


def _run_command(
    scanner: str,
    category: str,
    cmd: list[str],
    cwd: Path | None,
    extra_env: dict[str, str],
    repo_dir: Path,
    raw_out_path: Path,
    timeout: int,
) -> dict[str, Any]:
    env = sanitized_scanner_env(extra_env)
    started = time.monotonic()
    try:
        proc = run_process_group(cmd, cwd=cwd, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        elapsed = round(time.monotonic() - started, 3)
        return _build_error_result(scanner, category, "timeout", elapsed, f"timeout_after_{timeout}s")
    except OSError as exc:
        elapsed = round(time.monotonic() - started, 3)
        return _build_error_result(scanner, category, "error", elapsed, str(exc))

    elapsed = round(time.monotonic() - started, 3)
    raw_out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_out_path.write_text(proc.stdout or "", encoding="utf-8")

    if scanner in TEXT_OUTPUT_EXIT_CODES:
        if proc.returncode not in TEXT_OUTPUT_EXIT_CODES[scanner]:
            return _build_error_result(
                scanner,
                category,
                "error",
                elapsed,
                f"{scanner}_exit_{proc.returncode}",
                exit_code=proc.returncode,
                stderr_tail=(proc.stderr or "")[-500:],
                raw_path=raw_out_path,
            )
        findings = normalize_scanner_findings(scanner, proc.stdout or "", repo_dir, category=category)
    elif scanner == "pylint_dead" and proc.returncode & PYLINT_USAGE_ERROR:
        return _build_error_result(
            scanner,
            category,
            "error",
            elapsed,
            f"pylint_exit_{proc.returncode}",
            exit_code=proc.returncode,
            stderr_tail=(proc.stderr or "")[-500:],
            raw_path=raw_out_path,
        )
    else:
        payload, parse_err = _parse_json_stdout(proc.stdout or "")
        if parse_err or payload is None:
            if scanner == "knip" and proc.returncode == 0 and not (proc.stdout or "").strip():
                payload = {"files": [], "issues": []}
            else:
                return _build_error_result(
                    scanner,
                    category,
                    "error",
                    elapsed,
                    parse_err or "parse_failed",
                    exit_code=proc.returncode,
                    stderr_tail=(proc.stderr or "")[-500:],
                    raw_path=raw_out_path,
                )
        findings = normalize_scanner_findings(scanner, payload, repo_dir, category=category)

    return {
        "scanner": scanner,
        "category": category,
        "status": "ok",
        "elapsed_seconds": elapsed,
        "exit_code": proc.returncode,
        "error": None,
        "raw_output_path": str(raw_out_path),
        "finding_count": len(findings),
        "findings": [f.to_dict() for f in findings],
    }


def _run_category_scanners_on_repo(
    category: str,
    scanners: list[str],
    language: str,
    case_id: str,
    repo_dir: Path,
    raw_dir: Path,
    timeout: int,
) -> dict[str, Any]:
    runs: dict[str, Any] = {}
    for scanner in scanners:
        supported = SCANNER_SUPPORTED_LANGUAGES.get((category, scanner), _ALL_LANGUAGES)
        if language and language not in supported:
            runs[scanner] = _build_error_result(
                scanner,
                category,
                "skipped_unsupported_language",
                0.0,
                f"{scanner}_does_not_support_{language}",
            )
            print(f"    [{category}] {scanner}: skipped ({language})", flush=True)
            continue
        ext = "txt" if scanner in TEXT_OUTPUT_EXIT_CODES else "json"
        raw_path = raw_dir / category / scanner / f"{case_id}.{ext}"
        run = run_single_scanner(
            scanner,
            repo_dir,
            raw_path,
            category=category,
            timeout=timeout,
            language=language,
        )
        if language in CLOUD_LANGUAGES and run.get("status") == "ok":
            annotate_block_lines(run.get("findings") or [], repo_dir)
        runs[scanner] = run
        print(
            f"    [{category}] {scanner}: {run['status']} in {run['elapsed_seconds']}s "
            f"({run['finding_count']} findings)",
            flush=True,
        )
    return runs


def _evaluate_case(
    case: dict[str, Any],
    *,
    security_scanners: list[str],
    dead_code_scanners: list[str],
    raw_dir: Path,
    timeout: int,
    go_mod_download: bool,
) -> dict[str, Any]:
    case_id = str(case["case_id"])
    repo = str(case["repo"])
    language = _case_language(case)
    track = str(case.get("track") or "")
    commit_sha = str(
        case.get("vulnerable_commit_sha")
        or case.get("parent_commit_sha")
        or case.get("commit_sha")
        or ""
    )
    want_sec = bool(security_scanners) and track in {"cve", "post_release_cve", "repo_fp", "unseen_repo_cohort"}
    want_dc = bool(dead_code_scanners) and track in {"post_release_dead_code_pr", "repo_fp", "unseen_repo_cohort"}

    with tempfile.TemporaryDirectory(prefix=f"bench-{case_id[:24]}-") as tmp:
        repo_dir = Path(tmp) / "repo"
        t0 = time.monotonic()
        try:
            clone_repo_at_commit(repo, commit_sha, repo_dir, timeout=timeout)
        except (subprocess.SubprocessError, ValueError, OSError) as exc:
            print(f"    clone failed ({time.monotonic() - t0:.1f}s): {exc}", flush=True)
            return {
                "case_id": case_id,
                "track": track,
                "repo": repo,
                "language": language,
                "commit_sha": commit_sha,
                "source_loc": 0,
                "checkout_status": "error",
                "checkout_error": str(exc),
                "scanner_runs": {},
                "security_runs": {},
                "dead_code_runs": {},
            }
        source_loc = count_source_loc(repo_dir, language)
        print(f"    cloned in {time.monotonic() - t0:.1f}s ({source_loc} LOC, lang={language or 'mixed'})", flush=True)

        if go_mod_download and language == "go" and (
            ("gosec" in security_scanners and want_sec)
            or ("go_deadcode" in dead_code_scanners and want_dc)
        ):
            _maybe_download_go_modules(repo_dir, timeout)

        security_runs = (
            _run_category_scanners_on_repo(
                "security", security_scanners, language, case_id, repo_dir, raw_dir, timeout
            )
            if want_sec
            else {}
        )
        dead_code_runs = (
            _run_category_scanners_on_repo(
                "dead_code", dead_code_scanners, language, case_id, repo_dir, raw_dir, timeout
            )
            if want_dc
            else {}
        )

    return {
        "case_id": case_id,
        "track": track,
        "repo": repo,
        "language": language,
        "commit_sha": commit_sha,
        "source_loc": source_loc,
        "checkout_status": "ok",
        "checkout_error": None,
        "scanner_runs": security_runs,
        "security_runs": security_runs,
        "dead_code_runs": dead_code_runs,
    }


def runner_info() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "github_runner": os.environ.get("RUNNER_NAME", ""),
        "github_run_id": os.environ.get("GITHUB_RUN_ID", ""),
        "execution_order": "one scanner at a time, same checkout, same machine",
    }


def _resolve_available_scanners(
    requested: list[str],
    allowed: tuple[str, ...],
    category: str,
) -> tuple[list[str], dict[str, str], dict[str, str]]:
    available: list[str] = []
    versions: dict[str, str] = {}
    commands: dict[str, str] = {}
    for scanner in requested:
        if scanner not in allowed:
            raise SystemExit(f"Unsupported {category} scanner: {scanner}")
        ver = _scanner_version(scanner)
        if ver is None:
            print(f"Warning: {category} scanner '{scanner}' not found on PATH; skipping.", file=sys.stderr)
            continue
        available.append(scanner)
        versions[scanner] = ver
        commands[scanner] = _command_template(category, scanner)
    return available, versions, commands


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run split-category (security + dead_code) scanners across a blind benchmark manifest."
    )
    parser.add_argument("manifest", help="Path to manifest.json created by collect_blind_set.py")
    parser.add_argument(
        "--category",
        choices=("all", "security", "dead_code"),
        default="all",
        help="Categories to run (default: all).",
    )
    parser.add_argument(
        "--scanners",
        default="",
        help="Alias for --security-scanners (kept for backward compatibility).",
    )
    parser.add_argument(
        "--security-scanners",
        default="skylos,semgrep,semgrep_audit,codeql,ruff,bandit,gosec",
        help="Comma-separated security scanners.",
    )
    parser.add_argument(
        "--dead-code-scanners",
        default="skylos,vulture,ruff_dead,knip,go_deadcode",
        help="Comma-separated dead-code scanners (default: skylos,vulture,ruff_dead,knip,go_deadcode).",
    )
    parser.add_argument(
        "--out-dir",
        default="results",
        help="Directory for run_results.json and raw unfiltered scanner outputs.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=600,
        help="Per-scanner per-repo timeout in seconds, identical for every tool (default: 600).",
    )
    parser.add_argument(
        "--go-mod-download",
        action="store_true",
        help="Run `go mod download` (CGO_ENABLED=0) on Go repos so gosec/deadcode can resolve modules.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    want_security = args.category in {"all", "security"}
    want_dead_code = args.category in {"all", "dead_code"}

    sec_input = args.scanners or args.security_scanners
    sec_requested = [s.strip() for s in sec_input.split(",") if s.strip()] if want_security else []
    dc_requested = (
        [s.strip() for s in args.dead_code_scanners.split(",") if s.strip()] if want_dead_code else []
    )

    sec_avail, sec_versions, sec_commands = _resolve_available_scanners(
        sec_requested, SECURITY_SCANNERS, "security"
    )
    dc_avail, dc_versions, dc_commands = _resolve_available_scanners(
        dc_requested, DEAD_CODE_SCANNERS, "dead_code"
    )

    if not sec_avail and not dc_avail:
        print("Error: none of the requested scanners are installed on PATH.", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir).resolve()
    raw_dir = out_dir / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)

    started_utc = datetime.now(timezone.utc).isoformat()
    cases: list[dict[str, Any]] = []
    if sec_avail:
        cases.extend(manifest.get("cve_cases") or [])
    if dc_avail:
        cases.extend(manifest.get("dead_code_pr_cases") or [])
    cases.extend(manifest.get("repo_cases") or [])

    results: list[dict[str, Any]] = []
    for idx, case in enumerate(cases, 1):
        print(f"[{idx}/{len(cases)}] {case['case_id']} ({case['repo']}, {case.get('track')})", flush=True)
        results.append(
            _evaluate_case(
                case,
                security_scanners=sec_avail,
                dead_code_scanners=dc_avail,
                raw_dir=raw_dir,
                timeout=args.timeout,
                go_mod_download=args.go_mod_download,
            )
        )

    all_versions = {**dc_versions, **sec_versions}
    payload = {
        "schema_version": 3,
        "runner": runner_info(),
        "timeout_seconds": args.timeout,
        "started_at_utc": started_utc,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_file(manifest_path),
        "blindness_mode": manifest.get("blindness_mode") or "unknown",
        "temporal_cutoff_utc": manifest.get("temporal_cutoff_utc"),
        "pypi_release_proof": manifest.get("pypi_release_proof"),
        "scanners": sec_avail,
        "security_scanners": sec_avail,
        "dead_code_scanners": dc_avail,
        "scanner_versions": all_versions,
        "security_scanner_versions": sec_versions,
        "dead_code_scanner_versions": dc_versions,
        "scanner_commands": {"security": sec_commands, "dead_code": dc_commands},
        "scanner_scopes": {
            "security": {s: SCANNER_SCOPES[("security", s)] for s in sec_avail},
            "dead_code": {s: SCANNER_SCOPES[("dead_code", s)] for s in dc_avail},
        },
        "case_results": results,
    }
    out_file = out_dir / "run_results.json"
    out_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Saved raw results -> {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
