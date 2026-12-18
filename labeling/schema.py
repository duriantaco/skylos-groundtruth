from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Iterable

DEAD_CODE = "dead_code"
SECURITY = "security"
CATEGORIES = (DEAD_CODE, SECURITY)

LABELS_BY_CATEGORY: dict[str, tuple[str, ...]] = {
    DEAD_CODE: ("dead", "alive", "test_only", "unsure"),
    SECURITY: ("true_positive", "false_positive", "unsure"),
}
POSITIVE_LABEL = {DEAD_CODE: "dead", SECURITY: "true_positive"}
NEGATIVE_LABEL = {DEAD_CODE: "alive", SECURITY: "false_positive"}
UNSURE = "unsure"

KINDS = (
    "function",
    "method",
    "class",
    "import",
    "variable",
    "parameter",
    "attribute",
    "file",
    "export",
    "type",
    "other",
)
UNSPECIFIED_FAMILY = "unspecified"

_COMMON_PACKET_FIELDS = (
    "item_id",
    "category",
    "language",
    "repo",
    "commit_sha",
    "file",
    "line",
    "claim",
    "permalink",
)
PACKET_FIELDS: dict[str, frozenset[str]] = {
    DEAD_CODE: frozenset(_COMMON_PACKET_FIELDS + ("kind", "symbol")),
    SECURITY: frozenset(_COMMON_PACKET_FIELDS + ("family",)),
}

ITEM_ID_RE = re.compile(r"^[0-9a-f]{12}$")
MAX_REASON_WORDS = 60
MAX_CITED_LINES = 12

FAMILY_DESCRIPTIONS: dict[str, str] = {
    "sql_injection": "SQL injection (CWE-89): data an attacker can influence is built into a SQL query without parameterization",
    "command_injection": "OS command injection (CWE-78): data an attacker can influence reaches a shell or process command",
    "code_injection": "code injection (CWE-94): data an attacker can influence is evaluated or executed as code",
    "path_traversal": "path traversal (CWE-22): data an attacker can influence controls a file path outside the intended location",
    "xss": "cross-site scripting (CWE-79): data an attacker can influence is written into HTML or script without escaping",
    "ssrf": "server-side request forgery (CWE-918): data an attacker can influence controls where a server-side request goes",
    "deserialization": "unsafe deserialization (CWE-502): data from outside the trust boundary is loaded with a format that can build arbitrary objects or run code",
    "open_redirect": "open redirect (CWE-601): data an attacker can influence controls a redirect target",
    "xxe": "XML external entity processing (CWE-611): XML from outside the trust boundary is parsed with external entities or DTDs enabled",
    "ldap_injection": "LDAP injection (CWE-90): data an attacker can influence is built into an LDAP query without escaping",
    "xpath_injection": "XPath injection (CWE-643): data an attacker can influence is built into an XPath query without escaping",
    "ssti": "server-side template injection (CWE-1336): data an attacker can influence is used as template source",
    "auth_bypass": "missing or bypassable authentication or authorization (CWE-287/862/863), including tokens or signatures that are not verified",
    "tls_verification": "disabled or broken TLS certificate or host verification (CWE-295) on real network traffic",
    "weak_crypto": "weak or broken cryptography (CWE-327) used for a security purpose",
    "weak_hash": "a weak hash such as MD5 or SHA-1 (CWE-328) used for a security purpose",
    "weak_random": "a non-cryptographic random generator used for a security-sensitive value (CWE-330)",
    "hardcoded_secret": "a hard-coded real secret or credential (CWE-798)",
    "prototype_pollution": "prototype pollution (CWE-1321): data an attacker can influence sets properties on a shared object prototype",
    # Families of infrastructure-as-code claims (see cloud_families.py).
    "public_exposure": "the resource can be reached or read from the public internet or by anyone: public network access, a public IP, ingress open to all addresses, a public ACL or policy, or anonymous access",
    "unrestricted_egress": "outbound traffic from the resource is allowed to any address and port",
    "network_segmentation": "network access to or between resources is not limited by a network policy, security group, network rule, virtual network or firewall, so more systems can connect than need to",
    "excessive_privilege": "an identity, role or policy grants more permissions than its use needs: wildcard actions or resources, administrator or owner rights, privilege escalation paths, or a trust that lets too many principals assume it",
    "missing_encryption_at_rest": "stored data (disks, databases, buckets, queues, caches, snapshots or secrets) is not encrypted at rest",
    "key_management": "a key or secret is weakly managed: automatic rotation is off, no expiry is set, the key policy is missing, or the key is not protected from deletion",
    "customer_managed_key": "data is encrypted only with a key the provider manages, not with a key the customer manages",
    "insecure_transport": "network traffic to or within the resource can travel unencrypted or over weak protocols: plain HTTP, FTP or Telnet, TLS not enforced, or outdated TLS versions or ciphers",
    "logging_disabled": "security logging, auditing, flow logs or threat alerting is turned off or incomplete, so attacks or misuse would go unrecorded or unnoticed",
    "workload_hardening": "a virtual machine, container, cluster or database engine runs with a risky feature or weaker isolation than its secure setting: privileged or root containers, host namespaces or mounts, instance metadata without session tokens, serial consoles, no secure boot, debugging or risky engine options",
    "supply_chain": "code or artifacts are pulled or accepted without pinning or verification: modules, images or actions referenced by a movable tag, mutable image tags, unsigned commits or images, or dependency install scripts allowed to run",
    "outdated_software": "the resource runs or allows outdated software: automatic upgrades or patching off, a deprecated runtime or engine version, or vulnerability scanning of images off",
    "resilience": "a backup, versioning, deletion protection, replication, redundancy or retention setting that protects availability or recovery is missing",
    "operational_hygiene": "a housekeeping setting is missing: descriptions, tags or labels, monitoring metrics or tracing, event notifications, or resources left unattached",
}


def family_description(family: str) -> str:
    parts = [p for p in family.split("+") if p]
    if not parts or parts == [UNSPECIFIED_FAMILY]:
        return "a security weakness of any kind"
    described = [FAMILY_DESCRIPTIONS.get(p, p.replace("_", " ")) for p in parts]
    if len(described) == 1:
        return described[0]
    return "one of: " + "; or ".join(described)


def validate_packet_item(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError("packet item is not a JSON object")
    category = item.get("category")
    if category not in PACKET_FIELDS:
        raise ValueError(f"packet item has unknown category {category!r}")
    keys = set(item)
    expected = PACKET_FIELDS[category]
    if keys != expected:
        extra = sorted(keys - expected)
        missing = sorted(expected - keys)
        raise ValueError(f"packet item fields do not match the packet schema (extra={extra}, missing={missing})")
    if not isinstance(item["item_id"], str) or not ITEM_ID_RE.fullmatch(item["item_id"]):
        raise ValueError(f"invalid item_id {item['item_id']!r}")
    if not isinstance(item["line"], int) or isinstance(item["line"], bool) or item["line"] < 0:
        raise ValueError(f"invalid line for item {item['item_id']}")
    for field in expected - {"line"}:
        if not isinstance(item[field], str):
            raise ValueError(f"field {field!r} of item {item['item_id']} is not a string")
    if category == DEAD_CODE and item["kind"] not in KINDS:
        raise ValueError(f"invalid kind {item['kind']!r} for item {item['item_id']}")
    return item


def dumps_line(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for number, raw in enumerate(handle, 1):
            text = raw.strip()
            if not text:
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{number}: invalid JSON ({exc.msg})") from exc
            if not isinstance(record, dict):
                raise ValueError(f"{path}:{number}: expected a JSON object")
            records.append(record)
    return records


def read_packet(path: Path) -> list[dict[str, Any]]:
    items = [validate_packet_item(record) for record in read_jsonl(path)]
    ids = [item["item_id"] for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate item_id values")
    return items


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def write_jsonl_atomic(path: Path, records: Iterable[Any]) -> None:
    write_text_atomic(path, "".join(dumps_line(r) + "\n" for r in records))


def write_json_atomic(path: Path, obj: Any) -> None:
    write_text_atomic(path, json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
