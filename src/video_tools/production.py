"""Prepare narration and render a QA-checked Short from authored scenes."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from .cli import main as video_tools


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "render"))
    parser.add_argument("--dir", required=True, type=Path)
    args = parser.parse_args()
    work_dir = args.dir.resolve()
    if not work_dir.is_dir():
        parser.error("--dir must be an existing scaffolded project")

    directory = ["--dir", str(work_dir)]
    if video_tools(["validate", *directory]):
        return 1
    if args.phase == "prepare":
        return video_tools(["voice", *directory]) or video_tools(["music", *directory])

    npx = shutil.which("npx")
    ffmpeg = shutil.which("ffmpeg")
    if not npx or not ffmpeg:
        parser.error("render requires npx and ffmpeg on PATH")
    build = work_dir / "build"
    if video_tools(["assemble", *directory]):
        return 1
    renderer = [npx, "--yes", "hyperframes@0.10.30"]
    subprocess.run([*renderer, "check", "--json"], cwd=work_dir, check=True)
    with tempfile.TemporaryDirectory(prefix="render-", dir=build) as temp_dir:
        raw_video = Path(temp_dir) / "raw.mp4"
        final_video = Path(temp_dir) / "final.mp4"
        subprocess.run(
            [*renderer, "render", "-o", str(raw_video)], cwd=work_dir, check=True,
        )
        subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-i", str(raw_video),
             "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
             "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac",
             "-movflags", "+faststart", str(final_video)],
            check=True,
        )
        if video_tools(["qa", *directory, "--video", str(final_video)]):
            return 1
        final_video.replace(build / "final.mp4")
    print(f"QA passed: {build / 'final.mp4'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
