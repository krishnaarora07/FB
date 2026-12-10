"""Build the HyperFrames project for one video: root index.html, word-timed captions, audio tracks.

Scenes (`compositions/<id>.html`) are written by Claude (or come from recipe cards); everything that has
to be exact -- scene slots, caption timing, audio mixing inputs, safe zones -- is generated here.
"""
from __future__ import annotations

import html
import json
import shutil
import subprocess
from pathlib import Path

W, H = 1080, 1920
BUNDLED_FONTS = {"Inter", "Montserrat", "Outfit", "Nunito", "Oswald", "League Gothic", "Archivo Black", "Space Mono",
                 "IBM Plex Mono", "JetBrains Mono", "EB Garamond", "Playfair Display", "Source Code Pro", "Roboto",
                 "Open Sans", "Lato", "Poppins"}
STUDIO_DIR = Path(__file__).resolve().parents[2] / "studio"
CAPTION_TOP, CAPTION_H = 1010, 200          # bottom edge y=1210, well inside the 1248 limit
SAFE_LEFT, SAFE_RIGHT = 130, 300            # x 130..780: inside every app's safe width, including TikTok's action rail


def font_or_default(name: str, default: str) -> str:
    return name if name in BUNDLED_FONTS else default


def scaffold(workdir: Path, install: bool = True) -> Path:
    """Copy the studio template into workdir and vendor GSAP (needs Node + npm)."""
    workdir.mkdir(parents=True, exist_ok=True)
    for item in STUDIO_DIR.iterdir():
        if item.name in {"node_modules", "assets", "build", "out"}:
            continue
        dst = workdir / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dst)
    (workdir / "assets").mkdir(exist_ok=True)
    for name in ("kit.js", "puppet.js", "ink.js", "fx.js", "sets.js"):
        shutil.copy2(STUDIO_DIR / "assets" / name, workdir / "assets" / name)
    if install and not (workdir / "assets" / "vendor" / "gsap.min.js").exists():
        subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--silent"], cwd=workdir, check=True)
        subprocess.run(["node", "scripts/vendor-assets.mjs"], cwd=workdir, check=True)
    (workdir / "compositions").mkdir(exist_ok=True)
    return workdir


# ── captions ────────────────────────────────────────────────────────────────
def group_words(words: list[dict], max_words: int = 3, pause: float = 0.35) -> list[list[dict]]:
    """Caption groups: break at a sentence end, a pause >= `pause` seconds, or the word limit."""
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        sentence_end = w["text"].rstrip("\"')").endswith((".", "!", "?"))
        gap = (nxt["start"] - w["end"]) if nxt else 99
        if len(cur) >= max_words or sentence_end or gap >= pause:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def captions_html(voice: dict, style: dict) -> str:
    words = [w for s in voice["scenes"] for w in s["words"]]
    groups = group_words(words, max_words=int(style.get("caption_words", 3)))
    upper = bool(style.get("caption_uppercase", True))
    parts, js = [], []
    spans_t = []                                      # (start, end) per group; never overlapping in time
    for gi, g in enumerate(groups):
        start = max(0.1, g[0]["start"] - 0.06)
        end = max(g[-1]["end"] + 0.14, start + 0.4)
        if gi + 1 < len(groups):
            end = min(end, max(start + 0.2, groups[gi + 1][0]["start"] - 0.08))
        if spans_t:
            start = max(start, spans_t[-1][1] + 0.01)
            end = max(end, start + 0.2)
        spans_t.append((start, end))
    for gi, g in enumerate(groups):
        start, end = spans_t[gi]
        spans = "".join(
            f'<span class="cw{" em" if w["emph"] else ""}" id="cw{gi}_{wi}">{html.escape(w["text"])}</span>'
            for wi, w in enumerate(g))
        parts.append(f'<div class="cg clip" id="cg{gi}" data-start="{start:.3f}" data-duration="{end - start:.3f}">'
                     f'<div class="cgi" id="cgi{gi}">{spans}</div></div>')
        js.append(f'tl.fromTo("#cgi{gi}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:0.12,ease:"power2.out"}},{start:.3f});')
        for wi, w in enumerate(g):
            js.append(f'tl.fromTo("#cw{gi}_{wi}",{{scale:0.82}},{{scale:1,duration:0.18,ease:"back.out(2.4)"}},{max(start, w["start"] - 0.02):.3f});')
        js.append(f'tl.to("#cgi{gi}",{{opacity:0,duration:0.1,ease:"power2.in"}},{end - 0.1:.3f});')
        js.append(f'tl.set("#cg{gi}",{{opacity:0}},{end:.3f});')
    return f"""<template>
<style>
#root{{position:absolute;inset:0;}}
.cg{{position:absolute;left:{SAFE_LEFT}px;right:{SAFE_RIGHT}px;top:{CAPTION_TOP}px;height:{CAPTION_H}px;display:flex;align-items:center;justify-content:center;text-align:center;}}
.cgi{{display:flex;flex-wrap:wrap;justify-content:center;gap:0 18px;font-family:var(--font-display),sans-serif;font-weight:900;font-size:76px;line-height:1.05;color:{style.get("caption_color", "var(--ink)")};{'text-transform:uppercase;' if upper else ''}-webkit-text-stroke:{style.get("caption_stroke_w", 10)}px {style.get("caption_stroke", "var(--bg)")};paint-order:stroke fill;text-shadow:0 6px 0 rgba(0,0,0,.25);}}
.cw{{display:inline-block;}}
.cw.em{{color:{style.get("caption_em", "var(--accent)")};}}
</style>
<div id="root" data-composition-id="captions" data-width="{W}" data-height="{H}">
{chr(10).join(parts)}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines["captions"] = tl;
</script>
</template>
"""


# ── root ────────────────────────────────────────────────────────────────────
def root_html(treatment: dict, voice: dict, beats: dict, scene_ids: list[str], total: float, has_sfx: bool) -> str:
    st = treatment["style"]
    pal = st["palette"]
    fd = font_or_default(st.get("font_display", ""), "Archivo Black")
    fb = font_or_default(st.get("font_body", ""), "Inter")
    video = {"beats": beats["beats"], "bpm": beats["bpm"],
             "scenes": [{"id": s["id"], "start": s["start"], "duration": s["duration"], "words": s["words"]} for s in voice["scenes"]]}
    hosts = "\n".join(
        f'    <div id="{s["id"]}" data-composition-id="{s["id"]}" data-composition-src="compositions/{s["id"]}.html" '
        f'data-start="{s["start"]:.3f}" data-duration="{s["duration"]:.3f}" data-track-index="1" data-track-kind="graphics" '
        f'data-width="{W}" data-height="{H}"></div>' for s in voice["scenes"])
    sfx = (f'    <audio id="sfx" src="assets/sfx.wav" data-start="0" data-duration="{total:.3f}" data-volume="0.8" data-track-index="5"></audio>\n'
           if has_sfx else "")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<script src="assets/vendor/gsap.min.js"></script>
<script src="assets/kit.js"></script>
<script src="assets/puppet.js"></script>
<script src="assets/ink.js"></script>
<script src="assets/fx.js"></script>
<script src="assets/sets.js"></script>
<script>window.__VIDEO = {json.dumps(video)};</script>
<style>
:root{{--bg:{pal['bg']};--ink:{pal['ink']};--accent:{pal['accent']};--accent2:{pal['accent2']};--muted:{pal['muted']};--font-display:"{fd}";--font-body:"{fb}";}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:var(--bg);}}
</style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="{W}" data-height="{H}">
{hosts}
    <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{total:.3f}" data-track-index="2" data-track-kind="captions" data-width="{W}" data-height="{H}"></div>
    <audio id="voice" src="assets/voiceover.wav" data-start="0" data-duration="{total:.3f}" data-volume="1" data-track-index="3"></audio>
    <audio id="music" src="assets/music.wav" data-start="0" data-duration="{total:.3f}" data-volume="0.32" data-track-index="4"></audio>
{sfx}  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    window.__timelines["main"] = tl;
    tl.seek(0);
  </script>
</body>
</html>
"""


def missing_scenes(workdir: Path, voice: dict) -> list[str]:
    return [s["id"] for s in voice["scenes"] if not (workdir / "compositions" / f"{s['id']}.html").exists()]


def assemble(workdir: Path, treatment: dict, voice: dict, beats: dict, audio_dir: Path, sfx: Path | None = None) -> Path:
    """Write index.html + captions.html and place the audio.  Scene files must already exist."""
    missing = missing_scenes(workdir, voice)
    if missing:
        raise FileNotFoundError(f"scene files missing in {workdir / 'compositions'}: {', '.join(missing)}")
    assets = workdir / "assets"
    assets.mkdir(exist_ok=True)
    shutil.copy2(audio_dir / voice["voiceover"], assets / "voiceover.wav")
    shutil.copy2(audio_dir / "music.wav", assets / "music.wav")
    if sfx and sfx.exists():
        shutil.copy2(sfx, assets / "sfx.wav")
    total = voice["total"]
    (workdir / "compositions" / "captions.html").write_text(captions_html(voice, treatment["style"]), encoding="utf-8")
    (workdir / "index.html").write_text(
        root_html(treatment, voice, beats, [s["id"] for s in voice["scenes"]], total, bool(sfx and sfx.exists())), encoding="utf-8")
    return workdir / "index.html"
