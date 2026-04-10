# AGENTS.md

This file gives repo-specific guidance to coding agents working in this project.

## Project Purpose

This repository does three things:

1. Mirrors the `sbti.how` question bank and scoring logic locally.
2. Evaluates language models against that SBTI-style test.
3. Publishes a static GitHub Pages site from prebuilt JSON data.

## Key Paths

- `sbti_eval/`
  Core evaluation logic: parsing, scoring, prompt building, request client.
- `scripts/evaluate_openrouter_sbti.py`
  Main batch evaluation script.
- `scripts/build_model_result_json.py`
  Converts one result JSONL file into `web/model_result.json`.
- `data/models.json`
  Model list.
- `data/platforms.json`
  Platform-level base URLs and API key env names.
- `results/`
  Local-only evaluation outputs. This directory is ignored by git.
- `web/`
  Static site root for GitHub Pages.

## Current Data Flow

The website does not read `results/*.jsonl` directly.

It must read only:

- `web/model_result.json`

That file is currently generated from exactly one source file:

- `results/eval-jsonmd-20260410.jsonl`

If this source changes, regenerate the web JSON with:

```bash
python3 scripts/build_model_result_json.py \
  --snapshot data/sbti_how_snapshot.json \
  --input results/eval-jsonmd-20260410.jsonl \
  --output web/model_result.json
```

## Frontend Rules

- Keep the frontend framework-free unless the user explicitly asks for a framework.
- Preserve the current static-site model:
  - `web/index.html`
  - `web/assets/app.js`
  - `web/assets/styles.css`
  - `web/model_result.json`
- The frontend should render from prebuilt JSON, not from Python at request time.
- Prefer hash routing for detail views because it is the most robust option on GitHub Pages.

## Evaluation Rules

- Model and platform configuration should stay split:
  - models in `data/models.json`
  - platform connection data in `data/platforms.json`
- Secrets must stay in `.env`
- Do not hardcode API keys into tracked files
- Prompt/output compatibility changes should be implemented in reusable code paths, not ad hoc per script branch unless unavoidable

## Validation

Run tests after code changes:

```bash
python3 -m unittest discover -s tests -v
```

If website data shape changes, also regenerate and inspect:

```bash
python3 scripts/build_model_result_json.py \
  --snapshot data/sbti_how_snapshot.json \
  --input results/eval-jsonmd-20260410.jsonl \
  --output web/model_result.json
```

## Editing Notes

- `results/` is ignored and should be treated as local working output.
- `web/model_result.json` is a tracked artifact and is part of the deployable site.
- Keep README in Chinese unless the user asks otherwise.
- When updating the Pages workflow, prefer official GitHub actions and valid released versions.
