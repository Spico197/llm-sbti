from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SNAPSHOT_PATH = REPO_ROOT / "data" / "sbti_how_snapshot.json"


@lru_cache(maxsize=None)
def load_snapshot(path: str | Path | None = None) -> dict[str, Any]:
    snapshot_path = Path(path) if path else DEFAULT_SNAPSHOT_PATH
    return json.loads(snapshot_path.read_text(encoding="utf-8"))


def all_questions(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    return list(snapshot["specialQuestions"]) + list(snapshot["questions"])


def question_lookup(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {question["id"]: question for question in all_questions(snapshot)}
