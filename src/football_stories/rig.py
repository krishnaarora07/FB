"""A 2D character rig drawn with Pillow.

Poses are sets of joint angles (degrees; 0 = hanging straight down, positive = toward the direction the
character faces) that are interpolated over time.  Hips are *ground-locked*: the lowest foot always
rests on the floor unless the pose is a jump (`bob`), so walks and crouches stay planted.
Everything is drawn at SS x resolution and box-filtered down for clean anti-aliased edges.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

SS = 2
INK = (22, 22, 28, 255)

# ── Pose library ─────────────────────────────────────────────────────────────
# a_* upper-arm angle, e_* elbow bend, h_* hip angle, k_* knee bend; f = limb nearest the facing
# direction, b = the other.  bob lifts the whole body (jumps), lean/tilt rotate torso/head.
_BASE = dict(lean=0, tilt=0, a_f=10, e_f=10, a_b=-10, e_b=10, h_f=4, k_f=0, h_b=-4, k_b=0, bob=0)


def _pose(**kw) -> dict:
    p = dict(_BASE)
    p.update(kw)
    return p


POSES: dict[str, dict[str, float]] = {
    "idle":      _pose(),
    "talk":      _pose(tilt=-3, a_f=75, e_f=45, a_b=-8),
    "point":     _pose(lean=3, tilt=-2, a_f=98, e_f=4, h_f=6, h_b=-6),
    "point_up":  _pose(lean=-3, tilt=-6, a_f=175, e_f=0),
    "shock":     _pose(lean=-7, tilt=-6, a_f=140, e_f=25, a_b=-140, e_b=25, h_f=8, h_b=-8),
    "celebrate": _pose(lean=-4, tilt=-4, a_f=165, e_f=8, a_b=-165, e_b=8, h_f=14, k_f=26, h_b=-14, k_b=26, bob=46),
    "cheer":     _pose(lean=-3, tilt=-5, a_f=165, e_f=12, a_b=-18, e_b=22),          # one fist up
    "sad":       _pose(lean=9, tilt=16, a_f=4, e_f=6, a_b=-4, e_b=6, h_f=2, h_b=-2),
    "angry":     _pose(lean=5, tilt=4, a_f=32, e_f=95, a_b=-32, e_b=95, h_f=7, h_b=-7),
    "shrug":     _pose(tilt=7, a_f=48, e_f=70, a_b=-48, e_b=70),
    "kick":      _pose(lean=-8, a_f=-45, e_f=20, a_b=60, e_b=30, h_f=72, k_f=6, h_b=-8, k_b=14),
    "wave":      _pose(tilt=4, a_f=150, e_f=35),
    "hands_on_head": _pose(lean=5, tilt=8, a_f=120, e_f=130, a_b=-120, e_b=-130, h_f=6, k_f=8, h_b=-6, k_b=8),
    "despair":   _pose(lean=14, tilt=18, a_f=120, e_f=130, a_b=-120, e_b=-130, h_f=14, k_f=46, h_b=-14, k_b=46),
    "facepalm":  _pose(lean=6, tilt=14, a_f=100, e_f=130, a_b=-6, e_b=8),
    "think":     _pose(tilt=10, a_f=75, e_f=150, a_b=-20, e_b=70),
    "arms_crossed": _pose(tilt=-2, a_f=25, e_f=245, a_b=-25, e_b=-245),
    "clap":      _pose(lean=-2, a_f=50, e_f=70, a_b=40, e_b=80),
    "laugh":     _pose(lean=-6, tilt=-12, a_f=30, e_f=60, a_b=-30, e_b=60, h_f=6, k_f=10, h_b=-6, k_b=10),
    "bow":       _pose(lean=28, tilt=18, a_f=6, e_f=6, a_b=-6, e_b=6),
    "run":       _pose(lean=14, a_f=50, e_f=80, a_b=-50, e_b=80, h_f=40, k_f=50, h_b=-30, k_b=20),
}

EXPRESSIONS = ("neutral", "happy", "shock", "angry", "sad", "smirk", "closed", "laugh", "cry", "worried", "wink", "determined")
PROPS = ("ball", "trophy", "newspaper", "card_yellow", "card_red", "flag", "megaphone", "phone", "microphone")
SKIN = {"pale": (247, 226, 205), "tan": (233, 190, 150), "brown": (170, 118, 82), "dark": (112, 76, 56)}
OUTFITS = ("suit", "jersey", "casual", "coat")
HATS = ("none", "boater", "cap")
HAIRS = ("none", "short", "tuft", "spiky", "long", "afro", "mohawk", "bun")


@dataclass
class Style:
    """Visual identity of one character (constant across the whole video)."""
    skin: str = "pale"
    outfit: str = "suit"
    primary: tuple = (112, 112, 120)
    secondary: tuple = (240, 240, 240)
    hat: str = "none"
    hair: str = "short"
    hair_color: tuple = (40, 30, 28)
    number: str = ""
    boots: tuple = (22, 22, 28)
    glasses: bool = False
    mustache: bool = False
    beard: bool = False
    scarf: tuple | None = None
    armband: bool = False
    gloves: bool = False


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
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


# Local drawing box (pre-scale units): x in [-330, 330], y in [-760, 70]; feet at (0, 0).
BOX_W, BOX_H, BOX_TOP = 660, 830, 760
TORSO, HEAD_R, ARM, SHIN = 190, 82, 82, 105


def _leg_extent(h: float, k: float) -> float:
    """Vertical reach of a leg from hip to foot."""
    return SHIN * math.cos(math.radians(h)) + SHIN * math.cos(math.radians(h - k))


def _dir(angle_deg, length):
    a = math.radians(angle_deg)
    return (math.sin(a) * length, math.cos(a) * length)


def draw_character(style: Style, pose: dict, expr: str, speaking: bool, t: float, facing: int, scale: float,
                   mouth: float | None = None, prop: dict | None = None) -> tuple[Image.Image, int, int]:
    """Return (rgba image at final resolution, feet_x_in_image, feet_y_in_image)."""
    s = scale * SS
    W, H = int(BOX_W * s), int(BOX_H * s)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fx, fy = W / 2, BOX_TOP * s

    def P(x, y):
        return (fx + facing * x * s, fy + y * s)

    lw = max(2, int(13 * s))
    ow = max(2, int(6 * s))
    skin = SKIN[style.skin] + (255,)

    def limb(p0, p1, width=lw, color=INK):
        d.line([p0, p1], fill=color, width=width)
        r = width / 2
        for p in (p0, p1):
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)

    def lerp(a, b, k):
        return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)

    def clothed_limb(p0, p1, color, k0, k1, width):
        """A coloured sleeve / sock covering part of a limb, with an ink rim."""
        a, b = lerp(p0, p1, k0), lerp(p0, p1, k1)
        limb(a, b, width + ow, INK)
        limb(a, b, width, color)

    bob = pose["bob"]
    lean = pose["lean"]
    # ground lock: hips sit as high as the longest leg reaches, plus any jump lift
    hip_y = -max(_leg_extent(pose["h_f"], pose["k_f"]), _leg_extent(pose["h_b"], pose["k_b"])) - bob
    hip = (2.2 * math.sin(t * 0.9), hip_y)            # tiny weight shift keeps idle poses alive
    breath = math.sin(t * 2.6)
    axis = _rot((0, -1), lean)
    torso_len = TORSO * (1 + 0.012 * breath)
    neck = (hip[0] + axis[0] * torso_len, hip[1] + axis[1] * torso_len)
    nrm = (-axis[1], axis[0])

    # ground shadow stays on the floor even while jumping
    sh = 150 * s * max(0.5, 1 - bob / 170)
    d.ellipse([fx - sh, fy - 14 * s, fx + sh, fy + 18 * s], fill=(0, 0, 0, 70))

    # ── legs ──
    jersey_like = style.outfit == "jersey"
    for side, hx in (("b", -20), ("f", 20)):
        ha, kb = pose["h_" + side], pose["k_" + side]
        top = (hip[0] + hx * 0.7, hip[1])
        ko = _dir(ha, SHIN)
        knee = (top[0] + ko[0], top[1] + ko[1])
        fo = _dir(ha - kb, SHIN)
        foot = (knee[0] + fo[0], knee[1] + fo[1])
        pt, pk, pf = P(*top), P(*knee), P(*foot)
        limb(pt, pk)
        limb(pk, pf)
        if jersey_like:
            clothed_limb(pk, pf, style.secondary, 0.35, 0.92, int(17 * s))   # socks
        bx, by = pf
        d.ellipse([bx - 24 * s, by - 10 * s, bx + 42 * s, by + 15 * s], fill=style.boots + (255,), outline=INK, width=max(2, int(3 * s)))

    # ── long coat tails (drawn behind the torso) ──
    hw_hip, hw_sh = 46, 58
    if style.outfit == "coat":
        down = (-axis[0], -axis[1])
        tails = [
            P(hip[0] - nrm[0] * (hw_hip + 14) + down[0] * 95, hip[1] - nrm[1] * (hw_hip + 14) + down[1] * 95),
            P(hip[0] + nrm[0] * (hw_hip + 14) + down[0] * 95, hip[1] + nrm[1] * (hw_hip + 14) + down[1] * 95),
            P(hip[0] + nrm[0] * hw_hip, hip[1] + nrm[1] * hw_hip),
            P(hip[0] - nrm[0] * hw_hip, hip[1] - nrm[1] * hw_hip),
        ]
        d.polygon(tails, fill=style.primary)
        d.line(tails + [tails[0]], fill=INK, width=ow, joint="curve")

    # ── torso ──
    pts = [
        (hip[0] - nrm[0] * hw_hip, hip[1] - nrm[1] * hw_hip),
        (hip[0] + nrm[0] * hw_hip, hip[1] + nrm[1] * hw_hip),
        (neck[0] + nrm[0] * hw_sh, neck[1] + nrm[1] * hw_sh),
        (neck[0] - nrm[0] * hw_sh, neck[1] - nrm[1] * hw_sh),
    ]
    cpts = [P(*p) for p in pts]
    if jersey_like:
        sp = [P(hip[0] - 50, hip[1] - 6), P(hip[0] + 50, hip[1] - 6), P(hip[0] + 56, hip[1] + 62), P(hip[0] - 56, hip[1] + 62)]
        d.polygon(sp, fill=style.secondary)
        d.line(sp + [sp[0]], fill=INK, width=ow)
    d.polygon(cpts, fill=style.primary)
    if jersey_like:
        for k in (-0.5, 0.0, 0.5):
            a = (hip[0] + nrm[0] * hw_hip * k, hip[1] + nrm[1] * hw_hip * k)
            b = (neck[0] + nrm[0] * hw_sh * k, neck[1] + nrm[1] * hw_sh * k)
            d.line([P(*a), P(*b)], fill=style.secondary, width=int(14 * s))
    d.line(cpts + [cpts[0]], fill=INK, width=ow, joint="curve")

    if style.outfit in ("suit", "coat"):
        mid = (neck[0] - axis[0] * 4, neck[1] - axis[1] * 4)
        v_bottom = (neck[0] - axis[0] * 86, neck[1] - axis[1] * 86)
        tri = [P(mid[0] - nrm[0] * 26, mid[1] - nrm[1] * 26), P(mid[0] + nrm[0] * 26, mid[1] + nrm[1] * 26), P(*v_bottom)]
        d.polygon(tri, fill=style.secondary)
        d.line(tri + [tri[0]], fill=INK, width=max(2, int(4 * s)))
        bt = (neck[0] - axis[0] * 14, neck[1] - axis[1] * 14)
        red = (200, 30, 40, 255)
        for sg in (-1, 1):
            tri2 = [P(*bt), P(bt[0] + sg * nrm[0] * 24 - axis[0] * 10, bt[1] + sg * nrm[1] * 24 - axis[1] * 10),
                    P(bt[0] + sg * nrm[0] * 24 + axis[0] * 10, bt[1] + sg * nrm[1] * 24 + axis[1] * 10)]
            d.polygon(tri2, fill=red)
    elif jersey_like and style.number:
        cx, cy = (hip[0] + neck[0]) / 2, (hip[1] + neck[1]) / 2
        d.text(P(cx, cy), style.number, font=_font(int(62 * s)), fill=(255, 255, 255, 255), anchor="mm",
               stroke_width=max(2, int(4 * s)), stroke_fill=INK)

    # ── scarf ──
    if style.scarf:
        sc = tuple(style.scarf) + (255,)
        nk = P(neck[0] - axis[0] * 6, neck[1] - axis[1] * 6)
        d.ellipse([nk[0] - 44 * s, nk[1] - 15 * s, nk[0] + 44 * s, nk[1] + 15 * s], fill=sc, outline=INK, width=ow)
        wave = math.sin(t * 3) * 8
        tail = [P(neck[0] + nrm[0] * 24, neck[1] + nrm[1] * 24),
                P(neck[0] + nrm[0] * 44 + wave, neck[1] + nrm[1] * 44 + 70),
                P(neck[0] + nrm[0] * 16 + wave, neck[1] + nrm[1] * 16 + 78),
                P(neck[0] + nrm[0] * 4, neck[1] + nrm[1] * 4 + 6)]
        d.polygon(tail, fill=sc, outline=INK)

    # ── arms (over the torso) ──
    shoulder_base = (neck[0] - axis[0] * 18, neck[1] - axis[1] * 18)
    hands: dict[str, tuple] = {}
    arm_pts: dict[str, tuple] = {}
    for side in ("b", "f"):
        ua = pose["a_" + side]
        la = ua + pose["e_" + side]
        rise = 16 * max(0.0, min(1.0, (abs(ua) - 50) / 90))            # shoulder lifts with the arm
        sg = 1 if side == "f" else -1
        sp = (shoulder_base[0] + nrm[0] * (hw_sh - 12) * sg + axis[0] * rise,
              shoulder_base[1] + nrm[1] * (hw_sh - 12) * sg + axis[1] * rise)
        eo, ho = _dir(ua, ARM), _dir(la, ARM)
        elbow = (sp[0] + eo[0], sp[1] + eo[1])
        hand = (elbow[0] + ho[0], elbow[1] + ho[1])
        ps, pe, ph = P(*sp), P(*elbow), P(*hand)
        limb(ps, pe)
        limb(pe, ph)
        clothed_limb(ps, pe, style.primary if style.outfit != "suit" else (112, 112, 120), 0.0, 0.72, int(22 * s))   # sleeve
        if style.armband and side == "f":
            a, b = lerp(ps, pe, 0.45), lerp(ps, pe, 0.7)
            limb(a, b, int(27 * s), INK)
            limb(a, b, int(20 * s), (250, 210, 40, 255))
        hr = (17 if style.gloves else 11) * s
        d.ellipse([ph[0] - hr, ph[1] - hr, ph[0] + hr, ph[1] + hr],
                  fill=(60, 200, 90, 255) if style.gloves else skin, outline=INK, width=max(2, int(3 * s)))
        hands[side] = (hand, la)
        arm_pts[side] = (pe, ph, hr)

    # ── head ──
    hang = lean + pose["tilt"]
    hc_off = _rot((0, -HEAD_R * 0.92), hang)
    hc = (neck[0] + hc_off[0], neck[1] + hc_off[1] + breath * 3)
    R = HEAD_R

    def H_(dx, dy):
        r = _rot((dx, dy), hang)
        return P(hc[0] + r[0], hc[1] + r[1])

    def circle(c, r, **kw):
        d.ellipse([c[0] - r * s, c[1] - r * s, c[0] + r * s, c[1] + r * s], **kw)

    hair = style.hair_color + (255,)
    # hair that sits behind the head
    if style.hair == "afro":
        circle(H_(0, -10), R * 1.32, fill=hair, outline=INK, width=ow)
    elif style.hair == "long":
        c0, c1 = H_(-R * 1.05, -R * 0.5), H_(R * 1.05, 150)
        d.rounded_rectangle([min(c0[0], c1[0]), min(c0[1], c1[1]), max(c0[0], c1[0]), max(c0[1], c1[1])],
                            radius=int(40 * s), fill=hair, outline=INK, width=ow)
    elif style.hair == "bun":
        circle(H_(-6, -R - 22), 30, fill=hair, outline=INK, width=ow)

    for ex in (-R + 2, R - 2):
        circle(H_(ex, 8), 17, fill=skin, outline=INK, width=ow)
    circle(P(*hc), R, fill=skin, outline=INK, width=ow + 1)

    c = P(*hc)
    head_box = [c[0] - R * s, c[1] - R * s, c[0] + R * s, c[1] + R * s]
    if style.hair in ("short", "mohawk"):
        if style.hair == "short":
            d.pieslice(head_box, start=198, end=342, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    if style.hair == "mohawk":
        d.polygon([H_(-34, -R + 6), H_(-22, -R - 40), H_(-6, -R - 14), H_(8, -R - 52), H_(22, -R - 14), H_(34, -R + 6)],
                  fill=hair, outline=INK)
    elif style.hair == "spiky":
        d.pieslice(head_box, start=200, end=340, fill=hair)
        for k in range(-2, 3):
            d.polygon([H_(k * 24 - 16, -R + 8), H_(k * 24, -R - 34 + abs(k) * 6), H_(k * 24 + 16, -R + 8)], fill=hair, outline=INK)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "afro":
        d.pieslice(head_box, start=205, end=335, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "long" or style.hair == "bun":
        d.pieslice(head_box, start=198, end=342, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "tuft":
        for k in (-1, 0, 1):
            d.line([H_(k * 14, -R + 4), H_(k * 22, -R - 26)], fill=INK, width=max(2, int(7 * s)))

    if style.beard:
        d.pieslice([head_box[0] + 3, head_box[1] + 3, head_box[2] - 3, head_box[3] - 3], start=52, end=128, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)

    # ── face ──
    face_x = 12
    ex_l, ex_r, ey = face_x - 30, face_x + 30, -6
    blink = (t % 3.3) < 0.11
    e = "closed" if (blink and expr in ("neutral", "smirk", "determined", "worried")) else expr

    def dot(x, y, r=7):
        circle(H_(x, y), r, fill=INK)

    def arc(x, y, w, h, a0, a1, width=None):
        cc = H_(x, y)
        d.arc([cc[0] - w * s / 2, cc[1] - h * s / 2, cc[0] + w * s / 2, cc[1] + h * s / 2], a0, a1, fill=INK, width=width or max(2, int(6 * s)))

    bw_ = max(2, int(7 * s))

    def brow(x0, y0, x1, y1):
        d.line([H_(x0, y0), H_(x1, y1)], fill=INK, width=bw_)

    if e in ("neutral", "smirk"):
        dot(ex_l, ey); dot(ex_r, ey)
    elif e in ("happy", "laugh"):
        arc(ex_l, ey + 6, 28, 28, 200, 340); arc(ex_r, ey + 6, 28, 28, 200, 340)
    elif e == "shock":
        for x in (ex_l, ex_r):
            circle(H_(x, ey), 17, fill=(255, 255, 255, 255), outline=INK, width=max(2, int(4 * s)))
            dot(x + 2, ey, 5)
        brow(ex_l - 18, ey - 30, ex_l + 12, ey - 36); brow(ex_r - 12, ey - 36, ex_r + 18, ey - 30)
    elif e in ("angry", "determined"):
        dot(ex_l, ey + 2); dot(ex_r, ey + 2)
        dy = 14 if e == "angry" else 6
        brow(ex_l - 18, ey - 24, ex_l + 14, ey - 24 + dy); brow(ex_r - 14, ey - 24 + dy, ex_r + 18, ey - 24)
    elif e in ("sad", "cry"):
        dot(ex_l, ey + 4); dot(ex_r, ey + 4)
        brow(ex_l - 16, ey - 8, ex_l + 14, ey - 22); brow(ex_r - 14, ey - 22, ex_r + 16, ey - 8)
        if e == "cry":
            for x in (ex_l, ex_r):
                off = (t * 90) % 70
                circle(H_(x - 2, ey + 16 + off), 7, fill=(120, 190, 255, 230))
                d.line([H_(x - 2, ey + 12), H_(x - 2, ey + 12 + off)], fill=(120, 190, 255, 200), width=max(2, int(6 * s)))
    elif e == "worried":
        dot(ex_l, ey + 2); dot(ex_r, ey + 2)
        brow(ex_l - 16, ey - 14, ex_l + 14, ey - 28); brow(ex_r - 14, ey - 28, ex_r + 16, ey - 14)
        sx, sy = H_(R - 14, -36 + (t * 20) % 14)
        d.polygon([(sx, sy - 14 * s), (sx - 8 * s, sy + 4 * s), (sx + 8 * s, sy + 4 * s)], fill=(120, 190, 255, 240))
        circle((sx, sy + 5 * s), 8, fill=(120, 190, 255, 240))
    elif e == "wink":
        dot(ex_l, ey)
        arc(ex_r, ey + 6, 28, 28, 200, 340)
    else:   # closed
        brow(ex_l - 12, ey, ex_l + 12, ey); brow(ex_r - 12, ey, ex_r + 12, ey)

    if style.glasses:
        for x in (ex_l, ex_r):
            circle(H_(x, ey), 21, outline=INK, width=max(2, int(4 * s)))
        d.line([H_(ex_l + 21, ey), H_(ex_r - 21, ey)], fill=INK, width=max(2, int(4 * s)))

    mx, my = face_x, 40
    if style.mustache:
        for sg in (-1, 1):
            cc = H_(mx + sg * 17, my - 14)
            d.ellipse([cc[0] - 22 * s, cc[1] - 8 * s, cc[0] + 22 * s, cc[1] + 10 * s], fill=hair, outline=INK, width=max(2, int(3 * s)))

    dark_red = (120, 30, 40, 255)
    if e == "laugh":
        cc = H_(mx, my - 2)
        d.pieslice([cc[0] - 30 * s, cc[1] - 22 * s, cc[0] + 30 * s, cc[1] + 30 * s], start=0, end=180, fill=dark_red, outline=INK, width=max(2, int(4 * s)))
    elif speaking and e not in ("shock", "laugh"):
        o = 0.12 + 0.88 * max(0.0, min(1.0, mouth)) if mouth is not None else 0.35 + 0.65 * abs(math.sin(t * 13))
        cc = H_(mx, my)
        w, h = 34, 10 + 26 * o
        d.ellipse([cc[0] - w * s / 2, cc[1] - h * s / 2, cc[0] + w * s / 2, cc[1] + h * s / 2], fill=dark_red, outline=INK, width=max(2, int(4 * s)))
    elif e == "shock":
        cc = H_(mx, my + 4)
        d.ellipse([cc[0] - 15 * s, cc[1] - 21 * s, cc[0] + 15 * s, cc[1] + 21 * s], fill=dark_red, outline=INK, width=max(2, int(4 * s)))
    elif e in ("happy", "wink"):
        arc(mx, my - 8, 56, 40, 10, 170)
    elif e in ("angry", "sad", "worried", "cry"):
        arc(mx, my + 14, 44, 28, 200, 340)
    elif e == "smirk":
        d.line([H_(mx - 14, my + 2), H_(mx + 22, my - 6)], fill=INK, width=bw_)
    else:
        d.line([H_(mx - 16, my), H_(mx + 16, my)], fill=INK, width=bw_)

    # a hand that lands in front of the face (facepalm, thinking) must sit on top of the head
    for side, (pe, ph, hr) in arm_pts.items():
        if math.hypot(ph[0] - c[0], ph[1] - c[1]) < R * s * 1.05:
            limb(pe, ph)
            d.ellipse([ph[0] - hr, ph[1] - hr, ph[0] + hr, ph[1] + hr],
                      fill=(60, 200, 90, 255) if style.gloves else skin, outline=INK, width=max(2, int(3 * s)))

    # ── hats ──
    if style.hat == "boater":
        base = H_(0, -R + 8)
        d.ellipse([base[0] - 75 * s, base[1] - 15 * s + 6 * s, base[0] + 75 * s, base[1] + 15 * s + 6 * s], fill=(238, 224, 190, 255), outline=INK, width=ow)
        top = H_(0, -R - 14)
        d.rounded_rectangle([top[0] - 46 * s, top[1] - 24 * s, top[0] + 46 * s, top[1] + 24 * s], radius=int(10 * s), fill=(238, 224, 190, 255), outline=INK, width=ow)
        d.rectangle([top[0] - 45 * s, top[1] + 4 * s, top[0] + 45 * s, top[1] + 20 * s], fill=(50, 50, 60, 255))
    elif style.hat == "cap":
        d.pieslice([c[0] - R * s * 1.04, c[1] - R * s * 1.04, c[0] + R * s * 1.04, c[1] + R * s * 1.04],
                   start=185, end=355, fill=style.primary + (255,), outline=INK, width=ow)
        b = H_(R * 0.55, -R * 0.42)
        d.ellipse([b[0] - 4 * s, b[1] - 10 * s, b[0] + 70 * s, b[1] + 14 * s], fill=style.primary + (255,), outline=INK, width=ow)

    # ── held prop ──
    if prop:
        hand, la = hands.get(prop.get("hand", "f"), hands["f"])
        _draw_prop(d, prop["type"], hand, P, s, t)

    out = img.reduce(SS) if SS > 1 else img
    return out, int(fx / SS), int(fy / SS)


# ── held props ───────────────────────────────────────────────────────────────
def _draw_prop(d: ImageDraw.ImageDraw, kind: str, hand, P, s: float, t: float) -> None:
    """Draw a prop gripped at `hand` (logical coords).  Prop space: x forward, y up (negative)."""
    hx, hy = hand
    ow = max(2, int(4 * s))

    def pts(*xy):
        return [P(hx + x, hy + y) for x, y in xy]

    def poly(fill, *xy, width=ow):
        p = pts(*xy)
        d.polygon(p, fill=fill)
        d.line(p + [p[0]], fill=INK, width=width, joint="curve")

    gold, gold2 = (242, 192, 48, 255), (255, 226, 120, 255)
    if kind == "trophy":
        poly(gold, (-5, -26), (5, -26), (5, -48), (-5, -48))                                  # stem
        poly(gold, (-22, -8), (22, -8), (18, -26), (-18, -26))                                # base
        poly(gold, (-30, -98), (30, -98), (22, -70), (10, -50), (-10, -50), (-22, -70))       # bowl
        for sg in (-1, 1):                                                                    # handles
            c = P(hx + sg * 36, hy - 82)
            d.arc([c[0] - 14 * s, c[1] - 16 * s, c[0] + 14 * s, c[1] + 16 * s], 0, 360, fill=INK, width=max(2, int(6 * s)))
        d.line(pts((-16, -90), (-10, -66)), fill=gold2, width=max(2, int(5 * s)))
        spark = 0.5 + 0.5 * math.sin(t * 8)
        c = P(hx + 18, hy - 104)
        r = (5 + 4 * spark) * s
        d.polygon([(c[0], c[1] - r * 2), (c[0] + r, c[1]), (c[0], c[1] + r * 2), (c[0] - r, c[1])], fill=(255, 255, 255, 255))
    elif kind == "newspaper":
        poly((238, 232, 214, 255), (-8, -78), (52, -88), (60, -6), (0, 4))
        for i in range(5):
            y = -68 + i * 14
            d.line(pts((2, y + 2), (50, y - 6)), fill=(110, 108, 100, 255), width=max(1, int(3 * s)))
        poly((60, 60, 66, 255), (0, -76), (44, -84), (46, -72), (2, -64), width=2)
    elif kind in ("card_yellow", "card_red"):
        col = (250, 214, 40, 255) if kind == "card_yellow" else (220, 40, 40, 255)
        poly(col, (-20, -94), (20, -94), (20, 0), (-20, 0))
    elif kind == "flag":
        d.line(pts((0, 0), (0, -170)), fill=INK, width=max(2, int(7 * s)))
        wave = math.sin(t * 6) * 6
        poly((230, 60, 60, 255), (0, -170), (80, -156 + wave), (0, -118), width=3)
    elif kind == "megaphone":
        poly((225, 225, 230, 255), (0, -16), (0, 12), (84, 34), (84, -38))
        poly((200, 50, 50, 255), (-16, -12), (0, -16), (0, 12), (-16, 8))
    elif kind == "phone":
        poly((40, 40, 48, 255), (-14, -44), (14, -44), (14, 4), (-14, 4))
        poly((150, 215, 255, 255), (-10, -38), (10, -38), (10, -4), (-10, -4), width=2)
    elif kind == "microphone":
        d.line(pts((0, 0), (0, -54)), fill=INK, width=max(2, int(8 * s)))
        c = P(hx, hy - 66)
        r = 17 * s
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(150, 154, 164, 255), outline=INK, width=ow)
        for k in (-8, 0, 8):
            d.line([(c[0] - r * 0.7, c[1] + k * s * 0.6), (c[0] + r * 0.7, c[1] + k * s * 0.6)], fill=(80, 84, 94, 255), width=max(1, int(2 * s)))
    elif kind == "ball":
        c = P(hx + 8, hy - 26)
        r = 30 * s
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(250, 250, 250, 255), outline=INK, width=ow)
        d.regular_polygon((c[0], c[1], r * 0.42), 5, fill=INK)
