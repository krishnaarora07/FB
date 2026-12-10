"""Big bold word-group captions with a pop-in, in the style of short-form story animations."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
)


@lru_cache(maxsize=16)
def font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


@dataclass
class Chunk:
    words: list[str]
    emph: list[bool]
    start: float
    end: float


def parse_words(text: str) -> list[tuple[str, bool]]:
    """Split narration into words; *word* marks an emphasised word (drawn in yellow)."""
    out = []
    for tok in text.split():
        emph = tok.startswith("*") or tok.endswith("*")
        out.append((tok.strip("*"), emph))
    return [(w, e) for w, e in out if w]


def build_chunks(text: str, start: float, end: float, max_words: int = 3,
                 word_times: list[tuple[float, float]] | None = None) -> list[Chunk]:
    """Group words into short caption chunks.  Timing comes from `word_times` (e.g. TTS word
    boundaries) when given, otherwise it is spread by character count across [start, end]."""
    words = parse_words(text)
    if not words:
        return []
    if word_times and len(word_times) == len(words):
        times = word_times
    else:
        total = sum(len(w) + 1 for w, _ in words)
        times, cur = [], start
        for w, _ in words:
            dur = (end - start) * (len(w) + 1) / total
            times.append((cur, cur + dur))
            cur += dur

    chunks, buf = [], []
    for i, (w, e) in enumerate(words):
        buf.append(i)
        last = i == len(words) - 1
        if last or len(buf) >= max_words or re.search(r"[.,!?;:]$", w):
            chunks.append(Chunk([words[j][0] for j in buf], [words[j][1] for j in buf],
                                times[buf[0]][0], times[buf[-1]][1] if not last else end))
            buf = []
    # make chunks contiguous so there is never a flicker gap
    for a, b in zip(chunks, chunks[1:]):
        a.end = b.start
    return chunks


def draw_caption(frame: Image.Image, chunk: Chunk, t: float, y_frac: float = 0.73) -> None:
    W, H = frame.size
    size = int(W * 0.085)
    f = font(size)
    k = min(1.0, (t - chunk.start) / 0.09)
    pop = 0.82 + 0.18 * k + (0.05 * (1 - abs(2 * k - 1)) if k < 1 else 0)

    text = " ".join(chunk.words)
    # wrap into two lines if too wide
    d0 = ImageDraw.Draw(frame)
    if d0.textlength(text, font=f) * pop > W * 0.88 and len(chunk.words) > 1:
        half = (len(chunk.words) + 1) // 2
        lines = [chunk.words[:half], chunk.words[half:]]
        flags = [chunk.emph[:half], chunk.emph[half:]]
    else:
        lines, flags = [chunk.words], [chunk.emph]

    layer = Image.new("RGBA", (W, int(size * 3.2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    line_h = size * 1.25
    y = layer.height / 2 - (len(lines) - 1) * line_h / 2
    stroke = max(4, size // 7)
    for words, emph in zip(lines, flags):
        widths = [d.textlength(w + " ", font=f) for w in words]
        x = (W - sum(widths)) / 2
        for w, e, wd in zip(words, emph, widths):
            col = (255, 224, 40, 255) if e else (255, 255, 255, 255)
            d.text((x, y), w, font=f, fill=col, anchor="lm", stroke_width=stroke, stroke_fill=(10, 10, 14, 255))
            x += wd
        y += line_h
    if abs(pop - 1) > 0.01:
        layer = layer.resize((int(layer.width * pop), int(layer.height * pop)), Image.BILINEAR)
    frame.paste(layer, (int((W - layer.width) / 2), int(H * y_frac - layer.height / 2)), layer)
