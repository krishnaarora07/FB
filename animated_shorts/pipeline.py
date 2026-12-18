"""Render an episode from the separate animation queue."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "upload_state.json"

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)

def validate(path):
    data = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format",
                          "-of", "json", str(path), capture_output=True, text=True).stdout)
    streams = {item["codec_type"]: item for item in data["streams"]}
    v, a = streams["video"], streams["audio"]
    if not (30 <= float(data["format"]["duration"]) <= 45
            and (v["width"], v["height"]) == (1080, 1920)
            and abs(float(v["duration"]) - float(a["duration"])) < .15):
        raise ValueError("Expected a 30–45 second 1080×1920 video with aligned audio")
    report = run("ffmpeg", "-hide_banner", "-v", "info", "-xerror", "-i", str(path),
                 "-vf", "blackdetect=d=0.25:pix_th=0.02", "-af", "silencedetect=n=-42dB:d=1.8",
                 "-f", "null", "-", capture_output=True, text=True).stderr
    if "black_start:" in report or "silence_start:" in report:
        raise ValueError("Extended black or silent interval")

def persist(key, record):
    state = read(STATE)
    state[key] = record
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    run("git", "add", "--", str(STATE))
    run("git", "commit", "-m", f"Animated Shorts: {key} {record['status']}")
    run("git", "pull", "--rebase", "origin", "main")
    run("git", "push", "origin", "HEAD:main")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["select", "render", "publish", "validate"])
    parser.add_argument("--episode")
    parser.add_argument("--video", type=Path, default=Path("animated-output/short.mp4"))
    args = parser.parse_args()
    if args.action == "validate":
        validate(args.video)
        return
    jobs = {p.stem: read(p) for p in sorted((ROOT / "queue").glob("*.json"))}
    state = read(STATE)
    key = args.episode or next((key for key in jobs if key not in state), "")
    if args.episode and key not in jobs:
        parser.error(f"Unknown episode: {key}")
    if args.action == "select":
        print(key)
        return
    if not key:
        parser.error("No queued episode is available")
    job = jobs[key]
    if args.action == "render":
        script = (ROOT / job["renderer"]).resolve()
        if not script.is_relative_to(ROOT) or not script.is_file():
            raise ValueError("Invalid episode renderer")
        args.video.parent.mkdir(parents=True, exist_ok=True)
        run(sys.executable, str(script), str(args.video.resolve()))
        validate(args.video)
        return
    if os.environ.get("GITHUB_REF") != "refs/heads/main" or key in state:
        parser.error("Publishing requires main and an episode without an upload record")
    from football_pipeline.config import Settings
    from football_pipeline.models import TopicPackage
    from football_pipeline.youtube_upload import YouTubeUploader
    settings = Settings.from_env()
    if not settings.youtube_token_file.is_file():
        raise RuntimeError("YouTube OAuth token file is missing")
    validate(args.video)
    # Claim before uploading. A failed or interrupted attempt requires reconciliation.
    persist(key, {"status": "pending"})
    video_id, time = YouTubeUploader(settings).upload(args.video, TopicPackage.from_dict(job))
    persist(key, {"status": "published", "video_id": video_id, "published_at": time})
    print(f"https://youtu.be/{video_id}", flush=True)

if __name__ == "__main__":
    main()
