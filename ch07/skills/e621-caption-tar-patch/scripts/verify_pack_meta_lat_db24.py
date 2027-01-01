"""Verify meta_lat_v3.json vs meta_lat.json (danbooru2024 merged repo, line-context
byte diff), pack meta_lat_v3.tar.gz (member meta_lat.json; header replicated from
meta_lat_merged.tar.gz via tarfile.next() — base-256 size fields, do NOT hand-parse),
prove integrity (full r:gz gzip-CRC read + sha256 round-trip), write report.
Idempotent.
"""
import hashlib, json, os, random, re, sys, tarfile, time

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
LATD = os.path.join(WS, "danbooru2024-latents-sdxl-1ktar")
SHARDS = os.path.join(WS, "captions")
V1 = os.path.join(LATD, "meta_lat.json")
V3 = os.path.join(LATD, "meta_lat_v3.json")
TGZ = os.path.join(LATD, "meta_lat_v3.tar.gz")
ORIGTGZ = os.path.join(LATD, "meta_lat_merged.tar.gz")
REPORT = os.path.join(WS, "meta_lat_db24_v3_report.json")

sys.path.insert(0, os.environ.get("CAP_SKILL_DIR", os.path.dirname(os.path.abspath(__file__))))
from patch_captions import classify  # noqa: E402

T0 = time.time()
def log(m): print(f"[{time.strftime('%F %T')}] {m}", flush=True)

KEY_RE = re.compile(rb'^  "(?:(?P<ns>[a-z0-9]+)/)?(?P<id>\d+)": \{\r?$')
CAP_PFX = b'    "caption": "'
CAP_OK = re.compile(rb'^    "caption": "(?:[^"\\]|\\.)*",?\r?$')

broken = set()
for shard in range(1000):
    s = f"{shard:04d}"
    broken |= {t[:-8] for t in json.load(open(os.path.join(SHARDS, s + ".scan.json")))["tags"]}
log(f"broken ids: {len(broken)} t={time.time()-T0:.0f}s")
random.seed(261232)
sample = {}
for sh in ("0007", "0413", "0777", "0999"):
    tags = json.load(open(os.path.join(SHARDS, sh + ".scan.json")))["tags"]
    nip = os.path.join(SHARDS, sh + ".scan.json.noimage.json")
    ni = set(json.load(open(nip))) if os.path.isfile(nip) else set()
    cand = [t for t in tags if t[:-8] not in ni]
    for nm in random.sample(cand, min(7, len(cand))):
        sample[nm[:-8]] = sh

def verify_diff():
    r = dict(lines=0, key_lines=0, cap_lines=0, same=0, diff=0, diff_not_broken=0,
             diff_new_not_prose=0, other_line_diffs=0, sample_vals={})
    with open(V1, "rb", buffering=1 << 22) as f1, open(V3, "rb", buffering=1 << 22) as f2:
        ns, cur = None, None
        while True:
            a = f1.readline()
            b = f2.readline()
            if not a or not b:
                if bool(a) != bool(b):
                    raise RuntimeError(f"file length mismatch at line {r['lines']}")
                break
            r["lines"] += 1
            mk = KEY_RE.match(a)
            if mk:
                r["key_lines"] += 1
                if a != b:
                    r["other_line_diffs"] += 1
                ns = mk.group("ns").decode() if mk.group("ns") else ""
                cur = mk.group("id").decode()
                if r["lines"] % 4_000_000 == 0:
                    log(f"diff lines={r['lines']} cap={r['cap_lines']} diff={r['diff']} t={time.time()-T0:.0f}s")
                continue
            if a.startswith(CAP_PFX):
                r["cap_lines"] += 1
                if ns != "e621":
                    if a != b:
                        r["other_line_diffs"] += 1
                        raise RuntimeError(f"non-e621 caption differs @{ns}/{cur}")
                    continue
                if not CAP_OK.match(b):
                    raise RuntimeError(f"v3 caption line malformed @{cur}: {b[:80]!r}")
                if a == b:
                    r["same"] += 1
                    continue
                r["diff"] += 1
                if cur not in broken:
                    r["diff_not_broken"] += 1
                new = json.loads((b'"' + b[len(CAP_PFX):].rstrip(b",\r\n ")).decode("utf-8"))
                if classify(new) != "prose":
                    r["diff_new_not_prose"] += 1
                if cur in sample:
                    r["sample_vals"][cur] = new
                continue
            if a != b:
                raise RuntimeError(f"non-caption line differs @{ns}/{cur} line {r['lines']}: {a[:80]!r}")
    return r

rep = {"started": time.strftime("%F %T")}
rep["diff"] = verify_diff()
log(f"diff ok: { {k: v for k, v in rep['diff'].items() if not isinstance(v, dict)} }")

d = {}
for pid, sh in sample.items():
    d.setdefault(sh, []).append(pid)
bad = []
for sh, ids in d.items():
    want = {i + ".caption" for i in ids}
    with tarfile.open(os.path.join(SHARDS, sh + ".tar")) as t:
        for m in t:
            if m.name in want:
                txt = t.extractfile(m).read().decode("utf-8").strip()
                if rep["diff"]["sample_vals"].get(m.name[:-8]) != txt:
                    bad.append(m.name)
rep["sample_checked"] = len(sample)
rep["sample_mismatch_vs_tars"] = bad
log(f"sample-vs-tar mismatches: {len(bad)}")

# replicate member header from the merged archive (tarfile handles base-256 fields)
tf = tarfile.open(ORIGTGZ, "r:gz")
o = tf.next()
tf.close()
info = tarfile.TarInfo(o.name)
info.size = os.path.getsize(V3)
info.mtime = o.mtime
info.mode = o.mode & 0o7777
info.type = tarfile.REGTYPE
info.uid, info.gid = o.uid, o.gid
info.uname, info.gname = o.uname, o.gname
log(f"member template: {info.name} mode={oct(info.mode)} mtime={info.mtime} uid={info.uid}")

t0 = time.time()
with tarfile.open(TGZ, "w:gz", compresslevel=6, format=tarfile.PAX_FORMAT) as t:
    with open(V3, "rb") as f:
        t.addfile(info, f)
rep["targz_bytes"] = os.path.getsize(TGZ)
rep["pack_secs"] = round(time.time() - t0)
log(f"packed {rep['targz_bytes']/2**30:.2f} GiB in {rep['pack_secs']}s")

def stream_sha(stream):
    h = hashlib.sha256(); n = 0
    while True:
        b = stream.read(1 << 22)
        if not b:
            break
        h.update(b); n += len(b)
    return h.hexdigest(), n
t0 = time.time()
with open(V3, "rb") as f:
    rep["v3_sha256"], rep["v3_json_bytes"] = stream_sha(f)
tf = tarfile.open(TGZ, "r:gz")
m = tf.next()
rep["member"] = [m.name, m.size, m.mtime, oct(m.mode)]
rep["header_matches_original"] = (m.name == o.name and m.size == info.size
                                  and m.mtime == o.mtime and (m.mode & 0o7777) == info.mode)
with tf.extractfile(m) as ex:
    rep["extract_sha256"], rep["extract_sha_bytes"] = stream_sha(ex)
tf.close()
rep["sha_match"] = (rep["v3_sha256"] == rep["extract_sha256"]
                    and rep["v3_json_bytes"] == rep["extract_sha_bytes"])
rep["hash_secs"] = round(time.time() - t0)
rep["secs_total"] = round(time.time() - T0)
json.dump(rep, open(REPORT, "w"), indent=1)
log("DONE " + json.dumps({k: v for k, v in rep.items() if not isinstance(v, (dict, list))}))
assert rep["diff"]["diff"] == 506042
assert rep["diff"]["diff_not_broken"] == 0 and rep["diff"]["diff_new_not_prose"] == 0
assert not rep["sample_mismatch_vs_tars"] and rep["header_matches_original"] and rep["sha_match"]
log("ALL CHECKS PASSED")
