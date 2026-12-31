"""Spot-check patched shard vs .orig: parity, byte-identity of untouched, samples."""
import json, os, sys, tarfile

shard = sys.argv[1] if len(sys.argv) > 1 else "0000"
WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
base = rf"{WS}\captions\{shard}"

def slurp(path):
    d = {}
    with tarfile.open(path) as t:
        for m in t:
            d[m.name] = (t.extractfile(m).read(), m.mtime, m.mode)
    return d

new, old = slurp(base + ".tar"), slurp(base + ".tar.orig")
broken = set(json.load(open(base + ".scan.json"))["tags"])
print(f"names_equal: {list(new)==list(old)}  n={len(new)}")
print(f"headers(name/mtime/mode) preserved: {all(new[k][1:]==old[k][1:] for k in new)}")
changed = [k for k in new if new[k][0] != old[k][0]]
print(f"changed={len(changed)} expected={len(broken)} changed_set==broken_set: {set(changed)==broken}")
print(f"untouched byte-identical: {all(new[k][0]==old[k][0] for k in new if k not in broken)}")
for b in list(broken)[:2]:
    print("---", b)
    print("OLD:", old[b][0].decode()[:170].replace(chr(10), " "))
    txt = new[b][0].decode()
    print("NEW:", txt[:250])
    print("NEW chars:", len(txt))
