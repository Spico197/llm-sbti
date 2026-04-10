#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from sbti_eval.answer_parsing import parse_answers
from sbti_eval.data import DEFAULT_SNAPSHOT_PATH, load_snapshot
from sbti_eval.openrouter import (
    DEFAULT_BASE_URL,
    OpenRouterHTTPError,
    chat_completion,
    estimate_model_cost_usd,
    fetch_models,
    is_free_model,
    is_text_evaluable,
    load_models_file,
    resolve_api_key,
    save_models,
)
from sbti_eval.prompting import build_messages
from sbti_eval.scoring import score_answers


def load_project_env(repo_root: Path) -> None:
    env_path = repo_root / ".env"
    if not env_path.exists():
        return

    try:
        from dotenv import load_dotenv  # type: ignore
    except ImportError:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
        return

    load_dotenv(env_path, override=False)


def collapse_system_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    system_parts = [
        message["content"] for message in messages if message["role"] == "system"
    ]
    if not system_parts:
        return messages

    collapsed: list[dict[str, str]] = []
    merged = "\n\n".join(system_parts).strip()
    injected = False
    for message in messages:
        if message["role"] == "system":
            continue
        if not injected and message["role"] == "user":
            collapsed.append(
                {
                    "role": "user",
                    "content": f"额外硬性要求：\n{merged}\n\n{message['content']}",
                }
            )
            injected = True
        else:
            collapsed.append(message)

    if not injected:
        collapsed.insert(0, {"role": "user", "content": merged})
    return collapsed


def load_platforms(config_path: Path) -> dict[str, dict[str, Any]]:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        platforms = raw.get("platforms", raw)
    else:
        raise ValueError("Unsupported platforms config format.")
    if not isinstance(platforms, dict):
        raise ValueError("Platforms config must be an object keyed by platform name.")
    return {str(name): dict(config) for name, config in platforms.items()}


def resolve_platform_config(
    entry: dict[str, Any],
    platforms: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], str | None]:
    merged = dict(entry)
    platform_name = entry.get("platform")
    platform_config = {}
    if platform_name:
        platform_config = dict(platforms.get(str(platform_name), {}))
        if not platform_config:
            return (
                merged,
                f"{entry.get('label', entry.get('id', 'unknown'))}: platform not found ({platform_name})",
            )

    for key in ("base_url", "api_key", "api_key_env"):
        if key not in merged and key in platform_config:
            merged[key] = platform_config[key]

    default_request_overrides = platform_config.get("request_overrides") or {}
    request_overrides = merged.get("request_overrides") or {}
    if default_request_overrides or request_overrides:
        merged["request_overrides"] = {
            **default_request_overrides,
            **request_overrides,
        }

    return merged, None


def load_target_models(
    config_path: Path,
    platforms_path: Path,
    live_models: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    platforms = load_platforms(platforms_path)

    if isinstance(raw, dict):
        entries = raw.get("models", [])
    elif isinstance(raw, list):
        entries = raw
    else:
        raise ValueError("Unsupported models config format.")

    live_by_id = {model["id"]: model for model in live_models}
    selected: list[dict[str, Any]] = []
    skipped: list[str] = []

    for entry in entries:
        if isinstance(entry, str):
            label = entry
            model_id = entry
            enabled = True
            extra = {}
        elif isinstance(entry, dict):
            extra, platform_error = resolve_platform_config(dict(entry), platforms)
            if platform_error:
                skipped.append(platform_error)
                continue
            label = str(
                extra.get("label") or extra.get("id") or extra.get("name") or "unknown"
            )
            model_id = extra.get("id") or extra.get("name")
            enabled = extra.get("enabled", True)
        else:
            skipped.append(f"Unsupported models config entry: {entry!r}")
            continue

        if not enabled:
            skipped.append(f"{label}: disabled in models file")
            continue

        if not model_id:
            skipped.append(f"{label}: missing model id")
            continue

        live_model = live_by_id.get(model_id)
        has_external_endpoint = bool(extra.get("base_url"))
        if not live_model and not has_external_endpoint:
            skipped.append(
                f"{label}: model id not found in live models list ({model_id})"
            )
            continue

        if live_model:
            base_model = dict(live_model)
        else:
            base_model = {
                "id": model_id,
                "name": extra.get("name") or label,
                "pricing": extra.get("pricing") or {},
            }

        selected.append(
            {
                **base_model,
                "_label": label,
                "_config": extra,
                "_extra_body": extra.get("request_overrides"),
                "_base_url": extra.get("base_url"),
                "_api_key": extra.get("api_key"),
                "_api_key_env": extra.get("api_key_env"),
                "_platform": extra.get("platform"),
                "_request_format": extra.get("request_format", "chat_completions"),
                "_token_field": extra.get("token_field", "max_tokens"),
            }
        )

    return selected, skipped


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate OpenRouter models against the sbti.how question bank.",
    )
    parser.add_argument(
        "--snapshot",
        default=str(DEFAULT_SNAPSHOT_PATH),
        help="Path to the local sbti.how JSON snapshot.",
    )
    parser.add_argument(
        "--models-file",
        default="data/openrouter_models_live.json",
        help="Path to the saved OpenRouter models payload.",
    )
    parser.add_argument(
        "-m",
        "--models",
        default="data/models.json",
        help="Path to the target models config file, for example data/models.json.",
    )
    parser.add_argument(
        "-p",
        "--platforms",
        default="data/platforms.json",
        help="Path to the platform config file, for example data/platforms.json.",
    )
    parser.add_argument(
        "--refresh-models",
        action="store_true",
        help="Fetch the latest OpenRouter model list before evaluation.",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="OpenRouter-compatible base URL.",
    )
    parser.add_argument(
        "--free-only",
        action="store_true",
        help="Evaluate only zero-cost models.",
    )
    parser.add_argument(
        "--model-regex",
        default="",
        help="Only include model IDs matching this regex.",
    )
    parser.add_argument(
        "--model-id",
        action="append",
        default=[],
        help="Exact model ID to include. Can be repeated.",
    )
    parser.add_argument(
        "--exclude-regex",
        default="",
        help="Exclude model IDs matching this regex.",
    )
    parser.add_argument(
        "--max-models",
        type=int,
        default=0,
        help="Optional hard cap after filtering.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=4,
        help="How many model calls to run in parallel.",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=8192,
        help="Response token cap passed to the chat completion endpoint.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=180,
        help="Per-request timeout in seconds.",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="How many times to retry a model after parse/request failure.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print filtered models and estimated cost, without calling them.",
    )
    parser.add_argument(
        "--output",
        default="",
        help="JSONL output path. Defaults to results/openrouter-sbti-<timestamp>.jsonl",
    )
    return parser.parse_args()


def estimate_prompt_tokens(messages: list[dict[str, str]]) -> int:
    total_chars = sum(len(message["content"]) for message in messages)
    return max(1, round(total_chars / 1.8))


def get_completion_tokens_estimate(
    model: dict[str, Any], default_max_tokens: int
) -> int:
    override = model.get("_extra_body") or {}
    value = default_max_tokens
    for key in ("max_completion_tokens", "max_tokens"):
        if key in override:
            value = override[key]
            break
    try:
        return int(value)
    except (TypeError, ValueError):
        return default_max_tokens


def select_models(
    models: list[dict[str, Any]],
    args: argparse.Namespace,
) -> list[dict[str, Any]]:
    selected = [model for model in models if is_text_evaluable(model)]
    if args.free_only:
        selected = [model for model in selected if is_free_model(model)]

    include_re = re.compile(args.model_regex) if args.model_regex else None
    exclude_re = re.compile(args.exclude_regex) if args.exclude_regex else None
    exact_ids = set(args.model_id or [])

    if exact_ids:
        selected = [model for model in selected if model["id"] in exact_ids]

    if include_re:
        selected = [model for model in selected if include_re.search(model["id"])]
    if exclude_re:
        selected = [model for model in selected if not exclude_re.search(model["id"])]

    selected.sort(key=lambda item: item["id"])
    if args.max_models > 0:
        selected = selected[: args.max_models]
    return selected


def filter_selected_models(
    models: list[dict[str, Any]],
    args: argparse.Namespace,
) -> list[dict[str, Any]]:
    selected = list(models)
    include_re = re.compile(args.model_regex) if args.model_regex else None
    exclude_re = re.compile(args.exclude_regex) if args.exclude_regex else None
    exact_ids = set(args.model_id or [])

    if exact_ids:
        selected = [model for model in selected if model["id"] in exact_ids]
    if include_re:
        selected = [model for model in selected if include_re.search(model["id"])]
    if exclude_re:
        selected = [model for model in selected if not exclude_re.search(model["id"])]

    selected.sort(key=lambda item: item["id"])
    if args.max_models > 0:
        selected = selected[: args.max_models]
    return selected


def build_output_paths(output_arg: str) -> tuple[Path, Path]:
    if output_arg:
        output_path = Path(output_arg)
    else:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output_path = REPO_ROOT / "results" / f"openrouter-sbti-{timestamp}.jsonl"
    summary_path = output_path.with_suffix(".summary.md")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path, summary_path


def evaluate_one(
    model: dict[str, Any],
    *,
    snapshot: dict[str, Any],
    messages: list[dict[str, str]],
    api_key: str,
    base_url: str,
    max_tokens: int,
    timeout: int,
    retries: int,
) -> dict[str, Any]:
    last_error = "unknown error"
    current_messages = messages
    for attempt in range(1, retries + 2):
        try:
            resolved_api_key = model.get("_api_key")
            if not resolved_api_key and model.get("_api_key_env"):
                resolved_api_key = __import__("os").environ.get(model["_api_key_env"])
            content, raw_payload = chat_completion(
                model_id=model["id"],
                messages=current_messages,
                api_key=resolved_api_key or api_key,
                base_url=model.get("_base_url") or base_url,
                max_tokens=max_tokens,
                timeout=timeout,
                extra_body=model.get("_extra_body"),
                request_format=model.get("_request_format", "chat_completions"),
                token_field=model.get("_token_field", "max_tokens"),
            )
            answers = parse_answers(content, snapshot=snapshot)
            scored = score_answers(answers, snapshot=snapshot)
            return {
                "status": "ok",
                "attempt": attempt,
                "model_id": model["id"],
                "model_name": model.get("name"),
                "is_free": is_free_model(model),
                "answers": answers,
                "signature": scored["signature"],
                "final_type": {
                    "code": scored["final_type"]["code"],
                    "cn": scored["final_type"]["cn"],
                },
                "best_normal": {
                    "code": scored["best_normal"]["code"],
                    "cn": scored["best_normal"]["cn"],
                    "similarity": scored["best_normal"]["similarity"],
                    "distance": scored["best_normal"]["distance"],
                    "exact": scored["best_normal"]["exact"],
                },
                "top3": [
                    {
                        "code": candidate["code"],
                        "cn": candidate["cn"],
                        "similarity": candidate["similarity"],
                        "distance": candidate["distance"],
                        "exact": candidate["exact"],
                    }
                    for candidate in scored["ranked"][:3]
                ],
                "special": scored["special"],
                "drunk_triggered": scored["drunk_triggered"],
                "raw_response": content,
                "raw_payload": raw_payload,
            }
        except OpenRouterHTTPError as exc:
            if (
                exc.status_code == 400
                and "Developer instruction is not enabled" in exc.body_text
                and current_messages is messages
            ):
                current_messages = collapse_system_messages(messages)
                last_error = f"{exc} (retrying without system role)"
                continue

            retry_after = exc.retry_after_seconds
            if (
                exc.status_code == 429
                and retry_after is not None
                and attempt <= retries + 1
            ):
                last_error = f"{exc} (sleeping {retry_after + 1}s before retry)"
                time.sleep(retry_after + 1)
                continue

            last_error = str(exc)
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)

    return {
        "status": "error",
        "model_id": model["id"],
        "model_name": model.get("name"),
        "is_free": is_free_model(model),
        "error": last_error,
    }


def write_summary(
    *,
    summary_path: Path,
    results: list[dict[str, Any]],
    candidate_count: int,
    prompt_tokens_est: int,
    completion_tokens_est: int,
    estimated_cost: float | None,
) -> None:
    successes = [row for row in results if row["status"] == "ok"]
    failures = [row for row in results if row["status"] != "ok"]
    counter = Counter(
        (row["final_type"]["code"], row["final_type"]["cn"]) for row in successes
    )

    lines = [
        "# OpenRouter SBTI Summary",
        "",
        f"- Evaluated candidates: {candidate_count}",
        f"- Successful runs: {len(successes)}",
        f"- Failed runs: {len(failures)}",
        f"- Prompt token estimate per model: ~{prompt_tokens_est}",
        f"- Completion token estimate per model: ~{completion_tokens_est}",
        f"- Rough total cost estimate: {'unknown' if estimated_cost is None else f'${estimated_cost:.2f}'}",
        "",
        "## Type Distribution",
        "",
    ]

    if counter:
        for (code, cn), count in counter.most_common():
            lines.append(f"- {code}（{cn}）: {count}")
    else:
        lines.append("- No successful runs.")

    lines.extend(["", "## Failed Models", ""])
    if failures:
        for failure in failures:
            lines.append(
                f"- {failure['model_id']}: {failure.get('error', 'unknown error')}"
            )
    else:
        lines.append("- None.")

    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    load_project_env(REPO_ROOT)
    snapshot = load_snapshot(args.snapshot)
    messages = build_messages(snapshot=snapshot)
    models_path = REPO_ROOT / args.models_file
    platforms_path = REPO_ROOT / args.platforms
    if args.refresh_models or not models_path.exists():
        payload = fetch_models(base_url=args.base_url, timeout=args.timeout)
        models_path.parent.mkdir(parents=True, exist_ok=True)
        save_models(payload, models_path)

    models = load_models_file(models_path)
    if args.models:
        selected_models, skipped_models = load_target_models(
            REPO_ROOT / args.models, platforms_path, models
        )
        selected_models = filter_selected_models(selected_models, args)
    else:
        selected_models = select_models(models, args)
        skipped_models = []
    prompt_tokens_est = estimate_prompt_tokens(messages)
    completion_tokens_est = max(
        (
            get_completion_tokens_estimate(model, args.max_tokens)
            for model in selected_models
        ),
        default=args.max_tokens,
    )

    estimated_cost = 0.0
    cost_known = False
    for model in selected_models:
        completion_estimate = get_completion_tokens_estimate(model, args.max_tokens)
        model_cost = estimate_model_cost_usd(
            model,
            prompt_tokens=prompt_tokens_est,
            completion_tokens=completion_estimate,
        )
        if model_cost is None:
            continue
        estimated_cost += model_cost
        cost_known = True
    estimated_cost_value = estimated_cost if cost_known else None

    if args.dry_run:
        print(f"candidate_models={len(selected_models)}")
        print(f"prompt_tokens_est~{prompt_tokens_est}")
        print(f"completion_tokens_est~{completion_tokens_est}")
        if estimated_cost_value is None:
            print("rough_total_cost_usd=unknown")
        else:
            print(f"rough_total_cost_usd~{estimated_cost_value:.2f}")
        for model in selected_models:
            print(model["id"])
        if skipped_models:
            print("skipped_models:")
            for item in skipped_models:
                print(item)
        return 0

    api_key = resolve_api_key()
    if not api_key:
        print(
            "Missing OPENROUTER_API_KEY or OPENAI_API_KEY in the environment.",
            file=sys.stderr,
        )
        return 2

    for item in skipped_models:
        print(f"[skip] {item}")

    output_path, summary_path = build_output_paths(args.output)
    results: list[dict[str, Any]] = []

    with output_path.open("w", encoding="utf-8") as handle:
        with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as executor:
            future_map = {
                executor.submit(
                    evaluate_one,
                    model,
                    snapshot=snapshot,
                    messages=messages,
                    api_key=api_key,
                    base_url=args.base_url,
                    max_tokens=args.max_tokens,
                    timeout=args.timeout,
                    retries=args.retries,
                ): model
                for model in selected_models
            }

            for future in as_completed(future_map):
                row = future.result()
                results.append(row)
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                handle.flush()
                if row["status"] == "ok":
                    print(
                        f"[ok] {row['model_id']} -> {row['final_type']['code']} {row['signature']}",
                    )
                else:
                    print(
                        f"[err] {row['model_id']} -> {row.get('error', 'unknown error')}"
                    )

    write_summary(
        summary_path=summary_path,
        results=results,
        candidate_count=len(selected_models),
        prompt_tokens_est=prompt_tokens_est,
        completion_tokens_est=completion_tokens_est,
        estimated_cost=estimated_cost_value,
    )

    print(f"jsonl={output_path}")
    print(f"summary={summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
