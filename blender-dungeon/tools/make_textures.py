"""던전 텍스처 — ComfyUI(8188) KREA2 Turbo 로 뽑고 이어 붙게(seamless) 가공.

  python tools/make_textures.py              # 없는 것만
  python tools/make_textures.py --force      # 전부 다시
  python tools/make_textures.py --only floor --seed 7

모델 한 벌은 game-card-world2 와 같다 (KREA2 Turbo · qwen3vl_4b · qwen_image_vae · 8스텝 · cfg 1 · er_sde).
"""
import argparse
import io
import json
import random
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "textures"
URL = "http://127.0.0.1:8188"

COMMON = ("flat orthographic top-down photo texture, evenly lit, no shadows, no perspective, "
          "fills the entire frame edge to edge, seamless tileable game texture, high detail. ")
TEX = {
    "floor": "Old dungeon floor made of large worn square grey flagstones with dark mortar gaps, "
             "slightly mossy cracks, dust",
    "wall": "Medieval castle dungeon wall of rough rectangular grey-brown stone bricks in staggered rows, "
            "dark mortar, weathered surface",
    "wood": "Dark old oak wooden planks running vertically, iron studs, scratched weathered wood grain",
}


def api(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(URL + path, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def workflow(text, seed):
    return {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": "krea2_turbo_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_fp8_scaled.safetensors", "type": "krea2", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": text}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": ""}},
        "latent": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
        "sampler": {"class_type": "KSampler", "inputs": {
            "model": ["unet", 0], "positive": ["pos", 0], "negative": ["neg", 0], "latent_image": ["latent", 0],
            "seed": seed, "steps": 8, "cfg": 1, "sampler_name": "er_sde", "scheduler": "simple", "denoise": 1}},
        "decode": {"class_type": "VAEDecode", "inputs": {"samples": ["sampler", 0], "vae": ["vae", 0]}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["decode", 0], "filename_prefix": "blender-dungeon/tex"}},
    }


def generate(text, seed):
    pid = json.loads(api("/prompt", {"prompt": workflow(text, seed)}))["prompt_id"]
    t0 = time.time()
    while True:
        hist = json.loads(api(f"/history/{pid}"))
        if pid in hist:
            break
        if time.time() - t0 > 600:
            sys.exit("timeout")
        time.sleep(2)
    entry = hist[pid]
    if entry["status"]["status_str"] != "success":
        sys.exit("generation failed: " + json.dumps(entry["status"], ensure_ascii=False)[:1500])
    img = entry["outputs"]["save"]["images"][0]
    q = urllib.parse.urlencode({"filename": img["filename"], "subfolder": img["subfolder"], "type": img["type"]})
    print(f"  done {time.time() - t0:.1f}s")
    return Image.open(io.BytesIO(api(f"/view?{q}"))).convert("RGB")


def make_seamless(img, border=0.25):
    """반 칸 밀린 사본과 섞어 가장자리 이음매를 없앰 — 가운데는 원본, 가장자리는 밀린 사본"""
    a = np.asarray(img, dtype=np.float32)
    h, w = a.shape[:2]
    b = np.roll(a, (h // 2, w // 2), axis=(0, 1))

    def ramp(n):
        d = np.abs(np.arange(n) + 0.5 - n / 2) / (n / 2)           # 가운데 0 → 가장자리 1
        t = np.clip((1 - d) / border, 0, 1)                        # 가장자리 border 폭에서 0→1
        return t * t * (3 - 2 * t)

    m = np.minimum.outer(ramp(h), ramp(w))[..., None]
    return Image.fromarray((a * m + b * (1 - m)).clip(0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=sorted(TEX))
    ap.add_argument("--seed", type=int)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    for name in a.only or TEX:
        dest = OUT / f"{name}.png"
        if dest.exists() and not a.force:
            print(f"skip {dest.name}")
            continue
        seed = a.seed if a.seed is not None else random.randint(1, 2**31)
        print(f"{name} seed {seed}")
        make_seamless(generate(COMMON + TEX[name], seed)).save(dest)
        print(f"  -> {dest}")


if __name__ == "__main__":
    main()
