"""Verify meta_cap_v2.json vs meta_cap.json (byte-diff + semantic checks), then
pack meta_cap_v2.tar.gz (member name meta_cap.json, mtime of original member)
and prove archive integrity (gzip -t, tar listing, sha256 round-trip).
"""
import hashlib, json, os, random, re, subprocess, sys, tarfile, time

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
CAPD = os.path.join(WS, "e621_2024-captions-1ktar")
SHARDS = os.path.join(WS, "captions")
V1 = os.path.join(CAPD, "meta_cap.json")
V2 = os.path.join(CAPD, "meta_cap_v2.json")
TGZ = os.path.join(CAPD, "meta_cap_v2.tar.gz")
REPORT = os.path.join(WS, "meta_v2_report.json")
ORIG_MTIME = 1740416307  # member mtime inside the HF meta_cap.tar.gz

sys.path.insert(0, os.environ.get("CAP_SKILL_DIR", os.path.dirname(os.path.abspath(__file__))))
from patch_captions import classify  # noqa: E402

T0 = time.time()
def log(m): print(f"[{time.strftime('%F %T')}] {m}", flush=True)

KEY_RE = re.compile(rb'^  "(\d+)": \{$')
PFX = b'    "caption": "'
CAP_OK = re.compile(rb'^    "caption": "(?:[^"\\]|\\.)*"$')

def split_eol(line):
    for term in (b"\r\n", b"\n", b"\r"):
        if line.endswith(term):
            return line[:-len(term)], term
    return line, b""

# sample ids: 25 broken ids from a handful of shards, truth-checked vs patched tar bytes
random.seed(261231)
sample = {}   # id -> shard
for sh in ("0007", "0413", "0777", "0999"):
    tags = json.load(open(os.path.join(SHARDS, sh + ".scan.json")))["tags"]
    nip = os.path.join(SHARDS, sh + ".scan.json.noimage.json")
    ni = {x for x in json.load(open(nip))} if os.path.isfile(nip) else set()
    cand = [t for t in tags if t[:-8] not in ni]
    for nm in random.sample(cand, min(7, len(cand))):
        sample[nm[:-8]] = sh
broken = set()
for shard in range(1000):
    broken |= {t[:-8] for t in json.load(open(os.path.join(SHARDS, f"{shard:04d}.scan.json")))["tags"]}
log(f"broken set: {len(broken)} ids; sample: {len(sample)}")

def verify_diff():
    r = dict(entries=0, same_lines=0, diff_lines=0, diff_not_broken=0, diff_new_not_prose=0,
             key_line_diffs=0, closer_diffs=0, sample_vals={})
    with open(V1, "rb", buffering=1 << 22) as f1, open(V2, "rb", buffering=1 << 22) as f2:
        def pair(tag):
            a, b = f1.readline(), f2.readline()
            if a != b:
                raise RuntimeError(f"{tag} line differs between v1/v2")
            return a
        assert pair("first") == b"{\r\n"
        while True:
            k1 = f1.readline(); k2 = f2.readline()
            if k1 != k2:
                raise RuntimeError(f"key line differs: {k1[:60]!r}")
            body = split_eol(k1)[0]
            if body == b"}":
                t1, t2 = f1.readline(), f2.readline()
                assert t1 == t2 and split_eol(t1)[0] == b"}"
                assert not f1.readline() and not f2.readline()
                break
            pid = KEY_RE.match(body).group(1).decode()
            c1 = f1.readline(); c2 = f2.readline()
            b1, t1 = split_eol(c1); b2, t2 = split_eol(c2)
            assert b1.startswith(PFX) and b1.endswith(b'"') and t1
            assert b2.startswith(PFX) and CAP_OK.match(b2) and t2 == t1, f"v2 caption line malformed for {pid}"
            r["entries"] += 1
            if c1 == c2:
                r["same_lines"] += 1
            else:
                r["diff_lines"] += 1
                if pid not in broken:
                    r["diff_not_broken"] += 1
                new = json.loads((b'"' + b2[len(PFX):]).decode("utf-8"))
                if classify(new) != "prose":
                    r["diff_new_not_prose"] += 1
                if pid in sample:
                    sample.setdefault(pid, pid)
                    r["sample_vals"][pid] = new
            l1 = f1.readline(); l2 = f2.readline()
            if l1 != l2 or split_eol(l1)[0] not in (b"  },", b"  }"):
                raise RuntimeError(f"closer differs/malformed @{pid}")
            if split_eol(l1)[0] == b"  }":
                t1, t2 = f1.readline(), f2.readline()
                assert t1 == t2 and split_eol(t1)[0] == b"}"
                assert not f1.readline() and not f2.readline()
                break
    return r

rep = {"started": time.strftime("%F %T")}
rep["diff"] = verify_diff()
log(f"diff ok: { {k:v for k,v in rep['diff'].items() if not isinstance(v,dict)} } t={time.time()-T0:.0f}s")

# sample truth vs patched tars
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

# pack with python tarfile — subprocess.run(["tar",...]) on Windows resolves to
# C:\Windows\System32\tar.exe (bsdtar, no --transform; CreateProcess searches
# System32 BEFORE the git-bash PATH). Build the member header explicitly instead,
# replicating name/format/mode/mtime from the original meta_cap.tar.gz.
import gzip as _gz
ORIGTGZ = os.path.join(CAPD, "meta_cap.tar.gz")
with _gz.open(ORIGTGZ, "rb") as g:
    hdr = g.read(512)
magic = hdr[257:265]
o_name = hdr[0:100].split(b"\0")[0].decode()
o_mode = int(hdr[100:108].strip(b"\0 ").decode() or "0", 8)
o_mtime = int(hdr[136:148].strip(b"\0 ").decode() or "0", 8)
fmt = tarfile.GNU_FORMAT if magic == b"ustar  \x00" else \
      tarfile.PAX_FORMAT if magic.startswith(b"ustar\x00") else tarfile.USTAR_FORMAT
info = tarfile.TarInfo(o_name)
info.size = os.path.getsize(V2)
info.mtime = o_mtime
info.mode = o_mode
info.type = tarfile.REGTYPE
info.uid = info.gid = 0
info.uname = info.gname = ""
t0 = time.time()
with tarfile.open(TGZ, "w:gz", compresslevel=6, format=fmt) as t:
    with open(V2, "rb") as f:
        t.addfile(info, f)
rep["targz_bytes"] = os.path.getsize(TGZ)
rep["pack_secs"] = round(time.time() - t0)
rep["member"] = [o_name, info.size, o_mtime, oct(o_mode)]
log(f"packed {rep['targz_bytes']/2**30:.2f} GiB in {rep['pack_secs']}s")

# integrity: full r:gz read (gzip CRC verified at EOF) + header assert + sha256 round-trip
def stream_sha(stream):
    h = hashlib.sha256(); n = 0
    while True:
        b = stream.read(1 << 22)
        if not b:
            break
        h.update(b); n += len(b)
    return h.hexdigest(), n
t0 = time.time()
with open(V2, "rb") as f:
    rep["v2_sha256"], rep["v2_sha_bytes"] = stream_sha(f)
with tarfile.open(TGZ, "r:gz") as t:
    ms = t.getmembers()
    assert len(ms) == 1, ms
    m = ms[0]
    rep["header_matches_original"] = (m.name == o_name and m.size == info.size
                                      and m.mtime == o_mtime and m.mode == o_mode)
    with t.extractfile(m) as ex:
        rep["extract_sha256"], rep["extract_sha_bytes"] = stream_sha(ex)
rep["sha_match"] = (rep["v2_sha256"] == rep["extract_sha256"]
                    and rep["v2_sha_bytes"] == rep["extract_sha_bytes"])
rep["hash_secs"] = round(time.time() - t0)
rep["secs_total"] = round(time.time() - T0)
json.dump(rep, open(REPORT, "w"), indent=1)
log("DONE " + json.dumps({k: v for k, v in rep.items() if not isinstance(v, (dict, list))}))
assert rep["diff"]["diff_lines"] == 506042 and rep["diff"]["entries"] == 4277617
assert rep["diff"]["diff_not_broken"] == 0 and rep["diff"]["diff_new_not_prose"] == 0
assert not rep["sample_mismatch_vs_tars"] and rep["header_matches_original"] and rep["sha_match"]
log("ALL CHECKS PASSED")
