---
name: e621-caption-tar-patch
description: Use when patching broken e621 caption tar shards.
version: 1.1.0
author: Hermes
license: MIT
metadata:
  hermes:
    tags: [e621, captioning, tar, dataset, vlm]
    related_skills: [reforge-gradio-api]
---

## When to Use
Told to detect/fix captions in `e621_2024-captions-1ktar` shards that are e621 tag dumps
instead of prose; scaling to the full `0000.tar`-`0999.tar` set; classifying tag-vs-prose
caption text cheaply; or regenerating the HF `meta_*.json` archives from patched shards.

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
Canonical scripts live in THIS skill's `scripts/` dir — run them in place by absolute path;
never pick up stale copies from a workspace dir. Data workspace = `CAP_WS` env (default
`E:\workspace-261225`, shards under `captions\`); image tars = `CAP_IMGDIR` env (default
`E:\images`, holding both `data-NNNN.tar` main and `NNNN.tar` gap-filler sets).
`patch_captions.py` chdirs into its `--tar`'s own dir, so scan reports, `imgs/` and
`newcaps/` land next to the shard whatever the caller cwd; all phases resumable:
```bash
SK=C:/Users/lauts/AppData/Local/hermes/skills/user/e621-caption-tar-patch/scripts
python "$SK/patch_captions.py" scan    --tar 0014.tar                     # -> 0014.scan.json
python "$SK/patch_captions.py" extract --tar 0014.tar --images E:/images/data-0014.tar E:/images/0014.tar
python "$SK/patch_captions.py" caption --tar 0014.tar --workers 16        # -> newcaps/*.caption
python "$SK/patch_captions.py" apply   --tar 0014.tar                     # in-place, .orig backup once
python "$SK/patch_captions.py" verify  --tar 0014.tar                     # stream-rescan patched tar
```
Backend: vLLM OpenAI-compatible vision `http://192.168.50.158:8000/v1`, model
`Qwen3.8-Flash-Next` (env CAP_BASE_URL/CAP_MODEL/CAP_API_KEY override). Images resized to
JPEG max-side 768 q85. Prompt asks for ONE literal paragraph, blunt anatomical words,
100-220 words, incl. art style/framing/visible text; output whitespace-collapsed to one
line and re-classified before accept (rejects tag-dump/empty/refusal-ish outputs, retries).

### Fresh-machine harness (scripts all live in this skill's `scripts/`; proven 2026-12-25 on
D:\workspace-261225, workspace relocated to E:\workspace-261225 on 2026-12-31)
`download_captions.py` (stdlib, resumable, manifest.json read from CAP_WS — build it from the
HF tree API; repo files live under `captions/`, NOT repo root), `run_shards.py` (sequential
scan→…→verify per shard; launches the sibling `patch_captions.py` from the skill dir, not a
workspace copy; state in progress.json, halts if CAP_WS vanishes = drive gone, graceful stop
via STOP file, cleans imgs/newcaps per shard after verify), `status.py` → PROGRESS.md,
`spot_check.py` (new vs .orig parity), `residual_check.py`, `final_report.py`, `diag_tail.py`.
All take CAP_WS/CAP_IMGDIR env overrides (defaults: E:\workspace-261225, E:\images). Keep the
skill's `scripts/` dir script-only — logs/state/manifest belong in CAP_WS.
Gotchas: `extract` crashes unless `imgs/` and `newcaps/` exist first (run_shards creates them);
runner state names must match the CLI phase verbs exactly.

## HF metadata JSON (meta_cap.json) — same patch, no extraction needed
HF caption repo also ships `meta_cap.json` (5.5GB, one dict for ALL posts:
`{"<id>": {"caption": "..."}}`, **4,277,617 ids** — superset of the 4,193,697 tar members)
+ `meta_cap.tar.gz` (single member named `meta_cap.json`). Format is `json.dump(indent=2)` with
CRLF and ensure_ascii (pure-ASCII file, non-ASCII as `\uXXXX`): every entry is EXACTLY 3 lines
(`  "<id>": {` / `    "caption": "<one line>"` / `  },` last one `  }`) — stream line-by-line,
never json.load the whole file (RAM) and never extract the tar.gz. Values are single-line
because real newlines can't occur inside JSON strings.
`scripts/build_meta_cap.py`: streams meta_cap.json, replaces each broken id's value (ids =
scan.json "tags") with the exact text now in the patched shard tar, copies every other line
byte-verbatim; re-classifies passthroughs as audit. Proven (2026-12-31): map pass over 1000
tars ~5min, stream pass ~23min. Correct-run counters: entries=4,277,617 replaced=506,042
equal_passthru=1,593 (=imageless) bad_old=0 missing_count=0 passthru_tags_n=0.
`scripts/verify_pack_meta_cap_v2.py`: v1↔v2 line diff (changed lines only, all ∈ broken set,
all re-classify as prose, sample truth-checked against patched tar bytes), then packs
`meta_cap_v2.tar.gz` with **python tarfile** (member renamed back to base name `meta_cap.json`
— user convention: meta_*_vN.tar.gz member is the base name `meta_<x>.json`; header
name/format/mode/mtime replicated from the original tar.gz's member header, uid/gid 0,
compresslevel=6); then integrity = full `r:gz` read (gzip CRC checked at EOF) + header assert
+ sha256(v2)==sha256(extracted). Report json in CAP_WS. `scripts/repack_meta_cap_v2.py` =
re-pack + integrity only (skips the 12-min diff pass; merges diff stats from the log) — use
after a failed pack. Pitfall: the caption-line prefix constant ends WITH the opening quote —
re-prepend b'"' before json.loads.
Proven 2026-12-31: v2 = 5,708,682,148 B, sha256 d54df91539eca30e...a167dcf8; meta_cap_v2.tar.gz
= 1,686,438,601 B (compresslevel 6, pack 259s, ratio 0.295 ≈ original's 0.297); member header
== original's; sha256(extracted)==sha256(v2); diff_verify embedded in meta_v2_report.json.

## Latents meta variant (e621_2024-latents-sdxl-1ktar meta_lat.json)
Different schema: entries = {"tags": "a, b, c"(comma-space!), "caption": "...",
"train_resolution": [multiline array]} — NOT a fixed 3-line shape; field order can vary.
Patcher = `scripts/build_meta_lat_v3.py`: line-based with id-context (key line sets current
id), touches ONLY `    "caption": "..."` lines for broken ids (map via imported
`build_meta_cap.build_map`), preserves trailing comma position, copies everything else
byte-verbatim. Proven 2026-12-31: 4,441,660 entries (superset of caption repo's 4,277,617
MINUS the 1,593 imageless ids — latents subset excludes no-image posts), every entry exactly
1 caption line, replaced=506,042, bad_old=0, passthru_tags_n=0, 8,368,508,844 ->
8,541,068,030 B, ~22 min stream pass. Naming: user's pre-existing meta_lat_v2.tar.gz was just
meta_lat.json packed with captions STILL broken — kept as meta_lat_v2.unpatched.tar.gz, and
per user the patched generation is **v3** (meta_lat_v3.json / meta_lat_v3.tar.gz; member name
stays `meta_lat.json`). Verify+pack+integrity = `scripts/verify_pack_meta_lat_v3.py`
(line-context diff: only caption lines may differ, other_line_diffs must be 0; idempotent,
reads the replicate-header source from meta_lat_v2.unpatched.tar.gz). Proven: 35,533,282
lines diffed, diff=506,042 all broken∈ all prose, 0 non-caption diffs, 28/28 samples==tars;
archive 2,419,629,827 B packed 294s, sha256(json)==sha256(extracted)=
62ae366050a44d58...4fb05939, report in CAP_WS/meta_lat_v3_report.json.

## Merged danbooru2024 variant (danbooru2024-latents-sdxl-1ktar meta_lat.json, 23.6 GB)
Entry keys are namespaced `"<ns>/<id>"`: `danbooru/*` (8,005,007 — first ~65% of bytes; their
captions are the source dataset's own prose, out of scope) and `e621/*` (4,441,660 — the exact
same id set as the e621 latents meta; captions unpatched). Only `e621/` caption lines may be
touched: danbooru entries pass through with NO parse/classify at all — correctness guard AND
the big speed win; all audit counters (bad_old, passthru_tags, equal_passthru, missing) must be
scoped to the e621 namespace. One cheap full-file regex-count pass first (per-prefix key counts
+ first/last e621 key offsets) tells layout before committing to the long pass.
`scripts/build_meta_lat_db24.py` (id-context streamer with ns-aware key regex
`^  "(?:(?P<ns>[a-z0-9]+)/)?(?P<id>\d+)": \{$`, map via `build_meta_cap.build_map`) +
`scripts/verify_pack_meta_lat_db24.py` (line diff must show zero non-e621 caption diffs;
packs meta_lat_v3.tar.gz, member `meta_lat.json`). CRITICAL: member of
`meta_lat_merged.tar.gz` has base-256 encoded size/mtime (23.6 GB > ustar octal limit) —
replicate the member header via `tarfile.open(...).next()`, never hand-octal-parse it.
Gate: before a ~45-min full pass, smoke on TWO closed slices of the real file via env overrides
(META_SRC/META_DST/EXTRA_REPL/MAXSHARD=0): danbooru-region slice must come out byte-identical
with replaced=0; e621-region slice must show 1 replace + 1 equal passthru with tags and
train_resolution untouched. Expected full-run counters: e21_keys=4,441,660, replaced=506,042,
equal_passthru=0 (imageless ids absent from latents), e21 passthru_tags_n=0. Verify
CAP_WS/meta_lat_db24_v3_build.log + meta_lat_db24_v3_report.json before reporting artifacts.
Proven 2026-12-31 (all green): entries=12,446,670 (db 8,005,010 + e21 4,441,660; probe's
key-count deltas were chunk-boundary artifacts, line-based counts are exact), captions==entries,
replaced=506,042, bad_old=0, passthru_tags_n=0, 23,636,955,947 -> 23,809,515,133 B, stream
pass 45 min. Diff: 99,573,362 lines, diff=506,042 all broken∈ all prose, 0 non-caption and
0 non-e621-caption diffs, 28/28 samples==tars. meta_lat_v3.tar.gz = 6,242,811,666 B (packed
824s; ratio 0.262), member header replicated (mode 777, mtime 1740667913),
sha256(json)==sha256(extracted)=64b7edb948d765fb...3196f256.

## Measured (2026-12-23, shard 0014: 4208 members, 550 broken)
550/550 captioned in 555s @8 workers (~1 img/s aggregate, 0 errors, 0 refusals);
apply+verify <10s; unchanged members verified byte-identical vs `.orig`, member order /
mtime / mode preserved; patched tar = 4208/4208 prose. Scale estimate (~1M broken in 1000
shards): ~11.5 days @8 workers — test 16-24 workers for vLLM headroom before committing;
per-shard cycle ~10-12 min @8 workers. Residual quality risk: single-act misidentification
e.g. cunnilingus vs penetration; ~1 act error in 3-image spot check — inherent VLM noise.

Measured (2026-12-25, second machine, shard 0000: 4183 members, 522 broken=12.5%):
522/522 in 503s @16 workers, 0 errors — throughput capped ~1 cap/s at both 8 and 16
workers (endpoint-bound, not client-bound; no point exceeding ~16, and 16 saturates the
cbox shared with the agent loop → chat replies slow during runs). Full-run ETA ~9.5 min/shard
≈ 6.5 days @16. Gap-filler tars on that machine are plain `NNNN.tar` (no `data2-` prefix).

FINAL (2026-12-31, all 1000 shards, 4,193,697 members): 507,635 tag-dumps found (12.1%),
506,042 recaptioned+verified, 0 phase/caption errors over 6 days. Residual 1,593 = exactly
the captions whose image was absent from BOTH image tars (left untouched; sets verified
identical — see residual_check.py). Unpatchable rate ~0.04% of members is normal.

## Pitfalls
- GNU tar `-C dir` AFTER member specs silently extracts to CWD — put `-C imgs` BEFORE `-T list.txt`.
- Write tar `-T` name-lists from Python with `newline="\n"` (Windows text mode injects `\r` → "Not found in archive" ×492).
- In-place rebuild = raw 512-byte block walk: copy headers verbatim, for replaced members patch size `b"%011o\0"` at 124:136, blank 148:156 then write checksum `b"%06o\0 "`; copy trailing zero blocks. 8.5MB shard → instant.
- Broken captions whose image is absent from data-NNN.tar usually exist in data2-NNN.tar (58/550 in shard 0014) — check both before declaring unpatchable.
- `tarfile`: a member object read from one open TarFile handle must NOT be passed to another handle's extractfile() — offsets are file-position based → bogus "unexpected end of data". Slurp name→bytes dicts per file instead.
- Unattended/cron turns may block `python -c "..."` as dangerous (-c flag); write a .py file and run it. Heredocs get blocked the same way.
- `apply` .orig backup flow: first run moves original to `.orig` and restores a copy; spot_check relies on `.orig` being pristine — never delete it.
- Windows `subprocess.run(["tar", ...])` picks `C:\Windows\System32\tar.exe` (bsdtar: no `--transform`, no GNU flags) because CreateProcess searches System32 before the git-bash PATH — the git-bash `which tar` lie costs a failed 12-min job. Pack with python `tarfile` (full header control, `compresslevel=6` ≈ tar czf) or call an absolute `/usr/bin/tar` through `bash -lc`.
- git-bash `df -h E:` fails (treats E: as a hostname) — use python `shutil.disk_usage`. And a plain `ls dir | wc -l` on a dir with 2000 tars is fine, but never open such dirs in Explorer (millions-of-files freeze applies to extracted shards).
- Raw tar member header parsing: fields are octal-ASCII — mode `hdr[100:108]`, size `hdr[124:136]`, mtime `hdr[136:148]` (NOT 148:156 — that's the checksum); always `int(f.strip(b' \0'), 8)`. Fields whose value exceeds 8^11 (member size >8.6 GB) switch to base-256 with the top bit set — hand-parsing silently yields garbage there; prefer grabbing member metadata to replicate via `tarfile.open(...).next()` (header-only read, cheap even on 6 GB archives). Verify any hand-parse against `tarfile`'s own values before launching a pack job.
- `gzip.GzipFile(open(p,"rb"))` raises TypeError — first positional arg is *filename*, not fileobj; pass `fileobj=` or just use `gzip.open(p)`.
- skill_manage delete removes the WHOLE skill directory, not one file — to remove a supporting file use remove_file. Keep deletes out of batches that also create/write the same skill.
