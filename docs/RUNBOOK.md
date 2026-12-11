# Runbook: make one football Short (for the scheduled Claude task)

You are the director, animator and critic. Code does the exact parts (`python -m video_tools.cli ...`).
Every video must look different from the last ones: new medium, new palette, new motion, new staging.
Never copy the example treatment or the recipe cards verbatim; adapt them to this video's style.

Work in a fresh directory, `W=/tmp/video-$(date +%Y%m%d-%H%M)`. Commands run from the repo root with
`PYTHONPATH=src`. HyperFrames is pinned: `cd $W && npx --yes hyperframes@0.10.30 <command>`.

## 0. Rules
- Football only. Facts must come from the news feed or well-known history; no invented quotes, scores,
  transfer claims or injuries. If a claim is a rumour, say so or pick another story.
- No real players' faces, club logos or broadcast footage. Draw with shapes, type, SVG, canvas.
- Upload privately; a human makes the video public.
- Total effort cap: if you are past roughly 40 tool calls on animation, use `fallback` for the remaining scenes.

## 1. Idea
```
python -m video_tools.cli idea --out $W/idea.json     # also pulls video_history.json from branch data/video-history; news, format_due, recent_titles, recent_styles, style_suggestions
python -m video_tools.cli catalog                      # recipe cards (reference + fallback)
```
If `news` is empty (feed hosts blocked by the network allowlist), use WebSearch and prefer well-documented stories (history, records, finished matches); skip rumours.
Pick one story that is verifiable in the feed, not a repeat of `recent_titles`, and fits `format_due`:
- `story`: a narrative with a turn (setup, conflict, twist, payoff).
- `explainer`: one idea made clear with numbers, a diagram or a comparison.

## 2. Treatment first (no animation code yet)
Create `$W` with `python -m video_tools.cli scaffold --dir $W`, then write `$W/treatment.json`
(see `docs/example_treatment.json` for the shape only):
- `title`, `youtube_title` (under 100 chars, ends with #shorts), `youtube_description`, `hashtags`, `format`.
- `style` (the style bible): `medium` (how the picture is made), `hue` (0-359), `palette` {bg, ink, accent,
  accent2, muted as #rrggbb}, `font_display`, `font_body` (bundled fonts only), `motion`, `camera`,
  `sound_mood` (funk, tense, uplift, lofi, epic), `bpm` (70-150), optional `caption_words`, `caption_uppercase`.
  Start from `style_suggestions`, but invent a visual metaphor for THIS story (a notebook for a tactics story,
  a scoreboard for a record, torn paper for a rivalry) and let it drive shapes, textures and motion.
- `scenes` (4-10): `id` (lowercase), `text` (the narration, 4-28 words; `*word*` marks emphasis), optional
  `recipe` + `fields` (used if the scene falls back), and your own notes about the shot.
- Narration: 55-150 words in total. First 1.5 seconds must hook (a question, a number, a claim). One idea per
  scene. Plain spoken English; no hashtags or emoji in `text`.
```
python -m video_tools.cli validate --dir $W    # must print ok; fix every problem (it also rejects a repeated style)
```

## 3. Voice and music
```
python -m video_tools.production prepare --dir "$W"
```
Read `$W/build/voice.json` (scene start/duration, word times) and `$W/build/beats.json` before animating.
Use `--silent` on `voice` only for a quick preview.

## 4. Animate: one file per scene, `$W/compositions/<id>.html`
Contract (HyperFrames renders by seeking a paused GSAP timeline frame by frame):
1. The whole file is one `<template>` holding `<style>`, markup and `<script>`; style the scene root as `#root`
   (`position:absolute; inset:0`); root `id="root"` with `data-composition-id="<id>"`, `data-width="1080"`,
   `data-height="1920"`. Prefix every other id with the scene id.
2. Each timed element: `class="clip"`, `data-start`, `data-duration` (seconds, local to the scene), and an `id`.
   Animate children of a clip, never the clip itself; never tween `display` or `visibility`.
3. One paused timeline, registered last: `window.__timelines["<id>"] = tl`. Use `fromTo`, not `from`.
4. Deterministic only: no `Math.random` (use `Kit.rng(seed)`), no `Date.now`, timers, fetch, or `repeat: -1`.
5. No CSS `transform` on an element that GSAP animates; no animating `left/top/width/height`.
6. Fonts: only the bundled ones. Images and media only from `assets/` (generate with SVG/canvas instead).

Helpers (already loaded): `Kit.scene(id)` gives `{duration, words[], beats[]}` in the scene's own clock;
`Kit.pop`, `Kit.beatPulse`, `Kit.shake`, `Kit.countUp`, `Kit.drawOn`, `Kit.typeOn`, `Kit.pitchSVG`, `Kit.rng`.
CSS variables from the style bible: `--bg --ink --accent --accent2 --muted --font-display --font-body`.

Layout for 9:16: primary content between y 288 and 1000 and x 130 to 780 (apps cover the rest);
captions are added by the tools at y 1010-1210, so keep text out of that band. Frame 0 is the thumbnail: the
opening scene must already show its hook at time 0. A new beat at least every 2-3 seconds; land hits on
`S.beats` or on `S.words[i].start`. Honour `style.motion` and `style.camera`; use different layouts per scene.

## 5. Check, look, fix (max 3 rounds per scene)
```
cd $W && npx --yes hyperframes@0.10.30 check --json     # errors must be 0; weigh every warning
cd $W && npx --yes hyperframes@0.10.30 snapshot --at 0,3,6,...   # then open contact-sheet.jpg and look
```
Assemble before taking the contact sheet so it shows the full composite, including captions.
Run `python -m video_tools.cli assemble --dir "$W"` from the repo root.

Judge: readable at phone size, inside the safe area, nothing clipped, matches the style bible, differs from
`recent_styles`, motion has a point (not decoration). A scene still failing after 3 rounds:
`python -m video_tools.cli fallback --dir $W --scenes <id>` (after deleting its file) uses its recipe card.
Missing scenes: `python -m video_tools.cli fallback --dir $W` (default `missing`).

## 6. Assemble, render, QA
```
python -m video_tools.production render --dir "$W"
```

## 7. Upload and remember
```
python -m video_tools.cli upload --dir $W --video $W/build/final.mp4     # private; records history + style fingerprint and pushes video_history.json to data/video-history
```
Finish with a short report: title, format, style (medium, hue, motion), duration, QA result, video id.
If upload credentials are missing, stop after QA and report the file path instead.

## Reference
`docs/examples/istanbul/` is a finished bespoke run (treatment plus six hand-written scenes in a scoreboard style). Study how each scene is built for its own idea; do not reuse its look.

## Cartoon storybook style (reference look)
`studio/assets/puppet.js` and `sets.js` provide cartoon busts (`Kit.mount`, `Kit.express`, `Kit.look`, `Kit.blinks`, `Kit.bob`, `Kit.enter`) and backdrops (`Kit.sets.stadium/room/window/brick/splatter/tv/scorebar`). Cut every 1.5-3 s between: mural title card, TV-in-a-room with a reacting fan, stadium crowd with a character close-up, scoreboard, trophy. Cast new characters (skin, hair, hairStyle, shirt, glasses, beard, cap) for every video; never draw real players' likenesses, only generic cartoons with names in text. See `docs/examples/istanbul-cartoon/`.

## Scheduled rollout

Start each run from this branch in a fresh Claude session and a new work directory. Provision
Python and the repo dependencies, Node/npm, Chrome, FFmpeg/ffprobe, and the Chatterbox and
Whisper model cache before the first pilot. Verify access to news sources, the history
branch, and the YouTube upload account in the scheduled environment.

Use sections 1–7 as the job instructions. Perform the contact-sheet review before the full
render. Require a successful render command in the current run before invoking the uploader.
Upload pilots with `--privacy private` and record the returned video ID. If an upload
times out or history sync fails, check the channel for that video before retrying.

Keep the daily trigger paused until about three manual runs have verified narration, visual
quality, private upload, and history sync. The current uploader does not send YouTube a
future publish time. Keep public release manual during pilots and verify automatic release
separately before enabling unattended public publishing.
