"""Patch broken (tag-dump) captions in e621_2024-captions-1ktar shards.

A shard = NN.tar holding <postid>.caption files. ~13-22% of captions are
e621 tag dumps (alphabetically sorted, all-lowercase, underscore tokens)
instead of natural prose. This tool detects them by cheap structural rules
and replaces the text with a fresh VLM caption generated from the image
(found in the matching data-NN.tar / data2-NN.tar image tars).

Phases (run in order; all resumable):
  scan     classify every member of the caption tar  -> <shard>.scan.json
  extract  pull needed .webp images out of image tars -> imgs/
  caption  batch-caption imgs/ via vision backend     -> newcaps/<stem>.caption
  apply    rewrite the tar in place with replacements (backs up once to .orig)
  verify   stream the patched tar and re-classify

Usage:
  python patch_captions.py scan   --tar 0014.tar
  python patch_captions.py extract --tar 0014.tar --images data-0014.tar data2-0014.tar
  python patch_captions.py caption --tar 0014.tar [--workers 8]
  python patch_captions.py apply   --tar 0014.tar
  python patch_captions.py verify  --tar 0014.tar

Detection rule (CPU-cheap, no ML):
  tokens = whitespace-split; taglist iff
    taglike ratio > 0.9   (tokens only use the lowercase tag charset [a-z0-9_.()/\\:*+-'])
    AND zero capitalized tokens AND stopword ratio < 0.03
    AND token stream is >=95% alphabetically non-decreasing (e621 dumps tags sorted; prose never is)
"""
import argparse, base64, concurrent.futures as cf, io, json, os, re, sys, time
import tarfile, urllib.request

STOP = set("the a an and or of with in on at is are was were she he it its his her "
           "their this that has have you your i me my we us for to from by as be been being".split())
TAGTOK = re.compile(r"^[a-z0-9][a-z0-9_.()/\\:*+\-']*$")

def classify(text):
    """Return 'tags' for e621 tag dumps, else 'prose'."""
    toks = text.split()
    n = len(toks)
    if n < 4:
        return "prose"  # too short to decide; assume fine
    taglike = sum(1 for w in toks if TAGTOK.match(w)) / n
    caps = sum(1 for w in toks if w[:1].isupper()) / n
    stop = sum(1 for w in toks if w.lower() in STOP) / n
    srt = sum(1 for a, b in zip(toks, toks[1:]) if a <= b) / (n - 1)
    return "tags" if (taglike > 0.9 and caps == 0 and stop < 0.03 and srt > 0.95) else "prose"

# ---------------------------------------------------------------- tar helpers
def iter_tar(path):
    """Yield (name, filepos_of_header, size) by raw block walking (ustar)."""
    with open(path, "rb") as f:
        pos = 0
        while True:
            hdr = f.read(512)
            if len(hdr) < 512 or hdr == b"\0" * 512:
                return
            name = hdr[0:100].split(b"\0")[0].decode("utf-8", "replace")
            try:
                size = int(hdr[124:136].split(b"\0")[0].strip() or b"0", 8)
            except ValueError:
                return
            if hdr[156:157] == b"2":  # GNU sparse: bail, unexpected here
                raise RuntimeError(f"sparse member {name}: unsupported")
            yield name, pos, size
            pos += 512 + ((size + 511) // 512) * 512
            f.seek(pos)

def report_path(tar): return os.path.splitext(tar)[0] + ".scan.json"

# ------------------------------------------------------------------- phases
def phase_scan(args):
    res = {"prose": [], "tags": []}
    with tarfile.open(args.tar) as t:
        for m in t:
            txt = t.extractfile(m).read().decode("utf-8", "replace").strip()
            res[classify(txt)].append(m.name)
    rep = {"tar": args.tar, "n": len(res["prose"]) + len(res["tags"]), **res}
    json.dump(rep, open(report_path(args.tar), "w"))
    print(f"{args.tar}: {rep['n']} members, broken(tags)={len(res['tags'])} "
          f"({100*len(res['tags'])/max(rep['n'],1):.1f}%), prose={len(res['prose'])}")
    return rep

def phase_extract(args):
    rep = json.load(open(report_path(args.tar)))
    want = set(os.path.splitext(x)[0] for x in rep["tags"])
    have = {os.path.splitext(n)[0] for n in os.listdir("imgs")} if os.path.isdir("imgs") else set()
    need = want - have
    if not need:
        print("all images already in imgs/"); return
    got = set()
    for imgtar in args.images:
        if not need:
            break
        print(f"scanning {imgtar} for {len(need)} images...", flush=True)
        with tarfile.open(imgtar) as t:
            for m in t:
                stem = os.path.splitext(m.name)[0]
                if stem in need:
                    data = t.extractfile(m).read()
                    open(os.path.join("imgs", stem + ".webp"), "wb").write(data)
                    got.add(stem)
        need -= got
    print(f"extracted {len(got)}, still missing {len(need)}" + (f" -> {sorted(need)[:5]}" if need else ""))
    json.dump(sorted(need), open(report_path(args.tar) + ".noimage.json", "w"))

PROMPT = ("You are writing the text caption of an NSFW art-training image. "
          "Reply with ONE flowing paragraph - no line breaks, no lists, no labels, no markdown - "
          "describing the image literally: the subject(s) (species, gender, hair, clothing), "
          "pose and any sex act depicted using blunt anatomical words (cock, pussy, balls, anus, cum, ...), "
          "facial expression, background/setting, art style (medium, linework, shading, color palette), "
          "framing/camera angle, and any visible text, signatures or watermarks. "
          "100-220 words. Be matter-of-fact, never moralize or hedge.")

def enc_image(path, max_side=768):
    from PIL import Image
    im = Image.open(io.BytesIO(open(path, "rb").read())); im = im.convert("RGB")
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()

def caption_one(path, a, retries=4):
    url = a.base_url.rstrip("/") + "/chat/completions"
    body = {"model": a.model,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{enc_image(path, a.max_side)}"}}]}],
            "max_tokens": a.max_tokens, "temperature": a.temperature}
    headers = {"Content-Type": "application/json"}
    if a.api_key:
        headers["Authorization"] = "Bearer " + a.api_key
    last = "empty"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
            r = json.loads(urllib.request.urlopen(req, timeout=a.timeout).read())
            text = " ".join(r["choices"][0]["message"]["content"].split())  # one line
            if text and classify(text) == "prose":
                return text
            last = f"bad output ({classify(text) if text else 'empty'})"
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:150]}"
        time.sleep(2 ** attempt * 3)
    return f"ERROR: {last}"

def phase_caption(args):
    rep = json.load(open(report_path(args.tar)))
    os.makedirs("newcaps", exist_ok=True)
    todo, done = [], 0
    for name in rep["tags"]:
        stem = os.path.splitext(name)[0]
        img = os.path.join("imgs", stem + ".webp")
        out = os.path.join("newcaps", stem + ".caption")
        if not os.path.isfile(img):
            continue
        if os.path.isfile(out) and os.path.getsize(out) > 50:
            done += 1; continue
        todo.append((img, out))
    print(f"to caption: {len(todo)}, pre-done: {done}, workers: {args.workers}", flush=True)
    t0, n, errs = time.time(), 0, []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(caption_one, s, args): (s, d) for s, d in todo}
        for fut in cf.as_completed(futs):
            s, d = futs[fut]; text = fut.result(); n += 1
            if text.startswith("ERROR:"):
                errs.append(os.path.basename(s)); print(f"[{time.time()-t0:6.1f}s] FAIL {s}: {text[:120]}", flush=True)
            else:
                tmp = d + ".part"; open(tmp, "w", encoding="utf-8").write(text + "\n"); os.replace(tmp, d)
                if n % 25 == 0 or n == len(todo):
                    print(f"[{time.time()-t0:6.1f}s] {n}/{len(todo)} ok, {len(errs)} err", flush=True)
    print(f"DONE {n} in {time.time()-t0:.0f}s, errors: {len(errs)}" + (f" -> {errs[:10]}" if errs else ""), flush=True)

def phase_apply(args):
    rep = json.load(open(report_path(args.tar)))
    broken = set(rep["tags"])
    new = {}
    if os.path.isdir("newcaps"):
        for f in os.listdir("newcaps"):
            if f.endswith(".caption"):
                new[f] = open(os.path.join("newcaps", f), encoding="utf-8").read().strip().encode("utf-8")
    patch = {k: v for k, v in new.items() if k in broken}
    skipped = sorted(broken - set(patch))
    tmp = args.tar + ".tmp"
    n_repl = n_keep = 0
    with open(args.tar, "rb") as src, open(tmp, "wb") as dst:
        fpos = 0
        while True:
            src.seek(fpos); hdr = src.read(512)
            if len(hdr) < 512 or hdr == b"\0" * 512:
                break
            name = hdr[0:100].split(b"\0")[0].decode()
            size = int(hdr[124:136].split(b"\0")[0].strip() or b"0", 8)
            data = src.read(size)
            fpos += 512 + ((size + 511) // 512) * 512
            if name in patch and not data.decode("utf-8", "replace").startswith("ERROR"):
                nd = patch[name]
                hdr = bytearray(hdr)
                hdr[124:136] = b"%011o\0" % len(nd)
                hdr[148:156] = b"        "
                hdr[148:156] = b"%06o\0 " % (sum(hdr) & 0o777777)  # ustar: space after 6-octal
                dst.write(bytes(hdr)); dst.write(nd)
                dst.write(b"\0" * ((512 - len(nd) % 512) % 512))
                n_repl += 1
            else:
                dst.write(bytes(hdr)); dst.write(data)
                dst.write(b"\0" * ((512 - size % 512) % 512))
                n_keep += 1
        # copy trailing blocks (two zero blocks + any padding) verbatim
        src.seek(fpos)
        rest = src.read()
        dst.write(rest if rest and rest.rstrip(b"\0") or rest == b"" else b"\0" * (len(rest) or 10240))
        if not rest:
            dst.write(b"\0" * 10240)
    if args.backup:
        bak = args.tar + ".orig"
        if not os.path.exists(bak):
            os.replace(args.tar, bak); import shutil; shutil.copyfile(bak, args.tar)
        else:
            os.remove(args.tar)
    os.replace(tmp, args.tar)
    print(f"applied {n_repl} replacements, {n_keep} members kept as-is, "
          f"broken-without-new-caption: {len(skipped)}")

def phase_verify(args):
    import collections
    c = collections.Counter(); bad = []
    with tarfile.open(args.tar) as t:
        for m in t:
            txt = t.extractfile(m).read().decode("utf-8", "replace").strip()
            k = classify(txt); c[k] += 1
            if txt.startswith("ERROR") or len(txt) < 40:
                bad.append(m.name)
            if "ERROR" in txt[:20] or "\ufffd" in txt:
                bad.append(m.name + "?")
    print(f"{args.tar}: {dict(c)} still-broken={c['tags']} suspicious={len(bad)}")
    if bad: print("  ", bad[:20])
    return c

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["scan", "extract", "caption", "apply", "verify"])
    ap.add_argument("--tar", required=True, help="caption tar shard, e.g. 0014.tar")
    ap.add_argument("--images", nargs="*", default=[], help="image tars for extract phase")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--base-url", default=os.environ.get("CAP_BASE_URL", "http://192.168.50.158:8000/v1"))
    ap.add_argument("--model", default=os.environ.get("CAP_MODEL", "Qwen3.8-Flash-Next"))
    ap.add_argument("--api-key", default=os.environ.get("CAP_API_KEY", ""))
    ap.add_argument("--max-side", type=int, default=768)
    ap.add_argument("--max-tokens", type=int, default=450)
    ap.add_argument("--temperature", type=float, default=0.4)
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument("--no-backup", dest="backup", action="store_false")
    args = ap.parse_args()
    os.chdir(os.path.dirname(os.path.abspath(args.tar)) or ".")
    args.tar = os.path.basename(args.tar)
    {"scan": phase_scan, "extract": phase_extract, "caption": phase_caption,
     "apply": phase_apply, "verify": phase_verify}[args.phase](args)

if __name__ == "__main__":
    main()
