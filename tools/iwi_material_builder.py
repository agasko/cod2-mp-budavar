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
SURF_BARK     = 1  << 20  # 0x00100000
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


def generate_tangent_normal_map(
    img: Image.Image,
    out_size: tuple[int, int] = (256, 256),
    amplitude: float = 0.45,
) -> Image.Image:
    """
    Generates a dual-compatible CoD2 1.3 DX9 DXT5 tangent-space normal map from an albedo/height image:
    encodes tangent-space normal (nx, ny, nz) as RGBA = (nx, ny, nz, nx), which works identically
    for BOTH CoD DXT5nm (A=nx, G=ny) and standard RGB tangent-space decoders!
    """
    src = img.convert("RGB")
    if src.size != out_size:
        src = src.resize(out_size, Image.Resampling.LANCZOS)
    arr = np.asarray(src, dtype=np.float32)
    h_f = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0

    def _sobel_p(f: np.ndarray, step: int) -> tuple[np.ndarray, np.ndarray]:
        xm = np.roll(f, step, axis=1)
        xp = np.roll(f, -step, axis=1)
        ym = np.roll(f, step, axis=0)
        yp = np.roll(f, -step, axis=0)
        xpyp = np.roll(xp, -step, axis=0)
        xpym = np.roll(xp, step, axis=0)
        xmyp = np.roll(xm, -step, axis=0)
        xmym = np.roll(xm, step, axis=0)
        gx_s = (2.0 * (xp - xm) + (xpyp - xmyp) + (xpym - xmym)) / (8.0 * float(step))
        gy_s = (2.0 * (yp - ym) + (xpyp - xpym) + (xmyp - xmym)) / (8.0 * float(step))
        return gx_s, gy_s

    gx1, gy1 = _sobel_p(h_f, 1)
    gx2, gy2 = _sobel_p(h_f, 2)
    gx = 0.65 * gx1 + 0.35 * gx2
    gy = 0.65 * gy1 + 0.35 * gy2

    scale = float(amplitude) * 7.5
    nx = -gx * scale
    ny = -gy * scale
    nz = np.ones_like(h_f, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_l
    ny *= inv_l
    nz *= inv_l

    r_u8 = np.clip(np.round((nx * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    g_u8 = np.clip(np.round((ny * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    b_u8 = np.clip(np.round((nz * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    rgba = np.stack([r_u8, g_u8, b_u8, r_u8], axis=-1)
    return Image.fromarray(rgba, "RGBA")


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
    # Ensure 4-color mode (c0 > c1) without shifting c0 (selected by idx_c=0) unless pure black
    bump_dn = equal & (c1_565_f > 0)
    bump_up = equal & (c1_565_f == 0)
    c1_565_f = np.where(bump_dn, c1_565_f - 1, c1_565_f)
    c0_565_f = np.where(bump_up, c0_565_f + 1, c0_565_f)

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


HORIZON_MIST_RGB = (198.0, 218.0, 238.0)


def _resize_rgba_alpha_weighted(
    img_rgba: Image.Image,
    size: tuple[int, int],
    mist_rgb: tuple[float, float, float] = HORIZON_MIST_RGB,
) -> Image.Image:
    """Resizes an RGBA image weighting RGB by (alpha + 1e-3) and filling alpha==0 with clean mist RGB."""
    tw, th = size
    arr = np.asarray(img_rgba.convert("RGBA"), dtype=np.float32)
    mist = np.array(mist_rgb, dtype=np.float32)[None, None, :]
    a = arr[:, :, 3:4]
    rgb_clean = np.where(a <= 0.0, mist, arr[:, :, :3])
    if (img_rgba.size[0], img_rgba.size[1]) == (tw, th):
        out = np.concatenate([np.clip(np.round(rgb_clean), 0, 255), np.clip(np.round(a), 0, 255)], axis=2).astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    w_a = a + 1e-3
    premul = rgb_clean * w_a
    # Downsample each float channel cleanly via PIL float32 ("F") resize
    num_chs = []
    for c in range(3):
        ch_im = Image.fromarray(premul[:, :, c], mode="F").resize((tw, th), Image.Resampling.BILINEAR)
        num_chs.append(np.asarray(ch_im, dtype=np.float32))
    w_im = Image.fromarray(w_a[:, :, 0], mode="F").resize((tw, th), Image.Resampling.BILINEAR)
    a_im = Image.fromarray(a[:, :, 0], mode="F").resize((tw, th), Image.Resampling.BILINEAR)
    w_ds = np.maximum(np.asarray(w_im, dtype=np.float32), 1e-3)[:, :, None]
    a_ds = np.clip(np.round(np.asarray(a_im, dtype=np.float32)), 0.0, 255.0)[:, :, None]
    rgb_ds = np.stack(num_chs, axis=2) / w_ds
    rgb_ds = np.where(a_ds <= 0.0, mist, np.clip(np.round(rgb_ds), 0.0, 255.0))
    out = np.concatenate([rgb_ds, a_ds], axis=2).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def write_iwi_v5(
    img: Image.Image,
    out_path: str,
    mipmapped: bool = True,
    clamp: bool = False,
    is_normal_map: bool = False,
    zero_alpha_rgb: tuple[float, float, float] = HORIZON_MIST_RGB,
):
    """Writes an exact CoD2 IWi v5 (DXT5, format=13) binary file with alpha-weighted or unit-normal mipmaps and verifies decode via PIL."""
    rel_iwi = f"images/{os.path.basename(out_path)}"
    assert len(rel_iwi.encode("ascii")) < 64, f"CoD2 1.3 IWi path >= 64 bytes: {rel_iwi}"

    img_rgba = img.convert("RGBA")
    w, h = img_rgba.size
    assert (w & (w - 1)) == 0 and (h & (h - 1)) == 0, f"Power of 2 required: {w}x{h}"

    arr0 = np.asarray(img_rgba, dtype=np.uint8)
    has_alpha = (not is_normal_map) and bool(arr0[:, :, 3].min() < 255)
    mist = np.array(zero_alpha_rgb, dtype=np.float32)[None, None, :]

    if is_normal_map:
        cur_n = (arr0[:, :, :3].astype(np.float32) / 255.0) * 2.0 - 1.0
        cur_n /= np.sqrt(np.sum(cur_n * cur_n, axis=2, keepdims=True) + 1e-8)
    elif has_alpha:
        cur_f = arr0.astype(np.float32)
        cur_f[:, :, :3] = np.where((cur_f[:, :, 3:4] == 0.0), mist, cur_f[:, :, :3])
        img_rgba = Image.fromarray(np.clip(np.round(cur_f), 0, 255).astype(np.uint8), "RGBA")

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
            nw = max(1, cw // 2)
            nh = max(1, ch // 2)
            if is_normal_map:
                sx = cw // nw
                sy = ch // nh
                cur_n = cur_n.reshape(nh, sy, nw, sx, 3).mean(axis=(1, 3))
                cur_n /= np.sqrt(np.sum(cur_n * cur_n, axis=2, keepdims=True) + 1e-8)
                rgb_u8 = np.clip(np.round((cur_n * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
                rgba_u8 = np.concatenate([rgb_u8, rgb_u8[:, :, 0:1]], axis=2)
                cur = Image.fromarray(rgba_u8, "RGBA")
            elif has_alpha:
                # Premultiplied (alpha + 1e-3)-weighted 2x downsample preventing dark sky silhouette bleed
                sx = cw // nw
                sy = ch // nh
                blk = cur_f.reshape(nh, sy, nw, sx, 4)
                a_blk = blk[:, :, :, :, 3]
                rgb_blk = blk[:, :, :, :, :3]
                w_blk = a_blk + 1e-3
                rgb_next = np.sum(rgb_blk * w_blk[..., None], axis=(1, 3)) / np.sum(w_blk, axis=(1, 3))[..., None]
                a_next = np.clip(np.round(np.mean(a_blk, axis=(1, 3))), 0.0, 255.0)
                rgb_next = np.where((a_next == 0.0)[..., None], mist, np.clip(rgb_next, 0.0, 255.0))
                cur_f = np.concatenate([rgb_next, a_next[..., None]], axis=2)
                cur = Image.fromarray(np.clip(np.round(cur_f), 0, 255).astype(np.uint8), "RGBA")
            else:
                cur = img_rgba.resize((nw, nh), Image.Resampling.LANCZOS)
            cw, ch = nw, nh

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
    normal_image_name: str | None = None,
):
    """
    Writes an exact CoD2 1.3 binary material file matching retail converter.exe output:
    - 'world' / 'world_opaque': phong_replace (verified 1:1 against mtl_zpam_birthday_poster, 190 B)
    - 'world_blend':            phong_blend   (verified 1:1 against a_training_target, 178 B)
    - '2d':                     2d            (verified 1:1 against radar_mp_burgundy, 128 B)
    - samplerState:             0x30 (clamp U|V, default filter) when clamp=True else 0x00
    - normal_image_name:        optional custom DXT5 normalMap image name (semantic=3); defaults to $identitynormalmap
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
            "<ii hh bbbb i BBH I hh iii II hh iii",
            name_ofs, img_ofs,
            0, 0,
            0, 27, 1, 1,
            0,
            0, 0, 32,
            0,
            tex_scale[0], tex_scale[1],
            0, surface_flags, contents,
            0x28128965, 0x00000004,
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
        if normal_image_name:
            assert len(f"images/{normal_image_name}.iwi".encode("ascii")) < 64, (
                f"CoD2 1.3 normalMap path >= 64 bytes: images/{normal_image_name}.iwi"
            )
            ident_b = normal_image_name.encode("ascii") + b"\x00"
        else:
            ident_b = b"$identitynormalmap\x00"

        tex_ofs = 68
        tech_ofs = tex_ofs + 24  # 92 (2 * 12 bytes)
        name_ofs = tech_ofs + len(techset)
        img_ofs = name_ofs + len(m_name_b)
        cmap_ofs = img_ofs + len(img_b)
        nmap_ofs = cmap_ofs + len(cmap_b)
        ident_ofs = nmap_ofs + len(nmap_b)

        if is_blend:
            # Retail-verified phong_blend (a_training_target):
            # +0x0c=(3,28,1,1), +0x14=(0,2,32), +0x18=4, +0x2c=(0x28128965, 0x00000004)
            sort_key = 28
            b14_0, b14_1, h16_tool = 0, 2, 32
            u18_flags = 4
            state0, state1 = 0x28128965, 0x00000004
        else:
            # Retail-verified phong_replace (mtl_zpam_birthday_poster):
            # +0x0c=(3,3,1,1), +0x14=(0,0,16), +0x18=0, +0x2c=(0x28128812, 0x00000005)
            sort_key = 3
            b14_0, b14_1, h16_tool = 0, 0, 16
            u18_flags = 0
            state0, state1 = 0x28128812, 0x00000005

        if cull_none:
            # mtlCullFace mask 0xC000: 0x4000 = None (two-sided hanging cloth banners), 0x8000 = Back
            state0 = (state0 & ~0xC000) | 0x4000

        hdr = struct.pack(
            "<ii hh bbbb i BBH I hh iii II hh iii",
            name_ofs, img_ofs,
            0, 0,
            3, sort_key, 1, 1,
            0,
            b14_0, b14_1, h16_tool,
            u18_flags,
            tex_scale[0], tex_scale[1],
            0, surface_flags, contents,
            state0, state1,
            2, 0,
            tech_ofs, tex_ofs, tech_ofs,
        )
        tex_def0 = struct.pack("<iBBBBi", cmap_ofs, sampler_state, 2, 0, 0, img_ofs)
        tex_def1 = struct.pack("<iBBBBi", nmap_ofs, sampler_state if normal_image_name else 0x00, 3, 0, 0, ident_ofs)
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
# UNIFIED 360° EYE-LEVEL (0° PITCH, 1:1 ASPECT) PAINTERLY COD2 HORIZON PANORAMA
# =============================================================================
def _periodic_1d_fbm(
    n: int,
    seed: int,
    freqs: tuple[int, ...] = (4, 8, 16, 32, 64, 128),
    weights: tuple[float, ...] = (0.36, 0.26, 0.18, 0.11, 0.06, 0.03),
    ridged: bool = False,
) -> np.ndarray:
    """100% periodic 1D multi-octave fBm (or ridged multifractal) over n angular samples in [0, 1]."""
    rng = np.random.default_rng(seed)
    xx = np.arange(n, dtype=np.float32)
    acc = np.zeros(n, dtype=np.float32)
    w_sum = 0.0
    for freq, wt in zip(freqs, weights):
        g = max(2, int(freq))
        ctrl = rng.uniform(0.0, 1.0, g).astype(np.float32)
        fx = (xx / n) * g
        i0 = np.floor(fx).astype(np.int32) % g
        i1 = (i0 + 1) % g
        t = fx - np.floor(fx)
        t = t * t * (3.0 - 2.0 * t)
        val = ctrl[i0] * (1.0 - t) + ctrl[i1] * t
        if ridged:
            val = 1.0 - np.abs(2.0 * val - 1.0)
            val = val * val
        acc += wt * val
        w_sum += wt
    return np.clip(acc / max(1e-6, w_sum), 0.0, 1.0)


def _periodic_fbm_aniso(
    h: int,
    w: int,
    seed: int,
    specs: tuple[tuple[int, int, float], ...],
    ridged: bool = False,
) -> np.ndarray:
    """Fast 2D periodic multi-octave fBm with explicit (gw_theta, gh_z, weight) anisotropic octaves."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    w_sum = 0.0
    for gw_in, gh_in, wt in specs:
        gw = max(2, min(w, int(gw_in)))
        gh = max(2, min(h, int(gh_in)))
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
        val = (
            (grid[iy0, ix0] * (1.0 - tx) + grid[iy0, ix1] * tx) * (1.0 - ty)
            + (grid[iy1, ix0] * (1.0 - tx) + grid[iy1, ix1] * tx) * ty
        )
        if ridged:
            val = 1.0 - np.abs(2.0 * val - 1.0)
        acc += wt * val
        w_sum += wt
    return np.clip(acc / max(1e-6, w_sum), 0.0, 1.0)


def _ang_diff_deg(th: np.ndarray, center_deg: float) -> np.ndarray:
    """Signed shortest angular difference in [-180, +180) degrees (strictly periodic mod 360)."""
    return ((th - center_deg + 180.0) % 360.0) - 180.0


def _ang_window(th: np.ndarray, center_deg: float, half_flat_deg: float, feather_deg: float) -> np.ndarray:
    """Smooth raised-cosine angular window on the 360° circle."""
    d = np.abs(_ang_diff_deg(th, center_deg))
    t = np.clip((d - half_flat_deg) / max(1e-4, feather_deg), 0.0, 1.0)
    return 0.5 * (1.0 + np.cos(np.pi * t))


def _ang_gauss(th: np.ndarray, center_deg: float, sigma_deg: float) -> np.ndarray:
    d = _ang_diff_deg(th, center_deg)
    return np.exp(-0.5 * (d / max(1e-4, sigma_deg)) ** 2)


def composite_vista_over_sky_toujane(img_rgba: Image.Image, panel_name: str) -> Image.Image:
    """Composites an RGBA horizon slice cleanly over the sunny sky_toujane lower-sky gradient for .jpg preview."""
    arr = np.asarray(img_rgba.convert("RGBA"), dtype=np.float32)
    h, w, _ = arr.shape
    panel_starts = {
        "budavar_vista_east":   45.0,
        "budavar_vista_south": -45.0,
        "budavar_vista_west": -135.0,
        "budavar_vista_north": -225.0,
    }
    th0 = panel_starts.get(panel_name, 45.0)
    th_deg = th0 - 90.0 * (np.arange(w, dtype=np.float32) / max(1, w - 1))
    # Subtle warm solar azimuth brightening toward 118° ESE (polar -28°)
    sun_glow = np.exp(-0.5 * (_ang_diff_deg(th_deg, -28.0) / 52.0) ** 2)[None, :, None]

    yy = np.arange(h, dtype=np.float32)[:, None, None]
    # Vertical lower-sky gradient from sunny cerulean top (y=0) to warm horizon mist (198,218,238) at horizon (y~320)
    t_v = np.clip(yy / (315.0 * h / 512.0), 0.0, 1.0) ** 0.76
    sky_top = np.array([142.0, 182.0, 230.0], dtype=np.float32)[None, None, :]
    sky_hor = np.array(HORIZON_MIST_RGB, dtype=np.float32)[None, None, :]
    sky_bg = (1.0 - t_v) * sky_top + t_v * sky_hor
    sky_bg = sky_bg + sun_glow * (1.0 - 0.45 * t_v) * np.array([14.0, 12.0, 6.0], dtype=np.float32)[None, None, :]

    a_norm = arr[:, :, 3:4] / 255.0
    comp = a_norm * arr[:, :, :3] + (1.0 - a_norm) * sky_bg
    return Image.fromarray(np.clip(np.round(comp), 0, 255).astype(np.uint8), "RGB")


def build_seamless_horizon_vistas() -> dict[str, Image.Image]:
    """
    Synthesizes a single continuous periodic 4096x512 RGBA eye-level (0° pitch, 1:1 world aspect)
    1943 Budapest CoD2 painterly horizon panorama covering θ ∈ [+45° .. -315°] clockwise
    (R = 4450u, Z_world ∈ [-440 .. +760], 1200u height -> 1 px ≈ 6.83u × 2.34u),
    and slices it into 4 × 1024x512 clamped panels with exact boundary column identity (0.000 px seam).
    """
    W, H = 4096, 512
    x_idx = np.arange(W, dtype=np.float32)
    y_idx = np.arange(H, dtype=np.float32)

    # Polar angle θ: +45° (NE) -> 0° (E, Pest) -> -90° (S) -> -180° (W, Buda Hills) -> -270°/+90° (N) -> -315°/+45°
    th_deg = 45.0 - 360.0 * (x_idx / W)
    th_rad = np.deg2rad(th_deg)

    # World Z elevation mapped linearly onto [760 .. -440] (1200u total height)
    z_col = 760.0 - (y_idx / (H - 1.0)) * 1200.0
    Z = z_col[:, None]          # (512, 1)

    # Sun direction in 3D world space: compass azimuth 118° ESE => polar θ_sun = -28°, elevation 46°
    th_sun_rad = np.deg2rad(-28.0)
    el_sun_rad = np.deg2rad(46.0)
    L_sun = (
        float(np.cos(el_sun_rad) * np.cos(th_sun_rad)),
        float(np.cos(el_sun_rad) * np.sin(th_sun_rad)),
        float(np.sin(el_sun_rad)),
    )
    sun_az_warmth = (0.5 + 0.5 * np.cos(th_rad - th_sun_rad))[None, :]  # (1, 4096)

    MIST_LOWER = np.array([196.0, 216.0, 236.0], dtype=np.float32)
    MIST_CREST = np.array(HORIZON_MIST_RGB, dtype=np.float32)  # (198, 218, 238)

    # -------------------------------------------------------------------------
    # 1. PERIODIC MULTI-OCTAVE 1D RIDGE PROFILES & 2D PAINTERLY RELIEF FIELDS
    # -------------------------------------------------------------------------
    n1_far_smooth = _periodic_1d_fbm(W, seed=501, freqs=(6, 12, 24, 48), weights=(0.45, 0.30, 0.16, 0.09), ridged=False)
    n1_far_ridge  = _periodic_1d_fbm(W, seed=502, freqs=(10, 22, 44, 88, 176), weights=(0.38, 0.28, 0.18, 0.10, 0.06), ridged=True)
    n1_mid_ridge  = _periodic_1d_fbm(W, seed=503, freqs=(9, 18, 36, 72, 144, 288), weights=(0.34, 0.26, 0.18, 0.12, 0.06, 0.04), ridged=True)
    n1_mid_smooth = _periodic_1d_fbm(W, seed=504, freqs=(5, 11, 23, 46), weights=(0.44, 0.30, 0.16, 0.10), ridged=False)
    n1_fg_ridge   = _periodic_1d_fbm(W, seed=505, freqs=(12, 24, 48, 96, 192), weights=(0.35, 0.27, 0.18, 0.12, 0.08), ridged=True)
    n1_treetops   = _periodic_1d_fbm(W, seed=506, freqs=(128, 256, 512, 1024), weights=(0.35, 0.30, 0.20, 0.15), ridged=False)

    # Anisotropic 2D terrain relief, forest canopy clumps, and limestone strata (world-aspect tuned: 1px = 6.83u x 2.34u)
    f2_mtn_macro  = _periodic_fbm_aniso(H, W, seed=510, specs=((32, 10, 0.42), (64, 20, 0.30), (128, 40, 0.18), (256, 80, 0.10)), ridged=True)
    f2_canopy     = _periodic_fbm_aniso(H, W, seed=511, specs=((128, 36, 0.34), (256, 72, 0.28), (512, 144, 0.22), (1024, 256, 0.16)), ridged=False)
    f2_pine_spire = _periodic_fbm_aniso(H, W, seed=512, specs=((384, 48, 0.45), (768, 96, 0.35), (1536, 160, 0.20)), ridged=False)
    f2_clearings  = _periodic_fbm_aniso(H, W, seed=513, specs=((48, 16, 0.50), (96, 32, 0.32), (192, 64, 0.18)), ridged=False)
    f2_strata     = _periodic_fbm_aniso(H, W, seed=514, specs=((64, 128, 0.45), (128, 220, 0.35), (256, 320, 0.20)), ridged=False)

    def compute_directional_sun(relief_u: np.ndarray, slope_tilt_z: float = 0.38) -> np.ndarray:
        """Computes exact 3D world-space N·L directional sunlight from 118° ESE on the cylindrical backdrop."""
        dh_dx = 0.5 * (np.roll(relief_u, -1, axis=1) - np.roll(relief_u, 1, axis=1)) / 6.826
        dh_dy = 0.5 * (np.roll(relief_u, -1, axis=0) - np.roll(relief_u, 1, axis=0)) / 2.348
        cos_t = np.cos(th_rad)[None, :]
        sin_t = np.sin(th_rad)[None, :]
        # Inward base normal (-cos θ, -sin θ, tilt) perturbed by tangential & vertical height gradients
        nx = -cos_t - dh_dx * sin_t
        ny = -sin_t + dh_dx * cos_t
        nz = slope_tilt_z + dh_dy
        inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
        ndotl = (nx * L_sun[0] + ny * L_sun[1] + nz * L_sun[2]) * inv_len
        return np.clip(ndotl, 0.0, 1.0)

    ndotl_far = compute_directional_sun(95.0 * f2_mtn_macro + 28.0 * f2_canopy, slope_tilt_z=0.44)
    ndotl_mid = compute_directional_sun(115.0 * f2_mtn_macro + 42.0 * f2_canopy + 22.0 * f2_strata, slope_tilt_z=0.38)
    ndotl_fg  = compute_directional_sun(85.0 * f2_mtn_macro + 55.0 * f2_canopy + 26.0 * f2_pine_spire, slope_tilt_z=0.34)

    # -------------------------------------------------------------------------
    # 2. CONTINUOUS 360° MOUNTAIN & HILL CREST PROFILES (Z_world units)
    # -------------------------------------------------------------------------
    # A) Far Outer Horizon Crest Z_far(θ):
    #    - East (+45°..-45°): Soft rolling Gödöllő Hills (Z = +58 .. +152)
    #    - SSE (-48°..-68°): Low hazy river-plain horizon swell (Z = +56 .. +72) behind Danube bend
    #    - South (-68°..-135°): Tétényi-fennsík & Budaörs distant crest (Z = +110 .. +235)
    #    - West (-135°..-225°): Towering misty-blue Pilis & Nagy-Kopasz Range 3 (Z = +235 .. +486)
    #    - North (-225°..-285° / +135°..+75°): Pilis / Nagy-Kevély & Kis-Kevély (Z = +210 .. +338)
    #    - NNE (+75°..+45°): Börzsöny & Naszály across the Óbuda Danube bend (Z = +92 .. +232)
    z_godollo = (
        60.0
        + 56.0 * _ang_window(th_deg, 4.0, 18.0, 26.0)
        + 22.0 * _ang_gauss(th_deg, 17.0, 10.0)
        + 16.0 * _ang_gauss(th_deg, -16.0, 11.0)
        + 24.0 * (n1_far_smooth - 0.45)
        + 10.0 * (n1_far_ridge - 0.5)
    )
    z_south_far = (
        58.0
        + 84.0 * _ang_window(th_deg, -104.0, 18.0, 22.0)
        + 68.0 * _ang_window(th_deg, -124.0, 10.0, 18.0)
        + 26.0 * (n1_far_ridge - 0.4) * _ang_window(th_deg, -110.0, 24.0, 18.0)
    )
    z_pilis_far = (
        60.0
        + 285.0 * _ang_window(th_deg, -184.0, 32.0, 38.0)
        + 92.0  * _ang_gauss(th_deg, -173.0, 11.5)   # Nagy-Kopasz summit (~+475..+488)
        + 76.0  * _ang_gauss(th_deg, -203.0, 10.5)   # Nagy-Szénás / Kutya-hegy (~+455)
        + 42.0  * _ang_gauss(th_deg, -151.0, 9.5)    # Budakeszi / János-hegy backdrop shoulder
        - 38.0  * _ang_gauss(th_deg, -188.5, 6.0)    # Natural Pilis saddle pass
        + (64.0 * (n1_far_ridge - 0.35) + 26.0 * (n1_far_smooth - 0.5)) * _ang_window(th_deg, -186.0, 42.0, 34.0)
    )
    z_north_far = (
        60.0
        + 196.0 * _ang_window(th_deg, -250.0, 16.0, 24.0)  # Nagy-Kevély & Ezüst-Kevély (+110°)
        + 48.0  * _ang_gauss(th_deg, -258.0, 8.5)          # Kevély sharp asymmetric peak (~+335)
        + 126.0 * _ang_gauss(th_deg, 67.5, 9.5)            # Distant Börzsöny behind Danube Bend (~+225)
        + 98.0  * _ang_gauss(th_deg, 51.5, 7.5)            # Naszály massif above Vác (~+188)
        + 36.0  * (n1_far_ridge - 0.4) * _ang_window(th_deg, -268.0, 36.0, 26.0)
    )
    Z_far = np.clip(np.maximum.reduce([z_godollo, z_south_far, z_pilis_far, z_north_far]), 54.0, 488.0)

    # B) Midground Range 2 Crest Z_mid(θ):
    #    - South (-67°..-136°): Sunlit Tétényi-fennsík & Budaörs barren dolomite crags (Z = +65 .. +234)
    #    - West (-136°..-225°): Slate-green Hárs-hegy / Hűvösvölgy / Széchenyi-hegy (Z = +215 .. +348, below Pilis!)
    #    - North (-225°..-286° / +135°..+74°): Hármashatár-hegy & Mátyás-hegy sloping down to Óbuda Danube bend!
    w_mid_active = _ang_window(th_deg, -176.0, 88.0, 24.0)  # active across [-64° .. -288°] (+72°)
    z_mid_raw = (
        -120.0
        + 238.0 * _ang_window(th_deg, -94.0, 14.0, 18.0)    # Tétényi-fennsík rolling limestone plateau (~+145)
        + 108.0 * _ang_window(th_deg, -121.0, 12.0, 15.0)   # Budaörsi-kopárok / Odvas-hegy crags (~+215..+234)
        + 382.0 * _ang_window(th_deg, -182.0, 34.0, 26.0)   # West Midground Buda Hills (~+265..+345)
        - 58.0  * _ang_gauss(th_deg, -165.0, 6.5)           # Hűvösvölgy / Zugliget saddle revealing Far Pilis!
        - 52.0  * _ang_gauss(th_deg, -201.0, 6.5)           # Solymár valley saddle revealing Far Nagy-Szénás!
        + 365.0 * _ang_window(th_deg, -248.0, 16.0, 20.0)   # Hármashatár-hegy massif (~+275..+315)
        + 42.0  * _ang_gauss(th_deg, -243.0, 7.5)           # Hármashatár summit dome
        + 54.0  * (n1_mid_ridge - 0.42)
        + 24.0  * (n1_mid_smooth - 0.5)
        + 5.5   * (n1_treetops - 0.5)
    )
    # Keep West/NW midground cleanly below Z_far except in Budaörs/Tétény where midground crags form the dramatic rim
    budaors_rim_w = _ang_window(th_deg, -104.0, 24.0, 14.0)
    z_mid_cap = budaors_rim_w * (Z_far + 6.0) + (1.0 - budaors_rim_w) * (Z_far - 42.0)
    Z_mid = np.where(w_mid_active > 0.01, -450.0 + w_mid_active * (np.minimum(z_mid_raw, z_mid_cap) + 450.0), -500.0)

    # C) Foreground Foothill Range 1 Crest Z_fg(θ):
    #    - Olive-pine forested Buda foothills (-116° .. -276°) with sunlit meadow clearings & pine treetop crest
    w_fg_active = _ang_window(th_deg, -195.0, 58.0, 24.0)  # active across [-113° .. -277°] (+83°)
    z_fg_raw = (
        -80.0
        + 246.0 * _ang_window(th_deg, -192.0, 46.0, 24.0)
        + 36.0  * _ang_gauss(th_deg, -156.0, 9.0)
        + 38.0  * _ang_gauss(th_deg, -218.0, 10.0)
        - 36.0  * _ang_gauss(th_deg, -184.0, 7.5)
        + 42.0  * (n1_fg_ridge - 0.45)
        + 9.5   * (n1_treetops - 0.5)
    )
    Z_fg = np.where(w_fg_active > 0.01, -450.0 + w_fg_active * (np.minimum(z_fg_raw, Z_mid - 48.0) + 450.0), -500.0)

    # Overall continuous 360° topmost opaque skyline silhouette Z_skyline(θ)
    Z_skyline = np.maximum.reduce([Z_far, Z_mid, Z_fg])

    # -------------------------------------------------------------------------
    # 3. RENDER LAYER A: FAR BACKGROUND HILLS (Gödöllő, Pilis Range 3, Kevélyek, Börzsöny, Naszály)
    # -------------------------------------------------------------------------
    canvas = np.broadcast_to(MIST_CREST[None, None, :], (H, W, 3)).copy()

    # Vertical depth below far crest (0 at crest -> 1 deep down)
    d_far = np.clip((Z_far[None, :] - Z) / 260.0, 0.0, 1.0)
    # East Gödöllő & North Börzsöny/Naszály have slightly warmer lavender-blue atmospheric tint; West Pilis has deep slate-cerulean
    east_lav_w = np.maximum(_ang_window(th_deg, 5.0, 38.0, 24.0), _ang_window(th_deg, 62.0, 16.0, 16.0))[None, :]

    far_shd_west = np.array([134.0, 158.0, 192.0], dtype=np.float32)[None, None, :]
    far_sun_west = np.array([166.0, 188.0, 214.0], dtype=np.float32)[None, None, :]
    far_shd_east = np.array([150.0, 168.0, 198.0], dtype=np.float32)[None, None, :]
    far_sun_east = np.array([178.0, 194.0, 218.0], dtype=np.float32)[None, None, :]

    far_shd = (1.0 - east_lav_w[:, :, None]) * far_shd_west + east_lav_w[:, :, None] * far_shd_east
    far_sun = (1.0 - east_lav_w[:, :, None]) * far_sun_west + east_lav_w[:, :, None] * far_sun_east

    s_far = np.clip(0.25 + 0.85 * ndotl_far + 0.12 * (f2_canopy - 0.5), 0.0, 1.0)[:, :, None]
    rgb_far = (1.0 - s_far) * far_shd + s_far * far_sun
    # Atmospheric haze thickens near the distant skyline crest and in valley bases
    haze_far = np.clip(0.26 + 0.34 * (1.0 - d_far) ** 1.5 + 0.16 * east_lav_w + 0.08 * sun_az_warmth, 0.0, 0.82)[:, :, None]
    rgb_far = (1.0 - haze_far) * rgb_far + haze_far * MIST_LOWER[None, None, :]
    canvas = rgb_far

    # -------------------------------------------------------------------------
    # 4. RENDER LAYER B: MIDGROUND RANGE 2 (Tétény/Budaörs Dolomite Crags, West Slate-Green, Hármashatár-hegy)
    # -------------------------------------------------------------------------
    # Soft valley mist pocket sitting right above Z_mid to separate Range 2 from Far Range 3!
    valley_mist_mid = np.exp(-np.maximum(0.0, Z - Z_mid[None, :]) / 32.0) * (Z_mid[None, :] > -350.0) * 0.34
    canvas = (1.0 - valley_mist_mid[:, :, None]) * canvas + valley_mist_mid[:, :, None] * MIST_LOWER[None, None, :]

    # Budaörs & Tétény limestone crags (-72°..-136°) + Mátyás-hegy/Hármashatár quarry cliffs (-246°..-264°)
    crag_zone = (
        0.88 * _ang_window(th_deg, -118.0, 14.0, 16.0)
        + 0.46 * _ang_window(th_deg, -88.0, 12.0, 14.0)
        + 0.52 * _ang_gauss(th_deg, -252.0, 7.5)
    )[None, :]
    d_mid = np.clip((Z_mid[None, :] - Z) / 220.0, 0.0, 1.0)
    # Stratified dolomite rock outcrops appear near upper cliffs and steep ridge ribs
    strata_band = 0.5 + 0.5 * np.sin((Z / 16.0) * np.pi + 4.2 * f2_strata + 2.0 * f2_mtn_macro)
    rock_mask = np.clip(
        crag_zone * (0.38 + 0.55 * (1.0 - d_mid) + 0.45 * (f2_mtn_macro - 0.42) + 0.22 * strata_band) - 0.32,
        0.0, 1.0,
    )[:, :, None]

    # Midground slate-emerald forest palette
    mid_for_shd = np.array([78.0, 104.0, 108.0], dtype=np.float32)[None, None, :]
    mid_for_sun = np.array([120.0, 148.0, 118.0], dtype=np.float32)[None, None, :]
    # Sunlit Budaörs white-gold dolomite crag palette
    mid_rock_shd = np.array([132.0, 146.0, 172.0], dtype=np.float32)[None, None, :]
    mid_rock_sun = np.array([214.0, 202.0, 176.0], dtype=np.float32)[None, None, :]

    s_mid = np.clip(0.20 + 0.92 * ndotl_mid + 0.16 * (f2_canopy - 0.5), 0.0, 1.0)[:, :, None]
    rgb_mid_for  = (1.0 - s_mid) * mid_for_shd + s_mid * mid_for_sun
    rgb_mid_rock = (1.0 - s_mid) * mid_rock_shd + s_mid * mid_rock_sun * (0.90 + 0.14 * strata_band[:, :, None])
    rgb_mid = (1.0 - rock_mask) * rgb_mid_for + rock_mask * rgb_mid_rock

    haze_mid = np.clip(0.22 + 0.22 * (1.0 - d_mid) ** 1.4 + 0.07 * sun_az_warmth, 0.0, 0.62)[:, :, None]
    rgb_mid = (1.0 - haze_mid) * rgb_mid + haze_mid * MIST_LOWER[None, None, :]

    # Anti-aliased 1.8px soft ridge blend along Z_mid
    cov_mid = np.clip((Z_mid[None, :] - Z) / 4.2 + 0.5, 0.0, 1.0) * (Z_mid[None, :] > -435.0)
    canvas = (1.0 - cov_mid[:, :, None]) * canvas + cov_mid[:, :, None] * rgb_mid

    # -------------------------------------------------------------------------
    # 5. RENDER LAYER C: FOREGROUND RANGE 1 (Olive-Pine Forest, Sunlit Meadow Clearings & Villa Specks)
    # -------------------------------------------------------------------------
    valley_mist_fg = np.exp(-np.maximum(0.0, Z - Z_fg[None, :]) / 26.0) * (Z_fg[None, :] > -350.0) * 0.26
    canvas = (1.0 - valley_mist_fg[:, :, None]) * canvas + valley_mist_fg[:, :, None] * MIST_LOWER[None, None, :]

    d_fg = np.clip((Z_fg[None, :] - Z) / 260.0, 0.0, 1.0)
    fg_shd = np.array([58.0, 84.0, 54.0], dtype=np.float32)[None, None, :]
    fg_sun = np.array([104.0, 134.0, 76.0], dtype=np.float32)[None, None, :]
    fg_meadow = np.array([142.0, 158.0, 88.0], dtype=np.float32)[None, None, :]

    s_fg = np.clip(0.18 + 0.95 * ndotl_fg + 0.22 * (f2_pine_spire - 0.5) + 0.14 * (f2_canopy - 0.5), 0.0, 1.0)[:, :, None]
    rgb_fg = (1.0 - s_fg) * fg_shd + s_fg * fg_sun

    # Sunlit grassy clearing patches on mid-slopes (with subtle tree-edge shadow rim at top of clearing)
    clearing_raw = f2_clearings - 0.60 + 0.08 * ndotl_fg
    clearing_mask = np.clip(clearing_raw / 0.11, 0.0, 1.0) * np.clip(d_fg * 3.0, 0.0, 1.0) * np.clip((420.0 + Z) / 140.0, 0.0, 1.0)
    rgb_fg = (1.0 - 0.78 * clearing_mask[:, :, None]) * rgb_fg + (0.78 * clearing_mask[:, :, None]) * (fg_meadow * (0.75 + 0.35 * s_fg))

    # Subtle 1943 Buda hillside villa specks (terracotta roofs & cream walls nestled in lower foothills Z ∈ [-360..-150])
    villa_band = np.clip((Z - (-370.0)) / 40.0, 0.0, 1.0) * np.clip((-130.0 - Z) / 50.0, 0.0, 1.0)
    villa_noise = _periodic_fbm_aniso(H, W, seed=520, specs=((512, 128, 0.6), (1024, 256, 0.4)), ridged=False)
    villa_speck = (villa_noise > 0.855).astype(np.float32) * villa_band * (clearing_mask < 0.4)
    villa_col = np.where((f2_canopy[:, :, None] > 0.5), np.array([174.0, 96.0, 68.0])[None, None, :], np.array([212.0, 198.0, 166.0])[None, None, :])
    rgb_fg = (1.0 - 0.75 * villa_speck[:, :, None]) * rgb_fg + (0.75 * villa_speck[:, :, None]) * villa_col

    # Ground base blend into Sector 0's budavar_park_grass (RGB ~ 84, 122, 58) at Z = -440..-360
    t_base_grass = np.clip((-350.0 - Z) / 90.0, 0.0, 1.0)[:, :, None]
    grass_base = np.array([82.0, 120.0, 58.0], dtype=np.float32)[None, None, :] * (0.88 + 0.24 * f2_canopy[:, :, None])
    rgb_fg = (1.0 - 0.65 * t_base_grass) * rgb_fg + (0.65 * t_base_grass) * grass_base

    haze_fg = np.clip(0.11 + 0.14 * (1.0 - d_fg), 0.0, 0.32)[:, :, None]
    rgb_fg = (1.0 - haze_fg) * rgb_fg + haze_fg * MIST_LOWER[None, None, :]

    cov_fg = np.clip((Z_fg[None, :] - Z) / 3.6 + 0.5, 0.0, 1.0) * (Z_fg[None, :] > -435.0)
    canvas = (1.0 - cov_fg[:, :, None]) * canvas + cov_fg[:, :, None] * rgb_fg

    # -------------------------------------------------------------------------
    # 6. RENDER LAYER D: TRUE 0° EYE-LEVEL LOWLAND PERSPECTIVE CARPET (Z ∈ [-440 .. +46])
    #    - East Outer-Pest 1943 Haussmannian Rooftops, Boulevard Trees, Spires & Stacks
    #    - North Óbuda Historic Suburb (+70°..+88°) & South Csepel River Plain (-45°..-84°)
    #    - Exact Sunlit Danube S-Bend Continuations at +50°..+70° (NNE) & -52°..-70° (SSE)
    # -------------------------------------------------------------------------
    Z_hor_plain = 13.0 + 3.5 * (n1_far_smooth - 0.5)  # True 0° eye-level lowland horizon (~Z = +12..+15)
    t_hor = np.clip((Z - (-440.0)) / (Z_hor_plain[None, :] - (-440.0)), 0.0, 1.0)  # 0 at base -> 1 at horizon
    in_plain = np.clip((Z_hor_plain[None, :] - Z) / 3.2 + 0.5, 0.0, 1.0)

    # Lowland azimuthal coverage: active across East, NNE Danube/Óbuda (+88°), and SSE Danube/Csepel (-82°)
    # Smoothly yields to the West/NW/SW Buda Hills where Z_fg / Z_mid rise from the valley floor
    lowland_az_w = np.clip(
        _ang_window(th_deg, 2.0, 74.0, 16.0),  # covers [+76° .. -72°] at full strength, feathering out to [+92° .. -88°]
        0.0, 1.0,
    )[None, :]

    # Exact projective perspective foreshortening along vertical rows (1/dz integrated -> horizontal street courses!)
    persp_scale = 1.0 / (1.0 - 0.87 * np.minimum(t_hor, 0.992))
    v_persp = np.cumsum(persp_scale[:, 0]) * 0.24  # 1D vertical perspective row phase
    V_P = v_persp[:, None]

    # Periodic multi-scale urban block textures for 1943 Outer-Pest & Óbuda
    u_blk1 = _periodic_fbm_aniso(H, W, seed=530, specs=((256, 64, 0.5), (512, 128, 0.5)), ridged=False)
    u_blk2 = _periodic_fbm_aniso(H, W, seed=531, specs=((1024, 192, 0.55), (2048, 256, 0.45)), ridged=False)

    # Horizontal perspective building courses (roof pitch top -> sunlit facade strip -> courtyard shadow)
    course_phase = np.mod(V_P + 2.4 * u_blk1 + 0.9 * u_blk2, 1.0)
    blk_col_phase = np.mod((x_idx[None, :] / W) * 320.0 * (0.65 + 0.55 * t_hor) + 3.1 * u_blk1, 1.0)
    is_roof = (course_phase < 0.54).astype(np.float32)
    is_facade = ((course_phase >= 0.54) & (course_phase < 0.84)).astype(np.float32)
    is_courtyard = (course_phase >= 0.84).astype(np.float32)
    street_gap = (blk_col_phase < 0.11).astype(np.float32)

    # 1943 Haussmannian roof varieties: terracotta clay (majority), weathered slate/copper, sunlit limestone/ochre walls
    roof_terra  = np.array([168.0,  90.0,  64.0], dtype=np.float32)[None, None, :] * (0.86 + 0.28 * u_blk2[:, :, None])
    roof_slate  = np.array([ 86.0, 108.0, 108.0], dtype=np.float32)[None, None, :] * (0.88 + 0.24 * u_blk2[:, :, None])
    facade_col  = np.array([204.0, 184.0, 144.0], dtype=np.float32)[None, None, :] * (0.85 + 0.26 * u_blk1[:, :, None])
    shadow_col  = np.array([ 78.0,  74.0,  76.0], dtype=np.float32)[None, None, :]

    slate_sel = (u_blk1 > 0.66).astype(np.float32)[:, :, None]
    roof_mix = (1.0 - slate_sel) * roof_terra + slate_sel * roof_slate
    urban_rgb = (
        is_roof[:, :, None] * roof_mix
        + is_facade[:, :, None] * facade_col
        + is_courtyard[:, :, None] * shadow_col
    )
    urban_rgb = (1.0 - 0.55 * street_gap[:, :, None]) * urban_rgb + (0.55 * street_gap[:, :, None]) * shadow_col
    # Micro detail fades smoothly into painterly Impressionist rooftop shimmer at extreme distance (t_hor > 0.65)
    shimmer_avg = 0.52 * roof_terra + 0.20 * roof_slate + 0.28 * facade_col
    urban_detail_fade = np.clip((t_hor - 0.58) / 0.40, 0.0, 0.78)[:, :, None]
    urban_rgb = (1.0 - urban_detail_fade) * urban_rgb + urban_detail_fade * shimmer_avg

    # Green Boulevard Tree Avenues (Andrássy út / Nagykörút) & Városliget City Park Oasis (+9°..+22°)
    varosliget_park = (
        _ang_window(th_deg, 15.5, 4.5, 5.5)[None, :]
        * np.clip((t_hor - 0.30) / 0.14, 0.0, 1.0)
        * np.clip((0.84 - t_hor) / 0.14, 0.0, 1.0)
    )
    avenue_lines = np.clip((np.sin(th_rad[None, :] * 38.0 + t_hor * 9.0 + 3.5 * u_blk1) - 0.78) / 0.22, 0.0, 1.0)
    tree_park_mask = np.clip(0.76 * varosliget_park + 0.48 * avenue_lines * (0.3 + 0.7 * u_blk2), 0.0, 0.88)[:, :, None]
    park_tree_rgb = (
        np.array([76.0, 108.0, 64.0], dtype=np.float32)[None, None, :] * (0.80 + 0.42 * f2_canopy[:, :, None])
    )
    urban_rgb = (1.0 - tree_park_mask) * urban_rgb + tree_park_mask * park_tree_rgb

    # Csepel & Southern Alluvial River Plain (-48° .. -86°): green pastures, golden 1943 farmland & poplar hedgerows
    csepel_rural_w = _ang_window(th_deg, -68.0, 12.0, 10.0)[None, :]
    field_patch = np.mod(V_P * 0.42 + 4.0 * u_blk1, 1.0)
    field_gold = np.array([154.0, 148.0, 88.0], dtype=np.float32)[None, None, :] * (0.88 + 0.22 * u_blk2[:, :, None])
    field_grn  = np.array([ 86.0, 120.0, 64.0], dtype=np.float32)[None, None, :] * (0.86 + 0.26 * f2_canopy[:, :, None])
    hedgerow   = (np.abs(field_patch - 0.5) < 0.07).astype(np.float32)[:, :, None]
    rural_rgb  = np.where((u_blk1[:, :, None] > 0.54), field_gold, field_grn)
    rural_rgb  = (1.0 - 0.65 * hedgerow) * rural_rgb + (0.65 * hedgerow) * np.array([58.0, 84.0, 52.0], dtype=np.float32)[None, None, :]
    # Keep scattered suburban/industrial Csepel roofs near the river & foreground
    rural_mix = np.clip(csepel_rural_w * (0.68 + 0.25 * t_hor), 0.0, 0.88)[:, :, None]
    lowland_rgb = (1.0 - rural_mix) * urban_rgb + rural_mix * rural_rgb

    # Óbuda foothills blend (+75°..+90°): transition Óbuda town blocks into wooded green foothills at t_hor > 0.62
    obuda_hill_merge = _ang_window(th_deg, 83.0, 5.0, 6.0)[None, :] * np.clip((t_hor - 0.52) / 0.30, 0.0, 1.0)
    lowland_rgb = (1.0 - obuda_hill_merge[:, :, None]) * lowland_rgb + obuda_hill_merge[:, :, None] * field_grn

    # -------------------------------------------------------------------------
    # 7. EXACT SUNLIT DANUBE S-BEND CONTINUATIONS (+50°..+70° NNE & -52°..-70° SSE)
    # -------------------------------------------------------------------------
    # North Óbuda / Szentendre Danube Bend (+50° .. +70°, in north panel):
    th_riv_n = 60.0 - 3.4 * np.sin(t_hor * 1.35 * np.pi)
    hw_riv_n = 9.5 * (1.0 - 0.81 * (t_hor ** 0.64))
    d_riv_n = _ang_diff_deg(th_deg[None, :], 0.0)  # wrapped [-180, 180)
    dist_n = np.abs(_ang_diff_deg(d_riv_n, 0.0) - th_riv_n)
    # South Csepel Danube Bend (-52° .. -70°, in south panel):
    th_riv_s = -61.0 + 3.6 * np.sin(t_hor * 1.30 * np.pi)
    hw_riv_s = 9.0 * (1.0 - 0.81 * (t_hor ** 0.64))
    dist_s = np.abs(_ang_diff_deg(d_riv_n, 0.0) - th_riv_s)

    # Soft perspective river channel masks + wooded distant river islets (Óbudai/Szentendrei-sziget & Csepel-sziget tip)
    edge_soft = 0.45 + 0.35 * (1.0 - t_hor)
    water_n = np.clip((hw_riv_n - dist_n) / edge_soft, 0.0, 1.0)
    water_s = np.clip((hw_riv_s - dist_s) / edge_soft, 0.0, 1.0)

    # Wooded North Islet (Óbudai / Szentendrei-sziget, t_hor ∈ [0.22..0.72])
    isl_n_dist = np.abs(_ang_diff_deg(d_riv_n, 0.0) - (th_riv_n + 1.5 * (1.0 - 0.55 * t_hor)))
    isl_n_hw = 0.24 * hw_riv_n * np.sin(np.clip((t_hor - 0.22) / 0.50, 0.0, 1.0) * np.pi)
    islet_n = np.clip((isl_n_hw - isl_n_dist) / 0.32, 0.0, 1.0) * (isl_n_hw > 0.08)

    # Wooded South Islet (Csepel-sziget northern headland splitting main Danube & Soroksári branch, t_hor ∈ [0.18..0.78])
    isl_s_dist = np.abs(_ang_diff_deg(d_riv_n, 0.0) - (th_riv_s + 1.7 * (1.0 - 0.50 * t_hor)))
    isl_s_hw = 0.27 * hw_riv_s * np.sin(np.clip((t_hor - 0.18) / 0.60, 0.0, 1.0) * np.pi)
    islet_s = np.clip((isl_s_hw - isl_s_dist) / 0.32, 0.0, 1.0) * (isl_s_hw > 0.08)

    islet_tot = np.clip(islet_n + islet_s, 0.0, 1.0)
    water_mask = np.clip(water_n + water_s, 0.0, 1.0) * (1.0 - islet_tot) * (Z <= Z_hor_plain[None, :])

    # Soft sandy/stone riverbanks & riparian willow tree lines hugging river margins and islets
    bank_n = np.clip(1.0 - np.abs(dist_n - hw_riv_n) / (0.85 * (1.0 - 0.55 * t_hor)), 0.0, 1.0)
    bank_s = np.clip(1.0 - np.abs(dist_s - hw_riv_s) / (0.85 * (1.0 - 0.55 * t_hor)), 0.0, 1.0)
    bank_ring = np.clip(bank_n + bank_s + islet_tot, 0.0, 1.0) * (1.0 - water_mask)
    riparian_rgb = (
        0.72 * np.array([72.0, 102.0, 62.0], dtype=np.float32)[None, None, :] * (0.82 + 0.36 * f2_canopy[:, :, None])
        + 0.28 * np.array([176.0, 168.0, 144.0], dtype=np.float32)[None, None, :]
    )
    lowland_rgb = (1.0 - 0.82 * bank_ring[:, :, None]) * lowland_rgb + (0.82 * bank_ring[:, :, None]) * riparian_rgb

    # Sunlit Danube water shading: matches Sector 0 budavar_danube_water at Z=-440, Fresnel sky reflection + ESE sun glint!
    rip_wave = 0.5 + 0.5 * np.sin(V_P * 3.4 + x_idx[None, :] * 0.18 + 4.5 * u_blk2)
    water_near = np.array([52.0, 114.0, 140.0], dtype=np.float32)[None, None, :] + 16.0 * (rip_wave[:, :, None] - 0.5)
    water_far  = np.array([158.0, 192.0, 222.0], dtype=np.float32)[None, None, :]
    t_fresnel = (t_hor ** 0.72)[:, :, None]
    water_rgb = (1.0 - t_fresnel) * water_near + t_fresnel * water_far

    # Subtle dark shoreline reflection ribbon right inside the riverbanks
    shore_refl = (
        np.clip(1.0 - np.maximum(0.0, hw_riv_n - dist_n) / (1.3 * (1.0 - 0.6 * t_hor) + 0.15), 0.0, 1.0) * water_n
        + np.clip(1.0 - np.maximum(0.0, hw_riv_s - dist_s) / (1.3 * (1.0 - 0.6 * t_hor) + 0.15), 0.0, 1.0) * water_s
    )
    water_rgb *= (1.0 - 0.24 * np.clip(shore_refl, 0.0, 1.0)[:, :, None])

    # Warm golden-ivory sun-glint water shimmer (strongest toward SSE sun azimuth, crisp silver-gold on NNE)
    glint_sparkle = (np.clip((rip_wave - 0.60) / 0.40, 0.0, 1.0) ** 2.2) * (0.45 + 0.55 * u_blk1)
    glint_az = 0.42 * water_n + 0.95 * water_s
    glint_col = np.array([246.0, 234.0, 198.0], dtype=np.float32)[None, None, :]
    glint_amt = np.clip(glint_sparkle * glint_az * (0.35 + 0.65 * (1.0 - 0.35 * t_hor)), 0.0, 0.72)[:, :, None]
    water_rgb = (1.0 - glint_amt) * water_rgb + glint_amt * glint_col

    lowland_rgb = (1.0 - water_mask[:, :, None]) * lowland_rgb + water_mask[:, :, None] * water_rgb

    # Lowland atmospheric distance haze (increases naturally as ground plane recedes to horizon r -> 40 km!)
    haze_plain = np.clip(0.08 + 0.70 * (t_hor ** 1.65) + 0.06 * sun_az_warmth, 0.0, 0.84)[:, :, None]
    lowland_rgb = (1.0 - haze_plain) * lowland_rgb + haze_plain * MIST_LOWER[None, None, :]

    # Match very bottom 10px (Z = -440..-418) subtly to Sector 0's Pest flagstone / Danube water / Buda grass slabs
    pest_base_w = (_ang_window(th_deg, 0.0, 44.0, 6.0)[None, :] * np.clip((-418.0 - Z) / 22.0, 0.0, 1.0)) * (1.0 - water_mask)
    flag_base = np.array([172.0, 166.0, 152.0], dtype=np.float32)[None, None, :]
    lowland_rgb = (1.0 - 0.38 * pest_base_w[:, :, None]) * lowland_rgb + (0.38 * pest_base_w[:, :, None]) * flag_base

    plain_cov = in_plain * lowland_az_w
    canvas = (1.0 - plain_cov[:, :, None]) * canvas + plain_cov[:, :, None] * lowland_rgb

    # -------------------------------------------------------------------------
    # 8. SUBTLE DISTANT 1943 PEST & ÓBUDA CHURCH SPIRES, CUPOLAS & FACTORY STACKS
    #    (Silhouetted organically in front of hazy Gödöllő Hills, Z tops ∈ [+18 .. +46])
    # -------------------------------------------------------------------------
    # (theta_deg, z_base, z_top, half_w_deg, kind: 'spire' | 'twin' | 'dome' | 'stack')
    distant_landmarks = [
        # Outer-Pest parish churches & Városliget towers
        ( 26.2,  4.0, 34.0, 0.22, "twin"),   # Angyalföld / Szt. Margit twin spires
        ( 15.2,  5.0, 32.0, 0.24, "spire"),  # Városliget Vajdahunyad tower above trees
        (  6.4,  6.0, 38.0, 0.24, "twin"),   # Rózsák tere Neo-Gothic twin spires
        ( -3.8,  5.0, 31.0, 0.30, "dome"),   # Outer Erzsébetváros / Dohány cupola silhouette
        (-11.5,  5.0, 36.0, 0.23, "twin"),   # Józsefváros parish twin towers
        (-21.8,  4.0, 35.0, 0.20, "spire"),  # Ferencváros Bakáts tér spire
        (-31.4,  4.0, 29.0, 0.26, "dome"),   # Nagyvárad tér cupola
        # Óbuda historic spire & 1913 Óbudai Gázgyár towers (+71°..+76°)
        ( 75.4, -8.0, 24.0, 0.22, "spire"),  # Óbuda parish church spire
        ( 71.6, -6.0, 30.0, 0.18, "stack"),  # Óbuda Gasworks water/brick tower
        # 1943 Outer Industrial Belt brick smokestacks (Újpest/Angyalföld NE & Kőbánya/Csepel SE)
        ( 35.8,  6.0, 38.0, 0.13, "stack"),
        ( 40.4,  6.0, 44.0, 0.14, "stack"),  # Újpest Tungsram / power station stack
        ( 44.6,  5.0, 33.0, 0.12, "stack"),
        (-37.2,  5.0, 39.0, 0.13, "stack"),  # Kőbánya brewery / brickworks stack
        (-42.5,  5.0, 43.0, 0.14, "stack"),  # Ferencváros / Weiss Manfréd outer stack
        (-47.4,  4.0, 34.0, 0.12, "stack"),
        (-56.2,  3.0, 31.0, 0.13, "stack"),  # Csepel industrial stack across SSE Danube
    ]
    for lm_th, z_b, z_t, hw_d, lkind in distant_landmarks:
        d_lm = _ang_diff_deg(th_deg, lm_th)[None, :]
        h_frac = np.clip((Z - z_b) / max(1.0, z_t - z_b), 0.0, 1.0)
        in_z = (Z >= z_b) & (Z <= z_t)
        if lkind == "spire":
            prof_w = hw_d * (1.0 - 0.78 * (h_frac ** 0.85))
            mask_lm = np.clip((prof_w - np.abs(d_lm)) / 0.08, 0.0, 1.0) * in_z
            base_c = np.array([104.0, 124.0, 132.0], dtype=np.float32)
        elif lkind == "twin":
            sep = hw_d * 0.85
            w_each = hw_d * 0.48 * (1.0 - 0.76 * (h_frac ** 0.85))
            m1 = np.clip((w_each - np.abs(d_lm - sep)) / 0.07, 0.0, 1.0)
            m2 = np.clip((w_each - np.abs(d_lm + sep)) / 0.07, 0.0, 1.0)
            nave = np.clip((sep - np.abs(d_lm)) / 0.08, 0.0, 1.0) * (h_frac < 0.42)
            mask_lm = np.clip(m1 + m2 + nave, 0.0, 1.0) * in_z
            base_c = np.array([108.0, 126.0, 136.0], dtype=np.float32)
        elif lkind == "dome":
            prof_w = hw_d * np.sqrt(np.maximum(0.0, 1.0 - (h_frac ** 1.6)))
            lantern = np.clip((hw_d * 0.22 - np.abs(d_lm)) / 0.07, 0.0, 1.0) * (h_frac >= 0.78)
            mask_lm = np.clip(np.clip((prof_w - np.abs(d_lm)) / 0.08, 0.0, 1.0) + lantern, 0.0, 1.0) * in_z
            base_c = np.array([98.0, 124.0, 130.0], dtype=np.float32)
        else:  # 'stack'
            prof_w = hw_d * (1.0 - 0.32 * h_frac)
            mask_lm = np.clip((prof_w - np.abs(d_lm)) / 0.07, 0.0, 1.0) * in_z
            base_c = np.array([128.0, 112.0, 116.0], dtype=np.float32)
            # Subtle pale sunlit steam wisp drifting gently right/southward from stack top
            plume_dx = d_lm - 0.45 * np.clip((Z - z_t) / 18.0 + 0.1, 0.0, 1.8)
            plume_dz = (Z - (z_t + 5.0)) / 11.0
            plume = np.exp(-0.5 * ((plume_dx / 0.55) ** 2 + plume_dz ** 2)) * (Z >= z_t - 2.0) * 0.26
            canvas = (1.0 - plume[:, :, None]) * canvas + plume[:, :, None] * np.array([216.0, 226.0, 238.0], dtype=np.float32)[None, None, :]

        # Sunlit left/ESE rim highlight + strong ~62% distant atmospheric perspective haze
        sun_rim = np.where(d_lm > 0.0, 14.0, -8.0)[:, :, None]
        lm_rgb = 0.38 * (base_c[None, None, :] + sun_rim) + 0.62 * MIST_LOWER[None, None, :]
        canvas = (1.0 - mask_lm[:, :, None]) * canvas + mask_lm[:, :, None] * lm_rgb

    # 8b. ATMOSPHERIC PERSPECTIVE: the ring sits ~4450u away -> desaturate 28% and pull 20% toward horizon mist
    lum_c = (0.299 * canvas[:, :, 0] + 0.587 * canvas[:, :, 1] + 0.114 * canvas[:, :, 2])[:, :, None]
    canvas = 0.72 * canvas + 0.28 * lum_c
    canvas = 0.80 * canvas + 0.20 * MIST_LOWER[None, None, :]

    # -------------------------------------------------------------------------
    # 9. SMOOTH DXT5 ALPHA SILHOUETTE DISSOLVE (alpha = 255 -> 0 over 14-22px)
    # -------------------------------------------------------------------------
    # Continuous pixel row of Z_skyline(θ): y = 0 is Z=+760, y = 511 is Z=-440
    y_crest = (760.0 - Z_skyline) / 1200.0 * (H - 1.0)  # (4096,)
    YY = y_idx[:, None]                                  # (512, 1)

    # Below Z_skyline (YY >= y_crest): subtle lower-horizon warm-blue mist (196,216,236) increasing near the crest
    dist_below_px = np.maximum(0.0, YY - y_crest[None, :])
    crest_mist_below = 0.24 * np.exp(-dist_below_px / 24.0) * (YY >= y_crest[None, :])
    canvas = (1.0 - crest_mist_below[:, :, None]) * canvas + crest_mist_below[:, :, None] * MIST_LOWER[None, None, :]

    # Sample the clean crest RGB right inside the opaque ridge (y_crest + 1.5 px) so the feather zone carries
    # the exact underlying ridge hue smoothly into warm horizon haze RGB (198, 218, 238)!
    y_sample_idx = np.clip(np.ceil(y_crest + 1.5).astype(np.int32), 0, H - 1)
    crest_rgb_row = canvas[y_sample_idx, np.arange(W), :][None, :, :]  # (1, 4096, 3)

    # Soft 15.5..20.5 px (within 14-22px!) atmospheric mist transition zone right above Z_skyline(θ)
    feather_px = (16.0 + 4.5 * n1_far_smooth)[None, :]  # ∈ [16.0 .. 20.5] px
    above_px = y_crest[None, :] - YY                     # <= 0 below crest, > 0 above crest

    t_feather = np.clip(above_px / feather_px, 0.0, 1.0)
    # Smooth cosine alpha feather: 255 for YY >= y_crest (t_feather == 0), 255->0 across feather, 0 above!
    alpha_f = np.where(
        above_px <= 0.0,
        255.0,
        np.where(
            above_px >= feather_px,
            0.0,
            255.0 * 0.5 * (1.0 + np.cos(np.pi * t_feather)),
        ),
    )
    alpha_u8 = np.clip(np.round(alpha_f), 0.0, 255.0)

    # Blend RGB across the feather zone into warm horizon mist (198, 218, 238), and lock alpha==0 pixels to (198, 218, 238)
    w_mist_above = np.clip(0.30 + 0.70 * (t_feather ** 0.72), 0.0, 1.0)[:, :, None]
    rgb_feather = (1.0 - w_mist_above) * crest_rgb_row + w_mist_above * MIST_CREST[None, None, :]
    rgb_final = np.where((above_px <= 0.0)[:, :, None], canvas, rgb_feather)
    rgb_final = np.where((alpha_u8 == 0.0)[:, :, None], MIST_CREST[None, None, :], np.clip(rgb_final, 0.0, 255.0))

    pano_rgba = np.concatenate([rgb_final, alpha_u8[:, :, None]], axis=2)  # (512, 4096, 4) float32

    # -------------------------------------------------------------------------
    # 10. SLICE INTO 4 × 1024x512 CLAMPED PANELS WITH EXACT 0.000 PX BOUNDARY MATCH
    # -------------------------------------------------------------------------
    panel_names = [
        "budavar_vista_east",   # [+45° .. -45°]
        "budavar_vista_south",  # [-45° .. -135°]
        "budavar_vista_west",   # [-135° .. -225°]
        "budavar_vista_north",  # [-225° .. -315°]
    ]
    c_grid = np.arange(1024, dtype=np.float32) / 1023.0  # 0.0 at c=0 -> 1.0 at c=1023
    slices_u8 = []
    for q in range(4):
        x_f = (1024.0 * q + 1024.0 * c_grid) % float(W)
        i0 = np.floor(x_f).astype(np.int32) % W
        i1 = (i0 + 1) % W
        frac = (x_f - np.floor(x_f))[None, :, None]  # exact 0.0 at c=0 and c=1023!

        p0 = pano_rgba[:, i0, :]
        p1 = pano_rgba[:, i1, :]
        w0 = (1.0 - frac) * (p0[:, :, 3:4] + 1e-3)
        w1 = frac * (p1[:, :, 3:4] + 1e-3)
        rgb_s = (w0 * p0[:, :, :3] + w1 * p1[:, :, :3]) / (w0 + w1)
        a_s = np.clip(np.round((1.0 - frac) * p0[:, :, 3:4] + frac * p1[:, :, 3:4]), 0.0, 255.0)
        rgb_s = np.where(a_s == 0.0, MIST_CREST[None, None, :], np.clip(np.round(rgb_s), 0.0, 255.0))
        sl = np.concatenate([rgb_s, a_s], axis=2).astype(np.uint8)
        slices_u8.append(sl)

    # Strictly enforce & verify exact boundary column identity across all 4 cyclic seams!
    for q in range(4):
        assert np.array_equal(slices_u8[q][:, 1023, :], slices_u8[(q + 1) % 4][:, 0, :]), (
            f"Boundary column mismatch between slice {q} and {(q + 1) % 4}"
        )

    return {
        mname: Image.fromarray(sl, "RGBA")
        for mname, sl in zip(panel_names, slices_u8)
    }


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


def tex_bronze_patina() -> Image.Image:
    """Seamless cast-bronze statue surface: warm dark bronze, rubbed highlights, verdigris rain streaks."""
    W, H = 512, 512
    n1 = _periodic_fbm(H, W, seed=211)
    n2 = _periodic_fbm(H, W, seed=212, octaves=(8, 16, 32, 64, 128), weights=(0.30, 0.26, 0.20, 0.14, 0.10))
    # Vertical rain-wash streaks (periodic in X, smooth in Y)
    streak = _periodic_fbm_aniso(H, W, seed=213, specs=((64, 4, 0.55), (128, 8, 0.30), (32, 2, 0.15)))
    verd = np.clip((0.55 * streak + 0.45 * n1 - 0.48) / 0.30, 0.0, 1.0) ** 1.4
    rub = np.clip((n2 - 0.62) / 0.25, 0.0, 1.0)
    base = np.stack([88.0 + 30.0 * n1, 66.0 + 20.0 * n1, 44.0 + 12.0 * n1], axis=-1)
    green = np.array([78.0, 124.0, 104.0], dtype=np.float32)
    gold = np.array([156.0, 118.0, 70.0], dtype=np.float32)
    rgb = base * (1.0 - verd[..., None] * 0.78) + green * (verd[..., None] * 0.78)
    rgb = rgb * (1.0 - rub[..., None] * 0.35) + gold * (rub[..., None] * 0.35)
    height = 0.6 * n2 + 0.4 * n1
    ao = 0.80 + 0.20 * n1
    return bake_relief(rgb.astype(np.float32), height * 1.2, strength=0.22, ao=ao)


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


def _sample_periodic_bilinear(field: np.ndarray, py: np.ndarray, px: np.ndarray) -> np.ndarray:
    """Bilinearly samples a 2D periodic float32 field at arbitrary wrapped float coordinates (py, px)."""
    h, w = field.shape
    fx = np.mod(px, float(w))
    fy = np.mod(py, float(h))
    x0 = np.floor(fx).astype(np.int32) % w
    y0 = np.floor(fy).astype(np.int32) % h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)
    return (
        (field[y0, x0] * (1.0 - tx) + field[y0, x1] * tx) * (1.0 - ty)
        + (field[y1, x0] * (1.0 - tx) + field[y1, x1] * tx) * ty
    )


def tex_danube_water() -> Image.Image:
    """
    Photorealistic sunlit Budapest Danube River surface (1024x1024, 100% seamless periodic):
    2-stage domain-warped anisotropic periodic fBm elongated 2x-3x along the Y river current axis,
    blending 5 organic scales (macro swells, current eddies, wind-driven chop, fine wavelets,
    capillary ripples), sky-reflecting directional Fresnel slopes, and feathered sunlight sheen
    with zero periodic sine grids or polka-dot artifacts.
    """
    W, H = 1024, 1024
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Stage 1 domain warp: broad meandering river current flow elongated ~2.5x-3x along Y
    wx1 = _periodic_fbm_aniso(H, W, seed=221, specs=((6, 2, 0.48), (12, 4, 0.32), (24, 8, 0.20))) - 0.5
    wy1 = _periodic_fbm_aniso(H, W, seed=222, specs=((6, 2, 0.48), (12, 4, 0.32), (24, 8, 0.20))) - 0.5
    px1 = xx + wx1 * 96.0
    py1 = yy + wy1 * 144.0

    # Stage 2 domain warp: swirling current eddies & organic turbulence sampled through Stage 1
    raw_wx2 = _periodic_fbm_aniso(H, W, seed=223, specs=((16, 6, 0.45), (32, 12, 0.35), (60, 24, 0.20))) - 0.5
    raw_wy2 = _periodic_fbm_aniso(H, W, seed=224, specs=((16, 6, 0.45), (32, 12, 0.35), (60, 24, 0.20))) - 0.5
    wx2 = _sample_periodic_bilinear(raw_wx2, py1, px1)
    wy2 = _sample_periodic_bilinear(raw_wy2, py1, px1)
    px2 = xx + wx1 * 64.0 + wx2 * 46.0
    py2 = yy + wy1 * 98.0 + wy2 * 60.0

    # 5 organic wave scales:
    # 1. Macro current swells & deep channel lanes (elongated ~2.8x along river axis Y)
    f_macro = _periodic_fbm_aniso(H, W, seed=225, specs=((6, 2, 0.48), (12, 4, 0.32), (22, 8, 0.20)))
    h_macro = _sample_periodic_bilinear(f_macro, py1, px1)

    # 2. Mid-scale flowing current bands & eddies (elongated ~2.4x along Y)
    f_eddy = _periodic_fbm_aniso(H, W, seed=226, specs=((18, 7, 0.46), (34, 14, 0.34), (56, 24, 0.20)))
    h_eddy = _sample_periodic_bilinear(f_eddy, py2, px2)

    # 3. Medium wind-driven wave swells & organic chop crossing the river flow
    f_wind = _periodic_fbm_aniso(H, W, seed=227, specs=((28, 40, 0.42), (48, 68, 0.35), (76, 104, 0.23)))
    h_wind_raw = _sample_periodic_bilinear(f_wind, py2, px2)
    # Soft organic cresting without sharp crags
    h_wind = 0.68 * h_wind_raw + 0.32 * (1.0 - np.abs(2.0 * h_wind_raw - 1.0)) ** 1.35

    # 4. Fine wind wavelets
    f_chop = _periodic_fbm_aniso(H, W, seed=228, specs=((96, 120, 0.50), (144, 180, 0.32), (192, 240, 0.18)))
    h_chop = _sample_periodic_bilinear(f_chop, yy + 26.0 * wy2, xx + 22.0 * wx2)

    # 5. Capillary surface micro-ripples
    h_cap = _periodic_fbm_aniso(H, W, seed=229, specs=((256, 288, 0.58), (384, 416, 0.42)))

    height = 0.30 * h_macro + 0.24 * h_eddy + 0.24 * h_wind + 0.14 * h_chop + 0.08 * h_cap

    # Multi-scale periodic directional derivatives (dh/dx, dh/dy) for silky sky-reflecting Fresnel slopes
    def _grad_p(arr: np.ndarray, step: int) -> tuple[np.ndarray, np.ndarray]:
        gx = (np.roll(arr, -step, axis=1) - np.roll(arr, step, axis=1)) / (2.0 * float(step))
        gy = (np.roll(arr, -step, axis=0) - np.roll(arr, step, axis=0)) / (2.0 * float(step))
        return gx, gy

    gx2, gy2 = _grad_p(height, 2)
    gx5, gy5 = _grad_p(height, 5)
    gx11, gy11 = _grad_p(height, 11)
    gx_s = 0.32 * gx2 + 0.42 * gx5 + 0.26 * gx11
    gy_s = 0.32 * gy2 + 0.42 * gy5 + 0.26 * gy11

    # Sun direction matching bake_relief upper-left sunlight L = normalize([-0.42, -0.48, 0.77])
    lx, ly, lz = -0.42, -0.48, 0.77
    l_norm = (lx * lx + ly * ly + lz * lz) ** 0.5
    lx, ly, lz = lx / l_norm, ly / l_norm, lz / l_norm

    # Calibrated for 1024x1024 gradient magnitudes so broad swells & wind facets reflect sky naturally
    nx = -gx_s * 76.0
    ny = -gy_s * 76.0
    inv_n = 1.0 / np.sqrt(nx * nx + ny * ny + 1.0)
    sun_dot = (nx * lx + ny * ly + lz) * inv_n
    slope_rel = sun_dot - lz  # positive on wave facets tilted toward sky/sun

    # Smooth Fresnel sky reflection weight modulated by slope orientation and swell elevation
    sky_t = np.clip(0.32 + 2.35 * slope_rel + 0.24 * (h_macro - 0.5) + 0.18 * (h_wind - 0.5), 0.0, 1.0)
    sky_t = sky_t * sky_t * (3.0 - 2.0 * sky_t)
    fresnel_w = 0.04 + 0.68 * sky_t

    # Authentic sunlit Budapest Danube palette:
    # Deep river trough (28, 62, 74) -> Mid current body (46, 86, 104) -> Cerulean-silver sky reflection (108, 146, 174)
    depth_t = np.clip((0.56 * h_macro + 0.44 * h_eddy - 0.30) / 0.42, 0.0, 1.0)
    trough_rgb = np.array([28.0, 62.0, 74.0], dtype=np.float32)[None, None, :]
    mid_rgb = np.array([46.0, 86.0, 104.0], dtype=np.float32)[None, None, :]
    sky_rgb = np.array([108.0, 146.0, 174.0], dtype=np.float32)[None, None, :]

    body_rgb = trough_rgb * (1.0 - depth_t[:, :, None]) + mid_rgb * depth_t[:, :, None]
    # Subtle natural emerald/slate mineral current lane modulation
    body_rgb[:, :, 0] += 5.0 * wx1
    body_rgb[:, :, 1] += 9.0 * (h_eddy - 0.5) + 5.0 * wy1
    body_rgb[:, :, 2] += 8.0 * (h_macro - 0.5) - 3.0 * wx1

    rgb = body_rgb * (1.0 - fresnel_w[:, :, None]) + sky_rgb * fresnel_w[:, :, None]

    # Delicate feathered sunlight micro-glint ONLY on sharpest organic sun-facing wave ridges (softly clamped, max +48)
    gx1, gy1 = _grad_p(height, 1)
    gx3, gy3 = _grad_p(height, 3)
    gx_f = 0.45 * gx1 + 0.55 * gx3
    gy_f = 0.45 * gy1 + 0.55 * gy3
    nxf = -gx_f * 52.0
    nyf = -gy_f * 52.0
    inv_nf = 1.0 / np.sqrt(nxf * nxf + nyf * nyf + 1.0)
    fine_slope = (nxf * lx + nyf * ly + lz) * inv_nf - lz

    ridge_gate = np.clip((0.50 * h_wind + 0.30 * h_eddy + 0.20 * h_chop - 0.46) / 0.32, 0.0, 1.0)
    ridge_gate = ridge_gate * ridge_gate * (3.0 - 2.0 * ridge_gate)
    glint_raw = np.clip((fine_slope - 0.055) / 0.145, 0.0, 1.0) ** 1.9 * ridge_gate
    # Soft-knee clamp so glint stays delicate & feathered (never isolated white dots)
    glint = np.clip(glint_raw / (0.72 + 0.45 * glint_raw), 0.0, 1.0)

    rgb[:, :, 0] += 48.0 * glint
    rgb[:, :, 1] += 45.0 * glint
    rgb[:, :, 2] += 38.0 * glint

    return bake_relief(rgb, height * 1.15, strength=0.22)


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


def tex_parliament_gothic() -> Image.Image:
    """
    Steindl Imre Neo-Gothic Országház (Hungarian Parliament) facade (512x512):
    Warm golden-ivory Bihari/Sóskút limestone (RGB ~ 226, 212, 182), 2 stories x 4 bays
    of pointed Gothic lancet windows with recessed dark leaded glass (RGB ~ 26, 34, 44),
    slender stone mullions, quatrefoil rosette tracery, horizontal moulded Gothic
    stringcourses, carved spandrel/dado reliefs, and crisp Sobel normal + AO baking.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=241)
    n2 = _periodic_fbm(H, W, seed=242, octaves=(16, 32, 64, 128), weights=(0.35, 0.30, 0.20, 0.15))

    # 2 stories x 4 bays (each bay 128 px wide x 256 px tall)
    bw, bh = 128.0, 256.0
    lx = np.mod(xx, bw)
    ly = np.mod(yy, bh)
    ax = np.abs(lx - 64.0)  # symmetric distance from bay centerline [0..64]

    # Fine ashlar limestone coursing across wall background (16 courses per 512px)
    ch_ash = 32.0
    r_ash = np.floor(yy / ch_ash).astype(np.int32)
    sx_ash = np.mod(xx + (r_ash % 2) * 32.0, W)
    c_ash = np.floor(sx_ash / 64.0).astype(np.int32)
    d_ash = np.minimum(
        np.minimum(np.mod(sx_ash, 64.0), 64.0 - np.mod(sx_ash, 64.0)),
        np.minimum(np.mod(yy, ch_ash), ch_ash - np.mod(yy, ch_ash)),
    )
    ash_mortar = np.clip(d_ash / 2.2, 0.0, 1.0)
    rng = np.random.default_rng(243)
    ash_tint = rng.uniform(0.96, 1.04, (16, 8)).astype(np.float32)[r_ash % 16, c_ash % 8]

    # Horizontal moulded Gothic stringcourses at story top/bottom (seamless across ly=0/256)
    dy_story = np.minimum(ly, bh - ly)
    in_stringcourse = dy_story < 14.0
    prof_string = np.where(
        in_stringcourse,
        0.55 + 0.45 * np.cos(dy_story * np.pi / 14.0),
        0.0,
    )
    under_drip_ao = 1.0 - 0.22 * np.exp(-((ly - 15.5) / 3.2) ** 2)

    # Slender clustered Gothic buttress shafts between bays (ax > 52 -> 24px total pier width)
    in_pier = ax > 52.0
    pier_t = np.clip((ax - 52.0) / 12.0, 0.0, 1.0)
    prof_pier = np.where(in_pier, 0.45 + 0.55 * np.sin(pier_t * np.pi * 0.85 + 0.15 * np.pi), 0.0)
    # Pier capital/ring moldings where buttresses meet stringcourses & arch springing
    pier_ring = in_pier & ((np.abs(ly - 18.0) < 3.5) | (np.abs(ly - 98.0) < 3.0) | (np.abs(ly - 202.0) < 3.5))

    # Pointed Gothic equilateral lancet arch opening:
    # Half-width hw=36, springing at y_spring=98, sill at y_sill=196, pointed arch radius R=80
    hw, y_spring, y_sill, r_arch = 36.0, 98.0, 196.0, 80.0
    dx_c = r_arch - hw  # 44.0
    sdf_win = np.where(
        ly <= y_spring,
        np.hypot(ax + dx_c, ly - y_spring) - r_arch,
        np.maximum(ax - hw, ly - y_sill),
    )
    in_opening = (sdf_win < 0.0) & (ly <= y_sill)

    # Stepped moulded Gothic archivolt & jamb colonnettes around the lancet opening
    in_archivolt = (sdf_win >= 0.0) & (sdf_win <= 10.5) & (ly <= y_sill + 2.0)
    arch_t = np.clip(sdf_win / 10.5, 0.0, 1.0)
    prof_archivolt = np.where(
        in_archivolt,
        0.38 + 0.36 * np.sin(arch_t * 2.0 * np.pi) ** 2 + 0.22 * (1.0 - arch_t),
        0.0,
    )
    # Crocketed Gothic gable hood-mould / finial rising to stringcourse above apex
    gable_line = np.abs((ly - 15.0) - 1.55 * ax)
    in_finial = ((gable_line < 3.2) & (ly >= 14.0) & (ly <= 82.0) & (sdf_win > 8.0)) | (
        (ax < 3.5) & (ly >= 14.0) & (ly <= 29.0) & (sdf_win >= 0.0)
    )

    # Sloped limestone window sill & dado blind Gothic trefoil arcade below sill (ly in [196..242])
    in_sill = (ly > y_sill) & (ly <= 207.0) & (ax <= 44.0)
    prof_sill = np.where(in_sill, 0.72 - 0.30 * ((ly - y_sill) / 11.0), 0.0)

    # 3 miniature sunken blind Gothic panels in the apron dado [211..239]
    dado_px = np.abs(np.mod(lx - 20.5, 29.0) - 14.5)
    in_dado_frame = (ly >= 210.0) & (ly <= 240.0) & (ax <= 43.5)
    dado_arch_sdf = np.where(
        ly <= 220.0,
        np.hypot(dado_px + 9.0, ly - 220.0) - 19.5,
        np.maximum(dado_px - 10.5, ly - 237.0),
    )
    in_dado_recess = in_dado_frame & (dado_arch_sdf < 0.0)

    # Carved spandrel blind trefoil medallions in upper corners outside archivolt
    sp_r = np.hypot(ax - 39.0, ly - 36.0)
    sp_ang = np.arctan2(ly - 36.0, ax - 39.0)
    in_spandrel_ring = (np.abs(sp_r - 9.0) < 2.2) & (sdf_win > 11.0)
    in_spandrel_recess = (sp_r < 7.2 + 1.4 * np.cos(3.0 * sp_ang)) & (sdf_win > 11.0)

    # Stone tracery INSIDE the pointed Gothic window opening:
    # 1) Outer stone sub-frame, 2) central slender mullion, 3) twin pointed sub-arches,
    # 4) horizontal moulded transom, 5) pierced quatrefoil rosette in the pointed tympanum head
    tr_outer = sdf_win > -3.2
    tr_mullion = (ax < 2.8) & (ly >= 98.0) & (ly <= y_sill)
    ax_sub = np.abs(ax - 18.0)
    sdf_sub = np.hypot(ax_sub + 18.0, ly - 104.0) - 33.2
    tr_subarch = (np.abs(sdf_sub) < 2.5) & (ly <= 104.0) & (ly >= 76.0)
    tr_transom = (np.abs(ly - 148.0) < 2.5) | (
        (np.abs(np.hypot(ax_sub + 18.0, ly - 160.0) - 33.2) < 2.0) & (ly > 148.0) & (ly <= 160.0)
    )

    # Quatrefoil rosette centered at (64, 63) in the pointed arch head
    rx, ry = lx - 64.0, ly - 63.0
    rr = np.hypot(rx, ry)
    tr_rose_ring = np.abs(rr - 17.2) < 2.7
    d_lobes = np.minimum(
        np.minimum(np.hypot(rx - 7.0, ry), np.hypot(rx + 7.0, ry)),
        np.minimum(np.hypot(rx, ry - 7.0), np.hypot(rx, ry + 7.0)),
    )
    in_rose_disc = rr <= 17.2
    rose_glass_hole = in_rose_disc & ((d_lobes < 5.6) | (rr < 3.6))
    tr_rose_cusps = in_rose_disc & (~rose_glass_hole)

    is_tracery = in_opening & (tr_outer | tr_mullion | tr_subarch | tr_transom | tr_rose_ring | tr_rose_cusps)
    is_glass = in_opening & (~is_tracery)

    # Warm golden-ivory Bihari/Sóskút limestone palette (RGB ~ 226, 212, 182)
    stone_rgb = np.zeros((H, W, 3), dtype=np.float32)
    stone_rgb[:, :, 0] = (226.0 * ash_tint + 14.0 * (n1 - 0.5) + 8.0 * (n2 - 0.5))
    stone_rgb[:, :, 1] = (212.0 * ash_tint + 13.0 * (n1 - 0.5) + 7.0 * (n2 - 0.5))
    stone_rgb[:, :, 2] = (182.0 * ash_tint + 12.0 * (n1 - 0.5) + 6.0 * (n2 - 0.5))

    mortar_rgb = np.array([196.0, 182.0, 152.0], dtype=np.float32)[None, None, :]
    wall_only = (~in_stringcourse) & (~in_pier) & (~in_archivolt) & (~in_sill) & (~in_opening)
    mortar_w = np.where(wall_only, 1.0 - ash_mortar, 0.0)[:, :, None]
    stone_rgb = stone_rgb * (1.0 - 0.65 * mortar_w) + mortar_rgb * (0.65 * mortar_w)

    # Slightly brighter dressed carving stone on stringcourses, archivolts, mullions & rosette tracery
    carved_mask = (in_stringcourse | in_pier | in_archivolt | in_sill | in_finial | is_tracery | in_spandrel_ring)
    carved_rgb = np.stack([
        232.0 + 10.0 * (n2 - 0.5),
        218.0 + 9.0 * (n2 - 0.5),
        190.0 + 8.0 * (n2 - 0.5),
    ], axis=-1)
    stone_rgb = np.where(carved_mask[:, :, None], carved_rgb, stone_rgb)

    # Subtle shadow tint inside blind dado & spandrel recesses
    recess_carve = in_dado_recess | in_spandrel_recess
    stone_rgb = np.where(recess_carve[:, :, None], stone_rgb * 0.88, stone_rgb)

    # Recessed dark leaded Gothic glass (RGB ~ 26, 34, 44) with diamond quarry cames & subtle sky glint
    ug = np.mod((xx + yy) / 14.0, 1.0)
    vg = np.mod((xx - yy + 512.0) / 14.0, 1.0)
    lead_came = (np.minimum(np.minimum(ug, 1.0 - ug), np.minimum(vg, 1.0 - vg)) < 0.09).astype(np.float32)
    sky_glint = np.clip(1.0 - np.abs(((lx / bw) + (ly / bh)) - 0.78) * 2.4, 0.0, 1.0) ** 2
    glass_rgb = np.zeros((H, W, 3), dtype=np.float32)
    glass_rgb[:, :, 0] = 25.0 + 14.0 * sky_glint + 4.0 * (n1 - 0.5)
    glass_rgb[:, :, 1] = 33.0 + 18.0 * sky_glint + 5.0 * (n1 - 0.5)
    glass_rgb[:, :, 2] = 43.0 + 22.0 * sky_glint + 6.0 * (n1 - 0.5)
    came_rgb = np.array([15.0, 19.0, 24.0], dtype=np.float32)[None, None, :]
    glass_rgb = glass_rgb * (1.0 - 0.75 * lead_came[:, :, None]) + came_rgb * (0.75 * lead_came[:, :, None])

    rgb = np.where(is_glass[:, :, None], glass_rgb, stone_rgb)

    # Multi-level architectural heightfield & AO for crisp Sobel sunlight baking
    height = (
        0.52
        + 0.06 * ash_mortar * wall_only.astype(np.float32)
        + 0.36 * prof_string
        + 0.34 * prof_pier
        + 0.14 * pier_ring.astype(np.float32)
        + 0.28 * prof_archivolt
        + 0.24 * in_finial.astype(np.float32)
        + 0.30 * prof_sill
        + 0.16 * in_spandrel_ring.astype(np.float32)
        - 0.18 * recess_carve.astype(np.float32)
        - 0.14 * is_tracery.astype(np.float32)
        - 0.44 * is_glass.astype(np.float32)
        + 0.07 * n1
        + 0.05 * n2
    )
    # Deep recessed shadow inside glass perimeter & under mouldings
    glass_edge_ao = np.where(is_glass, 0.62 + 0.24 * np.clip(-sdf_win / 12.0, 0.0, 1.0), 1.0)
    ao = (
        under_drip_ao
        * glass_edge_ao
        * np.where(recess_carve, 0.80, 1.0)
        * np.where(is_tracery, 0.90, 1.0)
        * (0.93 + 0.07 * ash_mortar)
    )
    return bake_relief(rgb, height * 2.8, strength=0.42, ao=ao)


def tex_parliament_dome() -> Image.Image:
    """
    Hungarian Parliament Neo-Gothic dome roofing (512x512):
    Rich terracotta-copper red fish-scale slate tiles (RGB ~ 154, 64, 50) with warm
    weathered mineral variation, periodic vertical standing-seam metallic rib lines,
    horizontal coursing bands, and crisp Sobel normal + AO relief.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=251)
    n2 = _periodic_fbm(H, W, seed=252, octaves=(16, 32, 64, 128), weights=(0.35, 0.30, 0.20, 0.15))

    # 16 rows x 16 cols of scalloped fish-scale tiles (32x32 px cell, staggered running bond)
    rows, cols = 16, 16
    rh, cw = H / rows, W / cols
    r = np.floor(yy / rh).astype(np.int32)
    ly = np.mod(yy, rh) / rh  # [0, 1)

    sx_cur = np.mod(xx + (r % 2) * (cw * 0.5), W)
    c_cur = np.floor(sx_cur / cw).astype(np.int32)
    lx_cur = np.mod(sx_cur, cw) / cw

    # Overhanging curved fish-scale tail from row (r - 1) above (seamless across row boundary)
    r_prev = (r - 1) % rows
    sx_prev = np.mod(xx + (r_prev % 2) * (cw * 0.5), W)
    c_prev = np.floor(sx_prev / cw).astype(np.int32)
    lx_prev = np.mod(sx_prev, cw) / cw

    y_lip = 0.06 + 0.28 * np.sin(np.clip(lx_prev, 0.0, 1.0) * np.pi)
    in_upper_scale = ly < y_lip

    tile_r = np.where(in_upper_scale, r_prev, r % rows)
    tile_c = np.where(in_upper_scale, c_prev, c_cur % cols)
    tile_lx = np.where(in_upper_scale, lx_prev, lx_cur)
    # Continuous vertical coordinate along each individual scale [0 .. 1]
    tile_t = np.where(in_upper_scale, (1.0 + ly) / 1.34, ly / 1.34)

    side_gap = np.clip(np.minimum(tile_lx, 1.0 - tile_lx) / 0.075, 0.0, 1.0)
    lip_dist = ly - y_lip
    under_lip_shadow = np.where(in_upper_scale, 1.0, np.clip(lip_dist / 0.18, 0.0, 1.0))
    lip_bevel = np.where(in_upper_scale, np.clip((y_lip - ly) / 0.07, 0.0, 1.0), 1.0)

    rng = np.random.default_rng(253)
    ttint = rng.uniform(0.90, 1.11, (rows, cols)).astype(np.float32)[tile_r % rows, tile_c % cols]

    # Rich terracotta-copper red base (RGB ~ 154, 64, 50) + warm weathered mineral variation
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 158.0 * ttint + 18.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5)
    rgb[:, :, 1] =  66.0 * ttint + 11.0 * (n1 - 0.5) +  6.0 * (n2 - 0.5)
    rgb[:, :, 2] =  52.0 * ttint +  9.0 * (n1 - 0.5) +  5.0 * (n2 - 0.5)

    # Subtle warm copper-oxide mineral patina on weathered edges
    patina = np.clip((n1 - 0.64) / 0.36, 0.0, 1.0) * 0.22
    rgb[:, :, 0] = rgb[:, :, 0] * (1.0 - patina) + 132.0 * patina
    rgb[:, :, 1] = rgb[:, :, 1] * (1.0 - patina) +  84.0 * patina
    rgb[:, :, 2] = rgb[:, :, 2] * (1.0 - patina) +  70.0 * patina

    # Periodic horizontal batten / coursing trim every 4 courses (128 px)
    hy_band = np.minimum(np.mod(yy, 128.0), 128.0 - np.mod(yy, 128.0))
    in_hband = hy_band < 3.5
    hband_w = np.clip((3.5 - hy_band) / 2.5, 0.0, 1.0)

    # 4 periodic vertical standing-seam metallic dome ribs across 512 px (every 128 px)
    rx_rib = np.minimum(np.mod(xx + 64.0, 128.0), 128.0 - np.mod(xx + 64.0, 128.0))
    rib_mask = np.clip((8.0 - rx_rib) / 2.2, 0.0, 1.0)
    rib_prof = np.clip((8.0 - rx_rib) / 8.0, 0.0, 1.0) ** 0.72 + 0.22 * np.clip((2.8 - rx_rib) / 2.8, 0.0, 1.0)
    # Standing-seam clamp clips every 64 px along the vertical ribs
    clip_y = np.minimum(np.mod(yy + 32.0, 64.0), 64.0 - np.mod(yy + 32.0, 64.0))
    rib_clip = np.clip((4.5 - clip_y) / 2.0, 0.0, 1.0) * np.clip((9.0 - rx_rib) / 2.0, 0.0, 1.0)
    rib_trough_ao = 1.0 - 0.30 * np.exp(-((rx_rib - 9.0) / 3.2) ** 2)

    rib_rgb = np.stack([
        144.0 + 18.0 * rib_prof + 10.0 * (n2 - 0.5),
        62.0  + 10.0 * rib_prof +  6.0 * (n2 - 0.5),
        50.0  +  8.0 * rib_prof +  5.0 * (n2 - 0.5),
    ], axis=-1)
    rgb = rgb * (1.0 - 0.45 * hband_w[:, :, None]) + rib_rgb * (0.45 * hband_w[:, :, None])
    tot_rib = np.clip(rib_mask + 0.65 * rib_clip, 0.0, 1.0)
    rgb = rgb * (1.0 - tot_rib[:, :, None]) + rib_rgb * tot_rib[:, :, None]

    scale_h = (0.35 + 0.45 * tile_t) * (0.30 + 0.70 * side_gap) * (0.75 + 0.25 * lip_bevel)
    height = (
        scale_h * (1.0 - rib_mask)
        + 0.22 * hband_w * (1.0 - rib_mask)
        + 1.08 * rib_prof * rib_mask
        + 0.20 * rib_clip
        + 0.12 * n2
    )
    ao_scales = (0.54 + 0.46 * under_lip_shadow) * (0.74 + 0.26 * side_gap)
    ao = (ao_scales * (1.0 - rib_mask) + 0.96 * rib_mask) * rib_trough_ao * (1.0 - 0.14 * in_hband.astype(np.float32) * (1.0 - rib_mask))
    return bake_relief(rgb, height * 2.9, strength=0.45, ao=ao)


def tex_bridge_pylon_ashlar() -> Image.Image:
    """
    William Tierney Clark Neo-Classical Széchenyi Chain Bridge pylon masonry (512x512):
    Heavy chamfered rusticated granite/limestone ashlar courses (RGB ~ 196, 188, 172),
    deep recessed shadow joints, classical moulded dentil/frieze band at top,
    subtle river-stone mineral grain, and crisp Sobel normal + AO baking.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=261)
    n2 = _periodic_fbm(H, W, seed=262, octaves=(16, 32, 64, 128), weights=(0.30, 0.30, 0.25, 0.15))
    n_speck = _periodic_fbm(H, W, seed=263, octaves=(32, 64, 128, 256), weights=(0.25, 0.30, 0.25, 0.20))

    # 8 courses of 64 px height: Course 0 (yy in [0..64)) is the Neo-Classical dentil/frieze cornice,
    # Courses 1..7 (yy in [64..512)) are heavy chamfered rusticated ashlar blocks (4 blocks/course)
    ch, bw = 64.0, 128.0
    row = np.floor(yy / ch).astype(np.int32)
    sx = np.mod(xx + (row % 2) * (bw * 0.5), W)
    col = np.floor(sx / bw).astype(np.int32)
    lx = np.mod(sx, bw)
    ly = np.mod(yy, ch)

    dist_e = np.minimum(np.minimum(lx, bw - lx), np.minimum(ly, ch - ly))
    # Deep 4px rusticated shadow channel + wide 10px 45-degree bevelled chamfer
    joint_mask = np.clip((dist_e - 3.2) / 1.8, 0.0, 1.0)
    chamfer = np.clip((dist_e - 4.0) / 10.5, 0.0, 1.0)
    # Bush-hammered / picked central rusticated boss face
    chisel = 0.5 + 0.5 * np.sin(yy * 2.0 * np.pi / 8.0 + 2.4 * n1)
    ashlar_h = joint_mask * (0.14 + 0.74 * chamfer + 0.08 * n_speck + 0.04 * chisel)
    ashlar_ao = 0.46 + 0.54 * (joint_mask * (0.72 + 0.28 * chamfer))

    # Classical moulded dentil & frieze band in top band (yy < 64)
    in_frieze = yy < 64.0
    # Upper corona molding [3..17], dentil row [18..39] (16 dentils across 512px -> 32px pitch),
    # lower taenia/architrave molding [40..59], recessed bed joints [0..3] & [59..64]
    dent_x = np.mod(xx, 32.0)
    in_dent_tooth = (yy >= 19.0) & (yy <= 38.0) & (dent_x >= 5.5) & (dent_x <= 26.5)
    in_dent_band = (yy >= 18.0) & (yy <= 39.0)
    frieze_vjoint = np.clip((np.minimum(np.mod(xx, 128.0), 128.0 - np.mod(xx, 128.0)) - 1.5) / 1.8, 0.0, 1.0)

    corona_h = np.where((yy >= 3.0) & (yy < 18.0), 0.78 + 0.22 * np.sin((yy - 3.0) / 15.0 * np.pi), 0.0)
    dent_h = np.where(in_dent_tooth, 0.88, np.where(in_dent_band, 0.20, 0.0))
    taenia_h = np.where((yy > 39.0) & (yy <= 59.0), 0.68 + 0.18 * np.cos((yy - 49.0) / 10.0 * np.pi), 0.0)
    frieze_bed = ((yy >= 3.0) & (yy <= 59.0)).astype(np.float32)
    frieze_h = (corona_h + dent_h + taenia_h) * (0.86 + 0.14 * frieze_vjoint) + 0.05 * n_speck
    frieze_ao = np.where(
        ~frieze_bed.astype(bool),
        0.48,
        np.where(in_dent_band & (~in_dent_tooth), 0.54, 0.88 + 0.12 * frieze_vjoint),
    )

    rng = np.random.default_rng(264)
    btint = rng.uniform(0.94, 1.06, (8, 4)).astype(np.float32)[row % 8, col % 4]
    btint = np.where(in_frieze, 1.02, btint)

    # Granite/limestone palette (RGB ~ 196, 188, 172) + fine mineral speckle
    stone_rgb = np.zeros((H, W, 3), dtype=np.float32)
    grain = 14.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5) + 10.0 * (n_speck - 0.5)
    stone_rgb[:, :, 0] = 200.0 * btint + grain
    stone_rgb[:, :, 1] = 192.0 * btint + grain * 0.96
    stone_rgb[:, :, 2] = 176.0 * btint + grain * 0.90

    joint_rgb = np.array([102.0, 98.0, 90.0], dtype=np.float32)[None, None, :]
    use_joint = np.where(in_frieze, frieze_bed * (0.45 + 0.55 * np.where(in_dent_band & (~in_dent_tooth), 0.25, 1.0)), joint_mask)
    rgb = stone_rgb * use_joint[:, :, None] + joint_rgb * (1.0 - use_joint[:, :, None])

    height = np.where(in_frieze, frieze_h, ashlar_h) + 0.04 * n1
    ao = np.where(in_frieze, frieze_ao, ashlar_ao)
    return bake_relief(rgb, height * 3.1, strength=0.44, ao=ao)


def tex_bridge_truss_iron() -> Image.Image:
    """
    Széchenyi Chain Bridge & Danube bridges cast-iron stiffening X-lattice girder (512x256):
    Raised painted anthracite/historic iron-grey (RGB ~ 62, 68, 74) top/bottom chords,
    vertical posts, crisp 45-degree diagonal X-lattice bars, corner gusset plates,
    diamond central rosette bosses & rivet heads over a deeply shadowed recessed dark
    river-slate interior (RGB ~ 20, 25, 32) with bold Sobel normal + AO relief.
    """
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=271, octaves=(8, 16, 32, 64), weights=(0.35, 0.30, 0.20, 0.15))
    n2 = _periodic_fbm(H, W, seed=272, octaves=(32, 64, 128), weights=(0.40, 0.35, 0.25))

    # 2 square 256x256 X-lattice bays across 512x256 (exact 1:1 world aspect at tex_scale 96x48)
    bw = 256.0
    lx = np.mod(xx, bw)
    ly = yy
    rx = lx - 128.0
    ry = ly - 128.0

    # Heavy top & bottom chords (dy < 26 outer chord, [26..34] inner angle flange)
    dy_chord = np.minimum(ly, (H - 1.0) - ly)
    m_chord_outer = np.clip((26.0 - dy_chord) / 1.6, 0.0, 1.0)
    m_chord_flange = np.clip((34.0 - dy_chord) / 1.6, 0.0, 1.0)
    chord_seam = np.clip((dy_chord - 1.2) / 1.5, 0.0, 1.0)

    # Vertical posts at bay boundaries (dx < 16 outer post, [16..22] inner flange)
    dx_post = np.minimum(lx, bw - lx)
    m_post_outer = np.clip((16.0 - dx_post) / 1.6, 0.0, 1.0)
    m_post_flange = np.clip((22.0 - dx_post) / 1.6, 0.0, 1.0)
    post_seam = np.clip((dx_post - 1.0) / 1.5, 0.0, 1.0)

    # Bold 45-degree diagonal X-lattice bars (29 px full width with channel edge ribs)
    d_d1 = np.abs(rx - ry) / np.sqrt(2.0)
    d_d2 = np.abs(rx + ry) / np.sqrt(2.0)
    d_diag = np.minimum(d_d1, d_d2)
    m_diag = np.clip((14.5 - d_diag) / 1.6, 0.0, 1.0)
    diag_rib = (
        0.74
        + 0.16 * np.exp(-((d_diag - 10.5) / 2.2) ** 2)
        + 0.12 * np.clip((5.5 - d_diag) / 3.0, 0.0, 1.0)
        + 0.06 * np.clip((14.5 - d_d1) / 2.0, 0.0, 1.0) * np.clip((14.5 - d_d2) / 2.0, 0.0, 1.0)
    )

    # Corner riveted gusset plates tying X-bars into chord/post corners
    manhattan = np.abs(rx) + np.abs(ry)
    m_gusset = np.clip((manhattan - 178.0) / 2.0, 0.0, 1.0)

    # Central cast-iron diamond junction plate & Neo-Classical rosette boss at (128, 128)
    m_diamond = np.clip((37.0 - manhattan) / 1.6, 0.0, 1.0)
    diamond_bevel = np.clip((37.0 - manhattan) / 5.5, 0.0, 1.0)
    rad_c = np.hypot(rx, ry)
    ang_c = np.arctan2(ry, rx)
    rosette_ring = np.exp(-((rad_c - 17.5) / 2.3) ** 2)
    rosette_petals = np.clip((15.5 - rad_c) / 2.0, 0.0, 1.0) * np.clip((rad_c - 6.0) / 2.0, 0.0, 1.0) * (
        0.5 + 0.5 * np.cos(8.0 * ang_c)
    )
    rosette_dome = np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, rad_c / 7.5) ** 2))

    # Hemispherical rivet heads along chords, posts, diamond corners, and X-bars
    riv_c_x = np.mod(lx - 16.0, 32.0) - 16.0
    riv_c_y = np.minimum(np.abs(dy_chord - 13.0), np.abs(dy_chord - 29.5))
    d_riv_chord = np.hypot(riv_c_x, riv_c_y)

    riv_p_y = np.mod(ly - 16.0, 32.0) - 16.0
    d_riv_post = np.where((dy_chord > 34.0), np.hypot(dx_post - 8.5, riv_p_y), 99.0)

    d_riv_diam = np.minimum(
        np.hypot(np.abs(rx) - 25.5, ry),
        np.hypot(rx, np.abs(ry) - 25.5),
    )

    # Rivets along the 4 diagonal arms & gussets at |rx|=|ry| in {52, 76, 98}
    d_riv_diag = np.full((H, W), 99.0, dtype=np.float32)
    for r_pos in (52.0, 76.0, 98.0):
        d_riv_diag = np.minimum(d_riv_diag, np.hypot(np.abs(rx) - r_pos, np.abs(ry) - r_pos))

    d_riv = np.minimum(np.minimum(d_riv_chord, d_riv_post), np.minimum(d_riv_diam, d_riv_diag))
    rivet_h = np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, d_riv / 4.2) ** 2))

    # Composite raised iron mask & multi-tier structural heightfield
    iron_mask = np.maximum.reduce([m_chord_flange, m_post_flange, m_diag, m_gusset, m_diamond])

    h_iron = np.zeros((H, W), dtype=np.float32)
    h_iron = np.maximum(h_iron, m_gusset * 0.58)
    h_iron = np.maximum(h_iron, m_chord_flange * 0.64)
    h_iron = np.maximum(h_iron, m_post_flange * 0.64)
    h_iron = np.maximum(h_iron, m_diag * diag_rib)
    h_iron = np.maximum(h_iron, m_chord_outer * (0.82 + 0.08 * chord_seam))
    h_iron = np.maximum(h_iron, m_post_outer * (0.82 + 0.08 * post_seam))
    h_iron = np.maximum(
        h_iron,
        m_diamond * (0.86 + 0.14 * diamond_bevel + 0.16 * rosette_ring + 0.12 * rosette_petals + 0.26 * rosette_dome),
    )
    h_iron = h_iron + 0.24 * rivet_h * iron_mask

    # Deeply shadowed recessed dark river-slate backing (RGB ~ 20, 25, 32)
    void_rgb = np.stack([
        20.0 + 5.0 * (n1 - 0.5),
        25.0 + 5.0 * (n1 - 0.5),
        32.0 + 6.0 * (n1 - 0.5),
    ], axis=-1)

    # Painted anthracite/historic cast-iron grey (RGB ~ 62, 68, 74) with symmetric zenith flange sheen
    on_exposed_diag = (m_diag > 0.5) & (m_chord_outer < 0.5) & (m_post_outer < 0.5) & (m_diamond < 0.5)
    flange_zenith = np.where(on_exposed_diag, 16.0 * (diag_rib - 0.74), 0.0)
    iron_sheen = 9.0 * np.clip(h_iron - 0.70, 0.0, 0.55) + 12.0 * rivet_h + flange_zenith
    iron_rgb = np.stack([
        62.0 + 11.0 * (n1 - 0.5) + 7.0 * (n2 - 0.5) + iron_sheen,
        68.0 + 11.0 * (n1 - 0.5) + 7.0 * (n2 - 0.5) + iron_sheen,
        74.0 + 12.0 * (n1 - 0.5) + 8.0 * (n2 - 0.5) + iron_sheen * 1.06,
    ], axis=-1)

    rgb = void_rgb * (1.0 - iron_mask[:, :, None]) + iron_rgb * iron_mask[:, :, None]

    # Strong recessed drop-shadow AO around bars, chords, posts & gussets + symmetric channel trough AO
    dist_to_iron = np.minimum.reduce([
        np.maximum(0.0, dy_chord - 34.0),
        np.maximum(0.0, dx_post - 22.0),
        np.maximum(0.0, d_diag - 14.5),
        np.maximum(0.0, manhattan - 37.0),
    ])
    void_ao = 0.48 + 0.46 * np.clip(dist_to_iron / 14.0, 0.0, 1.0)
    diag_channel_ao = np.where(on_exposed_diag, 0.84 + 0.22 * ((diag_rib - 0.74) / 0.28), 1.0)
    iron_ao = (0.91 + 0.09 * np.clip(h_iron, 0.0, 1.0)) * diag_channel_ao
    ao = void_ao * (1.0 - iron_mask) + iron_ao * iron_mask
    height = h_iron * iron_mask + 0.05 * n1 * (1.0 - 0.5 * iron_mask)
    return bake_relief(rgb, height * 3.1, strength=0.48, ao=ao)


def tex_church_gilded_altar() -> Image.Image:
    """
    Matthias Church Neo-Gothic burnished antique Hungarian gold-leaf & carved gilded filigree (512x512):
    4x4 ornate 128x128 Gothic altar medallions with beaded mouldings, inscribed quatrefoil cusps,
    central embossed 8-petal floral boss, corner foliate scrolls, hammered gold micro-sheen,
    and rich antique bronze-gold crevice AO (highlights RGB ~ 212, 168, 74; crevices ~ 132, 92, 34).
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=281, octaves=(4, 8, 16, 32, 64), weights=(0.35, 0.28, 0.18, 0.12, 0.07))
    n_ham = _periodic_fbm(H, W, seed=282, octaves=(32, 64, 128, 256), weights=(0.24, 0.30, 0.26, 0.20))

    # 4x4 Gothic altar filigree coffers (128x128 px each)
    cell = 128.0
    lx = np.mod(xx, cell)
    ly = np.mod(yy, cell)
    cx = lx - 64.0
    cy = ly - 64.0
    ax = np.abs(cx)
    ay = np.abs(cy)
    rad = np.hypot(cx, cy)
    ang = np.arctan2(cy, cx)

    # 1. Outer raised moulded frame + recessed dark groove + embossed gold pearl beading
    edge_d = np.minimum(np.minimum(lx, cell - lx), np.minimum(ly, cell - ly))
    outer_rib = np.clip(1.0 - np.abs(edge_d - 3.0) / 3.0, 0.0, 1.0)
    inner_rib = np.clip(1.0 - np.abs(edge_d - 11.5) / 2.2, 0.0, 1.0)
    frame_groove = np.exp(-((edge_d - 7.2) / 1.9) ** 2)

    # Embossed pearls every 16px along the frame channel (centered at edge_d = 7.2)
    bead_x = np.mod(lx - 8.0, 16.0) - 8.0
    bead_y = np.mod(ly - 8.0, 16.0) - 8.0
    d_bead_h = np.hypot(bead_x, np.minimum(np.abs(ly - 7.2), np.abs((cell - ly) - 7.2)))
    d_bead_v = np.hypot(np.minimum(np.abs(lx - 7.2), np.abs((cell - lx) - 7.2)), bead_y)
    d_bead = np.minimum(d_bead_h, d_bead_v)
    bead_h = np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, d_bead / 3.1) ** 2))

    # 2. Inscribed Neo-Gothic quatrefoil & diamond cusp tracery ring
    d_lobe = np.minimum(
        np.minimum(np.hypot(cx - 21.0, cy), np.hypot(cx + 21.0, cy)),
        np.minimum(np.hypot(cx, cy - 21.0), np.hypot(cx, cy + 21.0)),
    )
    q_sdf = np.minimum(d_lobe - 22.0, np.maximum(ax, ay) - 27.0)
    q_rib = np.clip(1.0 - np.abs(q_sdf) / 3.2, 0.0, 1.0) ** 0.85
    # Pointed Gothic outer diamond fillet intersecting the quatrefoil
    diam_sdf = (ax + ay) / np.sqrt(2.0) - 34.5
    diam_rib = np.clip(1.0 - np.abs(diam_sdf) / 2.6, 0.0, 1.0) ** 0.85
    in_q_interior = (q_sdf < -2.2)

    # 3. Central embossed 8-petal Hungarian Gothic rosette & domed cabochon boss
    petal_r = 14.5 + 4.8 * np.cos(8.0 * ang)
    rosette_petals = np.clip((petal_r - rad) / 4.0, 0.0, 1.0) * np.clip((rad - 5.5) / 2.5, 0.0, 1.0) * (
        0.55 + 0.45 * np.cos(8.0 * ang)
    )
    rosette_ring = np.exp(-((rad - 17.5) / 2.0) ** 2)
    boss_dome = np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, rad / 8.5) ** 2))

    # 4. Crisp corner foliate Gothic trefoil scrollwork in the 4 spandrels outside the quatrefoil
    in_spandrel = (q_sdf > 2.5) & (edge_d > 12.5)
    # 3 crisp embossed fleur-de-lis / trefoil leaf lobes tucked cleanly into each corner
    d_tref_mid = np.hypot(ax - 41.5, ay - 41.5)
    d_tref_s1 = np.hypot(ax - 44.5, ay - 33.5)
    d_tref_s2 = np.hypot(ax - 33.5, ay - 44.5)
    tref_body = np.maximum.reduce([
        np.clip((6.2 - d_tref_mid) / 2.2, 0.0, 1.0),
        np.clip((4.6 - d_tref_s1) / 1.8, 0.0, 1.0),
        np.clip((4.6 - d_tref_s2) / 1.8, 0.0, 1.0),
    ])
    tref_stem = np.clip((2.4 - np.abs(ax - ay)) / 1.4, 0.0, 1.0) * np.clip((ax - 30.0) / 4.0, 0.0, 1.0) * np.clip((45.0 - ax) / 4.0, 0.0, 1.0)
    corner_scroll = in_spandrel.astype(np.float32) * np.maximum(0.84 * tref_body, 0.68 * tref_stem)

    # Fine punch-stippled (punched goldsmith background) + delicate inner quatrefoil radiating ribs
    stipple = 0.5 + 0.5 * np.sin(xx * np.pi / 2.0) * np.sin(yy * np.pi / 2.0)
    inner_rays = in_q_interior.astype(np.float32) * np.clip((rad - 18.0) / 4.0, 0.0, 1.0) * (
        0.5 + 0.5 * np.cos(16.0 * ang)
    ) ** 2 * 0.22
    raised = np.maximum.reduce([
        outer_rib * 0.90,
        inner_rib * 0.80,
        bead_h * 0.98,
        q_rib * 0.94,
        diam_rib * 0.78,
        rosette_ring * 0.82,
        rosette_petals * 0.90,
        boss_dome * 1.08,
        corner_scroll * 0.84,
    ])

    bg_level = np.where(in_q_interior, 0.34 + inner_rays, 0.26) + 0.04 * stipple + 0.08 * n_ham
    height = np.maximum(bg_level, raised + 0.06 * n_ham) - 0.14 * frame_groove * (1.0 - bead_h)
    height = np.clip(height, 0.0, 1.25)

    # Radiant burnished antique Hungarian gold-leaf palette:
    # Recessed antique bronze-gold crevices (132, 92, 34) -> Satin gold field (178, 136, 54) ->
    # Burnished gold highlights (212, 168, 74) -> Specular beaten-gold gleam (242, 206, 114)
    t_gold = np.clip((height - 0.14) / 0.76, 0.0, 1.0)
    t_gleam = np.clip((height - 0.68) / 0.38, 0.0, 1.0) ** 1.35
    recess_rgb = np.array([136.0, 96.0, 36.0], dtype=np.float32)[None, None, :]
    burnish_rgb = np.array([218.0, 174.0, 78.0], dtype=np.float32)[None, None, :]
    gleam_rgb = np.array([244.0, 210.0, 118.0], dtype=np.float32)[None, None, :]

    rgb = recess_rgb * (1.0 - t_gold[:, :, None]) + burnish_rgb * t_gold[:, :, None]
    rgb = rgb * (1.0 - 0.48 * t_gleam[:, :, None]) + gleam_rgb * (0.48 * t_gleam[:, :, None])
    # Warm hand-hammered gold-leaf luster & gentle antique tone variation
    rgb[:, :, 0] += 15.0 * (n1 - 0.5) + 12.0 * (n_ham - 0.5)
    rgb[:, :, 1] += 12.0 * (n1 - 0.5) +  9.0 * (n_ham - 0.5)
    rgb[:, :, 2] +=  6.0 * (n1 - 0.5) +  5.0 * (n_ham - 0.5)

    # Crisp antique bronze-gold crevice AO right along filigree ribs, frame channel, and beads
    rib_edge_ao = 1.0 - 0.24 * np.exp(-((np.abs(q_sdf) - 3.6) / 2.2) ** 2)
    ao = (0.76 + 0.24 * np.clip((height - 0.16) / 0.54, 0.0, 1.0)) * rib_edge_ao * (1.0 - 0.22 * frame_groove * (1.0 - bead_h))
    return bake_relief(rgb, height * 2.8, strength=0.44, ao=ao)


def tex_church_polychrome_marble() -> Image.Image:
    """
    Matthias Church Hungarian Siklós/Süttő polychrome veined church marble (512x512):
    Alternating courses of rich burgundy-ochre Siklós veined marble slabs (RGB ~ 124, 58, 52)
    and warm Süttő cream-ivory marble ashlar bands (RGB ~ 214, 200, 176) with subtle gold-ochre
    calcite veins generated via 2-stage domain-warped periodic fBm and polished ashlar bevel joints.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Periodic 2-stage domain warp fields for organic marble veining (seamless on 512x512)
    w1x = _periodic_fbm(H, W, seed=291, octaves=(4, 8, 16, 32), weights=(0.45, 0.30, 0.16, 0.09)) - 0.5
    w1y = _periodic_fbm(H, W, seed=292, octaves=(4, 8, 16, 32), weights=(0.45, 0.30, 0.16, 0.09)) - 0.5
    f_vein_a = _periodic_fbm(H, W, seed=293, octaves=(4, 8, 16, 32, 64), weights=(0.34, 0.28, 0.18, 0.12, 0.08))
    f_vein_b = _periodic_fbm(H, W, seed=294, octaves=(8, 16, 32, 64, 128), weights=(0.30, 0.28, 0.20, 0.13, 0.09))
    n_micro = _periodic_fbm(H, W, seed=295, octaves=(32, 64, 128), weights=(0.40, 0.35, 0.25))

    # Polychrome Matthias Church banded ashlar courses (256px vertical repeat = 2 full bands in 512px):
    # Each 256px band has:
    #   - Burgundy Siklós marble slab course: local y in [0..176) (2 slabs x 256px wide, running bond)
    #   - Cream-ivory Süttő marble stringcourse: local y in [176..256) (4 slabs x 128px wide, staggered)
    band_idx = np.floor(yy / 256.0).astype(np.int32)
    by = np.mod(yy, 256.0)
    is_burgundy = by < 176.0

    # Local slab coordinates, slab IDs, and edge distances for crisp polished ashlar bevel joints
    burg_sx = np.mod(xx + (band_idx % 2) * 128.0, float(W))
    burg_col = np.floor(burg_sx / 256.0).astype(np.int32)
    burg_lx = np.mod(burg_sx, 256.0)
    burg_ly = by
    burg_de = np.minimum(np.minimum(burg_lx, 256.0 - burg_lx), np.minimum(burg_ly, 176.0 - burg_ly))

    cream_sx = np.mod(xx + (band_idx % 2) * 64.0 + 32.0, float(W))
    cream_col = np.floor(cream_sx / 128.0).astype(np.int32)
    cream_lx = np.mod(cream_sx, 128.0)
    cream_ly = by - 176.0
    cream_de = np.minimum(np.minimum(cream_lx, 128.0 - cream_lx), np.minimum(cream_ly, 80.0 - cream_ly))

    dist_e = np.where(is_burgundy, burg_de, cream_de)
    grout = np.clip((dist_e - 1.6) / 2.0, 0.0, 1.0)
    bevel = np.clip((dist_e - 2.2) / 6.5, 0.0, 1.0)

    # Per-slab phase offset so veins break naturally at ashlar mortar joints (while tiling seamlessly!)
    slab_id = np.where(is_burgundy, band_idx * 4 + burg_col, 16 + band_idx * 4 + cream_col)
    rng = np.random.default_rng(296)
    off_x = rng.uniform(0.0, float(W), 32).astype(np.float32)[slab_id % 32]
    off_y = rng.uniform(0.0, float(H), 32).astype(np.float32)[slab_id % 32]
    slab_tint = rng.uniform(0.94, 1.06, 32).astype(np.float32)[slab_id % 32]

    # Sample 2-stage domain-warped marble fields per slab
    sx_w = xx + off_x + 74.0 * w1x
    sy_w = yy + off_y + 74.0 * w1y
    v_a = _sample_periodic_bilinear(f_vein_a, sy_w, sx_w)
    v_b = _sample_periodic_bilinear(f_vein_b, sy_w + 42.0 * (v_a - 0.5), sx_w - 42.0 * (v_a - 0.5))

    # Crisp organic calcite vein ribbons (isolines of domain-warped fBm, zero regular sine stripes)
    primary_vein = np.exp(-((v_b - 0.50) / 0.042) ** 2)
    gold_vein = np.exp(-((v_b - 0.62) / 0.036) ** 2) * np.clip((v_a - 0.35) / 0.45, 0.0, 1.0)
    fine_vein = np.exp(-((v_a - 0.46) / 0.025) ** 2) * 0.65
    cloud = np.clip((v_a - 0.25) / 0.55, 0.0, 1.0)

    # Rich Hungarian Siklós burgundy-ochre marble (RGB ~ 124, 58, 52)
    burg_rgb = np.zeros((H, W, 3), dtype=np.float32)
    burg_rgb[:, :, 0] = (118.0 + 20.0 * cloud + 8.0 * (n_micro - 0.5)) * slab_tint
    burg_rgb[:, :, 1] = ( 54.0 + 14.0 * cloud + 6.0 * (n_micro - 0.5)) * slab_tint
    burg_rgb[:, :, 2] = ( 48.0 + 12.0 * cloud + 5.0 * (n_micro - 0.5)) * slab_tint
    # Pale rose-ivory calcite veins + warm gold-ochre mineral veins inside burgundy slabs
    ivory_vcol = np.array([216.0, 198.0, 178.0], dtype=np.float32)[None, None, :]
    ochre_vcol = np.array([186.0, 142.0,  82.0], dtype=np.float32)[None, None, :]
    w_iv = np.clip(0.68 * primary_vein + 0.35 * fine_vein, 0.0, 0.82)[:, :, None]
    w_oc = np.clip(0.72 * gold_vein, 0.0, 0.72)[:, :, None]
    burg_rgb = burg_rgb * (1.0 - w_iv) + ivory_vcol * w_iv
    burg_rgb = burg_rgb * (1.0 - w_oc) + ochre_vcol * w_oc

    # Warm Süttő cream-ivory veined church marble (RGB ~ 214, 200, 176)
    cream_rgb = np.zeros((H, W, 3), dtype=np.float32)
    cream_rgb[:, :, 0] = (212.0 + 12.0 * (cloud - 0.5) + 6.0 * (n_micro - 0.5)) * slab_tint
    cream_rgb[:, :, 1] = (198.0 + 12.0 * (cloud - 0.5) + 6.0 * (n_micro - 0.5)) * slab_tint
    cream_rgb[:, :, 2] = (174.0 + 11.0 * (cloud - 0.5) + 5.0 * (n_micro - 0.5)) * slab_tint
    # Subtle warm gold-ochre & taupe mineral veins inside cream slabs
    taupe_vcol = np.array([154.0, 134.0, 112.0], dtype=np.float32)[None, None, :]
    gold_cvcol = np.array([188.0, 152.0,  98.0], dtype=np.float32)[None, None, :]
    wc_t = np.clip(0.50 * primary_vein + 0.32 * fine_vein, 0.0, 0.62)[:, :, None]
    wc_g = np.clip(0.58 * gold_vein, 0.0, 0.58)[:, :, None]
    cream_rgb = cream_rgb * (1.0 - wc_t) + taupe_vcol * wc_t
    cream_rgb = cream_rgb * (1.0 - wc_g) + gold_cvcol * wc_g

    # Slim inlaid antique-gold-ochre trim fillet along the horizontal course border
    border_d = np.minimum(np.minimum(by, 256.0 - by), np.abs(by - 176.0))
    inlay = np.exp(-((border_d - 6.0) / 1.8) ** 2) * grout
    inlay_rgb = np.array([194.0, 162.0, 102.0], dtype=np.float32)[None, None, :]

    rgb = np.where(is_burgundy[:, :, None], burg_rgb, cream_rgb)
    rgb = rgb * (1.0 - 0.32 * inlay[:, :, None]) + inlay_rgb * (0.32 * inlay[:, :, None])

    # Recessed mortar joint fill
    grout_rgb = np.array([96.0, 84.0, 74.0], dtype=np.float32)[None, None, :]
    rgb = rgb * grout[:, :, None] + grout_rgb * (1.0 - grout[:, :, None])

    # Polished ashlar bevel heightfield + crisp joint AO
    height = grout * (0.34 + 0.52 * bevel + 0.06 * primary_vein + 0.08 * n_micro) + 0.08 * inlay
    ao = 0.56 + 0.44 * (grout * (0.78 + 0.22 * bevel))
    return bake_relief(rgb, height * 2.5, strength=0.36, ao=ao)


def tex_church_carved_oak() -> Image.Image:
    """
    Matthias Church deeply carved dark Gothic walnut/oak ecclesiastical woodwork (512x512):
    2 rows x 4 columns of Gothic choir-stall wainscot panels featuring vertical linenfold flutes,
    pointed Gothic blind-arch tracery heads, carved quatrefoil medallions, direction-matched
    anisotropic oak woodgrain (RGB ~ 76, 48, 28), deep crevice AO, and bold Sobel relief.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Anisotropic periodic woodgrain: vertical grain for stiles/panels, horizontal grain for rails
    g_vert = _periodic_fbm_aniso(H, W, seed=301, specs=((36, 4, 0.36), (72, 8, 0.30), (144, 16, 0.20), (256, 32, 0.14)))
    g_horz = _periodic_fbm_aniso(H, W, seed=302, specs=((4, 36, 0.36), (8, 72, 0.30), (16, 144, 0.20), (32, 256, 0.14)))
    n_var = _periodic_fbm(H, W, seed=303, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))

    # 2 rows x 4 columns of Gothic wainscot panels (each bay 128px wide x 256px tall)
    bw, bh = 128.0, 256.0
    lx = np.mod(xx, bw)
    ly = np.mod(yy, bh)
    ax = np.abs(lx - 64.0)  # [0..64]

    # Outer mortised stiles (ax >= 48) and horizontal rails (ly < 18 or ly > 238)
    in_rail = (ly < 18.0) | (ly > 238.0)
    in_stile = (ax >= 48.0) & (~in_rail)
    in_frame = in_rail | in_stile

    # Subtle joinery seam lines at panel edges & rail-to-stile mortises
    stile_edge = np.minimum(lx, bw - lx)
    rail_edge = np.minimum(ly, bh - ly)
    joint_seam = np.clip(np.minimum(stile_edge, rail_edge) / 2.0, 0.0, 1.0)
    # Pegged oak mortise dowels at stile/rail corners
    d_peg = np.hypot(ax - 55.5, np.minimum(np.abs(ly - 9.0), np.abs(ly - 247.0)))
    peg_h = np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, d_peg / 3.2) ** 2))

    # Stepped chamfered inner frame moulding around the recessed panel [ax < 48, 18 <= ly <= 238]
    dx_in = 48.0 - ax
    dy_in = np.minimum(ly - 18.0, 238.0 - ly)
    d_in = np.minimum(dx_in, dy_in)
    in_panel = (dx_in > 0.0) & (dy_in > 0.0)
    in_mould = in_panel & (d_in < 8.0)
    mould_prof = np.where(in_mould, 0.42 + 0.48 * np.clip(1.0 - d_in / 8.0, 0.0, 1.0) ** 0.75, 0.0)

    # Interior carved field: ax < 40, ly in [26..230]
    in_field = in_panel & (d_in >= 8.0)

    # --- UPPER SECTION (ly in [26..118]): Pointed Gothic Blind-Arch Tracery & Carved Quatrefoil ---
    # Outer pointed equilateral arch springing at y=106, half-width 36, arch radius 68
    hw_a, y_sp, r_a = 36.0, 106.0, 68.0
    sdf_arch = np.where(
        ly <= y_sp,
        np.hypot(ax + (r_a - hw_a), ly - y_sp) - r_a,
        ax - hw_a,
    )
    in_upper = in_field & (ly <= 118.0)
    arch_rib = in_upper & (np.abs(sdf_arch) < 3.8)
    # Twin pointed sub-arches inside the main blind arch + central mullion rib
    ax_sub = np.abs(ax - 17.5)
    sdf_sub = np.hypot(ax_sub + 14.5, ly - 110.0) - 29.0
    sub_rib = in_upper & (sdf_arch < 0.0) & (np.abs(sdf_sub) < 2.8) & (ly <= 112.0) & (ly >= 82.0)
    mull_rib = in_upper & (sdf_arch < 0.0) & (ax < 2.6) & (ly >= 96.0)
    transom_rib = in_field & (np.abs(ly - 116.0) < 3.6)

    # Carved Gothic quatrefoil medallion in the pointed arch head centered at (64, 66)
    qx, qy = lx - 64.0, ly - 66.0
    qr = np.hypot(qx, qy)
    q_lobes = np.minimum(
        np.minimum(np.hypot(qx - 7.5, qy), np.hypot(qx + 7.5, qy)),
        np.minimum(np.hypot(qx, qy - 7.5), np.hypot(qx, qy + 7.5)),
    )
    q_ring = in_upper & (np.abs(qr - 16.5) < 2.6)
    q_cusp = in_upper & (qr < 15.5) & (q_lobes > 6.0) & (qr > 3.5)
    q_recess = in_upper & (qr < 15.5) & (~q_cusp)

    # Spandrel carved trefoil niches outside the main arch in upper corners
    sp_r = np.hypot(ax - 30.5, ly - 40.0)
    sp_niche = in_upper & (sdf_arch > 4.2) & (sp_r < 7.8)

    tracery_carve = arch_rib | sub_rib | mull_rib | transom_rib | q_ring | q_cusp
    upper_recess = in_upper & (~tracery_carve)

    # --- LOWER SECTION (ly in [120..230]): Traditional Gothic Linenfold Carving ---
    in_linen = in_field & (ly >= 120.0)
    # 3 crisp pleated vertical linenfold scrolls across the 80px inner panel width
    # Fold envelope tapers into notched S-scroll folded ends near ly=126 and ly=224
    scroll_y = np.clip(np.minimum(ly - 123.0, 227.0 - ly) / 14.0, 0.0, 1.0)
    # Crisp pleated fold cross-section (3 vertical ridges + recessed flanking valleys)
    fold_phase = (ax / 38.0) * 3.0 * np.pi
    pleat_main = 0.5 + 0.5 * np.cos(fold_phase)
    # Sharp carved linenfold ridge crest + double-lip scroll edge at top/bottom
    pleat_sharp = pleat_main ** 0.72
    scroll_lip = np.exp(-((np.minimum(np.abs(ly - 131.0), np.abs(ly - 219.0))) / 3.2) ** 2) * (0.4 + 0.6 * pleat_main)
    linen_h = np.where(
        in_linen,
        0.22 + 0.56 * scroll_y * pleat_sharp + 0.16 * scroll_lip,
        0.0,
    )
    # Deep shadow trough along linenfold valleys & behind scroll ends
    linen_ao = np.where(
        in_linen,
        0.54 + 0.44 * scroll_y * (0.45 + 0.55 * pleat_sharp),
        1.0,
    )

    # Composite architectural carving heightfield
    height = np.where(in_frame, 0.88 * joint_seam + 0.14 * peg_h, 0.0)
    height = np.where(in_mould, mould_prof, height)
    height = np.where(upper_recess, 0.18 - 0.08 * q_recess.astype(np.float32) - 0.06 * sp_niche.astype(np.float32), height)
    height = np.where(tracery_carve, 0.76, height)
    height = np.where(in_linen, linen_h, height)

    # Direction-matched oak woodgrain rings & fine pores
    grain_raw = np.where(in_rail, g_horz, g_vert)
    wood_rings = 0.5 + 0.5 * np.sin((grain_raw * 7.5 + 0.6 * n_var) * np.pi)
    height = height + 0.06 * grain_raw + 0.03 * wood_rings

    # Rich dark Gothic walnut/oak palette (base RGB ~ 76, 48, 28) with wax-burnished highlights on raised carvings
    burnish = np.clip((height - 0.52) / 0.45, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 74.0 + 24.0 * burnish + 16.0 * (grain_raw - 0.5) + 8.0 * (wood_rings - 0.5) + 8.0 * (n_var - 0.5)
    rgb[:, :, 1] = 46.0 + 18.0 * burnish + 11.0 * (grain_raw - 0.5) + 6.0 * (wood_rings - 0.5) + 6.0 * (n_var - 0.5)
    rgb[:, :, 2] = 27.0 + 11.0 * burnish +  7.0 * (grain_raw - 0.5) + 4.0 * (wood_rings - 0.5) + 4.0 * (n_var - 0.5)

    # Deep crevice AO inside recessed tracery, quatrefoil pockets, linenfold valleys & inner moulding shadow
    ao = np.ones((H, W), dtype=np.float32)
    ao = np.where(in_frame, 0.84 + 0.16 * joint_seam, ao)
    ao = np.where(in_mould, 0.64 + 0.36 * np.clip(1.0 - d_in / 8.0, 0.0, 1.0), ao)
    ao = np.where(upper_recess, 0.52 - 0.10 * q_recess.astype(np.float32) - 0.08 * sp_niche.astype(np.float32), ao)
    ao = np.where(tracery_carve, 0.90, ao)
    ao = np.where(in_linen, linen_ao, ao)
    # Extra shadow right inside the recessed panel perimeter
    inner_edge_ao = np.where(in_field, 0.72 + 0.28 * np.clip((d_in - 8.0) / 10.0, 0.0, 1.0), 1.0)
    ao = np.clip(ao * inner_edge_ao, 0.38, 1.0)

    return bake_relief(rgb, height * 3.0, strength=0.46, ao=ao)


def tex_zsolnay_eosin() -> Image.Image:
    """
    Iridescent emerald-peacock-gold Zsolnay eosin glazed pyrogranite tile pattern (512x512):
    4x4 embossed 128x128 Hungarian Secession / Neo-Renaissance ceramic stove & fireplace tiles
    with bevelled glazed edges, sculpted tulip-and-peacock rosettes, metallic golden-emerald
    eosin luster shifts, and crisp mortar crevice AO.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=311, octaves=(4, 8, 16, 32, 64), weights=(0.34, 0.28, 0.18, 0.12, 0.08))
    n_glaze = _periodic_fbm(H, W, seed=312, octaves=(16, 32, 64, 128), weights=(0.30, 0.30, 0.22, 0.18))

    cell = 128.0
    lx = np.mod(xx, cell)
    ly = np.mod(yy, cell)
    cx = lx - 64.0
    cy = ly - 64.0
    ax = np.abs(cx)
    ay = np.abs(cy)
    rad = np.hypot(cx, cy)
    ang = np.arctan2(cy, cx)

    edge_d = np.minimum(np.minimum(lx, cell - lx), np.minimum(ly, cell - ly))
    grout = np.clip((edge_d - 2.0) / 2.2, 0.0, 1.0)
    bevel = np.clip((edge_d - 2.8) / 9.0, 0.0, 1.0)
    inner_bead = np.exp(-((edge_d - 13.0) / 2.4) ** 2)

    # Central 8-lobe Hungarian tulip/peacock eosin medallion
    petal_r = 28.0 + 7.5 * np.cos(8.0 * ang) + 3.0 * np.cos(4.0 * ang)
    petal_body = np.clip((petal_r - rad) / 4.2, 0.0, 1.0) * np.clip((rad - 9.0) / 3.0, 0.0, 1.0)
    petal_rib = petal_body * (0.55 + 0.45 * np.cos(8.0 * ang))
    eye_ring = np.exp(-((rad - 13.5) / 2.3) ** 2)
    eye_boss = np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, rad / 10.0) ** 2))
    outer_ring = np.exp(-((rad - 39.5) / 2.5) ** 2)

    # Corner embossed Secession leaf fans
    d_cor = np.hypot(ax - 44.0, ay - 44.0)
    cor_leaf = np.clip((11.5 - d_cor) / 3.0, 0.0, 1.0) * (edge_d > 14.0).astype(np.float32)

    ornament = np.maximum.reduce([
        inner_bead * 0.78,
        outer_ring * 0.85,
        petal_rib * 0.92,
        eye_ring * 0.90,
        eye_boss * 1.05,
        cor_leaf * 0.82,
    ])
    height = grout * (0.30 + 0.36 * bevel + 0.44 * ornament + 0.06 * n_glaze)

    # Iridescent Zsolnay eosin glaze: deep peacock-teal -> lush emerald -> metallic gold-bronze crests
    irid_phase = 0.5 + 0.5 * np.sin(3.4 * n1 + 0.06 * (cx + cy) + 2.4 * ornament)
    peacock = np.array([ 18.0,  94.0, 108.0], dtype=np.float32)[None, None, :]
    emerald = np.array([ 32.0, 146.0, 104.0], dtype=np.float32)[None, None, :]
    eosin_gold = np.array([204.0, 174.0,  68.0], dtype=np.float32)[None, None, :]

    rgb = peacock * (1.0 - irid_phase[:, :, None]) + emerald * irid_phase[:, :, None]
    w_gold = np.clip((ornament - 0.38) / 0.58, 0.0, 1.0) ** 1.15
    rgb = rgb * (1.0 - 0.78 * w_gold[:, :, None]) + eosin_gold * (0.78 * w_gold[:, :, None])
    # Glossy metallic glaze micro-shimmer
    sheen = np.clip(n_glaze - 0.58, 0.0, 0.42) * 58.0
    rgb[:, :, 0] += sheen * 1.15 + 10.0 * (n1 - 0.5)
    rgb[:, :, 1] += sheen * 1.10 + 12.0 * (n1 - 0.5)
    rgb[:, :, 2] += sheen * 0.75 +  8.0 * (n1 - 0.5)

    grout_rgb = np.array([72.0, 68.0, 58.0], dtype=np.float32)[None, None, :]
    rgb = rgb * grout[:, :, None] + grout_rgb * (1.0 - grout[:, :, None])
    ao = 0.50 + 0.50 * (grout * (0.76 + 0.24 * bevel))
    return bake_relief(rgb, height * 2.9, strength=0.44, ao=ao)


def tex_foliage_ivy() -> Image.Image:
    """
    Lush multi-layered dark-emerald/forest-green climbing ivy & chestnut foliage (512x512, seamless):
    3 overlapping depth strata of periodic 3-lobed ivy leaves with bright midrib/lateral veins,
    sunlit upper-canopy leaves over deeply shadowed dark-forest understory crevices.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n_bg = _periodic_fbm(H, W, seed=321, octaves=(8, 16, 32, 64), weights=(0.35, 0.30, 0.20, 0.15))

    # Deep shadowed foliage understory background
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 16.0 + 10.0 * n_bg
    rgb[:, :, 1] = 34.0 + 18.0 * n_bg
    rgb[:, :, 2] = 16.0 +  8.0 * n_bg
    height = 0.08 + 0.08 * n_bg
    ao = np.full((H, W), 0.44, dtype=np.float32)

    rng = np.random.default_rng(322)
    # 3 overlapping strata: deep dark ivy -> mid emerald ivy -> sunlit foreground leaves
    layers = [
        (56, 32.0, 44.0, 0.34, 0.62, (28.0,  64.0, 28.0)),
        (52, 26.0, 38.0, 0.62, 0.80, (42.0,  94.0, 38.0)),
        (44, 22.0, 33.0, 0.88, 0.96, (62.0, 126.0, 48.0)),
    ]
    for count, r_min, r_max, h_base, ao_val, base_c in layers:
        for _ in range(count):
            cx = float(rng.uniform(0.0, W))
            cy = float(rng.uniform(0.0, H))
            rad = float(rng.uniform(r_min, r_max))
            theta = float(rng.uniform(0.0, 2.0 * np.pi))
            ct, st = np.cos(theta), np.sin(theta)
            tint = float(rng.uniform(0.84, 1.16))

            # Toroidal periodic signed delta in [-W/2..W/2]
            dx = ((xx - cx + W * 0.5) % W) - W * 0.5
            dy = ((yy - cy + H * 0.5) % H) - H * 0.5
            # Quick bounding check using slice box on wrapped arrays via distance mask
            lx = (dx * ct + dy * st) / rad
            ly = (-dx * st + dy * ct) / rad
            r2 = lx * lx + ly * ly
            near = r2 < 1.35
            if not np.any(near):
                continue

            lx_n = lx[near]
            ly_n = ly[near]
            # 3-lobed ivy leaf silhouette in normalized [-1..1] local coords
            a_l = np.arctan2(ly_n, lx_n)
            r_l = np.sqrt(lx_n * lx_n + ly_n * ly_n + 1e-6)
            lobe_r = 0.72 + 0.24 * np.cos(3.0 * a_l) + 0.10 * np.cos(5.0 * a_l) - 0.14 * np.exp(-((a_l - np.pi) ** 2) * 3.0)
            # Soft drop shadow right around each leaf onto the layer below
            sh_mask = np.clip((lobe_r + 0.18 - r_l) / 0.18, 0.0, 1.0)
            leaf_m = np.clip((lobe_r - r_l) / 0.08, 0.0, 1.0)
            if not np.any(leaf_m > 0.01):
                continue

            # Midrib + diagonal lateral veins
            midrib = np.exp(-((ly_n) / 0.06) ** 2) * np.clip(1.0 - np.abs(lx_n - 0.15) / 0.78, 0.0, 1.0)
            lat_v = np.exp(-((np.abs(ly_n) - 0.52 * np.maximum(0.0, lx_n + 0.35)) / 0.055) ** 2) * (r_l < lobe_r * 0.82)
            vein = np.clip(midrib + 0.65 * lat_v, 0.0, 1.0)

            dome = np.clip(1.0 - (r_l / np.maximum(lobe_r, 0.2)) ** 2, 0.0, 1.0)
            h_leaf = h_base + 0.18 * dome + 0.06 * vein

            lr = (base_c[0] * tint + 24.0 * vein + 14.0 * dome)
            lg = (base_c[1] * tint + 32.0 * vein + 18.0 * dome)
            lb = (base_c[2] * tint + 12.0 * vein +  8.0 * dome)

            # Darken under-layer slightly for contact shadow, then paint leaf on top
            ao_cur = ao[near] * (1.0 - 0.32 * sh_mask * (1.0 - leaf_m))
            ao[near] = ao_cur * (1.0 - leaf_m) + (ao_val * (0.86 + 0.14 * dome)) * leaf_m
            height[near] = height[near] * (1.0 - leaf_m) + h_leaf * leaf_m
            rgb[near, 0] = rgb[near, 0] * (1.0 - leaf_m) + lr * leaf_m
            rgb[near, 1] = rgb[near, 1] * (1.0 - leaf_m) + lg * leaf_m
            rgb[near, 2] = rgb[near, 2] * (1.0 - leaf_m) + lb * leaf_m

    return bake_relief(rgb, height * 2.8, strength=0.42, ao=np.clip(ao, 0.36, 1.0))


def tex_foliage_bark() -> Image.Image:
    """
    Deeply fissured weathered chestnut/linden tree bark (512x512, seamless):
    Domain-warped vertical ridged bark plates separated by deep shadowed fissures,
    subtle horizontal lenticels, weathered grey-brown wood fiber & olive-moss accents.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    wx = _periodic_fbm_aniso(H, W, seed=331, specs=((8, 4, 0.45), (16, 8, 0.35), (32, 16, 0.20))) - 0.5
    wy = _periodic_fbm_aniso(H, W, seed=332, specs=((8, 4, 0.45), (16, 8, 0.35), (32, 16, 0.20))) - 0.5

    f_ridge = _periodic_fbm_aniso(H, W, seed=333, specs=((14, 3, 0.42), (28, 6, 0.34), (56, 12, 0.24)), ridged=True)
    f_fine  = _periodic_fbm_aniso(H, W, seed=334, specs=((64, 14, 0.45), (128, 28, 0.35), (192, 48, 0.20)))
    f_moss  = _periodic_fbm(H, W, seed=335, octaves=(6, 12, 24, 48), weights=(0.35, 0.30, 0.20, 0.15))

    ridge_w = _sample_periodic_bilinear(f_ridge, yy + 32.0 * wy, xx + 24.0 * wx)
    # Carve deep vertical fissures where ridge_w dips low, broad plates on ridges
    plate = np.clip((ridge_w - 0.26) / 0.56, 0.0, 1.0) ** 0.82
    # Subtle horizontal bark cracks / lenticels across raised plates
    crack_h = np.exp(-((np.mod(yy + 18.0 * wy, 48.0) - 24.0) / 2.2) ** 2) * (f_fine < 0.48)
    height = np.clip(plate * (0.78 + 0.22 * f_fine) - 0.18 * crack_h * plate, 0.0, 1.0)

    # Weathered Buda chestnut/linden bark palette
    fissure_rgb = np.array([ 38.0,  30.0,  24.0], dtype=np.float32)[None, None, :]
    plate_rgb   = np.array([104.0,  86.0,  68.0], dtype=np.float32)[None, None, :]
    hi_rgb      = np.array([134.0, 118.0,  98.0], dtype=np.float32)[None, None, :]

    rgb = fissure_rgb * (1.0 - plate[:, :, None]) + plate_rgb * plate[:, :, None]
    w_hi = np.clip((height - 0.62) / 0.38, 0.0, 1.0)[:, :, None]
    rgb = rgb * (1.0 - 0.45 * w_hi) + hi_rgb * (0.45 * w_hi)
    rgb += (f_fine[:, :, None] - 0.5) * 18.0

    # Subtle Castle Hill mossy lichen flecks in sheltered upper crevices
    moss_m = np.clip((f_moss - 0.62) / 0.24, 0.0, 1.0) * (1.0 - 0.45 * plate)
    moss_col = np.array([64.0, 86.0, 48.0], dtype=np.float32)[None, None, :]
    rgb = rgb * (1.0 - 0.48 * moss_m[:, :, None]) + moss_col * (0.48 * moss_m[:, :, None])

    ao = np.clip(0.40 + 0.60 * plate - 0.14 * crack_h, 0.35, 1.0)
    return bake_relief(rgb, height * 3.4, strength=0.46, ao=ao)


def tex_geranium_box() -> Image.Image:
    """
    Vibrant scarlet-crimson Hungarian window-box geranium flower clusters nestled in dark-emerald leaves (512x512, seamless):
    Authentic Castle District Baroque balcony/window-box floral foliage with lush scalloped leaves,
    multi-petal scarlet/vermilion flower umbels, deep shadowed leaf crevices, and crisp Sobel+AO relief.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=341, octaves=(8, 16, 32, 64), weights=(0.35, 0.30, 0.20, 0.15))

    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 18.0 + 10.0 * n1
    rgb[:, :, 1] = 36.0 + 16.0 * n1
    rgb[:, :, 2] = 16.0 +  8.0 * n1
    height = 0.08 + 0.08 * n1
    ao = np.full((H, W), 0.44, dtype=np.float32)

    rng = np.random.default_rng(342)
    # 1. Lush bed of rounded scalloped geranium leaves
    for _ in range(95):
        cx = float(rng.uniform(0.0, W))
        cy = float(rng.uniform(0.0, H))
        rad = float(rng.uniform(22.0, 38.0))
        phase = float(rng.uniform(0.0, 2.0 * np.pi))
        tint = float(rng.uniform(0.82, 1.18))
        dx = ((xx - cx + W * 0.5) % W) - W * 0.5
        dy = ((yy - cy + H * 0.5) % H) - H * 0.5
        r = np.hypot(dx, dy) / rad
        near = r < 1.25
        if not np.any(near):
            continue
        ang = np.arctan2(dy[near], dx[near]) + phase
        rn = r[near]
        edge = 0.86 + 0.12 * np.cos(7.0 * ang)
        lm = np.clip((edge - rn) / 0.09, 0.0, 1.0)
        if not np.any(lm > 0.01):
            continue
        dome = np.clip(1.0 - (rn / edge) ** 2, 0.0, 1.0)
        zone_ring = np.exp(-((rn - 0.52) / 0.14) ** 2) * 0.18
        rgb[near, 0] = rgb[near, 0] * (1.0 - lm) + (34.0 * tint - 8.0 * zone_ring + 14.0 * dome) * lm
        rgb[near, 1] = rgb[near, 1] * (1.0 - lm) + (86.0 * tint - 16.0 * zone_ring + 22.0 * dome) * lm
        rgb[near, 2] = rgb[near, 2] * (1.0 - lm) + (32.0 * tint + 8.0 * dome) * lm
        height[near] = height[near] * (1.0 - lm) + (0.36 + 0.24 * dome) * lm
        ao[near] = ao[near] * (1.0 - lm) + (0.72 + 0.18 * dome) * lm

    # 2. Vibrant scarlet-crimson geranium flower umbel clusters (each cluster = 7..10 florets)
    for _ in range(34):
        ux = float(rng.uniform(0.0, W))
        uy = float(rng.uniform(0.0, H))
        n_florets = int(rng.integers(7, 11))
        for _ in range(n_florets):
            fx = (ux + float(rng.normal(0.0, 16.0))) % W
            fy = (uy + float(rng.normal(0.0, 16.0))) % H
            frad = float(rng.uniform(9.5, 16.5))
            rot = float(rng.uniform(0.0, 2.0 * np.pi))
            bright = float(rng.uniform(0.86, 1.15))
            dx = ((xx - fx + W * 0.5) % W) - W * 0.5
            dy = ((yy - fy + H * 0.5) % H) - H * 0.5
            r = np.hypot(dx, dy) / frad
            near = r < 1.30
            if not np.any(near):
                continue
            ang = np.arctan2(dy[near], dx[near]) + rot
            rn = r[near]
            # 5-petal geranium floret silhouette
            petal_r = 0.78 + 0.22 * np.cos(5.0 * ang)
            sh = np.clip((petal_r + 0.20 - rn) / 0.20, 0.0, 1.0)
            fm = np.clip((petal_r - rn) / 0.10, 0.0, 1.0)
            if not np.any(fm > 0.01):
                continue
            cup = np.clip(1.0 - (rn / petal_r) ** 1.6, 0.0, 1.0)
            center_dark = np.exp(-(rn / 0.24) ** 2)
            # Rich scarlet-crimson petals with warm vermilion rims & deep carmine heart
            pr = (218.0 * bright + 24.0 * (1.0 - cup) - 72.0 * center_dark)
            pg = ( 30.0 * bright + 28.0 * (1.0 - cup) - 18.0 * center_dark)
            pb = ( 36.0 * bright + 14.0 * (1.0 - cup) - 16.0 * center_dark)
            ao[near] = ao[near] * (1.0 - 0.28 * sh * (1.0 - fm))
            ao[near] = ao[near] * (1.0 - fm) + (0.86 + 0.14 * (1.0 - center_dark)) * fm
            height[near] = height[near] * (1.0 - fm) + (0.76 + 0.24 * (1.0 - 0.5 * center_dark) * (0.6 + 0.4 * cup)) * fm
            rgb[near, 0] = rgb[near, 0] * (1.0 - fm) + pr * fm
            rgb[near, 1] = rgb[near, 1] * (1.0 - fm) + pg * fm
            rgb[near, 2] = rgb[near, 2] * (1.0 - fm) + pb * fm

    return bake_relief(rgb, height * 2.8, strength=0.40, ao=np.clip(ao, 0.36, 1.0))


def tex_shelter_sign() -> Image.Image:
    """
    1943 weathered Budapest Sóskút limestone air-raid shelter plaque (512x512, clamped):
    Chiseled stone tablet with beveled recessed frame, weathered patina, corner iron bolts,
    and authentic dark-charcoal stenciled Hungarian lettering 'ÓVÓHELY / LÉGOLTALOM →'.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=351, octaves=(4, 8, 16, 32, 64), weights=(0.35, 0.28, 0.18, 0.12, 0.07))
    n2 = _periodic_fbm(H, W, seed=352, octaves=(32, 64, 128), weights=(0.40, 0.35, 0.25))

    # Warm weathered limestone stone base
    edge = np.minimum(np.minimum(xx, W - 1.0 - xx), np.minimum(yy, H - 1.0 - yy))
    bevel = np.clip((edge - 10.0) / 16.0, 0.0, 1.0)
    groove = np.exp(-((edge - 34.0) / 3.5) ** 2)
    height = 0.28 + 0.56 * bevel - 0.26 * groove + 0.10 * n1 + 0.06 * n2

    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 204.0 + 22.0 * (n1 - 0.5) + 12.0 * (n2 - 0.5) - 18.0 * groove
    rgb[:, :, 1] = 194.0 + 20.0 * (n1 - 0.5) + 11.0 * (n2 - 0.5) - 18.0 * groove
    rgb[:, :, 2] = 172.0 + 18.0 * (n1 - 0.5) + 10.0 * (n2 - 0.5) - 16.0 * groove
    # Subtle rain-drip grime near top and bottom
    grime = 0.88 + 0.12 * np.clip(edge / 42.0, 0.0, 1.0)
    rgb *= grime[:, :, None]

    base_img = bake_relief(rgb, height * 2.6, strength=0.38, ao=0.72 + 0.28 * bevel * (1.0 - 0.35 * groove))

    # Draw authentic 1943 Hungarian stenciled civil-defense typography on an overlay mask
    mask_im = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask_im)
    f_big = ImageFont.truetype(FONT_SANS_B, 72)
    f_sub = ImageFont.truetype(FONT_SANS_B, 42)
    f_sm  = ImageFont.truetype(FONT_SERIF_B, 20)

    # Outer stencil frame lines
    md.rectangle([52, 52, W - 52, H - 52], outline=235, width=6)
    md.rectangle([66, 66, W - 66, 130], fill=220)
    md.text((256, 196), "ÓVÓHELY", font=f_big, fill=248, anchor="mm")
    md.line([(82, 244), (430, 244)], fill=230, width=5)
    md.text((256, 290), "LÉGOLTALOM", font=f_sub, fill=242, anchor="mm")
    # Bold right-pointing shelter arrow "→"
    md.polygon([(126, 354), (318, 354), (318, 330), (392, 372), (318, 414), (318, 390), (126, 390)], fill=248)

    # Weather the stencil paint slightly with stone pitting so limestone shows through
    st_m = (np.asarray(mask_im, dtype=np.float32) / 255.0) * np.clip(0.76 + 0.42 * n2, 0.55, 1.0)
    out = np.asarray(base_img, dtype=np.float32)
    ink = np.array([28.0, 30.0, 34.0], dtype=np.float32)[None, None, :]
    out = out * (1.0 - 0.90 * st_m[:, :, None]) + ink * (0.90 * st_m[:, :, None])

    img_out = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img_out)
    # Inverted cream stencil header inside dark bar + footer + rusted iron mounting bolts
    d.text((256, 98), "BUDAPEST · I. KERÜLET · 1943", font=f_sm, fill=(230, 220, 196), anchor="mm")
    d.text((256, 438), "VÁRBARLANG KAZAMATA", font=f_sm, fill=(44, 42, 38), anchor="mm")
    for bx, by in ((32, 32), (W - 32, 32), (32, H - 32), (W - 32, H - 32)):
        d.ellipse([bx - 10, by - 10, bx + 10, by + 10], fill=(56, 48, 42), outline=(126, 86, 54), width=3)
    return img_out


def tex_ruszwurm_sign() -> Image.Image:
    """
    1943 vintage Budapest dark-burgundy & gold-leaf vitrified enamel sign (512x512, clamped):
    Iconic Castle District Biedermeier/Art-Deco confectioner sign 'RUSZWURM CUKRÁSZDA'
    with gilded filigree borders, corner flourishes, brass rivets & subtle aged enamel sheen.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=361, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))

    # Deep vitrified burgundy enamel with subtle diagonal convex enamel sheen
    sheen = np.exp(-(((xx + 0.75 * yy - 390.0) / 145.0) ** 2))
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 84.0 + 26.0 * sheen + 10.0 * (n1 - 0.5)
    rgb[:, :, 1] = 18.0 + 10.0 * sheen +  5.0 * (n1 - 0.5)
    rgb[:, :, 2] = 24.0 + 10.0 * sheen +  5.0 * (n1 - 0.5)

    edge = np.minimum(np.minimum(xx, W - 1.0 - xx), np.minimum(yy, H - 1.0 - yy))
    bevel = np.clip((edge - 6.0) / 14.0, 0.0, 1.0)
    rgb *= (0.72 + 0.28 * bevel)[:, :, None]

    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)

    gold_hi = (238, 198, 96)
    gold_md = (198, 156, 62)
    cream   = (246, 236, 206)

    # Double ornamental gold enamel frame + Biedermeier corner medallions
    d.rounded_rectangle([16, 16, W - 17, H - 17], radius=22, outline=gold_md, width=6)
    d.rounded_rectangle([30, 30, W - 31, H - 31], radius=16, outline=gold_hi, width=3)
    for cx, cy in ((50, 50), (W - 50, 50), (50, H - 50), (W - 50, H - 50)):
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], outline=gold_hi, width=3)
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(64, 52, 34), outline=gold_hi, width=2)

    f_title = ImageFont.truetype(FONT_SERIF_B, 64)
    f_sub   = ImageFont.truetype(FONT_SERIF_B, 42)
    f_yr    = ImageFont.truetype(FONT_SERIF_B, 22)
    f_sm    = ImageFont.truetype(FONT_SERIF, 18)

    # Vintage crown / pastry crest at top
    d.polygon([(224, 114), (234, 82), (248, 102), (256, 76), (264, 102), (278, 82), (288, 114)], fill=gold_hi, outline=gold_md, width=2)
    d.rectangle([222, 114, 290, 122], fill=gold_md)

    d.text((256, 196), "RUSZWURM", font=f_title, fill=gold_hi, anchor="mm")
    d.line([(68, 240), (444, 240)], fill=gold_md, width=3)
    d.ellipse([248, 232, 264, 248], fill=gold_hi)
    d.text((256, 294), "CUKRÁSZDA", font=f_sub, fill=cream, anchor="mm")
    d.text((256, 356), "· ALAPÍTVA 1827 ·", font=f_yr, fill=gold_hi, anchor="mm")
    d.text((256, 404), "BUDAVÁR · SZENTHÁROMSÁG U. 7.", font=f_sm, fill=cream, anchor="mm")
    d.text((256, 438), "KÁVÉ · SÜTEMÉNY · FAGYLALT", font=f_sm, fill=gold_md, anchor="mm")

    arr = np.asarray(img, dtype=np.float32)
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    h_field = 0.55 * bevel + 0.35 * lum + 0.10 * n1
    return bake_relief(arr, h_field * 2.0, strength=0.26, ao=0.80 + 0.20 * bevel)


def tex_litfas_poster() -> Image.Image:
    """
    1943 Budapest cylindrical advertising pillar (Litfaßsäule / hirdetőoszlop) collage (512x512, seamless X wrap):
    4 side-by-side vintage Hungarian posters (M. Kir. Operaház, Uránia Cinema, Stühmer Chocolate,
    Tungsram & Műcsarnok Exhibition) between cast-iron pillar trim bands with pasted-paper weathering.
    """
    W, H = 512, 512
    img = Image.new("RGB", (W, H), (44, 52, 46))
    d = ImageDraw.Draw(img)

    # Top & bottom dark-green Budapest cast-iron pillar collar bands
    d.rectangle([0, 0, W - 1, 26], fill=(38, 52, 44))
    d.rectangle([0, 26, W - 1, 32], fill=(166, 138, 72))
    d.rectangle([0, H - 32, W - 1, H - 26], fill=(166, 138, 72))
    d.rectangle([0, H - 26, W - 1, H - 1], fill=(38, 52, 44))

    f_h = ImageFont.truetype(FONT_SANS_B, 19)
    f_b = ImageFont.truetype(FONT_SERIF_B, 22)
    f_s = ImageFont.truetype(FONT_SANS_B, 13)
    f_t = ImageFont.truetype(FONT_SERIF, 12)

    # Panel 0 [0..128]: M. KIR. OPERAHÁZ (Bánk Bán)
    d.rectangle([2, 38, 125, 474], fill=(236, 226, 196), outline=(36, 44, 38), width=3)
    d.rectangle([8, 44, 119, 108], fill=(34, 62, 50))
    d.text((64, 66), "OPERAHÁZ", font=f_h, fill=(244, 218, 138), anchor="mm")
    d.text((64, 92), "1943. ÉVAD", font=f_s, fill=(232, 228, 210), anchor="mm")
    d.text((64, 152), "ERKEL", font=f_s, fill=(148, 32, 28), anchor="mm")
    d.text((64, 184), "BÁNK", font=f_b, fill=(26, 24, 22), anchor="mm")
    d.text((64, 212), "BÁN", font=f_b, fill=(26, 24, 22), anchor="mm")
    d.arc([36, 246, 92, 318], 0, 180, fill=(162, 118, 42), width=4)
    for lx in (54, 64, 74):
        d.line([(lx, 256), (lx, 314)], fill=(162, 118, 42), width=2)
    d.rectangle([32, 314, 96, 324], fill=(42, 36, 30))
    d.text((64, 370), "NEMZETI OPERA", font=f_s, fill=(148, 32, 28), anchor="mm")
    d.text((64, 412), "ESTE 7 ÓRA", font=f_s, fill=(36, 32, 28), anchor="mm")
    d.text((64, 448), "ANDRÁSSY ÚT", font=f_t, fill=(76, 68, 58), anchor="mm")

    # Panel 1 [128..256]: URÁNIA MOZGÓ (1943 Budapest Cinema)
    d.rectangle([130, 38, 253, 474], fill=(24, 42, 78), outline=(232, 184, 68), width=3)
    d.polygon([(140, 260), (244, 128), (244, 210), (140, 300)], fill=(236, 198, 92))
    d.ellipse([162, 174, 222, 234], fill=(182, 42, 34), outline=(248, 236, 198), width=3)
    d.text((192, 68), "URÁNIA", font=f_b, fill=(248, 212, 86), anchor="mm")
    d.text((192, 98), "FILMSZÍNHÁZ", font=f_s, fill=(242, 244, 248), anchor="mm")
    d.rectangle([138, 316, 246, 382], fill=(176, 38, 30))
    d.text((192, 338), "BUDAPESTI", font=f_s, fill=(252, 244, 220), anchor="mm")
    d.text((192, 362), "BEMUTATÓ", font=f_h, fill=(248, 214, 94), anchor="mm")
    d.text((192, 420), "RÁKÓCZI ÚT 21.", font=f_t, fill=(224, 230, 240), anchor="mm")
    d.text((192, 448), "1943 · MOZGÓ", font=f_t, fill=(236, 198, 108), anchor="mm")

    # Panel 2 [256..384]: STÜHMER CSOKOLÁDÉ
    d.rectangle([258, 38, 381, 474], fill=(104, 26, 28), outline=(232, 192, 108), width=3)
    d.text((320, 74), "STÜHMER", font=f_b, fill=(246, 214, 126), anchor="mm")
    d.text((320, 104), "CSOKOLÁDÉ", font=f_s, fill=(248, 238, 216), anchor="mm")
    d.polygon([(288, 224), (352, 224), (340, 278), (300, 278)], fill=(228, 184, 82), outline=(252, 238, 192), width=2)
    d.ellipse([282, 278, 358, 290], fill=(208, 162, 68))
    d.text((320, 344), "ALAPÍTVA 1868", font=f_t, fill=(242, 218, 168), anchor="mm")
    d.text((320, 384), "BUDAPEST", font=f_h, fill=(246, 214, 126), anchor="mm")
    d.text((320, 446), "SZENTKIRÁLYI U.", font=f_t, fill=(232, 212, 184), anchor="mm")

    # Panel 3 [384..512]: TUNGSRAM & MŰCSARNOK
    d.rectangle([386, 38, 509, 474], fill=(226, 182, 66), outline=(34, 32, 30), width=3)
    d.rectangle([392, 44, 503, 114], fill=(32, 48, 84))
    d.text((448, 68), "TUNGSRAM", font=f_h, fill=(248, 208, 76), anchor="mm")
    d.text((448, 96), "KRYPTON", font=f_s, fill=(242, 244, 248), anchor="mm")
    d.ellipse([416, 142, 480, 206], fill=(252, 240, 178), outline=(32, 48, 84), width=4)
    d.rectangle([436, 206, 460, 226], fill=(78, 80, 86))
    d.rectangle([394, 260, 502, 342], fill=(178, 44, 30))
    d.text((448, 286), "MŰCSARNOK", font=f_s, fill=(252, 244, 224), anchor="mm")
    d.text((448, 314), "KIÁLLÍTÁS", font=f_h, fill=(248, 218, 116), anchor="mm")
    d.text((448, 392), "MAGYAR IPAR", font=f_s, fill=(32, 30, 28), anchor="mm")
    d.text((448, 446), "ÚJPEST · 1943", font=f_t, fill=(56, 48, 38), anchor="mm")

    # Add seamless periodic wheatpaste paper creases & subtle vintage grain (no vignette edges so X wraps cleanly!)
    n_p = _periodic_fbm(H, W, seed=371, octaves=(8, 16, 32, 64), weights=(0.35, 0.30, 0.20, 0.15))
    arr = np.asarray(img, dtype=np.float32) + 14.0 * (n_p[:, :, None] - 0.5)
    # Subtle vertical paper-seam lines at each 128px poster join
    xx = np.arange(W, dtype=np.float32)[None, :]
    seam_d = np.minimum(np.mod(xx, 128.0), 128.0 - np.mod(xx, 128.0))
    seam_ao = 0.84 + 0.16 * np.clip(seam_d / 3.5, 0.0, 1.0)
    h_field = 0.72 + 0.18 * n_p - 0.16 * (1.0 - seam_ao)
    return bake_relief(arr, h_field * 2.0, strength=0.24, ao=np.broadcast_to(seam_ao, (H, W)))


def tex_awning_stripe() -> Image.Image:
    """
    Classic vintage Budapest café awning heavy striped canvas (512x512, seamless):
    Alternating deep burgundy-wine & warm sun-bleached cream stripes with fine woven cloth grain,
    stitched stripe seams, and soft scalloped fabric folds.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=381, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))

    # 8 vertical stripes across 512px (64px each: 4 burgundy + 4 cream)
    stripe_idx = np.floor(xx / 64.0).astype(np.int32)
    is_burg = (stripe_idx % 2) == 0
    sx = np.mod(xx, 64.0)
    seam_d = np.minimum(sx, 64.0 - sx)
    stitch = np.exp(-((seam_d - 2.5) / 1.4) ** 2)

    # Woven heavy awning canvas micro-texture + soft vertical fabric sag folds
    weave = 0.5 * (np.sin(xx * np.pi / 2.0) * np.sin(yy * np.pi / 2.0))
    fold = 0.5 + 0.5 * np.sin(xx * 2.0 * np.pi / 128.0 + 0.35 * np.sin(yy * 2.0 * np.pi / 256.0))
    sag = 0.5 + 0.5 * np.cos(yy * 2.0 * np.pi / 256.0)

    burg_rgb = np.array([134.0, 28.0, 34.0], dtype=np.float32)[None, None, :]
    cream_rgb = np.array([232.0, 220.0, 192.0], dtype=np.float32)[None, None, :]
    rgb = np.where(is_burg[:, :, None], burg_rgb, cream_rgb)

    # Subtle fabric grain & weathered sunlight modulation
    rgb += 12.0 * (n1[:, :, None] - 0.5) + 6.0 * weave[:, :, None]
    # Darken slightly along stitched stripe join
    rgb *= (1.0 - 0.12 * stitch[:, :, None])

    height = 0.45 * fold + 0.25 * sag + 0.15 * n1 + 0.10 * weave - 0.12 * stitch
    ao = 0.84 + 0.16 * (0.65 * fold + 0.35 * sag) * (1.0 - 0.22 * stitch)
    return bake_relief(rgb, height * 2.2, strength=0.34, ao=ao)


def tex_godray_beam() -> Image.Image:
    """
    Ethereal sunlit golden-cream cathedral volumetric god-ray shaft (256x256 RGBA, clamped, two-sided):
    DXT5 alpha smoothly fades to exact 0 at ALL four edges (left, right, top, bottom) so there are
    ZERO hard quad borders, peaking at ~0.29 in the luminous shaft core with delicate gothic lancet streaks.
    """
    W, H = 256, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W - 1)
    v = yy / float(H - 1)

    # Smooth horizontal bell profile fading to exact 0 before u=0 and u=1
    u_inner = np.clip((u - 0.03) / 0.94, 0.0, 1.0)
    horiz = np.maximum(np.sin(np.pi * u_inner), 0.0) ** 2.35

    # Smooth vertical profile: gentle emergence at top stained glass (v=0..0.22) & long airy dissolve to 0 at bottom
    v_inner = np.clip((v - 0.025) / 0.95, 0.0, 1.0)
    v_top = np.clip(v_inner / 0.22, 0.0, 1.0)
    v_top = v_top * v_top * (3.0 - 2.0 * v_top)
    v_bot = np.clip((1.0 - v_inner) / 0.78, 0.0, 1.0)
    v_bot = (v_bot * v_bot * (3.0 - 2.0 * v_bot)) ** 1.35
    vert = v_top * v_bot

    # Subtle sunlit vertical lancet light-streaks & soft airborne incense/dust shimmer
    streaks = (
        0.78
        + 0.14 * np.cos((u - 0.5) * 2.0 * np.pi * 2.2) ** 2
        + 0.08 * np.sin((u - 0.37) * 2.0 * np.pi * 5.0 + 0.4 * v)
    )
    motes = _periodic_fbm(H, W, seed=391, octaves=(4, 8, 16, 32), weights=(0.35, 0.30, 0.20, 0.15))
    shimmer = 0.88 + 0.16 * motes

    # Peak alpha ~0.29 (74/255) — luminous and atmospheric, never opaque!
    alpha_f = np.clip(0.31 * horiz * vert * streaks * shimmer, 0.0, 0.30)
    # Force strict zero-alpha 4px border on all 4 sides so bilinear/DXT5 blocks never leak an edge
    alpha_f[:4, :] = 0.0
    alpha_f[-4:, :] = 0.0
    alpha_f[:, :4] = 0.0
    alpha_f[:, -4:] = 0.0

    # Warm sunlit cream-gold at top core tapering softly to warm cathedral amber-gold
    core_w = np.clip(horiz * (1.0 - 0.45 * v), 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 250.0 + 5.0 * core_w
    rgb[:, :, 1] = 222.0 + 26.0 * core_w
    rgb[:, :, 2] = 154.0 + 62.0 * core_w

    rgba = np.concatenate([
        np.clip(np.round(rgb), 0.0, 255.0),
        np.clip(np.round(alpha_f * 255.0), 0.0, 255.0)[:, :, None],
    ], axis=2).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def tex_tower_clock() -> Image.Image:
    """
    Ornate Matthias Church Neo-Gothic dark-blue/obsidian & gilded-gold tower clock face (512x512, clamped):
    Gothic trefoil corner spandrels, double gilded bezel, 60-minute chapter ring, crisp Roman numerals I-XII,
    sunburst filigree center medallion, and pierced cathedral hands at 10:10.
    """
    W, H = 512, 512
    cx, cy = 256.0, 256.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xx - cx
    dy = yy - cy
    rr = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    n1 = _periodic_fbm(H, W, seed=392, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))

    # Background: carved dark gothic spandrel stone outside R=232, deep midnight enamel dial inside
    in_dial = rr <= 228.0
    radial_sheen = 0.85 + 0.15 * np.cos(ang * 2.0 - 0.8) + 0.12 * np.exp(-((rr - 110.0) / 80.0) ** 2)
    stone_rgb = np.stack([
        96.0 + 24.0 * (n1 - 0.5),
        90.0 + 22.0 * (n1 - 0.5),
        82.0 + 20.0 * (n1 - 0.5),
    ], axis=-1)
    dial_rgb = np.stack([
        (16.0 + 10.0 * radial_sheen + 6.0 * (n1 - 0.5)),
        (24.0 + 14.0 * radial_sheen + 6.0 * (n1 - 0.5)),
        (46.0 + 22.0 * radial_sheen + 8.0 * (n1 - 0.5)),
    ], axis=-1)
    rgb = np.where(in_dial[:, :, None], dial_rgb, stone_rgb)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)

    gold_hi = (244, 206, 102)
    gold_md = (204, 162, 66)
    gold_dk = (142, 108, 38)
    iron_dk = (24, 26, 32)

    # Outer square gothic carved border + gilded trefoil corner spandrels
    d.rectangle([4, 4, W - 5, H - 5], outline=(42, 38, 34), width=8)
    d.rectangle([14, 14, W - 15, H - 15], outline=gold_dk, width=3)
    for sx, sy in ((54, 54), (W - 54, 54), (54, H - 54), (W - 54, H - 54)):
        d.ellipse([sx - 30, sy - 30, sx + 30, sy + 30], fill=(32, 36, 46), outline=gold_md, width=4)
        # Gothic trefoil lobes
        for k in range(3):
            ka = -np.pi * 0.5 + k * (2.0 * np.pi / 3.0)
            lx = sx + 12.0 * np.cos(ka)
            ly = sy + 12.0 * np.sin(ka)
            d.ellipse([lx - 11, ly - 11, lx + 11, ly + 11], outline=gold_hi, width=3)
        d.ellipse([sx - 5, sy - 5, sx + 5, sy + 5], fill=gold_hi)

    # Concentric gilded gothic clock bezel rings
    d.ellipse([cx - 236, cy - 236, cx + 236, cy + 236], outline=gold_dk, width=10)
    d.ellipse([cx - 228, cy - 228, cx + 228, cy + 228], outline=gold_hi, width=6)
    d.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], outline=gold_md, width=3)
    d.ellipse([cx - 144, cy - 144, cx + 144, cy + 144], outline=gold_md, width=4)
    d.ellipse([cx - 134, cy - 134, cx + 134, cy + 134], outline=gold_dk, width=2)

    # 60 minute ticks + 12 gilded hour diamonds
    for m_i in range(60):
        th = -np.pi * 0.5 + m_i * (2.0 * np.pi / 60.0)
        ca, sa = float(np.cos(th)), float(np.sin(th))
        r0 = 210.0 if (m_i % 5) != 0 else 204.0
        r1 = 224.0
        w_t = 2 if (m_i % 5) != 0 else 4
        col_t = gold_md if (m_i % 5) != 0 else gold_hi
        d.line([(cx + r0 * ca, cy + r0 * sa), (cx + r1 * ca, cy + r1 * sa)], fill=col_t, width=w_t)
        if m_i % 5 == 0:
            mx, my = cx + 144.0 * ca, cy + 144.0 * sa
            d.ellipse([mx - 5, my - 5, mx + 5, my + 5], fill=gold_hi)

    # Ornate gilded sunburst filigree inside inner ring
    for s_i in range(24):
        th = s_i * (2.0 * np.pi / 24.0)
        r_tip = 122.0 if (s_i % 2 == 0) else 86.0
        w_b = 0.08 if (s_i % 2 == 0) else 0.06
        p0 = (cx + 22.0 * np.cos(th - w_b), cy + 22.0 * np.sin(th - w_b))
        p1 = (cx + r_tip * np.cos(th), cy + r_tip * np.sin(th))
        p2 = (cx + 22.0 * np.cos(th + w_b), cy + 22.0 * np.sin(th + w_b))
        d.polygon([p0, p1, p2], fill=gold_md if (s_i % 2 == 0) else gold_dk, outline=gold_hi)
    d.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(22, 32, 56), outline=gold_hi, width=4)
    d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], outline=gold_md, width=2)

    # Crisp gilded Roman numerals I .. XII
    romans = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    f_rom = ImageFont.truetype(FONT_SERIF_B, 36)
    for idx_h, label in enumerate(romans):
        th = -np.pi * 0.5 + idx_h * (2.0 * np.pi / 12.0)
        rx = cx + 176.0 * np.cos(th)
        ry = cy + 176.0 * np.sin(th)
        d.text((rx + 2, ry + 2), label, font=f_rom, fill=(12, 14, 22), anchor="mm")
        d.text((rx, ry), label, font=f_rom, fill=gold_hi, anchor="mm")

    # Ornate pierced gilded cathedral hands (10:10 — symmetrical classic framing)
    def _draw_hand(angle_deg: float, length: float, tail: float, half_w: float):
        th = np.radians(angle_deg - 90.0)
        ca, sa = float(np.cos(th)), float(np.sin(th))
        px, py = -sa, ca
        pts = [
            (cx - tail * ca + half_w * 0.6 * px, cy - tail * sa + half_w * 0.6 * py),
            (cx + (length * 0.72) * ca + half_w * px, cy + (length * 0.72) * sa + half_w * py),
            (cx + length * ca, cy + length * sa),
            (cx + (length * 0.72) * ca - half_w * px, cy + (length * 0.72) * sa - half_w * py),
            (cx - tail * ca - half_w * 0.6 * px, cy - tail * sa - half_w * 0.6 * py),
        ]
        # Drop shadow + gilded hand
        sh_pts = [(x + 4, y + 4) for x, y in pts]
        d.polygon(sh_pts, fill=(10, 12, 18))
        d.polygon(pts, fill=gold_hi, outline=gold_dk)
        # Decorative pierced spade circle
        sx, sy = cx + (length * 0.66) * ca, cy + (length * 0.66) * sa
        d.ellipse([sx - half_w * 1.15, sy - half_w * 1.15, sx + half_w * 1.15, sy + half_w * 1.15], fill=gold_hi, outline=gold_dk, width=2)
        d.ellipse([sx - half_w * 0.55, sy - half_w * 0.55, sx + half_w * 0.55, sy + half_w * 0.55], fill=(22, 32, 56))

    _draw_hand(305.0, 134.0, 32.0, 9.5)   # Hour hand (~10:10)
    _draw_hand(60.0,  194.0, 40.0, 7.0)   # Minute hand (:10)
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=gold_md, outline=iron_dk, width=3)
    d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=gold_hi)

    arr = np.asarray(img, dtype=np.float32)
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    bevel = np.exp(-((rr - 230.0) / 10.0) ** 2) * 0.45
    h_field = 0.50 * lum + bevel + 0.10 * n1
    ao = np.where(in_dial, 0.88 + 0.12 * np.clip(1.0 - (rr / 235.0) ** 4, 0.0, 1.0), 0.82)
    return bake_relief(arr, h_field * 2.4, strength=0.30, ao=ao)


def tex_arany_sas_sign() -> Image.Image:
    """
    1943 vintage Budapest Castle District pharmacy vitrified enamel sign (512x512, clamped):
    'ARANY SAS PATIKA • ALAPÍTVA 1686 • BUDAVÁR' with heraldic golden eagle emblem,
    deep apothecary emerald-green glazed background, gold-leaf filigree frame & brass rivets.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=393, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))

    # Deep apothecary emerald-green enamel with diagonal glazed sheen
    sheen = np.exp(-(((xx + 0.72 * yy - 395.0) / 145.0) ** 2))
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:, :, 0] = 16.0 + 12.0 * sheen + 6.0 * (n1 - 0.5)
    rgb[:, :, 1] = 62.0 + 24.0 * sheen + 10.0 * (n1 - 0.5)
    rgb[:, :, 2] = 44.0 + 16.0 * sheen + 7.0 * (n1 - 0.5)

    edge = np.minimum(np.minimum(xx, W - 1.0 - xx), np.minimum(yy, H - 1.0 - yy))
    bevel = np.clip((edge - 6.0) / 14.0, 0.0, 1.0)
    rgb *= (0.70 + 0.30 * bevel)[:, :, None]

    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)

    gold_hi = (244, 206, 100)
    gold_md = (202, 160, 62)
    gold_dk = (140, 106, 36)
    cream   = (246, 238, 212)

    # Double baroque gold-leaf filigree border + corner medallions
    d.rounded_rectangle([14, 14, W - 15, H - 15], radius=22, outline=gold_md, width=6)
    d.rounded_rectangle([28, 28, W - 29, H - 29], radius=16, outline=gold_hi, width=3)
    for cx_m, cy_m in ((48, 48), (W - 48, 48), (48, H - 48), (W - 48, H - 48)):
        d.ellipse([cx_m - 12, cy_m - 12, cx_m + 12, cy_m + 12], outline=gold_hi, width=3)
        d.ellipse([cx_m - 5, cy_m - 5, cx_m + 5, cy_m + 5], fill=(48, 42, 28), outline=gold_hi, width=2)

    # Heraldic Golden Eagle ('Arany Sas') emblem at top-center (cx=256, cy=134)
    # Spread wings (stylized symmetrical gold-leaf feathers)
    d.polygon([
        (256, 118), (222, 102), (168, 92), (132, 104), (150, 122),
        (170, 134), (194, 142), (226, 148), (256, 152),
    ], fill=gold_hi, outline=gold_dk)
    d.polygon([
        (256, 118), (290, 102), (344, 92), (380, 104), (362, 122),
        (342, 134), (318, 142), (286, 148), (256, 152),
    ], fill=gold_hi, outline=gold_dk)
    # Feather rib incisions
    for sgn in (-1, 1):
        for k, (fx0, fy0, fx1, fy1) in enumerate([
            (32, 114, 110, 104), (30, 126, 98, 120), (26, 138, 82, 136),
        ]):
            d.line([(256 + sgn * fx0, fy0), (256 + sgn * fx1, fy1)], fill=gold_dk, width=2)
    # Eagle torso, tail & crowned head
    d.ellipse([236, 112, 276, 166], fill=gold_md, outline=gold_hi, width=2)
    d.polygon([(242, 162), (270, 162), (282, 192), (256, 184), (230, 192)], fill=gold_hi, outline=gold_dk)
    d.ellipse([242, 84, 270, 114], fill=gold_hi, outline=gold_dk, width=2)
    # Beak & tiny heraldic crown
    d.polygon([(268, 94), (284, 100), (268, 105)], fill=gold_hi)
    d.polygon([(244, 86), (248, 70), (256, 80), (264, 70), (268, 86)], fill=gold_hi, outline=gold_dk)
    # Apothecary cross shield on eagle breast
    d.rectangle([252, 126, 260, 152], fill=(22, 68, 48))
    d.rectangle([243, 135, 269, 143], fill=(22, 68, 48))

    f_title = ImageFont.truetype(FONT_SERIF_B, 46)
    f_sub   = ImageFont.truetype(FONT_SERIF_B, 36)
    f_yr    = ImageFont.truetype(FONT_SERIF_B, 22)
    f_sm    = ImageFont.truetype(FONT_SERIF, 18)

    d.text((256, 232), "ARANY SAS", font=f_title, fill=gold_hi, anchor="mm")
    d.text((256, 282), "PATIKA", font=f_sub, fill=cream, anchor="mm")
    d.line([(72, 316), (440, 316)], fill=gold_md, width=3)
    d.ellipse([248, 308, 264, 324], fill=gold_hi)
    d.text((256, 354), "• ALAPÍTVA 1686 •", font=f_yr, fill=gold_hi, anchor="mm")
    d.text((256, 398), "BUDAVÁR", font=f_sub, fill=cream, anchor="mm")
    d.text((256, 444), "TÁRNOK UTCA 18. · GYÓGYSZERTÁR", font=f_sm, fill=gold_md, anchor="mm")

    arr = np.asarray(img, dtype=np.float32)
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    h_field = 0.55 * bevel + 0.35 * lum + 0.10 * n1
    return bake_relief(arr, h_field * 2.0, strength=0.26, ao=0.80 + 0.20 * bevel)


def tex_posta_sign() -> Image.Image:
    """
    1943 Hungarian Royal Post ('M. KIR. POSTA') enamel plaque + Budapest blue/white enamel street-number plate
    ('TÁRNOK U. 7.') combined cleanly on a 512x512 clamped metal enamel texture.
    """
    W, H = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = _periodic_fbm(H, W, seed=394, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))

    # Backing masonry/iron shadow gap between the two enamel plates
    img = Image.new("RGB", (W, H), (54, 52, 48))
    d = ImageDraw.Draw(img)

    gold_hi = (244, 204, 88)
    gold_md = (196, 152, 52)
    gold_dk = (132, 98, 28)
    cream   = (246, 240, 222)
    hun_red = (182, 34, 30)
    hun_grn = (26, 86, 52)

    # --- UPPER PLAQUE: 1943 M. KIR. POSTA (y=12..354) ---
    d.rounded_rectangle([14, 12, W - 15, 354], radius=18, fill=(22, 68, 46), outline=(28, 30, 28), width=5)
    # Subtle Hungarian tricolor inner pinstripe accents + gold border
    d.rounded_rectangle([24, 22, W - 25, 344], radius=14, outline=hun_red, width=4)
    d.rounded_rectangle([30, 28, W - 31, 338], radius=11, outline=cream, width=3)
    d.rounded_rectangle([35, 33, W - 36, 333], radius=9, outline=gold_hi, width=3)

    # Golden Hungarian Holy Crown (Szent Korona with characteristic tilted cross) at top-center
    d.arc([216, 58, 296, 124], 180, 360, fill=gold_hi, width=6)
    d.rectangle([214, 90, 298, 108], fill=gold_md, outline=gold_hi, width=2)
    for px_c in (224, 240, 256, 272, 288):
        d.ellipse([px_c - 4, 95, px_c + 4, 103], fill=hun_red if (px_c == 256) else cream)
    # Tilted cross atop crown
    d.line([(256, 62), (263, 44)], fill=gold_hi, width=4)
    d.line([(250, 50), (267, 55)], fill=gold_hi, width=3)

    # Classic coiled golden Hungarian Royal Postal Horn (postakürt) + telegraph lightning bolts
    d.ellipse([212, 126, 300, 198], outline=gold_hi, width=7)
    d.ellipse([226, 140, 286, 184], outline=gold_md, width=4)
    # Mouthpiece left + flared brass bell right
    d.line([(160, 162), (214, 162)], fill=gold_hi, width=7)
    d.polygon([(148, 154), (164, 158), (164, 166), (148, 170)], fill=gold_hi)
    d.polygon([(296, 158), (362, 138), (362, 186), (296, 166)], fill=gold_hi, outline=gold_dk)
    # Telegraph sparks radiating left & right
    d.line([(186, 134), (148, 122), (162, 138), (124, 130)], fill=gold_hi, width=3)
    d.line([(326, 134), (364, 122), (350, 138), (388, 130)], fill=gold_hi, width=3)

    f_posta = ImageFont.truetype(FONT_SANS_B, 52)
    f_psub  = ImageFont.truetype(FONT_SERIF_B, 15)
    f_addr  = ImageFont.truetype(FONT_SANS_B, 48)

    d.text((256, 244), "M. KIR. POSTA", font=f_posta, fill=gold_hi, anchor="mm")
    d.line([(76, 280), (436, 280)], fill=gold_md, width=3)
    d.text((256, 304), "BUDAPEST I. · VÁR · TÁVÍRÓ ÉS TÁVBESZÉLŐ", font=f_psub, fill=cream, anchor="mm")

    # --- LOWER PLAQUE: Classic Budapest Cobalt-Blue & White Enamel House Plate (y=372..498) ---
    d.rounded_rectangle([26, 372, W - 27, 498], radius=16, fill=(24, 58, 126), outline=(238, 240, 244), width=5)
    d.rounded_rectangle([38, 384, W - 39, 486], radius=10, outline=(238, 240, 244), width=3)
    d.text((256, 436), "TÁRNOK U. 7.", font=f_addr, fill=(248, 248, 250), anchor="mm")

    # Mounting screw rivets on both plaques
    for sx, sy in ((48, 48), (W - 48, 48), (48, 320), (W - 48, 320), (54, 400), (W - 54, 400), (54, 470), (W - 54, 470)):
        d.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(42, 38, 34), outline=(146, 112, 72), width=2)

    # Add realistic convex vitrified enamel highlight sheen + micro-patina + Sobel relief
    arr = np.asarray(img, dtype=np.float32)
    sheen = np.exp(-(((xx + 0.65 * yy - 380.0) / 160.0) ** 2))
    arr += 18.0 * sheen[:, :, None] + 8.0 * (n1[:, :, None] - 0.5)
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    in_upper = (yy >= 12.0) & (yy <= 354.0) & (xx >= 14.0) & (xx <= W - 15.0)
    in_lower = (yy >= 372.0) & (yy <= 498.0) & (xx >= 26.0) & (xx <= W - 27.0)
    plate_m = np.where(in_upper | in_lower, 1.0, 0.25)
    h_field = 0.55 * plate_m + 0.35 * lum + 0.10 * n1
    return bake_relief(arr, h_field * 2.2, strength=0.28, ao=0.72 + 0.28 * plate_m)


def tex_hud_use_hint() -> Image.Image:
    """
    1943 vintage Budapest dark-mahogany & gilded-brass rounded HUD prompt plaque (256x64 RGBA, 2d, clamped, no_mips):
    - Rendered at 4x (1024x256) with analytical rounded-rect SDF alpha mask (alpha=0 outside rounded corners,
      RGB locked to warm burnished brass (168, 128, 58) outside edge so zero dark fringe under DXT5/bilinear!).
    - Crisp double gold filigree frame, corner brass rivets, subtle mahogany sheen & pure 7-bit ASCII uppercase
      centered typography: '[F]  MEGVIZSGALAS / HASZNALAT'.
    """
    S = 4
    W, H = 256 * S, 64 * S  # 1024 x 256
    ZERO_RGB = np.array([168.0, 128.0, 58.0], dtype=np.float32)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) * 0.5, (H - 1) * 0.5

    # Exact rounded-rectangle SDF (outer margin 6px at 4x = 1.5px at 1x, corner radius 52px at 4x = 13px at 1x)
    pad = 8.0
    rad = 52.0
    hx = cx - pad - rad
    hy = cy - pad - rad
    qx = np.abs(xx - cx) - hx
    qy = np.abs(yy - cy) - hy
    sdf = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rad

    # Rich dark-mahogany lacquer interior with subtle horizontal wood grain & soft vertical convex sheen
    n_grain = _periodic_fbm(H, W, seed=411, octaves=(4, 12, 32, 64), weights=(0.35, 0.30, 0.20, 0.15))
    wood_wave = 0.5 + 0.5 * np.sin((yy / 22.0) * 2.0 * np.pi + 3.2 * n_grain)
    v_norm = yy / float(H - 1)
    u_norm = xx / float(W - 1)
    top_sheen = np.exp(-((v_norm - 0.24) / 0.26) ** 2)
    center_glow = np.exp(-(((u_norm - 0.5) / 0.44) ** 2 + ((v_norm - 0.46) / 0.48) ** 2))
    edge_vig = np.clip((-sdf) / 38.0, 0.0, 1.0)

    mahog = np.zeros((H, W, 3), dtype=np.float32)
    mahog[:, :, 0] = (46.0 + 18.0 * top_sheen + 12.0 * center_glow + 8.0 * wood_wave) * (0.76 + 0.24 * edge_vig)
    mahog[:, :, 1] = (20.0 + 10.0 * top_sheen +  7.0 * center_glow + 4.0 * wood_wave) * (0.74 + 0.26 * edge_vig)
    mahog[:, :, 2] = (15.0 +  6.0 * top_sheen +  4.0 * center_glow + 3.0 * wood_wave) * (0.72 + 0.28 * edge_vig)

    # Metallic burnished-brass outer bezel bevel (sdf in [-18 .. +2]) so rounded rim has real 3D gold luster
    bevel_gold = np.zeros((H, W, 3), dtype=np.float32)
    # Top edge catches bright champagne-gold light, bottom catches deep antique bronze
    rim_light = np.clip(0.55 - 0.45 * ((yy - cy) / (H * 0.48)) + 0.18 * np.cos((xx - cx) * np.pi / (W * 0.45)), 0.15, 1.0)
    bevel_gold[:, :, 0] = 148.0 + 96.0 * rim_light
    bevel_gold[:, :, 1] = 108.0 + 88.0 * rim_light
    bevel_gold[:, :, 2] = 42.0  + 56.0 * rim_light

    # Fill exterior (sdf > -10) with clean warm brass/gold RGB BEFORE drawing inner filigree & text -> ZERO dark fringe!
    is_outer_rim = sdf >= -14.0
    rgb_bg = np.where(is_outer_rim[:, :, None], bevel_gold, mahog)
    # Subtle dark engraved channel just inside the outer brass bezel (sdf in [-20 .. -14])
    in_channel = (sdf >= -20.0) & (sdf < -14.0)
    rgb_bg = np.where(in_channel[:, :, None], rgb_bg * 0.52, rgb_bg)

    rgb_img = Image.fromarray(np.clip(rgb_bg, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(rgb_img)

    gold_hi = (248, 214, 114)
    gold_md = (206, 162, 66)
    gold_dk = (128, 92, 32)
    ivory   = (252, 244, 224)
    shadow  = (18, 9, 6)

    # Outer fine brass highlight line & recessed dark trim line
    d.rounded_rectangle([12, 12, W - 13, H - 13], radius=48, outline=gold_hi, width=3)
    d.rounded_rectangle([22, 22, W - 23, H - 23], radius=40, outline=gold_dk, width=3)

    # Inner double gold filigree frame
    d.rounded_rectangle([32, 32, W - 33, H - 33], radius=32, outline=gold_md, width=4)
    d.rounded_rectangle([42, 42, W - 43, H - 43], radius=24, outline=gold_hi, width=2)

    # 4 corner gilded brass rivets with subtle dark socket & specular highlight
    for rx, ry in ((58, 58), (W - 58, 58), (58, H - 58), (W - 58, H - 58)):
        d.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], fill=shadow, outline=gold_dk, width=2)
        d.ellipse([rx - 7, ry - 7, rx + 7, ry + 7], fill=gold_md, outline=gold_hi, width=2)
        d.ellipse([rx - 3, ry - 4, rx + 1, ry], fill=(255, 240, 180))

    # Subtle 1943 filigree diamond finials centered on top & bottom inner frame bars
    for fy in (32, H - 33):
        d.line([(W // 2 - 76, fy), (W // 2 + 76, fy)], fill=gold_hi, width=4)
        d.polygon([
            (W // 2, fy - 9), (W // 2 + 16, fy),
            (W // 2, fy + 9), (W // 2 - 16, fy),
        ], fill=gold_hi, outline=gold_dk, width=2)
        for dx_dot in (-54, 54):
            d.ellipse([W // 2 + dx_dot - 4, fy - 4, W // 2 + dx_dot + 4, fy + 4], fill=gold_hi)

    # Subtle gilded side flourish brackets framing the text
    for sgn in (-1, 1):
        bx = W // 2 + sgn * 462
        d.polygon([
            (bx, H // 2 - 9), (bx + sgn * 7, H // 2),
            (bx, H // 2 + 9), (bx - sgn * 7, H // 2),
        ], fill=gold_md, outline=gold_hi)

    # Crisp centered pure 7-bit ASCII uppercase typography: '[F]  MEGVIZSGALAS / HASZNALAT'
    f_txt = ImageFont.truetype(FONT_SANS_B, 45)
    prefix = "[F]"
    suffix = "  MEGVIZSGALAS / HASZNALAT"
    full_s = prefix + suffix
    bb_full = f_txt.getbbox(full_s)
    full_w = bb_full[2] - bb_full[0]
    bb_pre = f_txt.getbbox(prefix)
    pre_adv = f_txt.getlength(prefix)
    x_start = (W - full_w) * 0.5 - bb_full[0]
    y_mid = H * 0.505

    # Subtle recessed keycap highlight behind [F]
    kb_x0 = x_start + bb_pre[0] - 9
    kb_x1 = x_start + pre_adv + 7
    d.rounded_rectangle([kb_x0, y_mid - 31, kb_x1, y_mid + 29], radius=10, fill=(68, 34, 18), outline=gold_md, width=3)

    # Deep espresso drop shadow + crisp gold '[F]' + crisp luminous ivory '  MEGVIZSGALAS / HASZNALAT'
    d.text((x_start + 3, y_mid + 4), full_s, font=f_txt, fill=shadow, anchor="lm")
    d.text((x_start, y_mid), prefix, font=f_txt, fill=(255, 222, 118), anchor="lm")
    d.text((x_start + pre_adv, y_mid), suffix, font=f_txt, fill=ivory, anchor="lm")

    # Analytical anti-aliased SDF alpha mask: smooth 1.25px feather at final 256x64 (5px at 4x),
    # alpha=248 inside mahogany body, alpha=255 on brass rim/frame/text, alpha=0 outside rounded corners!
    outer_cov = np.clip((1.5 - sdf) / 4.5, 0.0, 1.0)
    inner_alpha = np.where(sdf >= -44.0, 255.0, 246.0)
    alpha_4x = np.clip(np.round(outer_cov * inner_alpha), 0.0, 255.0).astype(np.uint8)

    rgb_4x = np.asarray(rgb_img, dtype=np.uint8)
    # Lock alpha==0 exterior pixels strictly to warm brass ZERO_RGB before alpha-weighted 4x downsample
    rgb_4x_f = rgb_4x.astype(np.float32)
    rgb_4x_f = np.where(alpha_4x[:, :, None] == 0, ZERO_RGB[None, None, :], rgb_4x_f)
    rgba_4x = Image.fromarray(
        np.concatenate([np.clip(np.round(rgb_4x_f), 0, 255).astype(np.uint8), alpha_4x[:, :, None]], axis=2),
        "RGBA",
    )
    return _resize_rgba_alpha_weighted(rgba_4x, (256, 64), mist_rgb=(168.0, 128.0, 58.0))


def tex_tactical_map() -> Image.Image:
    """
    Authentic 1943 Vintage Hungarian Military Top-Down Tactical Map of mp_budavar (512x512 RGBA, 2d, clamped, no_mips):
    Rendered at 2x (1024x1024) on aged sepia-parchment cartography with ornate double ink border, subtle paper grain,
    and exact isotropic projection of real playable map bounds X in [-1024..+960], Y in [-1344..+1344] (North=+Y, East=+X):
      - East Danube blue waterfront strip (X > 960) labeled 'DUNA' + Castle Hill slope hachures
      - Halaszbastya & Fotorony (NE) + Szent Istvan statue & red circle 'A' (Bombzone A at 344, 888)
      - Matyas-templom (NW) & Szentharomsag ter / oszlop (-80, 880)
      - Tarnok utca hub, Ruszwurm / Barokk Polgarhaz & 1943 Telefonfulke (-340, -340)
      - Dunai Bastyasetany & Turul (886, -398)
      - Habsburg-kapu, Hunyadi-udvar & Matyas kutja + red circle 'B' (Bombzone B at 392, -888)
      - Oroszlanos-kapu (192, -1228) & Szent Istvan-terem (SW Palace)
      - Dashed brown underground Budavari Kazamata tunnel with 3 stairwell icons
      - Vintage compass rose (E / K / D / NY), top cartouche 'BUDAVAR 1943 - TAKTIKAI TERKEP',
        tactical legend + scale bar, and 7 subtle golden stars marking the 7 Budavar Explorer landmarks.
    """
    W, H = 1024, 1024  # 2x supersampled -> LANCZOS downsample to 512x512 RGBA
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Exact isotropic world -> 1024px pixel mapping for playable bounds X in [-1024..+960], Y in [-1344..+1344]:
    # Y=+1344 -> py=134, Y=-1344 -> py=946 (span=812px => scale = 812/2688 = 0.3020833 px/u)
    # X=-1024 -> px=90,  X=+960  -> px=689.3 (leaving px=689..982 for Várhegy slope, DUNA river, Compass & Legend!)
    SCALE = 812.0 / 2688.0
    PX_XMIN = 90.0
    PY_YMAX = 134.0

    def w2p(wx: float, wy: float) -> tuple[float, float]:
        return (PX_XMIN + (wx + 1024.0) * SCALE, PY_YMAX + (1344.0 - wy) * SCALE)

    def wbox(x0: float, y0: float, x1: float, y1: float) -> list[float]:
        px0, py_bot = w2p(x0, y0)
        px1, py_top = w2p(x1, y1)
        return [px0, py_top, px1, py_bot]

    # -------------------------------------------------------------------------
    # 1. AGED 1943 SEPIA-PARCHMENT PAPER SUBSTRATE + SUBTLE FOLD CREASES
    # -------------------------------------------------------------------------
    n_macro = _periodic_fbm(H, W, seed=421, octaves=(4, 8, 16, 32), weights=(0.40, 0.30, 0.18, 0.12))
    n_fiber = _periodic_fbm(H, W, seed=422, octaves=(32, 64, 128, 256), weights=(0.30, 0.30, 0.25, 0.15))

    # Warm archival sepia-cream parchment with soft edge aging vignette
    edge_d = np.minimum(np.minimum(xx, W - 1.0 - xx), np.minimum(yy, H - 1.0 - yy))
    vig = 0.85 + 0.15 * np.clip(edge_d / 110.0, 0.0, 1.0)
    # Subtle vintage officer map-case fold lines at mid-X and mid-Y
    fold_x = np.exp(-((xx - 512.0) / 5.5) ** 2) * 0.045
    fold_y = np.exp(-((yy - 524.0) / 5.5) ** 2) * 0.045
    fold_sh = 1.0 - fold_x - fold_y

    parch = np.zeros((H, W, 3), dtype=np.float32)
    parch[:, :, 0] = (232.0 + 16.0 * (n_macro - 0.5) + 10.0 * (n_fiber - 0.5)) * vig * fold_sh
    parch[:, :, 1] = (216.0 + 16.0 * (n_macro - 0.5) +  9.0 * (n_fiber - 0.5)) * vig * fold_sh
    parch[:, :, 2] = (180.0 + 15.0 * (n_macro - 0.5) +  8.0 * (n_fiber - 0.5)) * vig * fold_sh

    # Subtle watercolor Danube river strip on East (X > 960 -> px > 756, gentle natural curve!)
    quay_x = 768.0 + 14.0 * np.sin((yy - 140.0) / 260.0) + 5.0 * (n_macro - 0.5)
    in_water = np.clip((xx - quay_x) / 6.0, 0.0, 1.0) * (xx <= 990.0) * (yy >= 34.0) * (yy <= 990.0)
    depth_w = np.clip((xx - quay_x) / 180.0, 0.0, 1.0)
    river_rgb = np.zeros((H, W, 3), dtype=np.float32)
    river_rgb[:, :, 0] = (152.0 - 20.0 * depth_w + 8.0 * (n_fiber - 0.5)) * vig
    river_rgb[:, :, 1] = (184.0 - 16.0 * depth_w + 8.0 * (n_fiber - 0.5)) * vig
    river_rgb[:, :, 2] = (204.0 -  8.0 * depth_w + 8.0 * (n_fiber - 0.5)) * vig
    parch = parch * (1.0 - in_water[:, :, None]) + river_rgb * in_water[:, :, None]

    # Subtle sage-olive Castle Hill wooded escarpment wash between East Rampart (px~689) and Quay (px~768)
    escarp_w = np.clip((xx - 688.0) / 10.0, 0.0, 1.0) * np.clip((quay_x - xx) / 8.0, 0.0, 1.0) * (yy >= 120.0) * (yy <= 956.0)
    slope_rgb = np.array([196.0, 198.0, 162.0], dtype=np.float32)[None, None, :] * vig[:, :, None]
    parch = parch * (1.0 - 0.55 * escarp_w[:, :, None]) + slope_rgb * (0.55 * escarp_w[:, :, None])

    img = Image.fromarray(np.clip(parch, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)

    # Palette (authentic 1943 Hungarian military engraving inks & watercolor tints)
    INK_DARK   = (42, 30, 20)
    INK_MED    = (78, 58, 38)
    INK_SOFT   = (126, 102, 74)
    INK_GRID   = (176, 156, 124)
    INK_WATER  = (46, 86, 118)
    INK_WAVE   = (92, 134, 164)
    KAZ_BROWN  = (114, 58, 24)
    KAZ_FILL   = (194, 164, 124)
    STONE_FILL = (218, 204, 174)
    PLAZA_FILL = (236, 224, 194)
    ROOF_TERRA = (176, 104, 72)
    ROOF_CHUR  = (166, 94, 62)
    ROOF_SLATE = (116, 134, 130)
    ROOF_PAL   = (124, 138, 126)
    BOMB_RED   = (186, 32, 26)
    GOLD_STAR  = (232, 180, 44)
    GOLD_HI    = (255, 228, 128)
    CREAM_HALO = (234, 220, 188)

    # -------------------------------------------------------------------------
    # 2. TACTICAL GRID, ESCARPMENT HACHURES & DANUBE SHORELINE RIPPLES
    # -------------------------------------------------------------------------
    # Subtle 512u tactical coordinate grid inside playable map
    for gx in (-1024, -512, 0, 512, 960):
        px_g, _ = w2p(gx, 0)
        d.line([(px_g, 118), (px_g, 968)], fill=INK_GRID, width=1)
    for gy in (-1344, -1024, -512, 0, 512, 1024, 1344):
        _, py_g = w2p(0, gy)
        d.line([(46, py_g), (758, py_g)], fill=INK_GRID, width=1)

    # Danube shoreline ink embankment & concentric vintage blue water ripple lines
    shore_pts = [(float(768.0 + 14.0 * np.sin((py_s - 140.0) / 260.0)), float(py_s)) for py_s in range(114, 976, 10)]
    d.line(shore_pts, fill=INK_WATER, width=4)
    for offset_px, col_w in ((11, INK_WAVE), (22, (112, 152, 178)), (35, (124, 162, 186))):
        rip_pts = [(x_s + offset_px, y_s) for (x_s, y_s) in shore_pts]
        d.line(rip_pts, fill=col_w, width=2)

    # Classic military cartographic slope hachures along East Várhegy cliff & West Castle Hill rim
    for py_h in range(140, 948, 14):
        qx_h = 766.0 + 14.0 * np.sin((py_h - 140.0) / 260.0)
        d.line([(692, py_h), (qx_h - 12, py_h + 4)], fill=(138, 122, 92), width=2)
        if py_h % 28 == 0:
            d.line([(708, py_h + 7), (qx_h - 24, py_h + 9)], fill=(152, 136, 106), width=1)
    # West rim contour hachures (outside X=-1024)
    for py_h in range(148, 944, 18):
        d.line([(54, py_h + 3), (84, py_h)], fill=(154, 136, 104), width=2)

    # -------------------------------------------------------------------------
    # 3. PLAYABLE CASTLE HILL TERRACES, STREETS & COURTYARDS
    # -------------------------------------------------------------------------
    # Playable plateau perimeter subtle stone outline (X[-1024..+960], Y[-1344..+1344])
    d.rectangle(wbox(-1024, -1344, 960, 1344), fill=PLAZA_FILL, outline=INK_SOFT, width=2)

    # Halászbástya raised limestone terrace deck (X[-256..+960], Y[544..1344])
    d.rectangle(wbox(-256, 544, 960, 1344), fill=(228, 214, 182), outline=INK_MED, width=3)
    # Ceremonial Schulek Staircase (X[256..576], Y[384..544]) — horizontal step lines
    sc_box = wbox(256, 384, 576, 544)
    d.rectangle(sc_box, fill=STONE_FILL, outline=INK_MED, width=2)
    for st_i in range(1, 7):
        sy = sc_box[1] + st_i * (sc_box[3] - sc_box[1]) / 7.0
        d.line([(sc_box[0], sy), (sc_box[2], sy)], fill=INK_SOFT, width=2)
    # Western terrace steps connecting Tárnok to Szentháromság tér
    ws_box = wbox(-256, 460, -80, 544)
    d.rectangle(ws_box, fill=STONE_FILL, outline=INK_MED, width=2)
    for st_i in range(1, 5):
        sy = ws_box[1] + st_i * (ws_box[3] - ws_box[1]) / 5.0
        d.line([(ws_box[0], sy), (ws_box[2], sy)], fill=INK_SOFT, width=1)

    # Dunai Bástyasétány raised promenade (X[672..928], Y[-448..+256])
    d.rectangle(wbox(672, -448, 928, 256), fill=(224, 210, 178), outline=INK_MED, width=2)
    # Crenellated East Danube Rampart Wall (X[928..960], Y[-448..+544])
    ramp_b = wbox(928, -448, 960, 544)
    d.rectangle(ramp_b, fill=(170, 152, 122), outline=INK_DARK, width=3)
    for cy_c in range(int(ramp_b[1]) + 6, int(ramp_b[3]) - 4, 18):
        d.rectangle([ramp_b[0] + 2, cy_c, ramp_b[2] - 2, cy_c + 8], fill=INK_MED)

    # Hunyadi-udvar Grand Royal Courtyard (X[-260..+640], Y[-1264..-640])
    hy_box = wbox(-260, -1264, 640, -640)
    d.rectangle(hy_box, fill=(232, 218, 188), outline=INK_SOFT, width=2)
    # Subtle royal courtyard cobblestone cross paving guide
    hcx, hcy = (hy_box[0] + hy_box[2]) * 0.5, (hy_box[1] + hy_box[3]) * 0.5
    d.line([(hy_box[0] + 18, hcy), (hy_box[2] - 18, hcy)], fill=(208, 190, 158), width=2)
    d.line([(hcx, hy_box[1] + 18), (hcx, hy_box[3] - 18)], fill=(208, 190, 158), width=2)

    # -------------------------------------------------------------------------
    # 4. UNDERGROUND BUDAVÁRI KAZAMATA (DASHED BROWN TUNNEL + 3 STAIR ICONS)
    # -------------------------------------------------------------------------
    def draw_dashed_line(p0: tuple[float, float], p1: tuple[float, float], color, width: int = 4, dash: float = 14.0, gap: float = 9.0):
        dx_l = p1[0] - p0[0]
        dy_l = p1[1] - p0[1]
        dist = float(np.hypot(dx_l, dy_l))
        if dist < 1e-3:
            return
        ux, uy = dx_l / dist, dy_l / dist
        pos = 0.0
        while pos < dist:
            seg = min(dash, dist - pos)
            a = (p0[0] + ux * pos, p0[1] + uy * pos)
            b = (p0[0] + ux * (pos + seg), p0[1] + uy * (pos + seg))
            d.line([a, b], fill=color, width=width)
            pos += dash + gap

    def draw_dashed_rect(box: list[float], color, width: int = 4, dash: float = 14.0, gap: float = 9.0):
        x0, y0, x1, y1 = box
        draw_dashed_line((x0, y0), (x1, y0), color, width, dash, gap)
        draw_dashed_line((x1, y0), (x1, y1), color, width, dash, gap)
        draw_dashed_line((x1, y1), (x0, y1), color, width, dash, gap)
        draw_dashed_line((x0, y1), (x0, y0), color, width, dash, gap)

    # Main underground Kazamata tunnel: X[-780..-468], Y[-512..+496]
    kaz_b = wbox(-780, -512, -468, 496)
    d.rectangle(kaz_b, fill=KAZ_FILL)
    # Subtle diagonal subterranean hatching inside tunnel
    kx0, ky0, kx1, ky1 = kaz_b
    for hy_i in range(int(ky0) - 80, int(ky1) + 80, 18):
        p_a = (kx0, max(ky0, min(ky1, float(hy_i))))
        p_b = (kx1, max(ky0, min(ky1, float(hy_i + (kx1 - kx0) * 0.6))))
        if hy_i >= ky0 - 60 and hy_i <= ky1:
            sx_a = kx0 if hy_i >= ky0 else kx0 + (ky0 - hy_i) / 0.6
            sy_a = max(ky0, float(hy_i))
            ex_b = kx1 if (hy_i + (kx1 - kx0) * 0.6) <= ky1 else kx0 + (ky1 - hy_i) / 0.6
            ey_b = min(ky1, float(hy_i + (kx1 - kx0) * 0.6))
            if ex_b > sx_a + 2:
                d.line([(sx_a, sy_a), (ex_b, ey_b)], fill=(168, 132, 92), width=2)
    draw_dashed_rect(kaz_b, KAZ_BROWN, width=4, dash=14.0, gap=8.0)

    # Mid Kazamata branch passage connecting X=-468 -> X=-280 at Y[-120..-8]
    mid_br = wbox(-468, -120, -280, -8)
    d.rectangle(mid_br, fill=KAZ_FILL)
    draw_dashed_line((mid_br[0], mid_br[1]), (mid_br[2], mid_br[1]), KAZ_BROWN, width=4, dash=10.0, gap=6.0)
    draw_dashed_line((mid_br[0], mid_br[3]), (mid_br[2], mid_br[3]), KAZ_BROWN, width=4, dash=10.0, gap=6.0)
    draw_dashed_line((mid_br[2], mid_br[1]), (mid_br[2], mid_br[3]), KAZ_BROWN, width=4, dash=10.0, gap=6.0)

    # 3 Crisp Stairwell Icons (North Matthias steps, Mid Burgher Cellar, South Hunyadi Vízhordó)
    def draw_stair_icon(x0: float, y0: float, x1: float, y1: float, horiz: bool = False):
        sb = wbox(x0, y0, x1, y1)
        d.rectangle(sb, fill=(238, 224, 192), outline=KAZ_BROWN, width=3)
        if not horiz:
            for k in range(1, 5):
                sy = sb[1] + k * (sb[3] - sb[1]) / 5.0
                d.line([(sb[0] + 3, sy), (sb[2] - 3, sy)], fill=KAZ_BROWN, width=2)
        else:
            for k in range(1, 5):
                sx = sb[0] + k * (sb[2] - sb[0]) / 5.0
                d.line([(sx, sb[1] + 3), (sx, sb[3] - 3)], fill=KAZ_BROWN, width=2)

    draw_stair_icon(-704,  352, -544,  496, horiz=False)  # Stair 1: North (Matthias Church plaza)
    draw_stair_icon(-420, -120, -280,   -8, horiz=True)   # Stair 2: Mid (Burgher House cellar)
    draw_stair_icon(-704, -560, -544, -416, horiz=False)  # Stair 3: South (Hunyadi Vízhordó)

    # -------------------------------------------------------------------------
    # 5. AUTHENTIC 1943 ARCHITECTURAL BUILDING FOOTPRINTS
    # -------------------------------------------------------------------------
    def draw_building(box: list[float], fill_col, ridge_dir: str = "v", shadow_px: int = 5):
        x0, y0, x1, y1 = box
        # Soft sepia drop shadow toward SE
        d.rectangle([x0 + shadow_px, y0 + shadow_px, x1 + shadow_px, y1 + shadow_px], fill=(162, 146, 118))
        d.rectangle(box, fill=fill_col, outline=INK_DARK, width=4)
        # Architectural hipped-roof ridge lines (classic 1943 European cadastral map style!)
        cx_b, cy_b = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        if ridge_dir == "v":
            ins = min((x1 - x0) * 0.35, (y1 - y0) * 0.22)
            d.line([(cx_b, y0 + ins), (cx_b, y1 - ins)], fill=INK_DARK, width=2)
            d.line([(x0, y0), (cx_b, y0 + ins)], fill=INK_MED, width=2)
            d.line([(x1, y0), (cx_b, y0 + ins)], fill=INK_MED, width=2)
            d.line([(x0, y1), (cx_b, y1 - ins)], fill=INK_MED, width=2)
            d.line([(x1, y1), (cx_b, y1 - ins)], fill=INK_MED, width=2)
        elif ridge_dir == "h":
            ins = min((y1 - y0) * 0.35, (x1 - x0) * 0.22)
            d.line([(x0 + ins, cy_b), (x1 - ins, cy_b)], fill=INK_DARK, width=2)
            d.line([(x0, y0), (x0 + ins, cy_b)], fill=INK_MED, width=2)
            d.line([(x0, y1), (x0 + ins, cy_b)], fill=INK_MED, width=2)
            d.line([(x1, y0), (x1 - ins, cy_b)], fill=INK_MED, width=2)
            d.line([(x1, y1), (x1 - ins, cy_b)], fill=INK_MED, width=2)

    # A) MÁTYÁS-TEMPLOM (NW: Podium X[-992..-320], Y[560..1312], Core Nave X[-840..-440], Y[600..1260])
    d.rectangle(wbox(-980, 560, -320, 1312), fill=(214, 198, 166), outline=INK_MED, width=3)
    draw_building(wbox(-860, 600, -440, 1260), ROOF_CHUR, ridge_dir="v", shadow_px=6)
    # Transept & Gothic East Mária-kapu projection
    draw_building(wbox(-440, 810, -330, 1050), ROOF_CHUR, ridge_dir="h", shadow_px=4)
    # Stepped Gothic exterior buttresses along East & West church walls
    for by_w in (660, 800, 960, 1100, 1220):
        px_e, py_e = w2p(-440, by_w)
        d.rectangle([px_e, py_e - 4, px_e + 9, py_e + 4], fill=INK_MED)
        px_w, _ = w2p(-860, by_w)
        d.rectangle([px_w - 9, py_e - 4, px_w, py_e + 4], fill=INK_MED)
    # Mátyás Bell Tower (SW corner spire at (-456, 664))
    bt_x, bt_y = w2p(-456, 664)
    d.rectangle([bt_x - 16, bt_y - 16, bt_x + 16, bt_y + 16], fill=(198, 178, 138), outline=INK_DARK, width=4)
    d.line([(bt_x - 14, bt_y - 14), (bt_x + 14, bt_y + 14)], fill=INK_DARK, width=2)
    d.line([(bt_x + 14, bt_y - 14), (bt_x - 14, bt_y + 14)], fill=INK_DARK, width=2)
    d.ellipse([bt_x - 5, bt_y - 5, bt_x + 5, bt_y + 5], fill=INK_DARK)

    # B) HALÁSZBÁSTYA (NE): Cloister Arcade, Északi Főtorony (Main Chieftain Tower), Curtain Wall & West Turret
    cl_box = wbox(792, 544, 960, 1056)
    draw_building(cl_box, (206, 192, 160), ridge_dir="v", shadow_px=5)
    # Arched cloister bay rhythm
    for ay in range(590, 1040, 64):
        _, py_a = w2p(880, ay)
        d.line([(cl_box[0] + 3, py_a), (cl_box[2] - 3, py_a)], fill=INK_SOFT, width=2)
    # Northern Bastion Curtain Wall
    d.rectangle(wbox(80, 1290, 860, 1344), fill=(192, 178, 146), outline=INK_DARK, width=3)
    # Main Chieftain Tower (Északi Hétvezér-Főtorony) around (740, 1168)
    ft_x, ft_y = w2p(740, 1168)
    d.ellipse([ft_x - 36 + 5, ft_y - 36 + 5, ft_x + 36 + 5, ft_y + 36 + 5], fill=(154, 138, 110))
    d.ellipse([ft_x - 36, ft_y - 36, ft_x + 36, ft_y + 36], fill=ROOF_SLATE, outline=INK_DARK, width=4)
    d.ellipse([ft_x - 20, ft_y - 20, ft_x + 20, ft_y + 20], outline=(218, 208, 184), width=2)
    d.ellipse([ft_x - 5, ft_y - 5, ft_x + 5, ft_y + 5], fill=INK_DARK)
    # Western Conical Watch-Turret at (132, 1306)
    wt_x, wt_y = w2p(132, 1306)
    d.ellipse([wt_x - 18, wt_y - 18, wt_x + 18, wt_y + 18], fill=ROOF_SLATE, outline=INK_DARK, width=3)
    d.ellipse([wt_x - 4, wt_y - 4, wt_x + 4, wt_y + 4], fill=INK_DARK)

    # C) WESTERN BAROQUE TOWNHOUSE ROW (W1, W2, W3: X[-1024..-768], Y[-416..+352])
    draw_building(wbox(-1024, -416, -768, -160), ROOF_TERRA, ridge_dir="v", shadow_px=4)
    draw_building(wbox(-1024, -160, -768,   96), (188, 132, 86), ridge_dir="v", shadow_px=4)
    draw_building(wbox(-1024,   96, -768,  352), (178, 114, 82), ridge_dir="v", shadow_px=4)

    # D) CENTRAL ENTERABLE 2-STORY BAROQUE HOUSE ("RUSZWURM / BAROKK POLGÁRHÁZ": X[-200..+288], Y[-256..+192])
    # Sidewalk apron
    d.rectangle(wbox(-244, -304, 328, 240), fill=(224, 212, 182), outline=INK_SOFT, width=2)
    draw_building(wbox(-200, -256, 288, 192), ROOF_TERRA, ridge_dir="h", shadow_px=6)

    # E) HABSBURG-KAPU & NEO-BAROQUE WROUGHT-IRON FENCE LINE (X[-220..+640], Y~-620)
    hx0, hy_f = w2p(-220, -620)
    hx1, _    = w2p( 640, -620)
    d.line([(hx0, hy_f), (hx1, hy_f)], fill=INK_DARK, width=5)
    # Central archway gap + 4 heavy Neo-Baroque stone piers
    for gpx in (-220, -72, 72, 640):
        px_p, py_p = w2p(gpx, -620)
        d.rectangle([px_p - 8, py_p - 9, px_p + 8, py_p + 9], fill=(182, 162, 128), outline=INK_DARK, width=3)
    # Archway highlight between (-72..+72)
    g0, gy0 = w2p(-64, -620)
    g1, _   = w2p( 64, -620)
    d.line([(g0, gy0), (g1, gy0)], fill=PLAZA_FILL, width=7)

    # F) EAST PALACE PAVILION & MÁTYÁS KÚTJA (X[544..640], Y[-1004..-756], Fountain at (560, -880))
    draw_building(wbox(560, -1004, 668, -756), ROOF_PAL, ridge_dir="v", shadow_px=5)
    # Semicircular blue water basin of Matthias Fountain facing West into Hunyadi Courtyard
    fx_m, fy_m = w2p(548, -880)
    d.ellipse([fx_m - 16, fy_m - 22, fx_m + 14, fy_m + 22], fill=(122, 168, 196), outline=INK_WATER, width=3)

    # G) OROSZLÁNOS-KAPU (SOUTH LION GATE: X[-256..+640], Y[-1344..-1264], Center (192, -1228))
    draw_building(wbox(-256, -1344, 112, -1264), (186, 168, 134), ridge_dir="h", shadow_px=4)
    draw_building(wbox( 272, -1344, 640, -1264), (186, 168, 134), ridge_dir="h", shadow_px=4)
    # Archway lintel bridging the Lion Gate portal at X[112..272]
    d.rectangle(wbox(112, -1338, 272, -1270), fill=(214, 198, 162), outline=INK_DARK, width=3)

    # H) SZENT ISTVÁN-TEREM / ROYAL PALACE WING (SW: X[-966..-297], Y[-1295..-705])
    draw_building(wbox(-966, -1295, -360, -705), ROOF_PAL, ridge_dir="v", shadow_px=6)
    # East Corinthian Colonnade Loggia (X[-360..-297])
    log_b = wbox(-360, -1295, -297, -705)
    d.rectangle(log_b, fill=(212, 196, 164), outline=INK_DARK, width=3)
    for cy_col in range(-1240, -720, 88):
        px_c, py_c = w2p(-316, cy_col)
        d.ellipse([px_c - 4, py_c - 4, px_c + 4, py_c + 4], fill=INK_DARK)

    # -------------------------------------------------------------------------
    # 6. MONUMENTS, 1943 TELEFONFÜLKE, BOMBZONES A & B, AND 7 GOLDEN STARS
    # -------------------------------------------------------------------------
    # Szentháromság-oszlop (-80, 880) — hexagonal monument base
    tx_o, ty_o = w2p(-80, 880)
    hex_pts = [(tx_o + 14 * np.cos(k * np.pi / 3.0), ty_o + 14 * np.sin(k * np.pi / 3.0)) for k in range(6)]
    d.polygon(hex_pts, fill=(208, 190, 150), outline=INK_DARK, width=3)

    # Szent István equestrian pedestal (220, 888)
    sx_i, sy_i = w2p(220, 888)
    d.rectangle([sx_i - 12, sy_i - 15, sx_i + 12, sy_i + 15], fill=(196, 178, 142), outline=INK_DARK, width=3)

    # 1943 Telefonfülke at (-340, -340) — miniature Budapest phone booth icon
    px_t, py_t = w2p(-340, -340)
    d.rounded_rectangle([px_t - 11, py_t - 11, px_t + 11, py_t + 11], radius=3, fill=(38, 92, 68), outline=INK_DARK, width=2)
    f_tiny = ImageFont.truetype(FONT_SANS_B, 14)
    d.text((px_t, py_t + 1), "T", font=f_tiny, fill=(248, 224, 134), anchor="mm")

    # Turul monument plinth at (886, -398)
    tx_u, ty_u = w2p(886, -398)
    d.rectangle([tx_u - 13, ty_u - 13, tx_u + 13, ty_u + 13], fill=(176, 154, 118), outline=INK_DARK, width=3)

    # Helper: 5-pointed subtle gilded gold star for the 7 Budavár Explorer landmarks
    def draw_gold_star(wx: float, wy: float, r_out: float = 13.5, r_in: float = 5.6):
        cx_s, cy_s = w2p(wx, wy)
        pts = []
        for k in range(10):
            ang = -np.pi * 0.5 + k * (np.pi / 5.0)
            rr = r_out if (k % 2 == 0) else r_in
            pts.append((cx_s + rr * np.cos(ang), cy_s + rr * np.sin(ang)))
        # Soft dark drop halo + crisp gold star + warm highlight core
        sh_pts = [(x + 2, y + 2) for x, y in pts]
        d.polygon(sh_pts, fill=(76, 52, 24))
        d.polygon(pts, fill=GOLD_STAR, outline=(72, 46, 16), width=2)
        d.ellipse([cx_s - 3, cy_s - 3, cx_s + 3, cy_s + 3], fill=GOLD_HI)

    # 7 Golden Stars marking the 7 Budavár Explorer Landmarks (zero overlap with Bomb A/B!)
    explorer_stars = [
        ( 186,  948),  # 1. Halászbástya & Szent István-szobor
        (-650, 1080),  # 2. Mátyás-templom
        ( -80,  880),  # 3. Szentháromság-oszlop
        (  44,  -32),  # 4. Ruszwurm / Tárnok utca Barokk Polgárház
        ( 868, -398),  # 5. Dunai Bástyasétány & Turul-szobor
        ( 588, -880),  # 6. Mátyás kútja / Hunyadi-udvar
        (-655, -1060), # 7. Szent István-terem (Királyi Palota)
    ]
    for sx_e, sy_e in explorer_stars:
        draw_gold_star(sx_e, sy_e)

    # Red Tactical Objective Circles: Bombzone A (344, 888) and Bombzone B (392, -888)
    f_bomb = ImageFont.truetype(FONT_SANS_B, 30)
    def draw_bomb_circle(wx: float, wy: float, letter: str):
        bx, by = w2p(wx, wy)
        # Outer tactical dashed target ring
        d.ellipse([bx - 30, by - 30, bx + 30, by + 30], outline=BOMB_RED, width=2)
        d.ellipse([bx - 24, by - 24, bx + 24, by + 24], fill=CREAM_HALO, outline=BOMB_RED, width=4)
        d.ellipse([bx - 19, by - 19, bx + 19, by + 19], fill=BOMB_RED)
        d.text((bx, by + 1), letter, font=f_bomb, fill=(255, 248, 232), anchor="mm")

    draw_bomb_circle(344,  888, "A")
    draw_bomb_circle(392, -888, "B")

    # -------------------------------------------------------------------------
    # 7. CRISP VINTAGE CARTOGRAPHIC LABELS (WITH SUBTLE PARCHMENT HALO)
    # -------------------------------------------------------------------------
    f_sec = ImageFont.truetype(FONT_SERIF_B, 20)
    f_sub = ImageFont.truetype(FONT_SANS_B, 17)
    f_sm  = ImageFont.truetype(FONT_SANS_B, 15)
    f_duna = ImageFont.truetype(FONT_SERIF_B, 28)

    def draw_label(px: float, py: float, text: str, font, fill=INK_DARK, halo=CREAM_HALO, halo_r: int = 2):
        for ox in range(-halo_r, halo_r + 1):
            for oy in range(-halo_r, halo_r + 1):
                if ox == 0 and oy == 0:
                    continue
                d.text((px + ox, py + oy), text, font=font, fill=halo, anchor="mm")
        d.text((px, py), text, font=font, fill=fill, anchor="mm")

    def wlabel(wx: float, wy: float, text: str, font, fill=INK_DARK, halo=CREAM_HALO):
        px_l, py_l = w2p(wx, wy)
        draw_label(px_l, py_l, text, font, fill=fill, halo=halo)

    # North Sector Labels
    wlabel(-650,  890, "MÁTYÁS-", f_sec, fill=INK_DARK)
    wlabel(-650,  816, "TEMPLOM", f_sec, fill=INK_DARK)
    wlabel( 272, 1196, "HALÁSZBÁSTYA", f_sec, fill=INK_DARK)
    wlabel( 676, 1004, "Főtorony", f_sm, fill=INK_MED)
    wlabel( 212, 1060, "Szent István", f_sm, fill=INK_DARK)
    wlabel(  -8,  706, "SZENTHÁROMSÁG", f_sm, fill=INK_DARK)
    wlabel(  -8,  642, "TÉR", f_sm, fill=INK_DARK)

    # Central Sector Labels
    wlabel( 380,  274, "TÁRNOK UTCA", f_sec, fill=INK_DARK)
    wlabel(  44, -148, "Ruszwurm", f_sub, fill=INK_DARK)
    wlabel(  44, -220, "Barokk ház", f_sm, fill=INK_MED)
    # 1943 Telefonfülke label neatly just below/right of (-340, -340)
    wlabel(-230, -425, "Telefonfülke", f_sm, fill=(28, 72, 52))
    # Underground Kazamata label
    wlabel(-624,  156, "KAZAMATA", f_sub, fill=KAZ_BROWN, halo=(226, 206, 174))
    wlabel(-624,   90, "(alagút)", f_sm, fill=KAZ_BROWN, halo=(226, 206, 174))

    # East Rampart & Turul Labels
    wlabel( 692,  -16, "DUNAI", f_sm, fill=INK_DARK)
    wlabel( 692,  -80, "BÁSTYASÉTÁNY", f_sm, fill=INK_DARK)
    wlabel( 754, -482, "Turul", f_sub, fill=INK_DARK)

    # South Palace & Courtyard Labels
    wlabel( 210, -545, "HABSBURG-KAPU", f_sub, fill=INK_DARK)
    wlabel( 150, -760, "HUNYADI-UDVAR", f_sec, fill=INK_DARK)
    wlabel( 620, -1085, "Mátyás kútja", f_sm, fill=INK_WATER)
    wlabel( 192, -1186, "OROSZLÁNOS-KAPU", f_sub, fill=INK_DARK)
    wlabel(-655, -830, "SZENT ISTVÁN-", f_sub, fill=INK_DARK)
    wlabel(-655, -902, "TEREM", f_sub, fill=INK_DARK)

    # Danube vertical spaced blue serif lettering ('D U N A') along mid-river channel
    for idx_ch, ch in enumerate("DUNA"):
        draw_label(892, 444 + idx_ch * 60, ch, f_duna, fill=INK_WATER, halo=(168, 198, 214), halo_r=2)

    # -------------------------------------------------------------------------
    # 8. VINTAGE COMPASS ROSE (E / K / D / NY) & TACTICAL LEGEND + SCALE BAR
    # -------------------------------------------------------------------------
    cx_r, cy_r = 894.0, 250.0
    # Outer compass dial circles
    d.ellipse([cx_r - 64, cy_r - 64, cx_r + 64, cy_r + 64], fill=(224, 212, 184), outline=INK_DARK, width=3)
    d.ellipse([cx_r - 56, cy_r - 56, cx_r + 56, cy_r + 56], outline=INK_MED, width=2)
    # Minor NE/SE/SW/NW rose points
    for k in range(4):
        ang = np.radians(45.0 + k * 90.0)
        ca, sa = float(np.cos(ang)), float(np.sin(ang))
        px_v, py_v = -sa, ca
        tip = (cx_r + 38.0 * ca, cy_r + 38.0 * sa)
        l_pt = (cx_r + 8.5 * px_v, cy_r + 8.5 * py_v)
        r_pt = (cx_r - 8.5 * px_v, cy_r - 8.5 * py_v)
        d.polygon([(cx_r, cy_r), l_pt, tip], fill=INK_MED, outline=INK_DARK)
        d.polygon([(cx_r, cy_r), tip, r_pt], fill=(238, 226, 196), outline=INK_DARK)
    # Major N/E/S/W rose points (North highlighted in crimson-sepia)
    for k in range(4):
        ang = np.radians(-90.0 + k * 90.0)
        ca, sa = float(np.cos(ang)), float(np.sin(ang))
        px_v, py_v = -sa, ca
        tip = (cx_r + 53.0 * ca, cy_r + 53.0 * sa)
        l_pt = (cx_r + 11.5 * px_v, cy_r + 11.5 * py_v)
        r_pt = (cx_r - 11.5 * px_v, cy_r - 11.5 * py_v)
        col_l = BOMB_RED if (k == 0) else INK_DARK
        d.polygon([(cx_r, cy_r), l_pt, tip], fill=col_l, outline=INK_DARK)
        d.polygon([(cx_r, cy_r), tip, r_pt], fill=(244, 234, 206), outline=INK_DARK)
    d.ellipse([cx_r - 7, cy_r - 7, cx_r + 7, cy_r + 7], fill=GOLD_STAR, outline=INK_DARK, width=2)

    f_comp = ImageFont.truetype(FONT_SERIF_B, 23)
    draw_label(cx_r,      cy_r - 82, "E",  f_comp, fill=BOMB_RED, halo=(168, 198, 214), halo_r=2)
    draw_label(cx_r + 80, cy_r,      "K",  f_comp, fill=INK_DARK, halo=(168, 198, 214), halo_r=2)
    draw_label(cx_r,      cy_r + 82, "D",  f_comp, fill=INK_DARK, halo=(168, 198, 214), halo_r=2)
    draw_label(cx_r - 84, cy_r,      "NY", f_comp, fill=INK_DARK, halo=(168, 198, 214), halo_r=2)

    # Compact Vintage Legend Inset & Metric Scale Bar (Lower-Right over Danube margin)
    lg_x0, lg_y0, lg_x1, lg_y1 = 768, 738, 976, 964
    d.rectangle([lg_x0 + 4, lg_y0 + 4, lg_x1 + 4, lg_y1 + 4], fill=(108, 134, 152))
    d.rectangle([lg_x0, lg_y0, lg_x1, lg_y1], fill=(234, 222, 190), outline=INK_DARK, width=3)
    d.rectangle([lg_x0 + 6, lg_y0 + 6, lg_x1 - 6, lg_y1 - 6], outline=INK_SOFT, width=2)

    f_leg_h = ImageFont.truetype(FONT_SERIF_B, 17)
    f_leg   = ImageFont.truetype(FONT_SANS_B, 15)
    d.text(((lg_x0 + lg_x1) * 0.5, lg_y0 + 24), "JELMAGYARÁZAT", font=f_leg_h, fill=INK_DARK, anchor="mm")
    d.line([(lg_x0 + 18, lg_y0 + 38), (lg_x1 - 18, lg_y0 + 38)], fill=INK_MED, width=2)

    # Legend item 1: Bomb A / B
    d.ellipse([lg_x0 + 20, lg_y0 + 52, lg_x0 + 42, lg_y0 + 74], fill=BOMB_RED, outline=INK_DARK, width=2)
    d.text((lg_x0 + 31, lg_y0 + 63), "A", font=f_tiny, fill=(255, 248, 232), anchor="mm")
    d.text((lg_x0 + 54, lg_y0 + 63), "Bomba A / B", font=f_leg, fill=INK_DARK, anchor="lm")

    # Legend item 2: Kazamata dashed tunnel
    draw_dashed_line((lg_x0 + 18, lg_y0 + 98), (lg_x0 + 46, lg_y0 + 98), KAZ_BROWN, width=4, dash=8.0, gap=5.0)
    d.text((lg_x0 + 54, lg_y0 + 98), "Kazamata", font=f_leg, fill=KAZ_BROWN, anchor="lm")

    # Legend item 3: 7 Golden Explorer Stars
    cx_ls, cy_ls = lg_x0 + 31, lg_y0 + 132
    s_pts = [
        (cx_ls + (11.0 if k % 2 == 0 else 4.6) * np.cos(-np.pi * 0.5 + k * np.pi / 5.0),
         cy_ls + (11.0 if k % 2 == 0 else 4.6) * np.sin(-np.pi * 0.5 + k * np.pi / 5.0))
        for k in range(10)
    ]
    d.polygon(s_pts, fill=GOLD_STAR, outline=(72, 46, 16), width=2)
    d.text((lg_x0 + 54, lg_y0 + 132), "7 Látnivaló", font=f_leg, fill=INK_DARK, anchor="lm")

    # Legend item 4: Vintage alternating metric scale bar
    sb_y = lg_y0 + 178
    sb_x0, sb_w = lg_x0 + 24, 160
    for seg_i in range(4):
        sx0 = sb_x0 + seg_i * (sb_w // 4)
        sx1 = sx0 + (sb_w // 4)
        d.rectangle([sx0, sb_y, sx1, sb_y + 10], fill=INK_DARK if (seg_i % 2 == 0) else PLAZA_FILL, outline=INK_DARK, width=2)
    d.text((sb_x0, sb_y - 12), "0", font=f_tiny, fill=INK_DARK, anchor="mm")
    d.text((sb_x0 + sb_w // 2, sb_y - 12), "25m", font=f_tiny, fill=INK_DARK, anchor="mm")
    d.text((sb_x0 + sb_w, sb_y - 12), "50m", font=f_tiny, fill=INK_DARK, anchor="mm")
    d.text(((lg_x0 + lg_x1) * 0.5, sb_y + 26), "M = 1 : 2500", font=f_tiny, fill=INK_MED, anchor="mm")

    # -------------------------------------------------------------------------
    # 9. ORNATE 1943 DOUBLE INK BORDER & TOP CARTOUCHE BANNER
    # -------------------------------------------------------------------------
    # Outer sepia-aged margin trim + alternating cartographic degree-track border
    d.rectangle([0, 0, W - 1, H - 1], outline=INK_DARK, width=6)
    d.rectangle([16, 16, W - 17, H - 17], outline=INK_DARK, width=4)
    d.rectangle([28, 28, W - 29, H - 29], outline=INK_DARK, width=3)
    # Alternating black/parchment cartographic railroad ticks along all 4 border bars
    tick = 48
    for pos in range(28, W - 28, tick):
        if ((pos - 28) // tick) % 2 == 0:
            x_e = min(pos + tick, W - 28)
            d.rectangle([pos, 18, x_e, 26], fill=INK_DARK)
            d.rectangle([pos, H - 27, x_e, H - 19], fill=INK_DARK)
            d.rectangle([18, pos, 26, x_e], fill=INK_DARK)
            d.rectangle([W - 27, pos, W - 19, x_e], fill=INK_DARK)
    # Ornate corner medallions
    for cx_c, cy_c in ((22, 22), (W - 23, 22), (22, H - 23), (W - 23, H - 23)):
        d.rectangle([cx_c - 7, cy_c - 7, cx_c + 7, cy_c + 7], fill=GOLD_STAR, outline=INK_DARK, width=2)

    # Top Vintage Military Cartouche: "BUDAVAR 1943 - TAKTIKAI TERKEP"
    c_x0, c_y0, c_x1, c_y1 = 112, 36, 912, 108
    d.rectangle([c_x0 + 4, c_y0 + 4, c_x1 + 4, c_y1 + 4], fill=(158, 140, 112))
    d.rectangle([c_x0, c_y0, c_x1, c_y1], fill=(238, 224, 190), outline=INK_DARK, width=4)
    d.rectangle([c_x0 + 7, c_y0 + 7, c_x1 - 7, c_y1 - 7], outline=(168, 128, 52), width=2)
    # Small corner rivets on title cartouche
    for rx_c, ry_c in ((c_x0 + 18, c_y0 + 18), (c_x1 - 18, c_y0 + 18), (c_x0 + 18, c_y1 - 18), (c_x1 - 18, c_y1 - 18)):
        d.ellipse([rx_c - 4, ry_c - 4, rx_c + 4, ry_c + 4], fill=(182, 138, 52), outline=INK_DARK, width=1)
    f_title = ImageFont.truetype(FONT_SERIF_B, 34)
    d.text((512, 72), "BUDAVAR 1943 - TAKTIKAI TERKEP", font=f_title, fill=INK_DARK, anchor="mm")

    # Subtle final archival paper grain & gentle ink patina (keeps text & markers razor-sharp!)
    arr = np.asarray(img, dtype=np.float32)
    arr += 5.5 * (n_fiber[:, :, None] - 0.5)
    # Soft warm edge patina
    arr *= (0.94 + 0.06 * np.clip(edge_d / 64.0, 0.0, 1.0))[:, :, None]
    final_rgb = Image.fromarray(np.clip(np.round(arr), 0, 255).astype(np.uint8), "RGB")
    final_512 = final_rgb.resize((512, 512), Image.Resampling.LANCZOS)
    return final_512.convert("RGBA")


def main():
    img_out = os.path.join(BUILD_ROOT, "images")
    mat_out = os.path.join(BUILD_ROOT, "materials")
    os.makedirs(img_out, exist_ok=True)
    os.makedirs(mat_out, exist_ok=True)
    os.makedirs(WEB_TEX_DIR, exist_ok=True)

    # 16 Hero Materials receiving dual-compatible CoD2 1.3 DX9 DXT5 normal maps (RGBA=(nx,ny,nz,nx), semantic=3):
    # Cobblestone & Danube Water get 512x512; architectural & interior heroes get 256x256.
    HERO_NORMAL_MAPS: dict[str, tuple[tuple[int, int], float]] = {
        "budavar_buda_cobble":       ((512, 512), 0.48),
        "budavar_danube_water":      ((512, 512), 0.42),
        "budavar_soskut_stone":      ((256, 256), 0.46),
        "budavar_palota_ashlar":     ((256, 256), 0.46),
        "budavar_zsolnay_tiles":     ((256, 256), 0.45),
        "budavar_church_gold":       ((256, 256), 0.46),
        "budavar_church_marble":     ((256, 256), 0.40),
        "budavar_church_carved_oak": ((256, 256), 0.48),
        "budavar_matyas_fresco":     ((256, 256), 0.38),
        "budavar_cliff_rock":        ((256, 256), 0.48),
        "budavar_castle_brick":      ((256, 256), 0.46),
        "budavar_st_stephen_panel":  ((256, 256), 0.45),
        "budavar_dark_oak":          ((256, 256), 0.45),
        "budavar_bronze_patina":     ((256, 256), 0.42),
        "budavar_baroque_ochre":     ((256, 256), 0.40),
        "budavar_baroque_cream":     ((256, 256), 0.40),
    }

    manifest = []
    normal_manifest = []

    def build_entry(mat_name, pil_img, size, mipmapped, clamp, mat_kind, surf_flag, contents, tex_scale, cull_none=False, seam_blend=False, zero_alpha_rgb=HORIZON_MIST_RGB, preserve_alpha=False):
        keep_alpha = (mat_kind == "world_blend") or preserve_alpha
        if keep_alpha:
            src_rgba = pil_img.convert("RGBA")
            resized = src_rgba if src_rgba.size == size else _resize_rgba_alpha_weighted(src_rgba, size, mist_rgb=zero_alpha_rgb)
        else:
            resized = pil_img.convert("RGB").resize(size, Image.Resampling.LANCZOS)
        if mipmapped and not clamp and seam_blend:
            resized = make_seamless(resized)
        iwi_path = os.path.join(img_out, f"{mat_name}.iwi")
        iwi_bytes = write_iwi_v5(resized, iwi_path, mipmapped=mipmapped, clamp=clamp, zero_alpha_rgb=zero_alpha_rgb)

        nmap_name = None
        nmap_kb = 0
        if mat_name in HERO_NORMAL_MAPS and mat_kind == "world_opaque":
            n_sz, n_amp = HERO_NORMAL_MAPS[mat_name]
            nmap_name = f"{mat_name}_n"
            nmap_img = generate_tangent_normal_map(resized, out_size=n_sz, amplitude=n_amp)
            nmap_path = os.path.join(img_out, f"{nmap_name}.iwi")
            n_bytes = write_iwi_v5(nmap_img, nmap_path, mipmapped=True, clamp=clamp, is_normal_map=True)
            nmap_kb = n_bytes // 1024
            normal_manifest.append((nmap_name, n_sz, n_bytes))

        mat_bytes = write_cod2_material(
            mat_out, mat_name, mat_name,
            kind=mat_kind, surface_flags=surf_flag, contents=contents, tex_scale=tex_scale,
            clamp=clamp, cull_none=cull_none, normal_image_name=nmap_name,
        )
        web_size = (min(size[0], 512), min(size[1], 512))
        if keep_alpha:
            # RGBA PNG for the WebGL/HUD preview (alpha-blended horizon, godray, or 2D HUD) + JPG catalog preview
            web_rgba = resized if resized.size == web_size else _resize_rgba_alpha_weighted(resized, web_size, mist_rgb=zero_alpha_rgb)
            web_rgba.save(os.path.join(WEB_TEX_DIR, f"{mat_name}.png"))
            if "vista" in mat_name:
                composite_vista_over_sky_toujane(web_rgba, mat_name).save(
                    os.path.join(WEB_TEX_DIR, f"{mat_name}.jpg"), quality=86
                )
            else:
                # Composite non-vista translucent blend over warm dark backdrop for JPG catalog thumbnail
                bg = Image.new("RGBA", web_rgba.size, (32, 28, 22, 255))
                Image.alpha_composite(bg, web_rgba).convert("RGB").save(
                    os.path.join(WEB_TEX_DIR, f"{mat_name}.jpg"), quality=90 if mat_kind == "2d" else 86
                )
        else:
            resized.resize(web_size, Image.Resampling.LANCZOS).save(
                os.path.join(WEB_TEX_DIR, f"{mat_name}.jpg"), quality=86
            )
        manifest.append((mat_name, size, iwi_bytes, mat_bytes))
        n_tag = f" + NMap={nmap_kb:3d} KB" if nmap_name else ""
        print(f"[OK] {mat_name:28s} {size[0]}x{size[1]} clamp={int(clamp)} cull_none={int(cull_none)} -> IWi={iwi_bytes//1024:4d} KB, Mat={mat_bytes:3d} B{n_tag}")

    # 1. Four Seamless Sky-Faded Sunny 1943 Budapest Horizon Vistas (1024x512, mipmapped + clamped)
    vista_imgs = build_seamless_horizon_vistas()
    for mname, img in vista_imgs.items():
        # v1.4: phong_blend (a_training_target layout, sortKey 28) -> DXT5 alpha dissolves the ridge into the real sky
        build_entry(mname, img, (1024, 512), True, True, "world_blend", SURF_DEFAULT, CONTENTS_SOLID, (1024, 512))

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

    # 3. 32 Relief-Baked Custom Budapest Architectural & Landscape Materials (100% Zero Stock Dependencies!)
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
        ("budavar_danube_water",     tex_danube_water(),            (1024, 1024), SURF_WATER, (512, 512)),
        ("budavar_city_facade",      tex_city_facade(),             (512, 512), SURF_BRICK,   (192, 192)),
        ("budavar_parl_gothic",      tex_parliament_gothic(),       (512, 512), SURF_ROCK,    (128, 128)),
        ("budavar_parl_dome",        tex_parliament_dome(),         (512, 512), SURF_BRICK,   (96, 96)),
        ("budavar_bridge_pylon",     tex_bridge_pylon_ashlar(),     (512, 512), SURF_ROCK,    (128, 128)),
        ("budavar_bridge_truss",     tex_bridge_truss_iron(),       (512, 256), SURF_METAL,   (96, 48)),
        ("budavar_church_gold",      tex_church_gilded_altar(),     (512, 512), SURF_METAL,   (64, 64)),
        ("budavar_church_marble",    tex_church_polychrome_marble(),(512, 512), SURF_ROCK,    (96, 96)),
        ("budavar_church_carved_oak",tex_church_carved_oak(),       (512, 512), SURF_WOOD,    (64, 64)),
    ]
    for mname, img, sz, sflag, tscale in procedural_specs:
        build_entry(mname, img, sz, True, False, "world_opaque", sflag, CONTENTS_SOLID, tscale, seam_blend=False)

    # 3b. v1.5 St Stephen equestrian statue: cast bronze patina (tiled) + Stróbl limestone relief panel (clamped)
    build_entry("budavar_bronze_patina", tex_bronze_patina(), (512, 512), True, False, "world_opaque", SURF_METAL, CONTENTS_SOLID, (64, 64))
    relief_src = Image.open(find_artifact_img("strobl_relief_panel")).convert("RGB")
    rw, rh = relief_src.size
    crop_w = min(rw, rh * 2)
    crop_h = min(rh, crop_w // 2)
    relief_src = relief_src.crop(((rw - crop_w) // 2, (rh - crop_h) // 2, (rw - crop_w) // 2 + crop_w, (rh - crop_h) // 2 + crop_h))
    build_entry("budavar_strobl_relief", relief_src, (1024, 512), True, True, "world_opaque", SURF_ROCK, CONTENTS_SOLID, (76, 38))

    # 3c. v1.9 Eight Bespoke 512x512 Budapest Heritage, Foliage, Signage & Café Materials (Sobel+AO baked, 0 external deps)
    v19_specs = [
        ("budavar_zsolnay_eosin", tex_zsolnay_eosin(), False, SURF_ROCK,  (64, 64)),
        ("budavar_foliage_ivy",   tex_foliage_ivy(),   False, SURF_GRASS, (64, 64)),
        ("budavar_foliage_bark",  tex_foliage_bark(),  False, SURF_BARK,  (64, 128)),
        ("budavar_geranium_box",  tex_geranium_box(),  False, SURF_GRASS, (64, 64)),
        ("budavar_shelter_sign",  tex_shelter_sign(),  True,  SURF_ROCK,  (64, 64)),
        ("budavar_ruszwurm_sign", tex_ruszwurm_sign(), True,  SURF_METAL, (64, 64)),
        ("budavar_litfas_poster", tex_litfas_poster(), False, SURF_PAPER, (128, 128)),
        ("budavar_awning_stripe", tex_awning_stripe(), False, SURF_CLOTH, (64, 64)),
    ]
    for mname, img, do_clamp, sflag, tscale in v19_specs:
        build_entry(mname, img, (512, 512), True, do_clamp, "world_opaque", sflag, CONTENTS_SOLID, tscale, seam_blend=False)

    # 3d. v2.0 Four New Volumetric Godray, Matthias Tower Clock & 1943 Budapest Heritage Signage Assets
    build_entry(
        "budavar_godray_beam", tex_godray_beam(), (256, 256), True, True, "world_blend",
        SURF_DEFAULT, CONTENTS_NONCOLLIDING, (128, 128), cull_none=True,
        zero_alpha_rgb=(255.0, 238.0, 188.0),
    )
    build_entry("budavar_tower_clock",    tex_tower_clock(),    (512, 512), True, True, "world_opaque", SURF_METAL, CONTENTS_SOLID, (64, 64))
    build_entry("budavar_arany_sas_sign", tex_arany_sas_sign(), (512, 512), True, True, "world_opaque", SURF_METAL, CONTENTS_SOLID, (64, 64))
    build_entry("budavar_posta_sign",     tex_posta_sign(),     (512, 512), True, True, "world_opaque", SURF_METAL, CONTENTS_SOLID, (64, 64))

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

    # 7. v2.1 Custom CoD2 1.3 2D HUD Shaders (clamped, no_mips, DXT5 RGBA):
    #    - budavar_use_hint (256x64): 1943 dark-mahogany & gilded-brass rounded HUD interaction prompt plaque
    #    - budavar_tactical_map (512x512): 1943 vintage Hungarian military top-down tactical map of mp_budavar
    build_entry(
        "budavar_use_hint", tex_hud_use_hint(), (256, 64), False, True, "2d",
        SURF_DEFAULT, CONTENTS_SOLID, (256, 64),
        zero_alpha_rgb=(168.0, 128.0, 58.0), preserve_alpha=True,
    )
    build_entry(
        "budavar_tactical_map", tex_tactical_map(), (512, 512), False, True, "2d",
        SURF_DEFAULT, CONTENTS_SOLID, (512, 512),
        zero_alpha_rgb=(218.0, 200.0, 162.0), preserve_alpha=True,
    )

    print(f"\nSuccessfully compiled {len(manifest)} custom CoD2 1.3 IWi v5 + binary material assets (+ {len(normal_manifest)} DX9 DXT5 normal maps)!")


if __name__ == "__main__":
    main()
