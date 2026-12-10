"""Shot recipe cards (ShotCraft-style): a markdown card with frontmatter + a tested scene template.

Used two ways: Claude reads the cards as reference code and adapts them, and `fallback_scene` fills a card
from a scene's fields so a video always ships even if hand-written animation fails its checks.
"""
from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass
from pathlib import Path

RECIPES_DIR = Path(__file__).resolve().parents[2] / "recipes"
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@dataclass
class Card:
    name: str
    meta: dict
    template: str


def load_cards(directory: Path | None = None) -> dict[str, Card]:
    cards = {}
    for p in sorted((directory or RECIPES_DIR).glob("*.md")):
        text = p.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            continue
        meta = {}
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        code = re.search(r"```html\n(.*?)\n```", m.group(2), re.S)
        if code:
            cards[meta.get("name", p.stem)] = Card(meta.get("name", p.stem), meta, code.group(1))
    return cards


def catalog(cards: dict[str, Card]) -> list[dict]:
    """The compact list the director chooses from."""
    return [{"name": c.name, "purpose": c.meta.get("purpose", ""), "energy": c.meta.get("energy", ""),
             "fields": c.meta.get("fields", ""), "pitfalls": c.meta.get("pitfalls", "")} for c in cards.values()]


def _num(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _derive(card: str, f: dict, narration: str) -> dict:
    """Extra computed placeholders for cards that need geometry or generated markup."""
    out = {}
    if card == "kinetic-headline":
        words = (f.get("headline") or " ".join(narration.split()[:5])).split()[:6] or ["GOAL"]
        out["words_html"] = "".join(
            f'<span class="{{{{id}}}}-word{" em" if i == len(words) - 1 else ""}" id="{{{{id}}}}-w{i}">{html.escape(w)}</span>'
            for i, w in enumerate(words))
        out["word_count"] = str(len(words))
    elif card == "pitch-arrow":
        fx, fy = _num(f.get("from_x"), 30) * 7.6, _num(f.get("from_y"), 75) * 8.5
        tx, ty = _num(f.get("to_x"), 65) * 7.6, _num(f.get("to_y"), 15) * 8.5
        mx, my = (fx + tx) / 2, (fy + ty) / 2
        nx, ny = -(ty - fy), (tx - fx)
        norm = math.hypot(nx, ny) or 1.0
        bend = 120
        out.update(fx=f"{fx:.0f}", fy=f"{fy:.0f}", tx=f"{tx:.0f}", ty=f"{ty:.0f}",
                   cx=f"{mx + nx / norm * bend:.0f}", cy=f"{my + ny / norm * bend:.0f}",
                   fx_px=f"{fx + 160:.0f}", fy_px=f"{fy + 380:.0f}", dx=f"{tx - fx:.0f}", dy=f"{ty - fy:.0f}")
    elif card == "big-number":
        n = int(_num(f.get("number"), 0))
        out["number"] = str(n)
        digits = len(f"{n:,}")
        out["num_size"] = str(190 if digits <= 3 else 140 if digits <= 5 else 104)
    return out


def fill(card: Card, scene_id: str, duration: float, fields: dict, narration: str = "") -> str:
    """Return the scene file (a <template>) for this card."""
    f = {k: v for k, v in (fields or {}).items()}
    values = {k: html.escape(str(v)) for k, v in f.items() if isinstance(v, (str, int, float))}
    derived = _derive(card.name, f, narration)
    values.update(derived)
    values.setdefault("quote", html.escape(narration.split(".")[0][:120]))
    values.update(id=scene_id, duration=f"{duration:.3f}")
    # derived markup itself contains {{id}}; resolve in two passes
    text = card.template
    for _ in range(2):
        text = _PLACEHOLDER.sub(lambda m: values.get(m.group(1), ""), text)
    return text + "\n"


def fallback_scene(cards: dict[str, Card], scene: dict, duration: float) -> tuple[str, str]:
    """(card name, scene html) for a scene whose hand-written animation failed.  Picks the scene's own
    recipe if it has one, otherwise a headline card."""
    name = scene.get("recipe") if scene.get("recipe") in cards else "kinetic-headline"
    fields = dict(scene.get("fields") or {})
    if name == "kinetic-headline" and not fields.get("headline"):
        fields["headline"] = " ".join(scene["text"].replace("*", "").split()[:5])
    return name, fill(cards[name], scene["id"], duration, fields, scene["text"].replace("*", ""))
