"""Procedural sound: whooshes, hits, pops and a looping funk-style bed, synthesised with numpy.

No samples, no downloads, no licences.  `sound_events` turns a story into timed cues, `make_tracks`
renders them to WAVs that the renderer mixes (music ducked under the voice)."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 44100


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-t / max(decay, 1e-4))


def whoosh(dur: float = 0.38, seed: int = 1) -> np.ndarray:
    n = int(dur * SR)
    noise = np.random.default_rng(seed).standard_normal(n)
    out = np.zeros(n)
    lp = 0.0
    for i in range(n):  # low-pass whose cutoff sweeps up then down
        k = i / n
        a = 0.02 + 0.5 * np.sin(np.pi * k) ** 1.5
        lp += a * (noise[i] - lp)
        out[i] = lp
    out *= np.sin(np.pi * np.linspace(0, 1, n)) ** 1.2
    return out / (np.max(np.abs(out)) + 1e-9) * 0.8


def thump(dur: float = 0.35) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    freq = 40 + 110 * np.exp(-t * 22)           # pitch drop
    tone = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 9)
    click = np.random.default_rng(2).standard_normal(n) * np.exp(-t * 180) * 0.35
    return np.tanh((tone + click) * 1.6) * 0.9


def pop(dur: float = 0.18) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (500 + 900 * np.exp(-t * 30)) * t) * np.exp(-t * 28) * 0.8


def ding(dur: float = 0.7) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 7) * 0.45


SFX = {"whoosh": whoosh, "thump": thump, "hit": thump, "pop": pop, "ding": ding}


def _place(buf: np.ndarray, sound: np.ndarray, at: float, gain: float) -> None:
    i = int(at * SR)
    if i >= len(buf) or i < 0:
        return
    seg = sound[: len(buf) - i]
    buf[i:i + len(seg)] += seg * gain


def _write_wav(path: Path, data: np.ndarray) -> Path:
    data = np.clip(data, -1, 1)
    pcm = (data * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def music_loop(bpm: float = 108, bars: int = 2) -> np.ndarray:
    """A tight funk groove: kick, snare, shuffled hats and a pentatonic bass line."""
    step = 60.0 / bpm / 4                                  # 16th note
    n_steps = 16 * bars
    buf = np.zeros(int(n_steps * step * SR) + SR // 2)
    rng = np.random.default_rng(5)
    kick = thump(0.28)
    snare_noise = rng.standard_normal(int(0.2 * SR)) * _env(int(0.2 * SR), 0.001, 0.05)
    t = np.arange(int(0.2 * SR)) / SR
    snare = snare_noise * 0.6 + np.sin(2 * np.pi * 190 * t) * _env(len(t), 0.001, 0.06) * 0.5
    hat = np.diff(rng.standard_normal(int(0.06 * SR) + 1)) * _env(int(0.06 * SR), 0.0005, 0.015)
    root = 55.0  # A1
    scale = [0, 3, 5, 7, 10, 12, 10, 7]
    bass_pat = {0: 0, 3: 3, 6: 2, 8: 0, 10: 4, 12: 5, 14: 3}   # step -> scale index
    for b in range(bars):
        for k in range(16):
            at = (b * 16 + k) * step
            if k in (0, 6, 10):
                _place(buf, kick, at, 0.9)
            if k in (4, 12):
                _place(buf, snare, at, 0.55)
            if k % 2 == 0:
                _place(buf, hat, at + (0.012 if k % 4 == 2 else 0), 0.35)
            if k in bass_pat:
                f = root * 2 ** (scale[bass_pat[k]] / 12)
                nn = int(step * 1.6 * SR)
                tt = np.arange(nn) / SR
                note = np.tanh(2.2 * np.sin(2 * np.pi * f * tt)) * _env(nn, 0.004, 0.18)
                _place(buf, note, at, 0.55)
    loop_len = int(n_steps * step * SR)
    out = buf[:loop_len].copy()
    out[: len(buf) - loop_len] += buf[loop_len:][: loop_len]   # wrap tails for a seamless loop
    return out / (np.max(np.abs(out)) + 1e-9) * 0.9


def sound_events(story: dict, durations: list[float] | None = None) -> list[tuple[float, str, float]]:
    """Timed sound cues derived from the story: transitions, impacts and big pose changes."""
    durs = durations or [float(s.get("duration", 3.0)) for s in story["scenes"]]
    events, t0 = [], 0.0
    for idx, (scene, dur) in enumerate(zip(story["scenes"], durs)):
        tr = scene.get("transition", "cut")
        if idx > 0:
            events.append((max(0.0, t0 - 0.04), {"whip": "whoosh", "zoom": "whoosh", "flash": "hit", "iris": "pop"}.get(tr, "pop"), 0.55))
        if scene.get("camera", {}).get("shake", 0) > 0:
            events.append((t0 + 0.02, "thump", 0.8))
        for a in scene.get("actors", []):
            if a.get("then_pose") in ("shock", "celebrate"):
                events.append((t0 + dur * 0.45, "hit", 0.5))
            if a.get("pose") == "celebrate":
                events.append((t0 + 0.1, "ding", 0.5))
        t0 += dur
    return sorted(events)


def make_tracks(story: dict, workdir: Path, total: float) -> tuple[Path, Path]:
    """Render (sfx.wav, music.wav) for the whole video."""
    workdir.mkdir(parents=True, exist_ok=True)
    sfx = np.zeros(int((total + 1) * SR))
    for at, name, gain in sound_events(story):
        _place(sfx, SFX[name](), at, gain)
    loop = music_loop()
    reps = int(np.ceil((total + 1) * SR / len(loop)))
    music = np.tile(loop, reps)[: int((total + 1) * SR)]
    fade = int(1.2 * SR)
    end = int(total * SR)
    music[end - fade:end] *= np.linspace(1, 0, fade)
    music[end:] = 0
    return _write_wav(workdir / "sfx.wav", sfx), _write_wav(workdir / "music.wav", music)
