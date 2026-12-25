# TIPO study notes (2026-12-25)

Source: arXiv 2411.08127v3 (ICLR 2026, KohakuBlueleaf et al.) + HF model cards
(KBlueLeaf/TIPO-100M/200M/500M, TIPO-v2.1-1B-A200M) + z-tipo-extension README +
KGen repo (scripts/example.py, tipo-test.py, Appendix D base64 examples decoded).

## What TIPO is, mechanically
- A tiny **completion** LM (100M-500M LLaMA; v2.1 = 1B-A200M MoE, KohakUwU arch),
  trained ONLY on prompt-shaped text: Danbooru2023 tags + GBC10M/CoyoHD-11M/
  LAION-COCO NL captions, 30M+ pairs, ~40B tokens. No chat, no instruction-tuning,
  no vision. Runs in ~1 s / ~1 GB VRAM; used via z-tipo-extension (SD-WebUI/Forge/
  ComfyUI) as "text presampling".
- Training objective is literally concat with prefix preservation:
  `p_s = concat(T_s)` (tag-subset), `p_o = concat(T)`; for NL the first sentence is
  always kept: `p_s = concat(S_s)`, `p_o = concat(S_s, S)`. The model learns
  "continue a caption the way the T2I training corpus writes captions".
- Task tokens select the transform: `<|tag_to_long|> <|long_to_tag|> <|short_to_tag|>
  <|short_to_long|>` + composites (`short_to_tag_to_long` = the extension's default
  flow: expand tags first, then NL from the expanded tags).

## Wire format (Appendix D, decoded)
Model input:
```
meta: absurdres
rating: safe
artist: ciloranko, maccha (mochancc), ningen mame, ask (askzy)
quality: masterpiece, newest
aspect_ratio: 1.0
target: <|short|> <|short_to_tag|>
short: A girl sits in a cozy cafe, cradling a cup of coffee in her hand
tag: 1girl, solo
```
Model output (continuation):
```
tag: 1girl, solo, sitting, closed mouth, jewelry, long hair, looking at viewer,
crossed legs, plant, table, couch, bracelet, cup, smile, teacup, indoors, blue eyes,
blonde hair, holding
long: A girl sits in a cozy cafe, cradling a cup of coffee in her hand. The cafe has
large windows with green plants on the walls and a wooden table in front of her.
Behind her is a staircase leading to another room. The overall atmosphere of the
image is serene and inviting.
```
Final prompt handed to the diffusion model is NOT the raw tail-append; the extension
re-sorts everything into a slot template (default = Kohaku XL Zeta recommendation):
```
<|special|>, <|characters|>, <|copyrights|>, <|artist|>,

<|extended|>.

<|general|>,

<|generated|>.

<|quality|>, <|meta|>, <|rating|>
```
i.e.: `1girl, artist tags, general tags, NL paragraph(s), masterpiece, newest,
absurdres, safe` — NL sits between general and quality blocks.

## Style/length knobs (extension)
- tag length: very short 6-17 / short 18-35 / long 36-53 / very long 54-72 tags
- NL length: 1-2 / 2-4 / 4-6 / 6-8 sentences (NL style = GBC-ish: short lowercase
  declaratives, "on the left side of the image, ..." spatial narration)
- sampling: temperature + its own seed (prompt-gen determinism independent of image seed)
- ban tags (regex blacklist), upsampling timing before/after other prompt processing
- caption can be generated blind at gen-time OR grounded afterwards (that's us)

## Ablation that matters (paper Table 4)
Naive text-completion (append model continuation directly to user input) vs full
TIPO (formatted multi-task expansion): corrupt score 0.680 (orig) / 0.813
(completion) / 0.897 (TIPO). The paper: "user input is unlikely to be part of a
good prompt" — grouping/format contributes more than extra tokens. (Their concern is
hallucinated continuation drifting off-intent; our image-grounded captions can't
contradict the image, so our tail-append is the grounded special case.)
Appendix G.5 conclusion: "a concise NL prompt with core tag-based critical
information is an effective, suggested form for most use cases" — exactly the
tags+caption combo we already ship.

## Our adaptation (AstolfoRF temp-astolfo job used this)
`<original tags>, <2-3 sentence grounded prose caption>` — same-seed re-run.
TIPO-flavored variant when needed:
```
1boy, astolfo, asanagi,
solo, pov, penis, sex, anal, cum, condom, steam, santa costume, anthro, furry,
<grounded NL caption>.
newest, absurdres, explicit
```
Notes for our pipeline worth keeping:
1. Keep quality/meta/rating-ish tokens at the END (danbooru convention, TIPO default).
2. Character/artist early; NL paragraph after general tags.
3. Target 4-6 short NL sentences; spatial narration reads well to SDXL text encoders.
4. Pin vision-LLM temperature/seed for reproducible captions (mirror TIPO's prompt seed).
5. TIPO's real niche = blind expansion from a 1-line user prompt; in our curated
   regenerate loop the image already exists, so captioning beats presampling.
