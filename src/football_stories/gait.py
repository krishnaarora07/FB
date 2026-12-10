"""Procedural walk and run cycles.

The cycle phase is driven by *distance travelled*, and every planted foot moves backwards under the
body at exactly the body's speed, so feet never skate.  Legs are solved with two-bone IK from those
foot targets.  The cycle follows the classic key poses: contact (heel strike, body low), down,
passing (body high, swing leg tucked), up -- plus heel-to-toe roll, a lifted swing foot, opposite
arm swing, torso lean and a head that trails the body.
"""
from __future__ import annotations

import math

from .rig import ANKLE, SHIN


def _sm(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def stride_for(speed_u: float, run: bool) -> float:
    """Distance (rig units) covered by one full gait cycle for a character moving at `speed_u` units/s."""
    cycle_time = 0.50 if run else 0.84
    lo, hi = (300.0, 460.0) if run else (130.0, 270.0)
    return max(lo, min(hi, speed_u * cycle_time))


def _foot(s: float, L: float, st: float, lift_max: float):
    """(x relative to the hip joint, extra ankle height, foot angle: + = toe up) at foot phase s."""
    if s < st:                                                    # stance: planted, sliding back under the body
        u = s / st
        x = L / 2 - L * u
        ang = 16.0 * (1 - u / 0.14) if u < 0.14 else (0.0 if u < 0.62 else -40.0 * ((u - 0.62) / 0.38) ** 1.3)
        lift = 22.0 * math.sin(math.radians(max(ang, 0.0))) + 34.0 * math.sin(math.radians(max(-ang, 0.0)))
        return x, lift, ang
    w = (s - st) / (1 - st)                                       # swing: lift, pass, reach
    x = -L / 2 + L * _sm(w)
    ls = 34.0 * math.sin(math.radians(40.0))
    le = 22.0 * math.sin(math.radians(16.0))
    lift = lift_max * math.sin(math.pi * w ** 0.85) + ls * (1 - w) ** 2 + le * w ** 2
    ang = -40.0 + 56.0 * _sm(w)
    return x, lift, ang


def cycle(phi: float, D: float, run: bool) -> dict:
    """Pose data for gait phase `phi` (0..1, wraps) and stride length `D`."""
    phi %= 1.0
    st = 0.38 if run else 0.62
    L = st * D
    lift_max = 70.0 if run else 34.0
    reach = 2 * SHIN * 0.985
    hc = math.sqrt(max(0.0, reach ** 2 - (L / 2) ** 2)) + ANKLE        # hip height at contact
    if run:
        hip_h = hc - 8 + 24 * (0.5 + 0.5 * math.cos(4 * math.pi * (phi - 0.425)))
    else:
        hip_h = hc - 1 + 8 * (0.5 + 0.5 * math.cos(4 * math.pi * (phi - 0.30)))
    ff = _foot(phi, L, st, lift_max)
    fb = _foot((phi + 0.5) % 1.0, L, st, lift_max)
    half = max(L / 2, 1.0)
    swing = 58.0 if run else 27.0
    a_f = swing * (fb[0] / half)                                   # arm swings with the *opposite* leg
    a_b = swing * (ff[0] / half)

    def elbow(a):
        fwd = max(0.0, a) / swing
        return (92 + 22 * fwd) if run else (12 + 20 * fwd)

    return {
        "hip_h": hip_h,
        "feet": {"f": (ff[0], ANKLE + ff[1], ff[2]), "b": (fb[0], ANKLE + fb[1], fb[2])},
        "a_f": a_f, "a_b": a_b, "e_f": elbow(a_f), "e_b": elbow(a_b),
        "lean": (15.0 if run else 4.0) + (2.2 if run else 1.4) * math.sin(4 * math.pi * phi),
        "roll": (2.5 if run else 1.5) * math.sin(2 * math.pi * phi),
    }
