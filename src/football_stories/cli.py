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
            s.add_argument("--music")
        else:
            s.add_argument("--scene", type=int, default=0)
            s.add_argument("--time", type=float, default=1.0)
    args = p.parse_args(argv)

    path = EXAMPLES / "demo.json" if args.story == "demo" else Path(args.story)
    story = json.loads(path.read_text(encoding="utf-8"))
    r = Renderer(story, width=args.width, fps=args.fps)
    if args.cmd == "still":
        r.render_still(args.scene, args.time, Path(args.out))
        print(args.out)
    else:
        print(r.render(Path(args.out), voice=Path(args.voice) if args.voice else None,
                       music=Path(args.music) if args.music else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
