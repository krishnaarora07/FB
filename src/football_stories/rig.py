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
    pants: tuple | None = None




def ease(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def _wrap(d: float) -> float:
    return (d + 180.0) % 360.0 - 180.0


def lerp_pose(a: dict, b: dict, k: float) -> dict:
    """Interpolate joint angles along the *shortest arc* (no 250-degree elbow whips); bob is linear."""
    out = {}
    for key in a:
        if key == "bob":
            out[key] = a[key] + (b[key] - a[key]) * k
        else:
            out[key] = a[key] + _wrap(b[key] - a[key]) * k
    return out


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


# Local drawing box (pre-scale units): x in [-350, 350], y in [-770, 70]; the body origin is on the floor.
BOX_W, BOX_H, BOX_TOP = 700, 840, 770
TORSO, HEAD_R, ARM, SHIN = 172, 88, 76, 98
ANKLE = 16                 # ankle height above the floor when the foot is planted
CANON = 1.8                # the renderer draws sprites at this fixed scale and resamples them to the screen


def _leg_extent(h: float, k: float) -> float:
    """Vertical reach of a leg from hip to ankle."""
    return SHIN * math.cos(math.radians(h)) + SHIN * math.cos(math.radians(h - k))


def _dir(angle_deg, length):
    a = math.radians(angle_deg)
    return (math.sin(a) * length, math.cos(a) * length)


def leg_ik(dx: float, dy: float) -> tuple[float, float]:
    """Two-bone IK. (dx, dy) = ankle offset from the hip joint (x forward, y down). Returns (hip angle,
    knee bend) in degrees with the knee bending forward."""
    d = max(20.0, min(math.hypot(dx, dy), 2 * SHIN * 0.9995))
    th = math.atan2(dx, dy)
    al = math.acos(d / (2 * SHIN))
    return math.degrees(th + al), math.degrees(2 * al)


def idle_stance(pose: dict) -> tuple[float, dict]:
    """(hip height above the floor, {side: (ankle x relative to its hip joint, ankle height, foot angle)})
    for a keyframed pose: the lowest foot stands on the floor unless the pose is a jump."""
    ext = max(_leg_extent(pose["h_f"], pose["k_f"]), _leg_extent(pose["h_b"], pose["k_b"]))
    hip_h = ext + ANKLE + pose["bob"]
    feet = {}
    for side in ("f", "b"):
        h, k = pose["h_" + side], pose["k_" + side]
        ko, fo = _dir(h, SHIN), _dir(h - k, SHIN)
        fxr, fdy = ko[0] + fo[0], ko[1] + fo[1]
        ang = -22.0 * min(1.0, pose["bob"] / 40.0)            # toes point down in the air
        feet[side] = (fxr, hip_h - fdy, ang)
    return hip_h, feet


def _shade(c, k):
    return (int(c[0] * k), int(c[1] * k), int(c[2] * k), 255)


def _cap(d, p0, p1, r0, r1, fill):
    """Tapered capsule between two points (radii in pixels)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    d.polygon([(p0[0] + nx * r0, p0[1] + ny * r0), (p1[0] + nx * r1, p1[1] + ny * r1),
               (p1[0] - nx * r1, p1[1] - ny * r1), (p0[0] - nx * r0, p0[1] - ny * r0)], fill=fill)
    d.ellipse([p0[0] - r0, p0[1] - r0, p0[0] + r0, p0[1] + r0], fill=fill)
    d.ellipse([p1[0] - r1, p1[1] - r1, p1[0] + r1, p1[1] + r1], fill=fill)


def default_pants(style: "Style") -> tuple:
    if style.pants is not None:
        return tuple(style.pants)
    if style.outfit == "jersey":
        return (30, 38, 92)
    if style.outfit == "casual":
        return (58, 78, 128)
    p = style.primary
    return (int(p[0] * 0.62), int(p[1] * 0.62), int(p[2] * 0.62))


def draw_character(style: Style, pose: dict, expr: str, speaking: bool, t: float, facing: int, scale: float,
                   mouth: float | None = None, prop: dict | None = None, feet: dict | None = None,
                   hip_h: float | None = None, drag: float = 0.0, torso_roll: float = 0.0) -> tuple[Image.Image, int, int]:
    """Return (rgba image, feet_x_in_image, feet_y_in_image) drawn at `scale` image pixels per rig unit.

    feet / hip_h override the pose's legs (used by the walk cycle); `drag` (rig units, + = trailing
    backwards) swings loose cloth; `torso_roll` adds a little chest rotation on top of the pose lean.
    """
    s = scale * SS
    W, H = int(BOX_W * s), int(BOX_H * s)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fx, fy = W / 2, BOX_TOP * s

    def P(x, y):
        return (fx + facing * x * s, fy + y * s)

    ow = max(2, int(6 * s))
    skin_rgb = SKIN[style.skin]
    skin = skin_rgb + (255,)
    skin_d = _shade(skin_rgb, 0.86)
    pants = default_pants(style)
    pants_c = pants + (255,)

    def lerp(a, b, k):
        return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)

    breath = math.sin(t * 2.6)
    lean = pose["lean"] + torso_roll
    idle_h, idle_feet = idle_stance(pose)
    if feet is None:
        feet = idle_feet
    if hip_h is None:
        hip_h = idle_h
    hip = (2.0 * math.sin(t * 0.9), -hip_h)               # tiny weight shift keeps idle poses alive
    axis = _rot((0, -1), lean)
    nrm = (-axis[1], axis[0])
    torso_len = TORSO * (1 + 0.012 * breath)
    neck = (hip[0] + axis[0] * torso_len, hip[1] + axis[1] * torso_len)
    HW_HIP, HW_SH = 50, 58
    chest = (hip[0] + axis[0] * (torso_len - 50), hip[1] + axis[1] * (torso_len - 50))

    # ground shadow stays on the floor even while jumping
    air = max(0.0, hip_h - (2 * SHIN + ANKLE) - 6)
    sh = 150 * s * max(0.5, 1 - air / 220)
    d.ellipse([fx - sh, fy - 14 * s, fx + sh, fy + 18 * s], fill=(0, 0, 0, 70))

    # ── legs ──
    jersey_like = style.outfit == "jersey"
    leg_geo = {}
    for side, hx in (("b", -16), ("f", 16)):
        top = (hip[0] + hx, hip[1])
        axr, ah, ang = feet[side]
        ankle_p = (top[0] + axr, -ah)
        h, k = leg_ik(ankle_p[0] - top[0], ankle_p[1] - top[1])
        ko = _dir(h, SHIN)
        knee = (top[0] + ko[0], top[1] + ko[1])
        leg_geo[side] = (top, knee, ankle_p, ang)

    def draw_leg(side, shade):
        top, knee, ankle_p, ang = leg_geo[side]
        pt, pk, pa = P(*top), P(*knee), P(*ankle_p)
        # outline pass
        _cap(d, pt, pk, 25 * s + ow, 20 * s + ow, INK)
        _cap(d, pk, pa, 20 * s + ow, 15 * s + ow, INK)
        if jersey_like:                                    # bare thigh/knee, shorts, socks
            _cap(d, pt, pk, 24 * s, 19 * s, _shade(skin_rgb, shade))
            _cap(d, pk, pa, 19 * s, 14 * s, _shade(skin_rgb, shade))
            _cap(d, pt, lerp(pt, pk, 0.62), 28 * s, 26 * s, _shade(pants, shade))
            _cap(d, lerp(pk, pa, 0.18), lerp(pk, pa, 0.95), 20.5 * s, 16 * s, _shade(style.secondary, shade))
        else:
            _cap(d, pt, pk, 24 * s, 19 * s, _shade(pants, shade))
            _cap(d, pk, pa, 19 * s, 14 * s, _shade(pants, shade))
        # shoe, rotated about the ankle
        boot = _shade(style.boots, shade)
        sole = (230, 230, 235, 255)
        shoe = [(-24, -8), (-26, 12), (-22, 20), (44, 20), (60, 14), (62, 4), (46, -2), (22, -12), (6, -12)]
        shoe = [_rot((x, y), -ang) for x, y in shoe]
        poly = [(pa[0] + facing * x * s, pa[1] + y * s) for x, y in shoe]
        d.polygon(poly, fill=boot)
        d.line(poly + [poly[0]], fill=INK, width=ow, joint="curve")
        sl = [_rot((x, y), -ang) for x, y in ((-24, 12), (-22, 20), (44, 20), (60, 14), (61, 9), (44, 12), (-24, 12))]
        sl = [(pa[0] + facing * x * s, pa[1] + y * s) for x, y in sl]
        d.polygon(sl, fill=sole)
        d.line(sl + [sl[0]], fill=INK, width=max(2, int(3 * s)), joint="curve")

    draw_leg("b", 0.82)

    # ── back arm (behind the torso) ──
    shoulder_base = (chest[0] + axis[0] * 14, chest[1] + axis[1] * 14)
    hands: dict[str, tuple] = {}
    arm_pts: dict[str, tuple] = {}
    sleeve_c = style.primary if style.outfit != "suit" else (112, 112, 120)
    if style.outfit == "suit":
        sleeve_c = style.primary
    long_sleeve = style.outfit in ("suit", "coat", "casual")

    def draw_arm(side, shade):
        ua = pose["a_" + side]
        la = ua + pose["e_" + side]
        rise = 14 * max(0.0, min(1.0, (abs(ua) - 50) / 90))            # shoulder lifts with the arm
        sg = 1 if side == "f" else -1
        sp = (shoulder_base[0] + nrm[0] * (HW_SH - 8) * sg + axis[0] * rise,
              shoulder_base[1] + nrm[1] * (HW_SH - 8) * sg + axis[1] * rise)
        eo, ho = _dir(ua, ARM), _dir(la, ARM)
        elbow = (sp[0] + eo[0], sp[1] + eo[1])
        hand = (elbow[0] + ho[0], elbow[1] + ho[1])
        ps, pe, ph = P(*sp), P(*elbow), P(*hand)
        _cap(d, ps, pe, 18 * s + ow, 15 * s + ow, INK)
        _cap(d, pe, ph, 15 * s + ow, 12 * s + ow, INK)
        _cap(d, ps, pe, 17 * s, 14 * s, _shade(skin_rgb, shade))
        _cap(d, pe, ph, 14 * s, 11 * s, _shade(skin_rgb, shade))
        if long_sleeve:
            _cap(d, ps, lerp(pe, ph, 0.78), 17 * s, 13.5 * s, _shade(sleeve_c, shade))
            _cap(d, lerp(pe, ph, 0.74), lerp(pe, ph, 0.84), 14 * s, 13.5 * s, _shade(style.secondary if style.outfit == "suit" else sleeve_c, shade * 0.9))
        else:
            _cap(d, ps, lerp(ps, pe, 0.85), 18.5 * s, 16 * s, _shade(sleeve_c, shade))
        if style.armband and side == "f":
            a, b = lerp(ps, pe, 0.45), lerp(ps, pe, 0.68)
            _cap(d, a, b, 19 * s, 18 * s, INK)
            _cap(d, a, b, 15 * s, 14 * s, (250, 210, 40, 255))
        hr = (21 if style.gloves else 15) * s
        hand_c = (60, 200, 90, 255) if style.gloves else _shade(skin_rgb, shade)
        d.ellipse([ph[0] - hr, ph[1] - hr, ph[0] + hr, ph[1] + hr], fill=hand_c, outline=INK, width=max(2, int(3.5 * s)))
        if not style.gloves:                                                            # thumb
            tdx, tdy = ph[0] - pe[0], ph[1] - pe[1]
            tl = math.hypot(tdx, tdy) or 1.0
            tp = (ph[0] + (tdx / tl) * hr * 0.55 - (tdy / tl) * hr * 0.7 * facing, ph[1] + (tdy / tl) * hr * 0.55 + (tdx / tl) * hr * 0.7 * facing)
            d.ellipse([tp[0] - hr * 0.38, tp[1] - hr * 0.38, tp[0] + hr * 0.38, tp[1] + hr * 0.38], fill=hand_c, outline=INK, width=max(2, int(3 * s)))
        hands[side] = (hand, la)
        arm_pts[side] = (pe, ph, hr)

    draw_arm("b", 0.84)

    # ── long coat tails (drawn behind the torso, flaring with movement) ──
    if style.outfit == "coat":
        down = (-axis[0], -axis[1])
        sway = -drag * 0.6
        tails = [
            P(hip[0] - nrm[0] * (HW_HIP + 16) + down[0] * 105 + sway, hip[1] - nrm[1] * (HW_HIP + 16) + down[1] * 105),
            P(hip[0] + nrm[0] * (HW_HIP + 16) + down[0] * 105 + sway, hip[1] + nrm[1] * (HW_HIP + 16) + down[1] * 105),
            P(hip[0] + nrm[0] * HW_HIP, hip[1] + nrm[1] * HW_HIP),
            P(hip[0] - nrm[0] * HW_HIP, hip[1] - nrm[1] * HW_HIP),
        ]
        d.polygon(tails, fill=style.primary)
        d.line(tails + [tails[0]], fill=INK, width=ow, joint="curve")

    draw_leg("f", 1.0)

    # ── torso: a rounded body, not a plank ──
    ph_, pc_ = P(*hip), P(*chest)
    _cap(d, ph_, pc_, HW_HIP * s + ow, HW_SH * s + ow, INK)
    body_c = style.primary + (255,)
    _cap(d, ph_, pc_, HW_HIP * s, HW_SH * s, body_c)
    if jersey_like:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for k in (-0.62, 0.0, 0.62):                                            # vertical stripes
            a = (hip[0] + nrm[0] * HW_HIP * k, hip[1] + nrm[1] * HW_HIP * k)
            b = (chest[0] + nrm[0] * HW_SH * k, chest[1] + nrm[1] * HW_SH * k)
            ld.line([P(*a), P(*b)], fill=style.secondary + (255,), width=int(15 * s))
        mask = Image.new("L", (W, H), 0)
        _cap(ImageDraw.Draw(mask), ph_, pc_, HW_HIP * s - 2, HW_SH * s - 2, 255)
        img.paste(layer, (0, 0), Image.composite(layer.getchannel("A"), Image.new("L", (W, H), 0), mask))
        d = ImageDraw.Draw(img)
    # belt / hem line
    hem_a, hem_b = (hip[0] - nrm[0] * (HW_HIP - 6) + axis[0] * 14, hip[1] - nrm[1] * (HW_HIP - 6) + axis[1] * 14), \
                   (hip[0] + nrm[0] * (HW_HIP - 6) + axis[0] * 14, hip[1] + nrm[1] * (HW_HIP - 6) + axis[1] * 14)
    d.line([P(*hem_a), P(*hem_b)], fill=_shade(style.primary, 0.7), width=max(2, int(7 * s)))

    # neck (skin) between torso and head
    hang = lean + pose["tilt"]
    hc_off = _rot((0, -HEAD_R * 0.9), hang)
    hc = (neck[0] + hc_off[0], neck[1] + hc_off[1] + breath * 3)
    nk0 = (chest[0] + axis[0] * 30, chest[1] + axis[1] * 30)
    _cap(d, P(*nk0), P(*hc), 17 * s + ow, 17 * s + ow, INK)
    _cap(d, P(*nk0), P(*hc), 17 * s, 17 * s, skin)

    if style.outfit in ("suit", "coat"):
        mid = (neck[0] - axis[0] * 4, neck[1] - axis[1] * 4)
        v_bottom = (neck[0] - axis[0] * 92, neck[1] - axis[1] * 92)
        tri = [P(mid[0] - nrm[0] * 30, mid[1] - nrm[1] * 30), P(mid[0] + nrm[0] * 30, mid[1] + nrm[1] * 30), P(*v_bottom)]
        d.polygon(tri, fill=style.secondary)
        d.line(tri + [tri[0]], fill=INK, width=max(2, int(4 * s)))
        lap = _shade(style.primary, 0.78)
        for sg in (-1, 1):                                                       # jacket lapels
            l = [P(mid[0] + sg * nrm[0] * 30, mid[1] + sg * nrm[1] * 30), P(*v_bottom),
                 P(mid[0] + sg * nrm[0] * 52 - axis[0] * 20, mid[1] + sg * nrm[1] * 52 - axis[1] * 20)]
            d.polygon(l, fill=lap, outline=INK)
        bt = (neck[0] - axis[0] * 16, neck[1] - axis[1] * 16)
        red = (200, 30, 40, 255)
        for sg in (-1, 1):
            tri2 = [P(*bt), P(bt[0] + sg * nrm[0] * 26 - axis[0] * 11, bt[1] + sg * nrm[1] * 26 - axis[1] * 11),
                    P(bt[0] + sg * nrm[0] * 26 + axis[0] * 11, bt[1] + sg * nrm[1] * 26 + axis[1] * 11)]
            d.polygon(tri2, fill=red)
    elif jersey_like:
        collar = P(neck[0] - axis[0] * 8, neck[1] - axis[1] * 8)
        d.ellipse([collar[0] - 30 * s, collar[1] - 14 * s, collar[0] + 30 * s, collar[1] + 12 * s], fill=style.secondary + (255,), outline=INK, width=ow)
        if style.number:
            cx, cy = (hip[0] + chest[0]) / 2 + axis[0] * 6, (hip[1] + chest[1]) / 2 + axis[1] * 6
            d.text(P(cx, cy), style.number, font=_font(int(66 * s)), fill=(255, 255, 255, 255), anchor="mm",
                   stroke_width=max(2, int(4.5 * s)), stroke_fill=INK)
    else:   # casual: hoodie neckline + pocket
        collar = P(neck[0] - axis[0] * 6, neck[1] - axis[1] * 6)
        d.ellipse([collar[0] - 28 * s, collar[1] - 12 * s, collar[0] + 28 * s, collar[1] + 12 * s], fill=_shade(style.primary, 0.8), outline=INK, width=ow)

    # ── scarf ──
    if style.scarf:
        sc = tuple(style.scarf) + (255,)
        nk = P(neck[0] - axis[0] * 6, neck[1] - axis[1] * 6)
        d.ellipse([nk[0] - 46 * s, nk[1] - 16 * s, nk[0] + 46 * s, nk[1] + 16 * s], fill=sc, outline=INK, width=ow)
        wave = math.sin(t * 3) * 8 - drag * 1.4
        tail = [P(neck[0] + nrm[0] * 24, neck[1] + nrm[1] * 24),
                P(neck[0] + nrm[0] * 44 + wave, neck[1] + nrm[1] * 44 + 70),
                P(neck[0] + nrm[0] * 16 + wave, neck[1] + nrm[1] * 16 + 78),
                P(neck[0] + nrm[0] * 4, neck[1] + nrm[1] * 4 + 6)]
        d.polygon(tail, fill=sc, outline=INK)

    # ── front arm (over the torso) ──
    draw_arm("f", 1.0)

    # ── head ──
    R = HEAD_R

    def H_(dx, dy):
        r = _rot((dx, dy), hang)
        return P(hc[0] + r[0], hc[1] + r[1])

    def circle(c, r, **kw):
        d.ellipse([c[0] - r * s, c[1] - r * s, c[0] + r * s, c[1] + r * s], **kw)

    hair = style.hair_color + (255,)
    if style.hair == "afro":
        circle(H_(0, -10), R * 1.32, fill=hair, outline=INK, width=ow)
    elif style.hair == "long":
        c0, c1 = H_(-R * 1.05, -R * 0.5), H_(R * 1.05, 150)
        d.rounded_rectangle([min(c0[0], c1[0]), min(c0[1], c1[1]), max(c0[0], c1[0]), max(c0[1], c1[1])],
                            radius=int(40 * s), fill=hair, outline=INK, width=ow)
    elif style.hair == "bun":
        circle(H_(-6 - drag * 0.2, -R - 22), 30, fill=hair, outline=INK, width=ow)

    for ex in (-R + 2, R - 2):
        circle(H_(ex, 8), 17, fill=skin, outline=INK, width=ow)
        circle(H_(ex, 8), 8, fill=skin_d)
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
            d.polygon([H_(k * 24 - 16, -R + 8), H_(k * 24 - drag * 0.2, -R - 34 + abs(k) * 6), H_(k * 24 + 16, -R + 8)], fill=hair, outline=INK)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "afro":
        d.pieslice(head_box, start=205, end=335, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "long" or style.hair == "bun":
        d.pieslice(head_box, start=198, end=342, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)
    elif style.hair == "tuft":
        for k in (-1, 0, 1):
            d.line([H_(k * 14, -R + 4), H_(k * 22 - drag * 0.3, -R - 26)], fill=INK, width=max(2, int(7 * s)))

    if style.beard:                                                      # a crescent around the chin
        outer = [H_((R - 3) * math.cos(math.radians(a)), (R - 3) * math.sin(math.radians(a))) for a in range(28, 153, 8)]
        inner = [H_(0.80 * (R - 3) * math.cos(math.radians(a)), 0.62 * (R - 3) * math.sin(math.radians(a)) + 6) for a in range(152, 27, -8)]
        d.polygon(outer + inner, fill=hair)
        circle(P(*hc), R, outline=INK, width=ow + 1)

    # ── face ──
    face_x = 12
    ex_l, ex_r, ey = face_x - 32, face_x + 32, -8
    blink = (t % 3.3) < 0.11
    e = "closed" if (blink and expr in ("neutral", "smirk", "determined", "worried")) else expr
    white = (255, 255, 255, 255)
    lw_ = max(2, int(4 * s))

    def eye(x, y, ry=20, look=5):
        cc = H_(x, y)
        d.ellipse([cc[0] - 17 * s, cc[1] - ry * s, cc[0] + 17 * s, cc[1] + ry * s], fill=white, outline=INK, width=lw_)
        pc = H_(x + look, y + 2)
        pr = 9 * s
        d.ellipse([pc[0] - pr, pc[1] - pr, pc[0] + pr, pc[1] + pr], fill=INK)
        d.ellipse([pc[0] - pr * 0.1 + pr * 0.1, pc[1] - pr * 0.7, pc[0] + pr * 0.55, pc[1] - pr * 0.1], fill=white)

    def arc(x, y, w, h, a0, a1, width=None):
        cc = H_(x, y)
        d.arc([cc[0] - w * s / 2, cc[1] - h * s / 2, cc[0] + w * s / 2, cc[1] + h * s / 2], a0, a1, fill=INK, width=width or max(2, int(6 * s)))

    bw_ = max(2, int(7 * s))

    def brow(x0, y0, x1, y1):
        d.line([H_(x0, y0), H_(x1, y1)], fill=INK, width=bw_)

    # nose and cheeks give the face some depth
    nc = H_(face_x + 14, 16)
    d.ellipse([nc[0] - 11 * s, nc[1] - 9 * s, nc[0] + 11 * s, nc[1] + 12 * s], fill=skin_d, outline=INK, width=max(2, int(3 * s)))
    if e in ("happy", "laugh", "wink", "smirk"):
        for x in (ex_l - 4, ex_r + 8):
            cc = H_(x, 28)
            d.ellipse([cc[0] - 15 * s, cc[1] - 8 * s, cc[0] + 15 * s, cc[1] + 8 * s], fill=(240, 120, 120, 120))

    if e == "neutral":
        eye(ex_l, ey); eye(ex_r, ey)
        brow(ex_l - 14, ey - 30, ex_l + 14, ey - 33); brow(ex_r - 14, ey - 33, ex_r + 14, ey - 30)
    elif e == "smirk":
        eye(ex_l, ey, 18); eye(ex_r, ey, 15)
        brow(ex_l - 14, ey - 28, ex_l + 14, ey - 30); brow(ex_r - 14, ey - 38, ex_r + 14, ey - 30)
    elif e in ("happy", "laugh"):
        arc(ex_l, ey + 6, 32, 30, 200, 340); arc(ex_r, ey + 6, 32, 30, 200, 340)
        brow(ex_l - 14, ey - 30, ex_l + 14, ey - 34); brow(ex_r - 14, ey - 34, ex_r + 14, ey - 30)
    elif e == "shock":
        for x in (ex_l, ex_r):
            cc = H_(x, ey)
            d.ellipse([cc[0] - 21 * s, cc[1] - 26 * s, cc[0] + 21 * s, cc[1] + 26 * s], fill=white, outline=INK, width=lw_)
            d.ellipse([cc[0] - 5 * s + 3 * s, cc[1] - 5 * s, cc[0] + 5 * s + 3 * s, cc[1] + 5 * s], fill=INK)
        brow(ex_l - 18, ey - 40, ex_l + 12, ey - 48); brow(ex_r - 12, ey - 48, ex_r + 18, ey - 40)
    elif e in ("angry", "determined"):
        eye(ex_l, ey + 2, 14, 7); eye(ex_r, ey + 2, 14, 7)
        dy = 16 if e == "angry" else 8
        brow(ex_l - 20, ey - 28, ex_l + 16, ey - 28 + dy); brow(ex_r - 16, ey - 28 + dy, ex_r + 20, ey - 28)
    elif e in ("sad", "cry"):
        eye(ex_l, ey + 4, 17, 4); eye(ex_r, ey + 4, 17, 4)
        brow(ex_l - 16, ey - 12, ex_l + 14, ey - 28); brow(ex_r - 14, ey - 28, ex_r + 16, ey - 12)
        if e == "cry":
            for x in (ex_l, ex_r):
                off = (t * 90) % 70
                circle(H_(x - 2, ey + 22 + off), 7, fill=(120, 190, 255, 230))
                d.line([H_(x - 2, ey + 18), H_(x - 2, ey + 18 + off)], fill=(120, 190, 255, 200), width=max(2, int(6 * s)))
    elif e == "worried":
        eye(ex_l, ey + 2, 18, 6); eye(ex_r, ey + 2, 18, 6)
        brow(ex_l - 16, ey - 18, ex_l + 14, ey - 34); brow(ex_r - 14, ey - 34, ex_r + 16, ey - 18)
        sx, sy = H_(R - 14, -36 + (t * 20) % 14)
        d.polygon([(sx, sy - 14 * s), (sx - 8 * s, sy + 4 * s), (sx + 8 * s, sy + 4 * s)], fill=(120, 190, 255, 240))
        circle((sx, sy + 5 * s), 8, fill=(120, 190, 255, 240))
    elif e == "wink":
        eye(ex_l, ey)
        arc(ex_r, ey + 6, 32, 30, 200, 340)
        brow(ex_l - 14, ey - 30, ex_l + 14, ey - 33)
    else:   # closed
        brow(ex_l - 14, ey, ex_l + 14, ey); brow(ex_r - 14, ey, ex_r + 14, ey)

    if style.glasses:
        for x in (ex_l, ex_r):
            circle(H_(x, ey), 25, outline=INK, width=max(2, int(4.5 * s)))
        d.line([H_(ex_l + 25, ey), H_(ex_r - 25, ey)], fill=INK, width=max(2, int(4.5 * s)))

    mx, my = face_x, 50
    if style.mustache:
        for sg in (-1, 1):
            cc = H_(mx + sg * 17, my - 16)
            d.ellipse([cc[0] - 22 * s, cc[1] - 8 * s, cc[0] + 22 * s, cc[1] + 10 * s], fill=hair, outline=INK, width=max(2, int(3 * s)))

    dark_red = (120, 30, 40, 255)
    if e == "laugh":
        cc = H_(mx, my - 4)
        d.pieslice([cc[0] - 32 * s, cc[1] - 24 * s, cc[0] + 32 * s, cc[1] + 32 * s], start=0, end=180, fill=dark_red, outline=INK, width=max(2, int(4 * s)))
    elif speaking and e not in ("shock", "laugh"):
        o = 0.12 + 0.88 * max(0.0, min(1.0, mouth)) if mouth is not None else 0.35 + 0.65 * abs(math.sin(t * 13))
        cc = H_(mx, my)
        w, h = 36, 10 + 28 * o
        d.ellipse([cc[0] - w * s / 2, cc[1] - h * s / 2, cc[0] + w * s / 2, cc[1] + h * s / 2], fill=dark_red, outline=INK, width=max(2, int(4 * s)))
        if o > 0.5:                                                                       # tongue
            tc_ = H_(mx, my + h * 0.22)
            d.ellipse([tc_[0] - 10 * s, tc_[1] - 4 * s, tc_[0] + 10 * s, tc_[1] + 6 * s], fill=(224, 100, 110, 255))
    elif e == "shock":
        cc = H_(mx, my + 4)
        d.ellipse([cc[0] - 16 * s, cc[1] - 22 * s, cc[0] + 16 * s, cc[1] + 22 * s], fill=dark_red, outline=INK, width=max(2, int(4 * s)))
    elif e in ("happy", "wink"):
        arc(mx, my - 8, 58, 42, 10, 170)
    elif e in ("angry", "sad", "worried", "cry"):
        arc(mx, my + 14, 46, 28, 200, 340)
    elif e == "smirk":
        d.line([H_(mx - 14, my + 2), H_(mx + 22, my - 8)], fill=INK, width=bw_)
    else:
        d.line([H_(mx - 16, my), H_(mx + 16, my)], fill=INK, width=bw_)

    # a hand that lands in front of the face (facepalm, thinking) must sit on top of the head
    for side, (pe, ph, hr) in arm_pts.items():
        if math.hypot(ph[0] - c[0], ph[1] - c[1]) < R * s * 1.05:
            _cap(d, pe, ph, 14 * s + ow, 12 * s + ow, INK)
            _cap(d, pe, ph, 14 * s, 11 * s, skin)
            d.ellipse([ph[0] - hr, ph[1] - hr, ph[0] + hr, ph[1] + hr],
                      fill=(60, 200, 90, 255) if style.gloves else skin, outline=INK, width=max(2, int(3.5 * s)))

    # ── hats ──
    if style.hat == "boater":
        base = H_(0, -R + 8)
        d.ellipse([base[0] - 78 * s, base[1] - 15 * s + 6 * s, base[0] + 78 * s, base[1] + 15 * s + 6 * s], fill=(238, 224, 190, 255), outline=INK, width=ow)
        top = H_(0, -R - 14)
        d.rounded_rectangle([top[0] - 48 * s, top[1] - 24 * s, top[0] + 48 * s, top[1] + 24 * s], radius=int(10 * s), fill=(238, 224, 190, 255), outline=INK, width=ow)
        d.rectangle([top[0] - 47 * s, top[1] + 4 * s, top[0] + 47 * s, top[1] + 20 * s], fill=(50, 50, 60, 255))
    elif style.hat == "cap":
        d.pieslice([c[0] - R * s * 1.04, c[1] - R * s * 1.04, c[0] + R * s * 1.04, c[1] + R * s * 1.04],
                   start=185, end=355, fill=style.primary + (255,), outline=INK, width=ow)
        b = H_(R * 0.55, -R * 0.42)
        d.ellipse([b[0] - 4 * s, b[1] - 10 * s, b[0] + 72 * s, b[1] + 14 * s], fill=style.primary + (255,), outline=INK, width=ow)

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
