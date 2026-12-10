"""Procedurally drawn flat-style backgrounds (rendered once per scene, then reused for every frame)."""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw

INK = (22, 22, 28)


def _gradient(W, H, top, bottom, y0=0, y1=None):
    y1 = H if y1 is None else y1
    t = np.linspace(0, 1, max(1, y1 - y0))[:, None, None]
    a, b = np.array(top, float), np.array(bottom, float)
    block = (a + (b - a) * t) * np.ones((1, W, 1))
    return Image.fromarray(block.astype(np.uint8), "RGB")


def _room(W, H, rnd):
    img = Image.new("RGB", (W, H), (205, 188, 165))
    d = ImageDraw.Draw(img)
    wall_end = int(H * 0.30)
    # wallpaper stripes
    for x in range(0, W, int(W * 0.06)):
        d.rectangle([x, 0, x + int(W * 0.03), wall_end], fill=(214, 198, 176))
    # wood panelling
    d.rectangle([0, wall_end, W, int(H * 0.52)], fill=(158, 84, 52))
    for x in range(0, W, int(W * 0.095)):
        d.line([x, wall_end, x, int(H * 0.52)], fill=(120, 60, 38), width=max(2, W // 270))
    d.rectangle([0, wall_end - 6, W, wall_end + 6], fill=(120, 60, 38))
    # counter
    d.rectangle([0, int(H * 0.50), W, int(H * 0.545)], fill=(214, 112, 62))
    d.rectangle([0, int(H * 0.545), W, int(H * 0.60)], fill=(176, 88, 48))
    # floor planks
    img.paste(_gradient(W, H, (200, 100, 56), (140, 66, 40), int(H * 0.60), H), (0, int(H * 0.60)))
    d = ImageDraw.Draw(img)
    for i in range(1, 8):
        y = int(H * 0.60 + (H * 0.40) * (i / 8) ** 1.4)
        d.line([0, y, W, y], fill=(110, 52, 32), width=max(2, W // 300))
    # clock
    cx, cy, r = int(W * 0.74), int(H * 0.15), int(W * 0.085)
    d.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=(204, 92, 40), outline=INK, width=6)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(246, 240, 226), outline=INK, width=4)
    for h in range(12):
        a = math.radians(h * 30)
        d.line([cx + math.sin(a) * r * 0.82, cy - math.cos(a) * r * 0.82, cx + math.sin(a) * r * 0.94, cy - math.cos(a) * r * 0.94], fill=INK, width=3)
    d.line([cx, cy, cx, cy - r * 0.62], fill=INK, width=5)
    d.line([cx, cy, cx + r * 0.45, cy], fill=INK, width=5)
    # framed picture
    px, py = int(W * 0.12), int(H * 0.07)
    d.rectangle([px, py, px + int(W * 0.2), py + int(H * 0.11)], fill=(120, 60, 38), outline=INK, width=5)
    d.rectangle([px + 12, py + 12, px + int(W * 0.2) - 12, py + int(H * 0.11) - 12], fill=(186, 206, 214))
    return img


def crowd_rows(W, H, seed=3):
    """Crowd heads as separate transparent strips so the renderer can bob each row independently."""
    rnd = random.Random(seed)
    palette = [(200, 60, 60), (60, 110, 200), (240, 200, 60), (230, 230, 235), (50, 160, 100), (180, 90, 190)]
    y0, y1, rows = int(H * 0.25), int(H * 0.45), 7
    out = []
    for r in range(rows):
        y = y0 + (y1 - y0) * r / rows
        step = max(8, W // (22 + r * 2))
        rad = step // 2 + 2
        strip = Image.new("RGBA", (W, rad * 2 + 10), (0, 0, 0, 0))
        d = ImageDraw.Draw(strip)
        cy = rad + 6
        for x in range(-step, W + step, step):
            xx = x + (r % 2) * step // 2 + rnd.randint(-3, 3)
            c = rnd.choice(palette)
            d.ellipse([xx - rad, cy - rad, xx + rad, cy + rad], fill=(238, 214, 190, 255))
            d.pieslice([xx - rad, cy - rad - 4, xx + rad, cy + rad], 180, 360, fill=c + (255,))
        out.append((strip, int(y - cy)))
    return out


def _stadium(W, H, rnd):
    img = Image.new("RGB", (W, H), (60, 150, 80))
    img.paste(_gradient(W, H, (36, 40, 92), (230, 140, 110), 0, int(H * 0.46)), (0, 0))
    d = ImageDraw.Draw(img)
    # stands
    d.rectangle([0, int(H * 0.22), W, int(H * 0.46)], fill=(54, 58, 82))
    d.rectangle([0, int(H * 0.455), W, int(H * 0.475)], fill=(30, 32, 48))
    # floodlights
    for fx in (0.12, 0.88):
        x = int(W * fx)
        d.rectangle([x - 6, int(H * 0.06), x + 6, int(H * 0.25)], fill=(40, 40, 52))
        d.rectangle([x - 54, int(H * 0.03), x + 54, int(H * 0.075)], fill=(255, 244, 200), outline=INK, width=4)
    # pitch stripes
    y0 = int(H * 0.475)
    stripes = 9
    for i in range(stripes):
        ya = y0 + (H - y0) * (i / stripes) ** 1.5
        yb = y0 + (H - y0) * ((i + 1) / stripes) ** 1.5
        d.rectangle([0, ya, W, yb], fill=(64, 156, 84) if i % 2 == 0 else (52, 138, 72))
    # goal
    gx0, gx1, gy0, gy1 = int(W * 0.25), int(W * 0.75), int(H * 0.40), int(H * 0.56)
    for x in range(gx0, gx1, 26):
        d.line([x, gy0, x, gy1], fill=(230, 230, 235), width=2)
    for y in range(gy0, gy1, 22):
        d.line([gx0, y, gx1, y], fill=(230, 230, 235), width=2)
    d.rectangle([gx0 - 5, gy0 - 5, gx1 + 5, gy1], outline=(250, 250, 250), width=10)
    # line markings
    d.line([int(W * 0.1), int(H * 0.60), int(W * 0.9), int(H * 0.60)], fill=(240, 240, 240), width=5)
    d.ellipse([int(W * 0.30), int(H * 0.70), int(W * 0.70), int(H * 0.80)], outline=(240, 240, 240), width=5)
    return img


def _street(W, H, rnd):
    img = Image.new("RGB", (W, H), (70, 72, 82))
    img.paste(_gradient(W, H, (110, 170, 220), (250, 214, 170), 0, int(H * 0.5)), (0, 0))
    d = ImageDraw.Draw(img)
    # buildings
    x = -20
    while x < W:
        bw = rnd.randint(int(W * 0.14), int(W * 0.26))
        bh = rnd.randint(int(H * 0.22), int(H * 0.42))
        col = rnd.choice([(176, 112, 96), (200, 160, 120), (140, 130, 150), (214, 190, 150)])
        d.rectangle([x, int(H * 0.52) - bh, x + bw, int(H * 0.52)], fill=col, outline=INK, width=4)
        for wy in range(int(H * 0.52) - bh + 30, int(H * 0.52) - 40, 62):
            for wx in range(x + 18, x + bw - 30, 52):
                d.rectangle([wx, wy, wx + 30, wy + 40], fill=(250, 232, 160) if rnd.random() < 0.4 else (90, 110, 140), outline=INK, width=3)
        x += bw + 6
    # pavement + road
    d.rectangle([0, int(H * 0.52), W, int(H * 0.62)], fill=(186, 182, 176))
    d.rectangle([0, int(H * 0.62), W, H], fill=(70, 72, 82))
    for lx in range(0, W, int(W * 0.22)):
        d.rectangle([lx, int(H * 0.84), lx + int(W * 0.12), int(H * 0.855)], fill=(235, 220, 120))
    d.line([0, int(H * 0.62), W, int(H * 0.62)], fill=INK, width=5)
    # lamp post
    lx = int(W * 0.86)
    d.rectangle([lx - 7, int(H * 0.28), lx + 7, int(H * 0.60)], fill=(40, 44, 54))
    d.ellipse([lx - 30, int(H * 0.25), lx + 30, int(H * 0.30)], fill=(255, 240, 170), outline=INK, width=4)
    return img


def _locker(W, H, rnd):
    img = Image.new("RGB", (W, H), (84, 108, 150))
    d = ImageDraw.Draw(img)
    lw = int(W * 0.16)
    for i, x in enumerate(range(0, W, lw)):
        col = (50, 88, 160) if i % 2 == 0 else (40, 74, 140)
        d.rectangle([x, int(H * 0.10), x + lw - 6, int(H * 0.56)], fill=col, outline=INK, width=4)
        for vy in range(int(H * 0.14), int(H * 0.20), 14):
            d.line([x + 20, vy, x + lw - 26, vy], fill=INK, width=3)
        d.ellipse([x + lw - 42, int(H * 0.36), x + lw - 28, int(H * 0.38)], fill=(220, 220, 225))
    img.paste(_gradient(W, H, (150, 146, 140), (96, 92, 96), int(H * 0.58), H), (0, int(H * 0.58)))
    d = ImageDraw.Draw(img)
    for x in range(0, W, int(W * 0.12)):
        d.line([x, int(H * 0.58), x - int(W * 0.1), H], fill=(80, 78, 84), width=3)
    # bench
    d.rectangle([int(W * 0.06), int(H * 0.66), int(W * 0.94), int(H * 0.70)], fill=(176, 120, 70), outline=INK, width=5)
    d.rectangle([int(W * 0.10), int(H * 0.70), int(W * 0.13), int(H * 0.77)], fill=INK)
    d.rectangle([int(W * 0.87), int(H * 0.70), int(W * 0.90), int(H * 0.77)], fill=INK)
    return img


# name -> (drawer, ground_y as fraction of height where characters' feet stand)
BACKGROUNDS = {
    "room": (_room, 0.80),
    "stadium": (_stadium, 0.84),
    "street": (_street, 0.82),
    "locker": (_locker, 0.86),
}

TINTS = {
    "none": (1.0, 1.0, 1.0),
    "warm": (1.10, 0.97, 0.86),
    "cool": (0.90, 1.0, 1.12),
    "dusk": (1.10, 0.94, 0.96),
    "night": (0.72, 0.82, 1.05),
}


def render_background(name: str, W: int, H: int, seed: int = 7) -> tuple[Image.Image, float, list]:
    """Return (static background, ground line as fraction of H, animated crowd rows or [])."""
    if name not in BACKGROUNDS:
        raise ValueError(f"Unknown background '{name}'. Choose from: {', '.join(BACKGROUNDS)}")
    fn, ground = BACKGROUNDS[name]
    return fn(W, H, random.Random(seed)), ground, (crowd_rows(W, H, seed) if name == "stadium" else [])
