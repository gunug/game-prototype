"""서바이버 타이틀 화면 그림 두 장 — ComfyUI · KREA2 Turbo.

  bg    : 배경 (폰 세로 375×812 비율 → 720×1552 로 뽑음). 디스토피아 도시를 멀리 높은 CCTV 에서 내려다본 모습 — 땅 · 고층 빌딩 · 하늘까지
  logo  : 제목 글자 '서바이버' — 사용자 워크플로우 03_design_font_krea2_identity_edit 과 같은 짜임
          (Text Fit Canvas → CR Draw Text 로 검은 글자 → Krea2 identity edit LoRA 로 디자인 → BiRefNet-HR 로 바탕 지움)

결과: game-dungeonmaster/images/title_bg.png · images/title_logo.png (투명)
기록: game-dungeonmaster/docs/그림_목록.md

사용:
  python tools/make_title.py --what bg --seed 7
  python tools/make_title.py --what logo --seed 11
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

BG_PROMPT = (
    "Elevated security camera view from very high above and far away, looking down over a ruined dystopian city at dusk, "
    "wide angle surveillance camera perspective with slight barrel distortion and muted desaturated colors, faint scanline grain. "
    "At the bottom the cracked asphalt street level with abandoned cars, scattered debris and small distant crowds of shambling zombies, "
    "in the middle rows of tall broken skyscrapers with dark empty windows, smoke columns rising, "
    "at the top a heavy overcast sky with a sickly orange glow on the horizon. "
    "Stylized hand-painted game key art, dark moody atmosphere, cinematic, high detail"
)

LOGO_STYLE = (
    "Turn the black text in the reference image into a heavy 3D game title logo for a zombie survival action game. "
    "Keep the same characters, spelling and letter order so the word stays clearly readable as the same text; "
    "do not add, remove, translate or swap any character. Reinterpret the letterforms as thick bold blocky strokes made of "
    "scratched rusted steel plates with riveted edges, worn chipped dark red paint, grime and small dents, beveled extruded edges with visible depth, "
    "a slight weathered glow of hazard orange on the top edges. Viewed straight from the front, the letters stand alone on a plain flat white backdrop, "
    "soft even studio lighting, sharp focus, crisp clean silhouette."
)


def post(url, path, body):
    r = urllib.request.Request(url + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t = urllib.request.urlopen(r).read()
    return json.loads(t) if t.strip() else {}


def run(url, wf, out_node):
    pid = post(url, "/prompt", {"prompt": wf})["prompt_id"]
    while True:
        h = json.load(urllib.request.urlopen(f"{url}/history/{pid}"))
        if pid in h and h[pid].get("outputs", {}).get(out_node):
            im = h[pid]["outputs"][out_node]["images"][0]
            break
        if pid in h and h[pid].get("status", {}).get("status_str") == "error":
            raise SystemExit("ComfyUI 오류: " + json.dumps(h[pid]["status"]["messages"][-1], ensure_ascii=False)[:800])
        time.sleep(1)
    q = f"filename={im['filename']}&subfolder={im['subfolder']}&type={im['type']}"
    return Image.open(BytesIO(urllib.request.urlopen(f"{url}/view?{q}").read()))


LOADERS = {
    "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": "krea2_turbo_fp8_scaled.safetensors", "weight_dtype": "default"}},
    "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_fp8_scaled.safetensors", "type": "krea2", "device": "default"}},
    "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
}


def wf_bg(seed, prompt):
    return {**LOADERS,
            "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": prompt}},
            "neg": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": ""}},
            "lat": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 720, "height": 1552, "batch_size": 1}},
            "ks": {"class_type": "KSampler", "inputs": {"model": ["unet", 0], "positive": ["pos", 0], "negative": ["neg", 0], "latent_image": ["lat", 0],
                                                         "seed": seed, "steps": 8, "cfg": 1, "sampler_name": "er_sde", "scheduler": "simple", "denoise": 1}},
            "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["vae", 0]}},
            "save": {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": "survivor_title/bg"}}}


def wf_logo(seed, text, style, boost):
    return {**LOADERS,
            "lora": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["unet", 0], "lora_name": "Krea2\\krea2_identity_edit_v1_2.safetensors", "strength_model": 1}},
            "fit": {"class_type": "TextFitCanvas", "inputs": {"text": text, "font_name": "malgunbd.ttf", "megapixels": 1, "padding": 0.12, "line_spacing": 0,
                                                               "multiple": 16, "max_side": 2048, "min_side": 512}},
            "draw": {"class_type": "CR Draw Text", "inputs": {"image_width": ["fit", 0], "image_height": ["fit", 1], "text": text, "font_name": "malgunbd.ttf",
                                                               "font_size": ["fit", 2], "font_color": "black", "background_color": "white", "align": "center",
                                                               "justify": "center", "margins": 0, "line_spacing": 0, "position_x": 0, "position_y": 0,
                                                               "rotation_angle": 0, "rotation_options": "text center", "font_color_hex": "#000000", "bg_color_hex": "#000000"}},
            "enc": {"class_type": "VAEEncode", "inputs": {"pixels": ["draw", 0], "vae": ["vae", 0]}},
            "lat": {"class_type": "EmptySD3LatentImage", "inputs": {"width": ["fit", 0], "height": ["fit", 1], "batch_size": 1}},
            "patch": {"class_type": "Krea2EditModelPatch", "inputs": {"model": ["lora", 0], "source_latent": ["enc", 0], "vae": ["vae", 0], "source_image": ["draw", 0],
                                                                       "target_latent": ["lat", 0], "ref_boost": boost, "ref_boost_a": 1, "fit_mode": "fit"}},
            "pos": {"class_type": "Krea2EditGroundedEncode", "inputs": {"clip": ["clip", 0], "image": ["draw", 0], "prompt": style, "grounding_px": 768, "system_prompt": ""}},
            "neg": {"class_type": "Krea2EditGroundedEncode", "inputs": {"clip": ["clip", 0], "image": ["draw", 0], "prompt": "", "grounding_px": 768, "system_prompt": ""}},
            "ks": {"class_type": "KSampler", "inputs": {"model": ["patch", 0], "positive": ["pos", 0], "negative": ["neg", 0], "latent_image": ["lat", 0],
                                                         "seed": seed, "steps": 10, "cfg": 1, "sampler_name": "euler", "scheduler": "simple", "denoise": 1}},
            "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["vae", 0]}},
            "raw": {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": "survivor_title/logo_raw"}},
            "rm": {"class_type": "BiRefNetRMBG", "inputs": {"image": ["dec", 0], "model": "BiRefNet-HR", "sensitivity": 1, "mask_blur": 0, "mask_offset": 0,
                                                             "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
            "save": {"class_type": "SaveImage", "inputs": {"images": ["rm", 0], "filename_prefix": "survivor_title/logo"}}}


def record(name, seed, cmd, prompt):
    log = GAME / "docs" / "그림_목록.md"
    t = log.read_text(encoding="utf-8") if log.exists() else "# 그림 목록\n\n> 생성 스크립트가 남기는 기록. 같은 파일은 덮어쓴다.\n"
    block = f"## {name}\n- 생성: {time.strftime('%Y-%m-%d')} · seed `{seed}` · `{cmd}`\n```\n{prompt}\n```\n"
    parts = [x for x in t.split("\n## ") if not x.startswith(name + "\n")]
    log.write_text("\n## ".join(parts).rstrip("\n") + "\n\n" + block, encoding="utf-8")


ap = argparse.ArgumentParser()
ap.add_argument("--what", choices=["bg", "logo"], required=True)
ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--text", default="서바이버")
ap.add_argument("--boost", type=float, default=2.0, help="logo: 글자 모양을 얼마나 따를지 (ref_boost)")
ap.add_argument("--url", default="http://127.0.0.1:8188")
a = ap.parse_args()
seed = a.seed if a.seed is not None else random.randint(0, 2**31)

if a.what == "bg":
    img = run(a.url, wf_bg(seed, BG_PROMPT), "save").convert("RGB")
    dest = GAME / "images" / "title_bg.png"
    img.save(dest, optimize=True)
    record("title_bg", seed, "tools/make_title.py --what bg", BG_PROMPT)
else:
    img = run(a.url, wf_logo(seed, a.text, LOGO_STYLE, a.boost), "save").convert("RGBA")
    img = img.crop(img.split()[3].getbbox())
    if img.width > 1024:
        img = img.resize((1024, round(img.height * 1024 / img.width)), Image.LANCZOS)
    dest = GAME / "images" / "title_logo.png"
    img.save(dest, optimize=True)
    record("title_logo", seed, f"tools/make_title.py --what logo --boost {a.boost} (03_design_font_krea2_identity_edit 짜임)", f"{a.text}\n{LOGO_STYLE}")
print("seed", seed, "saved", dest, img.size)
