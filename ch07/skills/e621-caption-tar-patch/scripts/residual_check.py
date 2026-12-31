"""Confirm residual tag-dumps == captions whose image is missing from both image tars."""
import json, os, sys, tarfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_captions import classify

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")

for shard in (sys.argv[1:] or ["0001", "0500", "0998"]):
    base = rf"{WS}\captions\{shard}"
    ni_path = base + ".scan.json.noimage.json"
    noimg = set(json.load(open(ni_path))) if os.path.isfile(ni_path) else set()
    residual = set()
    with tarfile.open(base + ".tar") as t:
        for m in t:
            txt = t.extractfile(m).read().decode("utf-8", "replace").strip()
            if classify(txt) == "tags":
                residual.add(os.path.splitext(os.path.basename(m.name))[0])
    print(shard, "residual:", len(residual), "noimage:", len(noimg),
          "identical:", residual == noimg, "| post-apply backup exists:", os.path.isfile(base + ".tar.orig"))
