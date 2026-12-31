"""Sequential shard runner for the e621 caption patch pipeline.

State in progress.json: {shard: {"state": ..., "n":, "broken":, "err": ...}}
States: downloaded -> scanned -> extracted -> captioned -> applied -> verified
Halts if the workspace vanishes (drive gone). Stops gracefully if a
file named STOP exists in the workspace (checked between phases).
Override WS/IMGDIR via CAP_WS/CAP_IMGDIR env; patch_captions.py is always
taken from this file's own directory (the skill scripts folder).

Usage: python run_shards.py [--start 0000] [--end 0999] [--workers 8]
"""
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
CAPDIR = os.path.join(WS, "captions")
IMGDIR = os.environ.get("CAP_IMGDIR", r"E:\images")
SCRIPT = os.path.join(HERE, "patch_captions.py")
PROG = os.path.join(WS, "progress.json")
RUNLOG = os.path.join(WS, "run.log")

def log(msg):
    line = f"[{time.strftime('%F %T')}] {msg}"
    print(line, flush=True)
    with open(RUNLOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def drive_ok():
    return os.path.isdir(CAPDIR)

def load_prog():
    if os.path.isfile(PROG):
        return json.load(open(PROG))
    return {}

def save_prog(p):
    tmp = PROG + ".part"
    json.dump(p, open(tmp, "w"), indent=0)
    os.replace(tmp, PROG)

ORDER = ["scan", "extract", "caption", "apply", "verify"]

def run_phase(shard, phase, workers):
    tar = os.path.join(CAPDIR, shard + ".tar")
    cmd = [sys.executable, SCRIPT, phase, "--tar", tar, "--workers", str(workers)]
    if phase == "extract":
        os.makedirs(os.path.join(CAPDIR, "imgs"), exist_ok=True)
        os.makedirs(os.path.join(CAPDIR, "newcaps"), exist_ok=True)
        imgs = [os.path.join(IMGDIR, f"data-{shard}.tar")]
        gap = os.path.join(IMGDIR, f"{shard}.tar")
        if os.path.isfile(gap):
            imgs.append(gap)
        cmd += ["--images"] + [p for p in imgs if os.path.isfile(p)]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=WS)
    out = (r.stdout + r.stderr).strip()
    for ln in out.splitlines():
        log(f"  {shard} {phase}: {ln}")
    log(f"  {shard} {phase}: rc={r.returncode} in {time.time()-t0:.0f}s")
    return r.returncode, out

def cleanup(shard):
    """Remove imgs/newcaps for this shard after verify (postids are unique)."""
    rep = os.path.join(CAPDIR, shard + ".scan.json")
    if not os.path.isfile(rep):
        return
    names = json.load(open(rep)).get("tags", [])
    n = 0
    for name in names:
        stem = os.path.splitext(name)[0]
        for d, ext in (("imgs", ".webp"), ("newcaps", ".caption")):
            p = os.path.join(CAPDIR, d, stem + ext)
            if os.path.isfile(p):
                try:
                    os.remove(p); n += 1
                except OSError:
                    pass
    if n:
        log(f"  {shard}: cleaned {n} temp files")

def parse_scan(out):
    m = re.search(r"(\d+) members, broken\(tags\)=(\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="0000")
    ap.add_argument("--end", default="0999")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    shards = [f"{i:04d}" for i in range(int(args.start), int(args.end) + 1)]
    prog = load_prog()
    for shard in shards:
        st = prog.get(shard, {}).get("state")
        if st == "verify":
            continue
        tar = os.path.join(CAPDIR, shard + ".tar")
        if not os.path.isfile(tar):
            log(f"{shard}: tar missing (still downloading?) - waiting")
            return
        cur = ORDER.index(st) if st in ORDER else -1
        started = False
        for idx, phase in enumerate(ORDER):
            if idx <= cur:
                continue
            if not drive_ok():
                log("DRIVE GONE - halting"); sys.exit(3)
            if os.path.isfile(os.path.join(WS, "STOP")):
                log("STOP file present - halting"); sys.exit(0)
            if not started:
                log(f"=== {shard}: entering {phase} ===")
                started = True
            rc, out = run_phase(shard, phase, args.workers)
            if rc != 0:
                prog.setdefault(shard, {})["err"] = f"{phase} rc={rc}"
                prog[shard]["state"] = st if st else "pending"
                save_prog(prog)
                log(f"{shard}: FAILED at {phase}, leaving state={prog[shard]['state']}")
                sys.exit(1)
            prog.setdefault(shard, {})["state"] = phase
            prog[shard].pop("err", None)
            if phase == "scan":
                n, broken = parse_scan(out)
                prog[shard]["n"], prog[shard]["broken"] = n, broken
            if phase == "extract":
                ni = os.path.join(CAPDIR, shard + ".scan.json.noimage.json")
                prog[shard]["noimage"] = len(json.load(open(ni))) if os.path.isfile(ni) else 0
            if phase == "verify":
                m = re.search(r"still-broken=(\d+)", out)
                prog[shard]["still_broken"] = int(m.group(1)) if m else -1
                cleanup(shard)
            save_prog(prog)
        log(f"=== {shard}: verified (broken={prog[shard].get('broken')}, "
            f"still_broken={prog[shard].get('still_broken')}) ===")
    log("range complete")

if __name__ == "__main__":
    main()
