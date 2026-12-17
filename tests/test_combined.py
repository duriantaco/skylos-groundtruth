from __future__ import annotations

import unittest

from groundtruth.combined import combine


def _round(tool: str, per_repo: dict[str, tuple[int, int]]) -> dict:
    return {"comparisons": [{"category": "dead_code", "group": "definition", "tool": tool,
                             "only_skylos_right": sum(a for a, _ in per_repo.values()), "only_other_right": sum(b for _, b in per_repo.values()),
                             "per_repo": {repo: {"only_skylos_right": a, "only_other_right": b} for repo, (a, b) in per_repo.items()}}]}


class CombinedClaimTest(unittest.TestCase):
    def test_it_needs_both_the_items_and_the_repositories(self) -> None:
        spread = combine([("py", "H1", _round("vulture", {f"p/{i}": (2, 0) for i in range(4)})), ("go", "H_GO1", _round("go_deadcode", {f"g/{i}": (1, 0) for i in range(3)}))])
        self.assertEqual((spread["only_skylos_right"], spread["repositories_skylos_ahead"], spread["p_repo"], spread["holds"]), (11, 7, 2 / 2**7, True))
        one_repo = combine([("py", "H1", _round("vulture", {"p/1": (30, 0)}))])
        self.assertLess(one_repo["p"], 0.001)
        self.assertFalse(one_repo["holds"])

    def test_a_win_of_the_others_never_holds(self) -> None:
        result = combine([("ts", "H_TS1", _round("knip", {f"t/{i}": (0, 2) for i in range(8)}))])
        self.assertEqual((result["ahead"], result["holds"]), ("others", False))
        self.assertLess(result["p_repo"], 0.05)

    def test_a_repository_cannot_count_twice(self) -> None:
        with self.assertRaises(ValueError):
            combine([("a", "H1", _round("vulture", {"x/y": (1, 0)})), ("b", "H_GO1", _round("go_deadcode", {"x/y": (1, 0)}))])


if __name__ == "__main__":
    unittest.main()
