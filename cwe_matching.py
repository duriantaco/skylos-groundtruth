from __future__ import annotations

from typing import Any

CWE_TO_FAMILY: dict[str, str] = {
    "CWE-22": "path_traversal",
    "CWE-23": "path_traversal",
    "CWE-36": "path_traversal",
    "CWE-59": "path_traversal",
    "CWE-73": "path_traversal",
    "CWE-77": "command_injection",
    "CWE-78": "command_injection",
    "CWE-79": "xss",
    "CWE-80": "xss",
    "CWE-89": "sql_injection",
    "CWE-90": "ldap_injection",
    "CWE-94": "code_injection",
    "CWE-95": "code_injection",
    "CWE-98": "path_traversal",
    "CWE-287": "auth_bypass",
    "CWE-295": "tls_verification",
    "CWE-306": "auth_bypass",
    "CWE-326": "weak_crypto",
    "CWE-327": "weak_crypto",
    "CWE-328": "weak_hash",
    "CWE-330": "weak_random",
    "CWE-347": "auth_bypass",
    "CWE-502": "deserialization",
    "CWE-601": "open_redirect",
    "CWE-611": "xxe",
    "CWE-643": "xpath_injection",
    "CWE-798": "hardcoded_secret",
    "CWE-862": "auth_bypass",
    "CWE-863": "auth_bypass",
    "CWE-918": "ssrf",
    "CWE-1321": "prototype_pollution",
    "CWE-1336": "ssti",
}

SKYLOS_RULE_FAMILIES: dict[str, frozenset[str]] = {
    "SKY-D201": frozenset({"code_injection"}),
    "SKY-D202": frozenset({"code_injection"}),
    "SKY-D203": frozenset({"command_injection"}),
    "SKY-D204": frozenset({"deserialization"}),
    "SKY-D205": frozenset({"deserialization"}),
    "SKY-D206": frozenset({"deserialization"}),
    "SKY-D207": frozenset({"weak_hash", "weak_crypto"}),
    "SKY-D208": frozenset({"weak_hash", "weak_crypto"}),
    "SKY-D209": frozenset({"command_injection"}),
    "SKY-D210": frozenset({"tls_verification"}),
    "SKY-D211": frozenset({"sql_injection"}),
    "SKY-D212": frozenset({"command_injection"}),
    "SKY-D213": frozenset({"code_injection"}),
    "SKY-D215": frozenset({"path_traversal"}),
    "SKY-D216": frozenset({"ssrf"}),
    "SKY-D217": frozenset({"sql_injection"}),
    "SKY-D218": frozenset({"ssrf"}),
    "SKY-D226": frozenset({"xss"}),
    "SKY-D227": frozenset({"xss"}),
    "SKY-D228": frozenset({"xss"}),
    "SKY-D230": frozenset({"open_redirect"}),
    "SKY-D232": frozenset({"auth_bypass"}),
    "SKY-D233": frozenset({"deserialization"}),
    "SKY-D235": frozenset({"command_injection"}),
    "SKY-D241": frozenset({"auth_bypass"}),
    "SKY-D242": frozenset({"path_traversal"}),
    "SKY-D244": frozenset({"hardcoded_secret"}),
    "SKY-D250": frozenset({"weak_random"}),
    "SKY-D255": frozenset({"path_traversal"}),
    "SKY-D265": frozenset({"deserialization"}),
    "SKY-D282": frozenset({"auth_bypass"}),
    "SKY-D283": frozenset({"auth_bypass"}),
    "SKY-D324": frozenset({"path_traversal"}),
    "SKY-D325": frozenset({"path_traversal"}),
    "SKY-D326": frozenset({"path_traversal"}),
    "SKY-D347": frozenset({"auth_bypass"}),
    "SKY-D349": frozenset({"ssti", "xss", "code_injection"}),
    "SKY-D355": frozenset({"xss"}),
    "SKY-D357": frozenset({"code_injection"}),
    "SKY-D358": frozenset({"auth_bypass"}),
    "SKY-D359": frozenset({"ssrf"}),
    "SKY-D378": frozenset({"path_traversal"}),
    "SKY-D380": frozenset({"tls_verification"}),
    "SKY-D383": frozenset({"weak_crypto"}),
    "SKY-D384": frozenset({"weak_crypto"}),
    "SKY-D386": frozenset({"weak_crypto"}),
    "SKY-D388": frozenset({"hardcoded_secret"}),
    "SKY-D430": frozenset({"tls_verification"}),
    "SKY-D510": frozenset({"prototype_pollution"}),
    "SKY-DEP001": frozenset({"auth_bypass"}),
    "SKY-S101": frozenset({"hardcoded_secret"}),
    "SKY-S102": frozenset({"hardcoded_secret"}),
}

_BANDIT_SUFFIX_FAMILIES: dict[str, frozenset[str]] = {
    "102": frozenset({"code_injection"}),
    "105": frozenset({"hardcoded_secret"}),
    "106": frozenset({"hardcoded_secret"}),
    "107": frozenset({"hardcoded_secret"}),
    "202": frozenset({"path_traversal"}),
    "301": frozenset({"deserialization"}),
    "302": frozenset({"deserialization"}),
    "303": frozenset({"weak_hash", "weak_crypto"}),
    "304": frozenset({"weak_crypto"}),
    "305": frozenset({"weak_crypto"}),
    "307": frozenset({"code_injection"}),
    "310": frozenset({"ssrf"}),
    "311": frozenset({"weak_random"}),
    "313": frozenset({"xxe"}),
    "314": frozenset({"xxe"}),
    "315": frozenset({"xxe"}),
    "316": frozenset({"xxe"}),
    "317": frozenset({"xxe"}),
    "318": frozenset({"xxe"}),
    "319": frozenset({"xxe"}),
    "320": frozenset({"xxe"}),
    "324": frozenset({"weak_hash", "weak_crypto"}),
    "403": frozenset({"deserialization"}),
    "405": frozenset({"xxe"}),
    "406": frozenset({"xxe"}),
    "407": frozenset({"xxe"}),
    "408": frozenset({"xxe"}),
    "409": frozenset({"xxe"}),
    "410": frozenset({"xxe"}),
    "501": frozenset({"tls_verification"}),
    "502": frozenset({"tls_verification"}),
    "503": frozenset({"tls_verification"}),
    "504": frozenset({"tls_verification"}),
    "505": frozenset({"weak_crypto"}),
    "506": frozenset({"deserialization"}),
    "507": frozenset({"tls_verification"}),
    "602": frozenset({"command_injection"}),
    "603": frozenset({"command_injection"}),
    "604": frozenset({"command_injection"}),
    "605": frozenset({"command_injection"}),
    "606": frozenset({"command_injection"}),
    "607": frozenset({"command_injection"}),
    "608": frozenset({"sql_injection"}),
    "609": frozenset({"command_injection"}),
    "610": frozenset({"sql_injection"}),
    "611": frozenset({"sql_injection"}),
    "701": frozenset({"xss"}),
    "702": frozenset({"xss"}),
    "703": frozenset({"xss"}),
    "704": frozenset({"xss"}),
}

GOSEC_RULE_FAMILIES: dict[str, frozenset[str]] = {
    "G101": frozenset({"hardcoded_secret"}),
    "G107": frozenset({"ssrf"}),
    "G201": frozenset({"sql_injection"}),
    "G202": frozenset({"sql_injection"}),
    "G203": frozenset({"xss"}),
    "G204": frozenset({"command_injection"}),
    "G304": frozenset({"path_traversal"}),
    "G305": frozenset({"path_traversal"}),
    "G401": frozenset({"weak_hash", "weak_crypto"}),
    "G402": frozenset({"tls_verification"}),
    "G403": frozenset({"weak_crypto"}),
    "G404": frozenset({"weak_random"}),
    "G405": frozenset({"weak_crypto"}),
    "G406": frozenset({"weak_hash", "weak_crypto"}),
    "G501": frozenset({"weak_hash", "weak_crypto"}),
    "G502": frozenset({"weak_crypto"}),
    "G503": frozenset({"weak_crypto"}),
    "G504": frozenset({"weak_crypto"}),
    "G505": frozenset({"weak_hash", "weak_crypto"}),
}

_KEYWORD_FAMILIES: tuple[tuple[str, str], ...] = (
    ("sql-injection", "sql_injection"),
    ("sql_injection", "sql_injection"),
    ("formatted-sql", "sql_injection"),
    ("sqli", "sql_injection"),
    ("path-traversal", "path_traversal"),
    ("path_traversal", "path_traversal"),
    ("zip-slip", "path_traversal"),
    ("tarfile", "path_traversal"),
    ("tainted-path", "path_traversal"),
    ("command-injection", "command_injection"),
    ("command_injection", "command_injection"),
    ("os-command", "command_injection"),
    ("child-process", "command_injection"),
    ("subprocess-shell", "command_injection"),
    ("code-injection", "code_injection"),
    ("eval-detected", "code_injection"),
    ("exec-detected", "code_injection"),
    ("xss", "xss"),
    ("innerhtml", "xss"),
    ("autoescape", "xss"),
    ("mark-safe", "xss"),
    ("html-injection", "xss"),
    ("ssrf", "ssrf"),
    ("dynamic-urllib", "ssrf"),
    ("server-side-request", "ssrf"),
    ("pickle", "deserialization"),
    ("deserial", "deserialization"),
    ("yaml-load", "deserialization"),
    ("open-redirect", "open_redirect"),
    ("redirect", "open_redirect"),
    ("xxe", "xxe"),
    ("xml-external", "xxe"),
    ("ldap", "ldap_injection"),
    ("xpath", "xpath_injection"),
    ("tls", "tls_verification"),
    ("ssl-verify", "tls_verification"),
    ("certificate-verify", "tls_verification"),
    ("insecure-transport", "tls_verification"),
    ("insecure-hash", "weak_hash"),
    ("md5", "weak_hash"),
    ("sha1", "weak_hash"),
    ("weak-crypto", "weak_crypto"),
    ("ecb", "weak_crypto"),
    ("weak-random", "weak_random"),
    ("hardcoded-secret", "hardcoded_secret"),
    ("hardcoded-password", "hardcoded_secret"),
    ("jwt", "auth_bypass"),
    ("auth-bypass", "auth_bypass"),
    ("missing-auth", "auth_bypass"),
    ("ssti", "ssti"),
    ("template-injection", "ssti"),
    ("prototype-pollution", "prototype_pollution"),
)


_DLINT_RULE_FAMILIES: dict[str, frozenset[str]] = {
    "DUO102": frozenset({"weak_random"}),
    "DUO103": frozenset({"deserialization"}),
    "DUO104": frozenset({"code_injection"}),
    "DUO105": frozenset({"code_injection"}),
    "DUO106": frozenset({"command_injection"}),
    "DUO107": frozenset({"xxe"}),
    "DUO108": frozenset({"code_injection"}),
    "DUO109": frozenset({"deserialization"}),
    "DUO110": frozenset({"code_injection"}),
    "DUO112": frozenset({"path_traversal"}),
    "DUO115": frozenset({"path_traversal"}),
    "DUO116": frozenset({"command_injection"}),
    "DUO119": frozenset({"deserialization"}),
    "DUO120": frozenset({"deserialization"}),
    "DUO122": frozenset({"tls_verification"}),
    "DUO123": frozenset({"tls_verification"}),
    "DUO124": frozenset({"code_injection"}),
    "DUO125": frozenset({"command_injection"}),
    "DUO126": frozenset({"command_injection"}),
    "DUO127": frozenset({"tls_verification"}),
    "DUO128": frozenset({"auth_bypass"}),
    "DUO129": frozenset({"auth_bypass"}),
    "DUO130": frozenset({"weak_hash"}),
    "DUO131": frozenset({"tls_verification"}),
    "DUO132": frozenset({"tls_verification"}),
    "DUO133": frozenset({"weak_crypto"}),
    "DUO134": frozenset({"weak_crypto"}),
    "DUO135": frozenset({"xxe"}),
    "DUO137": frozenset({"auth_bypass"}),
}


def cwes_to_families(cwes: list[str] | tuple[str, ...]) -> set[str]:
    families: set[str] = set()
    for cwe in cwes or ():
        fam = CWE_TO_FAMILY.get(str(cwe).upper().strip())
        if fam:
            families.add(fam)
    return families


def finding_cwe_families(finding: dict[str, Any]) -> set[str]:
    families = cwes_to_families(finding.get("cwes") or ())
    rule_id = str(finding.get("rule_id") or "").strip()
    upper_rule = rule_id.upper()

    if upper_rule in SKYLOS_RULE_FAMILIES:
        families.update(SKYLOS_RULE_FAMILIES[upper_rule])
        return families
    if upper_rule in GOSEC_RULE_FAMILIES:
        families.update(GOSEC_RULE_FAMILIES[upper_rule])
        return families
    if upper_rule in _DLINT_RULE_FAMILIES:
        families.update(_DLINT_RULE_FAMILIES[upper_rule])
        return families
    if len(upper_rule) == 4 and upper_rule[0] in {"B", "S"} and upper_rule[1:].isdigit():
        families.update(_BANDIT_SUFFIX_FAMILIES.get(upper_rule[1:], ()))
        return families

    lowered = rule_id.lower()
    for token, family in _KEYWORD_FAMILIES:
        if token in lowered:
            families.add(family)
    return families


def finding_matches_case_cwes(finding: dict[str, Any], case_cwes: list[str]) -> bool:
    target_families = cwes_to_families(case_cwes)
    if not target_families:
        return False
    detected_families = finding_cwe_families(finding)
    return bool(target_families & detected_families)
