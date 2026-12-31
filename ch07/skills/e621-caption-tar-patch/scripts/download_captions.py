"""Resumable stdlib downloader for 6DammK9/e621_2024-captions-1ktar -> captions/.
Skips files already complete (size match). 8 parallel, atomic .part rename.
Halts if the workspace drive disappears (CAP_WS path unreadable)."""
import json, os, sys, time, urllib.request, concurrent.futures as cf

WS = os.environ.get("CAP_WS", r"E:\workspace-261225")
OUT = os.path.join(WS, "captions")
BASE = "https://huggingface.co/datasets/6DammK9/e621_2024-captions-1ktar/resolve/main/captions/"
LOG = os.path.join(WS, "download.log")

def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%F %T')}] {msg}\n")

def drive_ok():
    return os.path.isdir(WS)

def fetch(name, size):
    dst = os.path.join(OUT, name)
    if os.path.isfile(dst) and os.path.getsize(dst) == size:
        return "skip", name
    tmp = dst + ".part"
    for attempt in range(6):
        try:
            req = urllib.request.Request(BASE + name, headers={"User-Agent": "hermes-fetch"})
            got = 0
            rng = {}
            if os.path.isfile(tmp):
                got = os.path.getsize(tmp)
                if got > size:
                    os.remove(tmp); got = 0
                else:
                    rng["Range"] = f"bytes={got}-"
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "ab" if got else "wb") as f:
                if got and r.status != 206:
                    got = 0; f.close(); f = open(tmp, "wb")
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk); got += len(chunk)
            if got == size:
                os.replace(tmp, dst)
                return "ok", name
            log(f"short read {name}: {got}/{size}, retry")
        except Exception as e:
            log(f"retry {attempt} {name}: {type(e).__name__}: {e}")
            time.sleep(3 * (attempt + 1))
    return "fail", name

def main():
    os.makedirs(OUT, exist_ok=True)
    listing = json.load(open(os.path.join(WS, "manifest.json")))
    todo = [(f["path"], f["size"]) for f in listing]
    log(f"download start: {len(todo)} files, {sum(s for _,s in todo)/2**30:.2f} GiB")
    done = fails = skipped = 0
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fetch, n, s): n for n, s in todo}
        for fut in cf.as_completed(futs):
            st, name = fut.result()
            if st == "ok": done += 1
            elif st == "skip": skipped += 1
            else: fails += 1; log(f"FAILED {name}")
            if (done + fails) % 25 == 0:
                log(f"progress: {done} ok, {skipped} skipped, {fails} fail, {time.time()-t0:.0f}s")
            if not drive_ok():
                log("DRIVE GONE - halting"); os._exit(2)
    total = done + skipped
    log(f"download end: {done} ok, {skipped} skipped, {fails} fail in {time.time()-t0:.0f}s")
    print(json.dumps({"ok": done, "skipped": skipped, "fail": fails}))
    sys.exit(0 if fails == 0 else 1)

if __name__ == "__main__":
    main()
