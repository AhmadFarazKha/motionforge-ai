"""Easing curves mapping normalised time t in [0,1] to progress in [0,1]."""
from __future__ import annotations
import math

def _clamp(t: float) -> float:
    return max(0.0, min(1.0, t))

def linear(t: float) -> float:
    return _clamp(t)

def ease_in(t: float) -> float:
    t = _clamp(t); return t * t

def ease_out(t: float) -> float:
    t = _clamp(t); return 1.0 - (1.0 - t) ** 2

def ease_in_out(t: float) -> float:
    t = _clamp(t)
    return 2 * t * t if t < 0.5 else 1.0 - ((-2 * t + 2) ** 2) / 2

def smoothstep(t: float) -> float:
    t = _clamp(t); return t * t * (3 - 2 * t)

def ease_in_out_cubic(t: float) -> float:
    t = _clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1.0 - ((-2 * t + 2) ** 3) / 2

def ease_out_sine(t: float) -> float:
    return math.sin(_clamp(t) * math.pi / 2)

EASINGS = {
    "linear": linear, "ease_in": ease_in, "ease_out": ease_out,
    "ease_in_out": ease_in_out, "smoothstep": smoothstep,
    "ease_in_out_cubic": ease_in_out_cubic, "ease_out_sine": ease_out_sine,
}

def apply_easing(name: str, t: float) -> float:
    if name not in EASINGS:
        raise ValueError(f"unknown easing {name!r}; choose from {sorted(EASINGS)}")
    return EASINGS[name](t)
