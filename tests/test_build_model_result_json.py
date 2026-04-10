from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_model_result_json import (
    build_payload,
    extract_final_json_text,
    extract_reasoning_text,
)
from sbti_eval.data import load_snapshot


class BuildModelResultJsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.snapshot = load_snapshot()

    def test_extract_final_json_text_prefers_fenced_json(self) -> None:
        raw_response = """
        thinking...
        ```json
        {"q1": 1}
        ```
        final:
        ```json
        {"q1": 2, "q2": 3}
        ```
        """
        result = extract_final_json_text(raw_response, {"q1": 3, "q2": 1})
        self.assertIn('"q1": 2', result)
        self.assertIn('"q2": 3', result)
        self.assertNotIn('"q1": 3', result)

    def test_extract_reasoning_text_supports_string_and_details(self) -> None:
        payload = {
            "choices": [
                {
                    "message": {
                        "reasoning": "high-level reasoning",
                        "reasoning_details": [
                            {"type": "reasoning.text", "text": "step one"},
                            {"type": "reasoning.text", "text": "step two"},
                        ],
                    }
                }
            ]
        }
        text = extract_reasoning_text(payload)
        self.assertIn("high-level reasoning", text)
        self.assertIn("step one", text)
        self.assertIn("step two", text)

    def test_build_payload_generates_prompt_and_answers_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / "input.jsonl"
            input_path.write_text(
                json.dumps(
                    {
                        "status": "ok",
                        "attempt": 1,
                        "model_id": "demo/model",
                        "model_name": "Demo Model",
                        "is_free": False,
                        "answers": {
                            "drink_gate_q1": 2,
                            "drink_gate_q2": 1,
                            **{f"q{index}": 1 for index in range(1, 31)},
                        },
                        "signature": "L" * 15,
                        "final_type": {"code": "CTRL", "cn": "拿捏者"},
                        "best_normal": {
                            "code": "CTRL",
                            "cn": "拿捏者",
                            "similarity": 77,
                            "distance": 7,
                            "exact": 9,
                        },
                        "top3": [
                            {
                                "code": "CTRL",
                                "cn": "拿捏者",
                                "similarity": 77,
                                "distance": 7,
                                "exact": 9,
                            }
                        ],
                        "special": False,
                        "drunk_triggered": False,
                        "raw_response": '```json\n{"drink_gate_q1":2}\n```',
                        "raw_payload": {
                            "choices": [
                                {
                                    "message": {
                                        "reasoning_content": "demo reasoning",
                                    }
                                }
                            ]
                        },
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            payload = build_payload(source_path=input_path, snapshot=self.snapshot)

        self.assertEqual(len(payload["prompt"]["messages"]), 1)
        self.assertEqual(payload["prompt"]["messages"][0]["role"], "user")
        self.assertEqual(len(payload["models"]), 1)
        model = payload["models"][0]
        self.assertEqual(model["slug"], "demo-model")
        self.assertEqual(model["final_type"]["code"], "CTRL")
        self.assertEqual(len(model["answers_review"]), 32)
        self.assertEqual(model["answers_review"][0]["id"], "drink_gate_q1")
        self.assertEqual(model["answers_review"][0]["selected_option_label"], "艺术爱好")
        self.assertEqual(model["reasoning_text"], "demo reasoning")
        self.assertIn('"drink_gate_q1": 2', model["final_json_text"])


if __name__ == "__main__":
    unittest.main()
