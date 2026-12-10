"""Step 1 of a run: today's raw material for the director (news, history, due format, style options)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from . import history, style_atlas


def gather(limit_per_feed: int = 12, news=None, now: datetime | None = None) -> dict:
    """News items + what was made recently + the format that is due + seeded style suggestions."""
    if news is None:
        from football_pipeline.clients.rss_client import RSSClient
        news = RSSClient().fetch_news(limit_per_feed=limit_per_feed)
    hist = history.load()
    recent = history.recent_styles(hist)
    now = now or datetime.now(timezone.utc)
    seed = int(hashlib.sha256(f"{now:%Y-%m-%d}-{len(hist)}".encode()).hexdigest()[:8], 16)
    items = []
    for n in news[:60]:
        get = (lambda k, n=n: n.get(k, "") if isinstance(n, dict) else getattr(n, k, ""))
        items.append({"title": get("title"), "summary": str(get("summary"))[:300], "source": get("source"), "link": get("link")})
    return {
        "format_due": history.next_format(hist),
        "recent_titles": history.recent_titles(hist),
        "recent_styles": recent[:10],
        "style_rules": {"medium_not_repeated_within": style_atlas.RECENT_MEDIUMS,
                        "hue_min_gap_degrees": style_atlas.HUE_GAP, "recent_hues_checked": style_atlas.RECENT_HUES},
        "style_suggestions": style_atlas.suggest(seed, recent),
        "bundled_fonts": sorted(__import__("video_tools.assemble", fromlist=["x"]).BUNDLED_FONTS),
        "news": items,
    }


def dumps(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, default=str)
