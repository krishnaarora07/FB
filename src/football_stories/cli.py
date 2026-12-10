from __future__ import annotations

import argparse
import json
from pathlib import Path

from .renderer import Renderer

EXAMPLES = Path(__file__).parent / "examples"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Animated football stories renderer")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("render", "still"):
        s = sub.add_parser(name)
        s.add_argument("story", help="story JSON path, or 'demo'")
        s.add_argument("--out", required=True)
        s.add_argument("--width", type=int, default=1080, help="frame width (height is 16:9 portrait)")
        s.add_argument("--fps", type=int, default=30)
        if name == "render":
            s.add_argument("--voice")
            s.add_argument("--music", help="your own music file (default: built-in procedural beat)")
            s.add_argument("--no-sound", action="store_true", help="no music or sound effects")
        else:
            s.add_argument("--scene", type=int, default=0)
            s.add_argument("--time", type=float, default=1.0)
    r_ = sub.add_parser("run", help="news -> Gemini story -> voice -> video (-> upload)")
    r_.add_argument("--out-dir")
    r_.add_argument("--width", type=int, default=1080)
    r_.add_argument("--dry-run", action="store_true", help="stop after writing story.json")
    r_.add_argument("--silent", action="store_true", help="skip TTS (silent video, estimated caption timing)")
    r_.add_argument("--upload", action="store_true", help="upload to YouTube (privacy from STORIES_PRIVACY, default private)")
    args = p.parse_args(argv)

    if args.cmd == "run":
        from football_pipeline.config import Settings
        from .pipeline import default_out_dir, run
        settings = Settings.from_env()
        out = Path(args.out_dir) if args.out_dir else default_out_dir(settings)
        run(settings, out, width=args.width, do_upload=args.upload, dry_run=args.dry_run, silent=args.silent)
        return 0

    path = EXAMPLES / "demo.json" if args.story == "demo" else Path(args.story)
    story = json.loads(path.read_text(encoding="utf-8"))
    r = Renderer(story, width=args.width, fps=args.fps)
    if args.cmd == "still":
        r.render_still(args.scene, args.time, Path(args.out))
        print(args.out)
    else:
        music = Path(args.music) if args.music else None
        sfx = None
        if not args.no_sound:
            from .audio import make_tracks
            sfx, built_in = make_tracks(story, Path(args.out).parent / "audio", sum(r.durations))
            music = music or built_in
        print(r.render(Path(args.out), voice=Path(args.voice) if args.voice else None, music=music, sfx=sfx))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
