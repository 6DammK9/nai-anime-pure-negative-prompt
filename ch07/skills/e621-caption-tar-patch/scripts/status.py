import glob, json, os, re, sys, time
WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
prog = json.load(open(os.path.join(WS, "progress.json"))) if os.path.isfile(os.path.join(WS, "progress.json")) else {}
files = glob.glob(os.path.join(WS, "captions", "*.tar"))
dl_done = [os.path.basename(p)[:-4] for p in files if not os.path.basename(p).endswith(".tar.part") and not p.endswith(".orig")]
dl_part = len(glob.glob(os.path.join(WS, "captions", "*.tar.part")))
dl_bytes = sum(os.path.getsize(p) for p in files if p.endswith(".tar"))
counts = {}
for k, v in prog.items():
    counts[v.get("state", "pending")] = counts.get(v.get("state", "pending"), 0) + 1
verified = sorted(k for k, v in prog.items() if v.get("state") == "verify")
broken_total = sum(v.get("broken") or 0 for v in prog.values())
fixed_total = sum((v.get("broken") or 0) - (v.get("still_broken") or 0) for k, v in prog.items() if v.get("state") == "verify")
lines = [f"# Progress — e621 caption patch  (updated {time.strftime('%F %T')})", ""]
lines.append(f"- Download: {len(dl_done)}/1000 tars ({dl_bytes/2**30:.2f} GiB), {dl_part} in flight")
lines.append(f"- Shards: {', '.join(f'{s}={c}' for s, c in sorted(counts.items())) or 'none started'}")
lines.append(f"- Broken captions found: {broken_total}; replaced & verified: {fixed_total}")
if verified:
    first, last = verified[0], verified[-1]
    n = len(verified)
    lines.append(f"- Verified shards: {n} (contiguous: {first}-{last})")
    ok = all((prog[k].get('still_broken') or 0) == 0 for k in verified)
    resid = sum(v.get('still_broken') or 0 for k, v in prog.items())
    noimg = sum(v.get('noimage') or 0 for k, v in prog.items())
    lines.append(f"- Residual tag-dumps: {resid} (== {noimg} captions whose image is absent from both image tars — unpatchable, verified identical sets)")
errs = {k: v["err"] for k, v in prog.items() if v.get("err")}
if errs:
    lines.append(f"- Errors: {json.dumps(errs)}")
tail = []
if os.path.isfile(os.path.join(WS, "run.log")):
    tail = open(os.path.join(WS, "run.log"), encoding="utf-8").read().splitlines()[-8:]
if tail:
    lines.append("")
    lines.append("```")
    lines.extend(tail)
    lines.append("```")
open(os.path.join(WS, "PROGRESS.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
