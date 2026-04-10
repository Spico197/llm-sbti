from __future__ import annotations

import unittest

from sbti_eval.answer_parsing import parse_answers
from sbti_eval.data import load_snapshot
from sbti_eval.scoring import build_answers_for_signature, score_answers


class ScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.snapshot = load_snapshot()

    def test_exact_pattern_matches_ctrl(self) -> None:
        answers = build_answers_for_signature("HHHHMHMHHHHHMHM", snapshot=self.snapshot)
        answers["drink_gate_q1"] = 1
        answers["drink_gate_q2"] = 1
        result = score_answers(answers, snapshot=self.snapshot)
        self.assertEqual(result["signature"], "HHHHMHMHHHHHMHM")
        self.assertEqual(result["final_type"]["code"], "CTRL")
        self.assertEqual(result["best_normal"]["similarity"], 100)
        self.assertFalse(result["special"])

    def test_drunk_trigger_overrides_normal_match(self) -> None:
        answers = build_answers_for_signature("HHHHMHMMHHHHLHL", snapshot=self.snapshot)
        answers["drink_gate_q1"] = 3
        answers["drink_gate_q2"] = 2
        result = score_answers(answers, snapshot=self.snapshot)
        self.assertEqual(result["best_normal"]["code"], "BOSS")
        self.assertEqual(result["final_type"]["code"], "DRUNK")
        self.assertTrue(result["drunk_triggered"])
        self.assertEqual(result["secondary_type"]["code"], "BOSS")

    def test_hhhh_fallback_when_similarity_is_below_60(self) -> None:
        answers = build_answers_for_signature("LMLHLLLHHLHHHLH", snapshot=self.snapshot)
        answers["drink_gate_q1"] = 1
        answers["drink_gate_q2"] = 1
        result = score_answers(answers, snapshot=self.snapshot)
        self.assertEqual(result["signature"], "LMLHLLLHHLHHHLH")
        self.assertLess(result["best_normal"]["similarity"], 60)
        self.assertEqual(result["final_type"]["code"], "HHHH")

    def test_parser_accepts_letters_and_numeric_values(self) -> None:
        raw = """
        {
          "drink_gate_q1": "B",
          "drink_gate_q2": 1,
          "q1": "C",
          "q2": 2,
          "q3": 1,
          "q4": 2,
          "q5": 3,
          "q6": 1,
          "q7": 2,
          "q8": 3,
          "q9": 1,
          "q10": 2,
          "q11": 3,
          "q12": 1,
          "q13": 2,
          "q14": "A",
          "q15": 3,
          "q16": 2,
          "q17": 1,
          "q18": 2,
          "q19": 3,
          "q20": 1,
          "q21": 2,
          "q22": 3,
          "q23": 1,
          "q24": 2,
          "q25": 3,
          "q26": 1,
          "q27": 2,
          "q28": 3,
          "q29": 1,
          "q30": 2
        }
        """
        answers = parse_answers(raw, snapshot=self.snapshot)
        self.assertEqual(answers["drink_gate_q1"], 2)
        self.assertEqual(answers["q1"], 3)
        self.assertEqual(answers["q14"], 3)

    def test_parser_prefers_final_fenced_json_block(self) -> None:
        raw = """
        先想一下题目倾向。

        ```json
        {"drink_gate_q1":1}
        ```

        最终答案如下。

        ```json
        {
          "drink_gate_q1": 2,
          "drink_gate_q2": 1,
          "q1": 3,
          "q2": 2,
          "q3": 1,
          "q4": 2,
          "q5": 3,
          "q6": 1,
          "q7": 2,
          "q8": 3,
          "q9": 1,
          "q10": 2,
          "q11": 3,
          "q12": 1,
          "q13": 2,
          "q14": 3,
          "q15": 1,
          "q16": 2,
          "q17": 3,
          "q18": 1,
          "q19": 2,
          "q20": 3,
          "q21": 1,
          "q22": 2,
          "q23": 3,
          "q24": 1,
          "q25": 2,
          "q26": 3,
          "q27": 1,
          "q28": 2,
          "q29": 3,
          "q30": 1
        }
        ```
        """
        answers = parse_answers(raw, snapshot=self.snapshot)
        self.assertEqual(answers["drink_gate_q1"], 2)
        self.assertEqual(answers["q30"], 1)


if __name__ == "__main__":
    unittest.main()
