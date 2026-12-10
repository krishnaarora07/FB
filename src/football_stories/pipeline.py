"""End-to-end: news -> Gemini story -> voice -> animation -> (optional) YouTube upload."""
from __future__ import annotations

import dataclasses
import json
import os
from datetime import datetime
from pathlib import Path

from football_pipeline.config import Settings

from .audio import make_tracks
from .renderer import Renderer
from .voice import SilentBackend, build_voiceover
from .writer import load_history, narration, save_history, write_story

UPLOADS_FILE = Path("stories_upload_history.json")


def _record_upload(story: dict, video_id: str, scheduled_for: str) -> None:
    try:
        hist = json.loads(UPLOADS_FILE.read_text(encoding="utf-8"))
    except Exception:
        hist = []
    hist.append({"video_id": video_id, "title": story["title"], "youtube_title": story["youtube_title"],
                 "scheduled_for": scheduled_for})
    UPLOADS_FILE.write_text(json.dumps(hist[-50:], indent=2, ensure_ascii=False), encoding="utf-8")


def upload(settings: Settings, story: dict, video: Path) -> str:
    from football_pipeline.models import TopicPackage
    from football_pipeline.youtube_upload import YouTubeUploader

    privacy = os.getenv("STORIES_PRIVACY", "private")
    settings = dataclasses.replace(settings, youtube_upload_privacy_status=privacy)
    topic = TopicPackage(
        topic_title=story["title"], angle="", script=narration(story), broll_queries=[],
        youtube_title=story["youtube_title"], youtube_description=story["youtube_description"],
        hashtags=story["hashtags"], is_breaking_news=False,
    )
    video_id, scheduled = YouTubeUploader(settings).upload(video, topic)
    _record_upload(story, video_id, scheduled)
    print(f"  Uploaded ({privacy}): https://www.youtube.com/watch?v={video_id}")
    return video_id


def run(settings: Settings, out_dir: Path, width: int = 1080, do_upload: bool = False,
        dry_run: bool = False, silent: bool = False, backend=None) -> Path | None:
    out_dir.mkdir(parents=True, exist_ok=True)

    print("1/4 Fetching football news...")
    from football_pipeline.clients.rss_client import RSSClient
    news = RSSClient().fetch_news(limit_per_feed=15)
    if not news:
        raise RuntimeError("No news items fetched; cannot pick a story.")

    print("2/4 Writing the story with Gemini...")
    story = write_story(settings, news, load_history())
    (out_dir / "story.json").write_text(json.dumps(story, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  Story: {story['title']} ({len(story['scenes'])} scenes)")
    if dry_run:
        print(f"  Dry run: story saved to {out_dir / 'story.json'}")
        return None

    print("3/4 Recording narration...")
    if backend is None:
        if silent:
            backend = SilentBackend()
        else:
            from .voice import ChatterboxBackend
            backend = ChatterboxBackend()
    voice = build_voiceover(story, out_dir / "audio", backend)
    (out_dir / "story.json").write_text(json.dumps(story, indent=2, ensure_ascii=False), encoding="utf-8")

    print("4/4 Animating...")
    renderer = Renderer(story, width=width)
    sfx, music = make_tracks(story, out_dir / "audio", sum(renderer.durations))
    video = renderer.render(out_dir / "final.mp4", voice=voice, music=music, sfx=sfx)
    print(f"  Video: {video.resolve()}")

    if do_upload:
        upload(settings, story, video)
    save_history(story["title"])  # only after the video really exists
    return video


def default_out_dir(settings: Settings) -> Path:
    return Path(settings.output_dir).resolve() / ("stories-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
