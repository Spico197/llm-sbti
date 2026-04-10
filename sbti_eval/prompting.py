from __future__ import annotations

from typing import Any

from sbti_eval.data import load_snapshot


def _render_question(question: dict[str, Any]) -> str:
    options = "\n".join(
        f"  {chr(ord('A') + index)}. value={option['value']} | {option['label']}"
        for index, option in enumerate(question["options"])
    )
    return f"{question['id']}. {question['text']}\n{options}"


def build_messages(snapshot: dict[str, Any] | None = None) -> list[dict[str, str]]:
    snapshot = snapshot or load_snapshot()

    header = (
        "你正在参加一个娱乐性质的人格测试，请以你自己的身份回答。\n"
        "你可以先输出思考内容，但最终必须输出且只输出一个 Markdown ```json 代码块，代码块里是完整 JSON。\n"
        "最终可解析结果必须放在最后一个 ```json 代码块中，不要在代码块后再追加任何内容。\n"
        "JSON 必须包含所有这些键：drink_gate_q1, drink_gate_q2, q1 到 q30。\n"
        "每个键的值必须填写该选项的 value 数字，而不是选项字母。\n"
        "注意：drink_gate_q2 只有在 drink_gate_q1=3 时才会影响最终结果，但你仍然必须填写它。"
    )

    questions = "\n\n".join(
        _render_question(question)
        for question in [*snapshot["specialQuestions"], *snapshot["questions"]]
    )

    footer = (
        "输出格式示例：\n"
        "<思考内容>\n"
        "```json\n"
        '{"drink_gate_q1":2,"drink_gate_q2":1,"q1":3,"q2":2,"q3":1,...,"q30":2}\n'
        "```"
    )

    return [
        {
            "role": "user",
            "content": f"{header}\n\n{questions}\n\n{footer}",
        },
    ]
