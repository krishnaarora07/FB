"""Post-render checks: length, black frames, loudness, beat-hit alignment of scene cuts."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    return (p.stdout or "") + (p.stderr or "")


def probe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def black_spans(video: Path) -> list[tuple[float, float]]:
    log = _run(["ffmpeg", "-i", str(video), "-vf", "blackdetect=d=0.25:pix_th=0.02", "-an", "-f", "null", "-"])
    return [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]


def loudness(video: Path) -> dict:
    log = _run(["ffmpeg", "-i", str(video), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-vn", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", log, re.S)
    if not m:
        return {}
    d = json.loads(m.group(0))
    return {"lufs": float(d["input_i"]), "true_peak": float(d["input_tp"])}


def cut_beat_errors(voice: dict, beats: list[float]) -> list[float]:
    """Seconds between each scene cut and the nearest beat (informational: cuts follow narration)."""
    return [round(min(abs(s["start"] - b) for b in beats), 3) for s in voice["scenes"][1:]] if beats else []


def check(video: Path, voice: dict, beats: dict) -> dict:
    info = probe(video)
    dur = float(info["format"]["duration"])
    streams = {s["codec_type"] for s in info["streams"]}
    blacks = [b for b in black_spans(video)]
    loud = loudness(video)
    problems = []
    if abs(dur - voice["total"]) > 0.6:
        problems.append(f"length {dur:.1f}s differs from narration total {voice['total']:.1f}s")
    if "audio" not in streams:
        problems.append("no audio stream")
    if blacks:
        problems.append(f"black frames at {blacks[:3]}")
    if loud and not (-20 <= loud["lufs"] <= -9):
        problems.append(f"loudness {loud['lufs']} LUFS is outside -20..-9")
    if dur > 179:
        problems.append("longer than 3 minutes: not a Short")
    return {"ok": not problems, "duration": round(dur, 2), "loudness": loud, "black": blacks,
            "cut_beat_offsets": cut_beat_errors(voice, beats.get("beats", [])), "problems": problems}
