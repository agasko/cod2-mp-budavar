#!/usr/bin/python3
"""
Call of Duty 2 (Patch 1.3) v2.0 Audio DSP & Soundalias Generator for mp_budavar
Synthesizes 5 original, copyright-free 16-bit signed PCM mono 22050 Hz WAV assets:
  1. church_gregorian.wav (~22s seamless loop) - Dorian-mode monastic Gregorian organum choir + pipe organ + cathedral reverb
  2. fountain_water.wav   (~8s  seamless loop) - Matyas kutja cascading fountain water + Minnaert droplets + stone basin rumble
  3. danube_wind.wav      (~10s seamless loop) - Summer Castle Hill / Danube Bastion airy breeze
  4. kazamata_drip.wav    (~10s seamless loop) - Subterranean limestone tunnel room tone + echoing cavern water drops
  5. church_bell.wav      (~7s  one-shot)      - Matthias Church bronze cathedral bell (inharmonic partials + tower reflection)

Also writes pure 7-bit ASCII 24-column CoD2 1.3 soundalias CSV:
  iwd_staging/soundaliases/mp_budavar.csv
"""

import os
import math
import wave
import csv
import numpy as np

SR = 22050
STAGING_DIR = "/home/antigravity/cod2_budavar/iwd_staging"
SOUND_DIR = os.path.join(STAGING_DIR, "sound", "budavar")
ALIAS_CSV = os.path.join(STAGING_DIR, "soundaliases", "mp_budavar.csv")

COD2_SOUNDALIAS_HEADER = (
    "name,sequence,file,vol_min,vol_max,vol_mod,pitch_min,pitch_max,"
    "dist_min,dist_max,channel,type,probability,loop,masterslave,"
    "loadspec,subtitle,compression,secondaryaliasname,volumefalloffcurve,"
    "startdelay,speakermap,reverb,lfe percentage"
)


def _fft_bandpass(x: np.ndarray, f_lo: float, f_hi: float, order: float = 2.0) -> np.ndarray:
    """Zero-phase smooth FFT bandpass filter preserving periodicity."""
    n = len(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    spec = np.fft.rfft(x)
    gain = np.ones_like(freqs, dtype=np.float64)
    if f_lo > 0.0:
        gain *= 1.0 / np.sqrt(1.0 + (f_lo / np.maximum(freqs, 1e-3)) ** (2.0 * order))
        gain[0] = 0.0
    if f_hi > 0.0 and f_hi < SR * 0.5:
        gain *= 1.0 / np.sqrt(1.0 + (freqs / f_hi) ** (2.0 * order))
    return np.fft.irfft(spec * gain, n=n)


def _fft_lowpass(x: np.ndarray, f_cut: float, order: float = 2.0) -> np.ndarray:
    """Zero-phase smooth FFT lowpass filter preserving periodicity."""
    return _fft_bandpass(x, 0.0, f_cut, order=order)


def _pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """Generates exact 1/f pink noise via FFT spectral shaping."""
    white = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    spec = np.fft.rfft(white)
    scale = 1.0 / np.sqrt(np.maximum(freqs, 20.0) / 20.0)
    scale[0] = 0.0
    y = np.fft.irfft(spec * scale, n=n)
    return y / (np.std(y) + 1e-9)


def _equal_power_loop_xfade(sig: np.ndarray, n_loop: int) -> np.ndarray:
    """
    Wraps a signal of length (n_loop + n_xfade) into a mathematically seamless loop
    of length n_loop using equal-power cosine/sine crossfade (constant RMS across seam).
    """
    n_xfade = len(sig) - n_loop
    assert n_xfade > 0 and n_xfade < n_loop // 2
    out = sig[:n_loop].copy()
    t = np.linspace(0.0, 0.5 * math.pi, n_xfade, endpoint=False, dtype=np.float64)
    fade_in = np.sin(t)
    fade_out = np.cos(t)
    out[:n_xfade] = out[:n_xfade] * fade_in + sig[n_loop : n_loop + n_xfade] * fade_out
    return out


def _circular_convolve(dry: np.ndarray, ir: np.ndarray) -> np.ndarray:
    """Circular FFT convolution so reverb tail wraps seamlessly around loop boundaries."""
    n = len(dry)
    ir_pad = np.zeros(n, dtype=np.float64)
    m = min(n, len(ir))
    ir_pad[:m] = ir[:m]
    return np.fft.irfft(np.fft.rfft(dry) * np.fft.rfft(ir_pad), n=n)


def _linear_convolve(dry: np.ndarray, ir: np.ndarray, out_len: int) -> np.ndarray:
    """Fast FFT linear convolution truncated cleanly to out_len."""
    n_fft = 1 << (len(dry) + len(ir) - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(dry, n=n_fft) * np.fft.rfft(ir, n=n_fft), n=n_fft)
    return y[:out_len]


def _make_cathedral_ir(dur_sec: float = 4.0, seed: int = 101) -> np.ndarray:
    """
    Builds a warm gothic limestone cathedral impulse response:
    - Discrete vault early reflections (18..125 ms)
    - Dual-band diffuse velvet tail (long warm bass/mid decay 3.6s, soft high-freq limestone damping 1.1s)
    """
    rng = np.random.default_rng(seed)
    n = int(round(dur_sec * SR))
    t = np.arange(n, dtype=np.float64) / SR

    ir = np.zeros(n, dtype=np.float64)
    # Direct impulse
    ir[0] = 0.65

    # Matthias Church gothic nave/vault discrete early reflections
    early_taps = [
        (0.019, 0.24), (0.031, -0.21), (0.047, 0.19), (0.063, 0.17),
        (0.082, -0.15), (0.104, 0.14), (0.128, -0.12), (0.157, 0.10),
    ]
    for td, amp in early_taps:
        idx = int(round(td * SR))
        if idx < n:
            ir[idx] += amp

    # Diffuse stone tail with gradual onset (35 ms pre-swell)
    onset = 1.0 - np.exp(-t / 0.045)
    raw = rng.standard_normal(n)
    low_band = _fft_bandpass(raw, 55.0, 950.0, order=2.0) * np.exp(-t / 1.35)
    mid_band = _fft_bandpass(raw, 700.0, 2200.0, order=2.0) * np.exp(-t / 0.85)
    hi_band  = _fft_bandpass(raw, 1800.0, 4200.0, order=2.0) * np.exp(-t / 0.40)

    diffuse = onset * (0.48 * low_band + 0.34 * mid_band + 0.12 * hi_band)
    # Smooth tail fade-out at end of IR
    fade_n = int(0.25 * SR)
    diffuse[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n)))

    ir += 0.26 * diffuse
    # Normalize IR energy cleanly
    ir /= np.sqrt(np.sum(ir * ir) + 1e-12)
    return ir


def _make_cavern_ir(dur_sec: float = 2.4, seed: int = 404) -> np.ndarray:
    """Builds a damp subterranean limestone Kazamata tunnel impulse response."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_sec * SR))
    t = np.arange(n, dtype=np.float64) / SR
    ir = np.zeros(n, dtype=np.float64)
    ir[0] = 0.80
    # Crisp parallel stone-wall slapback echoes
    for td, amp in [
        (0.038, 0.32), (0.079, -0.26), (0.124, 0.22),
        (0.178, -0.18), (0.242, 0.14), (0.315, -0.10),
    ]:
        idx = int(round(td * SR))
        if idx < n:
            ir[idx] += amp
    raw = rng.standard_normal(n)
    tail = (1.0 - np.exp(-t / 0.03)) * (
        0.55 * _fft_bandpass(raw, 120.0, 1400.0, order=2.0) * np.exp(-t / 0.55)
        + 0.30 * _fft_bandpass(raw, 1200.0, 3400.0, order=2.0) * np.exp(-t / 0.32)
    )
    fade_n = int(0.15 * SR)
    tail[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n)))
    ir += 0.28 * tail
    ir /= np.sqrt(np.sum(ir * ir) + 1e-12)
    return ir


def _normalize_and_write_wav(path: str, samples: np.ndarray, target_peak: float = 0.86) -> dict:
    """DC-removes, gently limits, normalizes to target_peak <= 0.92, writes 16-bit mono 22050 Hz WAV."""
    y = np.asarray(samples, dtype=np.float64)
    y = y - np.mean(y)
    # Soft saturation safety for warm analog headroom
    peak_raw = float(np.max(np.abs(y))) + 1e-12
    y = y * (target_peak / peak_raw)
    y = np.clip(y, -0.92, 0.92)

    pcm = np.round(y * 32767.0).astype("<i2")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    f_norm = pcm.astype(np.float64) / 32767.0
    return {
        "path": path,
        "bytes": os.path.getsize(path),
        "samples": len(pcm),
        "duration": len(pcm) / SR,
        "peak": float(np.max(np.abs(f_norm))),
        "rms": float(np.sqrt(np.mean(f_norm * f_norm))),
        "loop_delta": float(abs(f_norm[-1] - f_norm[0])),
    }


# =============================================================================
# 1. CHURCH GREGORIAN CHANT (~22.0s seamless loop)
# =============================================================================
def synth_church_gregorian() -> np.ndarray:
    """
    Original medieval D-Dorian monastic Gregorian organum chant:
    - 5 warm baritone/tenor vocal formant voices (bandlimited glottal harmonics shaped by
      smoothly morphing male vowel formants a/o/u/e, legato portamento glides, subtle vibrato)
    - Parallel medieval fifth/octave organum accompaniment + soft cathedral bourdon pipe-organ drone
    - Circularly convolved through a 4.0s gothic stone cathedral reverb for an ethereal seamless loop
    """
    dur = 18.0
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(1943)

    # D Dorian pitches (Hz)
    NOTES = {
        "D2": 73.416, "A2": 110.000, "C3": 130.813,
        "D3": 146.832, "E3": 164.814, "F3": 174.614,
        "G3": 195.998, "A3": 220.000, "B3": 246.942,
    }
    # Male monastic baritone/tenor vowel formants: (F1, BW1, A1), (F2, BW2, A2), (F3, BW3, A3)
    VOWELS = {
        "o": ((440.0, 75.0, 1.00), (790.0, 100.0, 0.52), (2420.0, 175.0, 0.14)),
        "a": ((640.0, 88.0, 1.00), (1080.0, 115.0, 0.58), (2480.0, 180.0, 0.16)),
        "u": ((330.0, 68.0, 1.00), (670.0, 95.0, 0.42), (2350.0, 180.0, 0.11)),
        "e": ((475.0, 78.0, 1.00), (1680.0, 128.0, 0.48), (2520.0, 180.0, 0.15)),
    }

    # Two solemn Dorian liturgical cantus firmus phrases across 18.0s:
    # (start_s, end_s, melody_note, organum_note, vowel)
    score = [
        # Phrase 1: gentle ascent to A3, solemn stepwise descent to D3
        (0.30,  1.80, "D3", "D3", "o"),
        (1.80,  2.85, "F3", "D3", "a"),
        (2.85,  4.00, "G3", "D3", "a"),
        (4.00,  5.50, "A3", "D3", "o"),
        (5.50,  6.45, "G3", "D3", "e"),
        (6.45,  7.40, "F3", "C3", "a"),
        (7.40,  8.30, "E3", "A2", "u"),
        (8.30,  9.20, "D3", "D3", "o"),
        # Natural monastic breath (9.20 .. 9.85s — reverb + soft pipe-organ drone sustain)
        # Phrase 2: meditative response in Dorian mode returning to tonic D3
        (9.85,  11.15, "A3", "D3", "o"),
        (11.15, 12.15, "G3", "D3", "a"),
        (12.15, 13.20, "F3", "D3", "u"),
        (13.20, 14.30, "G3", "C3", "o"),
        (14.30, 15.30, "E3", "A2", "e"),
        (15.30, 16.30, "F3", "D3", "a"),
        (16.30, 17.65, "D3", "D3", "o"),
    ]

    # Build smooth continuous pitch, vowel-formant, and phrase-amplitude trajectories
    f0_mel = np.full(n, NOTES["D3"], dtype=np.float64)
    f0_org = np.full(n, NOTES["D3"], dtype=np.float64)
    amp_env = np.zeros(n, dtype=np.float64)
    f1_arr = np.full(n, 440.0, dtype=np.float64)
    f2_arr = np.full(n, 790.0, dtype=np.float64)
    f3_arr = np.full(n, 2420.0, dtype=np.float64)
    bw1_arr = np.full(n, 75.0, dtype=np.float64)
    bw2_arr = np.full(n, 100.0, dtype=np.float64)
    a2_arr = np.full(n, 0.52, dtype=np.float64)

    for s0, s1, n_mel, n_org, vow in score:
        i0 = int(round(s0 * SR))
        i1 = min(n, int(round(s1 * SR)))
        f0_mel[i0:i1] = NOTES[n_mel]
        f0_org[i0:i1] = NOTES[n_org]
        (vf1, vb1, _), (vf2, vb2, va2), (vf3, _, _) = VOWELS[vow]
        f1_arr[i0:i1] = vf1
        f2_arr[i0:i1] = vf2
        f3_arr[i0:i1] = vf3
        bw1_arr[i0:i1] = vb1
        bw2_arr[i0:i1] = vb2
        a2_arr[i0:i1] = va2

        # Soft phrase articulation (gentle swell on each syllable, smooth fade at phrase ends)
        seg_n = i1 - i0
        seg_env = np.ones(seg_n, dtype=np.float64)
        atk = min(seg_n // 3, int(0.16 * SR))
        rel = min(seg_n // 3, int(0.14 * SR))
        seg_env[:atk] = 0.72 + 0.28 * (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, atk)))
        seg_env[-rel:] = 0.72 + 0.28 * (0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, rel)))
        amp_env[i0:i1] = np.maximum(amp_env[i0:i1], seg_env)

    # Smooth overall phrase entrance & exits around the two breath pauses
    for ps, pe in ((0.30, 9.20), (9.85, 17.65)):
        i0 = int(round(ps * SR))
        i1 = int(round(pe * SR))
        atk = int(0.40 * SR)
        rel = int(0.50 * SR)
        amp_env[i0 : i0 + atk] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, atk))
        amp_env[i1 - rel : i1] *= 0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, rel))

    # Smooth portamento glides (~120 ms box/Hann smoothing) for natural legato Gregorian singing
    def _smooth_param(arr: np.ndarray, ms: float) -> np.ndarray:
        klen = max(5, int(round(ms * 0.001 * SR)) | 1)
        win = np.hanning(klen)
        win /= np.sum(win)
        return _circular_convolve(arr, np.roll(np.pad(win, (0, n - klen)), -(klen // 2)))

    f0_mel = _smooth_param(f0_mel, 130.0)
    f0_org = _smooth_param(f0_org, 160.0)
    f1_arr = _smooth_param(f1_arr, 150.0)
    f2_arr = _smooth_param(f2_arr, 150.0)
    f3_arr = _smooth_param(f3_arr, 150.0)
    bw1_arr = _smooth_param(bw1_arr, 150.0)
    bw2_arr = _smooth_param(bw2_arr, 150.0)
    a2_arr = _smooth_param(a2_arr, 150.0)
    amp_env = np.clip(_smooth_param(amp_env, 90.0), 0.0, 1.0)

    def _render_monk_voice(
        f0_base: np.ndarray,
        detune_cents: float,
        vib_hz: float,
        vib_depth: float,
        formant_shift: float,
        voice_env: np.ndarray,
        gain: float,
        phase_seed: float,
    ) -> np.ndarray:
        # Periodic vibrato frequency rounded to integer cycles over dur so phase wraps seamlessly
        vib_cyc = max(1, round(vib_hz * dur)) / dur
        drift_cyc = max(1, round(0.18 * dur)) / dur
        detune_ratio = 2.0 ** (detune_cents / 1200.0)
        f_inst = f0_base * detune_ratio * (
            1.0
            + vib_depth * np.sin(2.0 * math.pi * vib_cyc * t + phase_seed)
            + 0.0018 * np.sin(2.0 * math.pi * drift_cyc * t + 1.7 * phase_seed)
        )
        # Accumulate phase cleanly
        phase = np.cumsum(2.0 * math.pi * f_inst / SR) + phase_seed
        out = np.zeros(n, dtype=np.float64)

        vf1 = f1_arr * formant_shift
        vf2 = f2_arr * formant_shift
        vf3 = f3_arr * formant_shift

        # Additive bandlimited glottal pulse shaped by 3 warm male vocal formants
        for k in range(1, 24):
            fk = k * f_inst
            # Glottal warm spectral slope + high-frequency rolloff (prevents harsh buzz)
            glottal = (1.0 / (k ** 1.32)) * np.exp(-((fk / 2700.0) ** 2))
            g1 = 1.00 / (1.0 + ((fk - vf1) / (bw1_arr * 0.65)) ** 2)
            g2 = a2_arr / (1.0 + ((fk - vf2) / (bw2_arr * 0.65)) ** 2)
            g3 = 0.14 / (1.0 + ((fk - vf3) / 115.0) ** 2)
            amp_k = glottal * (0.12 + g1 + g2 + g3)
            out += amp_k * np.sin(k * phase)
        return out * voice_env * gain

    # 5 monastic male voices: 3 unison/chorus baritone-tenors + 1 organum baritone + 1 deep bass-baritone drone
    choir = np.zeros(n, dtype=np.float64)
    choir += _render_monk_voice(f0_mel,  0.0, 5.1, 0.0042, 1.00, amp_env, 0.34, 0.2)
    choir += _render_monk_voice(f0_mel, -7.5, 4.7, 0.0038, 0.96, amp_env, 0.27, 1.9)
    choir += _render_monk_voice(f0_mel, +6.8, 5.4, 0.0040, 1.04, amp_env, 0.27, 3.7)
    choir += _render_monk_voice(f0_org, -3.2, 4.4, 0.0030, 0.91, amp_env, 0.24, 5.1)

    # 5th voice: deep solemn monastic bass drone on D2 (73.42 Hz) softly undulating
    bass_f0 = np.full(n, NOTES["D2"], dtype=np.float64)
    bass_env = 0.42 + 0.32 * amp_env + 0.10 * np.sin(2.0 * math.pi * (2.0 / dur) * t)
    choir += _render_monk_voice(bass_f0, +2.0, 4.1, 0.0022, 0.86, bass_env, 0.22, 0.8)

    # Subtle human choir breath airiness (softly filtered pink noise following phrase envelope)
    breath = _fft_bandpass(_pink_noise(n, rng), 700.0, 2100.0, order=2.0)
    choir += 0.018 * breath * amp_env

    # Soft cathedral pipe-organ bourdon/principal drone (integer cycles over 18.0s for exact phase continuity)
    organ = np.zeros(n, dtype=np.float64)
    bellows = 0.88 + 0.12 * np.sin(2.0 * math.pi * (3.0 / dur) * t + 0.4)
    for base_hz, w_note in ((73.416, 0.42), (110.000, 0.24), (146.832, 0.22), (220.000, 0.09)):
        f_exact = round(base_hz * dur) / dur
        for h_idx, h_amp in ((1, 1.00), (2, 0.38), (3, 0.14), (4, 0.06)):
            organ += w_note * h_amp * np.sin(2.0 * math.pi * (f_exact * h_idx) * t + 0.3 * h_idx)
    organ = _fft_lowpass(organ * bellows, 950.0, order=2.0)

    dry = choir + 0.22 * organ

    # Lush Matthias Church gothic limestone cathedral reverb (circular convolution = zero-click wrap!)
    ir = _make_cathedral_ir(dur_sec=4.0, seed=101)
    wet = _circular_convolve(dry, ir)

    mix = 0.34 * dry + 0.82 * wet
    # Warm gentle tonal polish (roll off harsh > 4.2 kHz and sub-rumble < 48 Hz)
    mix = _fft_bandpass(mix, 48.0, 4200.0, order=2.0)
    return mix


# =============================================================================
# 2. FOUNTAIN WATER (~6.5s seamless loop for Matyas kutja)
# =============================================================================
def synth_fountain_water() -> np.ndarray:
    """
    Gentle cascading fountain water splash + soft stone-basin rumble + Minnaert water droplets.
    """
    dur = 6.5
    n_loop = int(round(dur * SR))
    n_xfade = int(round(1.0 * SR))
    n_tot = n_loop + n_xfade
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(202)

    p1 = _pink_noise(n_tot, rng)
    p2 = _pink_noise(n_tot, rng)
    p3 = _pink_noise(n_tot, rng)

    # Layer 1: soft stone-basin low water rumble with slow natural surge
    surge = 0.82 + 0.18 * np.sin(2.0 * math.pi * (2.0 / dur) * t) * np.cos(2.0 * math.pi * (1.0 / dur) * t)
    basin = _fft_bandpass(p1, 85.0, 340.0, order=2.0) * surge * 0.44

    # Layer 2: silky falling water cascade shimmer (gentle upper rolloff avoids harsh static)
    flow_mod = 0.86 + 0.14 * np.sin(2.0 * math.pi * (3.0 / dur) * t + 1.1)
    cascade = _fft_bandpass(p2, 480.0, 3200.0, order=2.0) * flow_mod * 0.42

    # Layer 3: fine mist spray
    mist = _fft_bandpass(p3, 2400.0, 5200.0, order=2.0) * 0.14

    # Layer 4: 220 Minnaert bubbling water droplet impulses (authentic rising-pitch bubble physics)
    drops = np.zeros(n_tot, dtype=np.float64)
    for _ in range(220):
        pos = int(rng.integers(0, n_tot - 900))
        d_len = int(rng.integers(240, 760))
        dt = np.arange(d_len, dtype=np.float64) / SR
        f_start = float(rng.uniform(520.0, 1950.0))
        f_rise = float(rng.uniform(1.22, 1.55))
        tau = float(rng.uniform(0.004, 0.013))
        amp = float(rng.uniform(0.06, 0.24))
        phase = 2.0 * math.pi * f_start * (dt + 0.5 * (f_rise - 1.0) * (dt * dt) / max(dt[-1], 1e-4))
        env = (1.0 - np.exp(-dt / 0.0012)) * np.exp(-dt / tau)
        drops[pos : pos + d_len] += amp * env * np.sin(phase)

    raw = basin + cascade + mist + 0.48 * drops
    looped = _equal_power_loop_xfade(raw, n_loop)
    # Soft stone courtyard reflection (very short 0.35s stone-wall slap)
    ir_stone = np.zeros(int(0.35 * SR), dtype=np.float64)
    ir_stone[0] = 0.85
    for td, a in ((0.018, 0.22), (0.041, -0.15), (0.072, 0.10), (0.115, -0.07)):
        ir_stone[int(td * SR)] += a
    out = _circular_convolve(looped, ir_stone)
    return _fft_bandpass(out, 65.0, 5400.0, order=2.0)


# =============================================================================
# 3. DANUBE WIND (~8.0s seamless loop for Bastion & Turul Rampart)
# =============================================================================
def synth_danube_wind() -> np.ndarray:
    """
    Soft airy summer Castle Hill breeze sweeping over the Bastion & Danube rampart.
    """
    dur = 8.0
    n_loop = int(round(dur * SR))
    n_xfade = int(round(1.5 * SR))
    n_tot = n_loop + n_xfade
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(303)

    # Periodic gust envelopes (integer cycles over 8.0s)
    gust_a = 0.55 + 0.45 * np.sin(2.0 * math.pi * (1.0 / dur) * t + 0.3)
    gust_b = 0.55 + 0.45 * np.sin(2.0 * math.pi * (2.0 / dur) * t + 2.1)
    gust_c = 0.60 + 0.40 * np.cos(2.0 * math.pi * (3.0 / dur) * t + 0.9)

    low_draft = _fft_bandpass(_pink_noise(n_tot, rng), 65.0, 260.0, order=2.0) * (0.65 + 0.35 * gust_a)
    mid_breeze = _fft_bandpass(_pink_noise(n_tot, rng), 260.0, 760.0, order=2.2) * (0.45 + 0.55 * gust_b)
    parapet_air = _fft_bandpass(_pink_noise(n_tot, rng), 720.0, 1650.0, order=2.5) * (0.30 + 0.70 * gust_a * gust_c)
    leaf_shimmer = _fft_bandpass(_pink_noise(n_tot, rng), 1600.0, 3400.0, order=2.0) * (0.20 + 0.80 * gust_b * gust_c)

    raw = 0.56 * low_draft + 0.42 * mid_breeze + 0.20 * parapet_air + 0.08 * leaf_shimmer
    looped = _equal_power_loop_xfade(raw, n_loop)
    return _fft_bandpass(looped, 55.0, 3800.0, order=2.0)


# =============================================================================
# 4. KAZAMATA DRIP (~8.0s seamless loop for Budavari Kazamata)
# =============================================================================
def synth_kazamata_drip() -> np.ndarray:
    """
    Subterranean stone cave ambient resonance + echoing limestone tunnel water drops.
    """
    dur = 8.0
    n_loop = int(round(dur * SR))
    n_xfade = int(round(1.0 * SR))
    n_tot = n_loop + n_xfade
    rng = np.random.default_rng(405)

    # Subterranean cavern low air resonance (warm dark room tone)
    cave_raw = _fft_bandpass(_pink_noise(n_tot, rng), 45.0, 195.0, order=2.2)
    t_tot = np.arange(n_tot, dtype=np.float64) / SR
    cave_mod = 0.85 + 0.15 * np.sin(2.0 * math.pi * (1.0 / dur) * t_tot)
    cave_tone = _equal_power_loop_xfade(cave_raw * cave_mod, n_loop)

    # 5 distinct echoing subterranean water droplets at organic intervals
    drops_dry = np.zeros(n_loop, dtype=np.float64)
    drop_specs = [
        (0.65, 1180.0, 1.52, 0.011, 0.88),
        (2.15,  860.0, 1.44, 0.014, 0.65),
        (3.80, 1420.0, 1.58, 0.009, 0.78),
        (5.45, 1020.0, 1.48, 0.012, 0.60),
        (6.95, 1290.0, 1.50, 0.010, 0.92),
    ]
    for td, f0, frise, tau, amp in drop_specs:
        pos = int(round(td * SR))
        d_len = min(int(0.065 * SR), n_loop - pos)
        dt = np.arange(d_len, dtype=np.float64) / SR
        phase = 2.0 * math.pi * f0 * (dt + 0.5 * (frise - 1.0) * (dt * dt) / max(dt[-1], 1e-4))
        env = (1.0 - np.exp(-dt / 0.001)) * np.exp(-dt / tau)
        drops_dry[pos : pos + d_len] += amp * env * np.sin(phase)

    ir_cave = _make_cavern_ir(dur_sec=2.4, seed=404)
    drops_wet = _circular_convolve(drops_dry, ir_cave)

    mix = 0.24 * cave_tone + 0.40 * drops_dry + 0.85 * drops_wet
    return _fft_bandpass(mix, 42.0, 4800.0, order=2.0)


# =============================================================================
# 5. CHURCH BELL (~6.0s non-looping one-shot for Matthias Church Bell Tower)
# =============================================================================
def synth_church_bell() -> np.ndarray:
    """
    Deep, warm, realistic bronze Matthias Church cathedral bell strike in D3 (146.83 Hz),
    harmonically matched to the D-Dorian Gregorian chant!
    Uses authentic cast-bronze inharmonic partial ratios + subtle doublet shimmer beating
    + clapper impact + soft stone belfry reflection.
    """
    dur = 6.0
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(505)

    f_prime = 146.832  # D3 (harmonious with D-Dorian church chant!)
    # (ratio, amp, decay_tau_s, doublet_beat_hz)
    partials = [
        (0.500, 0.48, 3.20, 0.35),  # Hum (D2 = 73.4 Hz)
        (1.000, 0.62, 2.45, 0.52),  # Prime (D3 = 146.8 Hz)
        (1.183, 0.44, 1.90, 0.78),  # Minor third / Tierce (classic bronze church bell character!)
        (1.506, 0.28, 1.40, 0.95),  # Fifth / Quint
        (2.000, 0.52, 1.20, 1.15),  # Nominal (D4 = 293.7 Hz - defines perceived strike pitch)
        (2.514, 0.20, 0.75, 1.40),  # Deciem
        (3.011, 0.16, 0.52, 1.65),  # Superquint
        (4.070, 0.10, 0.28, 2.10),  # Double octave bright metallic shimmer
        (5.220, 0.05, 0.15, 2.50),  # Upper bronze ring
    ]

    bell = np.zeros(n, dtype=np.float64)
    atk_env = 1.0 - np.exp(-t / 0.004)
    for ratio, amp, tau, beat_hz in partials:
        f = f_prime * ratio
        env = atk_env * np.exp(-t / tau)
        # Cast bronze doublet beating (two very close eigenmodes per partial)
        bell += amp * env * (
            0.62 * np.sin(2.0 * math.pi * f * t)
            + 0.38 * np.sin(2.0 * math.pi * (f + beat_hz) * t + 0.7)
        )

    # Realistic iron clapper strike thud (first 40 ms)
    clapper_noise = _fft_bandpass(rng.standard_normal(n), 180.0, 1400.0, order=2.0)
    clapper = 0.36 * clapper_noise * np.exp(-t / 0.012) * (1.0 - np.exp(-t / 0.0015))
    dry = bell + clapper

    # Soft stone bell-tower & open-courtyard reflection
    ir_tower = np.zeros(int(1.6 * SR), dtype=np.float64)
    t_ir = np.arange(len(ir_tower), dtype=np.float64) / SR
    ir_tower[0] = 0.82
    for td, a in ((0.032, 0.24), (0.071, -0.18), (0.118, 0.14), (0.175, -0.10)):
        ir_tower[int(td * SR)] += a
    tail_raw = _fft_bandpass(rng.standard_normal(len(ir_tower)), 90.0, 1800.0, order=2.0)
    ir_tower += 0.14 * (1.0 - np.exp(-t_ir / 0.04)) * np.exp(-t_ir / 0.50) * tail_raw
    ir_tower /= np.sqrt(np.sum(ir_tower * ir_tower) + 1e-12)

    wet = _linear_convolve(dry, ir_tower, n)
    mix = 0.65 * dry + 0.45 * wet

    # Smooth fade-out over the last 0.60s down to exact zero (zero end click!)
    fade_n = int(0.60 * SR)
    mix[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n)))
    mix[:32] *= np.linspace(0.0, 1.0, 32)
    return _fft_bandpass(mix, 45.0, 4800.0, order=2.0)


def write_soundalias_csv():
    """Writes exact 24-column pure 7-bit ASCII CoD2 1.3 soundaliases/mp_budavar.csv."""
    os.makedirs(os.path.dirname(ALIAS_CSV), exist_ok=True)
    # Exact 24 columns matching COD2_SOUNDALIAS_HEADER:
    # 0:name, 1:sequence, 2:file, 3:vol_min, 4:vol_max, 5:vol_mod, 6:pitch_min, 7:pitch_max,
    # 8:dist_min, 9:dist_max, 10:channel, 11:type, 12:probability, 13:loop, 14:masterslave,
    # 15:loadspec, 16:subtitle, 17:compression, 18:secondaryaliasname, 19:volumefalloffcurve,
    # 20:startdelay, 21:speakermap, 22:reverb, 23:lfe percentage
    rows = [
        [
            "budavar_church_gregorian", "", "budavar/church_gregorian.wav",
            "0.26", "0.30", "emitter", "1.0", "1.0",
            "150", "520", "auto", "loaded", "", "looping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "budavar_fountain_water", "", "budavar/fountain_water.wav",
            "0.30", "0.34", "element", "1.0", "1.0",
            "100", "440", "auto", "loaded", "", "looping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "budavar_danube_wind", "", "budavar/danube_wind.wav",
            "0.22", "0.28", "element", "1.0", "1.0",
            "220", "760", "auto", "loaded", "", "looping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "budavar_kazamata_drip", "", "budavar/kazamata_drip.wav",
            "0.28", "0.35", "element", "1.0", "1.0",
            "140", "520", "auto", "loaded", "", "looping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "budavar_church_bell", "", "budavar/church_bell.wav",
            "0.38", "0.44", "element", "0.99", "1.01",
            "450", "2400", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
    ]

    lines = [COD2_SOUNDALIAS_HEADER]
    for r in rows:
        assert len(r) == 24, f"Expected 24 columns, got {len(r)} for {r[0]}"
        lines.append(",".join(r))
    content = "\n".join(lines) + "\n"
    # Verify pure 7-bit ASCII
    content.encode("ascii")
    with open(ALIAS_CSV, "w", encoding="ascii", newline="\n") as f:
        f.write(content)
    return len(rows)


def verify_all(wav_infos: list[dict]):
    """Strict self-verification of WAV RIFF/PCM headers, seamless loop deltas, total size & CSV schema."""
    total_bytes = 0
    for info in wav_infos:
        p = info["path"]
        fn = os.path.basename(p)
        assert fn == fn.lower() and fn.isascii(), f"Non-lowercase-ASCII WAV filename: {fn}"
        with wave.open(p, "rb") as wf:
            assert wf.getnchannels() == 1, f"{fn}: expected mono"
            assert wf.getsampwidth() == 2, f"{fn}: expected 16-bit PCM"
            assert wf.getframerate() == SR, f"{fn}: expected {SR} Hz"
            assert wf.getcomptype() == "NONE", f"{fn}: expected uncompressed PCM"
        assert info["peak"] <= 0.925, f"{fn}: peak {info['peak']:.3f} > 0.92"
        assert 0.03 <= info["rms"] <= 0.45, f"{fn}: unusual RMS {info['rms']:.3f}"
        if "bell" not in fn:
            assert info["loop_delta"] < 0.08, f"{fn}: loop seam click delta too high: {info['loop_delta']:.4f}"
        total_bytes += info["bytes"]

    assert total_bytes <= 3 * 1024 * 1024, f"Total WAV size {total_bytes} exceeds 3.0 MB limit!"

    import io, zipfile
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for info in wav_infos:
            zf.write(info["path"], os.path.basename(info["path"]))
    zip_bytes = len(zbuf.getvalue())
    assert zip_bytes <= 2 * 1024 * 1024, f"Compressed WAV size {zip_bytes} exceeds 2.0 MB limit!"

    raw_csv = open(ALIAS_CSV, "rb").read()
    text_csv = raw_csv.decode("ascii")
    parsed = list(csv.reader(text_csv.splitlines()))
    assert parsed[0] == COD2_SOUNDALIAS_HEADER.split(","), "Soundalias CSV header mismatch!"
    assert len(parsed[0]) == 24, f"Header column count != 24: {len(parsed[0])}"
    for row in parsed[1:]:
        assert len(row) == 24, f"Row {row[0]} column count != 24: {len(row)}"
        wav_ref = os.path.join(STAGING_DIR, "sound", row[2])
        assert os.path.isfile(wav_ref), f"Missing WAV referenced by CSV: {wav_ref}"
        assert row[15] == "all_mp", f"Expected loadspec=all_mp for {row[0]}"
        assert row[11] == "loaded", f"Expected type=loaded for {row[0]}"
        assert row[10] == "auto", f"Expected channel=auto for {row[0]}"

    print(
        f"[VERIFIED] 5 WAVs valid (16-bit mono {SR} Hz PCM, raw={total_bytes / (1024 * 1024):.2f} MB <= 3.00 MB, "
        f"zip={zip_bytes / (1024 * 1024):.2f} MB <= 2.00 MB) + {ALIAS_CSV} "
        f"(pure 7-bit ASCII, exact 24 columns, {len(parsed) - 1} aliases)"
    )


def main():
    os.makedirs(SOUND_DIR, exist_ok=True)
    jobs = [
        ("church_gregorian.wav", synth_church_gregorian, 0.86),
        ("fountain_water.wav",   synth_fountain_water,   0.82),
        ("danube_wind.wav",      synth_danube_wind,      0.80),
        ("kazamata_drip.wav",    synth_kazamata_drip,    0.84),
        ("church_bell.wav",      synth_church_bell,      0.88),
    ]
    wav_infos = []
    for fname, fn_synth, peak_t in jobs:
        sig = fn_synth()
        info = _normalize_and_write_wav(os.path.join(SOUND_DIR, fname), sig, target_peak=peak_t)
        wav_infos.append(info)
        print(
            f"[AUDIO OK] {fname:22s} dur={info['duration']:5.2f}s "
            f"size={info['bytes'] / 1024:6.1f} KB peak={info['peak']:.3f} "
            f"rms={info['rms']:.3f} loop_delta={info['loop_delta']:.5f}"
        )

    n_aliases = write_soundalias_csv()
    print(f"[CSV OK]   {ALIAS_CSV} ({n_aliases} CoD2 1.3 soundaliases)")
    verify_all(wav_infos)


if __name__ == "__main__":
    main()
