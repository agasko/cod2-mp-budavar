#!/usr/bin/python3
"""
Native Call of Duty 2 v1.3 IWi v5 (DXT5/BC3) + Binary Material Compiler
Generates all custom Budapest panorama vistas, architectural surfaces,
authentic 1943 Hungarian street posters, District I enamel street signs,
WWII German Wehrmacht balcony banners, and loadscreen_mp_budavar.
"""

import os
import struct
import glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f"
BUILD_ROOT = "/home/antigravity/cod2_budavar/iwd_staging"
WEB_TEX_DIR = "/home/antigravity/cod2_budavar/web_preview/textures"

FONT_SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
FONT_SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# Surface flags (CoD2 Lump 0 / MaterialInfo — verified against CoD2 1.3 infoParms table)
SURF_DEFAULT  = 0x00000000
SURF_BRICK    = 2  << 20  # 0x00200000
SURF_CARPET   = 3  << 20  # 0x00300000
SURF_CLOTH    = 4  << 20  # 0x00400000
SURF_CONCRETE = 5  << 20  # 0x00500000
SURF_GLASS    = 9  << 20  # 0x00900000
SURF_GRASS    = 10 << 20  # 0x00A00000
SURF_METAL    = 13 << 20  # 0x00D00000
SURF_PAPER    = 15 << 20  # 0x00F00000
SURF_PLASTER  = 16 << 20  # 0x01000000
SURF_ROCK     = 17 << 20  # 0x01100000
SURF_WATER    = 20 << 20  # 0x01400000
SURF_WOOD     = 21 << 20  # 0x01500000
SURF_ASPHALT  = 22 << 20  # 0x01600000
SURF_NOLIGHTMAP = 0x00000000

CONTENTS_SOLID = 0x00000001
CONTENTS_NONCOLLIDING = 0x00000004


def make_seamless(img: Image.Image, blend_ratio: float = 0.14) -> Image.Image:
    """Cross-blends edges smoothly so generated square textures tile without visible seams."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    bw = max(4, int(w * blend_ratio))
    bh = max(4, int(h * blend_ratio))

    # Horizontal wrap blend
    rolled_x = np.roll(arr, w // 2, axis=1)
    wx = np.ones((1, w, 1), dtype=np.float32)
    ramp_x = np.linspace(0.0, 1.0, bw, dtype=np.float32)
    # Blend near left/right borders if needed via mirror-feather
    out = arr.copy()
    for i in range(bw):
        t = 0.5 * (1.0 - i / bw)
        avg = 0.5 * (arr[:, i, :] + arr[:, w - 1 - i, :])
        out[:, i, :] = (1.0 - t) * arr[:, i, :] + t * avg
        out[:, w - 1 - i, :] = (1.0 - t) * arr[:, w - 1 - i, :] + t * avg

    arr2 = out.copy()
    for j in range(bh):
        t = 0.5 * (1.0 - j / bh)
        avg = 0.5 * (arr2[j, :, :] + arr2[h - 1 - j, :, :])
        out[j, :, :] = (1.0 - t) * arr2[j, :, :] + t * avg
        out[h - 1 - j, :, :] = (1.0 - t) * arr2[h - 1 - j, :, :] + t * avg

    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def encode_dxt5_level(img_rgba: Image.Image) -> bytes:
    """Fast vectorized NumPy BC3 / DXT5 compressor producing 16 bytes per 4x4 block."""
    w, h = img_rgba.size
    pad_w = max(4, (w + 3) & ~3)
    pad_h = max(4, (h + 3) & ~3)
    if (pad_w, pad_h) != (w, h):
        img_rgba = img_rgba.resize((pad_w, pad_h), Image.Resampling.BILINEAR)

    arr = np.asarray(img_rgba, dtype=np.uint8)
    bw, bh = pad_w // 4, pad_h // 4
    blocks = arr.reshape(bh, 4, bw, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    n_blocks = blocks.shape[0]

    rgb = blocks[:, :, :3].astype(np.float32)
    alpha = blocks[:, :, 3].astype(np.uint8)

    # --- Alpha block (8 bytes) ---
    a_max = alpha.max(axis=1)
    a_min = alpha.min(axis=1)
    same_a = (a_max == a_min)

    # Ensure a0 > a1 for 8-value mode when not identical
    a0 = np.where(same_a, a_max, a_max).astype(np.uint8)
    a1 = np.where(same_a, np.maximum(0, a_min.astype(np.int16) - 1).astype(np.uint8), a_min).astype(np.uint8)

    # Compute 3-bit indices for 8-level interpolation:
    # code 0=a0, 1=a1, 2=(6a0+1a1)/7, 3=(5a0+2a1)/7, ..., 7=(1a0+6a1)/7
    pal_a = np.zeros((n_blocks, 8), dtype=np.float32)
    pal_a[:, 0] = a0
    pal_a[:, 1] = a1
    for k in range(1, 7):
        pal_a[:, k + 1] = ((7 - k) * a0.astype(np.float32) + k * a1.astype(np.float32)) / 7.0

    diff_a = np.abs(alpha[:, :, None].astype(np.float32) - pal_a[:, None, :])
    idx_a = np.argmin(diff_a, axis=2).astype(np.uint64)
    idx_a[same_a] = 0

    packed_a = np.zeros(n_blocks, dtype=np.uint64)
    for p in range(16):
        packed_a |= (idx_a[:, p] << (3 * p))

    alpha_bytes = np.empty((n_blocks, 8), dtype=np.uint8)
    alpha_bytes[:, 0] = a0
    alpha_bytes[:, 1] = a1
    for b_i in range(6):
        alpha_bytes[:, 2 + b_i] = ((packed_a >> (8 * b_i)) & 0xFF).astype(np.uint8)

    # --- Color BC1 block (8 bytes) ---
    # Inset min/max slightly for cleaner endpoints
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    idx_min = np.argmin(lum, axis=1)
    idx_max = np.argmax(lum, axis=1)
    rows = np.arange(n_blocks)
    c_hi = rgb[rows, idx_max]
    c_lo = rgb[rows, idx_min]

    def to_rgb565(c):
        r5 = np.clip(np.round(c[:, 0] * 31.0 / 255.0), 0, 31).astype(np.uint16)
        g6 = np.clip(np.round(c[:, 1] * 63.0 / 255.0), 0, 63).astype(np.uint16)
        b5 = np.clip(np.round(c[:, 2] * 31.0 / 255.0), 0, 31).astype(np.uint16)
        return (r5 << 11) | (g6 << 5) | b5, np.stack([r5 * 255.0 / 31.0, g6 * 255.0 / 63.0, b5 * 255.0 / 31.0], axis=1)

    c0_565, c0_rgb = to_rgb565(c_hi)
    c1_565, c1_rgb = to_rgb565(c_lo)

    swap = c0_565 < c1_565
    c0_565_f = np.where(swap, c1_565, c0_565)
    c1_565_f = np.where(swap, c0_565, c1_565)
    c0_rgb_f = np.where(swap[:, None], c1_rgb, c0_rgb)
    c1_rgb_f = np.where(swap[:, None], c0_rgb, c1_rgb)

    equal = (c0_565_f == c1_565_f)
    # Ensure 4-color mode (c0 > c1) unless pure black
    bump_up = equal & (c0_565_f < 0xFFFF)
    bump_dn = equal & (c0_565_f == 0xFFFF)
    c0_565_f = np.where(bump_up, c0_565_f + 1, c0_565_f)
    c1_565_f = np.where(bump_dn, c1_565_f - 1, c1_565_f)

    pal_c = np.zeros((n_blocks, 4, 3), dtype=np.float32)
    pal_c[:, 0, :] = c0_rgb_f
    pal_c[:, 1, :] = c1_rgb_f
    pal_c[:, 2, :] = (2.0 * c0_rgb_f + c1_rgb_f) / 3.0
    pal_c[:, 3, :] = (c0_rgb_f + 2.0 * c1_rgb_f) / 3.0

    dists = np.sum((rgb[:, :, None, :] - pal_c[:, None, :, :]) ** 2, axis=3)
    idx_c = np.argmin(dists, axis=2).astype(np.uint32)
    idx_c[equal] = 0

    packed_c = np.zeros(n_blocks, dtype=np.uint32)
    for p in range(16):
        packed_c |= (idx_c[:, p] << (2 * p))

    color_bytes = np.empty((n_blocks, 8), dtype=np.uint8)
    color_bytes[:, 0] = (c0_565_f & 0xFF).astype(np.uint8)
    color_bytes[:, 1] = ((c0_565_f >> 8) & 0xFF).astype(np.uint8)
    color_bytes[:, 2] = (c1_565_f & 0xFF).astype(np.uint8)
    color_bytes[:, 3] = ((c1_565_f >> 8) & 0xFF).astype(np.uint8)
    color_bytes[:, 4] = (packed_c & 0xFF).astype(np.uint8)
    color_bytes[:, 5] = ((packed_c >> 8) & 0xFF).astype(np.uint8)
    color_bytes[:, 6] = ((packed_c >> 16) & 0xFF).astype(np.uint8)
    color_bytes[:, 7] = ((packed_c >> 24) & 0xFF).astype(np.uint8)

    out = np.concatenate([alpha_bytes, color_bytes], axis=1)
    return out.tobytes()


def write_iwi_v5(img: Image.Image, out_path: str, mipmapped: bool = True, clamp: bool = False):
    """Writes an exact CoD2 IWi v5 (DXT5, format=13) binary file and verifies decode via PIL."""
    img_rgba = img.convert("RGBA")
    w, h = img_rgba.size
    assert (w & (w - 1)) == 0 and (h & (h - 1)) == 0, f"Power of 2 required: {w}x{h}"

    if not mipmapped:
        flags = 2 | (1 if clamp else 0)
        payload = encode_dxt5_level(img_rgba)
        total_size = 28 + len(payload)
        mips = [total_size, total_size, total_size, total_size]
        header = struct.pack("<3sBBBHHHIIII", b"IWi", 5, 13, flags, w, h, 1, *mips)
        data = header + payload
    else:
        flags = 1 if clamp else 0
        # Generate mip levels from largest (level 0) down to 1x1
        levels = []
        cw, ch = w, h
        cur = img_rgba
        while True:
            levels.append((cw, ch, encode_dxt5_level(cur)))
            if cw == 1 and ch == 1:
                break
            cw = max(1, cw // 2)
            ch = max(1, ch // 2)
            cur = img_rgba.resize((cw, ch), Image.Resampling.LANCZOS)

        # Stored on disk from SMALLEST to LARGEST
        rev_levels = list(reversed(levels))
        offset = 28
        end_offsets_by_level = {}
        chunks = []
        for idx_rev, (mw, mh, chunk) in enumerate(rev_levels):
            orig_level = len(levels) - 1 - idx_rev
            offset += len(chunk)
            end_offsets_by_level[orig_level] = offset
            chunks.append(chunk)

        # mip[0] = end of level 0 (total file size), mip[1] = end of level 1 (= start of level 0), etc.
        m0 = end_offsets_by_level[0]
        m1 = end_offsets_by_level.get(1, m0)
        m2 = end_offsets_by_level.get(2, m1)
        m3 = end_offsets_by_level.get(3, m2)
        header = struct.pack("<3sBBBHHHIIII", b"IWi", 5, 13, flags, w, h, 1, m0, m1, m2, m3)
        data = header + b"".join(chunks)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(data)

    # Verify decode of top level using Pillow's built-in BC3 decoder
    top_len = max(4, w) * max(4, h)
    top_slice = data[-top_len:]
    dec = Image.frombytes("RGBA", (w, h), top_slice, "bcn", (3,))
    assert dec.size == (w, h)
    return len(data)


def write_cod2_material(
    out_dir: str,
    mat_name: str,
    image_name: str,
    kind: str = "world_opaque",
    surface_flags: int = SURF_ROCK,
    contents: int = CONTENTS_SOLID,
    tex_scale: tuple[int, int] = (512, 512),
    clamp: bool = False,
    cull_none: bool = False,
):
    """
    Writes an exact CoD2 1.3 binary material file matching converter.exe output:
    - 'world_opaque': phong_replace (verified against mtl_zpam_birthday_poster)
    - 'world_blend':  phong_blend   (verified against a_training_target)
    - '2d':           2d            (verified against radar_mp_burgundy)
    - samplerState:   0x30 (clamp U|V, default filter) when clamp=True else 0x00
    """
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, mat_name)
    sampler_state = 0x30 if clamp else 0x00

    if kind == "2d":
        techset = b"2d\x00"
        m_name_b = mat_name.encode("ascii") + b"\x00"
        img_b = image_name.encode("ascii") + b"\x00"
        cmap_b = b"colorMap\x00"

        tex_ofs = 68
        tech_ofs = tex_ofs + 12  # 80
        name_ofs = tech_ofs + len(techset)
        img_ofs = name_ofs + len(m_name_b)
        cmap_ofs = img_ofs + len(img_b)

        hdr = struct.pack(
            "<ii hh bbbb i bb h i hh iii II hh iii",
            name_ofs, img_ofs,
            0, 0,
            0, 27, 1, 1,
            0,
            0, 0,
            32,
            0,
            tex_scale[0], tex_scale[1],
            0, surface_flags, contents,
            672303461, 4,
            1, 0,
            tech_ofs, tex_ofs, tech_ofs,
        )
        tex_def = struct.pack("<iBBBBi", cmap_ofs, sampler_state, 0, 0, 0, img_ofs)
        blob = hdr + tex_def + techset + m_name_b + img_b + cmap_b
    else:
        is_blend = (kind == "world_blend")
        techset = b"phong_blend\x00" if is_blend else b"phong_replace\x00"
        m_name_b = mat_name.encode("ascii") + b"\x00"
        img_b = image_name.encode("ascii") + b"\x00"
        cmap_b = b"colorMap\x00"
        nmap_b = b"normalMap\x00"
        ident_b = b"$identitynormalmap\x00"

        tex_ofs = 68
        tech_ofs = tex_ofs + 24  # 92 (2 * 12 bytes)
        name_ofs = tech_ofs + len(techset)
        img_ofs = name_ofs + len(m_name_b)
        cmap_ofs = img_ofs + len(img_b)
        nmap_ofs = cmap_ofs + len(cmap_b)
        ident_ofs = nmap_ofs + len(nmap_b)

        sort_key = 28 if is_blend else 3
        state0, state1 = (672303461, 4) if is_blend else (672303122, 5)
        if cull_none:
            # mtlCullFace mask 0xC000: 0x4000 = None (two-sided hanging cloth banners), 0x8000 = Back
            state0 = (state0 & ~0xC000) | 0x4000
        tool_flags = 32 if is_blend else 16

        hdr = struct.pack(
            "<ii hh bbbb i bb h i hh iii II hh iii",
            name_ofs, img_ofs,
            0, 0,
            3, sort_key, 1, 1,
            0,
            0, 8,
            tool_flags,
            0,
            tex_scale[0], tex_scale[1],
            0, surface_flags, contents,
            state0, state1,
            2, 0,
            tech_ofs, tex_ofs, tech_ofs,
        )
        tex_def0 = struct.pack("<iBBBBi", cmap_ofs, sampler_state, 2, 0, 0, img_ofs)
        tex_def1 = struct.pack("<iBBBBi", nmap_ofs, 0x00, 3, 0, 0, ident_ofs)
        blob = hdr + tex_def0 + tex_def1 + techset + m_name_b + img_b + cmap_b + nmap_b + ident_b

    with open(out_path, "wb") as f:
        f.write(blob)
    return len(blob)


def add_paper_weathering(img: Image.Image, seed: int = 42) -> Image.Image:
    """Adds subtle 1943 paper grain, edge wear, and aged patina to posters."""
    rng = np.random.default_rng(seed)
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    noise = rng.normal(0.0, 7.5, (h // 2, w // 2, 1)).astype(np.float32)
    noise_img = np.repeat(np.repeat(noise, 2, axis=0), 2, axis=1)
    # Vignette / edge grime
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / 28.0
    vignette = np.clip(edge, 0.58, 1.0)[:, :, None]
    out = (arr + noise_img) * vignette
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def make_poster_legoltalom() -> Image.Image:
    """1943 Hungarian Civil Defense Poster: Légoltalmi Hirdetmény - Elsötétítés & Várbarlang Óvóhely."""
    img = Image.new("RGB", (512, 512), (226, 214, 184))
    d = ImageDraw.Draw(img)
    # Outer wall plaster border + red/black official 1943 frame
    d.rectangle([0, 0, 511, 511], fill=(196, 174, 134))
    d.rectangle([18, 18, 493, 493], fill=(232, 220, 190), outline=(35, 32, 30), width=6)
    d.rectangle([30, 30, 481, 108], fill=(168, 34, 28))

    # Searchlight graphic in center
    d.rectangle([42, 120, 470, 258], fill=(28, 38, 56))
    d.polygon([(70, 258), (210, 120), (265, 120), (110, 258)], fill=(242, 232, 178))
    d.polygon([(440, 258), (205, 120), (260, 120), (395, 258)], fill=(235, 224, 165))
    # Silhouette of Buda Castle & Bastion at bottom of graphic
    d.polygon([(42, 258), (42, 218), (95, 218), (115, 186), (135, 218), (220, 218), (255, 192), (290, 218), (470, 218), (470, 258)], fill=(18, 20, 24))

    f_hdr = ImageFont.truetype(FONT_SANS_B, 31)
    f_sub = ImageFont.truetype(FONT_SANS_B, 24)
    f_bdy = ImageFont.truetype(FONT_SERIF_B, 19)
    f_sm  = ImageFont.truetype(FONT_SERIF, 16)

    d.text((256, 52), "LÉGOLTALMI HIRDETMÉNY", font=f_hdr, fill=(248, 242, 225), anchor="mm")
    d.text((256, 88), "BUDAPEST SZÉKESFŐVÁROS · 1943", font=f_sm, fill=(248, 230, 190), anchor="mm")

    d.text((256, 288), "VIGYÁZAT! ELSÖTÉTÍTÉS!", font=f_sub, fill=(168, 30, 24), anchor="mm")
    d.line([(48, 312), (464, 312)], fill=(35, 32, 30), width=3)

    d.text((256, 340), "Esti szürkülettől minden ablakot", font=f_bdy, fill=(28, 26, 24), anchor="mm")
    d.text((256, 366), "fénymentesen le kell függönyözni!", font=f_bdy, fill=(28, 26, 24), anchor="mm")
    d.rectangle([48, 392, 464, 444], fill=(35, 32, 30))
    d.text((256, 408), "LÉGIRIADÓ ESETÉN ÓVÓHELY:", font=f_sm, fill=(238, 205, 110), anchor="mm")
    d.text((272, 429), "BUDAVÁRI KAZAMATA LEJÁRÓ", font=f_bdy, fill=(255, 255, 255), anchor="mm")
    d.polygon([(76, 424), (94, 424), (94, 419), (106, 429), (94, 439), (94, 434), (76, 434)], fill=(238, 205, 110))
    d.text((256, 468), "I. ker. Elöljáróság · M. Kir. Állami Nyomda, 1943.", font=f_sm, fill=(60, 54, 48), anchor="mm")

    return add_paper_weathering(img, seed=101)


def make_poster_tungsram() -> Image.Image:
    """1943 Hungarian Modernist Commercial Poster: TUNGSRAM Rádiócső és Krypton Izzó (Újpest, 1943)."""
    img = Image.new("RGB", (512, 512), (26, 46, 88))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 511, 511], fill=(192, 172, 136))
    d.rectangle([18, 18, 493, 493], fill=(22, 44, 86), outline=(232, 182, 58), width=6)

    # Warm glowing radial sun/bulb rings
    for r, col in [(145, (36, 68, 124)), (110, (58, 98, 158)), (76, (218, 158, 44)), (48, (248, 218, 112))]:
        d.ellipse([256 - r, 232 - r, 256 + r, 232 + r], fill=col)

    # Stylized radio tube / bulb silhouette
    d.rounded_rectangle([226, 178, 286, 268], radius=24, outline=(28, 34, 52), width=5, fill=(255, 238, 168))
    d.rectangle([238, 268, 274, 298], fill=(80, 82, 88), outline=(28, 34, 52), width=3)
    d.line([(244, 248), (256, 202), (268, 248)], fill=(214, 92, 24), width=4)

    f_big = ImageFont.truetype(FONT_SANS_B, 52)
    f_med = ImageFont.truetype(FONT_SANS_B, 23)
    f_sm  = ImageFont.truetype(FONT_SANS, 16)

    d.text((256, 68), "TUNGSRAM", font=f_big, fill=(248, 204, 72), anchor="mm")
    d.text((256, 112), "KRYPTON IZZÓ ÉS RÁDIÓCSŐ", font=f_med, fill=(242, 244, 248), anchor="mm")

    d.rectangle([38, 366, 474, 430], fill=(184, 52, 34))
    d.text((256, 386), "VILÁGHÍRŰ MAGYAR MINŐSÉG", font=f_med, fill=(255, 246, 224), anchor="mm")
    d.text((256, 414), "Világosság és tiszta vétel minden otthonban!", font=f_sm, fill=(252, 228, 184), anchor="mm")
    d.text((256, 462), "Egyesült Izzólámpa és Villamossági Rt. · Újpest, 1943", font=f_sm, fill=(216, 224, 238), anchor="mm")

    return add_paper_weathering(img, seed=202)


def make_poster_stuhmer_operahaz() -> Image.Image:
    """Dual 1943 Hungarian Poster Sheet: Stühmer Csokoládé + M. Kir. Operaház Bánk Bán (1943)."""
    img = Image.new("RGB", (512, 512), (188, 168, 134))
    d = ImageDraw.Draw(img)

    # Left poster: STÜHMER CSOKOLÁDÉ 1943
    d.rectangle([14, 20, 248, 492], fill=(98, 28, 26), outline=(228, 194, 118), width=5)
    d.rectangle([26, 34, 236, 478], outline=(212, 174, 96), width=2)
    f_t1 = ImageFont.truetype(FONT_SERIF_B, 30)
    f_t2 = ImageFont.truetype(FONT_SANS_B, 18)
    f_s  = ImageFont.truetype(FONT_SERIF, 14)

    d.text((131, 74), "STÜHMER", font=f_t1, fill=(246, 216, 136), anchor="mm")
    d.text((131, 110), "CSOKOLÁDÉ", font=f_t2, fill=(248, 238, 218), anchor="mm")
    d.text((131, 134), "ÉS KAKAÓ", font=f_t2, fill=(248, 238, 218), anchor="mm")
    # Art-deco gold cocoa cup / crown emblem
    d.polygon([(86, 250), (176, 250), (160, 312), (102, 312)], fill=(226, 184, 88), outline=(255, 238, 190), width=2)
    d.arc([158, 262, 192, 298], 270, 90, fill=(226, 184, 88), width=4)
    d.ellipse([78, 312, 184, 326], fill=(210, 166, 74))
    d.text((131, 372), "Alapítva: 1868", font=f_s, fill=(242, 218, 168), anchor="mm")
    d.text((131, 398), "BUDAPEST", font=f_t2, fill=(246, 216, 136), anchor="mm")
    d.text((131, 424), "Szentkirályi u. 8.", font=f_s, fill=(232, 214, 188), anchor="mm")
    d.text((131, 454), "· 1943 ·", font=f_t2, fill=(246, 216, 136), anchor="mm")

    # Right poster: M. KIR. OPERAHÁZ 1943
    d.rectangle([264, 20, 498, 492], fill=(238, 228, 198), outline=(44, 38, 32), width=5)
    d.rectangle([276, 32, 486, 96], fill=(38, 56, 48))
    d.text((381, 54), "M. KIR. OPERAHÁZ", font=f_t2, fill=(244, 224, 158), anchor="mm")
    d.text((381, 78), "1943. ŐSZI ÉVAD", font=f_s, fill=(226, 220, 202), anchor="mm")

    d.text((381, 136), "ERKEL FERENC", font=f_t2, fill=(142, 34, 28), anchor="mm")
    d.text((381, 174), "BÁNK BÁN", font=f_t1, fill=(28, 24, 22), anchor="mm")
    d.line([(294, 198), (468, 198)], fill=(142, 34, 28), width=3)
    d.text((381, 224), "Háromfelvonásos", font=f_s, fill=(42, 38, 34), anchor="mm")
    d.text((381, 244), "nemzeti opera", font=f_s, fill=(42, 38, 34), anchor="mm")

    # Lyre emblem
    d.arc([346, 268, 416, 352], 0, 180, fill=(158, 118, 42), width=5)
    for lx in (368, 381, 394):
        d.line([(lx, 278), (lx, 348)], fill=(158, 118, 42), width=2)
    d.rectangle([342, 348, 420, 360], fill=(44, 38, 32))

    d.text((381, 392), "Kezdete este 7 órakor", font=f_t2, fill=(28, 24, 22), anchor="mm")
    d.text((381, 422), "Jegyek a nappali", font=f_s, fill=(60, 54, 48), anchor="mm")
    d.text((381, 442), "pénztárnál válthatók", font=f_s, fill=(60, 54, 48), anchor="mm")
    d.text((381, 468), "Budapest, Andrássy út · 1943", font=f_s, fill=(90, 78, 66), anchor="mm")

    return add_paper_weathering(img, seed=303)


def make_enamel_street_signs() -> Image.Image:
    """Authentic vintage Budapest District I white-and-red enamel street signs."""
    img = Image.new("RGB", (512, 512), (62, 60, 56))
    d = ImageDraw.Draw(img)
    f_rom = ImageFont.truetype(FONT_SERIF_B, 34)
    f_str = ImageFont.truetype(FONT_SANS_B, 34)
    f_sub = ImageFont.truetype(FONT_SANS_B, 22)

    signs = [
        (16,  160, "I.", "SZENTHÁROMSÁG TÉR"),
        (184, 328, "I.", "TÁRNOK UTCA"),
        (352, 496, "I.", "HUNYADI UDVAR"),
    ]
    for y0, y1, dist_num, name in signs:
        d.rounded_rectangle([18, y0, 494, y1], radius=14, fill=(244, 242, 236), outline=(28, 28, 30), width=4)
        d.rounded_rectangle([28, y0 + 10, 484, y1 - 10], radius=10, outline=(178, 32, 28), width=4)
        # Screw holes with slight rust
        for sx, sy in [(38, y0 + 20), (474, y0 + 20), (38, y1 - 20), (474, y1 - 20)]:
            d.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(48, 42, 38), outline=(138, 86, 52), width=2)
        ym = (y0 + y1) // 2
        d.text((72, ym), dist_num, font=f_rom, fill=(178, 32, 28), anchor="mm")
        d.line([(106, y0 + 22), (106, y1 - 22)], fill=(178, 32, 28), width=3)
        f_use = f_sub if len(name) > 15 else f_str
        d.text((294, ym), name, font=f_use, fill=(22, 24, 28), anchor="mm")

    return add_paper_weathering(img, seed=404)


def make_axis_balcony_banner() -> Image.Image:
    """
    WWII German Axis Balcony Banner (256x512) in authentic Call of Duty 2 style:
    weathered crimson woven cloth with vertical drapery folds, white disc, and Wehrmacht Balkenkreuz / Iron Cross.
    """
    w, h = 256, 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Vertical fabric folds + weave texture
    folds = 0.86 + 0.14 * np.sin(xx * 2.0 * np.pi / 64.0 + 0.3 * np.sin(yy / 70.0))
    weave = 0.97 + 0.03 * (((xx.astype(int) + yy.astype(int)) % 2) * 2 - 1)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = 172.0
    base[:, :, 1] = 24.0
    base[:, :, 2] = 24.0
    img_arr = np.clip(base * (folds * weave)[:, :, None], 0, 255).astype(np.uint8)
    img = Image.fromarray(img_arr, "RGB")
    d = ImageDraw.Draw(img)

    # Top brass rod pocket + gold fringe trim at bottom
    d.rectangle([0, 0, w - 1, 18], fill=(54, 44, 34))
    d.rectangle([10, 18, w - 11, h - 22], outline=(28, 22, 22), width=3)
    d.rectangle([0, h - 18, w - 1, h - 1], fill=(178, 142, 58))

    # Central white disc
    cx, cy, r = w // 2, h // 2, 86
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(238, 234, 226), outline=(24, 22, 22), width=4)

    # Crisp CoD2 Wehrmacht Balkenkreuz (Iron Cross) inside disc
    arm_len = 62
    arm_w = 24
    # Outer white/black fimbriation
    d.rectangle([cx - arm_w - 6, cy - arm_len, cx + arm_w + 6, cy + arm_len], fill=(24, 24, 26))
    d.rectangle([cx - arm_len, cy - arm_w - 6, cx + arm_len, cy + arm_w + 6], fill=(24, 24, 26))
    d.rectangle([cx - arm_w - 2, cy - arm_len, cx + arm_w + 2, cy + arm_len], fill=(238, 234, 226))
    d.rectangle([cx - arm_len, cy - arm_w - 2, cx + arm_len, cy + arm_w + 2], fill=(238, 234, 226))
    d.rectangle([cx - arm_w + 5, cy - arm_len, cx + arm_w - 5, cy + arm_len], fill=(20, 20, 22))
    d.rectangle([cx - arm_len, cy - arm_w + 5, cx + arm_len, cy + arm_w - 5], fill=(20, 20, 22))

    # Re-apply soft cloth fold multiply over the emblem so it looks printed on real draped fabric
    final_arr = np.asarray(img, dtype=np.float32) * (0.90 + 0.10 * folds[:, :, None])
    return Image.fromarray(np.clip(final_arr, 0, 255).astype(np.uint8), "RGB")


def find_artifact_img(prefix: str) -> str:
    matches = sorted(glob.glob(os.path.join(ARTIFACT_DIR, f"{prefix}*.jpg")))
    if not matches:
        raise FileNotFoundError(f"Missing generated source image for prefix: {prefix}")
    return matches[-1]


def main():
    img_out = os.path.join(BUILD_ROOT, "images")
    mat_out = os.path.join(BUILD_ROOT, "materials")
    os.makedirs(img_out, exist_ok=True)
    os.makedirs(mat_out, exist_ok=True)
    os.makedirs(WEB_TEX_DIR, exist_ok=True)

    manifest = []

    def build_entry(mat_name, pil_img, size, mipmapped, clamp, mat_kind, surf_flag, contents, tex_scale, cull_none=False):
        resized = pil_img.convert("RGB").resize(size, Image.Resampling.LANCZOS)
        if mipmapped and not clamp and size[0] == size[1]:
            resized = make_seamless(resized)
        iwi_path = os.path.join(img_out, f"{mat_name}.iwi")
        iwi_bytes = write_iwi_v5(resized, iwi_path, mipmapped=mipmapped, clamp=clamp)
        mat_bytes = write_cod2_material(
            mat_out, mat_name, mat_name,
            kind=mat_kind, surface_flags=surf_flag, contents=contents, tex_scale=tex_scale,
            clamp=clamp, cull_none=cull_none,
        )
        # Also save web preview JPEG
        web_size = (min(size[0], 512), min(size[1], 512))
        resized.resize(web_size, Image.Resampling.LANCZOS).save(
            os.path.join(WEB_TEX_DIR, f"{mat_name}.jpg"), quality=86
        )
        manifest.append((mat_name, size, iwi_bytes, mat_bytes))
        print(f"[OK] {mat_name:28s} {size[0]}x{size[1]} clamp={int(clamp)} cull_none={int(cull_none)} -> IWi={iwi_bytes//1024:4d} KB, Mat={mat_bytes:3d} B")

    # 1. Four Sunny 1943 Budapest Panorama Vistas (1024x512, clamped)
    vistas = [
        ("budavar_vista_east",  "vista_east_clean_pest"),
        ("budavar_vista_north", "vista_north_margit_sunny"),
        ("budavar_vista_south", "vista_south_clean_gellert"),
        ("budavar_vista_west",  "vista_west_budahills_sunny"),
    ]
    for mname, prefix in vistas:
        src = Image.open(find_artifact_img(prefix))
        build_entry(mname, src, (1024, 512), False, True, "world_opaque", SURF_DEFAULT, CONTENTS_SOLID, (1024, 512))

    # 2. Six Seamless Photorealistic Budapest Architectural Textures (512x512, mipmapped)
    arch_tex = [
        ("budavar_soskut_stone",     "tex_soskut_limestone",  SURF_ROCK,    (256, 256)),
        ("budavar_zsolnay_tiles",    "tex_zsolnay_roof_tiles",SURF_BRICK,   (192, 192)),
        ("budavar_matyas_fresco",    "tex_matyas_fresco",     SURF_PLASTER, (192, 192)),
        ("budavar_st_stephen_panel", "tex_st_stephen_walnut", SURF_WOOD,    (192, 192)),
        ("budavar_palota_ashlar",    "tex_palota_ashlar",     SURF_ROCK,    (256, 256)),
        ("budavar_buda_cobble",      "tex_buda_cobblestone",  SURF_ASPHALT, (192, 192)),
    ]
    for mname, prefix, sflag, tscale in arch_tex:
        src = Image.open(find_artifact_img(prefix))
        build_entry(mname, src, (512, 512), True, False, "world_opaque", sflag, CONTENTS_SOLID, tscale)

    # 3. Authentic 1943 Hungarian Street Posters & District I Enamel Street Signs
    build_entry("budavar_poster_legoltalom", make_poster_legoltalom(),       (512, 512), True, True, "world_opaque", SURF_PAPER, CONTENTS_SOLID, (64, 64))
    build_entry("budavar_poster_tungsram",   make_poster_tungsram(),         (512, 512), True, True, "world_opaque", SURF_PAPER, CONTENTS_SOLID, (64, 64))
    build_entry("budavar_poster_stuhmer",    make_poster_stuhmer_operahaz(), (512, 512), True, True, "world_opaque", SURF_PAPER, CONTENTS_SOLID, (96, 64))
    build_entry("budavar_sign_utcatabla",    make_enamel_street_signs(),     (512, 512), True, True, "world_opaque", SURF_METAL, CONTENTS_SOLID, (64, 64))

    # 4. WWII German Axis Balcony Banner (two-sided cull_none cloth, clamped)
    build_entry("budavar_banner_axis",       make_axis_balcony_banner(),     (256, 512), True, True, "world_opaque", SURF_CLOTH, CONTENTS_SOLID, (64, 128), cull_none=True)

    # 5. Custom Map Loading Screen (1024x1024, 2d material, clamped)
    load_src = Image.open(find_artifact_img("budavar_recon_loadscreen"))
    build_entry("loadscreen_mp_budavar",     load_src,                       (1024, 1024), False, True, "2d", SURF_DEFAULT, CONTENTS_SOLID, (1024, 1024))

    print(f"\nSuccessfully compiled {len(manifest)} custom CoD2 1.3 IWi v5 + binary material assets!")


if __name__ == "__main__":
    main()
