"""서바이버 바닥 타일 — ComfyUI 'seamless' 워크플로우 (KREA2 Turbo + SeamlessTile + MakeCircularVAE).

모델과 VAE 를 둥글게 이어 그려서 (Make a copy 는 이 ComfyUI 에서 pickle 오류 → 제자리로 바꾸고 끝나면 /free) 위아래 · 좌우가 이음매 없이 이어지는 정사각 타일을 뽑는다.
결과: game-dungeonmaster/images/floor_<id>.png (--size 로 줄임, 기본 512)
기록: game-dungeonmaster/docs/그림_목록.md

사용:
  python tools/make_floor.py --id w1 --seed 11 --prompt "cracked dark asphalt city street"
"""
import argparse
import json
import random
import time
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image

GAME = Path(__file__).resolve().parent.parent
HEAD = "seamless tileable texture, top-down view of a game ground tile, "
TAIL = (", hand-painted stylized game art, dark muted tones, even soft lighting, "
        "uniform evenly distributed pattern, flat orthographic view, high detail")
NEG = ("perspective, horizon, sky, vignette, border, frame, text, watermark, logo, people, character, "
       "strong directional shadow, depth of field, blurry, single large object in the center, lowres")

ap = argparse.ArgumentParser()
ap.add_argument("--id", required=True)
ap.add_argument("--prompt", required=True)
ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--size", type=int, default=512)
ap.add_argument("--url", default="http://127.0.0.1:8188")
a = ap.parse_args()

seed = a.seed if a.seed is not None else random.randint(0, 2**31)
text = HEAD + a.prompt.rstrip(" ,.") + TAIL
wf = {
    "12": {"class_type": "UNETLoader", "inputs": {"unet_name": "krea2_turbo_fp8_scaled.safetensors", "weight_dtype": "default"}},
    "13": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_fp8_scaled.safetensors", "type": "krea2", "device": "default"}},
    "14": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
    "1": {"class_type": "SeamlessTile", "inputs": {"model": ["12", 0], "tiling": "enable", "copy_model": "Modify in place"}},
    "16": {"class_type": "MakeCircularVAE", "inputs": {"vae": ["14", 0], "tiling": "enable", "copy_vae": "Modify in place"}},
    "2": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["13", 0], "text": text}},
    "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["13", 0], "text": NEG}},
    "18": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
    "4": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["18", 0],
                                                "seed": seed, "steps": 8, "cfg": 1, "sampler_name": "er_sde", "scheduler": "simple", "denoise": 1}},
    "17": {"class_type": "VAEDecode", "inputs": {"samples": ["4", 0], "vae": ["16", 0]}},
    "6": {"class_type": "SaveImage", "inputs": {"images": ["17", 0], "filename_prefix": f"game_tiles_krea2/survivor_floor_{a.id}"}},
}
print(text, "\nseed", seed)


def post(path, body):
    r = urllib.request.Request(a.url + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t = urllib.request.urlopen(r).read()
    return json.loads(t) if t.strip() else {}


pid = post("/prompt", {"prompt": wf})["prompt_id"]
while True:
    h = json.load(urllib.request.urlopen(f"{a.url}/history/{pid}"))
    if pid in h and h[pid].get("outputs"):
        im = h[pid]["outputs"]["6"]["images"][0]
        break
    if pid in h and h[pid].get("status", {}).get("status_str") == "error":
        post("/free", {"unload_models": True, "free_memory": True})
        raise SystemExit("ComfyUI 오류: " + json.dumps(h[pid]["status"]["messages"][-1], ensure_ascii=False)[:600])
    time.sleep(1)
# 제자리로 둥글게 바꾼 모델 · VAE 가 캐시에 남아 다른 그림까지 타일이 되지 않게 비운다
post("/free", {"unload_models": True, "free_memory": True})
q = f"filename={im['filename']}&subfolder={im['subfolder']}&type={im['type']}"
img = Image.open(BytesIO(urllib.request.urlopen(f"{a.url}/view?{q}").read())).convert("RGB")
img = img.resize((a.size, a.size), Image.LANCZOS)
dest = GAME / "images" / f"floor_{a.id}.png"
img.save(dest, optimize=True)
print("saved", dest, img.size)

log = GAME / "docs" / "그림_목록.md"
t = log.read_text(encoding="utf-8") if log.exists() else "# 그림 목록\n\n> 생성 스크립트가 남기는 기록. 같은 파일은 덮어쓴다.\n"
name = f"floor_{a.id}"
block = (f"## {name}\n- 생성: {time.strftime('%Y-%m-%d')} · seed `{seed}` · `tools/make_floor.py --size {a.size}` (ComfyUI seamless)\n"
         f"```\n{a.prompt}\n```\n")
parts = [x for x in t.split("\n## ") if not x.startswith(name + "\n")]
log.write_text("\n## ".join(parts).rstrip("\n") + "\n\n" + block, encoding="utf-8")
