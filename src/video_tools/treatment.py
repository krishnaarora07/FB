"""Validation of the director's treatment.json (the contract between Claude and the tools)."""
from __future__ import annotations

import re

from . import style_atlas
from .assemble import BUNDLED_FONTS
from .voice import parse_words

FORMATS = ("story", "explainer")
MIN_SCENES, MAX_SCENES = 4, 10
MIN_WORDS, MAX_WORDS = 55, 150          # about 25-60 s of narration


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def validate(t: dict, recent_styles: list[dict] | None = None) -> list[str]:
    p: list[str] = []
    for key in ("title", "youtube_title", "youtube_description", "scenes", "style"):
        if not t.get(key):
            p.append(f"missing '{key}'")
    if p:
        return p
    if t.get("format", "story") not in FORMATS:
        p.append(f"format must be one of {FORMATS}")
    if len(t["youtube_title"]) > 100:
        p.append("youtube_title is longer than 100 characters")
    scenes = t["scenes"]
    if not MIN_SCENES <= len(scenes) <= MAX_SCENES:
        p.append(f"need {MIN_SCENES}-{MAX_SCENES} scenes, got {len(scenes)}")
    ids = [s.get("id") for s in scenes]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"[a-z][a-z0-9-]{0,15}", str(i or "")) for i in ids):
        p.append("scene ids must be unique, lowercase, start with a letter (letters, digits, hyphens)")
    words = sum(len(parse_words(s.get("text", ""))) for s in scenes)
    if not MIN_WORDS <= words <= MAX_WORDS:
        p.append(f"narration is {words} words; aim for {MIN_WORDS}-{MAX_WORDS}")
    for s in scenes:
        n = len(parse_words(s.get("text", "")))
        if not 4 <= n <= 28:
            p.append(f"scene {s.get('id')}: {n} words (use 4-28)")
    st = t["style"]
    pal = st.get("palette", {})
    bad_colours = False
    for k in ("bg", "ink", "accent", "accent2", "muted"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(pal.get(k, ""))):
            p.append(f"style.palette.{k} must be a #rrggbb colour")
            bad_colours = True
    if not bad_colours:
        if contrast(pal["ink"], pal["bg"]) < 4.5:
            p.append("ink on bg contrast is below 4.5:1")
        if contrast(pal["accent"], pal["bg"]) < 3.0:
            p.append("accent on bg contrast is below 3:1")
    for k in ("font_display", "font_body"):
        if st.get(k) not in BUNDLED_FONTS:
            p.append(f"style.{k} must be a bundled font: {sorted(BUNDLED_FONTS)}")
    for k in ("medium", "motion", "camera", "sound_mood"):
        if not st.get(k):
            p.append(f"style.{k} is required")
    if st.get("sound_mood") not in style_atlas.MOODS:
        p.append(f"style.sound_mood must be one of {style_atlas.MOODS}")
    if not 70 <= int(st.get("bpm", 0) or 0) <= 150:
        p.append("style.bpm must be 70-150")
    if "hue" not in st:
        p.append("style.hue (0-359, the palette's base hue) is required")
    elif recent_styles is not None:
        p += style_atlas.conflicts(style_atlas.fingerprint_from_style(st), recent_styles)
    return p
