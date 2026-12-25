"""4h marathon: base 1024x1024 + hires Latent x1.5 (->1536x1536), same settings/prompt as hires round.
Random seed per image; runs until 07:15 local; saves to seeds3/; tolerant of transient errors."""
import json, urllib.request, base64, os, time, datetime

BASE = "http://192.168.50.136:7860"
WS = r"C:\Users\user\.hermes\workspace-261221"
OUT = os.path.join(WS, "seeds3")
os.makedirs(OUT, exist_ok=True)

adv = [True, "SD3", "v_prediction", True, "v_prediction", 120.0, 0.002, 500.0, 0.03,
       2.0, 3.0, 1.73, 1.15, 0.5, 1024.0, 1024.0, "flow"]
sag = [True, 0.5, 2.0]

def payload():
    return {
        "prompt": ",", "negative_prompt": ",", "seed": -1,
        "n_iter": 1, "batch_size": 1,
        "steps": 64, "sampler_name": "Euler", "scheduler": "Automatic", "cfg_scale": 4.0,
        "width": 1024, "height": 1024,
        "enable_hr": True, "hr_scale": 1.5, "hr_upscaler": "Latent",
        "denoising_strength": 0.7, "hr_cfg": 4.0, "hr_second_pass_steps": 0,
        "override_settings": {"sd_model_checkpoint": "astolforf.safetensors [82e7f6bcb3]"},
        "override_settings_restore_afterwards": False,
        "alwayson_scripts": {
            "advanced model sampling for reforge": {"args": adv},
            "selfattentionguidance integrated": {"args": sag},
        },
    }

now = datetime.datetime.now()
end = now.replace(hour=7, minute=15, second=0, microsecond=0)
if end <= now:
    end += datetime.timedelta(days=1)
print(f"deadline {end:%Y-%m-%d %H:%M:%S} local; now {now:%H:%M:%S}", flush=True)

t0, n, fails, consec = time.time(), 0, 0, 0
while time.time() < end.timestamp():
    try:
        req = urllib.request.Request(BASE + "/sdapi/v1/txt2img", data=json.dumps(payload()).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        r = json.loads(urllib.request.urlopen(req, timeout=1200).read())
        info = json.loads(r["info"])
        seed = info["all_seeds"][0]
        img = base64.b64decode(r["images"][0])
        p = os.path.join(OUT, f"{seed}.png")
        open(p, "wb").write(img)
        n += 1; consec = 0
        elapsed = time.time() - t0
        remain = end.timestamp() - time.time()
        eta_imgs = int(remain / (elapsed / n)) if n else 0
        print(f"[{elapsed/60:5.1f}m] #{n:3d} seed={seed} {len(img)//1024}KB model={info.get('sd_model_name')} "
              f"adv={info.get('extra_generation_params',{}).get('advanced_sampling_mode')} | ~{eta_imgs} more before deadline",
              flush=True)
    except Exception as e:
        fails += 1; consec += 1
        print(f"ERROR ({fails} total, {consec} consecutive): {type(e).__name__}: {str(e)[:200]}", flush=True)
        if consec >= 8:
            print("FATAL: 8 consecutive failures, aborting early", flush=True)
            break
        time.sleep(15)

manifest = sorted(f.split(".")[0] for f in os.listdir(OUT) if f.endswith(".png"))
json.dump({"deadline": str(end), "generated": n, "errors": fails, "files": manifest},
          open(os.path.join(OUT, "manifest.json"), "w"))
print(f"END at {datetime.datetime.now():%H:%M:%S}: generated {n} images this run, {fails} errors, {len(manifest)} files total. REACHED DEADLINE" , flush=True)
