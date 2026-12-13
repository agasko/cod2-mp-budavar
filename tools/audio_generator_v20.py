#!/usr/bin/python3
"""
Call of Duty 2 (Patch 1.3) v2.0 + v2.1 Audio DSP & Soundalias Generator for mp_budavar
Synthesizes 17 original, copyright-free 16-bit signed PCM mono 22050 Hz WAV assets:
  v2.0 Ambient Set (5 WAVs):
   1. church_gregorian.wav    (~18s  seamless loop) - Dorian-mode monastic Gregorian organum choir + pipe organ + cathedral reverb
   2. fountain_water.wav      (~6.5s seamless loop) - Matyas kutja cascading fountain water + Minnaert droplets + stone basin rumble
   3. danube_wind.wav         (~8s   seamless loop) - Summer Castle Hill / Danube Bastion airy breeze
   4. kazamata_drip.wav       (~8s   seamless loop) - Subterranean limestone tunnel room tone + echoing cavern water drops
   5. church_bell.wav         (~6s   one-shot)      - Matthias Church bronze cathedral bell (inharmonic partials + tower reflection)

  v2.1 Easter Egg Set (12 WAVs):
   6. ee_st_stephen_chime.wav (~3.5s one-shot)      - Deep solemn bronze royal chime + warm harmonic shimmer
   7. ee_turul_eagle.wav      (~2.5s one-shot)      - Piercing golden eagle/falcon cry sweeping over the Danube with airy cliff echo
   8. ee_hunting_horn.wav     (~3.8s one-shot)      - Noble medieval brass hunting horn 3-note fanfare (D4-A4-D5) + courtyard reverb
   9. ee_lion_roar.wav        (~2.6s one-shot)      - Deep resonant stone-archway lion growl/roar with stone courtyard echo
  10. ee_trinity_chord.wav    (~3.8s one-shot)      - Serene angelic D-major Baroque vocal choir chord swell with soft reverb
  11. ee_arpad_blades.wav     (~2.0s one-shot)      - Crisp metallic medieval broadsword & kite-shield steel clang + ring
  12. ee_organ_toccata.wav    (~10s  one-shot)      - Majestic Neo-Gothic cathedral pipe-organ Bach-inspired D-minor/D-major toccata
  13. ee_phone_morse.wav      (~5.2s one-shot)      - Vintage 1943 rotary telephone dual-bell ring + pickup + Morse B-U-D-A-P-E-S-T
  14. ee_radio_waltz.wav      (~14s  seamless loop) - Nostalgic 1943 Budapest cafe gramophone 3/4 waltz (300-3400 Hz tube-radio)
  15. ee_ruszwurm_cup.wav     (~1.6s one-shot)      - Delicate porcelain teacup & silver spoon clink + subtle cafe bell chime
  16. ee_fountain_splash.wav  (~2.0s one-shot)      - Crisp refreshing spring-water splash into stone basin
  17. ee_budavar_carillon.wav (~6.5s one-shot)      - Celebratory 6-bell Matthias Church festive carillon peal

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


# =============================================================================
# SHARED v2.1 IMPULSE RESPONSES & HELPERS
# =============================================================================
def _make_courtyard_ir(dur_sec: float = 1.8, seed: int = 701, bright: float = 1.0) -> np.ndarray:
    """Open Castle Hill limestone courtyard impulse response (crisp stone walls + warm air decay)."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_sec * SR))
    t = np.arange(n, dtype=np.float64) / SR
    ir = np.zeros(n, dtype=np.float64)
    ir[0] = 0.80
    for td, amp in (
        (0.024, 0.28), (0.051, -0.22), (0.089, 0.19),
        (0.136, -0.15), (0.192, 0.12), (0.268, -0.09), (0.355, 0.06),
    ):
        idx = int(round(td * SR))
        if idx < n:
            ir[idx] += amp
    raw = rng.standard_normal(n)
    lo = _fft_bandpass(raw, 80.0, 1200.0, order=2.0) * np.exp(-t / 0.52)
    hi = _fft_bandpass(raw, 1100.0, 3600.0 * bright, order=2.0) * np.exp(-t / 0.28)
    tail = (1.0 - np.exp(-t / 0.028)) * (0.60 * lo + 0.32 * hi)
    fade_n = min(n // 4, int(0.18 * SR))
    tail[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n)))
    ir += 0.24 * tail
    ir /= np.sqrt(np.sum(ir * ir) + 1e-12)
    return ir


def _finish_oneshot(sig: np.ndarray, fade_in_ms: float = 4.0, fade_out_ms: float = 220.0) -> np.ndarray:
    """Applies smooth zero-click fade-in and cosine fade-out for one-shot WAV assets."""
    out = np.asarray(sig, dtype=np.float64).copy()
    n = len(out)
    fi = min(n // 8, max(16, int(round(fade_in_ms * 0.001 * SR))))
    fo = min(n // 3, max(32, int(round(fade_out_ms * 0.001 * SR))))
    out[:fi] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fi)))
    out[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    out[0] = 0.0
    out[-1] = 0.0
    return out


def _synth_bronze_bell_strike(
    n_len: int,
    f_prime: float,
    t_start: float,
    gain: float,
    decay_scale: float,
    rng: np.random.Generator,
    major_tierce: bool = False,
    mallet_soft: bool = False,
) -> np.ndarray:
    """Renders a realistic cast-bronze bell strike with inharmonic partials, doublet shimmer & clapper."""
    out = np.zeros(n_len, dtype=np.float64)
    i0 = int(round(t_start * SR))
    if i0 >= n_len:
        return out
    m = n_len - i0
    dt = np.arange(m, dtype=np.float64) / SR
    tierce_ratio = 1.258 if major_tierce else 1.186
    partials = [
        (0.500, 0.42, 2.50 * decay_scale, 0.34),
        (1.000, 0.65, 2.05 * decay_scale, 0.52),
        (tierce_ratio, 0.40, 1.55 * decay_scale, 0.74),
        (1.503, 0.30, 1.20 * decay_scale, 0.92),
        (2.000, 0.56, 1.05 * decay_scale, 1.18),
        (2.512, 0.18, 0.65 * decay_scale, 1.45),
        (3.008, 0.16, 0.46 * decay_scale, 1.72),
        (4.045, 0.09, 0.25 * decay_scale, 2.15),
    ]
    atk_tau = 0.009 if mallet_soft else 0.0035
    atk = 1.0 - np.exp(-dt / atk_tau)
    bell = np.zeros(m, dtype=np.float64)
    for ratio, amp, tau, beat_hz in partials:
        f = f_prime * ratio
        if f > SR * 0.44:
            continue
        env = atk * np.exp(-dt / max(tau, 0.05))
        bell += amp * env * (
            0.62 * np.sin(2.0 * math.pi * f * dt)
            + 0.38 * np.sin(2.0 * math.pi * (f + beat_hz) * dt + 0.65)
        )
    # Clapper / mallet strike transient
    raw_imp = rng.standard_normal(m)
    if mallet_soft:
        clapper = 0.20 * _fft_bandpass(raw_imp, 140.0, 950.0, order=2.0) * np.exp(-dt / 0.016)
    else:
        clapper = 0.32 * _fft_bandpass(raw_imp, 260.0, 2200.0, order=2.0) * np.exp(-dt / 0.010)
    clapper *= 1.0 - np.exp(-dt / 0.0012)
    out[i0:] = gain * (bell + clapper)
    return out


# =============================================================================
# 6. EE ST STEPHEN CHIME (~3.5s one-shot)
# =============================================================================
def synth_ee_st_stephen_chime() -> np.ndarray:
    """
    Deep solemn bronze royal chime + warm harmonic shimmer in D major (Crown of St. Stephen motif).
    """
    dur = 3.5
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2101)

    dry = np.zeros(n, dtype=np.float64)
    # Solemn foundational royal bronze chime (D3) + rising fifth/octave harmonic chimes (A3, D4, F#4)
    dry += _synth_bronze_bell_strike(n, 146.832, 0.03, 0.85, 1.05, rng, major_tierce=True, mallet_soft=True)
    dry += _synth_bronze_bell_strike(n, 220.000, 0.24, 0.56, 0.90, rng, major_tierce=True, mallet_soft=True)
    dry += _synth_bronze_bell_strike(n, 293.665, 0.46, 0.48, 0.85, rng, major_tierce=True, mallet_soft=True)
    dry += _synth_bronze_bell_strike(n, 369.994, 0.68, 0.34, 0.78, rng, major_tierce=True, mallet_soft=True)

    # Warm golden harmonic shimmer halo blooming softly behind the bronze chime
    shimmer = np.zeros(n, dtype=np.float64)
    shim_env = np.where(
        t > 0.12,
        (1.0 - np.exp(-np.maximum(t - 0.12, 0.0) / 0.38)) * np.exp(-np.maximum(t - 0.12, 0.0) / 1.45),
        0.0,
    )
    for f_hz, a_hz, beat in (
        (293.665, 0.22, 0.8), (440.000, 0.26, 1.1),
        (587.330, 0.24, 1.4), (739.989, 0.18, 1.9), (880.000, 0.12, 2.3),
    ):
        shimmer += a_hz * (
            0.55 * np.sin(2.0 * math.pi * f_hz * t)
            + 0.45 * np.sin(2.0 * math.pi * (f_hz + beat) * t + 1.1)
        )
    dry += 0.34 * shimmer * shim_env

    ir = _make_cathedral_ir(dur_sec=2.6, seed=2102)
    wet = _linear_convolve(dry, ir, n)
    mix = _fft_bandpass(0.58 * dry + 0.55 * wet, 55.0, 5200.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=4.0, fade_out_ms=420.0)


# =============================================================================
# 7. EE TURUL EAGLE (~2.5s one-shot)
# =============================================================================
def synth_ee_turul_eagle() -> np.ndarray:
    """
    Piercing golden eagle / steppe falcon cry sweeping over the Danube with airy cliff echo.
    """
    dur = 2.5
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2103)

    def _bird_call(t_start: float, call_dur: float, f_lo: float, f_peak: float, f_end: float, amp: float) -> np.ndarray:
        out = np.zeros(n, dtype=np.float64)
        i0 = int(round(t_start * SR))
        m = min(n - i0, int(round(call_dur * SR)))
        if m <= 10:
            return out
        u = np.linspace(0.0, 1.0, m, dtype=np.float64)
        dt = np.arange(m, dtype=np.float64) / SR
        # Soaring avian syrinx pitch contour: quick upward scoop to sharp crest, sweeping downward glide
        f0 = np.where(
            u < 0.18,
            f_lo + (f_peak - f_lo) * np.sin(0.5 * math.pi * (u / 0.18)),
            f_end + (f_peak - f_end) * np.exp(-2.1 * (u - 0.18) / 0.82),
        )
        # Authentic rapid falcon/eagle syrinx FM + AM vibrato-rasp (~36 Hz)
        trill = 1.0 + 0.022 * np.sin(2.0 * math.pi * 38.0 * dt) * (0.4 + 0.6 * u)
        f_inst = f0 * trill
        phase = np.cumsum(2.0 * math.pi * f_inst / SR)

        # Expressive avian envelope with subtle throaty rasp modulation
        env = (1.0 - np.exp(-dt / 0.028)) * np.power(np.clip(1.0 - u, 0.0, 1.0), 0.72)
        env *= 0.88 + 0.12 * np.sin(2.0 * math.pi * 34.0 * dt + 0.4)

        # Band-limited syrinx harmonics (piercing fundamental + focused 2nd/3rd overtones)
        sig = (
            1.00 * np.sin(phase)
            + 0.44 * np.sin(2.0 * phase + 0.3)
            + 0.18 * np.sin(3.0 * phase + 0.9)
            + 0.07 * np.sin(4.0 * phase + 1.4)
        )
        # Breathy beak/throat aerodynamic hiss locked to the cry
        breath = _fft_bandpass(rng.standard_normal(m), 1600.0, 4600.0, order=2.0)
        out[i0 : i0 + m] = amp * env * (sig + 0.14 * breath)
        return out

    # Primary soaring Turul cry + crisp high answering shriek
    cry = (
        _bird_call(0.05, 0.92, 2350.0, 3280.0, 1780.0, 0.95)
        + _bird_call(1.04, 0.50, 2550.0, 3120.0, 2050.0, 0.62)
    )
    # Sculpt avian vocal tract resonance (warmly focused, no harsh aliasing)
    cry = _fft_bandpass(cry, 1100.0, 6600.0, order=2.0)

    # Open Danube cliff multi-tap air-absorbed echoes
    echo = np.zeros(n, dtype=np.float64)
    for delay_s, g, lp_hz in ((0.26, 0.34, 4200.0), (0.55, 0.21, 3000.0), (0.88, 0.12, 2200.0)):
        d_smp = int(round(delay_s * SR))
        if d_smp < n:
            shifted = np.zeros(n, dtype=np.float64)
            shifted[d_smp:] = cry[: n - d_smp]
            echo += g * _fft_lowpass(shifted, lp_hz, order=2.0)

    # Subtle airy Castle cliff breeze swell beneath the cry
    breeze_env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) ** 0.8
    breeze = 0.09 * breeze_env * _fft_bandpass(_pink_noise(n, rng), 240.0, 1500.0, order=2.0)

    mix = _fft_bandpass(0.85 * cry + echo + breeze, 160.0, 6800.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=8.0, fade_out_ms=260.0)


# =============================================================================
# 8. EE HUNTING HORN (~3.8s one-shot)
# =============================================================================
def synth_ee_hunting_horn() -> np.ndarray:
    """
    Noble medieval brass hunting horn 3-note fanfare (D4 - A4 - D5) with warm brass overtones
    and open Castle courtyard reverb.
    """
    dur = 3.8
    n = int(round(dur * SR))
    rng = np.random.default_rng(2104)

    def _horn_note(t0: float, t1: float, f_hz: float, amp: float, vib_after: float = 0.28) -> np.ndarray:
        out = np.zeros(n, dtype=np.float64)
        i0 = int(round(t0 * SR))
        i1 = min(n, int(round(t1 * SR)))
        m = i1 - i0
        if m <= 20:
            return out
        dt = np.arange(m, dtype=np.float64) / SR
        ndur = m / SR
        # Brass lip-attack pressure envelope (crisp tongued onset, noble mid-note bloom, smooth release)
        atk = 1.0 - np.exp(-dt / 0.032)
        rel = np.where(dt > ndur - 0.11, np.clip((ndur - dt) / 0.11, 0.0, 1.0), 1.0)
        bloom = 0.86 + 0.14 * np.sin(math.pi * np.clip(dt / max(ndur, 1e-3), 0.0, 1.0))
        press = atk * rel * bloom

        # Natural brass lip pitch scoop at attack (-22 cents -> 0) + warm delayed vibrato
        scoop = 1.0 - 0.0125 * np.exp(-dt / 0.028)
        vib_env = np.clip((dt - vib_after) / 0.25, 0.0, 1.0)
        vib = 1.0 + 0.0042 * vib_env * np.sin(2.0 * math.pi * 4.8 * dt)
        f_inst = f_hz * scoop * vib
        phase = np.cumsum(2.0 * math.pi * f_inst / SR)

        # Warm Waldhorn harmonic spectrum (brighter harmonics scale with blowing pressure^1.7)
        # Shaped by conical brass bell resonance around 650-1900 Hz
        sig = np.zeros(m, dtype=np.float64)
        bright = np.power(np.clip(press, 0.0, 1.0), 1.65)
        for k in range(1, 13):
            fk = k * f_hz
            if fk > SR * 0.43:
                break
            bell_formant = 0.35 + 1.15 / (1.0 + ((fk - 920.0) / 680.0) ** 2)
            base_w = (1.0 / (k ** 1.18)) * math.exp(-((fk / 3600.0) ** 2)) * bell_formant
            dyn = press if k <= 2 else (0.28 * press + 0.72 * bright)
            sig += base_w * dyn * np.sin(k * phase + 0.22 * k)

        # Subtle brass tonguing chiff burst at onset
        chiff = 0.07 * _fft_bandpass(rng.standard_normal(m), 500.0, 2200.0, order=2.0) * np.exp(-dt / 0.022)
        out[i0:i1] = amp * (sig + chiff)
        return out

    # Noble 3-note Royal Hunting Fanfare: D4 (293.66) -> A4 (440.00) -> D5 (587.33)
    dry = (
        _horn_note(0.05, 0.62, 293.665, 0.85, vib_after=0.35)
        + _horn_note(0.65, 1.24, 440.000, 0.92, vib_after=0.35)
        + _horn_note(1.27, 2.78, 587.330, 1.00, vib_after=0.32)
    )
    # Soft analog brass warmth
    dry = np.tanh(1.15 * dry)
    ir = _make_courtyard_ir(dur_sec=1.9, seed=2105, bright=0.95)
    wet = _linear_convolve(dry, ir, n)
    mix = _fft_bandpass(0.60 * dry + 0.56 * wet, 90.0, 4800.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=5.0, fade_out_ms=340.0)


# =============================================================================
# 9. EE LION ROAR (~2.6s one-shot)
# =============================================================================
def synth_ee_lion_roar() -> np.ndarray:
    """
    Deep resonant stone-archway lion growl/roar with cavernous stone courtyard echo.
    """
    dur = 2.6
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2106)

    # Roar intensity contour: sudden chest swell (0.08..0.42s), powerful climax (0.42..1.05s),
    # subsiding into a deep rumbling growl (1.05..1.85s)
    u = np.clip((t - 0.04) / 1.82, 0.0, 1.0)
    roar_env = np.where(
        (t >= 0.04) & (t <= 1.88),
        (1.0 - np.exp(-np.maximum(t - 0.04, 0.0) / 0.14)) * np.power(np.clip(1.0 - u, 0.0, 1.0), 1.35),
        0.0,
    )
    # Secondary chest-heave pulse around 0.95s
    roar_env += 0.34 * np.exp(-((t - 0.96) / 0.24) ** 2)
    roar_env = np.clip(roar_env, 0.0, 1.2)

    # Deep feline fundamental sweeping 118 Hz -> 168 Hz -> 72 Hz growl
    f0 = 72.0 + 96.0 * np.exp(-((t - 0.44) / 0.42) ** 2) + 26.0 * np.exp(-((t - 1.02) / 0.30) ** 2)
    # Organic vocal-fold turbulence (subharmonic gravelly rattle 24-38 Hz)
    rasp_noise = _fft_bandpass(rng.standard_normal(n), 14.0, 44.0, order=2.0)
    rasp_noise /= np.std(rasp_noise) + 1e-9
    f_inst = f0 * (1.0 + 0.085 * rasp_noise)
    phase = np.cumsum(2.0 * math.pi * f_inst / SR)

    # Subharmonic chest growl + rich formant-sculpted glottal roar
    glottal = np.zeros(n, dtype=np.float64)
    f1 = 290.0 + 130.0 * roar_env
    f2 = 680.0 + 240.0 * roar_env
    f3 = 1420.0 + 280.0 * roar_env
    for k in range(1, 18):
        fk = k * f_inst
        g1 = 1.15 / (1.0 + ((fk - f1) / 135.0) ** 2)
        g2 = 0.78 / (1.0 + ((fk - f2) / 210.0) ** 2)
        g3 = 0.28 / (1.0 + ((fk - f3) / 340.0) ** 2)
        w = (1.0 / (k ** 1.08)) * np.exp(-((fk / 2400.0) ** 2)) * (0.14 + g1 + g2 + g3)
        glottal += w * np.sin(k * phase + 0.35 * k)

    # Sub-octave chest resonance + gravelly amplitude modulation
    chest_sub = 0.42 * np.sin(0.5 * phase) * np.exp(-((t - 0.55) / 0.58) ** 2)
    gravel_mod = 0.74 + 0.26 * np.tanh(1.4 * rasp_noise)
    voiced = (glottal + chest_sub) * gravel_mod

    # Ferocious breathy throat turbulence locked to glottal pulses
    breath_raw = _pink_noise(n, rng)
    throat_noise = (
        0.55 * _fft_bandpass(breath_raw, 180.0, 880.0, order=2.0)
        + 0.35 * _fft_bandpass(breath_raw, 850.0, 2200.0, order=2.0)
    ) * (0.62 + 0.38 * np.sin(phase))

    dry = roar_env * np.tanh(1.25 * (0.72 * voiced + 0.52 * throat_noise))

    # Stone archway / Lion Gate vaulted courtyard echo
    ir_arch = _make_courtyard_ir(dur_sec=1.6, seed=2107, bright=0.72)
    wet = _linear_convolve(dry, ir_arch, n)
    mix = _fft_bandpass(0.56 * dry + 0.62 * wet, 45.0, 3200.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=10.0, fade_out_ms=340.0)


# =============================================================================
# 10. EE TRINITY CHORD (~3.8s one-shot)
# =============================================================================
def synth_ee_trinity_chord() -> np.ndarray:
    """
    Serene angelic D-major Baroque vocal choir chord swell with soft reverb.
    """
    dur = 3.8
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2108)

    # Smooth angelic swell envelope (0.05s rise -> lush crest at 1.45s -> peaceful exhale by 2.85s)
    env_main = np.where(
        (t >= 0.04) & (t <= 2.95),
        np.sin(math.pi * np.clip((t - 0.04) / 2.91, 0.0, 1.0)) ** 1.35,
        0.0,
    )
    # Radiant soprano high D5 blooms slightly later at the chord crest
    env_halo = np.where(
        (t >= 0.45) & (t <= 2.95),
        np.sin(math.pi * np.clip((t - 0.45) / 2.50, 0.0, 1.0)) ** 1.6,
        0.0,
    )

    # Smooth morphing vowel formants: warm 'u' -> luminous 'a' -> serene 'o'
    morph = np.sin(math.pi * np.clip((t - 0.04) / 2.91, 0.0, 1.0))
    f1_base = 380.0 + 250.0 * morph
    f2_base = 780.0 + 420.0 * morph
    f3_base = 2580.0 + 180.0 * morph

    def _angel_voice(f_hz: float, det_cents: float, vib_hz: float, f_shift: float, env: np.ndarray, gain: float, p0: float) -> np.ndarray:
        vib_env = np.clip((t - 0.35) / 0.55, 0.0, 1.0)
        f_inst = f_hz * (2.0 ** (det_cents / 1200.0)) * (1.0 + 0.0048 * vib_env * np.sin(2.0 * math.pi * vib_hz * t + p0))
        phase = np.cumsum(2.0 * math.pi * f_inst / SR) + p0
        vf1, vf2, vf3 = f1_base * f_shift, f2_base * f_shift, f3_base * f_shift
        out = np.zeros(n, dtype=np.float64)
        for k in range(1, 18):
            fk = k * f_inst
            if k * f_hz > 5200.0:
                break
            glot = (1.0 / (k ** 1.35)) * np.exp(-((fk / 3200.0) ** 2))
            g1 = 1.00 / (1.0 + ((fk - vf1) / 85.0) ** 2)
            g2 = 0.55 / (1.0 + ((fk - vf2) / 130.0) ** 2)
            g3 = 0.22 / (1.0 + ((fk - vf3) / 190.0) ** 2)
            out += glot * (0.14 + g1 + g2 + g3) * np.sin(k * phase)
        return out * env * gain

    # SATB Baroque D-Major choir (doubled chorus voices for lush angelic shimmer)
    choir = np.zeros(n, dtype=np.float64)
    voices = [
        (146.832, -4.0, 4.5, 0.88, env_main, 0.24, 0.1),  # Bass D3
        (220.000, +5.0, 4.8, 0.94, env_main, 0.22, 1.3),  # Tenor A3
        (293.665, -5.5, 5.0, 1.00, env_main, 0.25, 2.4),  # Alto D4 a
        (293.665, +5.8, 5.2, 1.03, env_main, 0.23, 3.8),  # Alto D4 b
        (369.994, -4.8, 5.3, 1.08, env_main, 0.26, 0.7),  # Soprano II F#4 a
        (369.994, +6.2, 5.1, 1.12, env_main, 0.24, 4.9),  # Soprano II F#4 b
        (440.000, -5.2, 5.4, 1.15, env_main, 0.23, 1.9),  # Soprano I A4
        (587.330, +4.5, 5.5, 1.20, env_halo, 0.20, 3.1),  # Angelic Soprano D5 halo
    ]
    for args in voices:
        choir += _angel_voice(*args)

    # Silky Baroque choir air breath
    breath = _fft_bandpass(_pink_noise(n, rng), 900.0, 2900.0, order=2.0)
    dry = choir + 0.028 * breath * env_main

    ir = _make_cathedral_ir(dur_sec=2.6, seed=2109)
    wet = _linear_convolve(dry, ir, n)
    mix = _fft_bandpass(0.42 * dry + 0.74 * wet, 65.0, 4800.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=14.0, fade_out_ms=420.0)


# =============================================================================
# 11. EE ARPAD BLADES (~2.0s one-shot)
# =============================================================================
def synth_ee_arpad_blades() -> np.ndarray:
    """
    Crisp metallic medieval broadsword & kite-shield steel clang + resonant ring.
    """
    dur = 2.0
    n = int(round(dur * SR))
    rng = np.random.default_rng(2110)

    def _steel_impact(t_start: float, modes: list[tuple[float, float, float]], gain: float, transient_lo: float, transient_hi: float) -> np.ndarray:
        out = np.zeros(n, dtype=np.float64)
        i0 = int(round(t_start * SR))
        m = n - i0
        if m <= 16:
            return out
        dt = np.arange(m, dtype=np.float64) / SR
        atk = 1.0 - np.exp(-dt / 0.0009)
        sig = np.zeros(m, dtype=np.float64)
        for f_hz, amp, tau in modes:
            if f_hz >= SR * 0.46:
                continue
            # Slight doublet metallic beating on forged steel modes
            beat = 1.8 + 0.0028 * f_hz
            ph0 = float(rng.uniform(0.0, 2.0 * math.pi))
            sig += amp * atk * np.exp(-dt / tau) * (
                0.60 * np.sin(2.0 * math.pi * f_hz * dt + ph0)
                + 0.40 * np.sin(2.0 * math.pi * (f_hz + beat) * dt + ph0 + 0.8)
            )
        # Sharp forged-steel edge contact spark transient
        imp = _fft_bandpass(rng.standard_normal(m), transient_lo, transient_hi, order=2.0)
        imp *= np.exp(-dt / 0.007) * (1.0 - np.exp(-dt / 0.0005))
        out[i0:] = gain * (sig + 0.72 * imp)
        return out

    # Primary medieval broadsword steel parry clang (bright inharmonic sword-blade modes)
    sword_modes = [
        (548.0, 0.24, 0.72), (842.0, 0.52, 0.92), (1186.0, 0.34, 0.68),
        (1494.0, 0.62, 0.85), (1922.0, 0.36, 0.54), (2388.0, 0.56, 0.74),
        (2945.0, 0.30, 0.42), (3512.0, 0.38, 0.38), (4260.0, 0.24, 0.26),
        (5180.0, 0.16, 0.18), (6240.0, 0.10, 0.12),
    ]
    # Secondary iron-rimmed kite-shield boss strike (0.14s later: lower hollow shield thump + iron rim)
    shield_modes = [
        (178.0, 0.48, 0.16), (296.0, 0.42, 0.22), (468.0, 0.36, 0.32),
        (715.0, 0.46, 0.46), (1048.0, 0.34, 0.38), (1680.0, 0.32, 0.34),
        (2620.0, 0.22, 0.24), (3740.0, 0.14, 0.16),
    ]

    dry = (
        _steel_impact(0.02, sword_modes, 0.95, 950.0, 7200.0)
        + _steel_impact(0.14, shield_modes, 0.74, 240.0, 3800.0)
    )

    # Brief sliding steel blade-scrape shimmer (0.20..0.44s)
    t = np.arange(n, dtype=np.float64) / SR
    scrape_env = np.where((t >= 0.20) & (t <= 0.46), np.sin(math.pi * np.clip((t - 0.20) / 0.26, 0.0, 1.0)), 0.0)
    scrape = _fft_bandpass(rng.standard_normal(n), 2400.0, 5600.0, order=3.0)
    dry += 0.14 * scrape * scrape_env

    ir = _make_courtyard_ir(dur_sec=1.1, seed=2111, bright=1.15)
    wet = _linear_convolve(dry, ir, n)
    mix = _fft_bandpass(0.72 * dry + 0.40 * wet, 95.0, 7800.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=2.0, fade_out_ms=240.0)


# =============================================================================
# 12. EE ORGAN TOCCATA (~10.0s one-shot)
# =============================================================================
def synth_ee_organ_toccata() -> np.ndarray:
    """
    Majestic 10-second Neo-Gothic cathedral pipe-organ Bach-inspired D-minor to D-major
    toccata & chorale cadence with lush Matthias Church gothic cathedral reverb.
    """
    dur = 10.0
    n = int(round(dur * SR))
    rng = np.random.default_rng(2112)

    PITCH = {
        "D2": 73.416, "E2": 82.407, "F2": 87.307, "G2": 97.999, "A2": 110.000, "Bb2": 116.541,
        "C3": 130.813, "C#3": 138.591, "D3": 146.832, "E3": 164.814, "F3": 174.614, "F#3": 184.997,
        "G3": 195.998, "A3": 220.000, "Bb3": 233.082, "C4": 261.626, "C#4": 277.183, "D4": 293.665,
        "E4": 329.628, "F4": 349.228, "F#4": 369.994, "G4": 391.995, "A4": 440.000, "Bb4": 466.164,
        "C5": 523.251, "C#5": 554.365, "D5": 587.330,
    }

    # Pre-build pipe-organ note renderer (Principal 8' + Octave 4' + Superoctave 2' + Subbass 16' / Reed)
    def _add_pipe_note(buf: np.ndarray, t0: float, t1: float, note: str, gain: float, rank: str = "great"):
        i0 = int(round(t0 * SR))
        i1 = min(n, int(round(t1 * SR)))
        m = i1 - i0
        if m <= 20:
            return
        dt = np.arange(m, dtype=np.float64) / SR
        ndur = m / SR
        f0 = PITCH[note]

        # Pneumatic windchest pipe speech onset & clean pallet release
        atk_s = 0.022 if rank != "pedal" else 0.048
        rel_s = min(0.085, ndur * 0.35)
        env = (1.0 - np.exp(-dt / atk_s))
        env *= np.where(dt > ndur - rel_s, np.clip((ndur - dt) / max(rel_s, 1e-4), 0.0, 1.0), 1.0)

        if rank == "pedal":
            # Deep 16' Subbass + 8' Principal pedal foundation
            harmonics = [(1, 1.00), (2, 0.62), (3, 0.24), (4, 0.16), (6, 0.07)]
            det = 0.0012
        elif rank == "pleno":
            # Full cathedral organ (8' Principal + 4' Octave + 2' Mixture + Trumpet Reed warmth)
            harmonics = [(1, 0.92), (2, 0.68), (3, 0.42), (4, 0.36), (5, 0.18), (6, 0.20), (8, 0.12)]
            det = 0.0022
        else:
            # Bright Baroque Great Principal 8' + 4' + gentle 2'
            harmonics = [(1, 1.00), (2, 0.60), (3, 0.30), (4, 0.24), (6, 0.11)]
            det = 0.0018

        sig = np.zeros(m, dtype=np.float64)
        ph_seed = float(rng.uniform(0.0, 2.0 * math.pi))
        for k, a_k in harmonics:
            fk = k * f0
            if fk > 5200.0:
                continue
            roll = math.exp(-((fk / 4400.0) ** 2))
            # Two slightly detuned pipes per rank (classic rich organ chorus)
            sig += a_k * roll * (
                0.58 * np.sin(2.0 * math.pi * fk * dt + ph_seed + 0.3 * k)
                + 0.42 * np.sin(2.0 * math.pi * fk * (1.0 + det) * dt + ph_seed * 1.3)
            )
        # Subtle Baroque pipe chiff at onset
        chiff = 0.045 * _fft_bandpass(rng.standard_normal(m), min(f0 * 2.0, 900.0), min(f0 * 6.0, 3200.0), order=2.0)
        chiff *= np.exp(-dt / 0.018)
        buf[i0:i1] += gain * env * (sig + chiff)

    dry = np.zeros(n, dtype=np.float64)

    # SECTION 1 (0.05..2.85s): Bach-inspired Baroque Toccata opening mordent & dramatic D-minor cascade
    toccata_melody = [
        (0.05, 0.20, "A4", 0.56, "pleno"),
        (0.20, 0.35, "G4", 0.54, "pleno"),
        (0.35, 1.18, "A4", 0.62, "pleno"),
        # Rapid Baroque downward flourish into D3
        (1.26, 1.44, "G4", 0.50, "great"),
        (1.44, 1.62, "F4", 0.50, "great"),
        (1.62, 1.80, "E4", 0.50, "great"),
        (1.80, 1.98, "D4", 0.52, "great"),
        (1.98, 2.22, "C#4", 0.54, "great"),
        (2.22, 2.86, "D4", 0.62, "pleno"),
    ]
    for t0, t1, note, g, rk in toccata_melody:
        _add_pipe_note(dry, t0, t1, note, g, rk)
    # Dramatic doubled lower octave on opening mordent & thunderous D2 pedal entrance
    _add_pipe_note(dry, 0.05, 0.20, "A3", 0.40, "great")
    _add_pipe_note(dry, 0.20, 0.35, "G3", 0.38, "great")
    _add_pipe_note(dry, 0.35, 1.18, "A3", 0.45, "great")
    _add_pipe_note(dry, 2.22, 3.65, "D2", 0.66, "pedal")
    _add_pipe_note(dry, 2.22, 3.65, "D3", 0.42, "great")

    # SECTION 2 (2.95..5.75s): Solemn Neo-Gothic Chorale Cadence (Dm -> Gm -> BbMaj -> A7sus4 -> A7)
    chorale_chords = [
        # (t0, t1, pedal_note, manual_notes, rank)
        (2.95, 3.68, "D2",  ["D3", "F3", "A3", "D4"],        "great"),
        (3.68, 4.38, "G2",  ["D3", "G3", "Bb3", "D4"],       "great"),
        (4.38, 5.02, "Bb2", ["D3", "F3", "Bb3", "D4"],       "great"),
        (5.02, 5.40, "A2",  ["E3", "A3", "D4", "E4"],        "pleno"),  # Baroque 4-3 suspension!
        (5.40, 5.90, "A2",  ["E3", "A3", "C#4", "E4", "G4"], "pleno"),  # Dominant A7 resolution pull
    ]
    for t0, t1, ped, notes, rk in chorale_chords:
        _add_pipe_note(dry, t0, t1, ped, 0.62, "pedal")
        for n_name in notes:
            _add_pipe_note(dry, t0, t1, n_name, 0.30, rk)

    # SECTION 3 (5.92..8.35s): Glorious Picardy-Third D-MAJOR Cathedral Pleno Finale!
    _add_pipe_note(dry, 5.92, 8.35, "D2",  0.76, "pedal")
    _add_pipe_note(dry, 5.92, 8.35, "A2",  0.46, "pedal")
    for n_name, g in (("D3", 0.36), ("A3", 0.34), ("D4", 0.38), ("F#4", 0.38), ("A4", 0.34), ("D5", 0.30)):
        _add_pipe_note(dry, 5.92, 8.35, n_name, g, "pleno")

    # Warm bellows windchest breath underneath
    t = np.arange(n, dtype=np.float64) / SR
    wind_env = np.where((t >= 0.04) & (t <= 8.45), 1.0, 0.0)
    dry += 0.018 * wind_env * _fft_bandpass(_pink_noise(n, rng), 180.0, 1400.0, order=2.0)

    # Gentle analog warmth before lush Matthias Church gothic cathedral reverb (tail blooms through 10.0s!)
    dry = np.tanh(0.95 * dry / (np.max(np.abs(dry)) + 1e-9))
    ir = _make_cathedral_ir(dur_sec=3.6, seed=2113)
    wet = _linear_convolve(dry, ir, n)
    mix = _fft_bandpass(0.44 * dry + 0.78 * wet, 45.0, 5400.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=6.0, fade_out_ms=650.0)


# =============================================================================
# 13. EE PHONE MORSE (~5.2s one-shot)
# =============================================================================
def synth_ee_phone_morse() -> np.ndarray:
    """
    Vintage 1943 rotary telephone dual-bell ring (1.2s) + bakelite receiver pickup click
    + warm crackly telephone-line Morse code spelling B-U-D-A-P-E-S-T at 780 Hz!
    """
    dur = 5.2
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2114)

    out = np.zeros(n, dtype=np.float64)

    # PART 1 (0.04..1.20s): Vintage 1943 European dual-gong brass telephone ring (~19 Hz hammer oscillation)
    bell_sig = np.zeros(n, dtype=np.float64)
    strike_times = np.arange(0.04, 1.18, 0.052)
    for idx_s, ts in enumerate(strike_times):
        i0 = int(round(ts * SR))
        m = min(n - i0, int(0.11 * SR))
        if m <= 8:
            continue
        dt = np.arange(m, dtype=np.float64) / SR
        # Alternate between Gong A and slightly higher Gong B
        if idx_s % 2 == 0:
            freqs = ((1460.0, 0.72, 0.036), (2880.0, 0.44, 0.024), (4240.0, 0.22, 0.014))
        else:
            freqs = ((1680.0, 0.74, 0.036), (3210.0, 0.42, 0.022), (4680.0, 0.20, 0.013))
        hit = np.zeros(m, dtype=np.float64)
        for f_hz, a, tau in freqs:
            hit += a * np.exp(-dt / tau) * np.sin(2.0 * math.pi * f_hz * dt)
        # Mechanical brass striker clink
        hit += 0.26 * _fft_bandpass(rng.standard_normal(m), 1800.0, 6200.0, order=2.0) * np.exp(-dt / 0.004)
        hit *= 1.0 - np.exp(-dt / 0.0006)
        bell_sig[i0 : i0 + m] += hit
    # Mild office room reflection on the phone ring
    bell_ir = np.zeros(int(0.32 * SR), dtype=np.float64)
    bell_ir[0] = 0.88
    for td, a in ((0.015, 0.24), (0.033, -0.16), (0.058, 0.11)):
        bell_ir[int(td * SR)] += a
    out += 0.78 * _linear_convolve(bell_sig, bell_ir, n)

    # PART 2 (1.28..1.45s): Vintage bakelite handset pickup clack + switchhook spring snap
    for tc, lo, hi, tau, amp in (
        (1.28, 160.0, 720.0, 0.014, 0.58),
        (1.33, 900.0, 3800.0, 0.006, 0.42),
        (1.40, 280.0, 1400.0, 0.009, 0.30),
    ):
        i0 = int(round(tc * SR))
        m = min(n - i0, int(0.08 * SR))
        dt = np.arange(m, dtype=np.float64) / SR
        click = _fft_bandpass(rng.standard_normal(m), lo, hi, order=2.0) * np.exp(-dt / tau)
        click *= 1.0 - np.exp(-dt / 0.0006)
        out[i0 : i0 + m] += amp * click

    # PART 3 (1.54..5.05s): Warm crackly 1943 telephone-line Morse code "BUDAPEST" at 780 Hz
    MORSE = {
        "B": "-...",
        "U": "..-",
        "D": "-..",
        "A": ".-",
        "P": ".--.",
        "E": ".",
        "S": "...",
        "T": "-",
    }
    word = "BUDAPEST"
    unit = 0.047  # 69 total units * 0.047s = 3.243s (1.56s .. 4.80s), crisp & readable!
    cursor = 1.56
    morse_env = np.zeros(n, dtype=np.float64)
    ramp_n = int(round(0.005 * SR))

    for idx_ch, ch in enumerate(word):
        code = MORSE[ch]
        for idx_sym, sym in enumerate(code):
            sym_dur = (3.0 if sym == "-" else 1.0) * unit
            i0 = int(round(cursor * SR))
            i1 = min(n, int(round((cursor + sym_dur) * SR)))
            m = i1 - i0
            if m > 2 * ramp_n:
                seg = np.ones(m, dtype=np.float64)
                seg[:ramp_n] = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, ramp_n)))
                seg[-ramp_n:] = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, ramp_n)))
                morse_env[i0:i1] = np.maximum(morse_env[i0:i1], seg)
            cursor += sym_dur
            if idx_sym < len(code) - 1:
                cursor += unit  # 1-unit intra-character space
        if idx_ch < len(word) - 1:
            cursor += 3.0 * unit  # 3-unit inter-character space

    # 780 Hz warm telegraph oscillator + tiny tube harmonic + slight analog pitch drift
    f_morse = 780.0 + 1.5 * np.sin(2.0 * math.pi * 0.45 * t)
    ph_m = np.cumsum(2.0 * math.pi * f_morse / SR)
    morse_tone = morse_env * (0.94 * np.sin(ph_m) + 0.08 * np.sin(2.0 * ph_m + 0.4))

    # Vintage 1943 carbon-microphone line hiss, light static crackle & subtle 100 Hz line hum
    line_gate = np.where((t >= 1.44) & (t <= 5.08), 1.0, 0.0)
    # Smooth line gate edges
    g_lo = int(round(1.44 * SR))
    g_hi = int(round(5.08 * SR))
    gr = int(0.04 * SR)
    line_gate[g_lo : g_lo + gr] *= np.linspace(0.0, 1.0, gr)
    line_gate[g_hi - gr : g_hi] *= np.linspace(1.0, 0.0, gr)

    line_hiss = 0.085 * _pink_noise(n, rng)
    # Sparse gentle telephone line pops/crackles
    crackles = np.zeros(n, dtype=np.float64)
    for _ in range(38):
        pos = int(rng.integers(g_lo, g_hi - 80))
        plen = int(rng.integers(12, 48))
        pdt = np.arange(plen, dtype=np.float64) / SR
        crackles[pos : pos + plen] += float(rng.uniform(0.08, 0.28)) * rng.standard_normal(plen) * np.exp(-pdt / 0.0012)
    hum = 0.025 * np.sin(2.0 * math.pi * 100.0 * t) + 0.015 * np.sin(2.0 * math.pi * 150.0 * t)

    phone_line = line_gate * (0.76 * morse_tone + line_hiss + crackles + hum)
    # Classic 300-3100 Hz vintage telephone handset bandpass + warm carbon-mic saturation
    phone_line = _fft_bandpass(np.tanh(1.15 * phone_line), 320.0, 3050.0, order=2.5)

    mix = _fft_bandpass(out + 0.92 * phone_line, 140.0, 6600.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=4.0, fade_out_ms=120.0)


# =============================================================================
# 14. EE RADIO WALTZ (~14.0s SEAMLESS LOOP)
# =============================================================================
def synth_ee_radio_waltz() -> np.ndarray:
    """
    Nostalgic 1943 Budapest cafe gramophone 3/4 waltz (~14.0s seamless loop):
    - Warm lyrical 8-measure 3/4 salon waltz in G Major / E minor on muted musette accordion,
      warm salon strings & mellow piano oom-pah-pah accompaniment
    - Subtle shellac vinyl crackle + warm 300-3400 Hz vintage tube-radio tone
    - Mathematically seamless zero-click loop via circular wrapping + equal-power noise xfade
    """
    dur = 14.0
    n_loop = int(round(dur * SR))
    n_xfade = int(round(1.0 * SR))
    n_tot = n_loop + n_xfade
    rng = np.random.default_rng(2115)

    # 8 measures of 3/4 = 24 beats across 14.000s => 1 beat = 14/24 = 0.583333s (102.86 BPM romantic cafe waltz)
    beat = dur / 24.0

    # Musical pitches (Hz)
    N = {
        "G2": 97.999, "A2": 110.000, "B2": 123.471, "C3": 130.813, "D3": 146.832,
        "D#3": 155.563, "E3": 164.814, "F#3": 184.997, "G3": 195.998, "A3": 220.000,
        "B3": 246.942, "C4": 261.626, "C#4": 277.183, "D4": 293.665, "D#4": 311.127,
        "E4": 329.628, "F#4": 369.994, "G4": 391.995, "A4": 440.000, "B4": 493.883,
        "C5": 523.251, "D5": 587.330, "E5": 659.255,
    }

    def _add_circular(buf: np.ndarray, start_s: float, seg: np.ndarray):
        """Adds segment into circular buffer modulo n_loop so tails wrap seamlessly."""
        i0 = int(round(start_s * SR)) % n_loop
        m = len(seg)
        end = i0 + m
        if end <= n_loop:
            buf[i0:end] += seg
        else:
            first = n_loop - i0
            buf[i0:] += seg[:first]
            rem = m - first
            buf[:rem] += seg[first : first + rem]

    def _piano_tone(f_hz: float, dur_s: float, amp: float) -> np.ndarray:
        m = int(round(dur_s * SR))
        dt = np.arange(m, dtype=np.float64) / SR
        atk = 1.0 - np.exp(-dt / 0.009)
        rel = np.where(dt > dur_s - 0.08, np.clip((dur_s - dt) / 0.08, 0.0, 1.0), 1.0)
        sig = np.zeros(m, dtype=np.float64)
        for k, w, tau in ((1, 1.00, 0.95), (2, 0.42, 0.62), (3, 0.18, 0.38), (4, 0.08, 0.22)):
            if k * f_hz < 3800.0:
                sig += w * np.exp(-dt / tau) * np.sin(2.0 * math.pi * (k * f_hz) * dt + 0.2 * k)
        return amp * atk * rel * sig

    def _accordion_violin_note(f_hz: float, dur_s: float, amp: float) -> np.ndarray:
        """Warm nostalgic Budapest cafe musette-accordion / muted violin lead voice."""
        m = int(round(dur_s * SR))
        dt = np.arange(m, dtype=np.float64) / SR
        atk = 1.0 - np.exp(-dt / 0.055)
        rel_len = min(0.11, dur_s * 0.30)
        rel = np.where(dt > dur_s - rel_len, np.clip((dur_s - dt) / max(rel_len, 1e-4), 0.0, 1.0), 1.0)
        # Expressive romantic salon vibrato blooming after 0.18s
        vib_e = np.clip((dt - 0.16) / 0.28, 0.0, 1.0)
        f_inst = f_hz * (1.0 + 0.0068 * vib_e * np.sin(2.0 * math.pi * 5.3 * dt))
        ph_a = np.cumsum(2.0 * math.pi * f_inst / SR)
        # Gentle Parisian/Budapest musette reed detune (+4.5 cents)
        ph_b = np.cumsum(2.0 * math.pi * (f_inst * 1.0026) / SR) + 0.7
        sig = np.zeros(m, dtype=np.float64)
        for k, w in ((1, 1.00), (2, 0.56), (3, 0.34), (4, 0.18), (5, 0.09), (6, 0.04)):
            if k * f_hz < 3800.0:
                sig += w * (0.58 * np.sin(k * ph_a) + 0.42 * np.sin(k * ph_b))
        return amp * atk * rel * sig

    music = np.zeros(n_loop, dtype=np.float64)

    # 8-measure nostalgic 3/4 waltz harmony (G -> Em -> Am -> D7 -> G -> B7 -> Em/Am -> D7 turnaround)
    bars = [
        ("G2",  ["G3", "B3", "D4"]),   # Bar 0: G major
        ("E3",  ["G3", "B3", "E4"]),   # Bar 1: E minor
        ("A2",  ["A3", "C4", "E4"]),   # Bar 2: A minor
        ("D3",  ["F#3", "A3", "C4"]),  # Bar 3: D7
        ("G2",  ["G3", "B3", "D4"]),   # Bar 4: G major
        ("B2",  ["F#3", "B3", "D#4"]), # Bar 5: B7 (bittersweet Hungarian/Viennese turn!)
        ("E3",  ["G3", "B3", "E4"]),   # Bar 6: E minor
        ("D3",  ["F#3", "A3", "C4"]),  # Bar 7: D7 -> seamlessly resolves to Bar 0 G major!
    ]

    for b_idx, (bass_note, chord_notes) in enumerate(bars):
        t_bar = b_idx * 3.0 * beat
        # Beat 1: warm upright bass + mellow piano root
        _add_circular(music, t_bar, _piano_tone(N[bass_note], 1.65 * beat, 0.42))
        _add_circular(music, t_bar, _piano_tone(N[bass_note] * 2.0, 1.35 * beat, 0.16))
        # Beats 2 & 3: gentle salon waltz "pah-pah" chords
        for sub_b, g_ch in ((1.0, 0.18), (2.0, 0.14)):
            for cn in chord_notes:
                _add_circular(music, t_bar + sub_b * beat, _piano_tone(N[cn], 0.92 * beat, g_ch))

    # Lyrical 1943 Danube cafe waltz melody (beat_start, dur_beats, note, gain)
    melody = [
        # Bar 0 (G): soaring romantic pickup-style theme
        (0.0, 1.5, "D4", 0.40), (1.5, 0.5, "G4", 0.38), (2.0, 1.0, "B4", 0.44),
        # Bar 1 (Em): warm sighing step
        (3.0, 2.0, "A4", 0.42), (5.0, 1.0, "G4", 0.38),
        # Bar 2 (Am): tender rising phrase
        (6.0, 1.5, "E4", 0.39), (7.5, 0.5, "A4", 0.38), (8.0, 1.0, "C5", 0.44),
        # Bar 3 (D7): gentle questioning cadence
        (9.0, 2.0, "B4", 0.41), (11.0, 1.0, "A4", 0.37),
        # Bar 4 (G): blooming second half
        (12.0, 1.5, "B4", 0.43), (13.5, 0.5, "C5", 0.42), (14.0, 1.0, "D5", 0.48),
        # Bar 5 (B7): bittersweet nostalgic Budapest melody crest
        (15.0, 2.0, "B4", 0.45), (17.0, 1.0, "A4", 0.40),
        # Bar 6 (Em): warm descent
        (18.0, 1.5, "G4", 0.42), (19.5, 0.5, "A4", 0.39), (20.0, 1.0, "B4", 0.41),
        # Bar 7 (D7): graceful turnaround back to D4 -> G major bar 0
        (21.0, 1.5, "A4", 0.40), (22.5, 0.5, "G4", 0.36), (23.0, 1.0, "F#4", 0.36),
    ]
    for b0, bd, note, g in melody:
        _add_circular(music, b0 * beat, _accordion_violin_note(N[note], (bd + 0.12) * beat, g))

    # Subtle warm salon string counter-pad (circularly wrapped)
    pad = [
        (0.0, 3.0, "B3", 0.14), (3.0, 3.0, "B3", 0.14), (6.0, 3.0, "C4", 0.14), (9.0, 3.0, "C4", 0.14),
        (12.0, 3.0, "D4", 0.15), (15.0, 3.0, "D#4", 0.16), (18.0, 3.0, "E4", 0.15), (21.0, 3.0, "C4", 0.14),
    ]
    for b0, bd, note, g in pad:
        _add_circular(music, b0 * beat, _accordion_violin_note(N[note], bd * beat, g))

    # Cozy 1943 cafe room reflection (circular convolution preserves 100% seamless loop!)
    ir_cafe = np.zeros(int(0.65 * SR), dtype=np.float64)
    t_ir = np.arange(len(ir_cafe), dtype=np.float64) / SR
    ir_cafe[0] = 0.85
    for td, a in ((0.016, 0.24), (0.037, -0.18), (0.064, 0.13), (0.102, -0.09)):
        ir_cafe[int(td * SR)] += a
    ir_cafe += 0.12 * _fft_bandpass(rng.standard_normal(len(ir_cafe)), 220.0, 2800.0, order=2.0) * np.exp(-t_ir / 0.18)
    ir_cafe /= np.sqrt(np.sum(ir_cafe * ir_cafe) + 1e-12)
    music_room = _circular_convolve(music, ir_cafe)

    # Vintage 78 RPM shellac vinyl crackle & warm tube-radio noise (seamless equal-power xfade!)
    vinyl_hiss = 0.038 * _fft_bandpass(_pink_noise(n_tot, rng), 450.0, 3400.0, order=2.0)
    crackle_raw = np.zeros(n_tot, dtype=np.float64)
    for _ in range(135):
        pos = int(rng.integers(0, n_tot - 60))
        plen = int(rng.integers(8, 36))
        pdt = np.arange(plen, dtype=np.float64) / SR
        crackle_raw[pos : pos + plen] += float(rng.uniform(0.04, 0.18)) * rng.standard_normal(plen) * np.exp(-pdt / 0.0009)
    vinyl = _equal_power_loop_xfade(vinyl_hiss + crackle_raw, n_loop)

    # Subtle gramophone speed-wow warmth + warm vacuum-tube saturation + 300-3400 Hz radio speaker curve
    combined = music_room / (np.max(np.abs(music_room)) + 1e-9) * 0.82 + vinyl
    tube = np.tanh(1.38 * combined)
    radio = _fft_bandpass(tube, 300.0, 3400.0, order=2.4)
    # Cozy wooden radio cabinet mid-presence resonance (~1100 Hz)
    radio = 0.78 * radio + 0.28 * _fft_bandpass(radio, 750.0, 1750.0, order=1.5)
    return radio


# =============================================================================
# 15. EE RUSZWURM CUP (~1.6s one-shot)
# =============================================================================
def synth_ee_ruszwurm_cup() -> np.ndarray:
    """
    Delicate Herend porcelain teacup & silver spoon clink + subtle vintage cafe bell chime.
    """
    dur = 1.6
    n = int(round(dur * SR))
    rng = np.random.default_rng(2116)

    def _clink(t_start: float, modes: list[tuple[float, float, float]], gain: float, imp_amp: float = 0.35) -> np.ndarray:
        out = np.zeros(n, dtype=np.float64)
        i0 = int(round(t_start * SR))
        m = n - i0
        if m <= 12:
            return out
        dt = np.arange(m, dtype=np.float64) / SR
        atk = 1.0 - np.exp(-dt / 0.0007)
        sig = np.zeros(m, dtype=np.float64)
        for f_hz, a, tau in modes:
            if f_hz < SR * 0.46:
                sig += a * atk * np.exp(-dt / tau) * np.sin(2.0 * math.pi * f_hz * dt + float(rng.uniform(0, 6.28)))
        imp = imp_amp * _fft_bandpass(rng.standard_normal(m), 1800.0, 7400.0, order=2.0) * np.exp(-dt / 0.0025)
        out[i0:] = gain * (sig + imp)
        return out

    dry = np.zeros(n, dtype=np.float64)
    # 1. Porcelain cup resting gently onto saucer (double micro-contact 0.03s & 0.058s)
    saucer_modes = [(1640.0, 0.38, 0.065), (2480.0, 0.56, 0.085), (3890.0, 0.42, 0.055), (5420.0, 0.26, 0.035)]
    dry += _clink(0.03, saucer_modes, 0.72, imp_amp=0.45)
    dry += _clink(0.062, saucer_modes, 0.38, imp_amp=0.25)

    # 2. Delicate silver teaspoon stirring clinks against porcelain teacup rim (0.26s & 0.45s)
    spoon_a = [(2860.0, 0.58, 0.14), (4140.0, 0.64, 0.17), (5620.0, 0.38, 0.11), (6840.0, 0.22, 0.07)]
    spoon_b = [(2940.0, 0.52, 0.15), (4260.0, 0.58, 0.19), (5790.0, 0.32, 0.12)]
    dry += _clink(0.26, spoon_a, 0.85, imp_amp=0.26)
    dry += _clink(0.45, spoon_b, 0.74, imp_amp=0.22)

    # 3. Subtle cozy brass pastry-shop counter bell chime (0.64s: sweet C6/G6 harmonic bell)
    dry += _synth_bronze_bell_strike(n, 1046.50, 0.64, 0.64, 0.34, rng, major_tierce=True, mallet_soft=True)

    # Cozy Ruszwurm wooden-cabinet pastry shop room reflection
    ir_shop = np.zeros(int(0.55 * SR), dtype=np.float64)
    t_ir = np.arange(len(ir_shop), dtype=np.float64) / SR
    ir_shop[0] = 0.86
    for td, a in ((0.012, 0.22), (0.029, -0.15), (0.052, 0.10), (0.088, -0.06)):
        ir_shop[int(td * SR)] += a
    ir_shop += 0.10 * _fft_bandpass(rng.standard_normal(len(ir_shop)), 400.0, 4800.0, order=2.0) * np.exp(-t_ir / 0.14)
    ir_shop /= np.sqrt(np.sum(ir_shop * ir_shop) + 1e-12)

    wet = _linear_convolve(dry, ir_shop, n)
    mix = _fft_bandpass(0.76 * dry + 0.36 * wet, 260.0, 7800.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=3.0, fade_out_ms=220.0)


# =============================================================================
# 16. EE FOUNTAIN SPLASH (~2.0s one-shot)
# =============================================================================
def synth_ee_fountain_splash() -> np.ndarray:
    """
    Crisp refreshing spring-water splash into Matthias Fountain's carved stone basin.
    """
    dur = 2.0
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2117)

    # Layer 1: Initial water-cavity plunge "plop" (0.025..0.18s)
    plunge_t = np.maximum(t - 0.025, 0.0)
    plunge_mask = (t >= 0.025) & (t < 0.24)
    f_plunge = 155.0 + 245.0 * (1.0 - np.exp(-plunge_t / 0.045))
    ph_p = np.cumsum(2.0 * math.pi * f_plunge / SR)
    plunge = np.where(
        plunge_mask,
        0.58 * (1.0 - np.exp(-plunge_t / 0.004)) * np.exp(-plunge_t / 0.042) * np.sin(ph_p),
        0.0,
    )

    # Layer 2: Crisp main splash crown burst (0.02..0.75s) + secondary settling wave (0.28..1.35s)
    w1 = _pink_noise(n, rng)
    w2 = _pink_noise(n, rng)
    burst_env = np.where(
        t >= 0.02,
        (1.0 - np.exp(-np.maximum(t - 0.02, 0.0) / 0.012)) * np.exp(-np.maximum(t - 0.02, 0.0) / 0.19),
        0.0,
    )
    slosh_env = np.where(
        t >= 0.14,
        (1.0 - np.exp(-np.maximum(t - 0.14, 0.0) / 0.09)) * np.exp(-np.maximum(t - 0.14, 0.0) / 0.42),
        0.0,
    )
    crown = _fft_bandpass(w1, 620.0, 5600.0, order=2.0) * burst_env * 0.92
    slosh = _fft_bandpass(w2, 160.0, 2200.0, order=2.0) * slosh_env * 0.56

    # Layer 3: 64 sparkling Minnaert rebounding water droplets scattering across the stone basin
    drops = np.zeros(n, dtype=np.float64)
    for k_d in range(64):
        # Denser right after splash, tapering out naturally to ~1.65s
        t_drop = 0.08 + float(rng.exponential(0.38))
        if t_drop > 1.68:
            t_drop = float(rng.uniform(0.18, 1.55))
        pos = int(round(t_drop * SR))
        d_len = min(int(rng.integers(220, 720)), n - pos)
        if d_len <= 20:
            continue
        dt = np.arange(d_len, dtype=np.float64) / SR
        f_start = float(rng.uniform(580.0, 2450.0))
        f_rise = float(rng.uniform(1.26, 1.62))
        tau = float(rng.uniform(0.004, 0.013))
        amp = float(rng.uniform(0.08, 0.30)) * math.exp(-t_drop / 0.95)
        phase = 2.0 * math.pi * f_start * (dt + 0.5 * (f_rise - 1.0) * (dt * dt) / max(dt[-1], 1e-4))
        env = (1.0 - np.exp(-dt / 0.001)) * np.exp(-dt / tau)
        drops[pos : pos + d_len] += amp * env * np.sin(phase)

    dry = plunge + crown + slosh + 0.72 * drops

    # Stone fountain basin courtyard reflection
    ir_basin = _make_courtyard_ir(dur_sec=0.85, seed=2118, bright=1.05)
    wet = _linear_convolve(dry, ir_basin, n)
    mix = _fft_bandpass(0.72 * dry + 0.40 * wet, 95.0, 6200.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=4.0, fade_out_ms=260.0)


# =============================================================================
# 17. EE BUDAVAR CARILLON (~6.5s one-shot)
# =============================================================================
def synth_ee_budavar_carillon() -> np.ndarray:
    """
    Celebratory 6-bell Matthias Church festive carillon peal in triumphant D Major
    heard across the entire Castle Hill!
    """
    dur = 6.5
    n = int(round(dur * SR))
    rng = np.random.default_rng(2119)

    # 6 festive D-major tuned Matthias Church carillon bells + Great Bourdon D3
    BELLS = {
        "D3":  146.832,  # Great Bourdon
        "D4":  293.665,  # Bell 6
        "F#4": 369.994,  # Bell 5
        "A4":  440.000,  # Bell 4
        "B4":  493.883,  # Bell 3
        "C#5": 554.365,  # Bell 2
        "D5":  587.330,  # Bell 1
    }

    # Festive joyful peal sequence across 0.04..3.85s culminating in a grand full-tower D-Major chord
    peal = [
        # Phrase 1: Westminster/Matthias celebratory opening
        (0.04, "D5",  0.62, 0.72),
        (0.34, "A4",  0.58, 0.76),
        (0.64, "B4",  0.60, 0.76),
        (0.94, "F#4", 0.62, 0.85),
        # Phrase 2: Joyful ascending peal
        (1.32, "F#4", 0.56, 0.74),
        (1.59, "A4",  0.58, 0.74),
        (1.86, "B4",  0.60, 0.74),
        (2.13, "C#5", 0.62, 0.74),
        (2.40, "D5",  0.70, 0.90),
        # Phrase 3: Cascading royal flourish
        (2.82, "D5",  0.60, 0.70),
        (3.05, "B4",  0.58, 0.72),
        (3.28, "A4",  0.60, 0.75),
        (3.51, "F#4", 0.62, 0.82),
        # Grand Finale: Full Matthias Church celebratory D-Major tower chord!
        (3.82, "D3",  0.96, 1.15),
        (3.84, "D4",  0.72, 1.05),
        (3.86, "F#4", 0.58, 0.98),
        (3.88, "A4",  0.62, 0.96),
        (3.90, "D5",  0.66, 0.94),
    ]

    dry = np.zeros(n, dtype=np.float64)
    for t_hit, b_name, g, dscale in peal:
        dry += _synth_bronze_bell_strike(
            n,
            BELLS[b_name],
            t_hit,
            g,
            dscale,
            rng,
            major_tierce=(b_name != "D3"),
            mallet_soft=False,
        )

    # Spacious stone belfry & Castle Hill hilltop air echo
    ir_hill = _make_courtyard_ir(dur_sec=2.2, seed=2120, bright=0.92)
    wet = _linear_convolve(dry, ir_hill, n)
    mix = _fft_bandpass(0.62 * dry + 0.52 * wet, 55.0, 5600.0, order=2.0)
    return _finish_oneshot(mix, fade_in_ms=4.0, fade_out_ms=520.0)


def write_soundalias_csv():
    """Writes exact 24-column pure 7-bit ASCII CoD2 1.3 soundaliases/mp_budavar.csv (17 aliases)."""
    os.makedirs(os.path.dirname(ALIAS_CSV), exist_ok=True)
    # Exact 24 columns matching COD2_SOUNDALIAS_HEADER:
    # 0:name, 1:sequence, 2:file, 3:vol_min, 4:vol_max, 5:vol_mod, 6:pitch_min, 7:pitch_max,
    # 8:dist_min, 9:dist_max, 10:channel, 11:type, 12:probability, 13:loop, 14:masterslave,
    # 15:loadspec, 16:subtitle, 17:compression, 18:secondaryaliasname, 19:volumefalloffcurve,
    # 20:startdelay, 21:speakermap, 22:reverb, 23:lfe percentage
    rows = [
        # --- v2.0 Ambient Set (5 aliases, unchanged) ---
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
        # --- v2.1 Easter Egg Set (12 aliases) ---
        [
            "ee_st_stephen_chime", "", "budavar/ee_st_stephen_chime.wav",
            "0.45", "0.52", "element", "0.99", "1.01",
            "180", "750", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_turul_eagle", "", "budavar/ee_turul_eagle.wav",
            "0.48", "0.55", "element", "0.97", "1.03",
            "220", "1100", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_hunting_horn", "", "budavar/ee_hunting_horn.wav",
            "0.45", "0.52", "element", "0.99", "1.01",
            "200", "900", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_lion_roar", "", "budavar/ee_lion_roar.wav",
            "0.45", "0.52", "element", "0.97", "1.03",
            "160", "700", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_trinity_chord", "", "budavar/ee_trinity_chord.wav",
            "0.40", "0.48", "element", "0.99", "1.01",
            "180", "750", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_arpad_blades", "", "budavar/ee_arpad_blades.wav",
            "0.42", "0.50", "element", "0.97", "1.03",
            "140", "550", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_organ_toccata", "", "budavar/ee_organ_toccata.wav",
            "0.52", "0.58", "element", "0.99", "1.01",
            "300", "1500", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_phone_morse", "", "budavar/ee_phone_morse.wav",
            "0.45", "0.52", "emitter", "0.99", "1.01",
            "120", "520", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_radio_waltz", "", "budavar/ee_radio_waltz.wav",
            "0.34", "0.40", "emitter", "1.0", "1.0",
            "120", "540", "auto", "loaded", "", "looping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_ruszwurm_cup", "", "budavar/ee_ruszwurm_cup.wav",
            "0.42", "0.50", "element", "0.97", "1.03",
            "100", "420", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_fountain_splash", "", "budavar/ee_fountain_splash.wav",
            "0.42", "0.50", "element", "0.96", "1.04",
            "120", "480", "auto", "loaded", "", "nonlooping", "",
            "all_mp", "", "", "", "", "", "", "", "",
        ],
        [
            "ee_budavar_carillon", "", "budavar/ee_budavar_carillon.wav",
            "0.56", "0.64", "element", "0.99", "1.01",
            "650", "3200", "auto", "loaded", "", "nonlooping", "",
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


LOOPING_WAVS = {
    "church_gregorian.wav",
    "fountain_water.wav",
    "danube_wind.wav",
    "kazamata_drip.wav",
    "ee_radio_waltz.wav",
}


def verify_all(wav_infos: list[dict]):
    """Strict self-verification of all 17 WAV RIFF/PCM headers, seamless loop deltas, ZIP size & CSV schema."""
    assert len(wav_infos) == 17, f"Expected 17 WAVs, got {len(wav_infos)}"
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
        if fn in LOOPING_WAVS:
            assert info["loop_delta"] < 0.08, f"{fn}: loop seam click delta too high: {info['loop_delta']:.4f}"
        else:
            assert info["loop_delta"] < 0.02, f"{fn}: one-shot end/start click delta too high: {info['loop_delta']:.4f}"
        total_bytes += info["bytes"]

    assert total_bytes <= 5.2 * 1024 * 1024, f"Total raw WAV size {total_bytes} exceeds 5.2 MB sanity limit!"

    import io, zipfile
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for info in wav_infos:
            zf.write(info["path"], os.path.basename(info["path"]))
    zip_bytes = len(zbuf.getvalue())
    assert zip_bytes <= 4.5 * 1024 * 1024, f"Compressed ZIP Deflate WAV size {zip_bytes} exceeds 4.5 MB limit!"

    raw_csv = open(ALIAS_CSV, "rb").read()
    text_csv = raw_csv.decode("ascii")
    parsed = list(csv.reader(text_csv.splitlines()))
    assert parsed[0] == COD2_SOUNDALIAS_HEADER.split(","), "Soundalias CSV header mismatch!"
    assert len(parsed[0]) == 24, f"Header column count != 24: {len(parsed[0])}"
    assert len(parsed) - 1 == 17, f"Expected 17 soundaliases, got {len(parsed) - 1}"
    seen_names = set()
    for row in parsed[1:]:
        assert len(row) == 24, f"Row {row[0]} column count != 24: {len(row)}"
        assert row[0].startswith(("budavar_", "ee_")), f"Non-namespaced alias (stock override risk): {row[0]}"
        assert row[0] not in seen_names, f"Duplicate alias name: {row[0]}"
        seen_names.add(row[0])
        assert row[2] == row[2].lower() and row[2].isascii(), f"Non-lowercase-ASCII CSV file path: {row[2]}"
        wav_ref = os.path.join(STAGING_DIR, "sound", row[2])
        assert os.path.isfile(wav_ref), f"Missing WAV referenced by CSV: {wav_ref}"
        assert row[15] == "all_mp", f"Expected loadspec=all_mp for {row[0]}"
        assert row[11] == "loaded", f"Expected type=loaded for {row[0]}"
        assert row[10] == "auto", f"Expected channel=auto for {row[0]}"
        expected_loop = "looping" if os.path.basename(row[2]) in LOOPING_WAVS else "nonlooping"
        assert row[13] == expected_loop, f"Expected loop={expected_loop} for {row[0]}, got {row[13]}"

    print(
        f"[VERIFIED] 17 WAVs valid (16-bit mono {SR} Hz PCM, raw={total_bytes / (1024 * 1024):.2f} MB, "
        f"zip={zip_bytes / (1024 * 1024):.2f} MB <= 4.50 MB) + {ALIAS_CSV} "
        f"(pure 7-bit ASCII, exact 24 columns, {len(parsed) - 1} aliases, 0 stock overrides)"
    )


def main():
    os.makedirs(SOUND_DIR, exist_ok=True)
    jobs = [
        # v2.0 Ambient Set (5 WAVs)
        ("church_gregorian.wav",    synth_church_gregorian,    0.86),
        ("fountain_water.wav",      synth_fountain_water,      0.82),
        ("danube_wind.wav",         synth_danube_wind,         0.80),
        ("kazamata_drip.wav",       synth_kazamata_drip,       0.84),
        ("church_bell.wav",         synth_church_bell,         0.88),
        # v2.1 Easter Egg Set (12 WAVs)
        ("ee_st_stephen_chime.wav", synth_ee_st_stephen_chime, 0.86),
        ("ee_turul_eagle.wav",      synth_ee_turul_eagle,      0.86),
        ("ee_hunting_horn.wav",     synth_ee_hunting_horn,     0.86),
        ("ee_lion_roar.wav",        synth_ee_lion_roar,        0.88),
        ("ee_trinity_chord.wav",    synth_ee_trinity_chord,    0.84),
        ("ee_arpad_blades.wav",     synth_ee_arpad_blades,     0.88),
        ("ee_organ_toccata.wav",    synth_ee_organ_toccata,    0.88),
        ("ee_phone_morse.wav",      synth_ee_phone_morse,      0.86),
        ("ee_radio_waltz.wav",      synth_ee_radio_waltz,      0.84),
        ("ee_ruszwurm_cup.wav",     synth_ee_ruszwurm_cup,     0.84),
        ("ee_fountain_splash.wav",  synth_ee_fountain_splash,  0.86),
        ("ee_budavar_carillon.wav", synth_ee_budavar_carillon, 0.88),
    ]
    wav_infos = []
    for fname, fn_synth, peak_t in jobs:
        sig = fn_synth()
        info = _normalize_and_write_wav(os.path.join(SOUND_DIR, fname), sig, target_peak=peak_t)
        wav_infos.append(info)
        loop_tag = "LOOP" if fname in LOOPING_WAVS else "SHOT"
        print(
            f"[AUDIO OK] {fname:26s} [{loop_tag}] dur={info['duration']:5.2f}s "
            f"size={info['bytes'] / 1024:6.1f} KB peak={info['peak']:.3f} "
            f"rms={info['rms']:.3f} loop_delta={info['loop_delta']:.5f}"
        )

    n_aliases = write_soundalias_csv()
    print(f"[CSV OK]   {ALIAS_CSV} ({n_aliases} CoD2 1.3 soundaliases)")
    verify_all(wav_infos)


if __name__ == "__main__":
    main()
