from __future__ import annotations

import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from scripts.evaluate_openrouter_sbti import (
    filter_selected_models,
    load_platforms,
    load_target_models,
)


class ModelConfigTests(unittest.TestCase):
    def test_load_platforms_supports_platform_map(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "platforms.json"
            path.write_text(
                json.dumps(
                    {
                        "platforms": {
                            "alpha": {
                                "base_url": "https://example.test/v1",
                                "api_key": "secret",
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            platforms = load_platforms(path)
            self.assertEqual(platforms["alpha"]["base_url"], "https://example.test/v1")

    def test_load_target_models_merges_platform_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            models_path = Path(tmpdir) / "models.json"
            platforms_path = Path(tmpdir) / "platforms.json"
            models_path.write_text(
                json.dumps(
                    {
                        "models": [
                            {
                                "label": "demo",
                                "id": "demo/model",
                                "platform": "alpha",
                                "request_overrides": {"max_tokens": 123},
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            platforms_path.write_text(
                json.dumps(
                    {
                        "platforms": {
                            "alpha": {
                                "base_url": "https://example.test/v1",
                                "api_key": "secret",
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            selected, skipped = load_target_models(models_path, platforms_path, [])
            self.assertEqual(skipped, [])
            self.assertEqual(selected[0]["_base_url"], "https://example.test/v1")
            self.assertEqual(selected[0]["_api_key"], "secret")
            self.assertEqual(selected[0]["_extra_body"]["max_tokens"], 123)

    def test_load_target_models_preserves_request_shape_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            models_path = Path(tmpdir) / "models.json"
            platforms_path = Path(tmpdir) / "platforms.json"
            models_path.write_text(
                json.dumps(
                    {
                        "models": [
                            {
                                "label": "demo",
                                "id": "demo/model",
                                "platform": "alpha",
                                "request_format": "completions",
                                "token_field": "max_completion_tokens",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            platforms_path.write_text(
                json.dumps(
                    {
                        "platforms": {
                            "alpha": {
                                "base_url": "https://example.test/v1",
                                "api_key": "secret",
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            selected, skipped = load_target_models(models_path, platforms_path, [])
            self.assertEqual(skipped, [])
            self.assertEqual(selected[0]["_request_format"], "completions")
            self.assertEqual(selected[0]["_token_field"], "max_completion_tokens")

    def test_load_target_models_skips_unknown_platform(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            models_path = Path(tmpdir) / "models.json"
            platforms_path = Path(tmpdir) / "platforms.json"
            models_path.write_text(
                json.dumps({"models": [{"label": "demo", "id": "demo/model", "platform": "missing"}]}),
                encoding="utf-8",
            )
            platforms_path.write_text(json.dumps({"platforms": {}}), encoding="utf-8")
            selected, skipped = load_target_models(models_path, platforms_path, [])
            self.assertEqual(selected, [])
            self.assertEqual(len(skipped), 1)
            self.assertIn("platform not found", skipped[0])

    def test_filter_selected_models_applies_model_id_to_config_models(self) -> None:
        args = Namespace(
            model_regex="",
            exclude_regex="",
            model_id=["keep/me"],
            max_models=0,
        )
        selected = filter_selected_models(
            [
                {"id": "keep/me"},
                {"id": "drop/me"},
            ],
            args,
        )
        self.assertEqual([row["id"] for row in selected], ["keep/me"])
