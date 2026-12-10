import json
import re
import shutil
from pathlib import Path

import pytest

from video_tools import assemble, beats, history, idea, music, qa, recipes, style_atlas, treatment, voice

EXAMPLE = Path(__file__).resolve().parents[1] / "docs" / "example_treatment.json"


@pytest.fixture
def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


# ── style atlas ──────────────────────────────────────────────────────────────
def test_suggestions_are_distinct_and_respect_recent_styles():
    recent = [{"medium": "ink wash", "hue": 100}, {"medium": "woodcut", "hue": 200}]
    for seed in range(25):
        opts = style_atlas.suggest(seed, recent, n=3)
        assert len({o["medium"] for o in opts}) == len(opts)
        for o in opts:
            assert o["medium"] not in ("ink wash", "woodcut")
            assert all(style_atlas._hue_gap(o["hue"], r["hue"]) >= style_atlas.HUE_GAP for r in recent)


def test_every_suggested_palette_is_readable():
    for seed in range(40):
        for o in style_atlas.suggest(seed, []):
            p = o["palette"]
            assert treatment.contrast(p["ink"], p["bg"]) >= 4.5
            assert treatment.contrast(p["accent"], p["bg"]) >= 3.0
            assert o["font_display"] in assemble.BUNDLED_FONTS and o["font_body"] in assemble.BUNDLED_FONTS


def test_fingerprint_conflicts_flag_repeated_medium_and_close_hue():
    fp = style_atlas.Fingerprint("ink wash", 100, "snappy", "Inter")
    assert style_atlas.conflicts(fp, [{"medium": "ink wash", "hue": 300}])
    assert style_atlas.conflicts(fp, [{"medium": "woodcut", "hue": 110}])
    assert not style_atlas.conflicts(fp, [{"medium": "woodcut", "hue": 250}])
    old = [{"medium": "x", "hue": 0}] * 5 + [{"medium": "ink wash", "hue": 300}]
    assert not style_atlas.conflicts(fp, old[:5] + [{"medium": "a", "hue": 250}] * 0)  # beyond the window


# ── history ──────────────────────────────────────────────────────────────────
def test_format_rotation_is_two_stories_to_one_explainer(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_HISTORY", str(tmp_path / "h.json"))
    seen = []
    for i in range(6):
        seen.append(history.next_format(history.load()))
        history.add({"title": f"t{i}", "style": {"medium": f"m{i}", "hue": i * 50}})
    assert seen == ["story", "story", "explainer", "story", "story", "explainer"]
    assert history.recent_titles(history.load())[0] == "t5"
    assert history.recent_styles(history.load())[0]["medium"] == "m5"


def test_idea_gather_uses_history_and_given_news(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_HISTORY", str(tmp_path / "h.json"))
    data = idea.gather(news=[{"title": "A", "summary": "s", "source": "x", "link": "l"}])
    assert data["format_due"] == "story" and data["news"][0]["title"] == "A"
    assert len(data["style_suggestions"]) >= 1 and "Inter" in data["bundled_fonts"]


# ── treatment validation ────────────────────────────────────────────────────
def test_example_treatment_is_valid(example):
    assert treatment.validate(example, []) == []


def test_validation_catches_common_director_mistakes(example):
    bad = json.loads(json.dumps(example))
    bad["style"]["palette"]["ink"] = bad["style"]["palette"]["bg"]
    bad["style"]["font_display"] = "Comic Sans"
    bad["scenes"][0]["id"] = "Bad Id"
    bad["scenes"] = bad["scenes"][:2]
    problems = " | ".join(treatment.validate(bad, []))
    assert "contrast" in problems and "bundled font" in problems and "scene ids" in problems and "need 4-10 scenes" in problems


def test_validation_rejects_a_repeated_style(example):
    recent = [{"medium": example["style"]["medium"], "hue": 10}]
    assert any("recently" in p for p in treatment.validate(example, recent))


# ── voice ───────────────────────────────────────────────────────────────────
def test_parse_words_handles_emphasis_and_punctuation():
    assert voice.parse_words("Clubs agreed *rules*, then *two big words* ended.") == [
        ("Clubs", False), ("agreed", False), ("rules,", True), ("then", False),
        ("two", True), ("big", True), ("words", True), ("ended.", False)]


def test_fit_word_times_uses_whisper_when_counts_match_else_spreads():
    assert voice.fit_word_times(2, [3, 3], [(0.1, 0.4), (0.5, 0.9)], 1.0) == [(0.1, 0.4), (0.5, 0.9)]
    spread = voice.fit_word_times(3, [3, 3, 3], [(0.2, 0.3)], 2.0)
    assert len(spread) == 3 and spread[0][0] == pytest.approx(0.2) and spread[1][0] == pytest.approx(spread[0][1])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
def test_voice_build_gives_monotonic_global_word_times(example, tmp_path):
    data = voice.build(example, tmp_path, voice.SilentBackend())
    t = 0.0
    for s in data["scenes"]:
        assert s["start"] == pytest.approx(t, abs=1e-3)
        starts = [w["start"] for w in s["words"]]
        assert starts == sorted(starts) and starts[0] >= s["start"] + voice.LEAD - 1e-3
        assert s["words"][-1]["end"] <= s["start"] + s["duration"] + 1e-3
        t += s["duration"]
    assert data["total"] == pytest.approx(t, abs=1e-2) and (tmp_path / "voiceover.wav").exists()


# ── music & beats ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("mood", list(music.MOODS))
def test_every_mood_makes_a_loop_of_the_right_length(mood):
    loop = music.music_loop(100, mood)
    assert len(loop) == pytest.approx(2 * 16 * (60 / 100 / 4) * music.SR, abs=music.SR * 0.01)
    assert abs(loop).max() <= 0.91 and abs(loop).max() > 0.3


def test_make_music_and_beat_grid(tmp_path):
    wav = music.make_music(tmp_path / "m.wav", 6.0, 120, "uplift")
    grid = beats.write(wav, tmp_path / "b.json", 120, 6.0)
    assert grid["beats"][1] - grid["beats"][0] == pytest.approx(0.5, abs=0.06)
    assert json.loads((tmp_path / "b.json").read_text())["bpm"] > 0
    assert beats.nearest_beat([0.0, 0.5, 1.0], 0.62) == 0.5


# ── captions & assembly ─────────────────────────────────────────────────────
def _words(spec):
    return [{"text": t, "emph": False, "start": a, "end": b} for t, a, b in spec]


def test_caption_groups_break_on_sentences_pauses_and_limits():
    w = _words([("a", 0, .2), ("b", .2, .4), ("c.", .4, .6), ("d", .7, .9), ("e", 1.5, 1.7), ("f", 1.7, 1.9)])
    assert [[x["text"] for x in g] for g in assemble.group_words(w, 3)] == [["a", "b", "c."], ["d"], ["e", "f"]]


def test_caption_groups_never_overlap_in_time(example, tmp_path):
    data = voice.build(example, tmp_path, voice.SilentBackend()) if shutil.which("ffmpeg") else None
    if data is None:
        pytest.skip("ffmpeg required")
    html = assemble.captions_html(data, example["style"])
    spans = [(float(a), float(a) + float(b)) for a, b in re.findall(r'class="cg clip" id="cg\d+" data-start="([\d.]+)" data-duration="([\d.]+)"', html)]
    assert len(spans) > 5
    for (a0, a1), (b0, b1) in zip(spans, spans[1:]):
        assert b0 >= a1 - 1e-6
    assert f"top:{assemble.CAPTION_TOP}px" in html and assemble.CAPTION_TOP + assemble.CAPTION_H <= 1248


def test_unknown_fonts_fall_back_to_bundled_ones():
    assert assemble.font_or_default("Comic Sans", "Inter") == "Inter"
    assert assemble.font_or_default("Oswald", "Inter") == "Oswald"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
def test_assemble_needs_every_scene_then_writes_root_with_named_audio(example, tmp_path):
    build = tmp_path / "build"
    vdata = voice.build(example, build, voice.SilentBackend())
    music.make_music(build / "music.wav", vdata["total"], 108, "funk")
    grid = beats.write(build / "music.wav", build / "beats.json", 108, vdata["total"])
    (tmp_path / "compositions").mkdir()
    with pytest.raises(FileNotFoundError):
        assemble.assemble(tmp_path, example, vdata, grid, build)
    cards = recipes.load_cards()
    for s in example["scenes"]:
        _, text = recipes.fallback_scene(cards, s, next(v["duration"] for v in vdata["scenes"] if v["id"] == s["id"]))
        (tmp_path / "compositions" / f"{s['id']}.html").write_text(text)
    root = assemble.assemble(tmp_path, example, vdata, grid, build).read_text()
    for audio_id in ("voice", "music"):
        assert f'<audio id="{audio_id}"' in root
    assert root.count('data-composition-src="compositions/') == len(example["scenes"]) + 1     # scenes + captions
    assert "assets/vendor/gsap.min.js" in root and "cdn." not in root                          # no network at render time
    assert f'data-duration="{vdata["total"]:.3f}"' in root


# ── recipe cards ────────────────────────────────────────────────────────────
def test_all_cards_load_and_fill_without_leftover_placeholders():
    cards = recipes.load_cards()
    assert {"kinetic-headline", "big-number", "versus-split", "quote-card", "pitch-arrow"} <= set(cards)
    fields = {"headline": "Goal of the year", "number": 12345, "label": "x", "a": "A", "b": "B", "quote": "q",
              "from_x": 20, "from_y": 80, "to_x": 70, "to_y": 20}
    for name, card in cards.items():
        out = recipes.fill(card, "sc1", 4.0, fields, "Some narration.")
        assert "{{" not in out and "}}" not in out, name
        assert 'data-composition-id="sc1"' in out and 'window.__timelines["sc1"]' in out
        assert "Math.random" not in out and "Date.now" not in out


def test_cards_obey_the_hyperframes_contract():
    for name, card in recipes.load_cards().items():
        t = card.template
        assert t.lstrip().startswith("<template>") and t.rstrip().endswith("</template>"), name
        assert "repeat: -1" not in t and "visibility" not in re.sub(r"tl\.set", "", t), name


def test_fallback_scene_defaults_to_a_headline():
    cards = recipes.load_cards()
    name, html = recipes.fallback_scene(cards, {"id": "x1", "text": "Late winner stuns the league tonight today"}, 3.0)
    assert name == "kinetic-headline" and "LATE" in html.upper() and 'id="x1-w0"' in html


# ── qa ──────────────────────────────────────────────────────────────────────
def test_cut_beat_offsets():
    v = {"scenes": [{"start": 0}, {"start": 2.1}, {"start": 4.4}]}
    assert qa.cut_beat_errors(v, [0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]) == [0.1, 0.1]


def test_history_roundtrip_through_data_branch(tmp_path, monkeypatch):
    import subprocess
    from video_tools import history as h
    bare = tmp_path / "bare.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", str(work)], check=True)
    subprocess.run(["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    subprocess.run(["git", "-C", str(work), "remote", "add", "origin", str(bare)], check=True)
    monkeypatch.chdir(work)
    p = work / "video_history.json"
    assert h.pull(p) is False
    h.add({"title": "one"}, p)
    assert h.push(p) is True
    p.unlink()
    assert h.pull(p) is True and h.load(p)[0]["title"] == "one"
