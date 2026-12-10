"""Tiny JSON history: what was published, in which format, with which style fingerprint."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

FORMAT_CYCLE = ("story", "story", "explainer")      # the fixed mix: 2 stories to 1 explainer
KEEP = 60


def history_path() -> Path:
    return Path(os.getenv("VIDEO_HISTORY", "video_history.json"))


def load(path: Path | None = None) -> list[dict]:
    p = path or history_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def add(entry: dict, path: Path | None = None) -> None:
    p = path or history_path()
    hist = load(p)
    hist.append({**entry, "date": entry.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")})
    p.write_text(json.dumps(hist[-KEEP:], indent=2, ensure_ascii=False), encoding="utf-8")


def next_format(hist: list[dict]) -> str:
    return FORMAT_CYCLE[len(hist) % len(FORMAT_CYCLE)]


def recent_styles(hist: list[dict]) -> list[dict]:
    """Style fingerprints, newest first."""
    return [h["style"] for h in reversed(hist) if isinstance(h.get("style"), dict)]


def recent_titles(hist: list[dict], n: int = 20) -> list[str]:
    return [h.get("title", "") for h in reversed(hist)][:n]
