from __future__ import annotations

import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run_benchmark
import terraform_hcl
from cloud_families import CLOUD_FAMILIES, HARDENING_FAMILIES, UNSPECIFIED, cloud_finding_family
from common import count_source_loc, normalize_checkov_findings, normalize_scanner_findings, normalize_trivy_findings
from groundtruth.action_tag_view import in_scoring_scope, scoring_scope
from groundtruth.security_view import security_view
from groundtruth.universe import build_universe, definitions_for_language, repo_definitions
from labeling.build_evidence import RepoIndex, render_item_evidence
from labeling.make_packet import KNOWN_TOOL_NAMES, build_packet, claim_family
from labeling.schema import FAMILY_DESCRIPTIONS

_TRICKY = textwrap.dedent(
    '''
    # resource "aws_s3_bucket" "in_a_comment" {
    /* resource "aws_s3_bucket" "in_a_block_comment" {
    } */
    resource "aws_s3_bucket" "logs" {
      bucket = "logs-${var.env}-{not a brace}"
      policy = <<-EOT
        resource "aws_s3_bucket" "inside_heredoc" {
          f = 3
        }
        EOT
      tags = { Name = "x" }
    }

    resource aws_instance web {
      ami = "ami-123"
      metadata_options {
        http_tokens = "optional"
      }
    }

    data "aws_iam_policy_document" "p" {
      statement {
        actions = ["s3:*"]
      }
    }

    module "vpc" {
      source = "./modules/vpc"
    }

    variable "env" {
      default = "prod"
    }

    output "bucket" {
      value = aws_s3_bucket.logs.id
    }

    provider "aws" {
      region = "us-east-1"
    }

    locals {
      a = 1
      b = {
        c = 2
      }
    }

    locals { g = 1 }

    terraform {
      required_version = ">= 1.5"
    }

    moved {
      from = aws_s3_bucket.old
      to   = aws_s3_bucket.logs
    }
    '''
)


class DefinitionCounterTests(unittest.TestCase):
    def test_counts_each_top_level_definition_once(self) -> None:
        symbols = [symbol for _, _, symbol in terraform_hcl.top_level_definitions(_TRICKY)]
        self.assertEqual(
            symbols,
            [
                "aws_s3_bucket.logs",
                "aws_instance.web",
                "data.aws_iam_policy_document.p",
                "module.vpc",
                "var.env",
                "output.bucket",
                "provider.aws",
                "local.a",
                "local.b",
                "local.g",
            ],
        )

    def test_comments_strings_and_heredocs_do_not_open_blocks(self) -> None:
        lines = _TRICKY.split("\n")
        depths = terraform_hcl.line_start_depths(_TRICKY)
        heredoc_line = next(i for i, text in enumerate(lines) if "inside_heredoc" in text)
        self.assertIsNone(depths[heredoc_line])
        blocks = terraform_hcl.top_level_blocks(lines, depths)
        headers = [terraform_hcl.block_header(lines[first - 1]) for first, _ in blocks]
        self.assertNotIn(("resource", ["aws_s3_bucket", "in_a_comment"]), headers)
        logs = next(span for span, header in zip(blocks, headers) if header == ("resource", ["aws_s3_bucket", "logs"]))
        self.assertEqual(lines[logs[1] - 1], "}")

    def test_universe_counts_terraform_and_skips_downloaded_modules(self) -> None:
        self.assertEqual(definitions_for_language(_TRICKY, "terraform"), terraform_hcl.top_level_definitions(_TRICKY))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.tf").write_text('resource "aws_s3_bucket" "a" {\n}\n')
            (root / ".terraform/modules/x").mkdir(parents=True)
            (root / ".terraform/modules/x/main.tf").write_text('resource "aws_s3_bucket" "b" {\n}\n')
            entries, unparsed = repo_definitions(root, language="terraform")
            self.assertEqual([(e["file"], e["symbol"]) for e in entries], [("main.tf", "aws_s3_bucket.a")])
            self.assertEqual(unparsed, [])
            self.assertEqual(count_source_loc(root, "terraform"), 2)

    def test_dead_code_universe_refuses_terraform(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps({"parameters": {"language": "terraform"}, "cases": []}))
            with self.assertRaises(ValueError):
                build_universe(manifest, Path(tmp) / "out")


class NormalizerTests(unittest.TestCase):
    def test_checkov_reads_every_framework_and_keeps_failed_checks_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = [
                {
                    "check_type": "terraform",
                    "results": {
                        "passed_checks": [{"check_id": "CKV_X_1", "file_path": "/main.tf", "file_line_range": [1, 3]}],
                        "failed_checks": [
                            {
                                "check_id": "CKV_X_2",
                                "check_name": "Ensure the bucket is encrypted",
                                "file_path": "/main.tf",
                                "file_abs_path": str(root / "main.tf"),
                                "file_line_range": [5, 9],
                                "severity": None,
                            }
                        ],
                    },
                },
                {
                    "check_type": "secrets",
                    "results": {
                        "failed_checks": [
                            {"check_id": "CKV_SECRET_2", "check_name": "AWS Access Key", "file_path": "/sub/vars.tf",
                             "file_line_range": [12, 13], "severity": "high"}
                        ]
                    },
                },
            ]
            findings = normalize_checkov_findings(payload, root)
            self.assertEqual([(f.rule_id, f.file, f.line, f.severity) for f in findings],
                             [("CKV_X_2", "main.tf", 5, "UNKNOWN"), ("CKV_SECRET_2", "sub/vars.tf", 12, "HIGH")])
            self.assertEqual(findings[0].message, "Ensure the bucket is encrypted")
            self.assertEqual(normalize_checkov_findings(payload[0], root)[0].rule_id, "CKV_X_2")
            self.assertEqual(normalize_checkov_findings({"passed": 0, "failed": 0, "checkov_version": "3"}, root), [])
            via_dispatch = normalize_scanner_findings("checkov", payload, root, category="security")
            self.assertEqual(len(via_dispatch), 2)

    def test_trivy_keeps_failures_with_title_and_cause_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = {
                "Results": [
                    {
                        "Target": "modules/db/main.tf",
                        "Class": "config",
                        "Misconfigurations": [
                            {"ID": "AVD-1", "Title": "Storage should be encrypted.", "Message": "Instance is not encrypted.",
                             "Severity": "HIGH", "Status": "FAIL", "CauseMetadata": {"StartLine": 14, "EndLine": 14}},
                            {"ID": "AVD-2", "Title": "Passed check", "Status": "PASS", "CauseMetadata": {"StartLine": 3}},
                        ],
                    },
                    {"Target": "README.md", "Class": "config"},
                ]
            }
            findings = normalize_trivy_findings(payload, root)
            self.assertEqual(len(findings), 1)
            self.assertEqual((findings[0].file, findings[0].line, findings[0].rule_id, findings[0].severity),
                             ("modules/db/main.tf", 14, "AVD-1", "HIGH"))
            self.assertEqual(findings[0].message, "Storage should be encrypted.: Instance is not encrypted.")
            self.assertEqual(len(normalize_scanner_findings("trivy", payload, root, category="security")), 1)

    def test_cloud_tools_run_only_on_cloud_rounds_and_trivy_has_no_network(self) -> None:
        self.assertEqual(run_benchmark.SCANNER_SUPPORTED_LANGUAGES[("security", "checkov")], frozenset({"terraform"}))
        self.assertEqual(run_benchmark.SCANNER_SUPPORTED_LANGUAGES[("security", "trivy")], frozenset({"terraform"}))
        self.assertIn("terraform", run_benchmark.SCANNER_SUPPORTED_LANGUAGES[("security", "skylos")])
        cmd, _, env = run_benchmark._trivy_command(Path("/repo"), Path("/home"))
        self.assertEqual(cmd[:2], ["trivy", "config"])
        self.assertIn("--skip-check-update", cmd)
        self.assertEqual(cmd[cmd.index("--cache-dir") + 1], "/home/cache")
        self.assertEqual(env["TMPDIR"], "/home")
        self.assertEqual(env["HTTPS_PROXY"], "http://127.0.0.1:9")
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "none")
        checkov, _, checkov_env = run_benchmark._scanner_command("security", "checkov", Path("/repo"))
        self.assertEqual(checkov, ["checkov", "-d", "/repo", "-o", "json", "--quiet"])
        self.assertEqual(checkov_env, {})

    def test_block_lines_point_at_the_enclosing_top_level_block(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.tf").write_text(_TRICKY)
            lines = _TRICKY.split("\n")
            attribute = next(i for i, text in enumerate(lines, 1) if "http_tokens" in text)
            header = next(i for i, text in enumerate(lines, 1) if text.startswith("resource aws_instance web"))
            findings = [{"file": "main.tf", "line": attribute}, {"file": "main.tf", "line": 1}, {"file": "x.yaml", "line": 3}]
            terraform_hcl.annotate_block_lines(findings, root)
            self.assertEqual(findings[0]["block_line"], header)
            self.assertNotIn("block_line", findings[1])
            self.assertNotIn("block_line", findings[2])


class FamilyTests(unittest.TestCase):
    def test_the_same_words_give_the_same_family_for_every_tool(self) -> None:
        cases = {
            "Ensure no security groups allow ingress from 0.0.0.0:0 to port 22": "public_exposure",
            "Security groups should not allow unrestricted ingress to SSH or RDP from any IP address.: Rule allows it": "public_exposure",
            "Terraform requests a publicly accessible RDS instance. Review the declaration.": "public_exposure",
            "Ensure all data stored in the RDS is securely encrypted at rest": "missing_encryption_at_rest",
            "Ensure EBS Volume is encrypted by KMS using a customer managed Key (CMK)": "customer_managed_key",
            "Ensure rotation for customer created CMKs is enabled": "key_management",
            "Ensure no hard coded AWS access key and secret key exists in provider": "hardcoded_secret",
            "AWS Access Key": "hardcoded_secret",
            "Ensure Terraform module sources use a commit hash": "supply_chain",
            "Ensure Instance Metadata Service Version 1 is not enabled": "workload_hardening",
            "Ensure no IAM policies documents allow \"*\" as a statement's actions": "excessive_privilege",
            "Ensure the S3 bucket has access logging enabled": "logging_disabled",
            "Ensure web app redirects all HTTP traffic to HTTPS in Azure App Service": "insecure_transport",
            "Ensure no security groups allow egress from 0.0.0.0:0 to port -1": "unrestricted_egress",
            "Ensure AKS cluster has Network Policy configured": "network_segmentation",
            "Ensure that RDS instances have Multi-AZ enabled": "resilience",
            "Ensure every security group and rule has a description": "operational_hygiene",
            "Ensure Lambda Runtime is not deprecated": "outdated_software",
            "Ensure the thing is fine": UNSPECIFIED,
        }
        for message, family in cases.items():
            with self.subTest(message=message):
                self.assertEqual(cloud_finding_family({"rule_id": "ANY-1", "message": message}), family)
                self.assertEqual(cloud_finding_family({"rule_id": "public-ssh-key-encrypt", "message": message}), family)

    def test_only_the_first_sentence_counts(self) -> None:
        message = "Database instance has no logging. Without logs, public access goes unnoticed."
        self.assertEqual(cloud_finding_family({"message": message}), "logging_disabled")

    def test_every_family_has_a_tool_neutral_description(self) -> None:
        for family in CLOUD_FAMILIES:
            description = FAMILY_DESCRIPTIONS[family].lower()
            self.assertFalse([name for name in KNOWN_TOOL_NAMES | {"checkov", "trivy"} if name.lower() in description], family)
        self.assertTrue(HARDENING_FAMILIES <= set(CLOUD_FAMILIES))

    def test_code_findings_keep_their_cwe_families(self) -> None:
        finding = {"rule_id": "x", "message": "public", "cwes": ["CWE-89"]}
        self.assertEqual(claim_family(finding), "sql_injection")
        self.assertEqual(claim_family(finding, "python"), "sql_injection")
        self.assertEqual(claim_family(finding, "terraform"), "public_exposure")


class PacketTests(unittest.TestCase):
    def _case(self, language: str) -> dict:
        return {"case_id": "c1", "repo": "owner/repo", "commit_sha": "a" * 40, "language": language, "track": "unseen_repo_cohort"}

    def test_terraform_claims_meet_at_the_block_and_name_no_tool(self) -> None:
        case = self._case("terraform")
        runs = {
            "checkov": {"status": "ok", "findings": [
                {"file": "main.tf", "line": 10, "block_line": 10, "rule_id": "CKV_AWS_17",
                 "message": "Ensure all data stored in RDS is not publicly accessible"}]},
            "trivy": {"status": "ok", "findings": [
                {"file": "main.tf", "line": 14, "block_line": 10, "rule_id": "AWS-0180",
                 "message": "RDS Publicly Accessible: Instance has Public Access enabled"},
                {"file": "main.tf", "line": 15, "block_line": 10, "rule_id": "AWS-0080",
                 "message": "RDS encryption has not been enabled at a DB Instance level."}]},
        }
        run_results = {"case_results": [{**case, "checkout_status": "ok", "security_runs": runs}]}
        packet, key, leak_scan = build_packet(run_results, {"repo_cases": [case]}, seed="s", per_tool=50)
        self.assertEqual(sorted((row["line"], row["family"]) for row in packet),
                         [(10, "missing_encryption_at_rest"), (10, "public_exposure")])
        public = next(row for row in packet if row["family"] == "public_exposure")
        self.assertTrue(public["claim"].startswith("The configuration block at main.tf:10 has this weakness:"))
        self.assertEqual(sorted(f["scanner"] for f in key["items"][public["item_id"]]["flagged_by"]), ["checkov", "trivy"])
        self.assertEqual(key["items"][public["item_id"]]["family"], "public_exposure")
        self.assertEqual(leak_scan["generated_text_hits"], [])

    def test_code_rounds_ignore_block_lines(self) -> None:
        case = self._case("python")
        runs = {"semgrep": {"status": "ok", "findings": [
            {"file": "app.py", "line": 7, "block_line": 1, "rule_id": "sqli", "cwes": ["CWE-89"], "message": "public"}]}}
        packet, key, _ = build_packet({"case_results": [{**case, "checkout_status": "ok", "security_runs": runs}]},
                                      {"repo_cases": [case]}, seed="s", per_tool=50)
        self.assertEqual([(row["line"], row["family"]) for row in packet], [(7, "sql_injection")])
        self.assertTrue(packet[0]["claim"].startswith("The code at app.py:7"))
        self.assertNotIn("family", key["items"][packet[0]["item_id"]])

    def test_security_view_scope_keeps_only_listed_file_endings(self) -> None:
        case = {"case_id": "c1", "security_runs": {"trivy": {"status": "ok", "finding_count": 3, "findings": [
            {"file": "a/main.tf"}, {"file": "Dockerfile"}, {"file": "x.TF.JSON"}]}}, "dead_code_runs": {"skylos": {}}}
        plain = security_view({"case_results": [case]})
        self.assertEqual(plain["case_results"][0]["security_runs"], case["security_runs"])
        self.assertNotIn("file_scope", plain)
        scoped = security_view({"case_results": [case]}, (".tf", ".tf.json"))
        run = scoped["case_results"][0]["security_runs"]["trivy"]
        self.assertEqual([f["file"] for f in run["findings"]], ["a/main.tf", "x.TF.JSON"])
        self.assertEqual((run["finding_count"], run["out_of_scope_findings"]), (2, 1))
        self.assertEqual(scoped["file_scope"], {"included_suffixes": [".tf", ".tf.json"]})

    def test_a_plan_can_score_without_hardening_families(self) -> None:
        self.assertEqual(scoring_scope({"scoring": {"security": "every finding"}}), {})
        self.assertEqual(scoring_scope({"scoring": {"security": "listed findings only, without action-tag findings"}}),
                         {"listed_only": True, "without_action_tags": True})
        scope = scoring_scope({"scoring": {"security": "every finding, without hardening families"}})
        self.assertEqual(scope, {"without_hardening": True})
        item = {"flagged_by": [{"scanner": "trivy", "rule_ids": ["R"]}], "family": "resilience"}
        self.assertFalse(in_scoring_scope(item, "trivy", scope))
        self.assertTrue(in_scoring_scope({**item, "family": "public_exposure"}, "trivy", scope))

    def test_a_plan_can_score_without_supply_chain_findings(self) -> None:
        scope = scoring_scope({"scoring": {"security": "every finding, without hardening families and without supply-chain findings"}})
        self.assertEqual(scope, {"without_hardening": True, "without_supply_chain": True})
        item = {"flagged_by": [{"scanner": "checkov", "rule_ids": ["R"]}], "family": "supply_chain"}
        self.assertFalse(in_scoring_scope(item, "checkov", scope))
        self.assertTrue(in_scoring_scope({**item, "family": "excessive_privilege"}, "checkov", scope))
        self.assertTrue(in_scoring_scope(item, "checkov", {"without_hardening": True}))


class EvidenceTests(unittest.TestCase):
    def test_terraform_evidence_shows_block_values_callers_and_related_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "modules/db").mkdir(parents=True)
            (root / "modules/db/main.tf").write_text(textwrap.dedent(
                '''
                resource "aws_db_instance" "this" {
                  publicly_accessible = var.public
                  storage_encrypted   = local.encrypted
                }

                resource "aws_db_parameter_group" "p" {
                  name = aws_db_instance.this.id
                }
                ''').lstrip())
            (root / "modules/db/variables.tf").write_text('variable "public" {\n  default = true\n}\n')
            (root / "modules/db/locals.tf").write_text("locals {\n  encrypted = false\n}\n")
            (root / "modules/db/versions.tf").write_text('terraform {\n  required_providers {\n    aws = { version = ">= 5.0" }\n  }\n}\n')
            (root / "main.tf").write_text('module "db" {\n  source = "./modules/db"\n  public = false\n}\n')
            (root / "examples/x").mkdir(parents=True)
            (root / "examples/x/main.tf").write_text('module "db" {\n  source = "../../modules/db"\n}\n')
            item = {"item_id": "abcdef123456", "category": "security", "language": "terraform", "repo": "o/r",
                    "commit_sha": "a" * 40, "file": "modules/db/main.tf", "line": 1, "family": "public_exposure",
                    "claim": "The configuration block at modules/db/main.tf:1 has this weakness: x.",
                    "permalink": "https://github.com/o/r/blob/x/modules/db/main.tf#L1"}
            text, trimmed = render_item_evidence(RepoIndex(root, "terraform"), item)
            self.assertFalse(trimmed)
            for expected in (
                "## Enclosing Terraform block: modules/db/main.tf lines 1-4",
                "modules/db/variables.tf lines 1-3",
                "module block at main.tf:1 passes:",
                "main.tf:3: public = false",
                "module block at examples/x/main.tf:1 does not set `public`, so the variable's default applies there",
                "modules/db/locals.tf lines 2-2",
                "## Other blocks in this module that refer to the same resource",
                ">>      7 |   name = aws_db_instance.this.id",
                "## Terraform and provider settings",
                "module blocks in this repository whose source is this folder: 2",
            ):
                self.assertIn(expected, text)


if __name__ == "__main__":
    unittest.main()
