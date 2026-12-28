import unittest
from graphlib import CycleError
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

import sales
from experiment import experiment
from plans import fixed, rule_plan, validate
from report import render


class BranchTests(unittest.TestCase):
    def test_objectives(self):
        rows = experiment(sales.DATA, 2)
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["ok"] for r in rows))
        self.assertEqual(rows[0]["result"]["region"], rows[3]["result"]["region"])
        self.assertNotEqual(rows[0]["result"]["products"], rows[3]["result"]["products"])
        self.assertEqual(rows[3]["repeated"], ["data", "regions", "winner"])
        self.assertEqual(rows[-1]["repeated"], ["data", "region"])
        self.assertIn("REPEATED", render(rows))

    def test_bad_plan(self):
        for index, changes in [
            (0, {"op": "shell"}), (1, {"id": "data"}), (1, {"inputs":["missing"]}),
            (3, {"metric": "profit"}), (2, {"k": True}), (2, {"k": 1}),
            (5, {"inputs":["winner", "leaders"]}), (0, {"path":"other.csv"})
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                plan = fixed("profit")
                plan[index].update(changes)
                validate(plan, "profit")

    def test_cycle(self):
        tasks = fixed("profit")
        tasks[1]["inputs"] = ["leaders"]
        with self.assertRaises(CycleError):
            validate(tasks, "profit")

    def test_unordered_model_fixture(self):
        mock = {goal: {"tasks": list(reversed(rule_plan(goal))), "model": "test fixture"}
                for goal in ("profit", "revenue")}
        rows = experiment(sales.DATA, 1, mock)
        self.assertTrue(rows[-1]["ok"])
        self.assertIn("test fixture", render(rows))
        mock["revenue"]["tasks"] = mock["profit"]["tasks"]
        rows = experiment(sales.DATA, 1, mock)
        self.assertFalse(rows[-1]["ok"])
        self.assertIn("conflicts", render(rows))

    def test_oracle_detects_wrong_results(self):
        with patch("sales.rank", return_value=[("wrong", 0)]):
            self.assertFalse(any(r["ok"] for r in experiment(sales.DATA, 1)))

    def test_tie_break_and_total_profit(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.csv"
            path.write_text(",".join(sales.FIELDS) + "\n"
                            "1,B,X,500,400,5,2025-01-01,West,1\n"
                            "2,A,X,100,50,1,2025-01-01,East,2\n"
                            "3,A,X,150,100,2,2025-01-02,East,2\n", encoding="utf8")
            rows = experiment(path, 1)
            self.assertTrue(all(r["ok"] for r in rows))
            self.assertEqual(rows[0]["result"]["products"], [("A", 100), ("B", 100)])
            self.assertEqual(rows[-1]["result"]["products"], [("B", 500), ("A", 250)])


if __name__ == "__main__":
    unittest.main()
