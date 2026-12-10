"""Procedural music shaped by the style bible (bpm + mood).  Free, licence-free, deterministic."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 44100

# mood -> (root Hz, scale semitones, kick steps, snare steps, hat step, bass steps->scale idx, lead?)
MOODS = {
    "funk":   dict(root=55.0, scale=[0, 3, 5, 7, 10, 12, 10, 7], kick=(0, 6, 10), snare=(4, 12), hat=2,
                   bass={0: 0, 3: 3, 6: 2, 8: 0, 10: 4, 12: 5, 14: 3}, pad=False),
    "tense":  dict(root=49.0, scale=[0, 1, 3, 6, 7, 6, 3, 1], kick=(0, 8), snare=(12,), hat=1,
                   bass={0: 0, 4: 1, 8: 0, 10: 2, 12: 1, 14: 0}, pad=True),
    "uplift": dict(root=65.4, scale=[0, 4, 7, 9, 12, 9, 7, 4], kick=(0, 4, 8, 12), snare=(4, 12), hat=2,
                   bass={0: 0, 2: 2, 4: 3, 8: 0, 10: 2, 12: 4, 14: 3}, pad=True),
    "lofi":   dict(root=58.3, scale=[0, 3, 7, 10, 12, 10, 7, 3], kick=(0, 7, 10), snare=(4, 12), hat=4,
                   bass={0: 0, 6: 2, 8: 3, 12: 1}, pad=True),
    "epic":   dict(root=43.7, scale=[0, 7, 12, 10, 7, 5, 3, 0], kick=(0, 3, 8, 11), snare=(8,), hat=4,
                   bass={0: 0, 4: 1, 8: 2, 12: 3}, pad=True),
}


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-t / max(decay, 1e-4))


def _kick() -> np.ndarray:
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.001, 0.09)


def _place(buf: np.ndarray, sound: np.ndarray, at: float, gain: float) -> None:
    i = int(at * SR)
    if i < 0 or i >= len(buf):
        return
    seg = sound[: len(buf) - i]
    buf[i:i + len(seg)] += seg * gain


def music_loop(bpm: float, mood: str, bars: int = 2, seed: int = 5) -> np.ndarray:
    m = MOODS.get(mood, MOODS["funk"])
    step = 60.0 / bpm / 4
    n_steps = 16 * bars
    buf = np.zeros(int(n_steps * step * SR) + SR)
    rng = np.random.default_rng(seed)
    kick = _kick()
    sn = int(0.2 * SR)
    t = np.arange(sn) / SR
    snare = rng.standard_normal(sn) * _env(sn, 0.001, 0.05) * 0.6 + np.sin(2 * np.pi * 190 * t) * _env(sn, 0.001, 0.06) * 0.5
    hat = np.diff(rng.standard_normal(int(0.06 * SR) + 1)) * _env(int(0.06 * SR), 0.0005, 0.015)
    for b in range(bars):
        for k in range(16):
            at = (b * 16 + k) * step
            if k in m["kick"]:
                _place(buf, kick, at, 0.9)
            if k in m["snare"]:
                _place(buf, snare, at, 0.55)
            if k % m["hat"] == 0:
                _place(buf, hat, at + (0.012 if k % 4 == 2 else 0.0), 0.3)
            if k in m["bass"]:
                f = m["root"] * 2 ** (m["scale"][m["bass"][k] % len(m["scale"])] / 12)
                nn = int(step * 1.6 * SR)
                tt = np.arange(nn) / SR
                _place(buf, np.tanh(2.2 * np.sin(2 * np.pi * f * tt)) * _env(nn, 0.004, 0.18), at, 0.5)
        if m["pad"]:                                           # one soft chord per bar
            dur = 16 * step
            nn = int(dur * SR)
            tt = np.arange(nn) / SR
            chord = sum(np.sin(2 * np.pi * m["root"] * 4 * 2 ** (s / 12) * tt) for s in (0, m["scale"][2], m["scale"][3]))
            swell = np.minimum(tt / 0.4, 1) * np.exp(-tt / (dur * 0.8))
            _place(buf, chord * swell, b * dur, 0.07)
    loop_len = int(n_steps * step * SR)
    out = buf[:loop_len].copy()
    tail = buf[loop_len:loop_len + loop_len]
    out[: len(tail)] += tail                                   # wrap tails: seamless loop
    return out / (np.max(np.abs(out)) + 1e-9) * 0.9


def write_wav(path: Path, data: np.ndarray) -> Path:
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def make_music(out: Path, total: float, bpm: float = 108, mood: str = "funk") -> Path:
    """A music track `total` seconds long (loop tiled, faded out at the end)."""
    loop = music_loop(float(bpm), mood)
    n = int((total + 0.5) * SR)
    music = np.tile(loop, int(np.ceil(n / len(loop))))[:n]
    fade = min(int(1.2 * SR), n // 2)
    end = int(total * SR)
    music[max(0, end - fade):end] *= np.linspace(1, 0, min(fade, end))
    music[end:] = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    return write_wav(out, music)
