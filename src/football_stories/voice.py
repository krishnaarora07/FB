"""Per-scene narration with exact word timings.

Uses the same engines as the daily pipeline (Chatterbox TTS + Whisper alignment).  Scene audio is
padded and concatenated so each scene's duration is driven by how long its narration really is.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from .captions import parse_words

LEAD, TAIL = 0.12, 0.35  # silence before/after each scene's narration


class VoiceBackend(Protocol):
    def synthesize(self, text: str, out_wav: Path) -> tuple[float, list[tuple[float, float]]]:
        """Write a WAV; return (duration_s, [(start_s, end_s), ...] for each spoken word)."""


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH")
    return exe


def fit_word_times(script_words: list[str], spoken: list[tuple[float, float]], duration: float) -> list[tuple[float, float]]:
    """Map recognised-word timings onto the script words.

    If Whisper heard the same number of words, use its timings directly.  Otherwise keep only the
    overall speech span it found and spread the script words across it by character length."""
    if len(spoken) == len(script_words) and spoken:
        return [(float(a), float(b)) for a, b in spoken]
    start = float(spoken[0][0]) if spoken else 0.0
    end = float(spoken[-1][1]) if spoken else duration
    end = max(end, start + 0.3)
    total = sum(len(w) + 1 for w in script_words) or 1
    out, cur = [], start
    for w in script_words:
        d = (end - start) * (len(w) + 1) / total
        out.append((cur, cur + d))
        cur += d
    return out


def mouth_envelope(wav: Path, hz: int = 30) -> list[float]:
    """Loudness per 1/hz second, normalised 0..1 -- drives the mouth so lips follow the real voice."""
    import numpy as np
    raw = subprocess.run([_ffmpeg(), "-loglevel", "error", "-i", str(wav), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    win = 16000 // hz
    n = len(x) // win
    if n == 0:
        return []
    rms = np.sqrt((x[: n * win].reshape(n, win) ** 2).mean(axis=1))
    peak = float(np.percentile(rms, 95))
    if peak < 1e-4:
        return []      # silence: caller keeps the synthetic mouth flap
    env = np.clip(rms / peak, 0, 1)
    env = np.convolve(env, [0.25, 0.5, 0.25], mode="same")   # smooth so the mouth doesn't flutter
    return [round(float(v), 3) for v in env]


def _pad_wav(src: Path, dst: Path, total: float) -> None:
    subprocess.run(
        [_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), "-af",
         f"adelay={int(LEAD * 1000)}:all=1,apad=whole_dur={total:.3f}", "-ar", "44100", "-ac", "1", str(dst)],
        check=True,
    )


def build_voiceover(story: dict, workdir: Path, backend: VoiceBackend) -> Path:
    """Synthesize every scene, set `duration` + `word_times` on each scene, return the full WAV."""
    workdir.mkdir(parents=True, exist_ok=True)
    padded: list[Path] = []
    for i, scene in enumerate(story["scenes"]):
        raw = workdir / f"scene_{i:02d}_raw.wav"
        script_words = [w for w, _ in parse_words(scene["text"])]
        clean = " ".join(script_words)
        dur, spoken = backend.synthesize(clean, raw)
        total = dur + LEAD + TAIL
        scene["duration"] = round(total, 3)
        scene["word_times"] = [(a + LEAD, b + LEAD) for a, b in fit_word_times(script_words, spoken, dur)]
        out = workdir / f"scene_{i:02d}.wav"
        _pad_wav(raw, out, total)
        env = mouth_envelope(out)
        if env:
            scene["mouth"], scene["mouth_hz"] = env, 30
        padded.append(out)
        print(f"  voice scene {i + 1}/{len(story['scenes'])}: {total:.1f}s", flush=True)

    listing = workdir / "concat.txt"
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in padded), encoding="utf-8")
    final = workdir / "voiceover.wav"
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c", "copy", str(final)], check=True)
    return final


class ChatterboxBackend:
    """Chatterbox TTS (CPU) + Whisper word alignment, loaded once and reused for every scene."""

    def __init__(self) -> None:
        try:
            import torchaudio as ta
            import whisper_timestamped as whisper
            from chatterbox.tts import ChatterboxTTS
        except ImportError as exc:
            raise RuntimeError(
                "Voice dependencies missing: install chatterbox-tts, torch, torchaudio, whisper-timestamped "
                "(pip install -e .)"
            ) from exc
        print("  Loading Chatterbox TTS + Whisper (one time)...", flush=True)
        self._ta, self._whisper = ta, whisper
        self._tts = ChatterboxTTS.from_pretrained(device="cpu")
        self._asr = whisper.load_model("base", device="cpu")

    def synthesize(self, text: str, out_wav: Path):
        wav = self._tts.generate(text)
        self._ta.save(str(out_wav), wav, self._tts.sr)
        duration = wav.shape[-1] / self._tts.sr
        audio = self._whisper.load_audio(str(out_wav))
        result = self._whisper.transcribe(self._asr, audio, language="en")
        words = [(w["start"], w["end"]) for seg in result.get("segments", []) for w in seg.get("words", [])]
        return duration, words


class SilentBackend:
    """No TTS available: silent track, caption timing estimated from word count."""

    def synthesize(self, text: str, out_wav: Path):
        from .renderer import estimate_duration
        dur = max(1.5, estimate_duration(text) - 0.7)
        subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-t", f"{dur:.3f}", str(out_wav)], check=True)
        return dur, []
