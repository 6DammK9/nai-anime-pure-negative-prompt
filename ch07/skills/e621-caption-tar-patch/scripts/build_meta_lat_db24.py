"""Build meta_lat_v3.json from danbooru2024-latents-sdxl-1ktar/meta_lat.json.

Merged metadata: entries keyed "danbooru/<id>" (~8.0M, first 64% of file) and
"e621/<id>" (~4.44M). Only e621 entries are touched: tag-dump captions swapped
for the patched prose from the e621 caption shards (same map as meta_cap v2 /
e621 latents v3 via build_meta_cap.build_map). danbooru entries pass through
byte-verbatim, un-classified (their captions are the source dataset's own
prose; ~16.6 GB, skipping them makes the pass fast).

Line-based streamer: key lines `  "<ns>/<id>": {` set context; ONLY 4-space
`    "caption": "..."` lines change; comma position preserved; everything else
copied verbatim (tags, train_resolution arrays, closers).

Env: CAP_WS, META_SRC, META_DST, META_STATS, EXTRA_REPL, MAXSHARD.
"""
import json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SK = os.environ.get("CAP_SKILL_DIR", HERE)
sys.path.insert(0, SK)
from patch_captions import classify  # noqa: E402
from build_meta_cap import build_map  # noqa: E402

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
LATD = os.path.join(WS, "danbooru2024-latents-sdxl-1ktar")
SRC = os.environ.get("META_SRC", os.path.join(LATD, "meta_lat.json"))
DST = os.environ.get("META_DST", os.path.join(LATD, "meta_lat_v3.json"))
STATS = os.environ.get("META_STATS", os.path.join(WS, "meta_lat_db24_v3_build_stats.json"))
EXTRA_REPL = os.environ.get("EXTRA_REPL")

T0 = time.time()
def log(m): print(f"[{time.strftime('%F %T')}] {m}", flush=True)

KEY_RE = re.compile(rb'^  "(?:(?P<ns>[a-z0-9]+)/)?(?P<id>\d+)": \{$')
CAP_RE = re.compile(rb'^    "caption": "((?:[^"\\]|\\.)*)"(,?)$')
CAP_PFX = b'    "caption": "'

def split_eol(line):
    for term in (b"\r\n", b"\n", b"\r"):
        if line.endswith(term):
            return line[:-len(term)], term
    return line, b""

def patch_stream(repl):
    st = dict(entries=0, db_keys=0, e21_keys=0, other_keys=0,
              captions=0, db_caps=0, e21_caps=0, replaced=0, equal_passthru=0,
              bad_old=0, nonstring_caption=0, passthru_tags_n=0)
    pt_tags = []
    seen = set()
    ns, cur = None, None
    with open(SRC, "rb", buffering=1 << 22) as fi, open(DST, "wb", buffering=1 << 22) as fo:
        while True:
            raw = fi.readline()
            if not raw:
                break
            body, term = split_eol(raw)
            mm = KEY_RE.match(body)
            if mm:
                st["entries"] += 1
                ns = mm.group("ns").decode() if mm.group("ns") else ""
                cur = mm.group("id").decode()
                st[{"danbooru": "db_keys", "e621": "e21_keys"}.get(ns, "other_keys")] += 1
                if ns == "e621":
                    seen.add(cur)
                fo.write(raw)
                continue
            if body.startswith(CAP_PFX):
                st["captions"] += 1
                st["db_caps" if ns == "danbooru" else "e21_caps"] += 1
                if ns != "e621":
                    fo.write(raw)  # verbatim, no parse
                    continue
                cm = CAP_RE.match(body)
                if not cm:
                    st["nonstring_caption"] += 1
                    fo.write(raw)
                    continue
                if cur and cur in repl:
                    old = json.loads('"' + cm.group(1).decode("utf-8") + '"')
                    new = repl[cur]
                    if classify(old) != "tags":
                        st["bad_old"] += 1
                    if old == new:
                        st["equal_passthru"] += 1
                        fo.write(raw)
                    else:
                        st["replaced"] += 1
                        fo.write(b'    "caption": ' + json.dumps(new).encode("ascii")
                                 + (b"," if cm.group(2) else b"") + term)
                else:
                    val = json.loads('"' + cm.group(1).decode("utf-8") + '"')
                    if classify(val) == "tags":
                        st["passthru_tags_n"] += 1
                        if len(pt_tags) < 20:
                            pt_tags.append(cur)
                    fo.write(raw)
                if st["entries"] % 1000000 == 0:
                    log(f"entries={st['entries']} e21_caps={st['e21_caps']} replaced={st['replaced']} "
                        f"equal={st['equal_passthru']} t={time.time()-T0:.0f}s")
                continue
            fo.write(raw)
    st["broken_in_meta"] = len(seen & set(repl))
    st["broken_missing"] = len(repl) - st["broken_in_meta"]
    st["passthru_tags_sample"] = pt_tags
    st["last_line_ok"] = bool(body == b"}")
    st["src_bytes"] = os.path.getsize(SRC)
    st["dst_bytes"] = os.path.getsize(DST)
    st["secs"] = round(time.time() - T0)
    return st

def main():
    repl, noimage = build_map()
    if EXTRA_REPL:
        repl.update(json.load(open(EXTRA_REPL, encoding="utf-8")))
    log(f"map ready: {len(repl)} replacement ids, {len(noimage)} imageless ids")
    st = patch_stream(repl)
    st["repl_map_n"] = len(repl)
    st["noimage_n"] = len(noimage)
    json.dump(st, open(STATS, "w"), indent=1)
    log("DONE " + json.dumps({k: v for k, v in st.items() if not isinstance(v, list)}))
    assert st["last_line_ok"]

if __name__ == "__main__":
    main()
