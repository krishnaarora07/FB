"""Story JSON -> animated MP4.  Frames are drawn with Pillow and piped straight into FFmpeg."""
from __future__ import annotations

import math
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .backgrounds import TINTS, render_background
from .captions import build_chunks, draw_caption
from .rig import POSES, Style, draw_character, ease, lerp_pose

WORDS_PER_SECOND = 2.7
POSE_TRANSITION = 0.28


def _style_from_dict(d: dict) -> Style:
    d = dict(d)
    for key in ("primary", "secondary", "hair_color"):
        if key in d:
            d[key] = tuple(d[key])
    return Style(**d)


def estimate_duration(text: str) -> float:
    n = len(text.split())
    return max(2.0, n / WORDS_PER_SECOND + 0.7)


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
        cur = lerp_pose(prev, tgt, ease((t - kt) / POSE_TRANSITION))
        prev = tgt
    return dict(cur)


def _expr_at(keys: list, t: float) -> str:
    cur = "neutral"
    for kt, name in sorted(keys or [[0, "neutral"]], key=lambda k: k[0]):
        if t >= kt:
            cur = name
    return cur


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


class _Ball:
    @staticmethod
    def draw(frame: Image.Image, cx: float, cy: float, r: float, spin: float) -> None:
        ss = 3
        size = int(r * 2 * ss + 8)
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = size / 2
        R = r * ss
        d.ellipse([c - R, c - R, c + R, c + R], fill=(250, 250, 250, 255), outline=(22, 22, 28, 255), width=int(4 * ss / 2))
        for k in range(5):
            a = spin + k * 2 * math.pi / 5
            px, py = c + math.cos(a) * R * 0.62, c + math.sin(a) * R * 0.62
            d.ellipse([px - R * 0.2, py - R * 0.2, px + R * 0.2, py + R * 0.2], fill=(22, 22, 28, 255))
        d.regular_polygon((c, c, R * 0.3), 5, rotation=math.degrees(spin), fill=(22, 22, 28, 255))
        img = img.reduce(ss)
        frame.paste(img, (int(cx - img.width / 2), int(cy - img.height / 2)), img)


@dataclass
class _ActorState:
    facing: int = 1
    phase: float = 0.0
    last_t: float = 0.0


class Renderer:
    def __init__(self, story: dict, width: int = 1080, fps: int = 30):
        self.story = story
        self.W = width
        self.H = int(width * 16 / 9)
        self.u = width / 1080.0
        self.fps = fps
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
        # gentle contrast curve
        a = 255 * np.clip(a / 255, 0, 1) ** 0.96
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")

    # ── a single scene ───────────────────────────────────────────────────────
    def scene_frames(self, idx: int):
        scene = self.story["scenes"][idx]
        dur = self.durations[idx]
        W, H, u = self.W, self.H, self.u
        bg, ground = render_background(scene.get("bg", "room"), W, H, seed=idx * 13 + 5)
        tint = TINTS.get(scene.get("tint", "none"), TINTS["none"])
        cam = scene.get("camera", {})
        z0, z1 = cam.get("zoom_from", 1.0), cam.get("zoom_to", 1.07)
        fx, fy = cam.get("fx", 0.5), cam.get("fy", 0.55)
        shake = cam.get("shake", 0.0)
        pop = scene.get("pop", True)

        text = scene.get("text", "")
        lead, tail = 0.12, 0.25
        chunks = build_chunks(text, lead, max(lead + 0.5, dur - tail), max_words=scene.get("caption_words", 3),
                              word_times=scene.get("word_times")) if text else []

        actors = [expand_actor(a, dur) for a in scene.get("actors", [])]
        states = [_ActorState() for _ in actors]
        for a, st in zip(actors, states):
            if "face" in a:
                st.facing = a["face"]

        n = max(1, round(dur * self.fps))
        for i in range(n):
            t = i / self.fps
            world = bg.copy()

            # actors, back to front by 'depth'
            order = sorted(range(len(actors)), key=lambda k: actors[k].get("depth", 0))
            for k in order:
                a, st = actors[k], states[k]
                style = self.styles[a["char"]]
                path = a.get("path", [[0, 0.5]])
                x = _interp(path, t)
                dt = max(t - st.last_t, 1e-6)
                vx = (_interp(path, t + 0.05) - _interp(path, t - 0.05)) / 0.1
                moving = abs(vx) > 0.02
                if moving and "face" not in a:
                    st.facing = 1 if vx > 0 else -1
                st.last_t = t

                pose = _pose_at(a.get("poses"), t)
                if moving:
                    st.phase += dt * (8 + min(abs(vx), 1.0) * 10)
                    p = st.phase
                    pose.update(
                        h_f=34 * math.sin(p), h_b=-34 * math.sin(p),
                        k_f=32 * max(0.0, math.cos(p)), k_b=32 * max(0.0, -math.cos(p)),
                        a_f=-30 * math.sin(p), a_b=30 * math.sin(p), e_f=22, e_b=22,
                        lean=5, bob=abs(math.sin(p)) * 9,
                    )
                expr = _expr_at(a.get("expr"), t)
                scale = a.get("scale", 1.4) * u
                img, ox, oy = draw_character(style, pose, expr, _speaking(a.get("speaking"), t) and not moving, t, st.facing, scale)
                gy = ground + a.get("depth", 0) * 0.02
                world.paste(img, (int(x * W - ox), int(gy * H - oy)), img)

            ball = scene.get("ball")
            if ball:
                bx = _interp([[p[0], p[1]] for p in ball["path"]], t)
                by = _interp([[p[0], p[2]] for p in ball["path"]], t)
                _Ball.draw(world, bx * W, by * H, 34 * u * ball.get("size", 1.0), t * 9)

            # camera
            k = i / max(n - 1, 1)
            z = z0 + (z1 - z0) * k
            if pop:
                z *= 1 + 0.07 * (1 - ease(t / 0.22))
            z = max(z, 1.0)
            cw, ch = W / z, H / z
            ox_ = fx * W - cw / 2
            oy_ = fy * H - ch / 2
            if shake:
                amp = shake * u * math.exp(-t * 6)
                ox_ += amp * math.sin(t * 70)
                oy_ += amp * math.cos(t * 83)
            ox_ = max(0.0, min(ox_, W - cw))
            oy_ = max(0.0, min(oy_, H - ch))
            frame = world.resize((W, H), Image.BICUBIC, box=(ox_, oy_, min(ox_ + cw, W), min(oy_ + ch, H)))
            frame = self._grade(frame, tint)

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
    def render(self, out_path: Path, voice: Path | None = None, music: Path | None = None) -> Path:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on PATH")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        total = sum(self.durations)

        cmd = [ffmpeg, "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.W}x{self.H}", "-r", str(self.fps), "-i", "-"]
        n_in = 1
        filt = []
        if voice:
            cmd += ["-i", str(voice)]
            v_idx = n_in
            n_in += 1
        if music:
            cmd += ["-stream_loop", "-1", "-i", str(music)]
            m_idx = n_in
            n_in += 1
        if voice and music:
            filt = [f"[{m_idx}:a]volume=0.14[m]", f"[{v_idx}:a][m]amix=inputs=2:duration=first:dropout_transition=0,loudnorm[a]"]
        elif voice:
            filt = [f"[{v_idx}:a]loudnorm[a]"]
        elif music:
            filt = [f"[{m_idx}:a]volume=0.5[a]"]
        if filt:
            cmd += ["-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[a]"]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", f"{n_in}:a"]
        cmd += ["-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out_path)]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for idx in range(len(self.story["scenes"])):
                print(f"  scene {idx + 1}/{len(self.story['scenes'])} ({self.durations[idx]:.1f}s)", flush=True)
                for frame in self.scene_frames(idx):
                    proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()
            rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed with exit code {rc}")
        return out_path
