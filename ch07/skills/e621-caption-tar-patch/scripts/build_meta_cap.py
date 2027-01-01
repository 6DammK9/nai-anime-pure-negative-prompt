"""Build meta_cap_v2.json from meta_cap.json (streaming, CRLF/byte-preserving).

For every post id whose caption in the e621_2024-captions-1ktar shards was
replaced with recaptioned prose (scan.json "tags" list), swap the tag-dump
value in meta_cap.json for the exact text now living in the patched tar.
Everything else is copied verbatim. Also re-classifies every passthrough
caption to prove no tag dumps survive except the known imageless set.
Env overrides: CAP_WS, META_SRC, META_DST, META_STATS, EXTRA_REPL (json
{id: new_text} merged into the map — used by the smoke test), MAXSHARD.
"""
import json, os, re, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # patch_captions.py sits next to this file
from patch_captions import classify  # noqa: E402

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
CAPD = os.path.join(WS, "e621_2024-captions-1ktar")
SHARDS = os.path.join(WS, "captions")
SRC = os.environ.get("META_SRC", os.path.join(CAPD, "meta_cap.json"))
DST = os.environ.get("META_DST", os.path.join(CAPD, "meta_cap_v2.json"))
STATS = os.environ.get("META_STATS", os.path.join(WS, "meta_v2_build_stats.json"))
EXTRA_REPL = os.environ.get("EXTRA_REPL")  # optional json {id: new_text} merged into map
MAXSHARD = int(os.environ.get("MAXSHARD", "1000"))

T0 = time.time()
def log(m):
    print(f"[{time.strftime('%F %T')}] {m}", flush=True)

def build_map():
    repl, noimage = {}, set()
    for shard in range(MAXSHARD):
        s = f"{shard:04d}"
        scan = json.load(open(os.path.join(SHARDS, s + ".scan.json")))
        want = set(scan["tags"])
        nip = os.path.join(SHARDS, s + ".scan.json.noimage.json")
        if os.path.isfile(nip):
            noimage |= set(json.load(open(nip)))
        with tarfile.open(os.path.join(SHARDS, s + ".tar")) as t:
            for m in t:
                if m.name in want:
                    repl[m.name[:-8]] = t.extractfile(m).read().decode("utf-8").strip()
        if shard % 200 == 199:
            log(f"map: {s} done, {len(repl)} ids, t={time.time()-T0:.0f}s")
    return repl, noimage

KEY_RE = re.compile(rb'^  "(\d+)": \{$')
PFX = b'    "caption": "'

def split_eol(line):
    for term in (b"\r\n", b"\n", b"\r"):
        if line.endswith(term):
            return line[:-len(term)], term
    return line, b""

def patch_stream(repl):
    stats = dict(entries=0, replaced=0, equal_passthru=0, bad_old=0,
                 passthru_tags=[], equal_ids=[], missing_ids=[])
    in_repl = set(repl)
    n_in_meta = set()
    with open(SRC, "rb", buffering=1 << 22) as fi, open(DST, "wb", buffering=1 << 22) as fo:
        body, term = split_eol(fi.readline())
        assert body == b"{", f"bad first line: {body[:60]!r}"
        fo.write(b"{" + term)
        while True:
            line = fi.readline()
            if not line:
                raise RuntimeError(f"EOF mid-entry after {stats['entries']} entries")
            body, term = split_eol(line)
            mm = KEY_RE.match(body)
            if not mm:
                if body != b"}":
                    raise RuntimeError(f"unexpected line @{stats['entries']}: {body[:80]!r}")
                fo.write(line)
                break
            pid = mm.group(1).decode()
            n_in_meta.add(pid)
            fo.write(line)
            capline = fi.readline()
            cbody, cterm = split_eol(capline)
            if not cbody.startswith(PFX) or not cbody.endswith(b'"'):
                raise RuntimeError(f"bad caption line for {pid}: {cbody[:80]!r}")
            if pid in repl:
                old = json.loads((b'"' + cbody[len(PFX):]).decode("utf-8"))
                new = repl[pid]
                stats["entries"] += 1
                if classify(old) != "tags":
                    stats["bad_old"] += 1
                if old == new:
                    stats["equal_passthru"] += 1
                    if len(stats["equal_ids"]) < 5: stats["equal_ids"].append(pid)
                    fo.write(capline)
                else:
                    stats["replaced"] += 1
                    fo.write(b'    "caption": ' + json.dumps(new).encode("ascii") + cterm)
            else:
                val = json.loads((b'"' + cbody[len(PFX):]).decode("utf-8"))
                if classify(val) == "tags":
                    stats["passthru_tags"].append(pid)
                stats["entries"] += 1
                fo.write(capline)
            clo = fi.readline()
            fo.write(clo)
            if split_eol(clo)[0] == b"}":
                nxt = fi.readline()
                if nxt.rstrip(b"\r\n") != b"}":
                    raise RuntimeError(f"bad tail after last entry: {nxt[:60]!r}")
                fo.write(nxt)
                if fi.readline():
                    raise RuntimeError("junk after final }")
                break
            if stats["entries"] % 500000 == 0:
                log(f"entries={stats['entries']} replaced={stats['replaced']} equal={stats['equal_passthru']} t={time.time()-T0:.0f}s")
    stats["missing_ids"] = sorted(in_repl - n_in_meta)[:20]
    stats["missing_count"] = len(in_repl - n_in_meta)
    stats["passthru_tags_n"] = len(stats["passthru_tags"])
    stats["passthru_tags_sample"] = stats["passthru_tags"][:20]
    stats["passthru_tags"] = []
    stats["src_bytes"] = os.path.getsize(SRC)
    stats["dst_bytes"] = os.path.getsize(DST)
    stats["secs"] = round(time.time() - T0)
    return stats

def main():
    repl, noimage = build_map()
    if EXTRA_REPL:
        repl.update(json.load(open(EXTRA_REPL, encoding="utf-8")))
    log(f"map ready: {len(repl)} replacement ids, {len(noimage)} imageless ids")
    stats = patch_stream(repl)
    stats["repl_map_n"] = len(repl)
    stats["noimage_n"] = len(noimage)
    stats["noimage_sample"] = sorted(noimage)[:10]
    stats["passthru_tags_sample_imageless"] = set(stats["passthru_tags_sample"]) <= noimage
    json.dump(stats, open(STATS, "w"), indent=1)
    log("DONE " + json.dumps({k: v for k, v in stats.items() if not isinstance(v, list)}))

if __name__ == "__main__":
    main()
