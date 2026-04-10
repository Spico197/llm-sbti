from __future__ import annotations

import json
import re
from typing import Any

from sbti_eval.data import load_snapshot, question_lookup

QUESTION_ID_RE = re.compile(r"(drink_gate_q[12]|q(?:[1-9]|[12]\d|30))", re.IGNORECASE)
PAIR_RE = re.compile(
    r'(?P<key>drink_gate_q[12]|q(?:[1-9]|[12]\d|30))\s*["\']?\s*[:=]\s*["\']?(?P<value>[A-Da-d1-4])',
    re.IGNORECASE,
)
FENCED_JSON_RE = re.compile(
    r"```json\s*(?P<body>\{.*?\})\s*```",
    re.IGNORECASE | re.DOTALL,
)


def _extract_json_blob(text: str) -> str | None:
    fenced_matches = list(FENCED_JSON_RE.finditer(text))
    if fenced_matches:
        return fenced_matches[-1].group("body")
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else None


def _normalize_scalar(value: Any, option_map: dict[str, int], question_id: str) -> int:
    token = str(value).strip().strip('"').strip("'")
    if token in option_map:
        return option_map[token]
    upper = token.upper()
    if upper in option_map:
        return option_map[upper]
    raise ValueError(f"Unsupported answer value for {question_id}: {value!r}")


def parse_answers(
    text: str,
    snapshot: dict[str, Any] | None = None,
) -> dict[str, int]:
    snapshot = snapshot or load_snapshot()
    questions = question_lookup(snapshot)

    option_maps: dict[str, dict[str, int]] = {}
    for question in questions.values():
        values: dict[str, int] = {}
        for index, option in enumerate(question["options"]):
            values[str(option["value"])] = int(option["value"])
            values[chr(ord("A") + index)] = int(option["value"])
        option_maps[question["id"]] = values

    parsed: dict[str, int] = {}
    blob = _extract_json_blob(text)
    if blob:
        try:
            payload = json.loads(blob)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            for key, value in payload.items():
                normalized_key = str(key)
                if normalized_key not in option_maps:
                    continue
                parsed[normalized_key] = _normalize_scalar(
                    value,
                    option_maps[normalized_key],
                    normalized_key,
                )

    if not parsed:
        for match in PAIR_RE.finditer(text):
            key = match.group("key")
            value = match.group("value")
            parsed[key] = _normalize_scalar(value, option_maps[key], key)

    expected = list(question["id"] for question in snapshot["specialQuestions"]) + list(
        question["id"] for question in snapshot["questions"]
    )
    missing = [question_id for question_id in expected if question_id not in parsed]
    if missing:
        raise ValueError(f"Missing answers: {', '.join(missing)}")

    return {question_id: parsed[question_id] for question_id in expected}
