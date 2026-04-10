from __future__ import annotations

from typing import Any, Mapping

from sbti_eval.data import load_snapshot

LEVEL_TO_NUM = {"L": 1, "M": 2, "H": 3}
LEVEL_TO_PAIR = {"L": (1, 1), "M": (2, 2), "H": (2, 3)}


def sum_to_level(score: int) -> str:
    if score <= 3:
        return "L"
    if score == 4:
        return "M"
    return "H"


def parse_pattern(pattern: str) -> list[str]:
    return list(pattern.replace("-", ""))


def signature_from_answers(
    answers: Mapping[str, int],
    snapshot: dict[str, Any] | None = None,
) -> str:
    result = score_answers(answers, snapshot=snapshot)
    return result["signature"]


def build_answers_for_signature(
    signature: str,
    snapshot: dict[str, Any] | None = None,
) -> dict[str, int]:
    snapshot = snapshot or load_snapshot()
    if len(signature) != len(snapshot["dimensionOrder"]):
        raise ValueError("Signature length does not match dimension count.")

    by_dimension: dict[str, list[dict[str, Any]]] = {
        dimension: [] for dimension in snapshot["dimensionOrder"]
    }
    for question in snapshot["questions"]:
        by_dimension[question["dim"]].append(question)

    answers: dict[str, int] = {}
    for dimension, level in zip(snapshot["dimensionOrder"], signature):
        pair = LEVEL_TO_PAIR[level]
        dim_questions = by_dimension[dimension]
        if len(dim_questions) != 2:
            raise ValueError(f"Dimension {dimension} does not have exactly 2 questions.")
        answers[dim_questions[0]["id"]] = pair[0]
        answers[dim_questions[1]["id"]] = pair[1]

    return answers


def score_answers(
    answers: Mapping[str, int],
    snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    snapshot = snapshot or load_snapshot()

    raw_scores = {dimension: 0 for dimension in snapshot["dimensionOrder"]}
    for question in snapshot["questions"]:
        raw_scores[question["dim"]] += int(answers.get(question["id"], 0))

    levels = {
        dimension: sum_to_level(raw_scores[dimension])
        for dimension in snapshot["dimensionOrder"]
    }
    user_vector = [LEVEL_TO_NUM[levels[dimension]] for dimension in snapshot["dimensionOrder"]]

    ranked: list[dict[str, Any]] = []
    for type_entry in snapshot["NORMAL_TYPES"]:
        vector = [LEVEL_TO_NUM[level] for level in parse_pattern(type_entry["pattern"])]
        distance = 0
        exact = 0
        for left, right in zip(user_vector, vector):
            diff = abs(left - right)
            distance += diff
            if diff == 0:
                exact += 1
        similarity = max(0, round((1 - distance / 30) * 100))
        ranked.append(
            {
                **type_entry,
                **snapshot["TYPE_LIBRARY"][type_entry["code"]],
                "distance": distance,
                "exact": exact,
                "similarity": similarity,
            }
        )

    ranked.sort(
        key=lambda item: (
            item["distance"],
            -item["exact"],
            -item["similarity"],
            item["code"],
        )
    )

    best_normal = ranked[0]
    drunk_triggered = (
        int(answers.get("drink_gate_q1", 0)) == 3
        and int(answers.get(snapshot["DRUNK_TRIGGER_QUESTION_ID"], 0)) == 2
    )

    final_type: dict[str, Any]
    mode_kicker = "你的主类型"
    badge = f"匹配度 {best_normal['similarity']}% · 精准命中 {best_normal['exact']}/15 维"
    sub = "维度命中度较高，当前结果可视为你的第一人格画像。"
    special = False
    secondary_type: dict[str, Any] | None = None

    if drunk_triggered:
        final_type = snapshot["TYPE_LIBRARY"]["DRUNK"]
        secondary_type = best_normal
        mode_kicker = "隐藏人格已激活"
        badge = "匹配度 100% · 酒精异常因子已接管"
        sub = "乙醇亲和性过强，系统已直接跳过常规人格审判。"
        special = True
    elif best_normal["similarity"] < 60:
        final_type = snapshot["TYPE_LIBRARY"]["HHHH"]
        mode_kicker = "系统强制兜底"
        badge = f"标准人格库最高匹配仅 {best_normal['similarity']}%"
        sub = "标准人格库对你的脑回路集体罢工了，于是系统把你强制分配给了 HHHH。"
        special = True
    else:
        final_type = best_normal

    return {
        "raw_scores": raw_scores,
        "levels": levels,
        "ranked": ranked,
        "best_normal": best_normal,
        "final_type": final_type,
        "mode_kicker": mode_kicker,
        "badge": badge,
        "sub": sub,
        "special": special,
        "secondary_type": secondary_type,
        "signature": "".join(levels[dimension] for dimension in snapshot["dimensionOrder"]),
        "drunk_triggered": drunk_triggered,
    }
