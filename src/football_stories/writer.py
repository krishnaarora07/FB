"""Turn real football news into an animated-story JSON using the existing Gemini setup."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from football_pipeline.clients.gemini_client import _parse_jsonish
from football_pipeline.config import Settings

from .backgrounds import BACKGROUNDS, TINTS
from .rig import EXPRESSIONS, HAIRS, HATS, OUTFITS, POSES, PROPS, SKIN

# Same free-tier fallback chain the daily pipeline uses.
FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]

HISTORY_FILE = Path("story_history.json")
MAX_SCENES, MIN_SCENES, MAX_WORDS_PER_SCENE = 9, 4, 26
FX = ("confetti", "dust", "burst", "flashes")


def load_history(path: Path = HISTORY_FILE) -> list[str]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_history(title: str, path: Path = HISTORY_FILE) -> None:
    hist = load_history(path)
    hist.append(title)
    path.write_text(json.dumps(hist[-60:], indent=2, ensure_ascii=False), encoding="utf-8")


def build_prompt(news: list, history: list[str], target_seconds: int) -> str:
    items = "\n".join(
        f"{i + 1}. [{n.source}] {n.title} — {(n.description or '')[:280]}" for i, n in enumerate(news[:14])
    )
    done = "\n".join(f"- {h}" for h in history[-25:]) or "(none yet)"
    return f"""You write scripts for viral animated football story Shorts: simple 2D cartoon characters acting out a TRUE story while a narrator tells it.

LIVE NEWS FEED (the only source of facts you may use):
{items}

STORIES ALREADY MADE (do NOT repeat):
{done}

TASK: Pick the single most dramatic, emotional or surprising story from the feed and tell it as a ~{target_seconds}-second animated story.
RULES:
- Use ONLY facts present in the feed item you pick. Never invent quotes, scores, fees or events. Transfer gossip must be hedged ("reportedly", "according to...").
- Scene 1 is a hook that makes people stay. The final scene echoes the hook so the video loops.
- Short, punchy, spoken sentences. Mark 1-2 power words per scene like *this*.
- Characters are generic cartoon people (e.g. "the striker", "the manager", "the fans"), never likenesses of real people. Real names may appear in narration text.
- {MIN_SCENES}-{MAX_SCENES} scenes, each narration line at most {MAX_WORDS_PER_SCENE} words.

Return ONLY JSON:
{{
  "source_headline": "EXACT headline you picked from the feed",
  "title": "short internal title",
  "youtube_title": "catchy title under 90 chars",
  "youtube_description": "2 sentences",
  "hashtags": ["#Football", "..."],
  "characters": {{
    "<id>": {{"skin": "{'|'.join(SKIN)}", "outfit": "{'|'.join(OUTFITS)}", "primary": [r,g,b], "secondary": [r,g,b], "hat": "{'|'.join(HATS)}", "hair": "{'|'.join(HAIRS)}", "number": "optional jersey number",
              "glasses": false, "mustache": false, "beard": false, "scarf": null, "armband": false, "gloves": false}}
  }},
  "scenes": [
    {{
      "bg": "{'|'.join(BACKGROUNDS)}",
      "tint": "{'|'.join(TINTS)}",
      "text": "narration spoken in this scene",
      "impact": false,
      "actors": [
        {{"char": "<id>", "x": 0.5, "move_to": null, "face": 1,
          "pose": "{'|'.join(POSES)}", "then_pose": null,
          "expr": "{'|'.join(EXPRESSIONS)}", "then_expr": null, "speaking": false,
          "prop": null}}
      ],
      "fx": []
    }}
  ]
}}
"prop" may be one of: {'|'.join(PROPS)} (e.g. trophy for a title win, newspaper for a headline, card_red for a sending-off, microphone for an interview, megaphone for fans, phone for a call) or null. "fx" may include: {', '.join(FX)}.
Pick poses and expressions that match the emotion of the line (despair/hands_on_head for a miss, laugh, think, facepalm, clap, cheer, run when someone sprints). Set the scene (bg) to fit the story: stadium, tunnel, locker, training, press_room, living_room (fans watching), street, room.
Use at most 3 characters, 1-2 actors per scene (x between 0.2 and 0.8, face is 1 or -1), "impact": true on the 1-2 most shocking scenes."""


def _generate_once(client, gt, genai, model: str, prompt: str, dead: set[str]) -> str | None:
    """One model, with retries on transient errors.  Returns None if the model is unusable."""
    for retry in range(3):
        try:
            print(f"  Gemini model: {model}", flush=True)
            resp = client.models.generate_content(
                model=model, contents=prompt,
                config=gt.GenerateContentConfig(temperature=0.7, top_p=0.9, response_mime_type="application/json"),
            )
            return resp.text or ""
        except genai.errors.APIError as exc:
            code = getattr(exc, "code", 500)
            if code in (404, 429):  # missing or out of free quota: skip for the rest of the run
                dead.add(model)
                return None
            if code in (500, 502, 503, 504):
                time.sleep(min(10, 5 * (retry + 1)))
                continue
            raise
    return None


def _call_gemini(settings: Settings, prompt: str) -> dict:
    api_key = settings.require(settings.gemini_api_key, "GEMINI_API_KEY or GOOGLE_API_KEY")
    from google import genai
    from google.genai import types as gt

    client = genai.Client(api_key=api_key)
    chain = FALLBACK_MODELS if settings.gemini_model in FALLBACK_MODELS else [settings.gemini_model] + FALLBACK_MODELS
    dead: set[str] = set()
    last_err: Exception | None = None
    for _ in range(3):  # re-ask if the JSON is unusable
        for model in chain:
            if model in dead:
                continue
            text = _generate_once(client, gt, genai, model, prompt, dead)
            if text is None:
                continue
            try:
                return _parse_jsonish(text)
            except json.JSONDecodeError as exc:
                last_err = exc
                break
    raise RuntimeError(f"Gemini could not produce a usable story: {last_err or 'all models unavailable'}")


# ── Validation: never trust model output, the renderer must not crash on it ─────────────
def _rgb(v, default):
    try:
        r, g, b = (max(0, min(255, int(x))) for x in v)
        return [r, g, b]
    except Exception:
        return list(default)


def _pick(value, allowed, default):
    return value if value in allowed else default


def _num(value, lo, hi, default):
    try:
        return max(lo, min(hi, float(value)))
    except (TypeError, ValueError):
        return default


def sanitize_story(raw: dict, news: list | None = None) -> dict:
    """Coerce a model-written story into the exact shape/values the renderer supports."""
    if not isinstance(raw, dict):
        raise ValueError("Story is not a JSON object")

    characters: dict[str, dict] = {}
    for cid, spec in list((raw.get("characters") or {}).items())[:3]:
        spec = spec if isinstance(spec, dict) else {}
        characters[str(cid)] = {
            "skin": _pick(spec.get("skin"), SKIN, "pale"),
            "outfit": _pick(spec.get("outfit"), OUTFITS, "casual"),
            "primary": _rgb(spec.get("primary"), (90, 110, 160)),
            "secondary": _rgb(spec.get("secondary"), (240, 240, 240)),
            "hat": _pick(spec.get("hat"), HATS, "none"),
            "hair": _pick(spec.get("hair"), HAIRS, "short"),
            "number": str(spec.get("number") or "")[:2],
            "glasses": bool(spec.get("glasses")), "mustache": bool(spec.get("mustache")),
            "beard": bool(spec.get("beard")), "armband": bool(spec.get("armband")), "gloves": bool(spec.get("gloves")),
            "scarf": _rgb(spec.get("scarf"), (200, 40, 40)) if spec.get("scarf") else None,
        }
    if not characters:
        characters["hero"] = {"skin": "tan", "outfit": "jersey", "primary": [0, 90, 160], "secondary": [240, 240, 240],
                              "hat": "none", "hair": "short", "number": "10"}
    cids = list(characters)

    scenes = []
    for sc in (raw.get("scenes") or [])[:MAX_SCENES]:
        if not isinstance(sc, dict):
            continue
        words = str(sc.get("text") or "").split()
        if not words:
            continue
        text = " ".join(words[:MAX_WORDS_PER_SCENE])
        actors = []
        for a in (sc.get("actors") or [])[:2]:
            if not isinstance(a, dict):
                continue
            cid = a.get("char") if a.get("char") in characters else cids[0]
            mt = a.get("move_to")
            actors.append({
                "char": cid,
                "x": _num(a.get("x"), 0.15, 0.85, 0.5),
                "move_to": None if mt is None else _num(mt, 0.15, 0.85, 0.5),
                "face": 1 if _num(a.get("face"), -1, 1, 1) >= 0 else -1,
                "pose": _pick(a.get("pose"), POSES, "idle"),
                "then_pose": a.get("then_pose") if a.get("then_pose") in POSES else None,
                "expr": _pick(a.get("expr"), EXPRESSIONS, "neutral"),
                "then_expr": a.get("then_expr") if a.get("then_expr") in EXPRESSIONS else None,
                "speaking": bool(a.get("speaking", False)),
                "prop": a.get("prop") if a.get("prop") in PROPS else None,
            })
        if not actors:
            actors = [{"char": cids[0], "x": 0.5, "move_to": None, "face": 1, "pose": "talk", "then_pose": None,
                       "expr": "neutral", "then_expr": None, "speaking": True}]
        if not any(a["speaking"] for a in actors):
            actors[0]["speaking"] = True  # someone must visibly talk
        impact = bool(sc.get("impact"))
        n_scene = len(scenes)
        scenes.append({
            "transition": "cut" if n_scene == 0 else ("flash" if impact else TRANSITIONS[n_scene % len(TRANSITIONS)]),
            "bg": _pick(sc.get("bg"), BACKGROUNDS, "stadium"),
            "tint": _pick(sc.get("tint"), TINTS, "none"),
            "text": text,
            "actors": actors,
            "fx": [f for f in (sc.get("fx") or []) if f in FX][:3],
            "camera": camera_for(n_scene, impact),
        })
    if len(scenes) < MIN_SCENES:
        raise ValueError(f"Story has only {len(scenes)} usable scenes (need {MIN_SCENES}+)")

    title = str(raw.get("title") or raw.get("youtube_title") or "Football story")[:120]
    tags = [("#" + str(t).lstrip("#").replace(" ", ""))[:30] for t in (raw.get("hashtags") or [])][:8]
    story = {
        "title": title,
        "source_headline": str(raw.get("source_headline") or ""),
        "youtube_title": str(raw.get("youtube_title") or title)[:95],
        "youtube_description": str(raw.get("youtube_description") or "")[:600],
        "hashtags": tags or ["#Football", "#Soccer", "#Shorts"],
        "characters": characters,
        "scenes": scenes,
    }
    if news is not None:
        story["citation_ok"] = _citation_ok(story["source_headline"], news)
    return story


TRANSITIONS = ("whip", "iris", "zoom", "whip")


def camera_for(n: int, impact: bool) -> dict:
    """Vary the camera: push in, pull back, pan, follow, so no two neighbouring scenes feel alike."""
    if impact:
        return {"zoom_from": 1.0, "zoom_to": 1.12, "fy": 0.6, "shake": 10}
    return [
        {"zoom_from": 1.0, "zoom_to": 1.08, "fy": 0.6},                                         # push in
        {"zoom_from": 1.12, "zoom_to": 1.0, "fy": 0.6},                                         # pull back
        {"zoom_from": 1.06, "zoom_to": 1.06, "fx_from": 0.4, "fx_to": 0.6, "fy": 0.6},          # slow pan
        {"zoom_from": 1.04, "zoom_to": 1.12, "fy": 0.6, "follow": 0},                           # follow the lead
    ][n % 4]


def _citation_ok(headline: str, news: list) -> bool:
    key = headline.lower().split()[:4]
    if not key:
        return False
    return any(all(w in n.title.lower() for w in key) for n in news)


def write_story(settings: Settings, news: list, history: list[str], target_seconds: int = 40) -> dict:
    raw = _call_gemini(settings, build_prompt(news, history, target_seconds))
    story = sanitize_story(raw, news)
    if not story["citation_ok"]:
        print("  WARNING: cited headline not found in the news feed (possible hallucination).", flush=True)
    return story


def narration(story: dict) -> str:
    return " ".join(re.sub(r"\*", "", s["text"]) for s in story["scenes"])
