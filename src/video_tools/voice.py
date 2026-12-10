"""Narration with exact word timings.

Same engines as the daily pipeline (Chatterbox TTS + Whisper alignment), loaded once.  Each scene is
synthesized, padded with a little silence, and the scene's duration is *driven by the narration*, so
the animator writes against real times.  Output: `voice.json` + `voiceover.wav`.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

LEAD, TAIL = 0.15, 0.40      # silence before / after each scene's narration
WORDS_PER_SECOND = 2.6       # only used by the silent fallback


class VoiceBackend(Protocol):
    def synthesize(self, text: str, out_wav: Path) -> tuple[float, list[tuple[float, float]]]:
        """Write a WAV; return (duration_s, [(start_s, end_s), ...] for each recognised word)."""


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH")
    return exe


def parse_words(text: str) -> list[tuple[str, bool]]:
    """Split narration into (word, emphasised) pairs.  `*word*` or `*two words*` marks emphasis; punctuation
    may follow the closing asterisk (`*rules*,`)."""
    out, emph = [], False
    for tok in text.split():
        opens = tok.startswith("*")
        closes = re.search(r"\*[^\w]*$", tok) is not None and len(tok.strip("*")) > 0 and tok.count("*") >= (1 if opens else 1) and not (opens and tok.count("*") == 1)
        if opens:
            emph = True
        word = tok.replace("*", "")
        if word:
            out.append((word, emph))
        if closes:
            emph = False
    return out


def fit_word_times(n_words: int, lengths: list[int], spoken: list[tuple[float, float]], duration: float) -> list[tuple[float, float]]:
    """Map recognised-word timings onto the script words (same count: use them; else spread by length)."""
    if spoken and len(spoken) == n_words:
        return [(float(a), float(b)) for a, b in spoken]
    start = float(spoken[0][0]) if spoken else 0.0
    end = max(float(spoken[-1][1]) if spoken else duration, start + 0.3)
    total = sum(n + 1 for n in lengths) or 1
    out, cur = [], start
    for n in lengths:
        d = (end - start) * (n + 1) / total
        out.append((cur, cur + d))
        cur += d
    return out


class ChatterboxBackend:
    """Chatterbox TTS (CPU) + Whisper word alignment."""

    def __init__(self) -> None:
        try:
            import torchaudio as ta
            import whisper_timestamped as whisper
            from chatterbox.tts import ChatterboxTTS
        except ImportError as exc:
            raise RuntimeError("Voice dependencies missing: chatterbox-tts, torch, torchaudio, whisper-timestamped "
                               "(pip install -e .)") from exc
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
    """No TTS available: a silent track with timing estimated from the word count (for tests/previews)."""

    def synthesize(self, text: str, out_wav: Path):
        dur = max(1.2, len(text.split()) / WORDS_PER_SECOND)
        subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-t", f"{dur:.3f}", str(out_wav)], check=True)
        return dur, []


def _pad(src: Path, dst: Path, total: float) -> None:
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), "-af",
                    f"adelay={int(LEAD * 1000)}:all=1,apad=whole_dur={total:.3f}", "-ar", "44100", "-ac", "1", str(dst)],
                   check=True)


def build(treatment: dict, workdir: Path, backend: VoiceBackend) -> dict:
    """Synthesize every scene; write workdir/voiceover.wav and workdir/voice.json; return the timing dict."""
    workdir.mkdir(parents=True, exist_ok=True)
    scenes_out, padded, cursor = [], [], 0.0
    for i, scene in enumerate(treatment["scenes"]):
        pairs = parse_words(scene["text"])
        if not pairs:
            raise ValueError(f"scene {scene.get('id', i)} has no narration text")
        clean = " ".join(w for w, _ in pairs)
        raw = workdir / f"scene_{i:02d}_raw.wav"
        dur, spoken = backend.synthesize(clean, raw)
        total = round(dur + LEAD + TAIL, 3)
        times = fit_word_times(len(pairs), [len(w) for w, _ in pairs], spoken, dur)
        out = workdir / f"scene_{i:02d}.wav"
        _pad(raw, out, total)
        padded.append(out)
        scenes_out.append({
            "id": scene.get("id", f"s{i + 1}"), "start": round(cursor, 3), "duration": total,
            "words": [{"text": w, "emph": e, "start": round(cursor + LEAD + a, 3), "end": round(cursor + LEAD + b, 3)}
                      for (w, e), (a, b) in zip(pairs, times)],
        })
        cursor += total
        print(f"  voice scene {i + 1}/{len(treatment['scenes'])}: {total:.1f}s", flush=True)
    listing = workdir / "concat.txt"
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in padded), encoding="utf-8")
    final = workdir / "voiceover.wav"
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c", "copy", str(final)], check=True)
    data = {"total": round(cursor, 3), "voiceover": final.name, "scenes": scenes_out}
    (workdir / "voice.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data
