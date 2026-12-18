"""Weakness families for infrastructure-as-code claims.

Code claims take their family from CWE ids and rule names (`cwe_matching.py`). Configuration scanners rarely give a CWE
and name their rules with opaque ids, so a configuration claim takes its family from the words of the finding: the
first sentence of its message, lower-cased. Rule ids are not read: most tools use opaque numbers, and reading the
words some tools put in their ids would treat tools differently. The rules below are tried in order and the first that matches wins, so every
claim names one specific weakness. The same rules apply to every tool. A finding that matches none is `unspecified`.

The order puts narrow, unambiguous wording first (a hard-coded credential, an unpinned dependency, the instance
metadata service) and broad words last, so for example "encrypted with a customer managed KMS key" is a
customer-managed-key claim and not a missing-encryption claim, and "ingress on the FTP port from 0.0.0.0/0" is an
exposure claim and not a transport claim. A few narrow rules for a broad family come early for the same reason (a
password policy that "expires" passwords is an authentication claim, not a key-expiry claim).
"""
from __future__ import annotations

import re
from typing import Any

UNSPECIFIED = "unspecified"

# Families for settings that add defense in depth, resilience or housekeeping rather than close a weakness someone could
# use on its own. They are labeled like every other claim (is the setting really missing as deployed?), and a round's
# plan can report the score with and without them.
HARDENING_FAMILIES = frozenset({"customer_managed_key", "resilience", "operational_hygiene"})

_RULES: tuple[tuple[str, str], ...] = (
    (
        "hardcoded_secret",
        r"hard[- ]?coded|high[- ]entropy|(?:access|secret|api|private) keys?(?: id)?(?: value)? (?:is |was )?(?:detected|found)"
        r"|^(?!ensure|check|verify)[\w .-]{0,40}(?:key|token|credentials?|secret|password)$"
        r"|(?:secret|token|password|credential)s? (?:is |are |was |were )?(?:detected|found)|sensitive (?:aws )?keys|sensitive data found"
        r"|sensitive (?:information|credentials?)|(?:password|secrets?|credentials?) (?:is |are )?(?:not )?exposed|expose secrets",
    ),
    (
        "supply_chain",
        r"commit hash|commit sha|\bdigest\b|unpinned|not pinned|pinned to|\bimmutable\b|\bmutable\b|:latest\b|latest tag|not latest"
        r"|module sources?|lifecycle scripts|install scripts|ignore-scripts|pull policy|name confusion|signed commits"
        r"|commits are signed|trusted images|images verified|branch protection|approving reviews|approvals|force pushes",
    ),
    ("operational_hygiene", r"copy tags|tags? to snapshots"),
    ("resilience", r"health ?check|create before destroy"),
    (
        "workload_hardening",
        r"metadata service|instance metadata|metadata tokens?|\bimds|http[_ ]tokens|metadata server|metadata concealment|node metadata"
        r"|privileged|allowprivilegeescalation|run(?:s|ning)? as root|root user|non-?root|capabilit|host (?:network|pid|ipc|path)"
        r"|hostpath|hostnetwork|hostpid|hostipc|seccomp|apparmor|read-?only root|readonlyrootfilesystem|shielded|secure boot|integrity monitoring"
        r"|serial port|container-optimized|docker socket|security context|service account tokens? (?:are )?(?:only )?mounted"
        r"|automount|self-hosted runner"
        r"|ip forwarding|external scripts|remote access|ownership chaining|kubernetes dashboard|virtual machine extensions"
        r"|user for the container|container user|root (?:containers|access|directory)|host(?:'s)? process|process (?:id )?namespace"
        r"|hostport|daemon socket|alpha cluster|read-only (?:access to )?root|read-only filesystem|pod ?security ?polic|tiller"
        r"|debugging|local_infile|skip_show_database|hop limit|isolated compute|desync|vtpm|serial console",
    ),
    ("auth_bypass", r"password polic"),
    ("public_exposure", r"wildcard (?:\(\*\) )?principal|any (?:aws )?principal"),
    (
        "key_management",
        r"rotat|expir|key polic(?:y|ies) (?:is |are )?(?:not )?defined|no key policy|protected from deletion|key deletion"
        r"|deletion window",
    ),
    (
        "customer_managed_key",
        r"\bkms\b|\bcmks?\b|customer[- ]managed|customer[- ]master|customer[- ]supplied|\bcsek\b|\bcmek\b|managed keys?\b|\bhsm\b"
        r"|encryption keys?\b|disk encryption sets?",
    ),
    ("unrestricted_egress", r"\begress\b"),
    (
        "excessive_privilege",
        r"\biam (?:polic|role|user|group)|privilege escalation|least privilege|admin(?:istrat(?:or|ive))? (?:access|privilege|right|role)"
        r"|full (?:admin|access)|wildcard (?:action|resource|permission)|\"\*\" as|allows? '?[a-z0-9-]+:\*|\*:\*|permissions management"
        r"|write access without constraint|data exfiltration|credentials exposure|assume ?role|trust polic|primitive role"
        r"|(?:owner|editor) roles?|custom role|excessive permission|service account access|default service account"
        r"|impersonat|write-all|github_token|token permissions|declares no permissions|basic roles|elevated access"
        r"|administratoraccess|wildcard use|\(\*\) actions|cross-account|sourcearn|launch permissions|task role|execution role",
    ),
    (
        "public_exposure",
        r"public|0\.0\.0\.0|::/0|worldwide|internet|anonymous|all ?users|all ?authenticated|everyone|\bingress\b|unrestricted"
        r"|open to|any ip|from any|private (?:cluster|node|endpoint|access|ip)"
        r"|authorized ip|within the organi[sz]ation|default firewall|default security group|firewall|access control lists?"
        r"|uniform bucket|(?:is|are) private\b|private link|\bcors\b|origin access|global view|allow-all|accept all traffic"
        r"|'any'|access to azure services|overly permissive|all traffic|all ports",
    ),
    (
        "logging_disabled",
        r"\blogs?\b|\blogged\b|logging|log_|audit|\btrail\b|flow ?log|alert|threat detection|security center|security contact"
        r"|email service|co-administrator|guardduty|security hub|pricing tier|free tier|error messages|defender|antimalware"
        r"|agentless scanning|aws config|config recorder|record all|cloudtrail",
    ),
    (
        "network_segmentation",
        r"network polic|network security group|\bnsg\b|network rules?|network acl|inside a vpc|in a vpc|\bwaf\b"
        r"|web application firewall|trusted (?:microsoft )?services|private google access|private_ip_google_access|alias ip"
        r"|ip alias|\bcni\b|network access rule|default network|default vpc|legacy networks?|classic access|outside of a vpc"
        r"|custom vpc|virtual networks?|\bvnet\b|default subnet group|network isolation|security group (?:is )?assigned"
        r"|security lists?|rule attached|attachment requests|manual acceptance",
    ),
    (
        "auth_bypass",
        r"authenticat|authoriz|\brbac\b|\babac\b|basic auth|local admin|ssh (?:with )?keys?|ssh-keys|password polic|\bmfa\b"
        r"|multi-factor|fine-grained access control|\bsso\b|code-signing|code signing|active directory|managed identity"
        r"|identity (?:type|provider)|os ?login|local users|local_auth|admin account|\bauth\b|authtype|kerberos"
        r"|basic credentials|managed identities|user identity",
    ),
    (
        "insecure_transport",
        r"\btls\b|\bssl\b|https|\bhttp\b|in[- ]transit|transit encryption|node[- ]to[- ]node|plaintext traffic|cipher"
        r"|secure protocol|\bftps?\b|telnet|secure transport|ca ?cert|certificate|transport|cypher|(?:modern|latest) security policy"
        r"|dnssec|rsasha1",
    ),
    ("missing_encryption_at_rest", r"encrypt|at[- ]rest|\bsse\b|server[- ]side encryption"),
    (
        "outdated_software",
        r"upgrade|outdated|deprecated|end[- ]of[- ]life|\beol\b|latest (?:major )?version|supported version|minor version|\bpatch"
        r"|image scan|scanning on push|scan on push|vulnerabilit|release channel|version is current|platform version"
        r"|supported (?:\w+ )?version|is the latest|automatic(?:ally)? updates?|platform updates",
    ),
    (
        "resilience",
        r"backup|versioning|replica|replication|deletion protection|delete protection|termination protection|multi[- ]?az"
        r"|availability zone|zone redundan|geo-redundan|high availability|\bha\b|failover|recovery|recoverable|point[- ]in[- ]time"
        r"|lifecycle|snapshot|dedicated master|node repair|auto[- ]?repair|autoscal|auto ?scaling|health ?check|failed uploads"
        r"|retention|retain|drop protection|lock configuration|transfer lock|cross-zone|always on"
        r"|liveness|readiness|limits should be set|requests should be set"
        r"|purge protection|soft[- ]delete|backtrack|dead letter|\bdlq\b|concurren|\bsla\b|throttl",
    ),
    (
        "operational_hygiene",
        r"description|\btags?\b|\blabels?\b|naming|event notification|object events|transfer acceleration|performance|\bpods\b"
        r"|attached to|ephemeral|user connections|monitoring|x-ray|tracing|optimized|content[_ ]type|caching|default namespace"
        r"|default root object|default database name",
    ),
)
_COMPILED = tuple((family, re.compile(pattern)) for family, pattern in _RULES)
_FIRST_SENTENCE = re.compile(r"(?<=[.!?])\s")

CLOUD_FAMILIES = tuple(dict.fromkeys(family for family, _ in _RULES))


def finding_text(finding: dict[str, Any]) -> str:
    """The first sentence of the message, lower-cased.

    The first sentence states the problem; later sentences explain impact and fixes and name other settings, so they
    would pull a claim into the wrong family."""
    message = str(finding.get("message") or "").strip()
    first = _FIRST_SENTENCE.split(message, maxsplit=1)[0]
    return first.lower()


def cloud_finding_family(finding: dict[str, Any]) -> str:
    """The family of one configuration finding, from the first sentence of its message."""
    text = finding_text(finding)
    for family, pattern in _COMPILED:
        if pattern.search(text):
            return family
    return UNSPECIFIED
