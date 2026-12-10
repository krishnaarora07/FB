import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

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
    assert a["path"][0] == [0, 0.2] and a["path"][1][1] == 0.7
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
