"""Upload through the repo's existing YouTubeUploader; style fingerprint rides in the description."""
from __future__ import annotations

import dataclasses
import os
from pathlib import Path

from . import history, style_atlas


def upload(treatment: dict, video: Path, privacy: str | None = None) -> str:
    from football_pipeline.config import Settings
    from football_pipeline.models import TopicPackage
    from football_pipeline.youtube_upload import YouTubeUploader

    privacy = privacy or os.getenv("VIDEO_PRIVACY", "private")
    settings = dataclasses.replace(Settings.from_env(), youtube_upload_privacy_status=privacy)
    fp = style_atlas.fingerprint_from_style(treatment["style"])
    narration = " ".join(s["text"].replace("*", "") for s in treatment["scenes"])
    topic = TopicPackage(
        topic_title=treatment["title"], angle="", script=narration, broll_queries=[],
        youtube_title=treatment["youtube_title"],
        youtube_description=treatment["youtube_description"] + f"\n\n[style: {fp.key()}]",
        hashtags=treatment.get("hashtags", []), is_breaking_news=False)
    video_id, scheduled = YouTubeUploader(settings).upload(video, topic)
    history.add({"title": treatment["title"], "format": treatment.get("format", "story"), "video_id": video_id,
                 "scheduled_for": scheduled, "style": fp.to_dict()})
    ok = history.push(message=f"video: {treatment['title']}")
    print("history pushed" if ok else "WARNING: history not pushed to data branch")
    print(f"Uploaded ({privacy}): https://www.youtube.com/watch?v={video_id}")
    return video_id
