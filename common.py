from __future__ import annotations

import hashlib
import json
import os
import random
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GITHUB_API_BASE = "https://api.github.com"
PYPI_API_BASE = "https://pypi.org/pypi"
_REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_VULTURE_LINE_RE = re.compile(
    r"^(?P<file>.*?):(?P<line>\d+):\s+unused\s+(?P<kind>[a-z_ ]+?)\s+'(?P<symbol>[^']+)'"
    r"(?:\s+\((?P<confidence>\d+)%\s+confidence\))?"
)
_RUFF_SYMBOL_RE = re.compile(r"`(?P<symbol>[^`]+)`")
_DEADCODE_LINE_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):\d+:\s+(?P<code>DC\d+)\s+\w+\s+`(?P<symbol>[^`]+)`"
)
_DEAD_LINE_RE = re.compile(r"^(?P<symbol>\S+) is (?:never read|unused), defined in (?P<file>.+):(?P<line>\d+)$")
_FLAKE8_LINE_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+):\d+:\s+(?P<code>[A-Z]+\d+)\s+(?P<message>.*)$")
_PYLINT_UNUSED_IMPORT_RES = (
    re.compile(r"^Unused import (?P<name>\S+)$"),
    re.compile(r"^Unused (?P<name>\S+) imported from \S+ as (?P<alias>\S+)$"),
    re.compile(r"^Unused (?P<name>\S+) imported as (?P<alias>\S+)$"),
    re.compile(r"^Unused (?P<name>\S+) imported from \S+$"),
)
_DEF_LINE_RE = re.compile(r"^\s*(?:async\s+)?def\s")
_CLASS_LINE_RE = re.compile(r"^\s*class\s")

_SENSITIVE_ENV_PREFIXES = (
    "GITHUB_",
    "GH_",
    "ACTIONS_",
    "AWS_",
    "AZURE_",
    "GCP_",
    "GOOGLE_",
    "OPENAI_",
    "ANTHROPIC_",
    "TYPESAFE_",
    "SKYLOS_CLOUD",
    "NPM_TOKEN",
    "PYPI_",
    "TWINE_",
)

_SENSITIVE_ENV_EXACT = frozenset(
    {
        "GITHUB_TOKEN",
        "GH_TOKEN",
        "NODE_AUTH_TOKEN",
        "DOCKER_PASSWORD",
        "SEMGREP_APP_TOKEN",
    }
)

SKYLOS_DEAD_CODE_BUCKETS: tuple[tuple[str, str], ...] = (
    ("unused_functions", "SKY-U001"),
    ("unused_imports", "SKY-U002"),
    ("unused_classes", "SKY-U004"),
    ("unused_variables", "SKY-U003"),
    ("unused_parameters", "SKY-U006"),
    ("unused_files", "skylos:unused_file"),
    ("unused_exports", "SKY-E004"),
)

SOURCE_EXTENSIONS_BY_LANGUAGE: dict[str, frozenset[str]] = {
    "python": frozenset({".py"}),
    "typescript": frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}),
    "javascript": frozenset({".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}),
    "go": frozenset({".go"}),
    "rust": frozenset({".rs"}),
}
# Infrastructure-as-code languages. Kept apart from the map above, whose union is the fallback for repositories without a
# known language, so adding them does not change source counts or evidence for any existing language.
CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE: dict[str, frozenset[str]] = {
    "terraform": frozenset({".tf", ".tfvars", ".hcl"}),
}

_SKIP_LOC_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        "vendor",
        "dist",
        "build",
        ".venv",
        "venv",
        "__pycache__",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        "target",
    }
)


@dataclass(frozen=True)
class NormalizedFinding:
    scanner: str
    rule_id: str
    file: str
    line: int
    severity: str
    message: str
    category: str = "security"
    symbol: str = ""
    cwes: tuple[str, ...] = ()
    listed: bool = True

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["cwes"] = list(self.cwes)
        if self.listed:
            data.pop("listed")
        return data


def validate_repo_slug(slug: str) -> str:
    cleaned = slug.strip().removesuffix(".git")
    if not _REPO_SLUG_RE.fullmatch(cleaned) or ".." in cleaned:
        raise ValueError(f"Invalid GitHub repository slug: {slug!r}")
    return cleaned


def validate_commit_sha(sha: str) -> str:
    cleaned = sha.strip()
    if not _SHA_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid commit SHA: {sha!r}")
    return cleaned.lower()


def parse_iso_utc(raw: str) -> datetime:
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitized_scanner_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    clean: dict[str, str] = {}
    for key, value in os.environ.items():
        upper = key.upper()
        if upper in _SENSITIVE_ENV_EXACT:
            continue
        if any(upper.startswith(prefix) for prefix in _SENSITIVE_ENV_PREFIXES):
            continue
        clean[key] = value
    clean.update({"CI": "true", "NO_COLOR": "1", "TERM": "dumb"})
    if extra:
        clean.update(extra)
    return clean


def deterministic_sample(items: list[Any], seed_material: str, limit: int) -> list[Any]:
    if limit <= 0 or not items:
        return []
    if len(items) <= limit:
        return list(items)
    digest = hashlib.sha256(seed_material.encode("utf-8")).hexdigest()
    rng = random.Random(int(digest[:16], 16))
    indices = sorted(rng.sample(range(len(items)), limit))
    return [items[i] for i in indices]


def count_source_loc(repo_root: Path, language: str = "") -> int:
    lang = language.lower().strip()
    if lang in CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE:
        exts = CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE[lang]
    elif lang in SOURCE_EXTENSIONS_BY_LANGUAGE:
        exts = SOURCE_EXTENSIONS_BY_LANGUAGE[lang]
    else:
        exts = frozenset().union(*SOURCE_EXTENSIONS_BY_LANGUAGE.values())
    total = 0
    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in _SKIP_LOC_DIRS and not d.startswith(".")]
        for filename in files:
            path = Path(root) / filename
            if path.suffix.lower() not in exts:
                continue
            try:
                if path.stat().st_size > 2_000_000:
                    continue
                with path.open("r", encoding="utf-8", errors="ignore") as handle:
                    total += sum(1 for line in handle if line.strip())
            except OSError:
                continue
    return total


class TransientAPIError(RuntimeError):
    """A rate limit, server error or network failure.

    Collection stops on these instead of recording an exclusion, so a flaky
    network cannot silently shrink the sample.
    """


_LINK_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')
_TRANSIENT_ATTEMPTS = 4


def _is_transient_http_error(code: int, body: str, headers: Any) -> bool:
    if code == 429 or code >= 500:
        return True
    if code == 403:
        remaining = str((headers or {}).get("X-RateLimit-Remaining", "")).strip()
        lowered = body.lower()
        return remaining == "0" or "rate limit" in lowered or "abuse" in lowered
    return False


def _retry_delay_seconds(headers: Any, attempt: int) -> float:
    retry_after = str((headers or {}).get("Retry-After", "")).strip()
    if retry_after.isdigit():
        return min(float(retry_after), 120.0)
    reset = str((headers or {}).get("X-RateLimit-Reset", "")).strip()
    if reset.isdigit():
        wait = float(reset) - time.time() + 1.0
        if 0.0 < wait <= 120.0:
            return wait
    return min(2.0**attempt * 5.0, 60.0)


def _http_get(url: str, headers: dict[str, str], timeout: int = 30) -> tuple[Any, dict[str, str]]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.netloc not in {"api.github.com", "pypi.org"}:
        raise ValueError(f"Refusing request to untrusted host: {url!r}")
    last_error = ""
    for attempt in range(_TRANSIENT_ATTEMPTS):
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                return payload, dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            if not _is_transient_http_error(exc.code, body, exc.headers):
                raise RuntimeError(f"HTTP {exc.code} for {url}: {body}") from exc
            last_error = f"HTTP {exc.code} for {url}: {body}"
            delay = _retry_delay_seconds(exc.headers, attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_error = f"network error for {url}: {exc}"
            delay = _retry_delay_seconds(None, attempt)
        if attempt + 1 < _TRANSIENT_ATTEMPTS:
            time.sleep(delay)
    raise TransientAPIError(last_error)


def _http_get_json(url: str, headers: dict[str, str], timeout: int = 30) -> Any:
    payload, _ = _http_get(url, headers, timeout)
    return payload


def _github_headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "skylos-live-bench",
    }
    auth_token = token if token is not None else os.environ.get("GITHUB_TOKEN", "")
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    return headers


def _github_url(path: str, params: dict[str, Any] | None) -> str:
    if not path.startswith("/"):
        raise ValueError(f"GitHub API path must start with '/': {path!r}")
    query = urllib.parse.urlencode(params or {}, doseq=True)
    return f"{GITHUB_API_BASE}{path}" + (f"?{query}" if query else "")


def github_get_json(
    path: str,
    params: dict[str, Any] | None = None,
    *,
    token: str | None = None,
    timeout: int = 30,
) -> Any:
    return _http_get_json(_github_url(path, params), headers=_github_headers(token), timeout=timeout)


def github_get_all(
    path: str,
    params: dict[str, Any] | None = None,
    *,
    max_items: int,
    items_key: str | None = None,
    token: str | None = None,
    timeout: int = 30,
) -> list[Any]:
    """Follow rel="next" links until exhausted.

    Raises when more than ``max_items`` exist, so a sample is never truncated
    without the caller knowing.
    """
    url: str | None = _github_url(path, params)
    headers = _github_headers(token)
    collected: list[Any] = []
    while url:
        payload, resp_headers = _http_get(url, headers, timeout)
        page = payload.get(items_key) if items_key and isinstance(payload, dict) else payload
        if not isinstance(page, list):
            raise RuntimeError(f"Unexpected non-list page from {url}")
        collected.extend(page)
        if len(collected) > max_items:
            raise RuntimeError(
                f"More than {max_items} items from {path}; raise the cap or narrow the window"
            )
        link = str(resp_headers.get("Link") or resp_headers.get("link") or "")
        match = _LINK_NEXT_RE.search(link)
        url = match.group(1) if match else None
    return collected


def fetch_pypi_release_info(package: str, version: str) -> dict[str, Any]:
    safe_pkg = urllib.parse.quote(package.strip(), safe="")
    safe_ver = urllib.parse.quote(version.strip(), safe="")
    url = f"{PYPI_API_BASE}/{safe_pkg}/{safe_ver}/json"
    payload = _http_get_json(url, headers={"User-Agent": "skylos-live-bench"})
    urls = payload.get("urls") or []
    timestamps: list[str] = []
    artifacts: list[dict[str, str]] = []
    for item in urls:
        ts = item.get("upload_time_iso_8601")
        if isinstance(ts, str) and ts:
            timestamps.append(ts)
        digests = item.get("digests") or {}
        if isinstance(item.get("filename"), str) and isinstance(digests.get("sha256"), str):
            artifacts.append(
                {
                    "filename": item["filename"],
                    "packagetype": str(item.get("packagetype", "")),
                    "sha256": digests["sha256"],
                    "upload_time_iso_8601": str(ts or ""),
                }
            )
    if not timestamps:
        raise RuntimeError(f"PyPI release {package}=={version} has no upload timestamps")
    latest_upload = max(timestamps, key=parse_iso_utc)
    return {
        "package": package,
        "version": version,
        "published_at_utc": latest_upload,
        "artifacts": artifacts,
    }


def _git_safe_cmd(cwd: Path, *args: str) -> list[str]:
    return [
        "git",
        "-C",
        str(cwd),
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "core.symlinks=false",
        "-c",
        "submodule.recurse=false",
        "-c",
        "protocol.ext.allow=never",
        *args,
    ]


def clone_repo_at_commit(
    repo_slug: str,
    commit_sha: str,
    dest_dir: Path,
    *,
    timeout: int = 120,
) -> Path:
    slug = validate_repo_slug(repo_slug)
    sha = validate_commit_sha(commit_sha)
    dest_dir.mkdir(parents=True, exist_ok=True)
    remote_url = f"https://github.com/{slug}.git"
    env = sanitized_scanner_env(
        {"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    )
    for args, step_timeout in (
        (("init", "-q"), 30),
        (("remote", "add", "origin", "--", remote_url), 30),
        (("fetch", "--depth", "1", "origin", sha), timeout),
        (("checkout", "--detach", "-q", "FETCH_HEAD"), 60),
    ):
        subprocess.run(
            _git_safe_cmd(dest_dir, *args),
            check=True,
            env=env,
            timeout=step_timeout,
            capture_output=True,
            text=True,
        )
    return dest_dir


def normalize_relative_path(raw_path: str, repo_root: Path) -> str:
    if not raw_path:
        return ""
    candidate = Path(raw_path)
    if candidate.is_absolute():
        try:
            rel = candidate.resolve().relative_to(repo_root.resolve())
            return rel.as_posix()
        except ValueError:
            pass
    cleaned = raw_path.replace("\\", "/")
    while cleaned.startswith("./") or cleaned.startswith("/"):
        cleaned = cleaned[1:] if cleaned.startswith("/") else cleaned[2:]
    return cleaned


def _parse_int_line(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return max(value, 0)
    if isinstance(value, str):
        first = value.split("-", 1)[0].strip()
        if first.isdigit():
            return int(first)
    return 0


def _extract_cwe_ids(raw: Any) -> tuple[str, ...]:
    found: list[str] = []
    if isinstance(raw, str):
        items = [raw]
    elif isinstance(raw, (list, tuple)):
        items = list(raw)
    elif isinstance(raw, dict):
        items = [str(raw.get("id") or raw.get("cwe_id") or "")]
    else:
        items = []
    for item in items:
        for match in re.findall(r"CWE-\d+", str(item).upper()):
            if match not in found:
                found.append(match)
        if not found and str(item).strip().isdigit():
            found.append(f"CWE-{str(item).strip()}")
    return tuple(found)


_SARIF_CWE_TAG_RE = re.compile(r"cwe[-/](\d+)$", re.IGNORECASE)


def _sarif_rule_cwes(run: dict[str, Any]) -> dict[str, tuple[str, ...]]:
    tool = run.get("tool") if isinstance(run.get("tool"), dict) else {}
    components = [tool.get("driver") or {}]
    components.extend(tool.get("extensions") or [])
    mapping: dict[str, tuple[str, ...]] = {}
    for component in components:
        if not isinstance(component, dict):
            continue
        for rule in component.get("rules") or []:
            if not isinstance(rule, dict) or not rule.get("id"):
                continue
            tags = ((rule.get("properties") or {}).get("tags")) or []
            cwes: list[str] = []
            for tag in tags:
                match = _SARIF_CWE_TAG_RE.search(str(tag))
                if match:
                    cwe = f"CWE-{int(match.group(1))}"
                    if cwe not in cwes:
                        cwes.append(cwe)
            mapping[str(rule["id"])] = tuple(cwes)
    return mapping


def normalize_skylos_findings(
    payload: dict[str, Any],
    repo_root: Path,
    *,
    buckets: tuple[str, ...] = ("danger", "secrets"),
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for bucket in buckets:
        items = payload.get(bucket) or []
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            rule_id = str(item.get("rule_id") or "").strip()
            file_path = normalize_relative_path(str(item.get("file") or ""), repo_root)
            line = _parse_int_line(item.get("line"))
            if not rule_id or not file_path:
                continue
            listing = item.get("listing")
            findings.append(
                NormalizedFinding(
                    scanner="skylos",
                    rule_id=rule_id,
                    file=file_path,
                    line=line,
                    severity=str(item.get("severity") or "MEDIUM").upper(),
                    message=str(item.get("message") or "").strip(),
                    category=bucket,
                    cwes=_extract_cwe_ids(item.get("cwe") or item.get("cwes")),
                    listed=not (isinstance(listing, dict) and listing.get("listed") is False),
                )
            )
    return findings


def normalize_skylos_dead_code_findings(
    payload: dict[str, Any],
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for bucket, default_rule in SKYLOS_DEAD_CODE_BUCKETS:
        items = payload.get(bucket) or []
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            file_path = normalize_relative_path(str(item.get("file") or ""), repo_root)
            if not file_path:
                continue
            symbol = str(
                item.get("simple_name") or item.get("name") or Path(file_path).name
            ).strip()
            line = _parse_int_line(item.get("line"))
            rule_id = str(item.get("rule_id") or default_rule).strip()
            message = str(item.get("message") or f"{bucket}: {symbol}").strip()
            findings.append(
                NormalizedFinding(
                    scanner="skylos",
                    rule_id=rule_id,
                    file=file_path,
                    line=line,
                    severity="LOW",
                    message=message,
                    category="dead_code",
                    symbol=symbol,
                )
            )
    return findings


def normalize_bandit_findings(
    payload: dict[str, Any],
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("test_id") or "").strip()
        file_path = normalize_relative_path(str(item.get("filename") or ""), repo_root)
        line = _parse_int_line(item.get("line_number"))
        if not rule_id or not file_path:
            continue
        findings.append(
            NormalizedFinding(
                scanner="bandit",
                rule_id=rule_id,
                file=file_path,
                line=line,
                severity=str(item.get("issue_severity") or "MEDIUM").upper(),
                message=str(item.get("issue_text") or "").strip(),
                category="security",
                cwes=_extract_cwe_ids(item.get("issue_cwe")),
            )
        )
    return findings


def normalize_semgrep_findings(
    payload: dict[str, Any],
    repo_root: Path,
    *,
    scanner_name: str = "semgrep",
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    sev_map = {"ERROR": "HIGH", "WARNING": "MEDIUM", "INFO": "LOW"}
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("check_id") or "").strip()
        file_path = normalize_relative_path(str(item.get("path") or ""), repo_root)
        start = item.get("start") or {}
        extra = item.get("extra") or {}
        metadata = extra.get("metadata") if isinstance(extra, dict) else {}
        line = _parse_int_line(start.get("line"))
        if not rule_id or not file_path:
            continue
        raw_sev = str(extra.get("severity") or "WARNING").upper()
        cwes = _extract_cwe_ids(metadata.get("cwe") if isinstance(metadata, dict) else None)
        findings.append(
            NormalizedFinding(
                scanner=scanner_name,
                rule_id=rule_id,
                file=file_path,
                line=line,
                severity=sev_map.get(raw_sev, raw_sev),
                message=str(extra.get("message") or "").strip(),
                category="security",
                cwes=cwes,
            )
        )
    return findings


def normalize_ruff_findings(
    payload: Any,
    repo_root: Path,
    *,
    scanner_name: str = "ruff",
    category: str = "security",
) -> list[NormalizedFinding]:
    items = payload if isinstance(payload, list) else payload.get("results") or []
    findings: list[NormalizedFinding] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("code") or "").strip()
        file_path = normalize_relative_path(str(item.get("filename") or ""), repo_root)
        loc = item.get("location") or {}
        line = _parse_int_line(loc.get("row"))
        if not rule_id or not file_path:
            continue
        message = str(item.get("message") or "").strip()
        symbol = ""
        if category == "dead_code":
            match = _RUFF_SYMBOL_RE.search(message)
            if match:
                symbol = match.group("symbol").split(".")[-1].strip()
        findings.append(
            NormalizedFinding(
                scanner=scanner_name,
                rule_id=rule_id,
                file=file_path,
                line=line,
                severity="LOW" if category == "dead_code" else "MEDIUM",
                message=message,
                category=category,
                symbol=symbol,
            )
        )
    return findings


def normalize_gosec_findings(
    payload: dict[str, Any],
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for item in payload.get("Issues") or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("rule_id") or "").strip()
        file_path = normalize_relative_path(str(item.get("file") or ""), repo_root)
        line = _parse_int_line(item.get("line"))
        if not rule_id or not file_path:
            continue
        findings.append(
            NormalizedFinding(
                scanner="gosec",
                rule_id=rule_id,
                file=file_path,
                line=line,
                severity=str(item.get("severity") or "MEDIUM").upper(),
                message=str(item.get("details") or "").strip(),
                category="security",
                cwes=_extract_cwe_ids(item.get("cwe")),
            )
        )
    return findings


def normalize_bearer_findings(
    payload: dict[str, Any],
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for sev_key in ("critical", "high", "medium", "low", "warning"):
        items = payload.get(sev_key) or []
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            rule_id = str(item.get("id") or "").strip()
            file_path = normalize_relative_path(
                str(item.get("filename") or item.get("full_filename") or ""),
                repo_root,
            )
            line = _parse_int_line(item.get("line_number"))
            if not rule_id or not file_path:
                continue
            findings.append(
                NormalizedFinding(
                    scanner="bearer",
                    rule_id=rule_id,
                    file=file_path,
                    line=line,
                    severity=sev_key.upper(),
                    message=str(item.get("title") or "").strip(),
                    category="security",
                    cwes=_extract_cwe_ids(item.get("cwe_ids")),
                )
            )
    return findings


def normalize_sarif_findings(
    scanner: str,
    payload: dict[str, Any],
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    sev_map = {"error": "HIGH", "warning": "MEDIUM", "note": "LOW"}
    for run in payload.get("runs") or []:
        if not isinstance(run, dict):
            continue
        rule_cwes = _sarif_rule_cwes(run)
        for item in run.get("results") or []:
            if not isinstance(item, dict):
                continue
            rule_id = str(item.get("ruleId") or "").strip()
            locs = item.get("locations") or []
            if not rule_id or not locs:
                continue
            phys = (locs[0].get("physicalLocation") or {}) if isinstance(locs[0], dict) else {}
            uri = str((phys.get("artifactLocation") or {}).get("uri") or "")
            line = _parse_int_line((phys.get("region") or {}).get("startLine"))
            file_path = normalize_relative_path(uri, repo_root)
            if not file_path:
                continue
            level = str(item.get("level") or "warning").lower()
            msg = str((item.get("message") or {}).get("text") or "").strip()
            findings.append(
                NormalizedFinding(
                    scanner=scanner,
                    rule_id=rule_id,
                    file=file_path,
                    line=line,
                    severity=sev_map.get(level, "MEDIUM"),
                    message=msg,
                    category="security",
                    cwes=rule_cwes.get(rule_id, ()),
                )
            )
    return findings


def _checkov_path(item: dict[str, Any], repo_root: Path) -> str:
    """Checkov gives an absolute path and one relative to the scanned folder with a leading slash; prefer the first when
    it lies inside the checkout."""
    absolute = str(item.get("file_abs_path") or "")
    if absolute:
        try:
            return Path(absolute).resolve().relative_to(repo_root.resolve()).as_posix()
        except (OSError, ValueError):
            pass
    return normalize_relative_path(str(item.get("file_path") or ""), repo_root)


def normalize_checkov_findings(payload: Any, repo_root: Path) -> list[NormalizedFinding]:
    """Failed checks of every framework Checkov ran. Its JSON is one report per framework (a list), a single report (an
    object), or a bare summary object when it found nothing to scan. The line is the first line of the reported range:
    the resource block for configuration checks, the secret's line for secret checks, 0 when Checkov gives none."""
    reports = payload if isinstance(payload, list) else [payload]
    findings: list[NormalizedFinding] = []
    for report in reports:
        if not isinstance(report, dict):
            continue
        results = report.get("results") or {}
        if not isinstance(results, dict):
            continue
        for item in results.get("failed_checks") or []:
            if not isinstance(item, dict):
                continue
            rule_id = str(item.get("check_id") or "").strip()
            file_path = _checkov_path(item, repo_root)
            if not rule_id or not file_path:
                continue
            span = item.get("file_line_range")
            line = _parse_int_line(span[0]) if isinstance(span, list) and span else 0
            findings.append(
                NormalizedFinding(
                    scanner="checkov",
                    rule_id=rule_id,
                    file=file_path,
                    line=line,
                    severity=str(item.get("severity") or "UNKNOWN").upper(),
                    message=str(item.get("check_name") or "").strip(),
                    category="security",
                )
            )
    return findings


def normalize_trivy_findings(payload: dict[str, Any], repo_root: Path) -> list[NormalizedFinding]:
    """Failed misconfiguration checks from `trivy config`. Target is the file, relative to the scanned folder; the line is
    where Trivy places the cause: the offending attribute when it is written, otherwise the start of the resource."""
    findings: list[NormalizedFinding] = []
    for result in payload.get("Results") or []:
        if not isinstance(result, dict):
            continue
        file_path = normalize_relative_path(str(result.get("Target") or ""), repo_root)
        if not file_path:
            continue
        for item in result.get("Misconfigurations") or []:
            if not isinstance(item, dict) or str(item.get("Status") or "FAIL").upper() != "FAIL":
                continue
            rule_id = str(item.get("ID") or item.get("AVDID") or "").strip()
            if not rule_id:
                continue
            cause = item.get("CauseMetadata") or {}
            title = str(item.get("Title") or "").strip()
            detail = str(item.get("Message") or "").strip()
            message = f"{title}: {detail}" if title and detail and detail != title else (title or detail)
            findings.append(
                NormalizedFinding(
                    scanner="trivy",
                    rule_id=rule_id,
                    file=file_path,
                    line=_parse_int_line(cause.get("StartLine") if isinstance(cause, dict) else None),
                    severity=str(item.get("Severity") or "UNKNOWN").upper(),
                    message=message,
                    category="security",
                )
            )
    return findings


def normalize_vulture_findings(
    raw_text: str,
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for raw_line in (raw_text or "").splitlines():
        match = _VULTURE_LINE_RE.match(raw_line.strip())
        if not match:
            continue
        file_path = normalize_relative_path(match.group("file"), repo_root)
        line = _parse_int_line(match.group("line"))
        kind = match.group("kind").strip()
        symbol = match.group("symbol").strip()
        if not file_path or not symbol:
            continue
        findings.append(
            NormalizedFinding(
                scanner="vulture",
                rule_id=f"vulture:{kind.replace(' ', '_')}",
                file=file_path,
                line=line,
                severity="LOW",
                message=raw_line.strip(),
                category="dead_code",
                symbol=symbol,
            )
        )
    return findings


def normalize_deadcode_findings(raw_text: str, repo_root: Path) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for raw_line in (raw_text or "").splitlines():
        match = _DEADCODE_LINE_RE.match(raw_line.strip())
        if not match:
            continue
        file_path = normalize_relative_path(match.group("file"), repo_root)
        if not file_path:
            continue
        findings.append(
            NormalizedFinding(
                scanner="deadcode",
                rule_id=match.group("code"),
                file=file_path,
                line=_parse_int_line(match.group("line")),
                severity="LOW",
                message=raw_line.strip(),
                category="dead_code",
                symbol=match.group("symbol").strip(),
            )
        )
    return findings


def _definition_kind_at(repo_root: Path, file_path: str, line: int) -> str:
    """`dead` does not say what kind of name it reports; read it from the reported source line."""
    try:
        lines = (repo_root / file_path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "name"
    text = lines[line - 1] if 0 < line <= len(lines) else ""
    if _DEF_LINE_RE.match(text):
        return "function"
    if _CLASS_LINE_RE.match(text):
        return "class"
    return "name"


def normalize_dead_findings(raw_text: str, repo_root: Path) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for raw_line in (raw_text or "").splitlines():
        match = _DEAD_LINE_RE.match(raw_line.strip())
        if not match:
            continue
        file_path = normalize_relative_path(match.group("file"), repo_root)
        if not file_path:
            continue
        line = _parse_int_line(match.group("line"))
        findings.append(
            NormalizedFinding(
                scanner="dead",
                rule_id=f"dead:{_definition_kind_at(repo_root, file_path, line)}",
                file=file_path,
                line=line,
                severity="LOW",
                message=raw_line.strip(),
                category="dead_code",
                symbol=match.group("symbol").strip(),
            )
        )
    return findings


def normalize_pylint_unused_import_findings(payload: Any, repo_root: Path) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or item.get("message-id") != "W0611":
            continue
        file_path = normalize_relative_path(str(item.get("path") or ""), repo_root)
        message = str(item.get("message") or "").strip()
        symbol = ""
        for pattern in _PYLINT_UNUSED_IMPORT_RES:
            match = pattern.match(message)
            if match:
                symbol = (match.groupdict().get("alias") or match.group("name")).strip()
                break
        if not file_path or not symbol:
            continue
        findings.append(
            NormalizedFinding(
                scanner="pylint_dead",
                rule_id="W0611",
                file=file_path,
                line=_parse_int_line(item.get("line")),
                severity="LOW",
                message=message,
                category="dead_code",
                symbol=symbol,
            )
        )
    return findings


def normalize_dlint_findings(raw_text: str, repo_root: Path) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for raw_line in (raw_text or "").splitlines():
        match = _FLAKE8_LINE_RE.match(raw_line.strip())
        if not match or not match.group("code").startswith("DUO"):
            continue
        file_path = normalize_relative_path(match.group("file"), repo_root)
        if not file_path:
            continue
        findings.append(
            NormalizedFinding(
                scanner="dlint",
                rule_id=match.group("code"),
                file=file_path,
                line=_parse_int_line(match.group("line")),
                severity="MEDIUM",
                message=match.group("message").strip(),
                category="security",
            )
        )
    return findings


def _append_knip_issue_entries(
    findings: list[NormalizedFinding],
    file_path: str,
    issue_key: str,
    entries: Any,
) -> None:
    if not isinstance(entries, list):
        return
    for entry in entries:
        if isinstance(entry, str) and entry.strip():
            symbol, line = entry.strip(), 0
        elif isinstance(entry, dict):
            symbol = str(entry.get("name") or entry.get("symbol") or "").strip()
            line = _parse_int_line(entry.get("line"))
        else:
            continue
        if not symbol:
            continue
        findings.append(
            NormalizedFinding(
                scanner="knip",
                rule_id=f"knip:{issue_key}",
                file=file_path,
                line=line,
                severity="LOW",
                message=f"unused {issue_key}: {symbol}",
                category="dead_code",
                symbol=symbol,
            )
        )


def normalize_knip_findings(
    payload: dict[str, Any],
    repo_root: Path,
) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    for unused_file in payload.get("files") or []:
        if not isinstance(unused_file, str):
            continue
        file_path = normalize_relative_path(unused_file, repo_root)
        if not file_path:
            continue
        findings.append(
            NormalizedFinding(
                scanner="knip",
                rule_id="knip:unused_file",
                file=file_path,
                line=1,
                severity="LOW",
                message=f"unused file: {file_path}",
                category="dead_code",
                symbol=Path(file_path).name,
            )
        )

    code_issue_keys = ("exports", "nsExports", "types", "nsTypes", "classMembers", "enumMembers")
    for issue in payload.get("issues") or []:
        if not isinstance(issue, dict):
            continue
        file_path = normalize_relative_path(str(issue.get("file") or ""), repo_root)
        if not file_path:
            continue
        for key in code_issue_keys:
            raw_bucket = issue.get(key)
            if isinstance(raw_bucket, dict):
                for nested in raw_bucket.values():
                    _append_knip_issue_entries(findings, file_path, key, nested)
            else:
                _append_knip_issue_entries(findings, file_path, key, raw_bucket)
    return findings


def normalize_go_deadcode_findings(
    payload: Any,
    repo_root: Path,
) -> list[NormalizedFinding]:
    packages = payload if isinstance(payload, list) else []
    findings: list[NormalizedFinding] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        for func in pkg.get("Funcs") or []:
            if not isinstance(func, dict):
                continue
            name = str(func.get("Name") or "").strip()
            pos = func.get("Position") or {}
            file_path = normalize_relative_path(str(pos.get("File") or ""), repo_root)
            line = _parse_int_line(pos.get("Line"))
            if not name or not file_path:
                raise ValueError(f"go deadcode entry without a name or file: {func!r}")
            simple_name = name.split(".")[-1].strip()
            findings.append(
                NormalizedFinding(
                    scanner="go_deadcode",
                    rule_id="go_deadcode:unreachable_func",
                    file=file_path,
                    line=line,
                    severity="LOW",
                    message=f"unreachable func: {name}",
                    category="dead_code",
                    symbol=simple_name,
                )
            )
    return findings


def normalize_scanner_findings(
    scanner: str,
    payload: Any,
    repo_root: Path,
    *,
    category: str = "security",
) -> list[NormalizedFinding]:
    if category == "dead_code":
        if scanner == "skylos":
            return normalize_skylos_dead_code_findings(payload, repo_root)
        if scanner == "vulture":
            return normalize_vulture_findings(str(payload), repo_root)
        if scanner == "ruff_dead":
            return normalize_ruff_findings(
                payload, repo_root, scanner_name="ruff_dead", category="dead_code"
            )
        if scanner == "deadcode":
            return normalize_deadcode_findings(str(payload), repo_root)
        if scanner == "dead":
            return normalize_dead_findings(str(payload), repo_root)
        if scanner == "pylint_dead":
            return normalize_pylint_unused_import_findings(payload, repo_root)
        if scanner == "knip":
            return normalize_knip_findings(payload, repo_root)
        if scanner == "go_deadcode":
            return normalize_go_deadcode_findings(payload, repo_root)
        raise ValueError(f"Unsupported dead-code scanner: {scanner!r}")

    if scanner == "skylos":
        return normalize_skylos_findings(payload, repo_root)
    if scanner == "bandit":
        return normalize_bandit_findings(payload, repo_root)
    if scanner == "dlint":
        return normalize_dlint_findings(str(payload), repo_root)
    if scanner in {"semgrep", "semgrep_audit"}:
        return normalize_semgrep_findings(payload, repo_root, scanner_name=scanner)
    if scanner == "ruff":
        return normalize_ruff_findings(payload, repo_root, scanner_name="ruff", category="security")
    if scanner == "gosec":
        return normalize_gosec_findings(payload, repo_root)
    if scanner == "bearer":
        return normalize_bearer_findings(payload, repo_root)
    if scanner == "codeql":
        return normalize_sarif_findings("codeql", payload, repo_root)
    if scanner == "checkov":
        return normalize_checkov_findings(payload, repo_root)
    if scanner == "trivy":
        return normalize_trivy_findings(payload, repo_root)
    raise ValueError(f"Unsupported security scanner: {scanner!r}")
