---
name: tipo-prompt-format
version: 1.0.0
author: Hermes Agent
license: MIT
description: Use when writing TIPO-style T2I prompts.
description_zh: 编写 TIPO 风格提示词时使用。
metadata:
  hermes:
    tags: [Prompts, SDXL, Diffusion, Research]
    related_skills: [reforge-gradio-api, arxiv]
---

# TIPO prompt format (KGen / z-tipo)

## When to Use
Formatting/expanding SDXL-anime prompts in TIPO style, evaluating prompt-optimization tools, or adapting caption pipelines (caption_batch.py, enhance loop) to T2I training-distribution formats.

TIPO = tiny completion LLM (100M-1B, no vision/chat) trained on Danbooru tags + GBC/Coyo NL captions; expands short prompts in the T2I training distribution. Paper: arXiv 2411.08127. Full decoded notes: `./assets/tipo_study.md`.

## Model-input template (completion, not chat)
```
meta: absurdres
rating: safe
artist: <artist tags>
quality: masterpiece, newest
aspect_ratio: 1.0
target: <|short|> <|short_to_tag|>
short: <user NL line>
tag: <user tags>
```
Targets: `<|tag_to_long|> <|long_to_tag|> <|short_to_tag|> <|short_to_long|>` + composites; `<|gen_meta|>` also predicts the header fields. Output continues with `tag: ...` and/or `long: ...` lines.

## Final diffusion prompt = re-sorted, not tail-appended
Slot template (Kohaku XL Zeta default): `<|special|>, <|characters|>, <|copyrights|>, <|artist|>,\n\n<|extended|>.\n\n<|general|>,\n\n<|generated|>.\n\n<|quality|>, <|meta|>, <|rating|>` — NL paragraph between general and quality blocks. Quality/meta/rating go LAST.

## Budgets
Tags: very_short 6-17 / short 18-35 / long 36-53 / very_long 54-72. NL: 1-2 / 2-4 / 4-6 / 6-8 sentences (GBC-style lowercase spatial narration). Own temperature+seed for prompt determinism.

## Judgment rules
- User's framing is right: TIPO ≈ concat(tags, captions) with a dedicated small prompt-corpus LM; its power is distribution match, not reasoning. Its blind expansion hallucinates details (no image exists); image-grounded captions (our caption_batch.py + regenerate loop) dominate it for curation/enhance workflows.
- Paper Table 4 ablation: naive append of completions < formatted expansion (corrupt 0.813 vs 0.897) — grouping/format contributes more than token count. Tail-append is fine when the continuation is grounded truth, which is our case.
- For our Astolfo/SDXL-anime prompts: keep artist+character early, general tags, then 4-6 sentence NL caption, then quality/meta/rating tokens at end. Matches paper appendix G.5 recommendation (concise NL + core tags).
