"""Batch-caption a directory of images via an OpenAI-compatible vision backend.

Resumable (skips existing non-empty outputs), parallel workers, retry/backoff.
Designed for dataset-scale captioning; one .txt per image, same stem.

Usage:
  python caption_batch.py [--in-dir DIR] [--out-dir DIR] [--workers N]
                          [--base-url URL] [--model NAME] [--max-side PX]
                          [--limit N] [--ext png,jpg,webp]
Env fallbacks: CAP_BASE_URL, CAP_MODEL, CAP_API_KEY (sent as Bearer if set).
"""
import argparse, base64, concurrent.futures as cf, io, json, os, sys, time, urllib.request

PROMPT = """You are captioning an image for an AI-art dataset. Reply with exactly two lines:
DESC: <2-4 sentences describing subject, pose, setting, art style (medium, linework, shading, color), framing, background, and any visible text/signature/speech-bubbles/UI elements — literal, no judgment>
TAGS: <comma-separated lowercase tags: subject type, clothing, pose, art style, palette, composition, and negative-style flags like sketch, monochrome, undercolor-draft, speech-bubbles, watermark IF present>"""

def enc_image(path, max_side):
    with open(path, "rb") as f:
        raw = f.read()
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        im = im.convert("RGB")
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        raw = buf.getvalue()
    except Exception:
        pass  # send original bytes if PIL missing/fails
    return base64.b64encode(raw).decode()

def caption_one(path, args, retries=3):
    url = args.base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": args.model,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{enc_image(path, args.max_side)}"}},
        ]}],
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
    }
    headers = {"Content-Type": "application/json"}
    if args.api_key:
        headers["Authorization"] = "Bearer " + args.api_key
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
            r = json.loads(urllib.request.urlopen(req, timeout=args.timeout).read())
            text = r["choices"][0]["message"]["content"].strip()
            if text:
                return text
            raise ValueError("empty completion")
        except Exception as e:
            if attempt == retries - 1:
                return f"ERROR: {type(e).__name__}: {str(e)[:200]}"
            time.sleep(2 ** attempt * 3)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-dir", default=".")
    ap.add_argument("--out-dir", default="captions")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--base-url", default=os.environ.get("CAP_BASE_URL", "http://192.168.50.158:8000/v1"))
    ap.add_argument("--model", default=os.environ.get("CAP_MODEL", "Qwen3.8-Flash-Next"))
    ap.add_argument("--api-key", default=os.environ.get("CAP_API_KEY", ""))
    ap.add_argument("--max-side", type=int, default=768)
    ap.add_argument("--max-tokens", type=int, default=400)
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ext", default="png,jpg,jpeg,webp")
    args = ap.parse_args()

    exts = tuple("." + e.strip().lower().lstrip(".") for e in args.ext.split(","))
    os.makedirs(args.out_dir, exist_ok=True)
    todo, skipped = [], 0
    for name in sorted(os.listdir(args.in_dir)):
        src = os.path.join(args.in_dir, name)
        if not (os.path.isfile(src) and name.lower().endswith(exts)):
            continue
        dst = os.path.join(args.out_dir, os.path.splitext(name)[0] + ".txt")
        if os.path.isfile(dst) and os.path.getsize(dst) > 20:
            skipped += 1
            continue
        todo.append((src, dst))
    if args.limit:
        todo = todo[:args.limit]
    print(f"to caption: {len(todo)}, pre-skipped (done): {skipped}, workers: {args.workers}", flush=True)

    t0, done, errs = time.time(), 0, []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(caption_one, s, args): (s, d) for s, d in todo}
        for fut in cf.as_completed(futs):
            s, d = futs[fut]
            text = fut.result()
            done += 1
            if text.startswith("ERROR:"):
                errs.append(os.path.basename(s))
                print(f"[{time.time()-t0:6.1f}s] FAIL {os.path.basename(s)}: {text[:120]}", flush=True)
            else:
                tmp = d + ".part"
                open(tmp, "w", encoding="utf-8").write(text + "\n")
                os.replace(tmp, d)
                print(f"[{time.time()-t0:6.1f}s] ok {done}/{len(todo)} {os.path.basename(d)}", flush=True)
    print(f"DONE {done} in {time.time()-t0:.0f}s, errors: {len(errs)}" + (f" -> {errs[:10]}" if errs else ""), flush=True)

if __name__ == "__main__":
    main()
