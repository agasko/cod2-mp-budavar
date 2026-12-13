#!/usr/bin/python3
"""
Packs web_preview/mp_budavar_scene.json into compact gzipped base64 SCENE_META_GZ and SCENE_BIN_GZ,
packages all web_preview/textures/budavar_*.jpg into WebP base64 data URIs (CUSTOM_TEX_URIS),
and updates budavar_3d_preview.html cleanly.
"""

import io
import os
import re
import glob
import json
import gzip
import base64
import numpy as np
from PIL import Image

SCENE_JSON   = "/home/antigravity/cod2_budavar/web_preview/mp_budavar_scene.json"
WEB_TEX_DIR  = "/home/antigravity/cod2_budavar/web_preview/textures"
PREVIEW_HTML = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_3d_preview.html"


def build_custom_tex_uris() -> dict[str, str]:
    uris = {}
    for p in sorted(glob.glob(os.path.join(WEB_TEX_DIR, "budavar_*.jpg"))):
        mat_name = os.path.splitext(os.path.basename(p))[0]
        png_p = os.path.join(WEB_TEX_DIR, f"{mat_name}.png")
        if "vista" in mat_name and os.path.exists(png_p):
            img = Image.open(png_p).convert("RGBA")
            target_sz, q = (512, 256), 84
        elif mat_name == "budavar_godray_beam" and os.path.exists(png_p):
            img = Image.open(png_p).convert("RGBA")
            target_sz, q = (256, 256), 86
        elif "vista" in mat_name:
            img = Image.open(p).convert("RGB")
            target_sz, q = (512, 256), 82
        elif "banner" in mat_name:
            img = Image.open(p).convert("RGB")
            target_sz, q = (128, 256), 82
        elif mat_name == "budavar_danube_water":
            img = Image.open(p).convert("RGB")
            target_sz, q = (512, 512), 84
        elif mat_name.startswith("budavar_church_") or mat_name in (
            "budavar_zsolnay_eosin",
            "budavar_foliage_ivy",
            "budavar_geranium_box",
            "budavar_shelter_sign",
            "budavar_ruszwurm_sign",
            "budavar_litfas_poster",
            "budavar_tower_clock",
            "budavar_arany_sas_sign",
            "budavar_posta_sign",
        ):
            img = Image.open(p).convert("RGB")
            target_sz, q = (256, 256), 84
        elif "poster" in mat_name or "sign" in mat_name:
            img = Image.open(p).convert("RGB")
            target_sz, q = (256, 256), 82
        else:
            img = Image.open(p).convert("RGB")
            target_sz, q = (128, 128), 78
        buf = io.BytesIO()
        img.resize(target_sz, Image.Resampling.LANCZOS).save(buf, format="WEBP", quality=q)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        uris[mat_name] = f"data:image/webp;base64,{b64}"
    return uris


def sync_preview():
    scene = json.load(open(SCENE_JSON, "r", encoding="utf-8"))
    bin_chunks = bytearray()
    meta_m = []

    def align4():
        rem = len(bin_chunks) % 4
        if rem:
            bin_chunks.extend(b"\x00" * (4 - rem))

    for mesh in scene["meshes"]:
        mat = mesh["material"]
        if "sky" in mat or mat in ("caulk", "trigger") or mat.startswith("clip"):
            continue
        unlit = 1 if mesh.get("unlit") else 0
        pos = np.array(mesh["pos"], dtype=np.float32)
        uv  = np.array(mesh["uv"],  dtype=np.float32)
        nrm = np.array(mesh["nrm"], dtype=np.float32)
        col = np.array(mesh["col"], dtype=np.float32)
        idx = np.array(mesh["idx"], dtype=np.uint16)

        nverts = len(pos) // 3
        nidx = len(idx)
        if nverts == 0 or nidx == 0:
            continue
        assert nverts <= 65535, f"WebGL1 Uint16 overflow in mesh '{mat}': {nverts} verts > 65535"

        p16 = np.clip(np.round(pos * 4.0), -32767, 32767).astype("<i2").tobytes()
        u16 = np.clip(np.round(uv * 256.0), -32767, 32767).astype("<i2").tobytes()
        i16 = idx.astype("<u2").tobytes()
        n8  = np.clip(np.round(nrm * 127.0), -127, 127).astype("i1").tobytes()
        c8  = np.clip(np.round(col * 255.0), 0, 255).astype("u1").tobytes()

        align4(); off_pos = len(bin_chunks); bin_chunks.extend(p16)
        align4(); off_uv  = len(bin_chunks); bin_chunks.extend(u16)
        align4(); off_idx = len(bin_chunks); bin_chunks.extend(i16)
        align4(); off_nrm = len(bin_chunks); bin_chunks.extend(n8)
        align4(); off_col = len(bin_chunks); bin_chunks.extend(c8)

        meta_m.append([mat, unlit, nverts, nidx, off_pos, off_uv, off_idx, off_nrm, off_col])

    meta_e = [
        {"c": "trigger_use_touch", "m": "", "t": "bombzone",    "l": "A", "o": [344.0,  888.0,   64.0], "a": 0.0},
        {"c": "trigger_use_touch", "m": "", "t": "bombzone",    "l": "B", "o": [392.0, -888.0,    0.0], "a": 0.0},
        {"c": "trigger_multiple",  "m": "", "t": "allied_flag", "l": "",  "o": [240.0, 1152.0,   64.0], "a": 270.0},
        {"c": "trigger_multiple",  "m": "", "t": "axis_flag",   "l": "",  "o": [192.0,-1184.0,    0.0], "a": 90.0},
        {"c": "script_model",      "m": "", "t": "hqradio",     "l": "0", "o": [240.0,  720.0,   64.0], "a": 0.0},
        {"c": "script_model",      "m": "", "t": "hqradio",     "l": "1", "o": [816.0,   32.0,   40.0], "a": 180.0},
        {"c": "script_model",      "m": "", "t": "hqradio",     "l": "2", "o": [ 32.0,  -80.0,    2.0], "a": 90.0},
        {"c": "script_model",      "m": "", "t": "hqradio",     "l": "3", "o": [-624.0,   0.0, -128.0], "a": 0.0},
        {"c": "script_model",      "m": "", "t": "hqradio",     "l": "4", "o": [224.0, -960.0,    0.0], "a": 180.0},
    ]
    for ent in scene.get("entities", []):
        cn = ent.get("classname", "")
        if cn in ("misc_model", "script_model"):
            org = [round(float(x), 1) for x in ent.get("origin", "0 0 0").split()]
            ang = ent.get("angles", "0 0 0").split()
            yaw = round(float(ang[1]), 1) if len(ang) >= 2 else 0.0
            mdl = ent.get("model", "").removeprefix("xmodel/")
            meta_e.append({
                "c": cn,
                "m": mdl,
                "t": ent.get("targetname", ""),
                "l": ent.get("script_label", ""),
                "o": org,
                "a": yaw,
            })

    meta_bytes = json.dumps({"m": meta_m, "e": meta_e}, separators=(",", ":")).encode("utf-8")
    meta_gz_b64 = base64.b64encode(gzip.compress(meta_bytes, compresslevel=9)).decode("ascii")
    bin_gz_b64  = base64.b64encode(gzip.compress(bytes(bin_chunks), compresslevel=9)).decode("ascii")
    tex_uris = build_custom_tex_uris()
    tex_json = json.dumps(tex_uris, separators=(",", ":"), sort_keys=True)

    html = open(PREVIEW_HTML, "r", encoding="utf-8").read()
    html = re.sub(r'const SCENE_META_GZ = "[^"]+";', f'const SCENE_META_GZ = "{meta_gz_b64}";', html, count=1)
    html = re.sub(r'const SCENE_BIN_GZ = "[^"]+";',  f'const SCENE_BIN_GZ = "{bin_gz_b64}";',  html, count=1)
    html = re.sub(r'const CUSTOM_TEX_URIS = \{.*?\};', f'const CUSTOM_TEX_URIS = {tex_json};',  html, count=1)
    with open(PREVIEW_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    st = scene["stats"]
    print(f"[WEBGL SYNCED] vertices={st['vertices']}, triangles={st['triangles']}, textures={len(tex_uris)}, html_size={len(html)//1024} KB")


if __name__ == "__main__":
    sync_preview()
