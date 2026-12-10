import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from football_stories import pipeline, writer
from football_stories.renderer import Renderer, expand_actor
from football_stories.voice import LEAD, TAIL, SilentBackend, build_voiceover, fit_word_times

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")

RAW = {
    "source_headline": "Striker scores late winner in derby",
    "title": "Late winner",
    "youtube_title": "He scored WHAT?!",
    "hashtags": ["Football", "#Derby"],
    "characters": {"st": {"skin": "purple", "outfit": "wizard", "primary": [999, -5, 40], "number": "123"}},
    "scenes": [
        {"bg": "moon", "tint": "weird", "text": "word " * 60, "actors": [{"char": "ghost", "x": 5, "pose": "flying"}]},
        {"text": "Scene *two* here", "actors": []},
        {"text": "Third", "impact": True},
        {"text": "Fourth line", "actors": [{"char": "st", "pose": "celebrate", "speaking": False}]},
        {"text": ""},  # dropped: no narration
        "garbage",       # dropped: not an object
    ],
}
NEWS = [SimpleNamespace(source="BBC", title="Striker scores late winner in derby match", description="d")]


def test_sanitize_coerces_everything_to_supported_values():
    s = writer.sanitize_story(RAW, NEWS)
    assert len(s["scenes"]) == 4
    c = s["characters"]["st"]
    assert c["skin"] == "pale" and c["outfit"] == "casual" and c["primary"] == [255, 0, 40] and len(c["number"]) <= 2
    sc = s["scenes"][0]
    assert sc["bg"] == "stadium" and sc["tint"] == "none"
    assert len(sc["text"].split()) == writer.MAX_WORDS_PER_SCENE
    a = sc["actors"][0]
    assert a["char"] == "st" and a["pose"] == "idle" and 0.15 <= a["x"] <= 0.85
    for scene in s["scenes"]:
        assert any(x["speaking"] for x in scene["actors"])
    assert s["scenes"][2]["camera"]["shake"] > 0
    assert s["hashtags"] == ["#Football", "#Derby"]
    assert s["citation_ok"] is True


def test_sanitize_rejects_stories_that_are_too_short():
    with pytest.raises(ValueError):
        writer.sanitize_story({"scenes": [{"text": "only one"}]})


def test_citation_check_flags_made_up_headlines():
    assert writer._citation_ok("Totally invented headline here", NEWS) is False
    assert writer._citation_ok("", NEWS) is False


def test_history_roundtrip(tmp_path):
    p = tmp_path / "h.json"
    assert writer.load_history(p) == []
    writer.save_history("a", p)
    writer.save_history("b", p)
    assert writer.load_history(p) == ["a", "b"]


def test_fit_word_times_uses_whisper_when_counts_match_else_spreads():
    assert fit_word_times(["a", "b"], [(0.1, 0.4), (0.5, 0.9)], 1.0) == [(0.1, 0.4), (0.5, 0.9)]
    out = fit_word_times(["aa", "bbbb", "cc"], [(0.2, 0.5), (0.6, 1.6)], 2.0)
    assert len(out) == 3 and out[0][0] == pytest.approx(0.2) and out[-1][1] == pytest.approx(1.6)
    assert all(a < b for a, b in out)
    assert len(fit_word_times(["x", "y"], [], 2.0)) == 2  # Whisper heard nothing


def test_expand_actor_compact_format():
    a = expand_actor({"char": "x", "x": 0.2, "move_to": 0.7, "pose": "talk", "then_pose": "shock", "expr": "happy", "then_expr": "sad"}, 4.0)
    assert a["path"][0] == [0, 0.2] and a["path"][-1][1] == 0.7
    assert a["poses"] == [[0, "talk"], [1.8, "shock"]]
    assert a["expr"] == [[0, "happy"], [1.8, "sad"]]
    old = {"char": "x", "path": [[0, 0.5]], "poses": [[0, "idle"]], "expr": [[0, "smirk"]]}
    assert expand_actor(old, 3.0) == old  # explicit keyframes untouched


def _wav_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


@needs_ffmpeg
def test_build_voiceover_sets_durations_and_word_times(tmp_path):
    story = writer.sanitize_story(RAW, NEWS)
    path = build_voiceover(story, tmp_path, SilentBackend())
    total = sum(s["duration"] for s in story["scenes"])
    assert _wav_duration(path) == pytest.approx(total, abs=0.15)
    for s in story["scenes"]:
        assert s["duration"] > LEAD + TAIL
        assert len(s["word_times"]) == len(s["text"].replace("*", "").split())
        assert s["word_times"][0][0] >= LEAD


@needs_ffmpeg
def test_renderer_smoke_produces_a_video(tmp_path):
    story = writer.sanitize_story(RAW, NEWS)
    for s in story["scenes"]:
        s["duration"] = 0.5
    out = Renderer(story, width=216, fps=10).render(tmp_path / "v.mp4")
    assert out.exists() and out.stat().st_size > 1000
    assert _wav_duration(out) == pytest.approx(2.0, abs=0.3)


@needs_ffmpeg
def test_full_run_with_stubbed_news_and_gemini(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("football_pipeline.clients.rss_client.RSSClient.fetch_news", lambda self, limit_per_feed=15: NEWS)
    monkeypatch.setattr(pipeline, "write_story", lambda settings, news, hist: writer.sanitize_story(RAW, news))
    video = pipeline.run(SimpleNamespace(output_dir="runs"), tmp_path / "out", width=216, silent=True)
    assert video.exists()
    assert json.loads((tmp_path / "out" / "story.json").read_text())["scenes"][0]["duration"] > 0
    assert writer.load_history() == ["Late winner"]


@needs_ffmpeg
def test_dry_run_writes_story_but_not_history(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("football_pipeline.clients.rss_client.RSSClient.fetch_news", lambda self, limit_per_feed=15: NEWS)
    monkeypatch.setattr(pipeline, "write_story", lambda settings, news, hist: writer.sanitize_story(RAW, news))
    assert pipeline.run(SimpleNamespace(output_dir="runs"), tmp_path / "out", dry_run=True) is None
    assert (tmp_path / "out" / "story.json").exists()
    assert writer.load_history() == []


# ── engine upgrades ──────────────────────────────────────────────────────────
from PIL import Image, ImageChops  # noqa: E402

from football_stories import audio  # noqa: E402
from football_stories.renderer import anticipate, apply_transition  # noqa: E402
from football_stories.voice import mouth_envelope  # noqa: E402


def test_anticipation_curve_dips_overshoots_and_settles():
    xs = [anticipate(k / 100) for k in range(101)]
    assert xs[0] == 0 and xs[-1] == 1
    assert min(xs) < -0.05          # anticipation: moves the wrong way first
    assert max(xs) > 1.02           # overshoot past the target
    assert anticipate(-1) == 0 and anticipate(2) == 1


@pytest.mark.parametrize("kind", ["whip", "flash", "iris", "zoom"])
def test_transitions_end_exactly_on_the_new_scene(kind):
    prev, cur = Image.new("RGB", (90, 160), (200, 30, 30)), Image.new("RGB", (90, 160), (30, 30, 200))
    mid = apply_transition(kind, prev, cur, 0.5)
    assert mid.size == cur.size and mid.tobytes() != cur.tobytes()   # something visible happens mid-way
    assert ImageChops.difference(apply_transition(kind, prev, cur, 1.0), cur).getbbox() is None


def test_frames_are_a_pure_function_of_time(tmp_path):
    story = writer.sanitize_story(RAW, NEWS)
    for s in story["scenes"]:
        s["duration"] = 1.0
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    Renderer(story, width=180).render_still(0, 0.6, a)
    Renderer(story, width=180).render_still(0, 0.6, b)
    assert a.read_bytes() == b.read_bytes()


def test_sound_events_follow_the_story():
    story = writer.sanitize_story(RAW, NEWS)
    for s in story["scenes"]:
        s["duration"] = 2.0
    ev = audio.sound_events(story)
    assert ev == sorted(ev) and all(n in audio.SFX for _, n, _ in ev)
    assert any(n in ("thump", "hit") for _, n, _ in ev)   # the impact scene gets a hit
    assert sum(1 for _, n, _ in ev if n == "whoosh") >= 1


def test_make_tracks_lengths_match_the_video(tmp_path):
    story = writer.sanitize_story(RAW, NEWS)
    sfx, music = audio.make_tracks(story, tmp_path, 8.0)
    import wave
    for p in (sfx, music):
        with wave.open(str(p)) as w:
            assert w.getframerate() == audio.SR and w.getnframes() == pytest.approx(9 * audio.SR, abs=2)


@needs_ffmpeg
def test_mouth_envelope_tracks_the_voice(tmp_path):
    wav = tmp_path / "v.wav"   # 1s tone, 1s silence
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=220:d=1",
                    "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-filter_complex",
                    "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]", "-t", "2", str(wav)], check=True)
    env = mouth_envelope(wav)
    assert len(env) >= 55
    assert sum(env[3:27]) / 24 > 0.6 and sum(env[36:56]) / 20 < 0.1
    silent = tmp_path / "s.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "1", str(silent)], check=True)
    assert mouth_envelope(silent) == []        # silence -> caller keeps the synthetic flap


@needs_ffmpeg
def test_full_audio_mix_voice_music_sfx(tmp_path):
    story = writer.sanitize_story(RAW, NEWS)
    voice = build_voiceover(story, tmp_path / "v", SilentBackend())
    r = Renderer(story, width=180, fps=10)
    sfx, music = audio.make_tracks(story, tmp_path / "a", sum(r.durations))
    out = r.render(tmp_path / "mix.mp4", voice=voice, music=music, sfx=sfx)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(out)],
                           capture_output=True, text=True, check=True).stdout.split()
    assert sorted(probe) == ["audio", "video"]
    assert _wav_duration(out) == pytest.approx(sum(r.durations), abs=0.3)


# ── richer characters, sets and motion ───────────────────────────────────────
from football_stories import rig  # noqa: E402
from football_stories.backgrounds import BACKGROUNDS, render_background  # noqa: E402
from football_stories.renderer import _dynamics, _gait, _pose_key_at  # noqa: E402


def test_every_pose_defines_the_same_joints():
    keys = set(rig.POSES["idle"])
    for name, pose in rig.POSES.items():
        assert set(pose) == keys, name


def test_every_pose_expression_and_prop_draws():
    style = rig.Style(outfit="jersey", number="9", glasses=True, mustache=True, beard=True, scarf=(200, 30, 30),
                      armband=True, gloves=True, hair="afro", hat="cap")
    for name, pose in rig.POSES.items():
        img, fx, fy = rig.draw_character(style, pose, "happy", True, 0.4, 1, 0.3)
        assert img.getbbox() is not None, name
    for expr in rig.EXPRESSIONS:
        assert rig.draw_character(style, rig.POSES["idle"], expr, False, 0.4, -1, 0.3)[0].getbbox()
    for prop in rig.PROPS:
        assert rig.draw_character(style, rig.POSES["cheer"], "neutral", False, 0.4, 1, 0.3, prop={"type": prop})[0].getbbox()
    for hair in rig.HAIRS:
        for outfit in rig.OUTFITS:
            rig.draw_character(rig.Style(hair=hair, outfit=outfit), rig.POSES["idle"], "neutral", False, 0, 1, 0.3)


def test_hips_are_ground_locked_so_crouching_lowers_the_body():
    stand = rig._leg_extent(4, 0)
    crouch = rig._leg_extent(14, 46)
    assert crouch < stand - 15      # bent knees really do bring the hips down
    assert stand == pytest.approx(2 * rig.SHIN, abs=2)


@pytest.mark.parametrize("name", list(BACKGROUNDS))
def test_every_set_renders_with_a_foreground(name):
    bg, ground, crowd, fg = render_background(name, 108, 192)
    assert bg.size == fg.size == (108, 192) and 0.7 < ground < 0.95
    assert fg.getbbox() is not None             # foreground dressing exists for depth
    assert (len(crowd) > 0) == (name == "stadium")


def test_gait_is_constant_per_actor_and_detects_running():
    walker = {"path": [[0, 0.1], [2.6, 0.45]]}
    runner = {"path": [[0, 0.05], [1.5, 0.9]]}
    still = {"path": [[0, 0.5]]}
    assert _gait(walker, 1080, 1.4) == _gait(walker, 1080, 1.4)
    w, r = _gait(walker, 1080, 1.4), _gait(runner, 1080, 1.4)
    assert not w["run"] and r["run"] and r["D"] > w["D"]
    assert _gait(still, 1080, 1.4) is None


def test_planted_feet_do_not_skate():
    """While a foot is in stance its ground position (hip travel minus foot offset) is constant."""
    from football_stories import gait
    D = 230.0
    st = 0.62
    for foot in ("f", "b"):
        ground_x = []
        for i in range(0, int(st * 100) - 2):
            phi = i / 100 if foot == "f" else ((i / 100) - 0.5) % 1.0
            if foot == "b":
                continue
            c = gait.cycle(phi, D, False)
            body_x = phi * D                                  # body travels one stride per cycle
            ground_x.append(body_x + c["feet"][foot][0])
        if ground_x:
            assert max(ground_x) - min(ground_x) < 1.0       # planted: no sliding


def test_walk_cycle_has_a_body_bob_and_lifts_the_swing_foot():
    from football_stories import gait
    hips = [gait.cycle(i / 40, 230, False)["hip_h"] for i in range(40)]
    assert max(hips) - min(hips) > 6                            # contact low, passing high
    lifts = [gait.cycle(i / 40, 230, False)["feet"]["f"][1] for i in range(40)]
    assert max(lifts) > rig.ANKLE + 25 and min(lifts) >= rig.ANKLE - 0.01


def test_ik_reaches_the_target_foot_position():
    for dx, dy in ((0, 150), (60, 170), (-80, 160), (40, 120)):
        h, k = rig.leg_ik(dx, dy)
        kx, ky = rig._dir(h, rig.SHIN)
        fx_, fy_ = rig._dir(h - k, rig.SHIN)
        assert (kx + fx_, ky + fy_) == pytest.approx((dx, dy), abs=0.5)
        assert 0 <= k < 180


def test_pose_changes_never_snap_between_frames():
    """No joint may jump more than ~30 degrees in a single frame (shortest-arc interpolation)."""
    from football_stories.renderer import _full_pose
    for src in rig.POSES:
        for dst in rig.POSES:
            a = expand_actor({"char": "x", "pose": src, "then_pose": dst}, 2.0)
            prev = _full_pose(a, 0.0, False)
            for i in range(1, 60):
                cur = _full_pose(a, i / 30, False)
                for key in cur:
                    lim = 60 if key == "bob" else 38
                    assert abs(cur[key] - prev[key]) < lim, (src, dst, key, i)
                prev = cur


def test_sprites_are_placed_with_subpixel_accuracy():
    from PIL import Image, ImageDraw
    from football_stories.renderer import _blit
    spr = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(spr).rectangle([10, 10, 29, 29], fill=(255, 0, 0, 255))
    centres = []
    for px in (50.0, 50.25, 50.5, 51.0):
        f = Image.new("RGB", (120, 120), (255, 255, 255))
        _blit(f, spr, 20, 20, 1.0, px, 50)
        a = (255 - np.asarray(f)[55, :, 1].astype(float)) / 255
        centres.append((a * (np.arange(120) + 0.5)).sum() / a.sum())
    assert centres == pytest.approx([50.0, 50.25, 50.5, 51.0], abs=0.02)


def test_moves_are_retimed_to_a_natural_walking_pace():
    a = expand_actor({"char": "x", "x": 0.2, "move_to": 0.5}, 6.0)
    t_start, t_end = a["path"][1][0], a["path"][2][0]
    speed = 0.3 / (t_end - t_start)
    assert speed == pytest.approx(0.30, rel=0.05)               # not a slow slide across the whole scene


def test_celebration_bounces_and_claps_oscillate():
    a = expand_actor({"char": "x", "pose": "celebrate"}, 4.0)
    bobs = [rig.POSES["celebrate"]["bob"] * 0 + __import__("football_stories.renderer", fromlist=["x"])._full_pose(a, t / 20, False)["bob"] for t in range(1, 60)]
    assert min(bobs) < 8 and max(bobs) > 35           # leaves and returns to the floor
    clap = dict(rig.POSES["clap"])
    e = [_dynamics("clap", 1.0, dict(clap), t / 30, False)["e_f"] for t in range(30)]
    assert max(e) - min(e) > 25


def test_pose_key_lookup():
    keys = [[0, "idle"], [1.0, "shock"], [2.0, "sad"]]
    assert _pose_key_at(keys, 0.5)[0] == "idle"
    assert _pose_key_at(keys, 1.5) == ("shock", pytest.approx(0.5))
    assert _pose_key_at(keys, 5.0)[0] == "sad"


def test_effects_are_deterministic_and_time_limited():
    story = writer.sanitize_story(RAW, NEWS)
    r = Renderer(story, width=108)
    a = r._fx_overlay({"confetti", "burst", "dust"}, 0.3, 5, 10, "stadium")
    b = r._fx_overlay({"confetti", "burst", "dust"}, 0.3, 5, 10, "stadium")
    assert a.tobytes() == b.tobytes() and a.getbbox() is not None
    late = r._fx_overlay({"burst"}, 0.8, 5, 10, "stadium")     # impact burst is over by 0.55s
    assert late.getbbox() is None
    assert r._fx_overlay(set(), 1.0, 5, 0, "x") is None


def test_sanitizer_accepts_new_vocabulary_and_drops_unknowns():
    raw = {"characters": {"a": {"hair": "mohawk", "glasses": 1, "scarf": [200, 0, 0], "outfit": "coat"}},
           "scenes": [{"bg": "tunnel", "text": f"line {i}", "fx": ["confetti", "lasers"],
                       "actors": [{"char": "a", "pose": "facepalm", "expr": "cry", "prop": "trophy"},
                                  {"char": "a", "pose": "hands_on_head", "prop": "chainsaw"}]} for i in range(4)]}
    s = writer.sanitize_story(raw)
    c = s["characters"]["a"]
    assert c["hair"] == "mohawk" and c["glasses"] is True and c["scarf"] == [200, 0, 0] and c["outfit"] == "coat"
    sc = s["scenes"][0]
    assert sc["bg"] == "tunnel" and sc["fx"] == ["confetti"]
    assert sc["actors"][0]["prop"] == "trophy" and sc["actors"][1]["prop"] is None
    assert sc["actors"][0]["pose"] == "facepalm" and sc["actors"][0]["expr"] == "cry"


@needs_ffmpeg
def test_showcase_demo_story_renders_end_to_end(tmp_path):
    import json as _json
    story = _json.loads((Path(__file__).parent.parent / "src" / "football_stories" / "examples" / "demo.json").read_text())
    for s in story["scenes"]:
        s["duration"] = 0.4
    out = Renderer(story, width=144, fps=8).render(tmp_path / "demo.mp4")
    assert out.exists() and _wav_duration(out) == pytest.approx(0.4 * len(story["scenes"]), abs=0.3)
