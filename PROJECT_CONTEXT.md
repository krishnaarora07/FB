# `FB` — Autonomous Football & AI Avatar YouTube Shorts Engine: Complete Project Context

> **Purpose of this document:** Self-contained technical, architectural, operational, and historical reference for the `krishnaarora07/FB` repository (`c:\Users\krish\Documents\fb`), including all **18 Antigravity development conversations** from June 11, 2026 through December 10, 2026. Any engineer or AI model reading this file has full context to debug, extend, or operate either pipeline safely.

---

## 1. Executive Summary & Live Status

- **Repository:** `https://github.com/krishnaarora07/FB.git` (branch `main`, Python package `football-trend-pipeline`, Python `>=3.11`)
- **Target YouTube Channel:** `@foootballforlifeee` (https://www.youtube.com/@foootballforlifeee)
- **Local Workspace:** `c:\Users\krish\Documents\fb` (Windows PowerShell 5.1 environment)

This repository houses **two independent automated YouTube Shorts pipelines** that share discovery, topic selection (`GeminiTopicClient`), and YouTube publishing (`YouTubeUploader`), while using separate voice, B-roll, rendering, and compute stacks:

| Pipeline | Entry Point | GitHub Actions Workflow | Current Schedule Status (as of Dec 10, 2026) | Cost / Run |
|---|---|---|---|---|
| **1. Daily Football Shorts** | `football-pipeline run --render --upload --cleanup` (`src/football_pipeline/cli.py`) | `.github/workflows/daily_pipeline.yml` | **ACTIVE** — Twice daily (`30 3 * * *` & `30 14 * * *` UTC = 9:00 AM & 8:00 PM IST) | **$0** (GitHub Actions CPU + free-tier APIs) |
| **2. AI Avatar Shorts** | `python -m src.avatar_pipeline.run` (`src/avatar_pipeline/run.py`) | `.github/workflows/avatar_pipeline.yml` | **PAUSED** (commit `cc8bb5a`, Nov 29, 2026 — Modal credits exhausted; cron `# 30 18 */3 * *` commented out, manual `workflow_dispatch` active) | **~$2.20** (Modal L4 + A100-80GB) |

---

## 2. Pipeline 1: Daily Football Shorts Pipeline (`src/football_pipeline/`)

Produces vertical **1080×1920 (9:16)** dual-stimulus Shorts (trending football visuals on top half, looping Subway Surfers gameplay on bottom half, kinetic pop-in captions, cloned/expressive TTS, and debate-bait first comments).

### End-to-End Flow

```text
YouTube Data API v3 (US/GB/IN Sports + @FIFA uploads)
        │
        ▼
RSSClient (15 parallel feeds: 11 VERIFIED + 4 RUMOUR, viral + recency scored)
        │
        ▼
GeminiTopicClient.choose_topic()
  ├─ Reads topic_history.json (no repeats) + last 3 uploads via upload_history.json analytics feedback
  ├─ 4-layer anti-hallucination prompt + 5-Beat Viral Formula (HOOK/TWIST/PROOF/STAKES/LOOP)
  ├─ Deterministic Infinite-Loop Check + Virality Predictor critic gate (score >= 7 & loop_ok)
  └─ 4-strategy _parse_jsonish() parser
        │
        ├───────────────────────────────┐
        ▼                               ▼
ChatterboxTtsClient (CPU)         GiphyClient.search_gifs()
  ├─ Synthesizes voiceover.wav      └─ Per-segment broll_queries -> top PG-13 Giphy MP4s
  └─ Whisper ("base") -> voiceover.words.json
        │                               │
        └───────────────┬───────────────┘
                        ▼
           moviepy_edit.build_moviepy_edit()
             ├─ Segments synced to exact .words.json timestamps
             ├─ Top half (1080x960): 3D parallax (rembg + Pillow/MoviePy) OR Giphy MP4 crop-fill
             ├─ Bottom half (1080x960): Looped assets/satisfying.mp4 (Subway Surfers)
             ├─ First 0.1s hyper-saturated 1-frame thumbnail injection
             └─ FFmpeg libass burn: DejaVu Sans 68pt kinetic pop subtitles (MarginV=960)
                        │
                        ▼
           YouTubeUploader.upload()
             ├─ Appends " #Shorts" to title + "#Shorts" first line of description + affiliate links
             ├─ Uploads public Category 17 (Sports) video
             ├─ Posts debate_bait_comment & sets moderationStatus="published"
             └─ Saves last 50 uploads to upload_history.json & topic title to topic_history.json
```

### Module-by-Module Reference (`src/football_pipeline/`)

1. **`config.py` (`Settings`)**:
   - Frozen dataclass loaded via `Settings.from_env()`.
   - Key defaults: `gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")`, `youtube_upload_privacy_status = "public"`, `youtube_upload_category_id = "17"`, `fifa_channel_handle = "@FIFA"`, `trend_regions = ["US", "GB", "IN"]`, `max_trending_per_region = 25`, `max_fifa_uploads = 25`, `script_seconds = 45`, `max_signals_for_gemini = 35`.
2. **`models.py`**:
   - `VideoSignal`: YouTube signal metadata + `.score()` (weighted views, likes, comments, `1.35x` boost if source contains `"fifa"`).
   - `TopicPackage`: `topic_title`, `angle`, `script`, `broll_queries`, `youtube_title`, `youtube_description`, `hashtags`, `source_video_ids`, `is_breaking_news`, `visual_segments`, `viral_story_type`, `debate_bait_comment`, `source_article_url`, `source_image_url`, `source_headline`.
   - `BrollAsset`: `keyword`, `url`, `duration`, `width`, `height`, `pexels_id`, `pexels_url`, `credit`.
3. **`clients/youtube_discovery.py` & `signal_processing.py`**:
   - Pulls `mostPopular` Sports (`videoCategoryId=17`) in US/GB/IN + `@FIFA` uploads playlist; filters with `is_football_related()` using `FOOTBALL_KEYWORDS`, deduplicates via `dedupe_videos()`, ranks by score.
4. **`clients/rss_client.py` (`RSSClient`)**:
   - **15 total feeds fetched in parallel** via `ThreadPoolExecutor(max_workers=16)` (cutoff from ~45s sequential to ~6–8s):
     - **11 `VERIFIED_FEEDS`**: BBC Sport, The Guardian, Sky Sports, The Independent, 90min, FourFourTwo, World Soccer, Transfermarkt, Football Italia, Bulinews, Marca English.
     - **4 `RUMOUR_FEEDS`**: TalkSPORT, Mirror Football, CaughtOffside, Football365.
   - Scores headlines via `_VIRAL_KEYWORDS` + recency boost (`+5` if `<2h` old, `+3` if `<6h` old), extracts article URL & thumbnail (`media:content`, `media:thumbnail`, `enclosure`, or HTML `<img>`), and deduplicates headlines.
5. **`clients/gemini_client.py` (`GeminiTopicClient`)**:
   - **Model Fallback Chain** (updated Nov 29, 2026 in `d034547`): `["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]`, plus prepends `settings.gemini_model` if different. Up to 3 attempts per model; skips permanently on HTTP `404` or `429` quota exhaustion; backs off up to 10s on transient/503 errors.
   - **Analytics Feedback Loop**: Reads last 3 items of `upload_history.json`, fetches live view/like/comment stats from YouTube API, and injects top-performing guidance into the prompt. **Important historical fix:** No longer recycles old hashtags (that bug caused severe topic drift in July 2026).
   - **Feed Tiering**: Splits RSS feed into `🔥 HOT STORIES` (`viral_score >= 6`, top 15) and `📰 OTHER STORIES` (up to 30; 45 total). Explicitly distinguishes `[VERIFIED]` vs `[RUMOUR]` hedging rules.
   - **Script Rules**:
     - Short-form (`target_length < 180`, default 45–60s): `2.5` wps ceiling, `2.0` wps floor; selects 1 of 6 `viral_story_type`s (`SHOCK`, `OUTRAGE`, `DISBELIEF`, `PRIDE`, `URGENCY`, `HUMOUR`); enforces 5-Beat Formula (`HOOK` → `TWIST` → `PROOF` → `STAKES` → `LOOP`) with 3–5 complete sentences per beat and invisible loop echo (last sentence shares at least one 4+ letter word with first sentence).
     - Long-form (`target_length >= 180`): Switches to multi-story documentary round-up beats and disables the infinite-loop requirement.
   - **Quality Gate**: Runs a second Gemini call (Strict YouTube Shorts Critic) requiring JSON `{score, reason, loop_present}` with `score >= 7` and `loop_ok == True`; rejects and retries up to 3 generations otherwise.
   - **Citation Verification & JSON Parsing**: Verifies `source_headline` matches feed when news is present; `_parse_jsonish()` strips markdown fences, parses directly, slices on `Extra data` error at `e.pos`, and falls back to non-greedy `\{.*?\}`. Both Gemini calls set `response_mime_type="application/json"`.
6. **`clients/chatterbox_tts_client.py` (`ChatterboxTtsClient`)**:
   - Uses `ChatterboxTTS.from_pretrained(device="cpu")` (`ResembleAI/chatterbox` cached in `~/.cache/huggingface/hub`), forces mono `24kHz` WAV normalized cleanly, then runs `whisper_timestamped.load_model("base", device="cpu")` to emit `<wav>.words.json` in Edge-TTS-compatible 100-nanosecond `offset`/`duration` units.
7. **`clients/giphy_client.py` (`GiphyClient`)**:
   - Strips `"portrait"` / `"vertical"`, truncates queries cleanly to `<=45` chars to prevent HTTP `414 URI Too Long`, strips whitespace/quotes from `GIPHY_API_KEY`, queries `https://api.giphy.com/v1/gifs/search` (`rating=pg-13`), downloads MP4 renditions.
8. **`moviepy_edit.py` (`build_moviepy_edit`)**:
   - Outputs `1080×1920`, `30fps`, `libx264`, `aac`, pinned cleanly to exact voiceover duration.
   - **Word-Timestamp Sync**: Matches each `visual_segment`'s word count against `words.json` word indices to compute exact start/end times (`target_duration = 1.4s` baseline or `1.2s` if recent analytics AVD `<=25s`).
   - **Top Half (`1080×960`)**: Images get `rembg` foreground separation + animated zoom/parallax (`_create_parallax_clip`); videos get center-cropped aspect fill (`_process_broll_clip` — **no blurring allowed per user mandate**), stitched with random transitions (`crossfade`, `dip_to_black`, `flash_white`, `hard_cut`).
   - **Bottom Half (`1080×960`)**: Loops `assets/satisfying.mp4`.
   - **Thumbnail Hook**: First `0.1s` injects a high-contrast/saturated frame (`1.4x` color boost).
   - **Subtitles**: `_build_ass()` writes chunked uppercase word-popping ASS (`DejaVu Sans`, `68pt`, `MarginV=960`, white text with black outline/shadow, `3s` timeout/error logging on `ffmpeg`).
9. **`youtube_upload.py` (`YouTubeUploader`)**:
   - OAuth2 desktop/CI token flow using `client_secret.json` + `token.json` with scopes `youtube.upload`, `youtube.force-ssl`, `yt-analytics.readonly`. Refreshes expired tokens or invokes interactive browser flow locally.
   - Forces `" #Shorts"` into `snippet.title` (respecting 100-char limit) and prepends `"#Shorts"` as the first line of `_description()` (followed by description, up to 3 affiliate links from env, and hashtags).
   - Posts `debate_bait_comment` (and optional affiliate link comment), setting `moderationStatus="published"`.
10. **`cli.py`**: Subcommands `collect`, `ideate`, `broll`, `voiceover`, `render`, `upload`, `reply-comments`, `authenticate`, `run` (`--dry-run`, `--render`, `--upload`, `--cleanup`, `--run-dir`).

---

## 3. Pipeline 2: AI Avatar Shorts Pipeline (`src/avatar_pipeline/` + Modal)

Produces vertical **1080×1920 (9:16)** AI presenter Shorts using **Fish Speech 1.5** voice cloning + **LongCat-Video-Avatar-1.5** talking-head video on Modal serverless GPUs, overlaid with **Wikipedia & RSS Ken Burns B-roll** and portrait **PiP** composition.

### End-to-End Flow

```text
RSSClient().fetch_news() (no YouTube discovery signals/trends passed — empty lists)
        │
        ▼
GeminiTopicClient.choose_topic([], [], news)  (SCRIPT_SECONDS=45 -> 90-112 words -> 35-43s audio)
        │
        ▼
FishSpeechClient.create_voiceover()
  ├─ Reads assets/reference_audio.wav -> Whisper ("turbo", CPU) auto-transcribes reference text
  ├─ Calls Modal `generate_voiceover.remote()` (GPU: L4, Fish Speech v1.5.1, speed=1.15, temp=0.6)
  │    └─ Splits script by sentences (200ms silence padding between sentences) -> returns voiceover.wav
  └─ Runs Whisper ("turbo", CPU) on voiceover.wav -> voiceover.words.json
        │
        ├─ Pre-flight guard: aborts immediately if audio > _MAX_AUDIO_S (65.0s)
        ▼
Modal `generate_avatar.remote()` (GPU: A100-80GB, timeout=10800s / 3h, retries=0)
  ├─ Uses assets/avatar_photo.jpg + single continuous voiceover.wav (critical for lip-sync!)
  ├─ Runs patched `longcat_script.py` with `--use_distill` (8 steps) + `--use_int8` + `offload_kv_cache=True`
  ├─ Whisper-large-v3 audio features + Kim_Vocal_2 vocal separation
  ├─ Formula: num_segments = min(30, math.ceil((dur - 3.72) / 3.2) + 2), ~480x832 @ 25fps
  └─ Sorts `/tmp/output/*.mp4` by continuation index & returns highest segment (files[-1])
        │
        ▼
B-roll Image & Ken Burns Generator (`src/avatar_pipeline/run.py`)
  ├─ Fixed non-overlapping slots: BROLL_DUR = 5.0s every BROLL_INTERVAL = 9.0s (t = 2.0s, 11.0s, 20.0s, ...)
  ├─ Priority: 1. Topic source_image_url (slot 0) -> 2. Wikipedia REST API (/page/summary/{query})
  │            -> 3. RSS title (1.0x) + description (0.5x) word-overlap >= 0.15 -> 4. First unused RSS image
  └─ Renders 1080x1920@25fps Ken Burns MP4s via FFmpeg zoompan
        │
        ▼
assembler.assemble() (`src/avatar_pipeline/assembler.py`)
  ├─ Normalizes avatar with crop_to_fill=True -> 1080x1920 (eliminates 480x832 24px black-bar padding)
  ├─ Full-screen Ken Burns B-roll with bottom-center portrait PiP avatar (380x676 + 6px border = 392x688)
  ├─ Burns ASS pop subtitles (PlayRes 1080x1920, DejaVu Sans 64pt, MarginV=320)
  └─ PINS audio stream to original TTS WAV (`voiceover.wav`) and duration `-t {audio_dur:.3f}`
        │
        ▼
YouTubeUploader.upload(str(final_vid), topic)
```

### Modal Compute Architecture (`modal_avatar.py` & `longcat_script.py`)

- **Modal App:** `"avatar-pipeline"` backed by persistent `modal.Volume.from_name("avatar-models")`.
- **`generate_voiceover`** (L4 GPU, `timeout=7200`):
  - Image clones `fishaudio/fish-speech` branch `v1.5.1` (pinned because `main` required unavailable `torch==2.8.0`), installs PyTorch `2.5.1+cu121` via `uv`, runs `tools.api_server` without `--compile`, redirects stdout/stderr to `/tmp/fish_server.log` (preventing 64KB OS pipe deadlock!), waits up to 300s for boot, synthesizes sentence-by-sentence (`speed=1.15`, `top_p=0.8`, `temperature=0.6`, `repetition_penalty=1.2`) with `200ms` silence gaps.
- **`generate_avatar`** (`a100-80gb` GPU, `timeout=10800`, `retries=0`):
  - **Single GPU Continuous Call Rule:** Must NOT split audio into separate Modal calls; LongCat's `generate_avc` passes latent tensors, previous frames, and `ref_latent` only within one `torchrun` process. Splitting resets `generate_ai2v` and breaks lip-sync.
  - Injects repo-root `longcat_script.py` over `/workspace/LongCat-Video/run_demo_avatar_single_audio_to_video.py` via `.add_local_file()` (note: `.copy_local_file()` was removed in Modal SDK).
  - Runs `--resolution 480p --stage_1 ai2v --use_distill --use_int8`, `MAX_SEGMENTS = 30` (~93s video max), `_SUBPROCESS_TIMEOUT = 10500s`.
  - Cost breakdown observed on Aug 3, 2026: **~$2.20 per run** (~95% on A100-80GB LongCat, ~$0.07–0.20 on L4 Fish Speech).
- **`download_models`** CLI entrypoint: Pre-downloads `meituan-longcat/LongCat-Video`, `meituan-longcat/LongCat-Video-Avatar-1.5`, and `fishaudio/fish-speech-1.5` into `/models` and calls `volume.commit()`.

---

## 4. Models, External Services & API Constraints

| Component | Pipeline | Current Model / Service | Compute / Tier | Notes / Known Drift |
|---|---|---|---|---|
| **Topic & Script LLM** | Daily Shorts | `gemini-2.5-pro` in `daily_pipeline.yml` (fallback -> `gemini-3.8-flash`) | Google AI Studio Free Tier | **`daily_pipeline.yml` still sets deprecated `gemini-2.5-pro`**, though `config.py` & `gemini_client.py` use `gemini-3.8-flash` → `3.5-flash` → `3.5-flash-lite` |
| **Topic & Script LLM** | Avatar Shorts | `gemini-3.8-flash` (`avatar_pipeline.yml`, `.env`, `config.py`) | Google AI Studio Free Tier (~5 RPM / ~200 RPD) | Best verified free-tier model (Nov 2026); Gemini 4.x models (`carbon`, `neon`, `hydrogen`) are paid-only |
| **Comment Bot LLM** | Unused / Manual CLI | `gemini-3.5-flash` fallback in `comment_bot.py` | Google AI Studio | Step removed from workflow in `b383452` |
| **TTS Engine** | Daily Shorts | `ChatterboxTTS` (`ResembleAI/chatterbox`) | GitHub Actions CPU (~2.14GB HF cache) | High CPU runtime; triggers disk-space pressure if runner isn't stripped |
| **TTS Engine** | Avatar Shorts | `Fish Speech 1.5` (`fishaudio/fish-speech-1.5`, `v1.5.1`) | Modal **L4** GPU | Clones `assets/reference_audio.wav` (`speed=1.15`); Drama 3 skipped (needs 48GB FP8 VRAM) |
| **Word Alignment** | Daily Shorts | OpenAI Whisper `"base"` (`whisper-timestamped`) | GitHub Actions CPU | **`chatterbox_tts_client.py` not yet upgraded to `"turbo"`** |
| **Word Alignment** | Avatar Shorts | OpenAI Whisper `"turbo"` (`whisper-timestamped`) | GitHub Actions CPU | Upgraded `base -> turbo` in `96760f3` (Nov 29, 2026) |
| **Avatar Generator** | Avatar Shorts | `LongCat-Video-Avatar-1.5` (+ `LongCat-Video` base + `whisper-large-v3` + `Kim_Vocal_2.onnx`) | Modal **A100-80GB** | v1.6 released Nov 2026 (discussed in Convo 18, not yet upgraded) |
| **BG Removal** | Daily Shorts | `rembg` (`U2-Net` ONNX) | GitHub Actions CPU (`~/.u2net` cached) | Used for 3D parallax photo cutouts |
| **B-Roll Media** | Daily Shorts | Giphy API (`v1/gifs/search`, `pg-13`) | Free / API key (`GIPHY_API_KEY`) | Pexels/YT/DDG/Google/Tenor all removed in June 2026 |
| **B-Roll Media** | Avatar Shorts | Wikipedia REST API + RSS feed images | Free, no API key | Ken Burns `zoompan` portrait 1080×1920 MP4s |
| **News & Discovery** | Both | 15 Football RSS feeds + YouTube Data API v3 | Free / `YOUTUBE_API_KEY` | `pytrends` disabled (no-op in `trends_client.py`) due to Google 404s |

---

## 5. GitHub Actions Workflows & Environment Configuration

### Workflows (`.github/workflows/`)

1. **`daily_pipeline.yml` ("Daily Football Shorts Pipeline")**:
   - Schedule: `30 3 * * *` (9:00 AM IST) and `30 14 * * *` (8:00 PM IST) + `workflow_dispatch`.
   - `timeout-minutes: 60`, `permissions: contents: write`.
   - Frees Ubuntu runner disk (`rm -rf` `/usr/share/dotnet`, `/usr/local/lib/android`, `/opt/ghc`, `/opt/hostedtoolcache/CodeQL`, `docker image prune`) to fit Chatterbox/u2net/Whisper caches.
   - Installs `ffmpeg`, `fonts-dejavu-core`, `fonts-liberation`, upgrades pip + `numpy`, installs deps + editable package, caches `~/.u2net`, `~/.cache/huggingface/hub`, `~/.cache/whisper`.
   - Writes `.env` (with `GEMINI_MODEL=gemini-2.5-pro`, `SCRIPT_SECONDS=50`), `client_secret.json`, `token.json`, `cookies.txt` (legacy artifact).
   - Runs `football-pipeline run --render --upload --cleanup`.
   - Auto-commits `topic_history.json` & `upload_history.json` (`chore: update pipeline history [skip ci]`) with `git pull --rebase --autostash`.

2. **`avatar_pipeline.yml` ("Avatar Video Pipeline")**:
   - **Paused:** Cron `'30 18 */3 * *'` commented out in `cc8bb5a`; `workflow_dispatch` still works for manual triggers.
   - `timeout-minutes: 180` (3h).
   - Frees disk space, installs `ffmpeg` & `fonts-dejavu-core`, installs `modal`, `pydub`, `scipy`, `-e .`.
   - Writes `.env` (`GEMINI_MODEL=gemini-3.8-flash`, `SCRIPT_SECONDS=45`, `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, etc.), `client_secret.json`, `token.json`.
   - Runs `modal deploy modal_avatar.py`, then `python -m src.avatar_pipeline.run`.
   - Auto-commits `topic_history.json` & `upload_history.json` (if modified).

### Required GitHub Secrets (Names Only — Values Never Stored in Repo)

- `YOUTUBE_API_KEY`
- `GEMINI_API_KEY`
- `GIPHY_API_KEY`
- `YOUTUBE_CLIENT_SECRETS_JSON`
- `YOUTUBE_TOKEN_JSON`
- `MODAL_TOKEN_ID` & `MODAL_TOKEN_SECRET` (Avatar pipeline)
- Optional monetization/legacy secrets: `AFFILIATE_LINK_AMAZON`, `AFFILIATE_LINK_AMAZON_2`, `AFFILIATE_LINK_FANATICS`, `YOUTUBE_COOKIES_TXT` (unused by Python)

> **Git Automation Caveat:** The GitHub Actions bot frequently pushes `[skip ci]` commits (`topic_history.json` / `upload_history.json`). Any manual local push to `main` MUST run `git pull --rebase origin main` before `git push`.

---

## 6. Complete Repository File Map

| Path | Role / Status |
|---|---|
| `src/football_pipeline/` | **Active (Daily Shorts):** `cli.py`, `config.py`, `models.py`, `pipeline.py`, `moviepy_edit.py`, `signal_processing.py`, `youtube_upload.py`, `http.py` |
| `src/football_pipeline/clients/` | **Active:** `gemini_client.py`, `rss_client.py`, `youtube_discovery.py`, `youtube_util.py`, `analytics_client.py`, `chatterbox_tts_client.py`, `giphy_client.py` |
| `src/football_pipeline/clients/` (Legacy/Unused) | `elevenlabs_client.py` (replaced), `gtts_client.py` (replaced), `trends_client.py` (no-op returning `[]`), `comment_bot.py` (removed from CI workflow) |
| `src/avatar_pipeline/` | **Active (Paused in CI):** `run.py`, `fish_speech_client.py`, `assembler.py`, `__init__.py` |
| `modal_avatar.py`, `longcat_script.py` | **Active (Paused in CI):** Modal app definition & patched LongCat inference runner |
| `assets/` | `satisfying.mp4` (~28 MB bottom-half gameplay), `avatar_photo.jpg` (~103 KB), `reference_audio.wav` (~507 KB) |
| `.github/workflows/` | `daily_pipeline.yml` (active), `avatar_pipeline.yml` (cron paused) |
| `topic_history.json`, `upload_history.json` | Persistent state files tracked in git (`topic_history.json`: 51 titles; `upload_history.json`: upload IDs/metadata through `2026-11-28`) |
| `pyproject.toml`, `.env.example`, `.gitignore`, `README.md` | Packaging & docs (`README.md` only documents up to Phase 10 July 2026 setup; `src/football_trend_pipeline.egg-info/` is tracked) |
| `tests/test_signal_processing.py` | Only unit test suite (`unittest`: 3 passing tests as of Dec 10, 2026) |
| `run_pipeline.bat`, `setup_schedule.ps1` | Legacy Windows Task Scheduler scripts (points at `C:\Python314\python.exe`, replaced by GitHub Actions) |
| `autonomous_job.py`, `playbook.md`, `job_state.json`, `logs/autonomous_job_log.md` | Unused Manus/HeyGen 10-day cycle prototype from July 1, 2026 |
| Root scratch/test files | `check_hf.py`, `verify_fix.py`, `test_integration.py`, `test_ass.py` (broken — imports `_words_to_ass`), `test_blur.py`, `test_broll_gen.py`, `test_distortion.py`, `test_distortion_fixed.py`, `test_fallback.py`, `test_fish.py`, `test_pip.py`, `caption_test/`, dummy media (`clip_00.mp4`, `clip_01.mp4`, `dummy_*.mp4/wav/jpg`, `final_*test.mp4`, `out_test_*.mp4`, `test.mp3`, `horiz_image.jpg`, `empty.json`) |

---

## 7. Complete Chronological History — All 18 Antigravity Conversations

All 18 Antigravity conversations stored under the `fb` project (`f5a75600-9a59-4a1b-9fd1-bdf4ad55f32e`):

### 1. `fbbedaa8-9c0b-48d8-9409-9e60536f5133` (2026-06-11 – 2026-06-14) — *Exploring Project Codebase & MVP Setup*
- **Origin:** Onboarding to the starter pipeline (`YouTubeDiscoveryClient -> GeminiTopicClient -> ElevenLabs -> Pexels -> Shotstack -> YouTubeUploader`).
- **Events:** Created `.env`, fixed `runs/` path creation bug, debugged Shotstack sandbox upload ingest flow & OAuth consent testing mode, rendered first 62 MB local test video (*"Did Phil Foden MISS the World Cup Because of a Phone Call?"*), documented initial build in `project_essay.md`, then handled free-tier migrations (`gemini-1.5-flash -> 2.5-flash -> 3.5-flash`, `ElevenLabs -> gTTS`, `Shotstack -> Creatomate -> MoviePy`), pushing initial repo (`57ebb7a`–`2f78b03`).

### 2. `a4f24fd4-0aa9-4878-aeac-6ccc1f7fa82e` (2026-06-14 – 2026-06-24, 5,130 lines) — *Evolution from MVP to Dual-Stimulus Real-News Shorts*
- **Voice & Sync:** Migrated `gTTS -> Edge Neural TTS` (`4f8c0a2`) -> `Chatterbox TTS` (`7ca6cad`) + `whisper-timestamped` (`0332509`) for exact `.words.json` alignment.
- **Visuals Churn:** Switched B-roll `Pexels -> yt-dlp YouTube -> Pexels/YT hybrid -> DuckDuckGo -> Google Custom Search + rembg 3D Parallax (`32d467d`) -> Tenor GIFs (`178546b`) -> exclusive Giphy API (`91af592`)`.
- **Retention & Policy Hacks:** Added dual-stimulus split screen with GTA V swapped to Subway Surfers (`c843325`, `b759499`), `0.1s` thumbnail frame injection, MrBeast-style pop ASS subtitles (`DejaVu Sans`), Virality Predictor, affiliate links (`cdb2f34`–`d0bc1db`), Analytics God Mode (`ddccc5a`), X/Twitter experiment (immediately reverted `6a286bd` due to paywall).
- **Hard User Mandates Established:** *"No blur or whatsoever"* (`310fa3d`), *"I WANT DUAL STIMULUS LOGIC"* (reverted full-screen experiment `5bd8925`), remove mega-star/fake-drama bias (`5d2044d`), remove upload scheduling (`57a5b0a`), and kill fake news via **RSSClient** + `.words.json` B-roll timing sync (`239ae23`).

### 3. `d215eb2e-f59f-4a1a-865d-69dfc567d208` (2026-06-20 – 2026-06-21) — *Spin-Off Fork: `The-Joyful-Journey`*
- **Cross-Project Note:** Started in `fb` workspace to recall the architecture, then cloned and adapted the codebase into a **separate sibling repository** (`C:\Users\krish\Documents\The-Joyful-Journey`) for an automated kids/nursery-rhyme educational channel (category `27`, 3 uploads/day India+US windows). **No architectural changes applied back to `fb`.**

### 4. `7b8032fb-15fb-401d-a919-74d348ab7607` (2026-06-24 – 2026-06-25) — *Troubleshooting Pipeline Execution Stalls & RSS Tiering*
- **Fixes:** Debugged Gemini 503/429 hangs by adding per-model retries, capping waits to 10s (`0738136`), adding dynamic model fallback (`099dff9`–`f4954af`), replacing/testing RSS feeds, implementing 4-layer anti-hallucination (`abc9504`), briefly testing/removing Tier-2 rumours before settling `temperature=0.5`, and creating `run_pipeline.bat` + `setup_schedule.ps1` + twice-daily GitHub Actions (`ba7be9a`).

### 5. `664b0585-2869-4924-b1b0-ec27162a24f5` (2026-06-25 – 2026-07-03) — *Viral Script Formula, Infinite Loop & Feed Scoring*
- **Changes:** Expanded RSS to 18 feeds (14 verified + 4 rumour) sorted by `_viral_score()` + `pub_date` (`0b18cde`). Implemented 6 `viral_story_type`s, invisible-loop rule + deterministic 4+ letter first/last sentence keyword echo check, 5-Beat Script Formula, HOT (`>=6`) vs OTHER feed split, and auto-pinned `debate_bait_comment` (`e8b8dcd`).
- **User Pushback:** User rejected changing schedule from 2x to 4x/day and rejected auto fan comment replies — both immediately reverted (`fb8b523`, `b383452`).

### 6. `150494bd-fbdd-4308-b6b7-3a5f3e536b9c` (2026-07-06) — *Channel View Decline Diagnosis (`@foootballforlifeee`)*
- **Root Causes Found:** `gemini_client.py` was recycling hashtags from the last 3 `upload_history.json` videos onto unrelated topics (corrupting YouTube topic clustering & poisoning the analytics loop); `len(sentences) < 2` bypassed loop validation (`else: loop_ok = True`); visual pacing was slow (`1.8s` -> `1.4s`/`1.2s`, doubled parallax zoom).
- **Local Side-Effect:** Removed `proven_hashtags` locally and wiped local `upload_history.json`, accidentally leaving `proven_hashtags` referenced in `_build_prompt()` signature/call (caught in Convo 7). User rejected Credibility Pivot (`tactical_board.mp4`) and paused after reviewing advanced growth proposals.

### 7. `25d712bf-1673-4e95-b679-bf044af3c3f2` (2026-07-11) — *Cricket Video Bug, Free LLM Benchmark & Parallel RSS*
- **Diagnosed:** Fixed `proven_hashtags` `NameError` from Convo 6 (also noted an actual upload `h8RGXBD5FeE` for *"Ecclestone's record-breaking bowling"* from multi-sport feed noise). Removed deprecated `gemini-2.0-flash` / `2.0-flash-lite` (404s) and evaluated Groq/Cerebras/OpenRouter/Zenmux vs Gemini, choosing to stay Gemini-only.
- **Optimized Locally:** Parallelized `RSSClient.fetch_news()` via `ThreadPoolExecutor(max_workers=16)` (45s -> 6–8s), added `FourFourTwo`, 35 2026 viral keywords, and `<2h (+5)` / `<6h (+3)` recency bonuses.

### 8. `9f3ff229-d30e-401a-8907-09b8bea5b0ff` (2026-07-13) — *GitHub Actions Disk Exhaustion (`No space left on device`)*
- **Root Cause:** Restoring the 2.14 GB `Linux-huggingface-models` Chatterbox cache filled the ~14 GB `ubuntu-latest` runner disk.
- **Fix:** Added `# 0. FREE DISK SPACE` (`rm -rf` `.NET`, `Android`, `GHC`, `CodeQL` + `docker image prune`) in `.github/workflows/daily_pipeline.yml`, rebased over CI history commits (`b84730d`).

### 9. `14169238-5407-4781-b498-e4e282b43dc9` (2026-07-13) — *Researching Free HeyGen Alternatives*
- Evaluated SadTalker, Wav2Lip, MuseTalk, D-ID, Replicate, ZSky, Akool; identified GitHub Actions runners cannot host heavy avatar GPU inference and recommended **Modal.com free credits ($30)** as the serverless host. Read-only research.

### 10. `a9849066-59bc-414f-8b4a-e50f6f28c7f1` (2026-07-15) — *Gemini `JSONDecodeError`, Dead RSS Feeds & `pytrends` 404s*
- **Fixes:** Enforced `response_mime_type="application/json"` (`22a7ce3`); made `trends_client.py` a clean no-op after `pytrends` broke (`d86599c`); replaced 11 broken RSS feeds with the current 15 working feeds (`b59fd31`); corrected git remote URL to `https://github.com/krishnaarora07/FB.git`; set free-tier Gemini chain excluding paid `Pro` models (`2a27e47`).

### 11. `4eca15f8-c7f8-40ae-88b6-c510cc66629b` (2026-07-16) — *`JSONDecodeError: Extra data` on 3.5-Flash Fallback*
- **Root Cause:** After `2.5-pro` hit 429, `gemini-3.5-flash` appended conversational text after the JSON object, and greedy `\{.*\}` re-captured trailing `}`.
- **Fix:** 4-strategy `_parse_jsonish()` slicing at `e.pos` on `Extra data` + non-greedy `\{.*?\}` regex (`3bfca2f`).

### 12. `f7911406-f0de-4f02-aa91-c476b33e5ddf` (2026-07-18 – 2026-07-21, 3,120 lines) — *Building the Modal AI Avatar Pipeline*
- **Model Evolution:** `Wan 2.1 + Loopy` (401 gated) → `LivePortrait` → `Hallo2` (deps hell) → `LatentSync 1.6` (static/bad output) → **`LongCat-Video-Avatar-1.5` + `LTX-Video`** (`33a36be`).
- **Audio & Visual Pivots:** `Chatterbox` → **`Fish Speech 1.5`** (`b732b8e`); `LTX-Video` removed (`32b34e6`) in favor of **RSS news images** + Ken Burns (`3b1ad8c`, `405963c`) + full-screen avatar fallback; `.map()` parallel GPUs reverted to **1 sequential GPU** (`505b307`) to fix lip-sync & cut costs.
- **Hard Container Bugs Solved:** `portaudio19-dev`, `uv`, `snapshot_download`, `v1.5.1` pin (`torch==2.8.0` impossibility), CUDA `torchvision` index, prebuilt `flash-attn` wheel, Fish Speech **64KB OS pipe deadlock** (`c5889f7`), FFmpeg `-shortest` cutting videos to 27s (`3c18e0d`), custom `assets/avatar_photo.jpg` + `assets/reference_audio.wav` (`0b818bd`) + Whisper auto-transcription (`868dc5e`), and daily-pipeline prompt isolation (`fa9d0ce` after `9219189` touched documentary formatting).

### 13. `41273aec-c239-4fa6-b95a-6c7dd1b90097` (2026-07-20) — *Daily Pipeline Regression Repair*
- **Root Cause:** `9219189` accidentally left literal `"{json_example}"` in the Shorts branch of shared `gemini_client.py`, causing empty `broll_queries`, 22-minute retry loops, and `Failed to download any B-roll assets`.
- **Fix:** Restored the 5-beat `visual_segments` JSON schema for Shorts, preserved the daily loop rule, and temporarily removed `avatar_pipeline.yml` cron (`66236b3`).

### 14. `c47ba06b-c7b4-4a4e-bba7-7e1f432e6744` (2026-07-20) — *Codebase Technical Debt Audit*
- Verified read-only code weaknesses (`test_ass.py` `_words_to_ass` mismatch, duplicate Google OAuth in `youtube_upload.py` & `comment_bot.py`, monolithic `moviepy_edit.py`, non-atomic JSON writes, unused `YOUTUBE_COOKIES_TXT`) and produced a refactoring `implementation_plan.md` (unexecuted).

### 15. `5b9d5504-7f86-4871-92c7-04487eca64e7` (2026-07-22) — *42s Cap, `files[0]` Bug & 1-Hour Cache Waste*
- **Diagnosed:** LongCat BF16 capped at 13 segments (~42s) in A100 VRAM, AND `os.listdir()[0]` in `modal_avatar.py` could return `ai2v_demo_1.mp4` instead of the highest continuation segment; weights also re-downloaded (~50 GB / 20–30 min wasted) without existence check or `volume.commit()`.
- **Applied:** Enabled `--use_int8`, `offload_kv_cache=True`, `MAX_SEGMENTS=30`, single unbroken audio pass, sorted segment index `files[-1]`, `/tmp/output` cleanup, `volume.commit()`, and initial Whisper B-roll timing work. Reprimanded for making edits without asking first (`Modal` `.copy_local_file` typo also slipped in here).

### 16. `bfc9cf46-c0ee-4173-88d8-c7c4dcf2bbec` (2026-07-22) — *Segment Truncation Isolation*
- Read-only debugging of a 27s Rodri transcript showing mid-sentence cutoffs at segment seams; proposed isolating TTS vs LongCat vs FFmpeg muxing (resolved in Convo 17).

### 17. `faae74e6-e265-41df-9200-3f78210b0c9b` (2026-07-23) — *Audio Pinning, Fixed B-Roll Slots, Min Words & Modal Deploy Fix*
- **Fixes Pushed (`bee0d5c`–`345038e`):**
  - `assembler.py`: Mapped original TTS WAV (`base_audio_path`) instead of LongCat's `0:a` stream + pinned duration `-t {audio_dur:.3f}` via `ffprobe`.
  - `modal_avatar.py`: `+1` segment safety buffer, `MAX_SEGMENTS=30`, and fixed `.copy_local_file` -> `.add_local_file`.
  - `run.py`: Non-overlapping fixed `BROLL_DUR=5.0s` every `BROLL_INTERVAL=9.0s` with `_word_overlap()`.
  - `gemini_client.py`: Corrected wps `2.1 -> 2.5`, enforced `min_words = target * 2.0`, expanded 5-beat formula to 3–5 sentences/beat.
  - `youtube_upload.py`: Appended `" #Shorts"` to `snippet.title` (`71d4aad`).

### 18. `f3c3c144-f62f-4b79-99ea-41e1b6a08890` (2026-08-03 – 2026-12-10, current) — *3h Timeout, 9:16 Portrait Shorts, Wikipedia B-Roll, Model Upgrades & Pause*
- **Aug 3–7 Fixes (`d73e506`–`f8d41f1`):**
  - Raised Modal timeouts (`generate_voiceover`: 7200s, `generate_avatar`: 10800s, `retries=0`, `_SUBPROCESS_TIMEOUT=10500s`) and added `_MAX_AUDIO_S` pre-flight guard.
  - Improved RSS word-overlap (title `1.0x` + desc `0.5x`, `>=0.15`), then added **Wikipedia REST API** (`/page/summary/{query}`) as primary B-roll image source (`f8d41f1`).
  - Added Fish Speech `speed=1.15` (`8db9d00`) and set `SCRIPT_SECONDS=45` (`_MAX_AUDIO_S=65.0`) targeting 35–40s Shorts (`97799bd`).
  - Prepend `#Shorts` to description (`acfa99f`), scheduled every 3 days, and converted entire avatar pipeline from 1280×720 landscape to **1080×1920 portrait (9:16)** so YouTube classifies uploads as Shorts (`86fea93`).
  - Switched avatar normalize to `crop_to_fill=True` to eliminate 24px black bars on `480×832` frames and enlarged PiP avatar `240×426 -> 380×676` (`f8d41f1`).
- **Nov 29 Updates (`d034547`, `cc8bb5a`, `96760f3`):**
  - Upgraded Gemini default & chain to **`gemini-3.8-flash`** → `3.5-flash` → `3.5-flash-lite`.
  - **Paused `avatar_pipeline.yml` cron** (`cc8bb5a`) due to exhausted Modal credits.
  - Upgraded Whisper **`"base"` → `"turbo"`** in `src/avatar_pipeline/fish_speech_client.py` (`96760f3`).
- **Dec 10:** Compiled this `PROJECT_CONTEXT.md` across codebase & all 18 conversations.

---

## 8. Non-Negotiable User Preferences & Guardrails

Any future AI agent modifying this repo MUST obey these established rules:

1. **Do NOT modify `src/football_pipeline/` when asked only about `src/avatar_pipeline/`** (except carefully scoped shared-file edits explicitly approved by the user — `gemini_client.py` and `youtube_upload.py` are shared!).
2. **Preserve Daily Pipeline Visual Identity:** Keep the dual-stimulus split-screen (`assets/satisfying.mp4` bottom half) and **NEVER apply blur filters** (`"No blur or whatsoever"`).
3. **Preserve 9:16 Portrait Aspect Ratio & Shorts Rules:** Shorts MUST be `1080×1920` (9:16), `<=60s`, with `#Shorts` in both title and description. Daily pipeline must keep the deterministic Infinite-Loop check.
4. **Never split LongCat audio across separate Modal calls:** `generate_avc` continuity requires one GPU call; splitting resets `generate_ai2v` and breaks lip-sync.
5. **Confirm before unsolicited architecture edits or expensive GPU/Modal runs:** Modal A100-80GB runs cost ~$2/run; explain changes first if unsure.
6. **Windows PowerShell 5.1:** Use `;` (never `&&` / `||`) when chaining local shell commands.
7. **Secrets Hygiene:** Never commit `.env`, `client_secret.json`, `token.json`, or raw API keys. Always `git pull --rebase origin main` before pushing.

---

## 9. Known Issues, Configuration Drift & Suggested Next Improvements

Verified discrepancies currently present in the repository as of December 10, 2026:

1. **Daily Workflow Model Drift:** `.github/workflows/daily_pipeline.yml` still writes `GEMINI_MODEL=gemini-2.5-pro` (deprecated auto-route) instead of `gemini-3.8-flash`. Syncing it avoids wasted 429/deprecation latency.
2. **Daily Whisper Lag:** `src/football_pipeline/clients/chatterbox_tts_client.py` still loads Whisper `"base"` while `avatar_pipeline` uses Whisper `"turbo"`. Also `comment_bot.py` defaults to `gemini-3.5-flash`.
3. **Avatar Pipeline Gaps (`src/avatar_pipeline/run.py`):**
   - Calls `gemini.choose_topic([], [], news)` (passes empty signals/trends).
   - Never appends uploaded videos to `upload_history.json` (so analytics feedback does not include avatar Shorts, though `avatar_pipeline.yml` runs `git add upload_history.json`). `gemini_client.py` writes `topic_history.json`, so topic dedup *does* work.
   - `youtube_upload.py` type-hints `video_path: Path`, while `run.py` passes `str(final_vid)` (works at runtime only because `str(video_path)` is used).
   - Wikipedia REST `/page/summary/{query}` fails if a multi-word query (`"Messi trophy ceremony"`) doesn't match an exact article title slug; using Wikimedia search (`action=query&list=search` or Wikimedia Commons search) + article content entities would greatly improve hit rate.
   - PiP overlay (`380×676` opaque rectangle centered at bottom) overlaps near `MarginV=320` subtitles; removing background via `rembg` or tuning `MarginV` / rounded-mask alpha can polish compositing.
   - Re-enabling avatar pipeline later? Consider upgrading `LongCat-Video-Avatar-1.5` -> **`1.6`** (`Nov 2026` release) when Modal credits are topped up, and test A10G vs L40S/A100 spot costs.
4. **Repository Hygiene & Broken Scripts:**
   - `test_ass.py` in repo root calls removed `_words_to_ass` instead of `_build_ass`.
   - Many temporary test scripts and dummy `.mp4`/`.mp3`/`.jpg` files and `src/football_trend_pipeline.egg-info/` are tracked in git.
   - `.github/workflows/daily_pipeline.yml` writes unused `cookies.txt` from `YOUTUBE_COOKIES_TXT` secret.
   - Only `tests/test_signal_processing.py` (3 tests) is active; core render/client/assembler modules lack automated unit tests.
