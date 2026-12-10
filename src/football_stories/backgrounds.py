"""Procedurally drawn flat-style backgrounds (rendered once per scene, then reused for every frame)."""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

INK = (22, 22, 28)


def _gradient(W, H, top, bottom, y0=0, y1=None):
    y1 = H if y1 is None else y1
    t = np.linspace(0, 1, max(1, y1 - y0))[:, None, None]
    a, b = np.array(top, float), np.array(bottom, float)
    block = (a + (b - a) * t) * np.ones((1, W, 1))
    return Image.fromarray(block.astype(np.uint8), "RGB")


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


def _text(d, xy, text, size, fill):
    from .captions import font
    d.text(xy, text, font=font(size), fill=fill, anchor="mm")


def _blank(W, H):
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def _room(W, H, rnd):
    img = Image.new("RGB", (W, H), (205, 188, 165))
    d = ImageDraw.Draw(img)
    wall_end = int(H * 0.30)
    for x in range(0, W, int(W * 0.06)):
        d.rectangle([x, 0, x + int(W * 0.03), wall_end], fill=(214, 198, 176))
    d.rectangle([0, wall_end, W, int(H * 0.52)], fill=(158, 84, 52))
    for x in range(0, W, int(W * 0.095)):
        d.line([x, wall_end, x, int(H * 0.52)], fill=(120, 60, 38), width=max(2, W // 270))
    d.rectangle([0, wall_end - 6, W, wall_end + 6], fill=(120, 60, 38))
    d.rectangle([0, int(H * 0.50), W, int(H * 0.545)], fill=(214, 112, 62))
    d.rectangle([0, int(H * 0.545), W, int(H * 0.60)], fill=(176, 88, 48))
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
    # framed picture + small shelf with a trophy
    px, py = int(W * 0.10), int(H * 0.06)
    d.rectangle([px, py, px + int(W * 0.2), py + int(H * 0.11)], fill=(120, 60, 38), outline=INK, width=5)
    d.rectangle([px + 12, py + 12, px + int(W * 0.2) - 12, py + int(H * 0.11) - 12], fill=(186, 206, 214))
    d.polygon([(px + 24, py + int(H * 0.09)), (px + int(W * 0.08), py + int(H * 0.045)), (px + int(W * 0.13), py + int(H * 0.09))], fill=(110, 150, 120))
    sx, sy = int(W * 0.34), int(H * 0.19)
    d.rectangle([sx, sy, sx + int(W * 0.2), sy + 12], fill=(110, 56, 34), outline=INK, width=3)
    tx = sx + int(W * 0.1)
    d.polygon([(tx - 22, sy - 44), (tx + 22, sy - 44), (tx + 12, sy - 18), (tx - 12, sy - 18)], fill=(242, 192, 48), outline=INK)
    d.rectangle([tx - 5, sy - 18, tx + 5, sy], fill=(242, 192, 48), outline=INK)
    # counter dressing: lamp, papers, bell
    lx = int(W * 0.84)
    d.rectangle([lx - 4, int(H * 0.43), lx + 4, int(H * 0.50)], fill=INK)
    d.polygon([(lx - 38, int(H * 0.43)), (lx + 38, int(H * 0.43)), (lx + 22, int(H * 0.40)), (lx - 22, int(H * 0.40))], fill=(60, 120, 90), outline=INK)
    d.ellipse([lx - 12, int(H * 0.493), lx + 12, int(H * 0.505)], fill=(40, 40, 48))
    for i, off in enumerate((0, 8, 16)):
        d.rectangle([int(W * 0.60) + off, int(H * 0.485) - off // 2, int(W * 0.60) + off + int(W * 0.14), int(H * 0.50) - off // 2], fill=(240, 236, 224), outline=INK, width=2)
    bx = int(W * 0.50)
    d.pieslice([bx - 22, int(H * 0.472), bx + 22, int(H * 0.512)], 180, 360, fill=(230, 190, 70), outline=INK, width=3)
    # warm light pool on the floor
    glow = _blank(W, H)
    ImageDraw.Draw(glow).ellipse([int(W * 0.1), int(H * 0.68), int(W * 0.9), int(H * 0.95)], fill=(255, 200, 120, 55))
    img.paste(glow.filter(ImageFilter.GaussianBlur(30)), (0, 0), glow.filter(ImageFilter.GaussianBlur(30)))
    # foreground: potted plant leaves hanging into the lower-left corner
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    for k in range(7):
        a = math.radians(205 + k * 18)
        x0, y0 = int(W * 0.0), int(H * 1.0)
        x1, y1 = x0 + math.cos(a) * W * 0.34, y0 + math.sin(a) * H * 0.22
        fd.polygon([(x0, y0), (x0 + (x1 - x0) * 0.5 - 28, y0 + (y1 - y0) * 0.5), (x1, y1), (x0 + (x1 - x0) * 0.5 + 28, y0 + (y1 - y0) * 0.5 + 10)], fill=(28, 70, 44, 255), outline=(10, 30, 20, 255))
    fd.polygon([(0, int(H * 0.965)), (int(W * 0.2), int(H * 0.965)), (int(W * 0.17), H), (0, H)], fill=(140, 70, 40, 255), outline=INK)
    return img, fg


def _stadium(W, H, rnd):
    img = Image.new("RGB", (W, H), (60, 150, 80))
    img.paste(_gradient(W, H, (30, 34, 84), (232, 142, 112), 0, int(H * 0.46)), (0, 0))
    d = ImageDraw.Draw(img)
    # stands + upper tier shadow
    d.rectangle([0, int(H * 0.22), W, int(H * 0.46)], fill=(54, 58, 82))
    d.rectangle([0, int(H * 0.20), W, int(H * 0.225)], fill=(36, 38, 58))
    d.rectangle([0, int(H * 0.455), W, int(H * 0.475)], fill=(30, 32, 48))
    # floodlights + their beams
    rays = _blank(W, H)
    rd = ImageDraw.Draw(rays)
    for fx in (0.12, 0.88):
        x = int(W * fx)
        d.rectangle([x - 6, int(H * 0.06), x + 6, int(H * 0.25)], fill=(40, 40, 52))
        d.rectangle([x - 54, int(H * 0.03), x + 54, int(H * 0.075)], fill=(255, 244, 200), outline=INK, width=4)
        for i in range(-2, 3):
            d.ellipse([x + i * 20 - 7, int(H * 0.04), x + i * 20 + 7, int(H * 0.065)], fill=(255, 255, 255))
        tx = W // 2 + (x - W // 2) * 0.1
        rd.polygon([(x - 50, int(H * 0.07)), (x + 50, int(H * 0.07)), (tx + W * 0.3, int(H * 0.62)), (tx - W * 0.3, int(H * 0.62))], fill=(255, 244, 210, 30))
    rays = rays.filter(ImageFilter.GaussianBlur(max(6, W // 40)))
    img.paste(rays, (0, 0), rays)
    d = ImageDraw.Draw(img)
    # scoreboard
    sx0, sx1, sy0, sy1 = int(W * 0.62), int(W * 0.9), int(H * 0.115), int(H * 0.2)
    d.rectangle([sx0, sy0, sx1, sy1], fill=(18, 20, 28), outline=(90, 94, 110), width=5)
    _text(d, ((sx0 + sx1) // 2, (sy0 + sy1) // 2), "1 : 0", int(W * 0.07), (255, 214, 60))
    d.rectangle([(sx0 + sx1) // 2 - 6, sy1, (sx0 + sx1) // 2 + 6, int(H * 0.225)], fill=(40, 40, 52))
    # pitch stripes
    y0 = int(H * 0.475)
    for i in range(9):
        ya = y0 + (H - y0) * (i / 9) ** 1.5
        yb = y0 + (H - y0) * ((i + 1) / 9) ** 1.5
        d.rectangle([0, ya, W, yb], fill=(64, 156, 84) if i % 2 == 0 else (52, 138, 72))
    # ad boards along the touchline
    cols = [(210, 50, 60), (240, 200, 50), (50, 120, 210), (240, 240, 240), (60, 170, 110)]
    words = ["GOAL", "PLAY", "FANS", "FAIR", "MATCH"]
    bw = W // 5
    for i in range(6):
        c = cols[i % 5]
        d.rectangle([i * bw, int(H * 0.472), (i + 1) * bw, int(H * 0.505)], fill=c, outline=INK, width=3)
        _text(d, (i * bw + bw // 2, int(H * 0.4885)), words[i % 5], max(10, int(W * 0.03)), INK if c in ((240, 200, 50), (240, 240, 240)) else (255, 255, 255))
    # goal with net
    gx0, gx1, gy0, gy1 = int(W * 0.25), int(W * 0.75), int(H * 0.40), int(H * 0.56)
    for x in range(gx0, gx1, 26):
        d.line([x, gy0, x, gy1], fill=(230, 230, 235), width=2)
    for y in range(gy0, gy1, 22):
        d.line([gx0, y, gx1, y], fill=(230, 230, 235), width=2)
    d.rectangle([gx0 - 5, gy0 - 5, gx1 + 5, gy1], outline=(250, 250, 250), width=10)
    # markings + corner flag
    d.line([int(W * 0.1), int(H * 0.60), int(W * 0.9), int(H * 0.60)], fill=(240, 240, 240), width=5)
    d.ellipse([int(W * 0.30), int(H * 0.70), int(W * 0.70), int(H * 0.80)], outline=(240, 240, 240), width=5)
    fx_, fy_ = int(W * 0.06), int(H * 0.60)
    d.line([fx_, fy_, fx_, fy_ - int(H * 0.07)], fill=(245, 245, 245), width=5)
    d.polygon([(fx_, fy_ - int(H * 0.07)), (fx_ + 36, fy_ - int(H * 0.06)), (fx_, fy_ - int(H * 0.05))], fill=(240, 200, 50), outline=INK)
    # foreground: dark sideline boards at the very bottom (parallax makes them rush past)
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    fd.rectangle([0, int(H * 0.935), W, H], fill=(16, 22, 44, 255))
    for i in range(4):
        c = cols[(i + 2) % 5]
        x0 = int(i * W / 4 + 10)
        fd.rectangle([x0, int(H * 0.945), x0 + int(W / 4 - 20), int(H * 0.99)], fill=c + (255,), outline=INK + (255,), width=3)
        _text(fd, (x0 + int(W / 8 - 10), int(H * 0.9675)), words[(i + 1) % 5], max(10, int(W * 0.045)), (255, 255, 255, 255))
    return img, fg


def _street(W, H, rnd):
    img = Image.new("RGB", (W, H), (70, 72, 82))
    img.paste(_gradient(W, H, (110, 170, 220), (250, 214, 170), 0, int(H * 0.5)), (0, 0))
    d = ImageDraw.Draw(img)
    x = -20
    while x < W:
        bw = rnd.randint(int(W * 0.14), int(W * 0.26))
        bh = rnd.randint(int(H * 0.22), int(H * 0.42))
        col = rnd.choice([(176, 112, 96), (200, 160, 120), (140, 130, 150), (214, 190, 150)])
        d.rectangle([x, int(H * 0.52) - bh, x + bw, int(H * 0.52)], fill=col, outline=INK, width=4)
        for wy in range(int(H * 0.52) - bh + 30, int(H * 0.52) - 40, 62):
            for wx in range(x + 18, x + bw - 30, 52):
                d.rectangle([wx, wy, wx + 30, wy + 40], fill=(250, 232, 160) if rnd.random() < 0.4 else (90, 110, 140), outline=INK, width=3)
        # shop awning on the ground floor
        d.rectangle([x + 8, int(H * 0.455), x + bw - 8, int(H * 0.52)], fill=(40, 50, 70), outline=INK, width=3)
        for k in range(0, bw - 16, 24):
            d.polygon([(x + 8 + k, int(H * 0.445)), (x + 32 + k, int(H * 0.445)), (x + 32 + k, int(H * 0.47)), (x + 8 + k, int(H * 0.47))],
                      fill=(210, 60, 60) if (k // 24) % 2 == 0 else (245, 245, 245))
        x += bw + 6
    d.rectangle([0, int(H * 0.52), W, int(H * 0.62)], fill=(186, 182, 176))
    for k in range(0, W, int(W * 0.09)):
        d.line([k, int(H * 0.52), k - 30, int(H * 0.62)], fill=(150, 146, 140), width=2)
    d.rectangle([0, int(H * 0.62), W, H], fill=(70, 72, 82))
    for lx in range(0, W, int(W * 0.22)):
        d.rectangle([lx, int(H * 0.84), lx + int(W * 0.12), int(H * 0.855)], fill=(235, 220, 120))
    d.line([0, int(H * 0.62), W, int(H * 0.62)], fill=INK, width=5)
    # lamp post
    lx = int(W * 0.86)
    d.rectangle([lx - 7, int(H * 0.28), lx + 7, int(H * 0.60)], fill=(40, 44, 54))
    d.ellipse([lx - 30, int(H * 0.25), lx + 30, int(H * 0.30)], fill=(255, 240, 170), outline=INK, width=4)
    # parked car on the far side of the road
    cx, cy = int(W * 0.18), int(H * 0.675)
    d.rounded_rectangle([cx, cy, cx + int(W * 0.34), cy + int(H * 0.045)], radius=14, fill=(60, 120, 190), outline=INK, width=4)
    d.polygon([(cx + int(W * 0.07), cy), (cx + int(W * 0.11), cy - int(H * 0.035)), (cx + int(W * 0.24), cy - int(H * 0.035)), (cx + int(W * 0.28), cy)], fill=(80, 140, 210), outline=INK)
    for wx in (cx + int(W * 0.07), cx + int(W * 0.26)):
        d.ellipse([wx - 17, cy + int(H * 0.025), wx + 17, cy + int(H * 0.025) + 34], fill=(30, 30, 36), outline=INK, width=3)
    # foreground: tree trunk + leaves at the left edge
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    fd.rectangle([int(W * 0.0), int(H * 0.2), int(W * 0.07), H], fill=(74, 50, 36, 255), outline=INK + (255,), width=3)
    for k in range(9):
        fd.ellipse([-int(W * 0.12) + k * 18, int(H * 0.04) + (k % 3) * 40, int(W * 0.2) + k * 10, int(H * 0.2) + (k % 3) * 50], fill=(48, 120, 70, 255), outline=(20, 60, 36, 255))
    return img, fg


def _locker(W, H, rnd):
    img = Image.new("RGB", (W, H), (84, 108, 150))
    d = ImageDraw.Draw(img)
    # crest banner + tactics board on the upper wall
    d.rectangle([0, 0, W, int(H * 0.10)], fill=(40, 54, 92))
    for i in range(5):
        cx = int(W * (0.1 + i * 0.2))
        d.polygon([(cx - 36, 8), (cx + 36, 8), (cx + 36, int(H * 0.075)), (cx, int(H * 0.09)), (cx - 36, int(H * 0.075))], fill=(165, 0, 68), outline=INK)
        d.ellipse([cx - 14, 20, cx + 14, 48], fill=(240, 200, 50), outline=INK, width=2)
    lw = int(W * 0.16)
    for i, x in enumerate(range(0, W, lw)):
        col = (50, 88, 160) if i % 2 == 0 else (40, 74, 140)
        d.rectangle([x, int(H * 0.10), x + lw - 6, int(H * 0.56)], fill=col, outline=INK, width=4)
        for vy in range(int(H * 0.14), int(H * 0.20), 14):
            d.line([x + 20, vy, x + lw - 26, vy], fill=INK, width=3)
        d.ellipse([x + lw - 42, int(H * 0.36), x + lw - 28, int(H * 0.38)], fill=(220, 220, 225))
        if i % 2 == 1:      # an open locker with a hanging shirt
            d.rectangle([x + 10, int(H * 0.22), x + lw - 16, int(H * 0.45)], fill=(26, 34, 56))
            d.polygon([(x + 22, int(H * 0.235)), (x + lw - 28, int(H * 0.235)), (x + lw - 20, int(H * 0.40)), (x + 14, int(H * 0.40))], fill=(0, 77, 152), outline=INK)
            _text(d, (x + (lw - 6) // 2 - 3, int(H * 0.31)), str(7 + i), max(10, int(W * 0.045)), (255, 255, 255))
    img.paste(_gradient(W, H, (150, 146, 140), (96, 92, 96), int(H * 0.58), H), (0, int(H * 0.58)))
    d = ImageDraw.Draw(img)
    for x in range(0, W, int(W * 0.12)):
        d.line([x, int(H * 0.58), x - int(W * 0.1), H], fill=(80, 78, 84), width=3)
    d.rectangle([int(W * 0.06), int(H * 0.66), int(W * 0.94), int(H * 0.70)], fill=(176, 120, 70), outline=INK, width=5)
    d.rectangle([int(W * 0.10), int(H * 0.70), int(W * 0.13), int(H * 0.77)], fill=INK)
    d.rectangle([int(W * 0.87), int(H * 0.70), int(W * 0.90), int(H * 0.77)], fill=INK)
    # boots + water bottles on the bench
    for k, bx in enumerate((0.2, 0.34, 0.66)):
        x = int(W * bx)
        d.polygon([(x, int(H * 0.66)), (x + 6, int(H * 0.625)), (x + 30, int(H * 0.625)), (x + 62, int(H * 0.645)), (x + 62, int(H * 0.66))], fill=[(240, 240, 240), (250, 130, 40), (30, 30, 36)][k], outline=INK)
    d.rectangle([int(W * 0.80), int(H * 0.615), int(W * 0.835), int(H * 0.66)], fill=(120, 190, 240), outline=INK, width=3)
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    fd.rectangle([int(W * 0.93), int(H * 0.10), W, H], fill=(24, 30, 52, 255))     # a locker door edge sliding past
    return img, fg


def _living_room(W, H, rnd):
    img = Image.new("RGB", (W, H), (70, 78, 120))
    d = ImageDraw.Draw(img)
    for x in range(0, W, int(W * 0.08)):
        d.rectangle([x, 0, x + int(W * 0.04), int(H * 0.60)], fill=(76, 85, 130))
    # window with a night city
    wx0, wy0, wx1, wy1 = int(W * 0.06), int(H * 0.08), int(W * 0.38), int(H * 0.36)
    d.rectangle([wx0, wy0, wx1, wy1], fill=(18, 24, 52), outline=(200, 190, 170), width=8)
    for k in range(7):
        bx = wx0 + 14 + k * int((wx1 - wx0) / 7)
        bh = int(H * (0.06 + 0.12 * ((k * 37) % 7) / 7))
        d.rectangle([bx, wy1 - bh, bx + int((wx1 - wx0) / 8), wy1], fill=(34, 40, 78))
        for yy in range(wy1 - bh + 8, wy1 - 8, 16):
            d.rectangle([bx + 5, yy, bx + 11, yy + 7], fill=(255, 225, 130))
    d.line([(wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1], fill=(200, 190, 170), width=6)
    # TV playing a match
    tx0, ty0, tx1, ty1 = int(W * 0.52), int(H * 0.22), int(W * 0.94), int(H * 0.46)
    d.rectangle([tx0 - 10, ty0 - 10, tx1 + 10, ty1 + 10], fill=(20, 22, 28), outline=INK, width=4)
    d.rectangle([tx0, ty0, tx1, ty1], fill=(60, 160, 90))
    d.line([(tx0 + tx1) // 2, ty0, (tx0 + tx1) // 2, ty1], fill=(235, 245, 235), width=3)
    d.ellipse([(tx0 + tx1) // 2 - 26, (ty0 + ty1) // 2 - 26, (tx0 + tx1) // 2 + 26, (ty0 + ty1) // 2 + 26], outline=(235, 245, 235), width=3)
    d.rectangle([tx0 + 8, ty0 + 8, tx0 + 90, ty0 + 30], fill=(14, 16, 24))
    _text(d, (tx0 + 49, ty0 + 19), "0-0", 18, (255, 214, 60))
    d.rectangle([int(W * 0.60), ty1 + 10, int(W * 0.86), int(H * 0.60)], fill=(60, 44, 40), outline=INK, width=4)
    # TV glow on the wall and floor
    glow = _blank(W, H)
    ImageDraw.Draw(glow).ellipse([int(W * 0.35), int(H * 0.15), int(W * 1.1), int(H * 0.75)], fill=(120, 230, 150, 38))
    gb = glow.filter(ImageFilter.GaussianBlur(40))
    img.paste(gb, (0, 0), gb)
    d = ImageDraw.Draw(img)
    # framed scarf + lamp
    d.rectangle([int(W * 0.42), int(H * 0.10), int(W * 0.50), int(H * 0.2)], fill=(165, 0, 68), outline=INK, width=4)
    d.rectangle([int(W * 0.44), int(H * 0.10), int(W * 0.46), int(H * 0.2)], fill=(0, 77, 152))
    d.rectangle([int(W * 0.90), int(H * 0.42), int(W * 0.905), int(H * 0.60)], fill=INK)
    d.polygon([(int(W * 0.86), int(H * 0.42)), (int(W * 0.945), int(H * 0.42)), (int(W * 0.92), int(H * 0.37)), (int(W * 0.885), int(H * 0.37))], fill=(250, 210, 120), outline=INK)
    # floor, rug and sofa
    img.paste(_gradient(W, H, (110, 80, 66), (76, 52, 44), int(H * 0.60), H), (0, int(H * 0.60)))
    d = ImageDraw.Draw(img)
    d.rectangle([0, int(H * 0.60) - 5, W, int(H * 0.60) + 5], fill=(60, 40, 34))
    d.ellipse([int(W * 0.1), int(H * 0.74), int(W * 0.9), int(H * 0.94)], fill=(150, 60, 70), outline=INK, width=4)
    d.ellipse([int(W * 0.2), int(H * 0.77), int(W * 0.8), int(H * 0.91)], outline=(230, 190, 120), width=4)
    d.rounded_rectangle([int(W * 0.02), int(H * 0.50), int(W * 0.48), int(H * 0.64)], radius=26, fill=(176, 84, 70), outline=INK, width=5)
    d.rounded_rectangle([int(W * 0.0), int(H * 0.56), int(W * 0.06), int(H * 0.68)], radius=18, fill=(150, 66, 56), outline=INK, width=5)
    fg = _blank(W, H)
    ImageDraw.Draw(fg).rounded_rectangle([int(W * 0.84), int(H * 0.88), int(W * 1.1), int(H * 1.05)], radius=40, fill=(176, 84, 70, 255), outline=INK + (255,), width=5)
    return img, fg


def _press_room(W, H, rnd):
    img = Image.new("RGB", (W, H), (20, 40, 100))
    d = ImageDraw.Draw(img)
    # sponsor wall: repeating generic roundel pattern
    for r in range(0, 9):
        for c in range(-1, 6):
            x = int((c + (0.5 if r % 2 else 0)) * W / 5)
            y = int(H * 0.05 + r * H * 0.055)
            d.ellipse([x - 22, y - 22, x + 22, y + 22], outline=(70, 110, 200), width=4)
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(240, 200, 60))
    d.rectangle([0, int(H * 0.52), W, int(H * 0.60)], fill=(14, 22, 58))
    img.paste(_gradient(W, H, (62, 58, 70), (30, 28, 38), int(H * 0.60), H), (0, int(H * 0.60)))
    d = ImageDraw.Draw(img)
    # long table with microphones, bottles and name cards
    d.rectangle([int(W * 0.0), int(H * 0.60), W, int(H * 0.66)], fill=(220, 214, 204), outline=INK, width=5)
    d.rectangle([0, int(H * 0.66), W, int(H * 0.78)], fill=(40, 34, 44))
    for i, mx in enumerate((0.2, 0.5, 0.8)):
        x = int(W * mx)
        d.line([x, int(H * 0.60), x + 8, int(H * 0.545)], fill=INK, width=6)
        d.ellipse([x - 8, int(H * 0.525), x + 22, int(H * 0.552)], fill=(60, 60, 70), outline=INK, width=3)
        d.rectangle([x - 40, int(H * 0.585), x + 40, int(H * 0.60)], fill=(245, 245, 245), outline=INK, width=2)
        d.rectangle([x + 60, int(H * 0.55), x + 82, int(H * 0.60)], fill=(120, 190, 240), outline=INK, width=2)
    # spotlight cone
    cone = _blank(W, H)
    ImageDraw.Draw(cone).polygon([(int(W * 0.4), 0), (int(W * 0.6), 0), (int(W * 0.95), int(H * 0.8)), (int(W * 0.05), int(H * 0.8))], fill=(255, 250, 220, 34))
    cb = cone.filter(ImageFilter.GaussianBlur(24))
    img.paste(cb, (0, 0), cb)
    # foreground: camera tripods and their lenses
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    for x, w in ((int(W * 0.06), 120), (int(W * 0.94), 150)):
        fd.rounded_rectangle([x - w // 2, int(H * 0.80), x + w // 2, int(H * 0.88)], radius=14, fill=(18, 18, 24, 255), outline=(70, 70, 84, 255), width=3)
        fd.ellipse([x - 22, int(H * 0.815), x + 22, int(H * 0.865)], fill=(40, 60, 100, 255), outline=(120, 140, 190, 255), width=3)
        fd.polygon([(x - 8, int(H * 0.88)), (x + 8, int(H * 0.88)), (x + 70, H), (x - 70, H)], fill=(18, 18, 24, 255))
    return img, fg


def _training(W, H, rnd):
    img = Image.new("RGB", (W, H), (96, 168, 84))
    img.paste(_gradient(W, H, (252, 196, 140), (190, 226, 250), 0, int(H * 0.40)), (0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([int(W * 0.62), int(H * 0.12), int(W * 0.84), int(H * 0.12) + int(W * 0.22)], fill=(255, 238, 180))
    for k, (cx, hh, col) in enumerate(((0.15, 0.16, (110, 150, 120)), (0.55, 0.2, (96, 140, 110)), (0.95, 0.14, (110, 150, 120)))):
        d.ellipse([int(W * (cx - 0.5)), int(H * (0.40 - hh)), int(W * (cx + 0.5)), int(H * 0.5)], fill=col)
    d.rectangle([0, int(H * 0.44), W, int(H * 0.46)], fill=(60, 70, 74))
    for x in range(0, W, int(W * 0.06)):
        d.line([x, int(H * 0.40), x, int(H * 0.46)], fill=(70, 80, 84), width=3)
    d.line([0, int(H * 0.42), W, int(H * 0.42)], fill=(70, 80, 84), width=2)
    y0 = int(H * 0.46)
    for i in range(10):
        ya = y0 + (H - y0) * (i / 10) ** 1.5
        yb = y0 + (H - y0) * ((i + 1) / 10) ** 1.5
        d.rectangle([0, ya, W, yb], fill=(104, 176, 90) if i % 2 == 0 else (92, 160, 80))
    for gx in (0.2, 0.78):       # mini goals
        x = int(W * gx)
        d.rectangle([x - 70, int(H * 0.54), x + 70, int(H * 0.62)], outline=(245, 245, 245), width=7)
        for k in range(-60, 70, 20):
            d.line([x + k, int(H * 0.54), x + k, int(H * 0.62)], fill=(230, 230, 230), width=1)
    for k in range(6):           # cone slalom
        x = int(W * (0.14 + k * 0.14))
        y = int(H * (0.70 + 0.012 * k))
        d.polygon([(x - 18, y), (x + 18, y), (x + 8, y - 44), (x - 8, y - 44)], fill=(250, 130, 40), outline=INK)
        d.rectangle([x - 12, y - 24, x + 12, y - 16], fill=(245, 245, 245))
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    for x in (0.1, 0.9):
        cx = int(W * x)
        fd.polygon([(cx - 56, int(H * 0.99)), (cx + 56, int(H * 0.99)), (cx + 22, int(H * 0.90)), (cx - 22, int(H * 0.90))], fill=(250, 130, 40, 255), outline=INK + (255,))
    return img, fg


def _tunnel(W, H, rnd):
    img = Image.new("RGB", (W, H), (16, 18, 28))
    d = ImageDraw.Draw(img)
    # perspective walls converging on a bright opening
    ox0, oy0, ox1, oy1 = int(W * 0.36), int(H * 0.30), int(W * 0.64), int(H * 0.55)
    d.polygon([(0, 0), (W, 0), (ox1, oy0), (ox0, oy0)], fill=(30, 34, 48))
    d.polygon([(0, 0), (ox0, oy0), (ox0, oy1), (0, H)], fill=(24, 28, 40))
    d.polygon([(W, 0), (ox1, oy0), (ox1, oy1), (W, H)], fill=(24, 28, 40))
    d.polygon([(0, H), (ox0, oy1), (ox1, oy1), (W, H)], fill=(40, 42, 54))
    for k in range(1, 6):        # ceiling lights and wall ribs
        t = k / 6
        y = int(oy0 * t * 0.9)
        d.rectangle([int(W * (0.5 - 0.1 * (1 - t))), y, int(W * (0.5 + 0.1 * (1 - t))), y + 10], fill=(255, 240, 190))
        xl, xr = int(ox0 * (1 - t)), int(W - (W - ox1) * (1 - t))
        d.line([xl, int(oy0 * (1 - t) + oy1 * t * 0.0), xl, int(H - (H - oy1) * (1 - t) * 1.0)], fill=(60, 64, 82), width=4)
        d.line([xr, int(oy0 * (1 - t)), xr, int(H - (H - oy1) * (1 - t))], fill=(60, 64, 82), width=4)
    d.rectangle([ox0, oy0, ox1, oy1], fill=(250, 244, 210))
    d.rectangle([ox0, int(oy1 - (oy1 - oy0) * 0.45), ox1, oy1], fill=(110, 200, 120))      # pitch glimpse
    glow = _blank(W, H)
    ImageDraw.Draw(glow).ellipse([int(W * 0.1), int(H * 0.10), int(W * 0.9), int(H * 0.75)], fill=(255, 245, 200, 70))
    gb = glow.filter(ImageFilter.GaussianBlur(50))
    img.paste(gb, (0, 0), gb)
    fg = _blank(W, H)
    fd = ImageDraw.Draw(fg)
    fd.rectangle([0, 0, int(W * 0.05), H], fill=(10, 12, 20, 255))
    fd.rectangle([int(W * 0.95), 0, W, H], fill=(10, 12, 20, 255))
    return img, fg


# name -> (drawer returning (background, foreground), ground_y as fraction of height where feet stand)
BACKGROUNDS = {
    "room": (_room, 0.80),
    "stadium": (_stadium, 0.84),
    "street": (_street, 0.82),
    "locker": (_locker, 0.86),
    "living_room": (_living_room, 0.88),
    "press_room": (_press_room, 0.86),
    "training": (_training, 0.84),
    "tunnel": (_tunnel, 0.88),
}

TINTS = {
    "none": (1.0, 1.0, 1.0),
    "warm": (1.10, 0.97, 0.86),
    "cool": (0.90, 1.0, 1.12),
    "dusk": (1.10, 0.94, 0.96),
    "night": (0.72, 0.82, 1.05),
}


def render_background(name: str, W: int, H: int, seed: int = 7):
    """Return (static background, ground line as fraction of H, animated crowd rows, foreground RGBA)."""
    if name not in BACKGROUNDS:
        raise ValueError(f"Unknown background '{name}'. Choose from: {', '.join(BACKGROUNDS)}")
    fn, ground = BACKGROUNDS[name]
    MIN_W = 432   # sets use some fixed pixel offsets: draw on a canvas that is never tiny, then scale down
    if W < MIN_W:
        f = MIN_W / W
        img, fg = fn(MIN_W, int(H * f), random.Random(seed))
        img, fg = img.resize((W, H), Image.LANCZOS), fg.resize((W, H), Image.LANCZOS)
    else:
        img, fg = fn(W, H, random.Random(seed))
    return img, ground, (crowd_rows(W, H, seed) if name == "stadium" else []), fg
