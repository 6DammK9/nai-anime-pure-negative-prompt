import json, os, time
WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
prog = json.load(open(os.path.join(WS, "progress.json")))
allsh = [f"{i:04d}" for i in range(1000)]
have = [s for s in allsh if prog.get(s, {}).get("state") == "verify"]
missing = [s for s in allsh if s not in prog]
bad_state = {s: prog[s] for s in allsh if s in prog and prog[s].get("state") != "verify"}
still = {s: v["still_broken"] for s, v in prog.items() if v.get("still_broken")}
errs = {s: v.get("err") for s, v in prog.items() if v.get("err")}
noimg = {s: v.get("noimage") for s, v in prog.items() if v.get("noimage")}
broken_total = sum(v.get("broken") or 0 for v in prog.values())
n_total = sum(v.get("n") or 0 for v in prog.values())
print(json.dumps({
    "updated": time.strftime("%F %T"),
    "verified_shards": len(have), "missing_shards": missing[:10], "missing_count": len(missing),
    "bad_state": list(bad_state.items())[:5],
    "broken_found_total": broken_total, "members_total": n_total,
    "fixed_verified": broken_total - sum(still.values()),
    "still_broken_nonzero": still,
    "errors": errs,
    "noimage_shards": len(noimg), "noimage_total": sum(noimg.values()),
}, indent=1))
orig = [f for f in os.listdir(os.path.join(WS, "captions")) if f.endswith(".tar.orig")]
print("orig backups:", len(orig))
