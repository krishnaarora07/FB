"""Beat grid for the music track.  librosa when installed; otherwise the exact grid of our own loop."""
from __future__ import annotations

import json
from pathlib import Path


def analytic_grid(bpm: float, total: float) -> dict:
    spb = 60.0 / bpm
    beats = [round(i * spb, 4) for i in range(int(total / spb) + 1)]
    return {"bpm": bpm, "source": "analytic", "beats": beats, "downbeats": beats[::4], "onsets": beats}


def analyse(wav: Path, bpm_hint: float, total: float) -> dict:
    try:
        import librosa
    except ImportError:
        return analytic_grid(bpm_hint, total)
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    env = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, frames = librosa.beat.beat_track(onset_envelope=env, sr=sr, start_bpm=bpm_hint, tightness=200)
    beats = [round(float(t), 4) for t in librosa.frames_to_time(frames, sr=sr)]
    onsets = [round(float(t), 4) for t in librosa.onset.onset_detect(onset_envelope=env, sr=sr, units="time")]
    if len(beats) < 4:
        return analytic_grid(bpm_hint, total)
    return {"bpm": round(float(tempo if not hasattr(tempo, "__len__") else tempo[0]), 2), "source": "librosa",
            "beats": beats, "downbeats": beats[::4], "onsets": onsets}


def write(wav: Path, out: Path, bpm_hint: float, total: float) -> dict:
    data = analyse(wav, bpm_hint, total)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data), encoding="utf-8")
    return data


def nearest_beat(beats: list[float], t: float) -> float:
    return min(beats, key=lambda b: abs(b - t)) if beats else t
