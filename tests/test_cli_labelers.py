from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from labeling.ai_labeler import (
    ClaudeCLIProvider,
    CodexCLIProvider,
    ProviderError,
    ProviderReply,
    label_packet,
    load_config,
)
from labeling.merge_labels import main as merge_main
from labeling.schema import dumps_line


class _FakeProvider:
    def __init__(self, label: str, fail_on: str | None = None) -> None:
        self.label = label
        self.fail_on = fail_on

    def complete(self, system: str, messages: list[dict[str, str]], schema: dict) -> ProviderReply:
        user_msg = messages[0]["content"]
        if self.fail_on and self.fail_on in user_msg:
            raise ProviderError("quota limit reached")
        payload = {
            "label": self.label,
            "confidence": 0.95,
            "reason": f"Mock {self.label} judgment from evidence.",
            "evidence_lines": ["app.py:1"],
        }
        return ProviderReply(json.dumps(payload), payload, "mock-model", "stop", False, False)


class TestCLILabelers(unittest.TestCase):
    def test_configs_load_with_distinct_vendors(self) -> None:
        root = Path(__file__).resolve().parent.parent
        claude_cfg = load_config(root / "labeling" / "configs" / "claude-cli.json")
        codex_cfg = load_config(root / "labeling" / "configs" / "codex-cli.json")
        self.assertEqual(claude_cfg.vendor, "anthropic")
        self.assertEqual(codex_cfg.vendor, "openai")
        self.assertNotEqual(claude_cfg.vendor, codex_cfg.vendor)
        self.assertEqual(claude_cfg.endpoint_host, "cli:claude")
        self.assertEqual(codex_cfg.endpoint_host, "cli:codex")

    def test_claude_cli_provider_disables_tools_scrubs_env_and_handles_quota(self) -> None:
        root = Path(__file__).resolve().parent.parent
        cfg = load_config(root / "labeling" / "configs" / "claude-cli.json")
        seen: dict = {}

        def fake_run(cmd, **kwargs):
            seen["cmd"] = cmd
            seen["cwd"] = kwargs["cwd"]
            seen["env"] = kwargs["env"]
            # Empty isolated working directory
            self.assertEqual(list(Path(kwargs["cwd"]).iterdir()), [])
            env_out = {
                "is_error": False,
                "stop_reason": "end_turn",
                "modelUsage": {"claude-sonnet-5-5": {"costUSD": 0.01}},
                "structured_output": {
                    "label": "dead",
                    "confidence": 0.9,
                    "reason": "Unused helper function.",
                    "evidence_lines": ["foo.py:1"],
                },
            }
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(env_out), stderr="")

        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_secret", "OPENAI_API_KEY": "sk-openai", "ANTHROPIC_FOO": "1"}):
            prov = ClaudeCLIProvider(cfg, binary="/bin/claude", runner=fake_run)
            reply = prov.complete("SYS", [{"role": "user", "content": "ITEM"}], {"type": "object"})

        self.assertEqual(reply.served_model, "claude-sonnet-5-5")
        self.assertIn("--tools", seen["cmd"])
        self.assertEqual(seen["cmd"][seen["cmd"].index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", seen["cmd"])
        # Without this the CLI loads the maintainer's own CLAUDE.md into the labeler.
        self.assertEqual(seen["cmd"][seen["cmd"].index("--setting-sources") + 1], "")
        self.assertNotIn("GITHUB_TOKEN", seen["env"])
        self.assertNotIn("OPENAI_API_KEY", seen["env"])
        self.assertEqual(seen["env"].get("ANTHROPIC_FOO"), "1")

        # Quota error raises fatal ProviderError (no endless retry)
        def fake_quota(cmd, **kwargs):
            return subprocess.CompletedProcess(
                cmd,
                1,
                stdout=json.dumps({"is_error": True, "api_error_status": 429, "api_error": "usage_limit_reached", "result": "5-hour limit"}),
                stderr="",
            )

        with self.assertRaises(ProviderError):
            ClaudeCLIProvider(cfg, binary="/bin/claude", runner=fake_quota).complete("SYS", [{"role": "user", "content": "X"}], {"type": "object"})

        def fake_blocked(cmd, **kwargs):
            text = "API Error: The model's safeguards flagged this message."
            return subprocess.CompletedProcess(cmd, 1, stdout=json.dumps({"is_error": True, "result": text}), stderr="")

        blocked = ClaudeCLIProvider(cfg, binary="/bin/claude", runner=fake_blocked).complete("SYS", [{"role": "user", "content": "X"}], {"type": "object"})
        self.assertTrue(blocked.refusal)
        self.assertEqual(blocked.text, "")

    def test_codex_cli_provider_uses_empty_readonly_dir_and_scrubs_env(self) -> None:
        root = Path(__file__).resolve().parent.parent
        cfg = load_config(root / "labeling" / "configs" / "codex-cli.json")
        seen: dict = {}

        def fake_run(cmd, **kwargs):
            seen["cmd"] = cmd
            seen["env"] = kwargs["env"]
            self.assertEqual(list(Path(kwargs["cwd"]).iterdir()), [])
            out_path = Path(cmd[cmd.index("-o") + 1])
            out_path.write_text(
                json.dumps({"label": "alive", "confidence": 0.99, "reason": "Called in main.", "evidence_lines": ["app.py:3"]}),
                encoding="utf-8",
            )
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="model: gpt-6.2-sol\n")

        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_secret", "ANTHROPIC_API_KEY": "sk-ant", "OPENAI_FOO": "1"}):
            prov = CodexCLIProvider(cfg, binary="/bin/codex", runner=fake_run)
            reply = prov.complete("SYS", [{"role": "user", "content": "ITEM"}], {"type": "object"})

        self.assertEqual(reply.served_model, "gpt-6.2-sol")
        self.assertEqual(json.loads(reply.text)["label"], "alive")
        self.assertIn("--sandbox", seen["cmd"])
        self.assertIn("read-only", seen["cmd"])
        self.assertNotIn("GITHUB_TOKEN", seen["env"])
        self.assertNotIn("ANTHROPIC_API_KEY", seen["env"])
        self.assertEqual(seen["env"].get("OPENAI_FOO"), "1")

    def test_codex_cli_provider_sees_the_login_but_no_notes_and_has_no_shell(self) -> None:
        root = Path(__file__).resolve().parent.parent
        cfg = load_config(root / "labeling" / "configs" / "codex-cli.json")
        seen: dict = {}

        def fake_run(cmd, **kwargs):
            seen["cmd"] = cmd
            home = Path(kwargs["env"]["CODEX_HOME"])
            seen["home"] = {path.name: path.read_text(encoding="utf-8") for path in home.iterdir()}
            Path(cmd[cmd.index("-o") + 1]).write_text("{}", encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "auth.json").write_text("login", encoding="utf-8")
            (Path(tmp) / "AGENTS.md").write_text("private notes", encoding="utf-8")
            (Path(tmp) / "skills").mkdir()
            with mock.patch.dict(os.environ, {"CODEX_HOME": tmp}):
                prov = CodexCLIProvider(cfg, binary="/bin/codex", runner=fake_run)
                prov.complete("SYS", [{"role": "user", "content": "ITEM"}], {"type": "object"})

        self.assertEqual(seen["home"], {"auth.json": "login"})
        disabled = {seen["cmd"][i + 1] for i, part in enumerate(seen["cmd"]) if part == "--disable"}
        self.assertEqual(disabled, {"shell_tool", "unified_exec"})

    def test_parallel_workers_resume_and_two_vendor_merge(self) -> None:
        root = Path(__file__).resolve().parent.parent
        claude_cfg = load_config(root / "labeling" / "configs" / "claude-cli.json")
        codex_cfg = load_config(root / "labeling" / "configs" / "codex-cli.json")
        rubric_path = root / "labeling" / "LABELING.md"

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            packet = td / "packet.jsonl"
            ev_dir = td / "evidence"
            ev_dir.mkdir()
            items = []
            for idx in range(6):
                iid = f"aaaa0000000{idx}"
                items.append(
                    {
                        "item_id": iid,
                        "category": "dead_code",
                        "language": "python",
                        "repo": "org/repo",
                        "commit_sha": "a" * 40,
                        "file": "app.py",
                        "line": idx + 1,
                        "kind": "function",
                        "symbol": f"fn_{idx}",
                        "claim": f"Function fn_{idx} is never used and can be removed.",
                        "permalink": f"https://github.com/org/repo/blob/{'a'*40}/app.py#L{idx+1}",
                    }
                )
                (ev_dir / f"{iid}.txt").write_text(f"1: def fn_{idx}(): pass\n", encoding="utf-8")
            packet.write_text("".join(dumps_line(i) + "\n" for i in items), encoding="utf-8")

            out_dir = td / "labels"
            c1 = label_packet(
                packet_path=packet,
                evidence_dir=ev_dir,
                rubric_path=rubric_path,
                config=codex_cfg,
                out_dir=out_dir,
                provider=_FakeProvider("alive"),
                workers=3,
            )
            self.assertEqual(c1, {"labeled": 6, "invalid": 0, "skipped_done": 0})
            # Resume skips all 6 cleanly
            c1_again = label_packet(
                packet_path=packet,
                evidence_dir=ev_dir,
                rubric_path=rubric_path,
                config=codex_cfg,
                out_dir=out_dir,
                provider=_FakeProvider("alive"),
                workers=3,
            )
            self.assertEqual(c1_again, {"labeled": 0, "invalid": 0, "skipped_done": 6})

            # Claude disagrees on all 6 -> goes to adjudication_queue; merge accepts two distinct vendors!
            c2 = label_packet(
                packet_path=packet,
                evidence_dir=ev_dir,
                rubric_path=rubric_path,
                config=claude_cfg,
                out_dir=out_dir,
                provider=_FakeProvider("dead"),
                workers=3,
            )
            self.assertEqual(c2, {"labeled": 6, "invalid": 0, "skipped_done": 0})

            merged_dir = td / "merged"
            rc = merge_main(
                [
                    str(out_dir / "labels-codex.jsonl"),
                    str(out_dir / "labels-claude.jsonl"),
                    "--packet",
                    str(packet),
                    "--out-dir",
                    str(merged_dir),
                ]
            )
            self.assertEqual(rc, 0)
            summary = json.loads((merged_dir / "merge_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["labeler_mode"], "two")
            self.assertEqual(summary["provenance_counts"]["pending_adjudication"], 6)


if __name__ == "__main__":
    unittest.main()
