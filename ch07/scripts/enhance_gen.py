# Enhance temp-astolfo images: same seed/settings, original tags + prose caption appended, negative ","
import json, base64, io, os, sys, time, urllib.request

API = "http://192.168.50.136:7860/sdapi/v1/txt2img"
MODEL = "astolforf.safetensors [82e7f6bcb3]"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "enhanced")
os.makedirs(OUT, exist_ok=True)

ADV = [True,"SD3","v_prediction",True,"v_prediction",120.0,0.002,500.0,0.03,2.0,3.0,1.73,1.15,0.5,1024.0,1024.0,"flow"]
DYN = [True,False,4.0,1.0,"Constant",0.0,"Constant",0.0,1.0,"enable","MEAN","AD",1.0]
SAG = [True,0.5,2]

JOBS = {
 # file: (base_prompt_tags, caption, width, height, seed)
 "00016-3640716366.png": (
  "asanagi, 1boy, solo, pov, penis, sex, anal, cum, condom, steam, astolfo, santa costume, anthro, furry",
  "A pink-haired Astolfo femboy in a red Santa dress lies flushed and drooling on crumpled red bedsheets, "
  "the fur-trimmed dress hiked up around his waist while the viewer's purple-condom-wrapped cock thrusts into "
  "his spread bare buttocks, used condoms scattered beside his thighs, white cum leaking from the entry point, "
  "thick steam rising off his overheated body, gloved hands clutching the sheets, glazed purple eyes and an "
  "open-mouthed moan with tongue out, flat cel colors and bold clean linework.",
  768, 1344, 3640716366),
 "00018-2418481087.png": (
  "asanagi, 1boy, solo, pov, penis, sex, full_nelson, cum, condom, steam, astolfo, santa costume, anthro, furry",
  "The pink-haired Santa Astolfo femboy is locked in a full nelson, an unseen partner's arms pinning his wrists "
  "back behind him while his legs are held wide open toward the first-person viewer, his own soft penis and "
  "testicles fully exposed, a used purple condom resting nearby on the messy sheets, cheeks soaked red, eyes "
  "half-lidded and rolling, tongue lolling out in dazed surrender, slick cum streaks and rising wisps of steam, "
  "braided pink tail spilling across the bedding, flat vivid doujin coloring with bold outlines.",
  768, 1344, 2418481087),
 "00023-3756754869.png": (
  "asanagi, 1boy, solo, pov, penis, sex, full_nelson, cum, condom, steam, astolfo, santa costume, anthro, furry",
  "Spread-eagle on dark blue sheets, the pink-haired Astolfo femboy in a frilled Santa dress and hat has his "
  "arms pulled up and pinned behind his head in a full nelson by the viewer, legs splayed wide to present his "
  "exposed crotch where a condom-sheathed cock presses deep, glossy cum dripping between his thighs, a "
  "discarded purple condom twisted beside his stocking, flushed face, vacant purple stare and lolling tongue, "
  "heat steam curling off his sweat-slick skin, saturated flat colors and crisp hentai-manga linework.",
  1024, 1024, 3756754869),
 "00026-927129516.png": (
  "asanagi, 1boy, solo, pov, penis, sex, anal, cum, condom, steam, astolfo, santa costume, anthro, furry",
  "High-angle POV looking down at the pink-haired Astolfo femboy lying on his back with legs kicked up in an "
  "M-shape, red Santa top bunched at his chest and skirt pulled aside, gloved hands flung above his head, as "
  "the viewer's large purple-condom-covered cock presses against his stretched anus, white cum dripping from "
  "the tip and pooling on the sheet, his braided tail curling at his hip, blissed-out cross-eyed expression, "
  "mouth open with a fang and tongue out, heavy blush and steam, bold flat-shaded doujin style.",
  1024, 1024, 927129516),
 "00031-1705753747.png": (
  "asanagi, 1boy, solo, pov, penis, sex, anal, looking_back, cum, condom, steam, astolfo, santa costume, anthro, furry",
  "The pink-haired Astolfo femboy is taken doggy-style on rumpled red bedding, propped on his gloved hands with "
  "the Santa dress shoved up around his wrists, round bare butt raised as a thick magenta-condom-wrapped cock "
  "buried in his anus, fluffy braided tail curled aside, head twisted back over his shoulder to meet the "
  "viewer with teary, pleading purple eyes and a flushed open-mouthed smile, cum splatters and puffs of steam "
  "around the joining point, vibrant flat coloring with exaggerated hentai proportions.",
  1024, 1024, 1705753747),
}

def gen(fname, tags, caption, w, h, seed):
    prompt = tags + ", " + caption
    infotext = (f"{prompt}\nNegative prompt: ,\nSteps: 64, Sampler: Euler, Schedule type: Automatic, "
        f"CFG scale: 4, Seed: {seed}, Size: {w}x{h}, Model hash: 82e7f6bcb3, Model: astolforf, "
        "Denoising strength: 0.7, Hires CFG Scale: 4, Hires upscale: 2, Hires upscaler: Latent, "
        "advanced_sampling_enabled: True, advanced_sampling_mode: SD3, sd3_shift: 3.0, "
        "dynthres_enabled: True, sag_enabled: True, sag_scale: 0.5, sag_blur_sigma: 2")
    payload = {
      "prompt": prompt, "negative_prompt": ",",
      "steps": 64, "sampler_name": "Euler", "cfg_scale": 4, "width": w, "height": h,
      "seed": seed, "override_settings": {"sd_model_checkpoint": MODEL},
      "enable_hr": True, "hr_scale": 2, "hr_upscaler": "Latent",
      "denoising_strength": 0.7, "hr_cfg": 4,
      "infotext": infotext,
      "alwayson_scripts": {
        "advanced model sampling for reforge": {"args": ADV},
        "dynamicthresholding (cfg-fix) integrated": {"args": DYN},
        "selfattentionguidance integrated": {"args": SAG}}}
    req = urllib.request.Request(API, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    r = json.load(urllib.request.urlopen(req, timeout=1800))
    img = base64.b64decode(r["images"][0])
    path = os.path.join(OUT, fname)
    with open(path, "wb") as f: f.write(img)
    info = r.get("info") or {}
    if isinstance(info, str):
        try: info = json.loads(info)
        except Exception: info = {}
    rec = {"file": fname, "seconds": round(time.time()-t0,1), "bytes": len(img),
           "seed_used": info.get("seed"), "prompt": prompt,
           "advanced_echo": info.get("extra_generation_params", {})}
    with open(os.path.join(OUT, "gen_log.json"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps({k: rec[k] for k in ("file","seconds","bytes","seed_used")}))
    return rec

if __name__ == "__main__":
    names = sys.argv[1:] or sorted(JOBS)
    for n in names:
        gen(n, *JOBS[n])
