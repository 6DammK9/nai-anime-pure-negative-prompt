import os, tarfile, traceback
WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
base = rf"{WS}\captions\0000"
for p in (base + ".tar", base + ".tar.orig"):
    print(p, os.path.getsize(p))
for p in (base + ".tar.orig", base + ".tar"):
    t = tarfile.open(p)
    bad = []
    ok = 0
    for m in t:
        try:
            t.extractfile(m).read()
            ok += 1
        except Exception as e:
            bad.append((m.name, str(e)[:60]))
    print(os.path.basename(p), "readable:", ok, "errors:", bad[:5], "count", len(bad))
# raw tail bytes
for p in (base + ".tar", base + ".tar.orig"):
    with open(p, "rb") as f:
        f.seek(-2048, os.SEEK_END)
        tail = f.read()
    print(os.path.basename(p), "tail nonzero blocks:", sum(1 for i in range(0, 2048, 512) if tail[i:i+512].strip(b"\0")))
