#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]

if str(REPO_ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(REPO_ROOT))

from sbti_eval.data import load_snapshot
from sbti_eval.prompting import build_messages

FENCED_JSON_RE = re.compile(
    r"```json\s*(?P<body>\{.*?\})\s*```",
    re.IGNORECASE | re.DOTALL,
)
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
DISPLAY_NAME_OVERRIDES = {
    "gpt-5.4": "gpt-5.4",
    "claude-opus-4-6": "opus-4.6",
    "x-ai/grok-4.20": "grok-4.20",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert one evaluation JSONL file into web/model_result.json.",
    )
    parser.add_argument(
        "--snapshot",
        default="data/sbti_how_snapshot.json",
        help="Path to the local SBTI snapshot JSON file.",
    )
    parser.add_argument(
        "--input",
        default="results/eval-jsonmd-20260410.jsonl",
        help="Path to the source evaluation JSONL file.",
    )
    parser.add_argument(
        "--output",
        default="web/model_result.json",
        help="Path to the generated website data JSON file.",
    )
    return parser.parse_args()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        rows.append(json.loads(stripped))
    return rows


def slugify(value: str) -> str:
    normalized = NON_ALNUM_RE.sub("-", value.lower()).strip("-")
    return normalized or "model"


def unique_slug(model_id: str, used: set[str]) -> str:
    base = slugify(model_id)
    slug = base
    index = 2
    while slug in used:
        slug = f"{base}-{index}"
        index += 1
    used.add(slug)
    return slug


def extract_final_json_text(raw_response: str, answers: dict[str, int]) -> str:
    matches = list(FENCED_JSON_RE.finditer(raw_response or ""))
    if matches:
        body = matches[-1].group("body").strip()
        try:
            return json.dumps(
                json.loads(body),
                ensure_ascii=False,
                indent=2,
                sort_keys=False,
            )
        except json.JSONDecodeError:
            return body
    return json.dumps(answers, ensure_ascii=False, indent=2, sort_keys=False)


def extract_reasoning_text(raw_payload: dict[str, Any] | None) -> str:
    if not isinstance(raw_payload, dict):
        return ""

    choices = raw_payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""

    message = choices[0].get("message")
    if not isinstance(message, dict):
        return ""

    parts: list[str] = []

    for key in ("reasoning_content", "reasoning"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())

    details = message.get("reasoning_details")
    if isinstance(details, list):
        for item in details:
            if not isinstance(item, dict):
                continue
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
    elif isinstance(details, dict):
        text = details.get("text")
        if isinstance(text, str) and text.strip():
            parts.append(text.strip())

    deduped: list[str] = []
    seen: set[str] = set()
    for part in parts:
        if part in seen:
            continue
        seen.add(part)
        deduped.append(part)

    return "\n\n".join(deduped)


def build_answers_review(
    *,
    answers: dict[str, int],
    snapshot: dict[str, Any],
) -> list[dict[str, Any]]:
    ordered_questions = [*snapshot["specialQuestions"], *snapshot["questions"]]
    review: list[dict[str, Any]] = []

    for index, question in enumerate(ordered_questions, start=1):
        selected_value = int(answers[question["id"]])
        selected_option = None
        options: list[dict[str, Any]] = []
        for option_index, option in enumerate(question["options"]):
            item = {
                "index": option_index,
                "label": option["label"],
                "value": int(option["value"]),
                "selected": int(option["value"]) == selected_value,
            }
            options.append(item)
            if item["selected"]:
                selected_option = item

        review.append(
            {
                "index": index,
                "id": question["id"],
                "text": question["text"],
                "special": bool(question.get("special", False)),
                "selected_value": selected_value,
                "selected_option_label": (
                    selected_option["label"] if selected_option else str(selected_value)
                ),
                "options": options,
            }
        )

    return review


def build_result_meta(row: dict[str, Any]) -> dict[str, Any]:
    best_normal = row["best_normal"]
    if row.get("drunk_triggered"):
        return {
            "mode_kicker": "隐藏人格已激活",
            "badge": "匹配度 100% · 酒精异常因子已接管",
            "sub": "乙醇亲和性过强，系统已直接跳过常规人格审判。",
            "secondary_type": best_normal,
            "fun_note": "本测试仅供娱乐。隐藏人格和 HHHH 兜底都属于系统故意埋的特殊分支，请勿把它当成医学、心理学、相学或命理学依据。",
        }

    if row.get("special") and row["final_type"]["code"] == "HHHH":
        return {
            "mode_kicker": "系统强制兜底",
            "badge": f"标准人格库最高匹配仅 {best_normal['similarity']}%",
            "sub": "标准人格库对你的脑回路集体罢工了，于是系统把你强制分配给了 HHHH。",
            "secondary_type": None,
            "fun_note": "本测试仅供娱乐。隐藏人格和 HHHH 兜底都属于系统故意埋的特殊分支，请勿把它当成医学、心理学、相学或命理学依据。",
        }

    return {
        "mode_kicker": "你的主类型",
        "badge": f"匹配度 {best_normal['similarity']}% · 精准命中 {best_normal['exact']}/15 维",
        "sub": "维度命中度较高，当前结果可视为你的第一人格画像。",
        "secondary_type": None,
        "fun_note": "本测试仅供娱乐，别把它当成诊断、面试、相亲、分手、算命或人生判决书。",
    }


def build_payload(
    *,
    source_path: Path,
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    rows = [row for row in load_jsonl(source_path) if row.get("status") == "ok"]
    messages = build_messages(snapshot=snapshot)
    type_library = snapshot["TYPE_LIBRARY"]
    used_slugs: set[str] = set()

    models: list[dict[str, Any]] = []
    for row in rows:
        final_type = row["final_type"]
        type_meta = type_library[final_type["code"]]
        model_name = DISPLAY_NAME_OVERRIDES.get(
            row["model_id"],
            row.get("model_name") or row["model_id"],
        )
        answers = {key: int(value) for key, value in row["answers"].items()}
        models.append(
            {
                "slug": unique_slug(row["model_id"], used_slugs),
                "model_id": row["model_id"],
                "model_name": model_name,
                "attempt": row.get("attempt"),
                "is_free": bool(row.get("is_free", False)),
                "signature": row["signature"],
                "final_type": {
                    "code": final_type["code"],
                    "cn": final_type["cn"],
                },
                "type_meta": {
                    "intro": type_meta["intro"],
                    "desc": type_meta["desc"],
                },
                "best_normal": row["best_normal"],
                "top3": row["top3"],
                "special": bool(row.get("special", False)),
                "drunk_triggered": bool(row.get("drunk_triggered", False)),
                "result_meta": build_result_meta(row),
                "answers_review": build_answers_review(
                    answers=answers,
                    snapshot=snapshot,
                ),
                "reasoning_text": extract_reasoning_text(row.get("raw_payload")),
                "final_json_text": extract_final_json_text(
                    row.get("raw_response", ""),
                    answers,
                ),
                "raw_response": row.get("raw_response", ""),
            }
        )

    models.sort(key=lambda item: (item["model_name"].lower(), item["model_id"].lower()))
    return {
        "prompt": {
            "messages": messages,
        },
        "models": models,
    }


def main() -> int:
    args = parse_args()
    snapshot = load_snapshot(REPO_ROOT / args.snapshot)
    source_path = REPO_ROOT / args.input
    output_path = REPO_ROOT / args.output
    payload = build_payload(source_path=source_path, snapshot=snapshot)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"generated={output_path}")
    print(f"models={len(payload['models'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
