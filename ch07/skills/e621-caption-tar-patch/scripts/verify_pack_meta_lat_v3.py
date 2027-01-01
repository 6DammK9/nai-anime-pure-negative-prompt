"""Verify meta_lat_v3.json vs meta_lat.json (line-context byte diff), pack
meta_lat_v3.tar.gz (member name/header replicated from the original unpatched
archive), prove integrity (full r:gz gzip-CRC read + sha256 round-trip), write
meta_lat_v3_report.json. Idempotent; safe to re-run after a failed pack.

Naming: user's old meta_lat_v2.tar.gz (unpatched captions) lives on as
meta_lat_v2.unpatched.tar.gz, hence the patched generation is v3. The member
name inside the tar is always the base name (drop-in convention).
"""
import gzip, hashlib, json, os, random, re, sys, tarfile, time

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
LATD = os.path.join(WS, "e621_2024-latents-sdxl-1ktar")
SHARDS = os.path.join(WS, "captions")
V1 = os.path.join(LATD, "meta_lat.json")
V3 = os.path.join(LATD, "meta_lat_v3.json")
TGZ = os.path.join(LATD, "meta_lat_v3.tar.gz")
OLDTGZ = os.path.join(LATD, "meta_lat_v2.unpatched.tar.gz")
LEGACY_V2TGZ = os.path.join(LATD, "meta_lat_v2.tar.gz")
REPORT = os.path.join(WS, "meta_lat_v3_report.json")

sys.path.insert(0, os.environ.get("CAP_SKILL_DIR", os.path.dirname(os.path.abspath(__file__))))
from patch_captions import classify  # noqa: E402

T0 = time.time()
def log(m): print(f"[{time.strftime('%F %T')}] {m}", flush=True)

KEY_RE = re.compile(rb'^  "(\d+)": \{\r?$')
CAP_PFX = b'    "caption": "'
CAP_OK = re.compile(rb'^    "caption": "(?:[^"\\]|\\.)*",?\r?$')

broken = set()
for shard in range(1000):
    s = f"{shard:04d}"
    broken |= {t[:-8] for t in json.load(open(os.path.join(SHARDS, s + ".scan.json")))["tags"]}
log(f"broken ids: {len(broken)} t={time.time()-T0:.0f}s")
random.seed(261231)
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
        cur = None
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
                cur = mk.group(1).decode()
                if r["lines"] % 2_000_000 == 0:
                    log(f"diff lines={r['lines']} cap={r['cap_lines']} diff={r['diff']} t={time.time()-T0:.0f}s")
                continue
            if a.startswith(CAP_PFX):
                r["cap_lines"] += 1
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
                raise RuntimeError(f"non-caption line differs @{cur} line {r['lines']}: {a[:80]!r}")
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

# archive with the trustworthy original header: unpatched v2 if present, else legacy v2
hdr_src = OLDTGZ if os.path.isfile(OLDTGZ) else LEGACY_V2TGZ
with gzip.open(hdr_src, "rb") as g:
    hdr = g.read(512)
o_name = hdr[0:100].split(b"\0")[0].decode()
o_mode = int(hdr[100:108].strip(b"\0 ").decode() or "0", 8)
o_mtime = int(hdr[136:148].strip(b"\0 ").decode() or "0", 8)
magic = hdr[257:265]
fmt = tarfile.GNU_FORMAT if magic == b"ustar  \x00" else \
      tarfile.PAX_FORMAT if magic.startswith(b"ustar\x00") else tarfile.USTAR_FORMAT
log(f"header source {os.path.basename(hdr_src)}: member {o_name} mode={oct(o_mode)} mtime={o_mtime} fmt={fmt}")
if os.path.isfile(LEGACY_V2TGZ) and not os.path.isfile(OLDTGZ):
    os.rename(LEGACY_V2TGZ, OLDTGZ)
    log("renamed meta_lat_v2.tar.gz -> meta_lat_v2.unpatched.tar.gz")

info = tarfile.TarInfo(o_name)
info.size = os.path.getsize(V3)
info.mtime = o_mtime
info.mode = o_mode
info.type = tarfile.REGTYPE
info.uid = info.gid = 0
info.uname = info.gname = ""
t0 = time.time()
with tarfile.open(TGZ, "w:gz", compresslevel=6, format=fmt) as t:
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
with tarfile.open(TGZ, "r:gz") as t:
    ms = t.getmembers()
    assert len(ms) == 1, ms
    m = ms[0]
    rep["member"] = [m.name, m.size, m.mtime, oct(m.mode)]
    rep["header_matches_original"] = (m.name == o_name and m.size == info.size
                                      and m.mtime == o_mtime and m.mode == o_mode)
    with t.extractfile(m) as ex:
        rep["extract_sha256"], rep["extract_sha_bytes"] = stream_sha(ex)
rep["sha_match"] = (rep["v3_sha256"] == rep["extract_sha256"]
                    and rep["v3_json_bytes"] == rep["extract_sha_bytes"])
rep["hash_secs"] = round(time.time() - t0)
rep["secs_total"] = round(time.time() - T0)
json.dump(rep, open(REPORT, "w"), indent=1)
log("DONE " + json.dumps({k: v for k, v in rep.items() if not isinstance(v, (dict, list))}))
assert rep["diff"]["diff"] == 506042 and rep["diff"]["cap_lines"] == 4441660
assert rep["diff"]["diff_not_broken"] == 0 and rep["diff"]["diff_new_not_prose"] == 0
assert rep["diff"]["other_line_diffs"] == 0
assert not rep["sample_mismatch_vs_tars"] and rep["header_matches_original"] and rep["sha_match"]
log("ALL CHECKS PASSED")
