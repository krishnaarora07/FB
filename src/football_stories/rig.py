"""A small 2D character rig drawn with Pillow.

One character = round head, thin limbs, jacket/jersey body.  Poses are sets of joint angles
(degrees, 0 = hanging straight down, positive = swinging toward the direction the character faces)
that are interpolated over time.  Everything is drawn at SS x resolution and box-filtered down
for clean anti-aliased edges.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

SS = 2
INK = (22, 22, 28, 255)

# ── Pose library ─────────────────────────────────────────────────────────────
# a_* = upper-arm angle, e_* = elbow bend (flexes forward), h_* = hip angle, k_* = knee bend.
# f = arm/leg nearest the facing direction, b = the other one.  bob = lift in px.
POSES: dict[str, dict[str, float]] = {
    "idle":      dict(lean=0, tilt=0,   a_f=10,  e_f=10, a_b=-10, e_b=10, h_f=4,  k_f=0,  h_b=-4,  k_b=0,  bob=0),
    "talk":      dict(lean=0, tilt=-3,  a_f=75,  e_f=45, a_b=-8,  e_b=10, h_f=4,  k_f=0,  h_b=-4,  k_b=0,  bob=0),
    "point":     dict(lean=3, tilt=-2,  a_f=98,  e_f=4,  a_b=-10, e_b=10, h_f=6,  k_f=0,  h_b=-6,  k_b=0,  bob=0),
    "shock":     dict(lean=-7, tilt=-6, a_f=140, e_f=25, a_b=-140, e_b=25, h_f=8, k_f=0,  h_b=-8,  k_b=0,  bob=0),
    "celebrate": dict(lean=-4, tilt=-4, a_f=165, e_f=8,  a_b=-165, e_b=8, h_f=14, k_f=26, h_b=-14, k_b=26, bob=46),
    "sad":       dict(lean=9, tilt=16,  a_f=4,   e_f=6,  a_b=-4,  e_b=6,  h_f=2,  k_f=0,  h_b=-2,  k_b=0,  bob=-4),
    "angry":     dict(lean=5, tilt=4,   a_f=32,  e_f=95, a_b=-32, e_b=95, h_f=7,  k_f=0,  h_b=-7,  k_b=0,  bob=0),
    "shrug":     dict(lean=0, tilt=7,   a_f=48,  e_f=70, a_b=-48, e_b=70, h_f=4,  k_f=0,  h_b=-4,  k_b=0,  bob=0),
    "kick":      dict(lean=-8, tilt=0,  a_f=-45, e_f=20, a_b=60,  e_b=30, h_f=72, k_f=6,  h_b=-8,  k_b=14, bob=0),
    "wave":      dict(lean=0, tilt=4,   a_f=150, e_f=35, a_b=-10, e_b=10, h_f=4,  k_f=0,  h_b=-4,  k_b=0,  bob=0),
}

EXPRESSIONS = ("neutral", "happy", "shock", "angry", "sad", "smirk", "closed")

SKIN = {"pale": (247, 226, 205), "tan": (233, 190, 150), "brown": (170, 118, 82), "dark": (112, 76, 56)}


@dataclass
class Style:
    """Visual identity of one character (stays constant across the whole video)."""
    skin: str = "pale"
    outfit: str = "suit"            # suit | jersey | casual
    primary: tuple = (112, 112, 120)  # jacket / jersey colour
    secondary: tuple = (240, 240, 240)  # shirt / stripe / shorts accent
    hat: str = "none"               # none | boater | cap
    hair: str = "short"             # none | short | tuft
    hair_color: tuple = (40, 30, 28)
    number: str = ""                # shown on jerseys


def ease(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def lerp_pose(a: dict, b: dict, k: float) -> dict:
    return {key: a[key] + (b[key] - a[key]) * k for key in a}


def _rot(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


@lru_cache(maxsize=16)
def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


# Local drawing box (pre-scale units): x in [-330, 330], y in [-700, 70]; feet at (0, 0).
BOX_W, BOX_H, BOX_TOP = 660, 770, 700

LEG, TORSO, HEAD_R, ARM, SHIN = 210, 190, 82, 82, 105


def draw_character(
    style: Style,
    pose: dict,
    expr: str,
    speaking: bool,
    t: float,
    facing: int,
    scale: float,
    mouth: float | None = None,
) -> tuple[Image.Image, int, int]:
    """Return (rgba image at final resolution, feet_x_in_image, feet_y_in_image)."""
    s = scale * SS
    W, H = int(BOX_W * s), int(BOX_H * s)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fx, fy = W / 2, BOX_TOP * s  # feet position on the canvas

    def P(x, y):
        return (fx + facing * x * s, fy + y * s)

    lw = max(2, int(13 * s))          # limb width
    ow = max(2, int(6 * s))           # outline width

    def limb(p0, p1, width=lw, color=INK):
        d.line([p0, p1], fill=color, width=width)
        r = width / 2
        for p in (p0, p1):
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)

    def dir_(angle_deg, length):
        a = math.radians(angle_deg)
        return (math.sin(a) * length, math.cos(a) * length)

    bob = pose["bob"]
    # ground shadow stays on the floor even while jumping
    sh = 150 * s * max(0.55, 1 - bob / 160)
    d.ellipse([fx - sh, fy - 14 * s, fx + sh, fy + 18 * s], fill=(0, 0, 0, 70))

    lean = pose["lean"]
    hip = (0.0, -LEG - bob)
    axis = _rot((0, -1), -lean * facing * 0 + lean)  # torso direction (up, leaned)
    axis = _rot((0, -1), lean)
    neck = (hip[0] + axis[0] * TORSO, hip[1] + axis[1] * TORSO)

    # ── legs ──
    for side, hx in (("b", -20), ("f", 20)):
        ha, kb = pose["h_" + side], pose["k_" + side]
        top = (hip[0] + hx * 0.7, hip[1])
        knee_off = dir_(ha, SHIN)
        knee = (top[0] + knee_off[0], top[1] + knee_off[1])
        foot_off = dir_(ha - kb, SHIN)
        foot = (knee[0] + foot_off[0], knee[1] + foot_off[1])
        limb(P(*top), P(*knee))
        limb(P(*knee), P(*foot))
        # shoe
        sx, sy = P(*foot)
        d.ellipse([sx - 24 * s, sy - 9 * s, sx + 40 * s * 1.0, sy + 15 * s], fill=INK)

    # ── torso ──
    nrm = (axis[1] * -1, axis[0])  # perpendicular
    nrm = (-axis[1], axis[0])
    hw_hip, hw_sh = 46, 58
    pts = [
        (hip[0] - nrm[0] * hw_hip, hip[1] - nrm[1] * hw_hip),
        (hip[0] + nrm[0] * hw_hip, hip[1] + nrm[1] * hw_hip),
        (neck[0] + nrm[0] * hw_sh, neck[1] + nrm[1] * hw_sh),
        (neck[0] - nrm[0] * hw_sh, neck[1] - nrm[1] * hw_sh),
    ]
    cpts = [P(*p) for p in pts]

    if style.outfit == "jersey":
        # shorts
        sd = (hip[0] - axis[0] * -1, hip[1])
        sp = [
            P(hip[0] - 50, hip[1] - 6), P(hip[0] + 50, hip[1] - 6),
            P(hip[0] + 56, hip[1] + 62), P(hip[0] - 56, hip[1] + 62),
        ]
        d.polygon(sp, fill=style.secondary)
        d.line(sp + [sp[0]], fill=INK, width=ow)
    d.polygon(cpts, fill=style.primary)
    if style.outfit == "jersey":
        # vertical stripes
        for k in (-0.5, 0.0, 0.5):
            a = (hip[0] + nrm[0] * hw_hip * k, hip[1] + nrm[1] * hw_hip * k)
            b = (neck[0] + nrm[0] * hw_sh * k, neck[1] + nrm[1] * hw_sh * k)
            d.line([P(*a), P(*b)], fill=style.secondary, width=int(14 * s))
    d.line(cpts + [cpts[0]], fill=INK, width=ow, joint="curve")

    if style.outfit == "suit":
        mid = (neck[0] - axis[0] * 4, neck[1] - axis[1] * 4)
        v_bottom = (neck[0] - axis[0] * 86, neck[1] - axis[1] * 86)
        tri = [P(mid[0] - nrm[0] * 26, mid[1] - nrm[1] * 26), P(mid[0] + nrm[0] * 26, mid[1] + nrm[1] * 26), P(*v_bottom)]
        d.polygon(tri, fill=style.secondary)
        d.line(tri + [tri[0]], fill=INK, width=max(2, int(4 * s)))
        # bow tie
        bt = (neck[0] - axis[0] * 14, neck[1] - axis[1] * 14)
        red = (200, 30, 40, 255)
        l = [P(*bt), P(bt[0] - nrm[0] * 24 - axis[0] * 10, bt[1] - nrm[1] * 24 - axis[1] * 10),
             P(bt[0] - nrm[0] * 24 + axis[0] * 10, bt[1] - nrm[1] * 24 + axis[1] * 10)]
        r = [P(*bt), P(bt[0] + nrm[0] * 24 - axis[0] * 10, bt[1] + nrm[1] * 24 - axis[1] * 10),
             P(bt[0] + nrm[0] * 24 + axis[0] * 10, bt[1] + nrm[1] * 24 + axis[1] * 10)]
        d.polygon(l, fill=red)
        d.polygon(r, fill=red)
    elif style.outfit == "jersey" and style.number:
        cx = (hip[0] + neck[0]) / 2
        cy = (hip[1] + neck[1]) / 2
        d.text(P(cx, cy), style.number, font=_font(int(62 * s)), fill=(255, 255, 255, 255),
               anchor="mm", stroke_width=max(2, int(4 * s)), stroke_fill=INK)

    # ── arms (drawn over the torso) ──
    shoulder_base = (neck[0] - axis[0] * 18, neck[1] - axis[1] * 18)
    for side, sx_off in (("b", -hw_sh + 8), ("f", hw_sh - 8)):
        sp = (shoulder_base[0] + nrm[0] * sx_off * (1 if side == "f" else 1) * 0.0 + (sx_off * 0.0),
              shoulder_base[1])
        # shoulders sit on the side of the torso nearest their direction
        ua = pose["a_" + side]
        rise = 16 * max(0.0, min(1.0, (abs(ua) - 50) / 90))   # shoulder lifts with the arm
        sp = (shoulder_base[0] + nrm[0] * (hw_sh - 12) * (1 if side == "f" else -1) + axis[0] * rise,
              shoulder_base[1] + nrm[1] * (hw_sh - 12) * (1 if side == "f" else -1) + axis[1] * rise)
        la = ua + pose["e_" + side]
        elbow = (sp[0] + dir_(ua, ARM)[0], sp[1] + dir_(ua, ARM)[1])
        hand = (elbow[0] + dir_(la, ARM)[0], elbow[1] + dir_(la, ARM)[1])
        limb(P(*sp), P(*elbow))
        limb(P(*elbow), P(*hand))
        hx, hy = P(*hand)
        hr = 11 * s
        d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=SKIN[style.skin] + (255,), outline=INK, width=max(2, int(3 * s)))

    # ── head ──
    breath = math.sin(t * 2.6) * 3
    hang = lean + pose["tilt"]
    hc_off = _rot((0, -HEAD_R * 0.92), hang)
    hc = (neck[0] + hc_off[0], neck[1] + hc_off[1] + breath)
    R = HEAD_R
    skin = SKIN[style.skin] + (255,)

    def H(dx, dy):  # point on the head, rotated with it
        r = _rot((dx, dy), hang)
        return P(hc[0] + r[0], hc[1] + r[1])

    def circle(c, r, **kw):
        d.ellipse([c[0] - r * s, c[1] - r * s, c[0] + r * s, c[1] + r * s], **kw)

    # ears
    for ex in (-R + 2, R - 2):
        circle(H(ex, 8), 17, fill=skin, outline=INK, width=ow)
    # head
    circle(P(*hc), R, fill=skin, outline=INK, width=ow + 1)

    if style.hair == "short":
        d.pieslice([P(hc[0], hc[1])[0] - R * s, P(hc[0], hc[1])[1] - R * s,
                    P(hc[0], hc[1])[0] + R * s, P(hc[0], hc[1])[1] + R * s],
                   start=198 if facing == 1 else 198, end=342, fill=style.hair_color + (255,))
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "tuft":
        for k in (-1, 0, 1):
            d.line([H(k * 14, -R + 4), H(k * 22, -R - 26)], fill=INK, width=max(2, int(7 * s)))

    # face
    face_x = 12  # face shifted toward facing direction
    ex_l, ex_r = face_x - 30, face_x + 30
    ey = -6
    blink = (t % 3.3) < 0.11
    e = "closed" if (blink and expr == "neutral") else expr

    def dot(x, y, r=7):
        circle(H(x, y), r, fill=INK)

    def arc(x, y, w, h, a0, a1, width=None):
        c = H(x, y)
        d.arc([c[0] - w * s / 2, c[1] - h * s / 2, c[0] + w * s / 2, c[1] + h * s / 2], a0, a1,
              fill=INK, width=width or max(2, int(6 * s)))

    brow_w = max(2, int(7 * s))
    if e in ("neutral", "smirk"):
        dot(ex_l, ey); dot(ex_r, ey)
    elif e == "happy":
        arc(ex_l, ey + 6, 28, 28, 200, 340); arc(ex_r, ey + 6, 28, 28, 200, 340)
    elif e == "shock":
        for x in (ex_l, ex_r):
            circle(H(x, ey), 17, fill=(255, 255, 255, 255), outline=INK, width=max(2, int(4 * s)))
            dot(x + 2, ey, 5)
        d.line([H(ex_l - 18, ey - 30), H(ex_l + 12, ey - 36)], fill=INK, width=brow_w)
        d.line([H(ex_r - 12, ey - 36), H(ex_r + 18, ey - 30)], fill=INK, width=brow_w)
    elif e == "angry":
        dot(ex_l, ey + 2); dot(ex_r, ey + 2)
        d.line([H(ex_l - 18, ey - 24), H(ex_l + 14, ey - 10)], fill=INK, width=brow_w)
        d.line([H(ex_r - 14, ey - 10), H(ex_r + 18, ey - 24)], fill=INK, width=brow_w)
    elif e == "sad":
        dot(ex_l, ey + 4); dot(ex_r, ey + 4)
        d.line([H(ex_l - 16, ey - 8), H(ex_l + 14, ey - 22)], fill=INK, width=brow_w)
        d.line([H(ex_r - 14, ey - 22), H(ex_r + 16, ey - 8)], fill=INK, width=brow_w)
    else:  # closed
        d.line([H(ex_l - 12, ey), H(ex_l + 12, ey)], fill=INK, width=brow_w)
        d.line([H(ex_r - 12, ey), H(ex_r + 12, ey)], fill=INK, width=brow_w)

    # mouth
    my = 40
    mx = face_x
    if speaking and e not in ("shock",):
        o = 0.12 + 0.88 * max(0.0, min(1.0, mouth)) if mouth is not None else 0.35 + 0.65 * abs(math.sin(t * 13))
        c = H(mx, my)
        w, h = 34, 10 + 26 * o
        d.ellipse([c[0] - w * s / 2, c[1] - h * s / 2, c[0] + w * s / 2, c[1] + h * s / 2],
                  fill=(120, 30, 40, 255), outline=INK, width=max(2, int(4 * s)))
    elif e == "shock":
        c = H(mx, my + 4)
        d.ellipse([c[0] - 15 * s, c[1] - 21 * s, c[0] + 15 * s, c[1] + 21 * s], fill=(120, 30, 40, 255), outline=INK, width=max(2, int(4 * s)))
    elif e == "happy":
        arc(mx, my - 8, 56, 40, 10, 170)
    elif e in ("angry", "sad"):
        arc(mx, my + 14, 44, 28, 200, 340)
    elif e == "smirk":
        d.line([H(mx - 14, my + 2), H(mx + 22, my - 6)], fill=INK, width=brow_w)
    else:
        d.line([H(mx - 16, my), H(mx + 16, my)], fill=INK, width=brow_w)

    # hat
    if style.hat == "boater":
        base = H(0, -R + 8)
        bw, bh = 150, 30
        d.ellipse([base[0] - bw * s / 2, base[1] - bh * s / 2 + 6 * s, base[0] + bw * s / 2, base[1] + bh * s / 2 + 6 * s],
                  fill=(238, 224, 190, 255), outline=INK, width=ow)
        top = H(0, -R - 14)
        d.rounded_rectangle([top[0] - 46 * s, top[1] - 24 * s, top[0] + 46 * s, top[1] + 24 * s], radius=int(10 * s),
                            fill=(238, 224, 190, 255), outline=INK, width=ow)
        d.rectangle([top[0] - 45 * s, top[1] + 4 * s, top[0] + 45 * s, top[1] + 20 * s], fill=(50, 50, 60, 255))
    elif style.hat == "cap":
        c = P(*hc)
        d.pieslice([c[0] - R * s * 1.04, c[1] - R * s * 1.04, c[0] + R * s * 1.04, c[1] + R * s * 1.04],
                   start=185, end=355, fill=style.primary + (255,), outline=INK, width=ow)
        b = H(R * 0.55, -R * 0.42)
        d.ellipse([b[0] - 4 * s, b[1] - 10 * s, b[0] + 70 * s, b[1] + 14 * s], fill=style.primary + (255,), outline=INK, width=ow)

    out = img.reduce(SS) if SS > 1 else img
    return out, int(fx / SS), int(fy / SS)
