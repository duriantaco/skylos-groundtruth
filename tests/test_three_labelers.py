from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from labeling.ai_labeler import InputRefused, AGY_LOGIN, AGY_STATE, AgyCLIProvider, ProviderError, ProviderReply, label_packet, load_config
from labeling.judge import main as judge_main
from labeling.merge_labels import main as merge_main
from labeling.schema import dumps_line, read_jsonl

ROOT = Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "labeling" / "configs"
RUBRIC = ROOT / "labeling" / "LABELING.md"
ANSWER = {"label": "dead", "confidence": 0.9, "reason": "No caller.", "evidence_lines": ["app.py:1"]}


class _Says:
    """Answers with the label planned for the item; remembers what it was shown."""

    def __init__(self, labels: dict[str, str]) -> None:
        self.labels, self.seen = labels, []

    def complete(self, system: str, messages: list[dict[str, str]], schema: dict) -> ProviderReply:
        text = messages[0]["content"]
        self.seen.append(system + text)
        item = next(i for i in self.labels if i in text)
        return ProviderReply(json.dumps({**ANSWER, "label": self.labels[item]}), {}, "mock", "stop", False, False)


def _items(count: int) -> list[dict]:
    return [{"item_id": f"aaaa0000000{i}", "category": "dead_code", "language": "python", "repo": "org/repo", "commit_sha": "a" * 40,
             "file": "app.py", "line": i + 1, "kind": "function", "symbol": f"fn_{i}", "claim": f"Function fn_{i} is never used and can be removed.",
             "permalink": f"https://github.com/org/repo/blob/{'a' * 40}/app.py#L{i + 1}"} for i in range(count)]


class AgyProviderTest(unittest.TestCase):
    def _run(self, calls: list[str], status: str = "SUCCESS", error: str = "", transcript: bool = True):
        seen: dict = {}

        def fake_run(cmd, **kwargs):
            home = Path(kwargs["env"]["HOME"])
            seen.update(cmd=cmd, env=kwargs["env"], cwd=list(Path(kwargs["cwd"]).iterdir()),
                        home=[p.relative_to(home).as_posix() for p in home.rglob("*") if not p.is_dir()])
            log = home / AGY_STATE / "brain/one/.system_generated/logs/transcript.jsonl"
            log.parent.mkdir(parents=True)
            if transcript:
                log.write_text("".join(json.dumps({"tool_calls": [{"name": name}]}) + "\n" for name in calls), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0 if status == "SUCCESS" else 1,
                                               stdout=json.dumps({"status": status, "error": error, "structured_output": ANSWER}), stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            login = Path(tmp) / "token"
            login.write_text("login", encoding="utf-8")
            provider = AgyCLIProvider(load_config(CONFIGS / "gemini-cli.json"), binary="/bin/agy", runner=fake_run, login=login)
            return provider.complete("SYS", [{"role": "user", "content": "ITEM"}], {"type": "object"}), seen

    def test_it_sees_the_login_and_nothing_else_of_the_maintainer(self) -> None:
        reply, seen = self._run(["finish"])

        self.assertFalse(reply.refusal)
        self.assertEqual(json.loads(reply.text), ANSWER)
        self.assertEqual(seen["home"], [(AGY_STATE / AGY_LOGIN).as_posix()])
        self.assertEqual(seen["cwd"], [])
        denied = json.loads(seen["cmd"][seen["cmd"].index("--settings") + 1])["permissions"]["deny"]
        self.assertTrue({"read_file(*)", "command(*)", "read_url(*)", "mcp(*)"} <= set(denied))

    def test_an_answer_made_with_a_tool_is_refused(self) -> None:
        for calls in (["search_web", "finish"], ["invoke_subagent"]):
            reply, _ = self._run(calls)
            self.assertTrue(reply.refusal, calls)
            self.assertEqual(reply.text, "")

    def test_an_answer_without_a_transcript_is_refused(self) -> None:
        self.assertTrue(self._run([], transcript=False)[0].refusal)

    def test_a_used_up_quota_stops_the_run(self) -> None:
        with self.assertRaises(ProviderError):
            self._run([], status="ERROR", error="RESOURCE_EXHAUSTED: weekly limit reached")


class ThreeLabelersTest(unittest.TestCase):
    def _label(self, tmp: Path, name: str, labels: list[str]) -> Path:
        items = _items(len(labels))
        (tmp / "evidence").mkdir(exist_ok=True)
        for item in items:
            (tmp / "evidence" / f"{item['item_id']}.txt").write_text(f"1: def {item['symbol']}(): pass\n", encoding="utf-8")
        (tmp / "packet.jsonl").write_text("".join(dumps_line(i) + "\n" for i in items), encoding="utf-8")
        label_packet(packet_path=tmp / "packet.jsonl", evidence_dir=tmp / "evidence", rubric_path=RUBRIC, config=load_config(CONFIGS / f"{name}-cli.json"),
                     out_dir=tmp, provider=_Says({i["item_id"]: label for i, label in zip(items, labels)}))
        return tmp / f"labels-{name}.jsonl"

    def test_only_what_all_three_agree_on_is_final_and_the_judge_decides_the_rest(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            files = [str(self._label(tmp, name, labels)) for name, labels in (
                ("claude", ["dead", "dead", "alive", "unsure"]), ("codex", ["dead", "dead", "alive", "alive"]), ("gemini", ["dead", "alive", "alive", "alive"]))]
            common = ["--packet", str(tmp / "packet.jsonl")]
            self.assertEqual(merge_main([*files, *common, "--out-dir", str(tmp / "merged")]), 0)

            final = {row["item_id"][-1]: (row["label"], row["provenance"]) for row in read_jsonl(tmp / "merged/final_labels.jsonl")}
            self.assertEqual(final["0"], ("dead", "unanimous_ai"))
            self.assertEqual(final["2"], ("alive", "unanimous_ai"))
            self.assertEqual({final["1"], final["3"]}, {(None, "pending_adjudication")})

            judge = _Says({"aaaa00000001": "alive", "aaaa00000003": "unsure"})
            argv = ["--queue", str(tmp / "merged/adjudication_queue.jsonl"), *common, "--evidence-dir", str(tmp / "evidence"), "--rubric", str(RUBRIC),
                    "--config", str(CONFIGS / "claude-judge.json"), "--out-dir", str(tmp)]
            self.assertEqual(judge_main(argv, provider=judge), 0)
            self.assertEqual(len(judge.seen), 2)
            for prompt in judge.seen:
                self.assertEqual(prompt.count("\nOPINION "), 3)
                for name in ("gemini", "codex", "claude", "skylos"):
                    self.assertNotIn(name, prompt.lower())
            self.assertEqual(judge_main(argv, provider=judge), 0)
            self.assertEqual(len(judge.seen), 2)

            self.assertEqual(merge_main([*files, *common, "--adjudications", str(tmp / "adjudications.jsonl"), "--out-dir", str(tmp / "merged")]), 0)
            final = {row["item_id"][-1]: (row["label"], row["provenance"]) for row in read_jsonl(tmp / "merged/final_labels.jsonl")}
            self.assertEqual((final["1"], final["3"]), (("alive", "adjudicated"), ("unsure", "adjudicated")))

    def test_two_alive_labels_settle_an_item_and_nothing_else_does(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            files = [self._label(tmp, name, labels) for name, labels in (
                ("claude", ["alive", "dead", "alive", "dead"]), ("codex", ["alive", "dead", "dead", "dead"]), ("gemini", ["alive", "dead", "alive", "dead"]))]
            kept = [row for row in read_jsonl(files[2]) if row["item_id"][-1] == "3"]
            files[2].write_text("".join(dumps_line(row) + "\n" for row in kept), encoding="utf-8")
            argv = [*map(str, files), "--packet", str(tmp / "packet.jsonl"), "--out-dir", str(tmp / "merged")]

            def final(*extra: str) -> dict:
                self.assertEqual(merge_main([*argv, *extra]), 0)
                return {row["item_id"][-1]: (row["label"], row["provenance"]) for row in read_jsonl(tmp / "merged/final_labels.jsonl")}

            missing = (None, "missing_ai_label")
            self.assertEqual(final(), {"0": missing, "1": missing, "2": missing, "3": ("dead", "unanimous_ai")})
            self.assertEqual(final("--two-alive"), {"0": ("alive", "unanimous_ai"), "1": missing, "2": missing, "3": ("dead", "unanimous_ai")})

    def test_a_stopped_labeler_counts_where_it_labeled_and_nothing_waits_for_it(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            files = [self._label(tmp, name, labels) for name, labels in (
                ("claude", ["alive", "dead", "alive", "dead", "alive"]), ("codex", ["alive", "dead", "dead", "dead", "alive"]),
                ("gemini", ["alive", "dead", "alive", "alive", "alive"]))]
            kept = [row for row in read_jsonl(files[2]) if row["item_id"][-1] == "3"]
            files[2].write_text("".join(dumps_line(row) + "\n" for row in kept), encoding="utf-8")
            codex = [row for row in read_jsonl(files[1]) if row["item_id"][-1] != "4"]
            files[1].write_text("".join(dumps_line(row) + "\n" for row in codex), encoding="utf-8")
            argv = [*map(str, files), "--packet", str(tmp / "packet.jsonl"), "--out-dir", str(tmp / "merged"), "--two-alive"]
            self.assertEqual(merge_main([*argv, "--stopped", "gemini"]), 0)
            final = {row["item_id"][-1]: (row["label"], row["provenance"]) for row in read_jsonl(tmp / "merged/final_labels.jsonl")}
            self.assertEqual(final, {"0": ("alive", "unanimous_ai"), "1": ("dead", "unanimous_ai"), "2": (None, "pending_adjudication"),
                                     "3": (None, "pending_adjudication"), "4": (None, "missing_ai_label")})
            queue = {row["item_id"][-1]: len(row["opinions"]) for row in read_jsonl(tmp / "merged/adjudication_queue.jsonl")}
            self.assertEqual(queue, {"2": 2, "3": 3})
            self.assertEqual(merge_main([*argv, "--stopped", "codex", "--stopped", "gemini"]), 2)

    def test_a_round_cut_to_fewer_repositories_merges_only_those(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            files = [self._label(tmp, name, ["dead", "dead"]) for name in ("claude", "codex", "gemini")]
            packet = read_jsonl(tmp / "packet.jsonl")
            for name, kept in (("all", packet[0]["repo"]), ("none", "someone/else")):
                (tmp / f"{name}.json").write_text(json.dumps({"repo_cases": [{"repo": kept}]}), encoding="utf-8")
                argv = [*map(str, files), "--packet", str(tmp / "packet.jsonl"), "--run-manifest", str(tmp / f"{name}.json"), "--out-dir", str(tmp / name)]
                self.assertEqual(merge_main(argv), 0)
            self.assertEqual(len(read_jsonl(tmp / "all/final_labels.jsonl")), sum(row["repo"] == packet[0]["repo"] for row in packet))
            self.assertEqual(read_jsonl(tmp / "none/final_labels.jsonl"), [])

    def test_only_labels_the_listed_items_in_the_listed_order(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            self._label(tmp, "claude", ["alive"] * 4).unlink()
            ids = [item["item_id"] for item in _items(4)]
            common = dict(packet_path=tmp / "packet.jsonl", evidence_dir=tmp / "evidence", rubric_path=RUBRIC, config=load_config(CONFIGS / "claude-cli.json"),
                          out_dir=tmp, provider=_Says({i: "alive" for i in ids}))
            label_packet(**common, only=[ids[2], ids[0]])
            self.assertEqual([row["item_id"] for row in read_jsonl(tmp / "labels-claude.jsonl")], [ids[2], ids[0]])
            with self.assertRaises(InputRefused):
                label_packet(**common, only=["not-in-the-packet"])


if __name__ == "__main__":
    unittest.main()
