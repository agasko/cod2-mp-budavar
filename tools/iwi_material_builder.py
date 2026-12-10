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


def _periodic_fbm(h: int, w: int, seed: int = 1, octaves: tuple[int, ...] = (4, 8, 16, 32, 64), weights: tuple[float, ...] = (0.42, 0.28, 0.16, 0.09, 0.05)) -> np.ndarray:
    """Fast seamless periodic multi-octave noise in [0, 1] for height/color variation."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for freq, wt in zip(octaves, weights):
        gw = max(2, min(w, freq))
        gh = max(2, min(h, max(2, int(round(freq * h / w)))))
        grid = rng.uniform(0.0, 1.0, (gh, gw)).astype(np.float32)
        fx = (xx / w) * gw
        fy = (yy / h) * gh
        ix0 = np.floor(fx).astype(np.int32) % gw
        iy0 = np.floor(fy).astype(np.int32) % gh
        ix1 = (ix0 + 1) % gw
        iy1 = (iy0 + 1) % gh
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        c00 = grid[iy0, ix0]
        c10 = grid[iy0, ix1]
        c01 = grid[iy1, ix0]
        c11 = grid[iy1, ix1]
        val = (c00 * (1.0 - tx) + c10 * tx) * (1.0 - ty) + (c01 * (1.0 - tx) + c11 * tx) * ty
        acc += wt * val
    acc /= max(1e-6, sum(weights[:len(octaves)]))
    return np.clip(acc, 0.0, 1.0)


def bake_relief(rgb: np.ndarray, height: np.ndarray, strength: float = 0.30, ao: np.ndarray | None = None) -> Image.Image:
    """Bakes crisp 3D Sobel/central-difference directional sunlight relief + AO onto seamless textures."""
    h_f = height.astype(np.float32)
    gx = 0.5 * (np.roll(h_f, -1, axis=1) - np.roll(h_f, 1, axis=1))
    gy = 0.5 * (np.roll(h_f, -1, axis=0) - np.roll(h_f, 1, axis=0))
    nx = -gx * 2.2
    ny = -gy * 2.2
    nz = np.ones_like(h_f)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_l
    ny *= inv_l
    nz *= inv_l
    # Upper-left sunlight L = normalize([-0.42, -0.48, 0.77])
    lx, ly, lz = -0.42, -0.48, 0.77
    l_norm = (lx * lx + ly * ly + lz * lz) ** 0.5
    lx, ly, lz = lx / l_norm, ly / l_norm, lz / l_norm
    ndotl = nx * lx + ny * ly + nz * lz
    shade = 1.0 + strength * (ndotl - lz)
    if ao is not None:
        shade = shade * ao.astype(np.float32)
    out = rgb.astype(np.float32) * shade[:, :, None]
    return Image.fromarray(np.clip(out, 0.0, 255.0).astype(np.uint8), "RGB")


def make_seamless(img: Image.Image, blend_ratio: float = 0.14) -> Image.Image:
    """Cross-blends edges smoothly so generated square or rectangular textures tile without visible seams."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    bw = max(4, int(w * blend_ratio))
    bh = max(4, int(h * blend_ratio))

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


# =============================================================================
# SEAMLESS SKY-FADED 360° BUDAPEST HORIZON VISTA RING GENERATOR
# =============================================================================
def build_seamless_horizon_vistas() -> dict[str, Image.Image]:
    """
    Loads East, South, West, North vistas in clockwise compass rotation,
    cross-blends touching 96px left/right edges cyclically around the full 360° ring,
    applies subtle aerial haze, and smoothly dissolves the top 28% into sunny sky_toujane blue.
    """
    order = [
        ("budavar_vista_east",  "vista_east_clean_pest"),
        ("budavar_vista_south", "vista_south_clean_gellert"),
        ("budavar_vista_west",  "vista_west_budahills_sunny"),
        ("budavar_vista_north", "vista_north_margit_sunny"),
    ]
    W, H = 1024, 512
    arrs = [
        np.asarray(Image.open(find_artifact_img(pfx)).convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        for _, pfx in order
    ]

    # 1. Cyclic horizontal cross-blend between clockwise adjacent panels:
    # East.right <-> South.left, South.right <-> West.left, West.right <-> North.left, North.right <-> East.left
    bw = 96
    orig = [a.copy() for a in arrs]
    i_idx = np.arange(bw, dtype=np.float32)
    w_blend = 0.5 * 0.5 * (1.0 + np.cos(np.pi * i_idx / bw))[None, :, None]  # 0.5 at i=0 -> 0.0 at i=bw
    for k in range(4):
        A = orig[k]
        B = orig[(k + 1) % 4]
        a_right = A[:, W - bw:W, :][:, ::-1, :]  # col 0 = W-1
        b_left  = B[:, 0:bw, :]                  # col 0 = 0
        mid = 0.5 * (a_right + b_left)
        blended_a = (1.0 - w_blend) * a_right + w_blend * mid
        blended_b = (1.0 - w_blend) * b_left  + w_blend * mid
        arrs[k][:, W - bw:W, :] = blended_a[:, ::-1, :]
        arrs[(k + 1) % 4][:, 0:bw, :] = blended_b

    # 2. Atmospheric aerial perspective haze + top 28% smooth dissolve into sky_toujane horizon blue
    SKY_RGB = np.array([184.0, 212.0, 242.0], dtype=np.float32)
    HAZE_RGB = np.array([196.0, 216.0, 238.0], dtype=np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    t_sky = np.where(yy <= 12.0, 1.0, np.where(yy < 144.0, (np.maximum(0.0, 144.0 - yy) / (144.0 - 12.0)) ** 1.6, 0.0))

    out = {}
    for (mname, _), a in zip(order, arrs):
        hazed = 0.86 * a + 0.14 * HAZE_RGB[None, None, :]
        final = (1.0 - t_sky) * hazed + t_sky * SKY_RGB[None, None, :]
        out[mname] = Image.fromarray(np.clip(final, 0.0, 255.0).astype(np.uint8), "RGB")
    return out


# =============================================================================
# 25 BESPOKE RELIEF-BAKED ARCHITECTURAL & LANDSCAPE TEXTURES
# =============================================================================
def tex_trim_limestone() -> Image.Image:
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=11)
    n2 = _periodic_fbm(H, W, seed=12, octaves=(16, 32, 64), weights=(0.5, 0.3, 0.2))
    # Classical Sóskút molding bands along V (2 horizontal molding tiers + carved ogee/shadow reveals)
    v = yy / H
    prof = (
        0.55
        + 0.25 * np.sin(v * 2.0 * np.pi * 2.0)
        + 0.12 * np.sin(v * 2.0 * np.pi * 6.0)
        - 0.22 * np.exp(-((np.mod(v * 2.0, 1.0) - 0.12) / 0.04) ** 2)
        - 0.22 * np.exp(-((np.mod(v * 2.0, 1.0) - 0.86) / 0.04) ** 2)
    )
    # Fine vertical ashlar joints (4 joints across W, staggered by row)
    joint_x = np.abs(np.mod(xx / (W / 4.0) + 0.5 * (yy >= H / 2), 1.0) - 0.5)
    joint_mask = np.clip((joint_x - 0.012) / 0.015, 0.0, 1.0)
    height = 0.72 * prof + 0.18 * n1 + 0.10 * joint_mask
    ao = 0.84 + 0.16 * joint_mask * (0.88 + 0.12 * prof)
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[:, :, 0] = 220.0 + 18.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5)
    base[:, :, 1] = 207.0 + 16.0 * (n1 - 0.5) + 9.0 * (n2 - 0.5)
    base[:, :, 2] = 179.0 + 14.0 * (n1 - 0.5) + 8.0 * (n2 - 0.5)
    return bake_relief(base, height * 2.4, strength=0.40, ao=ao)


def tex_dark_oak() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n_grain = _periodic_fbm(H, W, seed=21, octaves=(4, 16, 64), weights=(0.35, 0.40, 0.25))
    n_fine  = _periodic_fbm(H, W, seed=22, octaves=(8, 32, 128), weights=(0.25, 0.35, 0.40))
    # 4 horizontal plank courses
    row = (yy // 128).astype(np.int32)
    row_f = np.mod(yy, 128.0)
    seam_y = np.minimum(row_f, 128.0 - row_f)
    end_x = np.mod(xx + row * 192.0, 512.0)
    seam_x = np.minimum(end_x, 512.0 - end_x)
    plank_mask = np.clip(np.minimum(seam_y / 3.0, seam_x / 3.0), 0.0, 1.0)
    # Wood fiber rings stretched horizontally
    ring_phase = (yy / 14.0) + 4.2 * n_grain + 0.6 * np.sin(xx * 2.0 * np.pi / 256.0 + row * 1.3)
    rings = 0.5 + 0.5 * np.sin(ring_phase * 2.0 * np.pi)
    row_tint = 0.90 + 0.14 * (((row * 37) % 5) / 4.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = (92.0 + 28.0 * rings + 14.0 * n_fine) * row_tint
    rgb[:, :, 1] = (62.0 + 20.0 * rings + 10.0 * n_fine) * row_tint
    rgb[:, :, 2] = (38.0 + 13.0 * rings +  7.0 * n_fine) * row_tint
    height = 0.45 * plank_mask + 0.35 * rings + 0.20 * n_fine
    ao = 0.48 + 0.52 * plank_mask
    return bake_relief(rgb, height * 2.2, strength=0.32, ao=ao)


def tex_wrought_iron() -> Image.Image:
    W, H = 256, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=31, octaves=(8, 16, 32, 64), weights=(0.3, 0.3, 0.25, 0.15))
    # Hammered forge texture + subtle riveted edge strips along top/bottom
    band = np.where((yy < 20) | (yy > H - 20), 1.0, 0.0)
    rivet_x = (np.mod(xx, 32.0) - 16.0)
    rivet_y = np.where(yy < 20, yy - 10.0, np.where(yy > H - 20, yy - (H - 10.0), 99.0))
    rivet_d = np.sqrt(rivet_x ** 2 + rivet_y ** 2)
    rivet_h = np.clip((4.5 - rivet_d) / 4.5, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 44.0 + 20.0 * n1 + 12.0 * band + 22.0 * rivet_h
    rgb[:, :, 1] = 48.0 + 20.0 * n1 + 12.0 * band + 22.0 * rivet_h
    rgb[:, :, 2] = 52.0 + 22.0 * n1 + 12.0 * band + 24.0 * rivet_h
    height = 0.45 * n1 + 0.20 * band + 0.55 * rivet_h
    ao = 0.90 + 0.10 * (1.0 - np.abs(n1 - 0.5))
    return bake_relief(rgb, height * 2.0, strength=0.45, ao=ao)


def tex_column_fluted() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=41)
    # 16 vertical Doric/Corinthian flutes (concave half-round channels separated by narrow fillets)
    flute_t = np.abs(np.cos(xx * np.pi * 16.0 / W))
    flute_h = 1.0 - 0.65 * (flute_t ** 0.7)
    # 2 subtle horizontal stone drum joints
    jy = np.minimum(np.mod(yy, 256.0), 256.0 - np.mod(yy, 256.0))
    drum_mask = np.clip(jy / 3.0, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 224.0 + 18.0 * (n1 - 0.5)
    rgb[:, :, 1] = 212.0 + 16.0 * (n1 - 0.5)
    rgb[:, :, 2] = 186.0 + 14.0 * (n1 - 0.5)
    height = 0.65 * flute_h + 0.20 * drum_mask + 0.15 * n1
    ao = (0.76 + 0.24 * (1.0 - flute_t ** 1.2)) * (0.62 + 0.38 * drum_mask)
    return bake_relief(rgb, height * 2.5, strength=0.42, ao=ao)


def tex_stair_tread() -> Image.Image:
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=51)
    n2 = _periodic_fbm(H, W, seed=52, octaves=(16, 32, 64, 128), weights=(0.3, 0.3, 0.25, 0.15))
    # Anti-slip grooved nosing strips near both horizontal edges + weathered foot-worn sheen
    grooves = 0.5 * (np.exp(-((yy - 22.0) / 5.0) ** 2) + np.exp(-((yy - (H - 22.0)) / 5.0) ** 2))
    grooves += 0.5 * (np.exp(-((yy - 38.0) / 4.0) ** 2) + np.exp(-((yy - (H - 38.0)) / 4.0) ** 2))
    jx = np.minimum(np.mod(xx, 256.0), 256.0 - np.mod(xx, 256.0))
    joint = np.clip(jx / 3.5, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 202.0 + 22.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5)
    rgb[:, :, 1] = 191.0 + 20.0 * (n1 - 0.5) +  9.0 * (n2 - 0.5)
    rgb[:, :, 2] = 169.0 + 18.0 * (n1 - 0.5) +  8.0 * (n2 - 0.5)
    height = 0.55 * n1 + 0.25 * joint - 0.25 * grooves
    ao = (0.60 + 0.40 * joint) * (1.0 - 0.28 * grooves)
    return bake_relief(rgb, height * 2.4, strength=0.35, ao=ao)


def tex_stair_riser() -> Image.Image:
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=61)
    jx = np.minimum(np.mod(xx + 128.0, 256.0), 256.0 - np.mod(xx + 128.0, 256.0))
    joint = np.clip(jx / 3.5, 0.0, 1.0)
    # Shadowed top shadow lip under the step nosing + horizontal dressed stone striations
    top_lip = np.clip(yy / 42.0, 0.45, 1.0)
    chisel = 0.5 + 0.5 * np.sin(yy * 2.0 * np.pi / 32.0 + 2.0 * n1)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 186.0 + 20.0 * (n1 - 0.5)
    rgb[:, :, 1] = 175.0 + 18.0 * (n1 - 0.5)
    rgb[:, :, 2] = 154.0 + 16.0 * (n1 - 0.5)
    height = 0.50 * n1 + 0.30 * joint + 0.20 * chisel
    ao = (0.58 + 0.42 * joint) * (0.72 + 0.28 * top_lip)
    return bake_relief(rgb, height * 2.2, strength=0.36, ao=ao)


def tex_wood_step() -> Image.Image:
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n_grain = _periodic_fbm(H, W, seed=71, octaves=(4, 16, 64), weights=(0.35, 0.40, 0.25))
    rings = 0.5 + 0.5 * np.sin((yy / 10.0 + 3.8 * n_grain) * 2.0 * np.pi)
    edge_bevel = np.clip(np.minimum(yy, H - yy) / 14.0, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 132.0 + 28.0 * rings + 14.0 * n_grain
    rgb[:, :, 1] =  88.0 + 20.0 * rings + 10.0 * n_grain
    rgb[:, :, 2] =  48.0 + 12.0 * rings +  6.0 * n_grain
    height = 0.55 * edge_bevel + 0.45 * rings
    ao = 0.72 + 0.28 * edge_bevel
    return bake_relief(rgb, height * 2.0, strength=0.28, ao=ao)


def tex_gothic_ashlar() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=81)
    n2 = _periodic_fbm(H, W, seed=82, octaves=(16, 32, 64), weights=(0.45, 0.35, 0.20))
    # 8 courses of Matthias Church Gothic carved limestone ashlar blocks
    ch = H / 8.0
    bw = W / 4.0
    row = np.floor(yy / ch).astype(np.int32)
    col = np.floor(np.mod(xx + (row % 2) * (bw * 0.5), W) / bw).astype(np.int32)
    ly = np.mod(yy, ch)
    lx = np.mod(xx + (row % 2) * (bw * 0.5), bw)
    dist_edge = np.minimum(np.minimum(lx, bw - lx), np.minimum(ly, ch - ly))
    mortar = np.clip(dist_edge / 4.5, 0.0, 1.0)
    rng = np.random.default_rng(83)
    btint = rng.uniform(0.86, 1.12, (8, 4, 3)).astype(np.float32)
    block_col = btint[row % 8, col % 4]
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 204.0 * block_col[:, :, 0] + 18.0 * (n2 - 0.5)
    rgb[:, :, 1] = 192.0 * block_col[:, :, 1] + 16.0 * (n2 - 0.5)
    rgb[:, :, 2] = 166.0 * block_col[:, :, 2] + 14.0 * (n2 - 0.5)
    mortar_rgb = np.array([142.0, 134.0, 118.0], dtype=np.float32)[None, None, :]
    rgb = rgb * mortar[:, :, None] + mortar_rgb * (1.0 - mortar[:, :, None])
    height = 0.65 * np.clip(dist_edge / 7.0, 0.0, 1.0) + 0.25 * n1 + 0.10 * n2
    ao = 0.65 + 0.35 * mortar
    return bake_relief(rgb, height * 2.6, strength=0.38, ao=ao)


def tex_cliff_rock() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=91, octaves=(4, 8, 16, 32, 64), weights=(0.35, 0.28, 0.18, 0.12, 0.07))
    n2 = _periodic_fbm(H, W, seed=92, octaves=(8, 16, 32, 64), weights=(0.30, 0.30, 0.25, 0.15))
    # Stratified Buda/Gellért white-grey dolomite rock bedding + fracture crevices
    strata = 0.5 + 0.5 * np.sin(yy * 2.0 * np.pi / 42.0 + 4.5 * n1)
    ridge = 1.0 - np.abs(2.0 * n2 - 1.0)
    height = 0.45 * n1 + 0.30 * ridge + 0.25 * strata
    ao = 0.62 + 0.38 * np.clip(ridge, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 148.0 + 42.0 * strata + 24.0 * (n1 - 0.5)
    rgb[:, :, 1] = 142.0 + 38.0 * strata + 22.0 * (n1 - 0.5)
    rgb[:, :, 2] = 130.0 + 34.0 * strata + 20.0 * (n1 - 0.5)
    return bake_relief(rgb, height * 3.0, strength=0.48, ao=ao)


def tex_copper_slate() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=101)
    # Diamond/scale copper roof sheets with verdigris green-turquoise patina
    u = np.mod((xx + yy) / 64.0, 1.0)
    v = np.mod((xx - yy + 512.0) / 64.0, 1.0)
    edge = np.minimum(np.minimum(u, 1.0 - u), np.minimum(v, 1.0 - v))
    seam = np.clip(edge / 0.08, 0.0, 1.0)
    patina = np.clip(0.35 + 0.65 * n1, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 66.0 + 38.0 * patina
    rgb[:, :, 1] = 104.0 + 52.0 * patina
    rgb[:, :, 2] = 98.0 + 40.0 * patina
    height = 0.70 * seam + 0.30 * n1
    ao = 0.62 + 0.38 * seam
    return bake_relief(rgb, height * 2.2, strength=0.38, ao=ao)


def tex_terracotta_roof() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=111)
    # 8 rows x 8 cols of Buda clay beaver-tail roof tiles (hódfarkú cserép)
    rows, cols = 8, 8
    rh, cw = H / rows, W / cols
    r = np.floor(yy / rh).astype(np.int32)
    sx = np.mod(xx + (r % 2) * (cw * 0.5), W)
    c = np.floor(sx / cw).astype(np.int32)
    lx = np.mod(sx, cw) / cw
    ly = np.mod(yy, rh) / rh
    # Vertical tile overlap + rounded lower bottom overlap shadow
    arch = 0.16 * np.sin(np.clip(lx, 0.0, 1.0) * np.pi)
    tab_shadow = np.clip((ly - (0.04 + 0.12 * arch)) / 0.16, 0.0, 1.0)
    side_gap = np.clip(np.minimum(lx, 1.0 - lx) / 0.08, 0.0, 1.0)
    rng = np.random.default_rng(112)
    ttint = rng.uniform(0.84, 1.15, (rows, cols)).astype(np.float32)
    t_var = ttint[r % rows, c % cols]
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = (176.0 * t_var + 24.0 * (n1 - 0.5))
    rgb[:, :, 1] = ( 86.0 * t_var + 16.0 * (n1 - 0.5))
    rgb[:, :, 2] = ( 56.0 * t_var + 12.0 * (n1 - 0.5))
    # Subtle moss/weathering on some tiles
    moss = np.clip((n1 - 0.68) / 0.32, 0.0, 1.0) * 0.25
    rgb[:, :, 0] = rgb[:, :, 0] * (1.0 - moss) + 92.0 * moss
    rgb[:, :, 1] = rgb[:, :, 1] * (1.0 - moss) + 104.0 * moss
    rgb[:, :, 2] = rgb[:, :, 2] * (1.0 - moss) + 64.0 * moss
    height = (1.0 - ly * 0.65) * 0.65 * side_gap + 0.20 * n1 + 0.15 * tab_shadow
    ao = (0.58 + 0.42 * tab_shadow) * (0.72 + 0.28 * side_gap)
    return bake_relief(rgb, height * 2.8, strength=0.44, ao=ao)


def tex_baroque_stucco(warm_ochre: bool = True) -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    seed = 121 if warm_ochre else 125
    n1 = _periodic_fbm(H, W, seed=seed)
    n2 = _periodic_fbm(H, W, seed=seed + 1, octaves=(16, 32, 64, 128), weights=(0.3, 0.3, 0.25, 0.15))
    # Subtle Baroque stucco panel rustication grooves (2 courses per tile)
    gy = np.minimum(np.mod(yy, 256.0), 256.0 - np.mod(yy, 256.0))
    groove = np.clip(gy / 5.0, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    if warm_ochre:
        # Maria-Theresa golden ochre
        rgb[:, :, 0] = 222.0 + 22.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5)
        rgb[:, :, 1] = 184.0 + 20.0 * (n1 - 0.5) +  9.0 * (n2 - 0.5)
        rgb[:, :, 2] = 104.0 + 16.0 * (n1 - 0.5) +  8.0 * (n2 - 0.5)
    else:
        # Warm Buda ivory cream stucco
        rgb[:, :, 0] = 228.0 + 18.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5)
        rgb[:, :, 1] = 216.0 + 18.0 * (n1 - 0.5) +  9.0 * (n2 - 0.5)
        rgb[:, :, 2] = 188.0 + 16.0 * (n1 - 0.5) +  8.0 * (n2 - 0.5)
    height = 0.55 * n2 + 0.25 * n1 + 0.20 * groove
    ao = 0.80 + 0.20 * groove
    return bake_relief(rgb, height * 2.0, strength=0.30, ao=ao)


def tex_castle_brick() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=131)
    n2 = _periodic_fbm(H, W, seed=132, octaves=(16, 32, 64, 128), weights=(0.3, 0.3, 0.25, 0.15))
    rows, cols = 16, 8
    rh, cw = H / rows, W / cols
    r = np.floor(yy / rh).astype(np.int32)
    sx = np.mod(xx + (r % 2) * (cw * 0.5), W)
    c = np.floor(sx / cw).astype(np.int32)
    lx = np.mod(sx, cw)
    ly = np.mod(yy, rh)
    dist_e = np.minimum(np.minimum(lx, cw - lx), np.minimum(ly, rh - ly))
    mortar = np.clip((dist_e - 1.5) / 3.5, 0.0, 1.0)
    rng = np.random.default_rng(133)
    btint = rng.uniform(0.78, 1.16, (rows, cols)).astype(np.float32)
    bv = btint[r % rows, c % cols]
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 148.0 * bv + 18.0 * (n2 - 0.5)
    rgb[:, :, 1] =  76.0 * bv + 12.0 * (n2 - 0.5)
    rgb[:, :, 2] =  58.0 * bv + 10.0 * (n2 - 0.5)
    mortar_col = np.array([178.0, 170.0, 152.0], dtype=np.float32)[None, None, :]
    rgb = rgb * mortar[:, :, None] + mortar_col * (1.0 - mortar[:, :, None])
    height = 0.65 * mortar + 0.20 * n1 + 0.15 * n2
    ao = 0.62 + 0.38 * mortar
    return bake_relief(rgb, height * 2.4, strength=0.38, ao=ao)


def tex_window_dark() -> Image.Image:
    W, H = 256, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 4x4 leaded casement window panes + diagonal sunny sky reflection
    gx = np.minimum(np.mod(xx, 64.0), 64.0 - np.mod(xx, 64.0))
    gy = np.minimum(np.mod(yy, 64.0), 64.0 - np.mod(yy, 64.0))
    frame = (np.minimum(gx, gy) < 4.5).astype(np.float32)
    outer_frame = ((xx < 10) | (xx > W - 10) | (yy < 10) | (yy > H - 10)).astype(np.float32)
    bar = np.maximum(frame, outer_frame)
    # Soft diagonal sky glint per pane
    px = np.mod(xx, 64.0) / 64.0
    py = np.mod(yy, 64.0) / 64.0
    glint = np.clip(1.0 - np.abs(px + py - 0.85) * 2.2, 0.0, 1.0) ** 2 * 0.45
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 24.0 + 48.0 * glint
    rgb[:, :, 1] = 36.0 + 62.0 * glint
    rgb[:, :, 2] = 50.0 + 78.0 * glint
    bar_rgb = np.array([58.0, 48.0, 38.0], dtype=np.float32)[None, None, :]
    rgb = rgb * (1.0 - bar[:, :, None]) + bar_rgb * bar[:, :, None]
    height = bar * 1.4 + (1.0 - bar) * 0.1
    ao = 1.0 - 0.25 * (1.0 - np.clip(np.minimum(gx, gy) / 8.0, 0.0, 1.0))
    return bake_relief(rgb, height, strength=0.35, ao=ao)


def tex_stained_glass() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=141)
    # Neo-Gothic Matthias Church diamond quarries + Gothic medallion band + thick dark lead cames
    u = (xx + yy) / 48.0
    v = (xx - yy + 512.0) / 48.0
    du = np.minimum(np.mod(u, 1.0), 1.0 - np.mod(u, 1.0))
    dv = np.minimum(np.mod(v, 1.0), 1.0 - np.mod(v, 1.0))
    lead_diamond = (np.minimum(du, dv) < 0.08).astype(np.float32)
    cx, cy = xx - 256.0, yy - 256.0
    rad = np.sqrt(cx ** 2 + cy ** 2)
    ang = np.arctan2(cy, cx)
    ring_lead = ((np.abs(rad - 110.0) < 5.0) | (np.abs(rad - 180.0) < 6.0)).astype(np.float32)
    spoke_lead = ((rad < 180.0) & (np.abs(np.sin(ang * 6.0)) < 0.07)).astype(np.float32)
    lead = np.maximum(lead_diamond, np.maximum(ring_lead, spoke_lead))
    # Jewel palette: cobalt, ruby, emerald, amber
    cell_id = (np.floor(u).astype(np.int32) * 7 + np.floor(v).astype(np.int32) * 13) % 4
    pal = np.array([
        [ 44.0,  96.0, 196.0],  # cobalt blue
        [188.0,  42.0,  44.0],  # ruby crimson
        [224.0, 174.0,  52.0],  # amber gold
        [ 48.0, 148.0,  96.0],  # emerald green
    ], dtype=np.float32)
    rgb = pal[cell_id] * (0.85 + 0.30 * n1[:, :, None])
    # Warm golden rose center
    rose_mask = (rad < 110.0)[:, :, None]
    rose_col = np.array([236.0, 188.0, 68.0], dtype=np.float32)[None, None, :] * (0.85 + 0.25 * n1[:, :, None])
    rgb = np.where(rose_mask, rose_col, rgb)
    lead_col = np.array([26.0, 26.0, 30.0], dtype=np.float32)[None, None, :]
    rgb = rgb * (1.0 - lead[:, :, None]) + lead_col * lead[:, :, None]
    height = 0.2 * (1.0 - lead) + 0.9 * lead
    return bake_relief(rgb, height * 1.8, strength=0.30)


def tex_paving_flagstone() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=151)
    n2 = _periodic_fbm(H, W, seed=152, octaves=(16, 32, 64), weights=(0.4, 0.35, 0.25))
    rows, cols = 4, 4
    rh, cw = H / rows, W / cols
    r = np.floor(yy / rh).astype(np.int32)
    sx = np.mod(xx + (r % 2) * (cw * 0.5), W)
    c = np.floor(sx / cw).astype(np.int32)
    lx = np.mod(sx, cw)
    ly = np.mod(yy, rh)
    dist_e = np.minimum(np.minimum(lx, cw - lx), np.minimum(ly, rh - ly))
    grout = np.clip((dist_e - 1.5) / 5.0, 0.0, 1.0)
    rng = np.random.default_rng(153)
    stint = rng.uniform(0.86, 1.12, (rows, cols)).astype(np.float32)
    sv = stint[r % rows, c % cols]
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 178.0 * sv + 20.0 * (n1 - 0.5)
    rgb[:, :, 1] = 172.0 * sv + 19.0 * (n1 - 0.5)
    rgb[:, :, 2] = 158.0 * sv + 18.0 * (n1 - 0.5)
    grout_col = np.array([112.0, 108.0, 100.0], dtype=np.float32)[None, None, :]
    rgb = rgb * grout[:, :, None] + grout_col * (1.0 - grout[:, :, None])
    height = 0.65 * grout + 0.22 * n1 + 0.13 * n2
    ao = 0.64 + 0.36 * grout
    return bake_relief(rgb, height * 2.4, strength=0.34, ao=ao)


def tex_marble_checker() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=161)
    u = (xx + yy) / 128.0
    v = (xx - yy + 512.0) / 128.0
    du = np.minimum(np.mod(u, 1.0), 1.0 - np.mod(u, 1.0))
    dv = np.minimum(np.mod(v, 1.0), 1.0 - np.mod(v, 1.0))
    grout = np.clip(np.minimum(du, dv) / 0.035, 0.0, 1.0)
    checker = (np.floor(u).astype(np.int32) + np.floor(v).astype(np.int32)) % 2
    vein = np.clip(1.0 - np.abs(np.sin((xx + 1.4 * yy) * 0.035 + 4.0 * n1)) * 4.0, 0.0, 1.0)
    red_marble = np.array([138.0, 56.0, 50.0], dtype=np.float32)[None, None, :] + vein[:, :, None] * 48.0
    cream_stone = np.array([224.0, 214.0, 192.0], dtype=np.float32)[None, None, :] - vein[:, :, None] * 24.0
    rgb = np.where((checker == 0)[:, :, None], red_marble, cream_stone) + 12.0 * (n1[:, :, None] - 0.5)
    grout_col = np.array([144.0, 138.0, 128.0], dtype=np.float32)[None, None, :]
    rgb = rgb * grout[:, :, None] + grout_col * (1.0 - grout[:, :, None])
    height = 0.70 * grout + 0.30 * n1
    ao = 0.72 + 0.28 * grout
    return bake_relief(rgb, height * 1.8, strength=0.25, ao=ao)


def tex_royal_carpet() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=171, octaves=(8, 32, 128), weights=(0.3, 0.35, 0.35))
    weave = 0.5 * (np.sin(xx * np.pi / 4.0) * np.sin(yy * np.pi / 4.0))
    # Ornamental gold diamond filigree & border stripes
    border = ((xx < 34) | (xx > W - 34) | (yy < 34) | (yy > H - 34)).astype(np.float32)
    inner_gold = ((np.abs(xx - 44) < 5) | (np.abs(xx - (W - 44)) < 5) | (np.abs(yy - 44) < 5) | (np.abs(yy - (H - 44)) < 5)).astype(np.float32)
    mot = ((np.abs(np.cos(xx * np.pi / 64.0) * np.cos(yy * np.pi / 64.0)) > 0.62)).astype(np.float32)
    gold = np.maximum(inner_gold, mot * 0.65)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 136.0 + 18.0 * (n1 - 0.5) + 8.0 * weave
    rgb[:, :, 1] =  24.0 +  8.0 * (n1 - 0.5)
    rgb[:, :, 2] =  28.0 +  8.0 * (n1 - 0.5)
    navy = np.array([32.0, 38.0, 68.0], dtype=np.float32)[None, None, :]
    rgb = np.where((border > 0.5)[:, :, None], navy, rgb)
    gold_col = np.array([210.0, 172.0, 76.0], dtype=np.float32)[None, None, :]
    rgb = rgb * (1.0 - gold[:, :, None]) + gold_col * gold[:, :, None]
    height = 0.50 * gold + 0.30 * n1 + 0.20 * weave
    return bake_relief(rgb, height * 1.5, strength=0.28)


def tex_damask_wall() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=181)
    # 19th-century cream & gold vertical striped floral damask parlour wallpaper
    stripe = 0.5 + 0.5 * np.cos(xx * 2.0 * np.pi / 64.0)
    med = np.exp(-(((np.mod(xx, 128.0) - 64.0) / 24.0) ** 2 + ((np.mod(yy, 128.0) - 64.0) / 32.0) ** 2))
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 224.0 - 16.0 * stripe + 12.0 * med + 8.0 * (n1 - 0.5)
    rgb[:, :, 1] = 210.0 - 16.0 * stripe + 10.0 * med + 8.0 * (n1 - 0.5)
    rgb[:, :, 2] = 172.0 - 20.0 * stripe - 12.0 * med + 7.0 * (n1 - 0.5)
    height = 0.50 * med + 0.30 * stripe + 0.20 * n1
    return bake_relief(rgb, height * 1.6, strength=0.25)


def tex_zsolnay_hearth() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=191)
    lx = np.mod(xx, 128.0) / 128.0
    ly = np.mod(yy, 128.0) / 128.0
    dist_e = np.minimum(np.minimum(lx, 1.0 - lx), np.minimum(ly, 1.0 - ly))
    grout = np.clip(dist_e / 0.04, 0.0, 1.0)
    cx, cy = lx - 0.5, ly - 0.5
    rad = np.sqrt(cx ** 2 + cy ** 2)
    rosette = np.clip(1.0 - rad / 0.34, 0.0, 1.0)
    ring = (np.abs(rad - 0.32) < 0.04).astype(np.float32)
    # Zsolnay glazed turquoise-emerald pyrogranite + eosin gold rosette
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 44.0 + 132.0 * rosette + 96.0 * ring + 14.0 * (n1 - 0.5)
    rgb[:, :, 1] = 118.0 + 54.0 * rosette + 48.0 * ring + 12.0 * (n1 - 0.5)
    rgb[:, :, 2] = 98.0 - 36.0 * rosette - 42.0 * ring + 10.0 * (n1 - 0.5)
    grout_col = np.array([154.0, 146.0, 130.0], dtype=np.float32)[None, None, :]
    rgb = rgb * grout[:, :, None] + grout_col * (1.0 - grout[:, :, None])
    height = 0.50 * grout + 0.35 * rosette + 0.15 * ring
    ao = 0.65 + 0.35 * grout
    return bake_relief(rgb, height * 2.2, strength=0.35, ao=ao)


def tex_coffered_ceiling() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=201)
    # 2x2 Neo-Classical recessed plaster ceiling coffers with stepped molding frames
    lx = np.abs(np.mod(xx, 256.0) - 128.0) / 128.0
    ly = np.abs(np.mod(yy, 256.0) - 128.0) / 128.0
    m = np.maximum(lx, ly)
    step_h = np.where(m > 0.80, 1.0, np.where(m > 0.68, 0.65, np.where(m > 0.60, 0.35, 0.15)))
    rad = np.sqrt(lx ** 2 + ly ** 2)
    boss = np.clip((0.26 - rad) / 0.26, 0.0, 1.0) * 0.55
    height = step_h + boss + 0.08 * n1
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 226.0 - 16.0 * (1.0 - step_h) + 12.0 * boss + 8.0 * (n1 - 0.5)
    rgb[:, :, 1] = 218.0 - 16.0 * (1.0 - step_h) + 10.0 * boss + 8.0 * (n1 - 0.5)
    rgb[:, :, 2] = 198.0 - 18.0 * (1.0 - step_h) +  6.0 * boss + 8.0 * (n1 - 0.5)
    ao = 0.78 + 0.22 * step_h
    return bake_relief(rgb, height * 2.6, strength=0.38, ao=ao)


def tex_park_grass() -> Image.Image:
    W, H = 512, 512
    n1 = _periodic_fbm(H, W, seed=211, octaves=(4, 8, 16, 32, 64), weights=(0.35, 0.28, 0.18, 0.12, 0.07))
    n2 = _periodic_fbm(H, W, seed=212, octaves=(32, 64, 128, 256), weights=(0.25, 0.30, 0.25, 0.20))
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] =  74.0 + 34.0 * n1 + 22.0 * (n2 - 0.5)
    rgb[:, :, 1] = 114.0 + 38.0 * n1 + 26.0 * (n2 - 0.5)
    rgb[:, :, 2] =  52.0 + 18.0 * n1 + 14.0 * (n2 - 0.5)
    height = 0.40 * n1 + 0.60 * n2
    ao = 0.80 + 0.20 * n2
    return bake_relief(rgb, height * 2.2, strength=0.32, ao=ao)


def tex_danube_water() -> Image.Image:
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=221, octaves=(4, 8, 16, 32), weights=(0.35, 0.30, 0.20, 0.15))
    # Gentle sunlit Danube river ripples flowing along Y
    w1 = np.sin(xx * 2.0 * np.pi / 64.0 + yy * 2.0 * np.pi / 128.0 + 3.2 * n1)
    w2 = np.sin(-xx * 2.0 * np.pi / 42.7 + yy * 2.0 * np.pi / 85.3 + 2.4 * n1)
    wave = 0.5 + 0.28 * w1 + 0.22 * w2
    glint = np.clip((wave - 0.72) / 0.28, 0.0, 1.0) ** 2
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] =  44.0 + 26.0 * wave + 115.0 * glint
    rgb[:, :, 1] = 104.0 + 32.0 * wave +  98.0 * glint
    rgb[:, :, 2] = 132.0 + 34.0 * wave +  76.0 * glint
    return bake_relief(rgb, wave * 1.8, strength=0.35)


def tex_city_facade() -> Image.Image:
    """19th-century Budapest Pest / Víziváros 4-story historic apartment & palace facade atlas."""
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=231)
    # 4 stories x 4 window bays (128x128 per bay)
    story = np.floor(yy / 128.0).astype(np.int32)
    lx = np.mod(xx, 128.0)
    ly = np.mod(yy, 128.0)
    # Recessed window pane inside each 128x128 bay: X in [34..94], Y in [26..102]
    in_win = (lx >= 34.0) & (lx <= 94.0) & (ly >= 26.0) & (ly <= 102.0)
    in_sill = (lx >= 28.0) & (lx <= 100.0) & (ly >= 102.0) & (ly <= 112.0)
    in_lintel = (lx >= 28.0) & (lx <= 100.0) & (ly >= 14.0) & (ly <= 26.0)
    cornice = (ly < 8.0)
    pilaster = (lx < 12.0) | (lx > 116.0)
    # Warm Pest limestone & ochre stucco wall tones
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 208.0 + 18.0 * (n1 - 0.5) - 10.0 * (story % 2)
    rgb[:, :, 1] = 186.0 + 16.0 * (n1 - 0.5) -  8.0 * (story % 2)
    rgb[:, :, 2] = 138.0 + 14.0 * (n1 - 0.5) -  6.0 * (story % 2)
    # Moulded stone trims
    trim_col = np.array([224.0, 214.0, 192.0], dtype=np.float32)[None, None, :]
    trim_mask = (in_sill | in_lintel | cornice | pilaster)[:, :, None]
    rgb = np.where(trim_mask, trim_col + 10.0 * (n1[:, :, None] - 0.5), rgb)
    # Window glass & dark muntin crossbars
    muntin = (np.abs(lx - 64.0) < 3.0) | (np.abs(ly - 64.0) < 3.0)
    win_col = np.where(muntin[:, :, None], np.array([62.0, 52.0, 42.0])[None, None, :], np.array([34.0, 48.0, 66.0])[None, None, :])
    rgb = np.where(in_win[:, :, None], win_col, rgb)
    height = 0.55 - 0.45 * in_win.astype(np.float32) + 0.30 * in_lintel + 0.25 * cornice + 0.15 * pilaster + 0.10 * n1
    ao = 1.0 - 0.22 * in_win.astype(np.float32)
    return bake_relief(rgb, height * 2.4, strength=0.38, ao=ao)


def main():
    img_out = os.path.join(BUILD_ROOT, "images")
    mat_out = os.path.join(BUILD_ROOT, "materials")
    os.makedirs(img_out, exist_ok=True)
    os.makedirs(mat_out, exist_ok=True)
    os.makedirs(WEB_TEX_DIR, exist_ok=True)

    manifest = []

    def build_entry(mat_name, pil_img, size, mipmapped, clamp, mat_kind, surf_flag, contents, tex_scale, cull_none=False, seam_blend=False):
        resized = pil_img.convert("RGB").resize(size, Image.Resampling.LANCZOS)
        if mipmapped and not clamp and seam_blend:
            resized = make_seamless(resized)
        iwi_path = os.path.join(img_out, f"{mat_name}.iwi")
        iwi_bytes = write_iwi_v5(resized, iwi_path, mipmapped=mipmapped, clamp=clamp)
        mat_bytes = write_cod2_material(
            mat_out, mat_name, mat_name,
            kind=mat_kind, surface_flags=surf_flag, contents=contents, tex_scale=tex_scale,
            clamp=clamp, cull_none=cull_none,
        )
        web_size = (min(size[0], 512), min(size[1], 512))
        resized.resize(web_size, Image.Resampling.LANCZOS).save(
            os.path.join(WEB_TEX_DIR, f"{mat_name}.jpg"), quality=86
        )
        manifest.append((mat_name, size, iwi_bytes, mat_bytes))
        print(f"[OK] {mat_name:28s} {size[0]}x{size[1]} clamp={int(clamp)} cull_none={int(cull_none)} -> IWi={iwi_bytes//1024:4d} KB, Mat={mat_bytes:3d} B")

    # 1. Four Seamless Sky-Faded Sunny 1943 Budapest Horizon Vistas (1024x512, mipmapped + clamped)
    vista_imgs = build_seamless_horizon_vistas()
    for mname, img in vista_imgs.items():
        build_entry(mname, img, (1024, 512), True, True, "world_opaque", SURF_DEFAULT, CONTENTS_SOLID, (1024, 512))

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
        build_entry(mname, src, (512, 512), True, False, "world_opaque", sflag, CONTENTS_SOLID, tscale, seam_blend=True)

    # 3. 25 Relief-Baked Custom Budapest Architectural & Landscape Materials (100% Zero Stock Dependencies!)
    procedural_specs = [
        ("budavar_trim_limestone",   tex_trim_limestone(),          (512, 256), SURF_ROCK,    (128, 64)),
        ("budavar_dark_oak",         tex_dark_oak(),                (512, 512), SURF_WOOD,    (128, 128)),
        ("budavar_wrought_iron",     tex_wrought_iron(),            (256, 256), SURF_METAL,   (64, 64)),
        ("budavar_column_fluted",    tex_column_fluted(),           (512, 512), SURF_ROCK,    (128, 128)),
        ("budavar_stair_tread",      tex_stair_tread(),             (512, 256), SURF_ROCK,    (128, 64)),
        ("budavar_stair_riser",      tex_stair_riser(),             (512, 256), SURF_ROCK,    (128, 64)),
        ("budavar_wood_step",        tex_wood_step(),               (512, 256), SURF_WOOD,    (128, 64)),
        ("budavar_gothic_ashlar",    tex_gothic_ashlar(),           (512, 512), SURF_ROCK,    (192, 192)),
        ("budavar_cliff_rock",       tex_cliff_rock(),              (512, 512), SURF_ROCK,    (256, 256)),
        ("budavar_copper_slate",     tex_copper_slate(),            (512, 512), SURF_METAL,   (128, 128)),
        ("budavar_terracotta_roof",  tex_terracotta_roof(),         (512, 512), SURF_BRICK,   (128, 128)),
        ("budavar_baroque_ochre",    tex_baroque_stucco(True),      (512, 512), SURF_PLASTER, (192, 192)),
        ("budavar_baroque_cream",    tex_baroque_stucco(False),     (512, 512), SURF_PLASTER, (192, 192)),
        ("budavar_castle_brick",     tex_castle_brick(),            (512, 512), SURF_BRICK,   (128, 128)),
        ("budavar_window_dark",      tex_window_dark(),             (256, 256), SURF_GLASS,   (64, 64)),
        ("budavar_stained_glass",    tex_stained_glass(),           (512, 512), SURF_GLASS,   (128, 128)),
        ("budavar_paving_flagstone", tex_paving_flagstone(),        (512, 512), SURF_ROCK,    (160, 160)),
        ("budavar_marble_checker",   tex_marble_checker(),          (512, 512), SURF_ROCK,    (128, 128)),
        ("budavar_royal_carpet",     tex_royal_carpet(),            (512, 512), SURF_CARPET,  (128, 128)),
        ("budavar_damask_wall",      tex_damask_wall(),             (512, 512), SURF_PLASTER, (128, 128)),
        ("budavar_zsolnay_hearth",   tex_zsolnay_hearth(),          (512, 512), SURF_BRICK,   (128, 128)),
        ("budavar_coffered_ceiling", tex_coffered_ceiling(),        (512, 512), SURF_PLASTER, (128, 128)),
        ("budavar_park_grass",       tex_park_grass(),              (512, 512), SURF_GRASS,   (256, 256)),
        ("budavar_danube_water",     tex_danube_water(),            (512, 512), SURF_WATER,   (256, 256)),
        ("budavar_city_facade",      tex_city_facade(),             (512, 512), SURF_BRICK,   (192, 192)),
    ]
    for mname, img, sz, sflag, tscale in procedural_specs:
        build_entry(mname, img, sz, True, False, "world_opaque", sflag, CONTENTS_SOLID, tscale, seam_blend=False)

    # 4. Authentic 1943 Hungarian Street Posters & District I Enamel Street Signs
    build_entry("budavar_poster_legoltalom", make_poster_legoltalom(),       (512, 512), True, True, "world_opaque", SURF_PAPER, CONTENTS_SOLID, (64, 64))
    build_entry("budavar_poster_tungsram",   make_poster_tungsram(),         (512, 512), True, True, "world_opaque", SURF_PAPER, CONTENTS_SOLID, (64, 64))
    build_entry("budavar_poster_stuhmer",    make_poster_stuhmer_operahaz(), (512, 512), True, True, "world_opaque", SURF_PAPER, CONTENTS_SOLID, (96, 64))
    build_entry("budavar_sign_utcatabla",    make_enamel_street_signs(),     (512, 512), True, True, "world_opaque", SURF_METAL, CONTENTS_SOLID, (64, 64))

    # 5. WWII German Axis Balcony Banner (two-sided cull_none cloth, clamped)
    build_entry("budavar_banner_axis",       make_axis_balcony_banner(),     (256, 512), True, True, "world_opaque", SURF_CLOTH, CONTENTS_SOLID, (64, 128), cull_none=True)

    # 6. Custom Map Loading Screen (1024x1024, 2d material, clamped)
    load_src = Image.open(find_artifact_img("budavar_recon_loadscreen"))
    build_entry("loadscreen_mp_budavar",     load_src,                       (1024, 1024), False, True, "2d", SURF_DEFAULT, CONTENTS_SOLID, (1024, 1024))

    print(f"\nSuccessfully compiled {len(manifest)} custom CoD2 1.3 IWi v5 + binary material assets!")


if __name__ == "__main__":
    main()
