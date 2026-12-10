"""Seeded style axes and a diversity guard, so no two videos share a look.

The atlas only *suggests* options; the director may invent its own style bible.  What is enforced is the
fingerprint check: a new style may not repeat a recent medium or sit on a recent palette hue.
"""
from __future__ import annotations

import colorsys
import random
from dataclasses import dataclass

MEDIUMS = (
    "paper cut-out", "ink wash", "halftone comic", "blueprint", "neon vector", "pixel arcade",
    "isometric blocks", "chalkboard", "risograph print", "torn-paper collage", "retro broadcast TV",
    "flat geometric poster", "woodcut", "sticker sheet", "graph-paper notebook", "scoreboard LED",
)
MOTION = ("snappy", "bouncy", "smooth", "glitchy", "mechanical", "elastic", "slow-burn")
CAMERA = ("locked", "slow push", "handheld drift", "whip pans", "orbit", "parallax slide")
MOODS = ("funk", "tense", "uplift", "lofi", "epic")
# Fonts that HyperFrames bundles (they resolve by name without @font-face).
FONTS = {
    "poster": ("Archivo Black", "Inter"),
    "condensed": ("League Gothic", "Oswald"),
    "rounded": ("Nunito", "Poppins"),
    "mono": ("Space Mono", "JetBrains Mono"),
    "serif": ("Playfair Display", "EB Garamond"),
    "geometric": ("Montserrat", "Outfit"),
}
SCHEMES = ("complementary", "triad", "analogous", "split", "mono")

RECENT_MEDIUMS = 6      # a medium may not repeat within this many videos
RECENT_HUES = 3         # a base hue may not sit within HUE_GAP degrees of these recent videos
HUE_GAP = 35


@dataclass(frozen=True)
class Fingerprint:
    medium: str
    hue: int            # base palette hue, degrees
    motion: str
    font: str

    def key(self) -> str:
        return f"{self.medium}|{self.hue}|{self.motion}|{self.font}"

    def to_dict(self) -> dict:
        return {"medium": self.medium, "hue": self.hue, "motion": self.motion, "font": self.font}


def _hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ratio(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _readable(hue: float, sat: float, val: float, bg: str, dark: bool, minimum: float) -> str:
    """Nudge brightness until the colour reaches `minimum` contrast against the background."""
    for _ in range(40):
        c = _hex(hue, sat, val)
        if _ratio(c, bg) >= minimum:
            return c
        val = min(1.0, val + 0.03) if dark else max(0.0, val - 0.03)
        if not dark and val <= 0.0 or dark and val >= 1.0:
            sat = max(0.0, sat - 0.08)
    return c


def palette(hue: int, scheme: str, dark: bool) -> dict:
    """bg / ink / accent / accent2 / muted derived from a base hue; text colours always readable on bg."""
    offsets = {"complementary": (180, 30), "triad": (120, 240), "analogous": (30, -30),
               "split": (150, 210), "mono": (0, 15)}[scheme]
    bg = _hex(hue, 0.55, 0.14) if dark else _hex(hue, 0.10, 0.96)
    ink = "#f7f3ea" if dark else _hex(hue, 0.5, 0.12)
    return {
        "bg": bg, "ink": ink,
        "accent": _readable(hue + offsets[0], 0.78, 0.9 if dark else 0.75, bg, dark, 3.2),
        "accent2": _readable(hue + offsets[1], 0.70, 0.85 if dark else 0.7, bg, dark, 3.2),
        "muted": _hex(hue, 0.25, 0.55),
    }


def _hue_gap(a: int, b: int) -> int:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def fingerprint_from_style(style: dict) -> Fingerprint:
    """Build a fingerprint from a style bible (the director's JSON)."""
    return Fingerprint(
        medium=str(style.get("medium", "")).strip().lower(),
        hue=int(style.get("hue", 0)) % 360,
        motion=str(style.get("motion", "")).strip().lower(),
        font=str(style.get("font_display", "")).strip(),
    )


def conflicts(fp: Fingerprint, recent: list[dict]) -> list[str]:
    """Reasons a style is too close to recent videos (empty list = fine).  `recent` is newest first."""
    reasons = []
    for r in recent[:RECENT_MEDIUMS]:
        if r.get("medium", "").lower() == fp.medium:
            reasons.append(f"medium '{fp.medium}' was used recently")
            break
    for r in recent[:RECENT_HUES]:
        if _hue_gap(int(r.get("hue", -999)), fp.hue) < HUE_GAP:
            reasons.append(f"palette hue {fp.hue} is within {HUE_GAP} degrees of a recent video ({r.get('hue')})")
            break
    return reasons


def suggest(seed: int, recent: list[dict], n: int = 3) -> list[dict]:
    """n distinct, rule-abiding style starting points for the director to build on."""
    rng = random.Random(seed)
    used_media = {r.get("medium", "").lower() for r in recent[:RECENT_MEDIUMS]}
    pool = [m for m in MEDIUMS if m not in used_media] or list(MEDIUMS)
    rng.shuffle(pool)
    out, taken_hues = [], []
    for medium in pool:
        for _ in range(40):
            hue = rng.randrange(0, 360)
            if all(_hue_gap(hue, int(r.get("hue", -999))) >= HUE_GAP for r in recent[:RECENT_HUES]) and \
               all(_hue_gap(hue, h) >= 60 for h in taken_hues):
                break
        else:
            continue
        family = rng.choice(list(FONTS))
        scheme = rng.choice(SCHEMES)
        dark = rng.random() < 0.6
        out.append({
            "medium": medium, "hue": hue, "scheme": scheme, "dark": dark,
            "palette": palette(hue, scheme, dark),
            "font_display": FONTS[family][0], "font_body": FONTS[family][1],
            "motion": rng.choice(MOTION), "camera": rng.choice(CAMERA),
            "sound_mood": rng.choice(MOODS), "bpm": rng.choice((92, 100, 108, 116, 124, 132)),
        })
        taken_hues.append(hue)
        if len(out) >= n:
            break
    return out
