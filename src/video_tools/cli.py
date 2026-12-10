"""video_tools CLI -- the deterministic steps a run calls (see docs/RUNBOOK.md).

Layout of a work directory D: D/ is the HyperFrames project (index.html, compositions/, assets/),
D/treatment.json is the director's plan, D/build/ holds voice.json, music, beats and the render.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import assemble, beats as beatsmod, history, idea, music, qa, recipes, treatment as tmod, voice as voicemod


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="video_tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("idea", help="print today's news, history, due format and style suggestions as JSON")
    s.add_argument("--out")
    sub.add_parser("catalog", help="list the shot recipe cards")
    for name in ("scaffold", "validate", "voice", "music", "fallback", "assemble"):
        s = sub.add_parser(name)
        s.add_argument("--dir", required=True)
        if name == "scaffold":
            s.add_argument("--no-install", action="store_true")
        if name == "voice":
            s.add_argument("--silent", action="store_true", help="no TTS (silent preview, estimated timing)")
        if name == "fallback":
            s.add_argument("--scenes", default="missing", help="'missing', 'all' or comma-separated scene ids")
    s = sub.add_parser("qa")
    s.add_argument("--dir", required=True)
    s.add_argument("--video", required=True)
    s = sub.add_parser("upload")
    s.add_argument("--dir", required=True)
    s.add_argument("--video", required=True)
    s.add_argument("--privacy")
    a = ap.parse_args(argv)

    if a.cmd == "idea":
        if history.pull():
            print("history synced from data branch", file=sys.stderr)
        text = idea.dumps(idea.gather())
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
        print(text)
        return 0
    if a.cmd == "catalog":
        print(json.dumps(recipes.catalog(recipes.load_cards()), indent=2))
        return 0

    d = Path(a.dir)
    tpath, build = d / "treatment.json", d / "build"
    if a.cmd == "scaffold":
        assemble.scaffold(d, install=not a.no_install)
        print(f"studio ready in {d}")
        return 0
    t = _load(tpath)
    if a.cmd == "validate":
        problems = tmod.validate(t, history.recent_styles(history.load()))
        print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
        return 0 if not problems else 1
    if a.cmd == "voice":
        backend = voicemod.SilentBackend() if a.silent else voicemod.ChatterboxBackend()
        data = voicemod.build(t, build, backend)
        print(f"narration {data['total']:.1f}s across {len(data['scenes'])} scenes -> {build / 'voice.json'}")
        return 0
    voice = _load(build / "voice.json")
    if a.cmd == "music":
        st = t["style"]
        music.make_music(build / "music.wav", voice["total"], st["bpm"], st["sound_mood"])
        b = beatsmod.write(build / "music.wav", build / "beats.json", st["bpm"], voice["total"])
        print(f"music {st['sound_mood']} @ {st['bpm']} bpm; {len(b['beats'])} beats ({b['source']})")
        return 0
    if a.cmd == "fallback":
        cards = recipes.load_cards()
        wanted = {x for x in a.scenes.split(",")} if a.scenes not in ("missing", "all") else None
        by_id = {s["id"]: s for s in t["scenes"]}
        for sv in voice["scenes"]:
            target = d / "compositions" / f"{sv['id']}.html"
            if a.scenes == "missing" and target.exists():
                continue
            if wanted is not None and sv["id"] not in wanted:
                continue
            name, text = recipes.fallback_scene(cards, by_id[sv["id"]], sv["duration"])
            target.parent.mkdir(exist_ok=True)
            target.write_text(text, encoding="utf-8")
            print(f"  {sv['id']}: recipe card '{name}'")
        return 0
    if a.cmd == "assemble":
        b = _load(build / "beats.json")
        sfx = build / "sfx.wav"
        path = assemble.assemble(d, t, voice, b, build, sfx if sfx.exists() else None)
        print(f"assembled {path}")
        return 0
    if a.cmd == "qa":
        report = qa.check(Path(a.video), voice, _load(build / "beats.json"))
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1
    if a.cmd == "upload":
        from . import upload as up
        up.upload(t, Path(a.video), a.privacy)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
