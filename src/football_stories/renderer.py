"""Story JSON -> animated MP4.

Design rules (borrowed from code-rendered film practice):
* Every frame is a pure function of time `t`, so any frame can be rendered alone and in any order.
* One world->screen mapping drives the camera, the parallax background, sprites, ball and shake.
* Poses are keyframed with anticipation, overshoot and follow-through; they are never switched.
* Characters move at the full frame rate (optionally "on twos" via story["character_fps"]).
"""
from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .backgrounds import TINTS, render_background
from .captions import build_chunks, draw_caption
from .rig import POSES, Style, draw_character, ease, lerp_pose

WORDS_PER_SECOND = 2.7
POSE_TRANSITION = 0.42
TRANSITION_SECONDS = 0.3
STRIDE = 470.0      # logical units covered per full gait cycle
RUN_SPEED = 0.33    # world-widths per second above which a character runs


def _style_from_dict(d: dict) -> Style:
    d = dict(d)
    for key in ("primary", "secondary", "hair_color", "boots", "scarf"):
        if d.get(key) is not None:
            d[key] = tuple(d[key])
    return Style(**d)


def estimate_duration(text: str) -> float:
    n = len(text.split())
    return max(2.0, n / WORDS_PER_SECOND + 0.7)


# ── easing / keyframes ───────────────────────────────────────────────────────
def ease_out_back(k: float, c: float = 1.9) -> float:
    k = max(0.0, min(1.0, k)) - 1
    return 1 + (c + 1) * k ** 3 + c * k ** 2


def anticipate(k: float) -> float:
    """0 -> small dip the wrong way (anticipation) -> overshoot past 1 -> settle at 1."""
    if k <= 0:
        return 0.0
    if k >= 1:
        return 1.0
    pre = 0.16
    if k < pre:
        return -0.10 * ease(k / pre)
    return -0.10 + 1.10 * ease_out_back((k - pre) / (1 - pre), 1.3)


def _interp(keys: list, t: float) -> float:
    """Smooth interpolation over [[time, value], ...]."""
    if not keys:
        return 0.5
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            k = ease((t - t0) / max(t1 - t0, 1e-6))
            return v0 + (v1 - v0) * k
    return keys[-1][1]


def _pose_at(keys: list, t: float) -> dict:
    keys = sorted(keys or [[0, "idle"]], key=lambda k: k[0])
    prev = POSES[keys[0][1]]
    cur = prev
    for kt, name in keys[1:]:
        if t < kt:
            break
        tgt = POSES[name]
        cur = lerp_pose(prev, tgt, anticipate((t - kt) / POSE_TRANSITION))
        prev = tgt
    return dict(cur)


def _expr_at(keys: list, t: float) -> str:
    cur = "neutral"
    for kt, name in sorted(keys or [[0, "neutral"]], key=lambda k: k[0]):
        if t >= kt:
            cur = name
    return cur


def _actor_pose(a: dict, t: float) -> dict:
    """Overlapping action: arms trail the body slightly, the head trails the arms."""
    pose = _pose_at(a["poses"], t)
    arms = _pose_at(a["poses"], t - 0.06)
    head = _pose_at(a["poses"], t - 0.12)
    for k in ("a_f", "e_f", "a_b", "e_b"):
        pose[k] = arms[k]
    pose["tilt"] = head["tilt"]
    return pose


def _pose_key_at(keys: list, t: float) -> tuple[str, float]:
    """Name of the pose key currently active and how long ago it started."""
    cur, since = "idle", t
    for kt, name in sorted(keys or [[0, "idle"]], key=lambda k: k[0]):
        if t >= kt:
            cur, since = name, t - kt
    return cur, since


def _dynamics(name: str, since: float, pose: dict, t: float, talk: bool) -> dict:
    """Looping motion layered on top of a held pose (clapping, bouncing, waving, trembling...)."""
    w = ease(since / 0.35)
    sn = math.sin
    if name == "clap":
        pose["e_f"] += 18 * w * sn(t * 17)
        pose["e_b"] -= 18 * w * sn(t * 17)
    elif name == "cheer":
        pose["a_f"] += 14 * w * sn(t * 9)
        pose["bob"] += 5 * w * abs(sn(t * 9))
    elif name == "wave":
        pose["e_f"] += 30 * w * sn(t * 11)
    elif name == "laugh":
        pose["bob"] += 8 * w * abs(sn(t * 16))
        pose["lean"] += 4 * w * sn(t * 16)
        pose["tilt"] += 3 * w * sn(t * 16 + 1)
    elif name == "celebrate":
        pose["bob"] = pose["bob"] * (0.12 + 0.88 * abs(sn(t * 6.2))) if w > 0 else pose["bob"]
    elif name == "cry":
        pose["bob"] += 3 * w * abs(sn(t * 18))
        pose["tilt"] += 3 * w * sn(t * 12)
    elif name == "despair":
        pose["lean"] += 3 * w * sn(t * 2.2)
    elif name == "angry":
        pose["lean"] += 2 * w * sn(t * 24)
    elif name == "shock":
        pose["tilt"] += 7 * math.exp(-since * 7) * sn(t * 42)            # startled jolt
        pose["bob"] += 14 * math.exp(-since * 10)
    elif talk and name in ("idle", "talk", "point", "shrug"):
        pose["a_f"] += 9 * sn(t * 5.1)                                      # gesture beats while speaking
        pose["e_f"] += 13 * sn(t * 4.3 + 1)
        pose["tilt"] += 2 * sn(t * 3.1)
    return pose


def _full_pose(a: dict, t: float, talk: bool) -> dict:
    pose = _actor_pose(a, t)
    name, since = _pose_key_at(a["poses"], t)
    return _dynamics(name, since, pose, t, talk)


def _gait(a: dict, W: int, scale_world: float) -> tuple[bool, bool, float]:
    """(moving, running, cycle rate rad/s) from the actor's average speed -- constant per scene so
    the walk cycle stays a pure function of time."""
    path = sorted(a.get("path", [[0, 0.5]]), key=lambda k: k[0])
    if len(path) < 2:
        return False, False, 0.0
    dist = sum(abs(b[1] - a_[1]) for a_, b in zip(path, path[1:]))
    span = max(path[-1][0] - path[0][0], 1e-3)
    speed = dist / span                                        # world-widths / second
    if speed < 0.02:
        return False, False, 0.0
    rate = 2 * math.pi * speed * W / (STRIDE * scale_world)    # stride-matched cycle
    running = speed > RUN_SPEED
    return True, running, (max(11.0, min(18.0, rate)) if running else max(6.0, min(14.0, rate)))


def _speaking(spec, t: float) -> bool:
    if spec is True:
        return True
    if not spec:
        return False
    return any(a <= t <= b for a, b in spec)


def expand_actor(a: dict, dur: float) -> dict:
    """Accept the compact format the story writer emits (x/move_to/pose/then_pose/expr/then_expr)
    and turn it into explicit keyframes.  Explicit keyframe lists (path/poses/expr) pass through."""
    a = dict(a)
    if "path" not in a:
        x = a.get("x", 0.5)
        mt = a.get("move_to")
        a["path"] = [[0, x], [max(0.3, dur * 0.85), mt]] if mt is not None else [[0, x]]
    if "poses" not in a:
        keys = [[0, a.get("pose", "idle")]]
        if a.get("then_pose"):
            keys.append([dur * 0.45, a["then_pose"]])
        a["poses"] = keys
    if isinstance(a.get("expr"), str) or "expr" not in a:
        keys = [[0, a.get("expr", "neutral")]]
        if a.get("then_expr"):
            keys.append([dur * 0.45, a["then_expr"]])
        a["expr"] = keys
    return a


# ── transitions between scenes ───────────────────────────────────────────────
def _smear(img: Image.Image, amount: float) -> Image.Image:
    """Cheap horizontal motion blur: squash the width, stretch it back."""
    if amount <= 0.02:
        return img
    w, h = img.size
    return img.resize((max(8, int(w * (1 - 0.88 * amount))), h), Image.BILINEAR).resize((w, h), Image.BILINEAR)


def apply_transition(kind: str, prev: Image.Image, cur: Image.Image, k: float) -> Image.Image:
    """k goes 0 -> 1 across the transition; returns the blended frame."""
    W, H = cur.size
    e = ease(k)
    if kind == "whip":     # old scene whips left, new one whips in from the right, both smeared
        blur = math.sin(math.pi * k)
        out = Image.new("RGB", (W, H))
        shift = int(e * W)
        out.paste(_smear(prev, blur), (-shift, 0))
        out.paste(_smear(cur, blur), (W - shift, 0))
        return out
    if kind == "flash":    # white flash that fades off the new scene
        a = max(0.0, 1 - k * 1.8) ** 1.5
        return Image.blend(cur, Image.new("RGB", (W, H), (255, 255, 255)), a)
    if kind == "iris":     # new scene opens through a growing circle
        r = e * math.hypot(W, H) * 0.55
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).ellipse([W / 2 - r, H * 0.55 - r, W / 2 + r, H * 0.55 + r], fill=255)
        out = prev.copy()
        out.paste(cur, (0, 0), mask)
        return out
    if kind == "zoom":     # old scene punches in and dissolves into the new one
        z = 1 + 0.6 * e
        cw, ch = W / z, H / z
        zoomed = prev.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        return Image.blend(zoomed, cur, e)
    return cur


class _Ball:
    @staticmethod
    def draw(frame: Image.Image, cx: float, cy: float, r: float, spin: float) -> None:
        ss = 3
        size = int(r * 2 * ss + 8)
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = size / 2
        R = r * ss
        d.ellipse([c - R, c - R, c + R, c + R], fill=(250, 250, 250, 255), outline=(22, 22, 28, 255), width=max(2, int(2 * ss)))
        for k in range(5):
            a = spin + k * 2 * math.pi / 5
            px, py = c + math.cos(a) * R * 0.62, c + math.sin(a) * R * 0.62
            d.ellipse([px - R * 0.2, py - R * 0.2, px + R * 0.2, py + R * 0.2], fill=(22, 22, 28, 255))
        d.regular_polygon((c, c, R * 0.3), 5, rotation=math.degrees(spin), fill=(22, 22, 28, 255))
        img = img.reduce(ss)
        frame.paste(img, (int(cx - img.width / 2), int(cy - img.height / 2)), img)


class Renderer:
    def __init__(self, story: dict, width: int = 1080, fps: int = 30):
        self.story = story
        self.W = width
        self.H = int(width * 16 / 9)
        self.u = width / 1080.0
        self.fps = fps
        self.cfps = float(story.get("character_fps", fps))   # default: full frame rate; set 12 for a choppy "on twos" look
        self.styles = {name: _style_from_dict(spec) for name, spec in story.get("characters", {}).items()}
        self._vignette = self._make_vignette()
        self.durations = [float(s.get("duration") or estimate_duration(s.get("text", ""))) for s in story["scenes"]]

    # ── helpers ──────────────────────────────────────────────────────────────
    def _make_vignette(self) -> np.ndarray:
        y, x = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        nx, ny = (x / self.W - 0.5) * 2, (y / self.H - 0.5) * 2
        v = 1 - 0.28 * np.clip(nx ** 2 * 0.6 + ny ** 2 * 0.7, 0, 1)
        return v[..., None]

    def _grade(self, img: Image.Image, tint: tuple) -> Image.Image:
        a = np.asarray(img, dtype=np.float32)
        a = a * np.array(tint, dtype=np.float32) * self._vignette
        a = 255 * np.clip(a / 255, 0, 1) ** 0.96
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")

    def _view(self, z: float, cx: float, cy: float, dx: float = 0.0, dy: float = 0.0):
        """Crop box (in world pixels) for zoom z centred on (cx, cy) fractions, clamped to the world."""
        W, H = self.W, self.H
        cw, ch = W / z, H / z
        ox = max(0.0, min(cx * W - cw / 2 + dx, W - cw))
        oy = max(0.0, min(cy * H - ch / 2 + dy, H - ch))
        return ox, oy, cw, ch

    # ── effects (all deterministic functions of time) ───────────────────────
    def _fx_overlay(self, kinds: set, t: float, seed: int, shake: float, bg_name: str) -> Image.Image | None:
        W, H, u = self.W, self.H, self.u
        if not kinds:
            return None
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        rng = np.random.default_rng(seed)
        if "dust" in kinds:
            for i in range(26):
                x0, y0, vx, vy, r, ph = rng.random(), rng.random(), rng.uniform(-0.02, 0.03), rng.uniform(-0.03, 0.0), rng.uniform(2, 5), rng.uniform(0, 6.28)
                x = ((x0 + vx * t) % 1.0) * W
                y = ((y0 + vy * t) % 1.0) * H
                a = int(40 + 50 * (0.5 + 0.5 * math.sin(t * 1.7 + ph)))
                rr = r * u
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 245, 220, a))
        if "confetti" in kinds:
            cols = [(240, 70, 80), (250, 205, 50), (70, 150, 240), (80, 210, 130), (255, 255, 255), (200, 100, 230)]
            for i in range(80):
                x0, sp, sw, ph, sz, spin = rng.random(), rng.uniform(380, 760), rng.uniform(20, 70), rng.uniform(0, 6.28), rng.uniform(9, 17), rng.uniform(4, 11)
                col = cols[i % len(cols)]
                delay = 0.1 + rng.random() * 0.5
                if t < delay:
                    continue
                y = ((t - delay) * sp * u) % (H + 160) - 80
                x = x0 * W + sw * u * math.sin(t * 3 + ph)
                ang = t * spin + ph
                w_, h_ = sz * u, sz * u * 0.55 * abs(math.cos(t * 5 + ph)) + 2
                ca, sa = math.cos(ang), math.sin(ang)
                pts = [(x + dx * ca - dy * sa, y + dx * sa + dy * ca) for dx, dy in ((-w_, -h_), (w_, -h_), (w_, h_), (-w_, h_))]
                d.polygon(pts, fill=col + (235,))
        if "burst" in kinds and t < 0.55:
            a = int(150 * (1 - t / 0.55))
            cx, cy = W / 2, H * 0.52
            n = 44
            for k in range(n):
                ang = 2 * math.pi * k / n + rng.uniform(-0.03, 0.03)
                r0 = W * (0.22 + 0.08 * rng.random()) * (1 + t)
                r1 = math.hypot(W, H)
                w_ = 0.022 + 0.02 * rng.random()
                d.polygon([(cx + math.cos(ang - w_) * r0, cy + math.sin(ang - w_) * r0), (cx + math.cos(ang + w_) * r0, cy + math.sin(ang + w_) * r0),
                           (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)], fill=(255, 255, 255, a))
        if "flashes" in kinds:
            times = sorted(rng.uniform(0.2, 40, size=60).tolist()) if False else [0.35 * k + rng.uniform(0, 0.25) for k in range(80)]
            best = 0.0
            for tf in times:
                if tf <= t:
                    best = max(best, math.exp(-(t - tf) * 14))
            if best > 0.02:
                d.rectangle([0, 0, W, H], fill=(255, 255, 255, int(120 * best)))
                for k in range(3):   # little camera-flash stars
                    x, y = rng.random() * W, (0.15 + 0.5 * rng.random()) * H
                    r = (14 + 30 * best) * u
                    d.polygon([(x, y - r), (x + r * 0.25, y - r * 0.25), (x + r, y), (x + r * 0.25, y + r * 0.25), (x, y + r), (x - r * 0.25, y + r * 0.25), (x - r, y), (x - r * 0.25, y - r * 0.25)],
                              fill=(255, 255, 240, int(255 * best)))
        return ov

    # ── a single scene ───────────────────────────────────────────────────────
    def scene_frames(self, idx: int):
        scene = self.story["scenes"][idx]
        dur = self.durations[idx]
        W, H, u = self.W, self.H, self.u
        bg_name = scene.get("bg", "room")
        bg, ground, crowd, fgl = render_background(bg_name, W, H, seed=idx * 13 + 5)
        tint = TINTS.get(scene.get("tint", "none"), TINTS["none"])
        cam = scene.get("camera", {})
        z0, z1 = cam.get("zoom_from", 1.0), cam.get("zoom_to", 1.07)
        fx0, fx1 = cam.get("fx_from", cam.get("fx", 0.5)), cam.get("fx_to", cam.get("fx", 0.5))
        fy = cam.get("fy", 0.55)
        follow = cam.get("follow")
        shake = cam.get("shake", 0.0)
        pop = scene.get("pop", True)

        actors = [expand_actor(a, dur) for a in scene.get("actors", [])]
        facing = [a.get("face", 1) for a in actors]
        gaits = [_gait(a, W, a.get("scale", 1.4) * u) for a in actors]
        celebrating = any("celebrate" in [p[1] for p in a["poses"]] for a in actors)
        excite = 1.0 + 2.2 * (shake > 0) + (1.0 if celebrating else 0.0)

        # effects: explicit list from the story, plus sensible automatic ones
        fx = set(scene.get("fx") or [])
        if celebrating:
            fx.add("confetti")
        if shake > 0:
            fx.add("burst")
        if bg_name in ("press_room",):
            fx.add("flashes")
        if bg_name in ("room", "living_room", "locker", "tunnel", "press_room"):
            fx.add("dust")
        fx_seed = idx * 101 + 7

        text = scene.get("text", "")
        lead, tail = 0.12, 0.25
        chunks = build_chunks(text, lead, max(lead + 0.5, dur - tail), max_words=scene.get("caption_words", 3),
                              word_times=scene.get("word_times")) if text else []
        mouth_env = scene.get("mouth")
        mouth_hz = float(scene.get("mouth_hz", 30))

        n = max(1, round(dur * self.fps))
        for i in range(n):
            t = i / self.fps
            tc = math.floor(t * self.cfps + 1e-6) / self.cfps if self.cfps < self.fps else t   # optional "on twos"
            k = i / max(n - 1, 1)

            # ── camera: smooth every frame, with a whisper of handheld drift ──
            z = z0 + (z1 - z0) * ease(k) if cam.get("ease", True) else z0 + (z1 - z0) * k
            if pop:
                z *= 1 + 0.07 * (1 - ease(t / 0.22))
            z = max(z, 1.0)
            cx = fx0 + (fx1 - fx0) * ease(k)
            if follow is not None and follow < len(actors):
                cx = 0.5 * cx + 0.5 * _interp(actors[follow]["path"], t)
            dx = 3.0 * u * math.sin(t * 0.7) + 1.5 * u * math.sin(t * 1.9 + 1)
            dy = 2.5 * u * math.sin(t * 0.9 + 1) + 1.2 * u * math.sin(t * 2.3)
            if shake:
                amp = shake * u * math.exp(-t * 6)
                dx += amp * math.sin(t * 70)
                dy += amp * math.cos(t * 83)
            ox, oy, cw, ch = self._view(z, cx, fy, dx, dy)

            # ── parallax: background moves least, foreground set-dressing moves most ──
            zb = 1 + (z - 1) * 0.55
            world = bg.copy()
            for r, (strip, ry) in enumerate(crowd):
                bob = excite * (3 + 1.5 * r) * u * 0.5 * abs(math.sin(t * (5 + 0.7 * r) + r * 1.3))
                world.paste(strip, (0, int(ry - bob)), strip)
            bx, by, bw, bh = self._view(zb, cx, fy, dx * 0.55, dy * 0.55)
            frame = world.resize((W, H), Image.BICUBIC, box=(bx, by, min(bx + bw, W), min(by + bh, H)))

            def to_screen(wx, wy):
                return (wx - ox) * z, (wy - oy) * z

            # ── characters (drawn at screen scale so they stay sharp) ──
            order = sorted(range(len(actors)), key=lambda q: actors[q].get("depth", 0))
            for q in order:
                a = actors[q]
                style = self.styles[a["char"]]
                path = a.get("path", [[0, 0.5]])
                x = _interp(path, tc)
                vx = (_interp(path, tc + 0.05) - _interp(path, tc - 0.05)) / 0.1
                moving, running, rate = gaits[q]
                moving = moving and abs(vx) > 0.02
                if moving and "face" not in a:
                    facing[q] = 1 if vx > 0 else -1

                talk = _speaking(a.get("speaking"), t)
                pose = _full_pose(a, tc, talk and not moving)
                if moving:
                    p = tc * rate
                    amp = 52 if running else 32
                    kn = 70 if running else 38
                    pose.update(
                        h_f=amp * math.sin(p), h_b=-amp * math.sin(p),
                        k_f=kn * max(0.0, math.cos(p)), k_b=kn * max(0.0, -math.cos(p)),
                        a_f=-(60 if running else 30) * math.sin(p), a_b=(60 if running else 30) * math.sin(p),
                        e_f=(85 if running else 22), e_b=(85 if running else 22),
                        lean=14 if running else 5, bob=(12 * abs(math.sin(p)) if running else 0),
                    )
                    bob_v = 0.0
                else:
                    bob_v = (_full_pose(a, tc + 0.03, talk)["bob"] - _full_pose(a, tc - 0.03, talk)["bob"]) / 0.06

                speaking = talk and not moving
                m = None
                if speaking and mouth_env:
                    m = mouth_env[min(len(mouth_env) - 1, int(t * mouth_hz))]
                prop = a.get("prop")
                if isinstance(prop, str):
                    prop = {"type": prop, "hand": "f"}
                scale = a.get("scale", 1.4) * u * z
                img, fx_, fy_ = draw_character(style, pose, _expr_at(a.get("expr"), tc), speaking, tc, facing[q], scale, m, prop)

                # squash & stretch from vertical velocity (jumps / landings)
                sy = 1 + max(-0.10, min(0.14, bob_v * 0.0009))
                if abs(sy - 1) > 0.012:
                    sx = 1 / sy
                    img = img.resize((int(img.width * sx), int(img.height * sy)), Image.BILINEAR)
                    fx_, fy_ = int(fx_ * sx), int(fy_ * sy)

                gy = ground + a.get("depth", 0) * 0.02
                sx_, sy_ = to_screen(x * W, gy * H)
                frame.paste(img, (int(sx_ - fx_), int(sy_ - fy_)), img)

            ball = scene.get("ball")
            if ball:
                bxp = _interp([[p[0], p[1]] for p in ball["path"]], t)
                byp = _interp([[p[0], p[2]] for p in ball["path"]], t)
                r_world = 34 * u * ball.get("size", 1.0)
                x0, y0 = ball["path"][0][1], ball["path"][0][2]
                spin = math.hypot((bxp - x0) * W, (byp - y0) * H) / r_world      # roll: distance / radius
                bsx, bsy = to_screen(bxp * W, byp * H)
                _Ball.draw(frame, bsx, bsy, r_world * z, spin)

            # foreground set-dressing slides past faster than the characters
            if fgl is not None and fgl.getbbox():
                zf = 1 + (z - 1) * 1.6
                fx_, fy2, fw, fh = self._view(zf, cx, fy, dx * 1.5, dy * 1.5)
                fgc = fgl.resize((W, H), Image.BICUBIC, box=(fx_, fy2, min(fx_ + fw, W), min(fy2 + fh, H)))
                frame.paste(fgc, (0, 0), fgc)

            frame = self._grade(frame, tint)
            ov = self._fx_overlay(fx, t, fx_seed, shake, bg_name)
            if ov is not None:
                frame.paste(ov, (0, 0), ov)
            for c in chunks:
                if c.start <= t < c.end or (c is chunks[-1] and t >= c.start):
                    draw_caption(frame, c, t)
                    break
            yield frame

    def render_still(self, scene_idx: int, t: float, path: Path) -> None:
        target = int(t * self.fps)
        for i, frame in enumerate(self.scene_frames(scene_idx)):
            if i >= target:
                frame.save(path)
                return

    # ── whole video ──────────────────────────────────────────────────────────
    def _audio_args(self, voice, music, sfx, n_in):
        """Build FFmpeg inputs + filter graph: voice on top, music ducked under it, sfx over all."""
        inputs, labels = [], {}
        for name, path, loop in (("v", voice, False), ("m", music, True), ("s", sfx, False)):
            if path:
                inputs += (["-stream_loop", "-1"] if loop else []) + ["-i", str(path)]
                labels[name] = n_in
                n_in += 1
        if not labels:
            return None, inputs, n_in
        fmt = "aresample=44100,aformat=sample_fmts=fltp:channel_layouts=mono"
        f = []
        for name, i in labels.items():
            f.append(f"[{i}:a]{fmt}[{name}0]")
        mix = []
        if "m" in labels:
            if "v" in labels:
                f.append("[v0]asplit=2[vo][vsc]")
                f.append("[m0]volume=0.5[mq]")
                f.append("[mq][vsc]sidechaincompress=threshold=0.015:ratio=12:attack=15:release=350[md]")
                mix += ["[vo]", "[md]"]
            else:
                f.append("[m0]volume=0.5[md]")
                mix.append("[md]")
        elif "v" in labels:
            mix.append("[v0]")
        if "s" in labels:
            f.append("[s0]volume=0.8[sq]")
            mix.append("[sq]")
        f.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:dropout_transition=0:normalize=0,"
                 "loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        return ";".join(f), inputs, n_in

    def render(self, out_path: Path, voice: Path | None = None, music: Path | None = None,
               sfx: Path | None = None) -> Path:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on PATH")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        total = sum(self.durations)

        cmd = [ffmpeg, "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.W}x{self.H}", "-r", str(self.fps), "-i", "-"]
        filt, inputs, n_in = self._audio_args(voice, music, sfx, 1)
        cmd += inputs
        if filt:
            cmd += ["-filter_complex", filt, "-map", "0:v", "-map", "[a]"]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", f"{n_in}:a"]
        cmd += ["-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out_path)]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        prev_last = None
        try:
            for idx, scene in enumerate(self.story["scenes"]):
                print(f"  scene {idx + 1}/{len(self.story['scenes'])} ({self.durations[idx]:.1f}s)", flush=True)
                kind = scene.get("transition", "cut") if idx > 0 else "cut"
                n_tr = int(TRANSITION_SECONDS * self.fps) if kind != "cut" else 0
                frame = None
                for j, frame in enumerate(self.scene_frames(idx)):
                    out = apply_transition(kind, prev_last, frame, (j + 1) / n_tr) if (prev_last is not None and j < n_tr) else frame
                    proc.stdin.write(out.tobytes())
                prev_last = frame
        finally:
            proc.stdin.close()
            rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed with exit code {rc}")
        return out_path
