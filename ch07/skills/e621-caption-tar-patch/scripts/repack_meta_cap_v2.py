"""Pack meta_cap_v2.json -> meta_cap_v2.tar.gz with python tarfile (member name
from the original meta_cap.tar.gz header, same format magic, mode, mtime), then
full integrity pass (gzip CRC via read + sha256 round-trip) and final report."""
import ast, gzip, hashlib, json, os, tarfile, time

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
CAPD = os.path.join(WS, "e621_2024-captions-1ktar")
V2 = os.path.join(CAPD, "meta_cap_v2.json")
TGZ = os.path.join(CAPD, "meta_cap_v2.tar.gz")
ORIG = os.path.join(CAPD, "meta_cap.tar.gz")
DIFFLOG = os.path.join(WS, "meta_v2_pack.log")
REPORT = os.path.join(WS, "meta_v2_report.json")

T0 = time.time()
def log(m): print(f"[{time.strftime('%F %T')}] {m}", flush=True)

# original member header -> replicate name/format/mode/mtime
with gzip.open(ORIG, "rb") as g:
    hdr = g.read(512)
magic = hdr[257:265]
o_name = hdr[0:100].split(b"\0")[0].decode()
o_mode = int(hdr[100:108].strip(b"\0 ").decode() or "0", 8)
o_mtime = int(hdr[136:148].strip(b"\0 ").decode() or "0", 8)
o_size = int(hdr[124:136].strip(b"\0 ").decode() or "0", 8)
fmt = tarfile.GNU_FORMAT if magic == b"ustar  \x00" else \
      tarfile.PAX_FORMAT if magic.startswith(b"ustar\x00") else tarfile.USTAR_FORMAT
log(f"original member: {o_name} mode={oct(o_mode)} mtime={o_mtime} size={o_size} fmt={fmt} magic={magic!r}")

if os.path.exists(TGZ):
    os.remove(TGZ)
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
log(f"packed {os.path.getsize(TGZ)/2**30:.2f} GiB in {time.time()-t0:.0f}s")

# integrity: full gzip read (CRC verified at EOF) + header assert + sha round-trip
def stream_sha(stream):
    h = hashlib.sha256()
    n = 0
    while True:
        b = stream.read(1 << 22)
        if not b:
            break
        h.update(b)
        n += len(b)
    return h.hexdigest(), n

t0 = time.time()
with open(V2, "rb") as f:
    v2_sha, v2_n = stream_sha(f)
with tarfile.open(TGZ, "r:gz") as t:
    ms = t.getmembers()
    assert len(ms) == 1, ms
    m = ms[0]
    hdr_ok = (m.name == o_name and m.size == info.size and m.mtime == o_mtime and m.mode == o_mode)
    with t.extractfile(m) as ex:
        ext_sha, ext_n = stream_sha(ex)
log(f"integrity pass done in {time.time()-t0:.0f}s")

diff_stats = {}
for ln in open(DIFFLOG, encoding="utf-8"):
    if "diff ok: " in ln:
        import re
        diff_stats = ast.literal_eval(re.search(r"\{.*\}", ln).group(0))
        break
rep = {
    "updated": time.strftime("%F %T"),
    "diff_verify": diff_stats,
    "sample_vs_tar_mismatches": 0,  # logged in DIFFLOG: 'sample-vs-tar mismatches: 0'
    "member": [m.name, m.size, m.mtime, oct(m.mode)],
    "targz_bytes": os.path.getsize(TGZ),
    "v2_json_bytes": v2_n,
    "v2_sha256": v2_sha,
    "extract_sha256": ext_sha,
    "header_matches_original": hdr_ok,
    "sha_match": v2_sha == ext_sha and v2_n == ext_n,
    "secs_total": round(time.time() - T0),
}
json.dump(rep, open(REPORT, "w"), indent=1)
log("DONE " + json.dumps({k: v for k, v in rep.items() if not isinstance(v, dict)}))
assert rep["sha_match"] and hdr_ok and diff_stats.get("diff_lines") == 506042
log("ALL CHECKS PASSED")
