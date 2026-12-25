"""Generate an image on reForge (latest, Gradio-6 only) via the API.

Legacy /sdapi/v1/txt2img is GONE in reForge (404); /gradio_api/info lists no named
endpoints either. The working route is the Gradio event API:

  1. GET  /config                          -> component graph + event table
  2. dependencies[i] with api_name "txt2img" (the txt2media tab Generate/submit event)
     -> inputs is the ordered list of 237 component ids; each component's
        props.value from /config is the value currently on the UI -> our payload base.
  3. POST /gradio_api/call/txt2img {"data":[...237 values...]}            -> {"event_id":...}
  4. GET  /gradio_api/call/txt2img/{event_id}  (SSE)                      -> event: complete
     complete payload = [gallery, parameters_json, html_info, html_info2]
     gallery[0]["image"]["url"] is downloadable via GET (/gradio_api/file=...).

Overrides are keyed by component id (see IDS below; find more via /config).
Run:  python reforge_api.py "your prompt" [outfile.png]

NOTE: the astolforf DiT checkpoint needs Advanced sampling (SD3 mode) + dynthres + SAG
(discrete/DPM++ defaults yield junk). Defaults below match the reference image EXIF:
Steps 48, Euler, CFG 4, 768x1344, sd3_shift 3.0, dynthres mimic 4.0 phi 0.3, sag 0.5/2.
"""
import json, sys, urllib.request, shutil, time

BASE = "http://192.168.50.136:7860"

# component ids in the txt2media event (from /config, api_name=txt2img)
IDS = {
    "prompt": 5, "negative": 9, "width": 184, "height": 185,
    "steps": 56, "sampler": 54, "scheduler": 55, "cfg": 194, "seed": 197,
    "adv_sampling": 788, "sampling_mode": 789, "sd3_shift": 807,
    "dynthres": 736, "mimic_scale": 740, "threshold_pct": 741, "phi": 752,
    "sag": 636, "sag_scale": 637, "sag_sigma": 638,
}

OVERRIDES = {
    IDS["width"]: 768, IDS["height"]: 1344,
    IDS["steps"]: 48, IDS["sampler"]: "Euler", IDS["cfg"]: 4.0,
    IDS["adv_sampling"]: True, IDS["sampling_mode"]: "SD3", IDS["sd3_shift"]: 3.0,
    IDS["dynthres"]: True, IDS["mimic_scale"]: 4.0, IDS["threshold_pct"]: 1.0, IDS["phi"]: 0.3,
    IDS["sag"]: True, IDS["sag_scale"]: 0.5, IDS["sag_sigma"]: 2.0,
    IDS["seed"]: -1,
}

def get_json(path, timeout=60):
    return json.loads(urllib.request.urlopen(BASE + path, timeout=timeout).read())

def main():
    prompt = sys.argv[1] if len(sys.argv) > 1 else ""
    out = sys.argv[2] if len(sys.argv) > 2 else None
    cfg = get_json("/config", 120)
    deps = cfg["dependencies"]
    comp = {c["id"]: c for c in cfg["components"]}
    dep = next(d for d in deps if d.get("api_name") == "txt2img")
    ins = dep["inputs"]
    data = [comp[i].get("props", {}).get("value") for i in ins]
    for cid, val in OVERRIDES.items():
        data[ins.index(cid)] = val
    data[ins.index(IDS["prompt"])] = prompt

    req = urllib.request.Request(BASE + "/gradio_api/call/txt2img",
        data=json.dumps({"data": data}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    ev = json.loads(urllib.request.urlopen(req, timeout=60).read())["event_id"]

    req = urllib.request.Request(BASE + f"/gradio_api/call/txt2img/{ev}",
                                 headers={"Accept": "text/event-stream"})
    resp = urllib.request.urlopen(req, timeout=900)
    event, result, buf = None, None, []
    t0 = time.time()
    for raw in resp:
        line = raw.decode("utf-8", "replace").rstrip("\n")
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            buf.append(line[5:].strip())
        elif line == "" and buf and event:
            payload = "\n".join(buf)
            if event == "complete":
                result = json.loads(payload); break
            if event == "error":
                sys.exit("generation error: " + payload[:500])
            buf, event = [], None
    assert result, "SSE closed without complete event"
    gal = result[0]
    imgs = gal["value"] if isinstance(gal, dict) else gal
    info = json.loads(result[1]) if isinstance(result[1], str) else result[1]
    print(f"done in {time.time()-t0:.1f}s | seed {info['seed']} | {info['width']}x{info['height']} "
          f"| {info.get('sampler_name')} {info.get('steps')} steps cfg {info.get('cfg_scale')} "
          f"| model {info.get('sd_model_name')} | {len(imgs)} image(s)")
    urls = [im["image"]["url"] for im in imgs]
    if out:
        with urllib.request.urlopen(urls[0], timeout=120) as r, open(out, "wb") as f:
            shutil.copyfileobj(r, f)
        print("saved:", out)
    for u in urls:
        print("url:", u)

if __name__ == "__main__":
    main()
