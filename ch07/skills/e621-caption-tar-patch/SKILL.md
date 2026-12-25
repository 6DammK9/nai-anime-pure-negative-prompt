---
name: e621-caption-tar-patch
description: Use when patching broken e621 caption tar shards.
version: 1.0.0
author: Hermes
license: MIT
metadata:
  hermes:
    tags: [e621, captioning, tar, dataset, vlm]
    related_skills: [reforge-gradio-api]
---

## When to Use
Told to detect/fix captions in `e621_2024-captions-1ktar` shards that are e621 tag dumps
instead of prose; scaling to the full `0000.tar`-`0999.tar` set; or classifying tag-vs-prose
caption text cheaply.

# Patching broken e621 caption tars

Context: HF `6DammK9/e621_2024-captions-1ktar` = 1000 shards `NNN.tar`, each ~4.2k members
`<postid>.caption` (plain ustar, mtime=0, mode 0644, member name < 100 chars — safe to
rebuild headers by hand). ~13-22% of captions are e621 **tag dumps** instead of prose.
Images: `NebulaeWis/e621-2024-webp-4Mpixel` `data-NNN.tar` + gap-filler
`deepghs/e621_newest-webp-4Mpixel` `data2-NNN.tar` (shard 0014: 3991 + 964 covered all).
Tags themselves need not be preserved (stored in a separate repo).

## Detection (CPU-cheap, no ML — validated on shard 0014)
whitespace tokens; **taglist iff** taglike-ratio>0.9 (charset `^[a-z0-9][a-z0-9_.()/\:*+-']*$`)
AND zero capitalized tokens AND English-stopword ratio<0.03 AND >=95% alphabetically
non-decreasing. The *alphabetical-sorted* signal is the key discriminator (e621 dumps tags
sorted; prose never is) — underscore/comma-density rules alone miss ~45% of dumps
(single-word tags dilute underscore ratio). Good captions: single paragraph, no newlines,
~89% start "The image ...", median ~1350 chars.

## Pipeline
`scripts/patch_captions.py` (copy in this skill; proven copy: `C:\Users\user\.hermes\workspace-261222\patch_captions.py`).
Run from the directory holding the shard; all phases resumable:
```bash
python patch_captions.py scan    --tar 0014.tar                       # -> 0014.scan.json
python patch_captions.py extract --tar 0014.tar --images data-0014.tar data2-0014.tar
python patch_captions.py caption --tar 0014.tar --workers 8           # -> newcaps/*.caption
python patch_captions.py apply   --tar 0014.tar                       # in-place, .orig backup once
python patch_captions.py verify  --tar 0014.tar                       # stream-rescan patched tar
```
Backend: vLLM OpenAI-compatible vision `http://192.168.50.158:8000/v1`, model
`Qwen3.8-Flash-Next` (env CAP_BASE_URL/CAP_MODEL/CAP_API_KEY override). Images resized to
JPEG max-side 768 q85. Prompt asks for ONE literal paragraph, blunt anatomical words,
100-220 words, incl. art style/framing/visible text; output whitespace-collapsed to one
line and re-classified before accept (rejects tag-dump/empty/refusal-ish outputs, retries).

## Measured (2026-12-23, shard 0014: 4208 members, 550 broken)
550/550 captioned in 555s @8 workers (~1 img/s aggregate, 0 errors, 0 refusals);
apply+verify <10s; unchanged members verified byte-identical vs `.orig`, member order /
mtime / mode preserved; patched tar = 4208/4208 prose. Scale estimate (~1M broken in 1000
shards): ~11.5 days @8 workers — test 16-24 workers for vLLM headroom before committing;
per-shard cycle ~10-12 min @8 workers. Residual quality risk: single-act misidentification
e.g. cunnilingus vs penetration; ~1 act error in 3-image spot check — inherent VLM noise.

## Pitfalls
- GNU tar `-C dir` AFTER member specs silently extracts to CWD — put `-C imgs` BEFORE `-T list.txt`.
- Write tar `-T` name-lists from Python with `newline="\n"` (Windows text mode injects `\r` → "Not found in archive" ×492).
- In-place rebuild = raw 512-byte block walk: copy headers verbatim, for replaced members patch size `b"%011o\0"` at 124:136, blank 148:156 then write checksum `b"%06o\0 "`; copy trailing zero blocks. 8.5MB shard → instant.
- Broken captions whose image is absent from data-NNN.tar usually exist in data2-NNN.tar (58/550 in shard 0014) — check both before declaring unpatchable.
