# Football Shorts Pipeline: full project log and learnings

Everything discussed and learned in this working session. Branch: `claude/charming-pascal-e1hikv`. Last updated 2026-12-10.

---

## 1. Goal

An automated football YouTube Shorts (vertical 9:16) channel where **each video is animated on its own**, not rendered by one fixed engine.

Standing rules:
- The existing daily pipeline (`src/football_pipeline/`, `.github/workflows/daily_pipeline.yml`) stays untouched.
- The old `src/football_stories/` engine was scrapped by you (animation glitchy, stick-like characters, every video looks the same). It stays in the repo until the new path produces a good video. Then remove it, together with `tests/test_football_stories.py` and `.github/workflows/stories_pipeline.yml`.
- Prefer free tooling. No PRs unless you ask. Commits only on `claude/charming-pascal-e1hikv`.

## 2. Approved architecture

1. A scheduled Claude task (cron, `create_new_session_on_fire`) starts a fresh cloud session that follows `docs/RUNBOOK.md`. **No Gemini.**
2. In that session Claude is director, animator and critic. It writes HyperFrames HTML/GSAP scenes per video.
3. Deterministic Python tools in `src/video_tools/` do the exact work: idea/news, style atlas and fingerprint, history, music, beats, voice, treatment validation, assembly, QA, upload.
4. Video mix: 2 story : 1 explainer. Narration: Chatterbox TTS + Whisper word times.
5. History (titles, formats, style fingerprints) lives on git branch `data/video-history` (you said yes).
6. Schedule: daily, jittered time, **disabled until about 3 manual runs look good**. It is not created yet.

Per-run flow: idea → treatment (style bible + shot list) → voice → music + beats → write scenes → `hyperframes check` + snapshots (self-review) → assemble → render → loudnorm + QA → upload (private by default) → push history.

## 3. What is built (all committed and pushed)

| Commit | Content |
|---|---|
| `51c572a` | `src/video_tools/` (cli, idea, style_atlas, history, music, beats, voice, treatment, assemble, recipes, qa, upload), `studio/`, 5 recipe cards, example treatment, `docs/RUNBOOK.md`, tests |
| `c14f5f5` | History sync through `data/video-history` (`history.pull/push`, temp worktree, orphan temp branch) |
| `ed6a373` | First bespoke run, "Miracle of Istanbul" (scoreboard style); QA blackdetect threshold fix |
| `69faa22` | Cartoon storybook kit: `puppet.js` (SVG busts, expressions, blinks), `sets.js` (bokeh, stadium, room, window, brick, splatter, tv, scorebar) |
| `9b9e28b` | Zelva-inspired ink kit: `ink.js`, `fx.js`, `dusk`/`hall` sets, caption style keys, `docs/style/zelva-style-bible.md`, example `docs/examples/istanbul-zelva/` |

### Kit reference
- `Kit.char / Kit.mount` (puppet.js): clean cartoon bust. `Kit.express(tl,u,t,preset)` presets: neutral, happy, joy, sad, worried, shock, angry. Also `look`, `blinks`, `bob`, `enter`, `shade`.
- `Kit.inkChar / Kit.mountInk` (ink.js): same rig ids, so all the puppet helpers still work. Spec keys: skin, hair, hairStyle (messy/wig/hat/slick/bald), coat, collar, eye, droop, beard, stubble, nose (length multiplier), cheek, rim, emotion, wrinkles.
- `Kit.fx` (fx.js): `film` (grain/vignette/tint), `grainBoil`, `rays` (god-rays), `boilDef`/`boil` (line boil at 8 fps), `shot` (show a layer over [a,b) with push-in and optional whip-in), `push`, `handheld`, `whipOut`, `whipIn`.
- `Kit.sets` (sets.js): `dusk`, `hall`, `stadium` (perspective stripes and lines), `bokeh`, `room`, `window`, `brick`, `splatter`, `tv`, `scorebar` (3-column nowrap layout).
- `assemble.py` captions honour `caption_color`, `caption_stroke`, `caption_stroke_w`, `caption_em`, `caption_words`, `caption_uppercase`.

## 4. Style-direction history

1. Scoreboard/graphic look (first Istanbul).
2. Lamine Yamal 16:9 cartoon reference → cartoon storybook kit (busts, sets, reaction shots).
3. Then: "use the animation style of Zelva Studios, use yt-dlp, do not stop until you can replicate it."
   - Correct channel: `https://www.youtube.com/@ZelvaStudio/shorts`. (`@ZelvaStudios` is an unrelated German beauty studio.)
   - yt-dlp could install and reach YouTube pages, but every video download hit "Sign in to confirm you're not a bot". I did not bypass it with cookies. You attached 3 Shorts manually instead.

### Zelva style findings (measured from 3 Shorts, principles only)
- Length 85–107 s at 24 fps, loudness about -16.6 to -17.3 LUFS.
- Hand-inked caricature faces: long noses, heavy lids, tiny pupils, rosy blush, stubble and wrinkle hatching, salmon skin, thick uneven dark outlines.
- Palette: dusk blue (#1d2e48, #2d4878, #6c83b0) against warm orange/peach (#e8956f, #aa633d, #dcc3bd). Mean luma about 0.37.
- Painterly lit backgrounds: god-rays, rim light, long shadows, warm window glow.
- New image about every 2.5–3.5 s. Slow push-ins and drift, handheld micro-shake, whip-pan motion-blur cuts. (Hard-cut detection gave mean shot length 2.4–8 s because dissolves and whips are mixed in.)
- Captions: 2–5 words, bold geometric sans, warm yellow (~#f2b705) with a thick dark outline, lower third.
- Code can match: grain, vignette, rays, rim light, line boil, push-ins, whip blur, caricature parameters, caption style, cadence. Code cannot match: real painterly background art and bespoke character art.

### Current result
Round 1 of the Zelva-look Istanbul remake (`final.mp4`, about 33 s) was rendered and sent. QA passes (-15.9 LUFS, no black frames). The reference videos and frames stay in the scratchpad only. They were never committed and must not be.

## 5. Technical knowledge (HyperFrames)

- HTML plus a paused GSAP timeline per scene, seeked frame by frame in headless Chrome, encoded with FFmpeg (`hyperframes@0.10.30`).
- Contract: `class="clip"` with `data-start`/`data-duration`; scenes wrapped in `<template>`, root `#root` with `data-composition-id`, `data-width="1080"`, `data-height="1920"`; `window.__timelines["<id>"] = tl`. No `Math.random`, `Date.now`, network or `repeat:-1`. Use `fromTo`. Animate children, never the clip. Bundled fonts only (Montserrat, Inter, Archivo Black, Oswald, Space Mono, ...).
- Safe zone for Shorts: content y 288–1248, x 130–780. Frame 0 is the thumbnail, so it must show content.
- Commands: `check --json` (the report goes to `.hyperframes/artifacts/checks/*.json`), `snapshot --at t1,t2,...` (contact sheet), `render -o out.mp4`. Full render of about 33 s takes 3.5 min on CPU.
- The lint rejects `querySelector` with template-literal selectors. Use `getElementById`.
- `data-layout-allow-occlusion`/`-overflow`/`-safe-zone` mark intentional layering.

## 6. Errors hit and fixes

| Problem | Fix |
|---|---|
| Black-frame QA false positives on near-black backgrounds | blackdetect `pix_th` 0.06 → 0.02 |
| History push test failed (leftover temp branch, relative remote, shallow clone) | unique orphan branch deleted afterwards; absolute path in the test |
| yt-dlp search 403 and bot check on downloads | not bypassed; you supplied the files |
| Brick wall rendered black | SVG data-URI quoting fixed (double-quoted attributes, single-quote `url('...')` wrapper) |
| "GSAP target not found" | shot ids in markup and JS mismatched; unified prefixes |
| Scoreboard text wrapped and stacked when scaled | rewritten as a 3-column `nowrap` grid |
| Hall window looked like a waffle; pitch a flat slab | arched window with two mullions and bloom; perspective stripes and lines |
| Name labels collided with captions; "EXTRA TIME" over "3 - 3" | labels moved to the top, spacing fixed |
| Render showed stale fixes | **`assemble` copies studio assets only at scaffold time.** After editing `studio/assets/*.js`, copy them into the work dir (`cp studio/assets/{kit,puppet,ink,fx,sets}.js $W/assets/`) before snapshot or render. |
| Render loudness -29.5 LUFS, QA fails | The runbook had no loudness step. Run `ffmpeg -i out.mp4 -c:v copy -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:a aac final.mp4` and QA `final.mp4`. |

## 7. Environment learnings

- Cloud containers are ephemeral. The environment's setup script and network allowlist are needed on every scheduled run.
- Personal environment `fb-style-study` (`env_01TNkerqALGBpermTa9iqvv5`) allows YouTube hosts only. It was made for the style study. The default environment is `env_01LejvveLCd9q4x9TuR6wXEu`.
- News RSS hosts are blocked in the default network, so `idea` returns no news. WebSearch is the fallback (noted in the runbook).
- GitHub Actions secrets are write-only and unreadable from a session. YouTube credentials must be entered through the `request_credential` secure form, or a GitHub Action must do the upload.
- Not free: each scheduled run is a long agent session using your Claude plan allowance. The amount has not been measured.

## 8. Rules and ethics applied

- Style principles are replicated. Their characters, scripts and footage are not.
- Downloading videos may breach YouTube's terms. Only user-supplied files are used, for private study, in the scratchpad, never redistributed.
- No bot-check bypass, no cookie workarounds.
- No secrets in chat or env vars. No personal data sent to external services.
- Characters are generic caricatures. Real player names appear as text only, never as likenesses.

## 9. Known gaps and honest limits

- Painterly background and character art polish will stay weaker than Zelva's. Backgrounds are gradients and blobs.
- Captions still sit across character chests.
- The `first_frame_empty` warning persists even though the title is visible at 0.2 s in the snapshot. Likely a false positive, not confirmed.
- No side-by-side metrics table yet (shot length, palette distance, caption position and colour).
- Not yet verified: Chatterbox/Whisper voice (not installed here; a silent or analytic fallback was used), librosa beats (analytic fallback), YouTube upload, the scheduled cloud session, plan usage per run, the HyperFrames LICENSE file.
- No tests yet for `ink.js`, `fx.js` or the new sets helpers.

## 10. Roadmap

1. Round 2 on the Zelva look:
   - Move captions off the faces.
   - Richer backgrounds and texture.
   - A metrics comparison table.
   - Add the shot grammar to the RUNBOOK.
   - Add tests for the new helpers.
   - Add a loudnorm step to the runbook and the CLI.
2. Voice: install Chatterbox in the scheduled environment (needs the Hugging Face host).
3. Environment setup script and network allowlist: Node, hyperframes, Chrome, librosa, Chatterbox + Whisper, RSS hosts.
4. YouTube credentials via `request_credential`.
5. Create the scheduled task (daily, jittered, disabled). Then `fire_trigger` once to test. Enable after about 3 good runs.
6. Remove `football_stories` after the first good video.
7. Explainer format, then optional Manim, PixelFX and Rapier tiers.

## 11. Methods borrowed (licences)

- HyperFrames (Apache-2.0, to be verified): renderer plus skills.
- lemo-opuscar: method only (treatment before code, review by contact sheets). Its guides are CC BY-NC 4.0, so no text was copied.
- Video ShotCraft (Apache-2.0): recipe cards, storyboard and beat-timeline ideas.
- librosa (ISC): beats. PixelFX (MIT), Manim CE (MIT): planned.

## 12. Quick commands

```bash
# assemble, check, snapshot, render, normalise, QA
PYTHONPATH=src python -m video_tools.cli assemble --dir $W
cd $W && npx --yes hyperframes@0.10.30 check --json
npx --yes hyperframes@0.10.30 snapshot --at 0.2,6,9,17,24
npx --yes hyperframes@0.10.30 render -o out.mp4
ffmpeg -i out.mp4 -c:v copy -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:a aac final.mp4
PYTHONPATH=src python -m video_tools.cli qa --dir $W --video $W/final.mp4
python -m pytest tests -q
```
