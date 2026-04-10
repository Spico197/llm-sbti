from __future__ import annotations

import unittest

from sbti_eval.openrouter import _build_request_payload, _extract_content_text


class OpenRouterClientTests(unittest.TestCase):
    def test_build_request_payload_uses_completion_endpoint_when_configured(self) -> None:
        endpoint, payload = _build_request_payload(
            model_id="demo/model",
            messages=[
                {"role": "system", "content": "Return JSON only."},
                {"role": "user", "content": "Hello"},
            ],
            max_tokens=321,
            request_format="completions",
            token_field="max_completion_tokens",
        )
        self.assertEqual(endpoint, "completions")
        self.assertEqual(payload["model"], "demo/model")
        self.assertIn("System:\nReturn JSON only.", payload["prompt"])
        self.assertIn("User:\nHello", payload["prompt"])
        self.assertEqual(payload["max_completion_tokens"], 321)
        self.assertNotIn("messages", payload)

    def test_extract_content_text_supports_completion_text_shape(self) -> None:
        payload = {"choices": [{"text": "{\"ok\":true}"}]}
        self.assertEqual(_extract_content_text(payload), "{\"ok\":true}")


if __name__ == "__main__":
    unittest.main()
