from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = (
    os.environ.get("OPENROUTER_BASE_URL")
    or os.environ.get("OPENAI_BASE_URL")
    or "https://openrouter.ai/api/v1"
)


class OpenRouterError(RuntimeError):
    """Base error for OpenRouter requests."""


class OpenRouterHTTPError(OpenRouterError):
    def __init__(
        self,
        status_code: int,
        body_text: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(f"HTTP {status_code}: {body_text}")
        self.status_code = status_code
        self.body_text = body_text
        self.payload = payload or {}

    @property
    def retry_after_seconds(self) -> int | None:
        metadata = (self.payload.get("error") or {}).get("metadata") or {}
        headers = metadata.get("headers") or {}
        reset_raw = headers.get("X-RateLimit-Reset")
        if not reset_raw:
            return None
        try:
            reset_ms = int(reset_raw)
        except (TypeError, ValueError):
            return None
        return max(0, int(reset_ms / 1000 - time.time()))


def resolve_api_key() -> str | None:
    return os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY")


def load_models_file(path: str | Path) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "data" in payload:
        return list(payload["data"])
    if isinstance(payload, list):
        return list(payload)
    raise ValueError("Unsupported models payload format.")


def fetch_models(
    *,
    base_url: str = DEFAULT_BASE_URL,
    timeout: int = 60,
) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/models",
        headers={"Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def save_models(payload: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def is_text_evaluable(model: dict[str, Any]) -> bool:
    architecture = model.get("architecture") or {}
    inputs = set(architecture.get("input_modalities") or [])
    outputs = set(architecture.get("output_modalities") or [])
    return "text" in inputs and outputs == {"text"}


def is_free_model(model: dict[str, Any]) -> bool:
    pricing = model.get("pricing") or {}
    return pricing.get("prompt") == "0" and pricing.get("completion") == "0"


def estimate_model_cost_usd(
    model: dict[str, Any],
    *,
    prompt_tokens: int,
    completion_tokens: int,
) -> float | None:
    pricing = model.get("pricing") or {}
    try:
        prompt_price = float(pricing.get("prompt", 0))
        completion_price = float(pricing.get("completion", 0))
    except (TypeError, ValueError):
        return None
    if prompt_price < 0 or completion_price < 0:
        return None
    return prompt_tokens * prompt_price + completion_tokens * completion_price


def _render_prompt(messages: list[dict[str, str]]) -> str:
    role_names = {
        "system": "System",
        "user": "User",
        "assistant": "Assistant",
    }
    parts: list[str] = []
    for message in messages:
        role = role_names.get(message.get("role", ""), "User")
        parts.append(f"{role}:\n{message.get('content', '').strip()}")
    parts.append("Assistant:\n")
    return "\n\n".join(parts)


def _build_request_payload(
    *,
    model_id: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    extra_body: dict[str, Any] | None = None,
    request_format: str = "chat_completions",
    token_field: str = "max_tokens",
) -> tuple[str, dict[str, Any]]:
    payload: dict[str, Any] = {"model": model_id}
    if request_format == "chat_completions":
        endpoint_path = "chat/completions"
        payload["messages"] = messages
    elif request_format == "completions":
        endpoint_path = "completions"
        payload["prompt"] = _render_prompt(messages)
    else:
        raise ValueError(f"Unsupported request format: {request_format}")

    token_keys = {"max_tokens", "max_completion_tokens"}
    if not extra_body or token_keys.isdisjoint(extra_body):
        payload[token_field] = max_tokens
    if extra_body:
        payload.update(extra_body)
    return endpoint_path, payload


def _extract_content_text(payload: dict[str, Any]) -> str:
    choices = payload.get("choices") or []
    if not choices:
        raise ValueError(f"OpenRouter response does not contain choices: {payload}")
    if isinstance(choices[0].get("text"), str) and choices[0]["text"].strip():
        return choices[0]["text"]
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        if isinstance(content.get("text"), str):
            return content["text"]
        if isinstance(content.get("content"), str):
            return content["content"]
    if isinstance(content, list):
        chunks: list[str] = []
        for item in content:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict) and item.get("type") in {"text", "output_text"}:
                chunks.append(str(item.get("text", "")))
            elif isinstance(item, dict) and isinstance(item.get("content"), str):
                chunks.append(str(item.get("content", "")))
        joined = "".join(chunks).strip()
        if joined:
            return joined

    # Some reasoning-capable providers may return `content: null` while putting
    # the final text into alternate fields.
    for key in ("output_text", "text", "answer", "reasoning", "reasoning_content"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            return value

    delta = choices[0].get("delta") or {}
    for key in ("content", "text"):
        value = delta.get(key)
        if isinstance(value, str) and value.strip():
            return value

    raise ValueError(f"Unsupported response content format: {payload}")


def chat_completion(
    *,
    model_id: str,
    messages: list[dict[str, str]],
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    max_tokens: int = 800,
    timeout: int = 120,
    extra_body: dict[str, Any] | None = None,
    request_format: str = "chat_completions",
    token_field: str = "max_tokens",
) -> tuple[str, dict[str, Any]]:
    endpoint_path, payload = _build_request_payload(
        model_id=model_id,
        messages=messages,
        max_tokens=max_tokens,
        extra_body=extra_body,
        request_format=request_format,
        token_field=token_field,
    )
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/{endpoint_path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost",
            "X-Title": "llm-sbti",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed_body = json.loads(body)
        except json.JSONDecodeError:
            parsed_body = None
        raise OpenRouterHTTPError(exc.code, body, parsed_body) from exc
    except urllib.error.URLError as exc:
        raise OpenRouterError(f"Network error: {exc}") from exc

    return _extract_content_text(raw_payload), raw_payload
