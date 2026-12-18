"""Motion-smoothness QC: velocity / acceleration / jerk scoring.

The compiled path is re-sampled at 10 Hz; finite differences give angular
velocity (deg/s, pan+tilt+roll combined), acceleration (deg/s^2) and jerk
(deg/s^3). A 0-100 smoothness score penalises peak jerk, peak acceleration
and direction reversals. Flags name the failure an editor would see:
whip-pan, jitter, abrupt start/stop, excessive roll rate.
"""
from __future__ import annotations
import math
from .easing import apply_easing
from .models import Shot

DEFAULT_THRESHOLDS = {
    "whip_pan_deg_s": 45.0,      # peak pan velocity above this = whip
    "jitter_jerk_deg_s3": 260.0,  # peak jerk above this = jitter risk
    "abrupt_accel_deg_s2": 90.0,
    "roll_rate_deg_s": 6.0,
}

def sample_path(shot: Shot, hz: float = 10.0) -> list[dict]:
    travel = shot.travel()
    n = max(2, int(round(shot.duration_s * hz)) + 1)
    rows = []
    for i in range(n):
        t = shot.duration_s * i / (n - 1)
        p = apply_easing(shot.easing, t / shot.duration_s)
        rows.append({
            "t": t, "pan": travel["pan"] * p, "tilt": travel["tilt"] * p,
            "roll": travel["roll"] * p, "dolly": travel["dolly"] * p,
            "focal": shot.lens_mm * (1.0 + (travel["focal"] - 1.0) * p),
        })
    return rows

def _diffs(values: list[float], dt: float) -> list[float]:
    return [(b - a) / dt for a, b in zip(values, values[1:])]

def analyse_shot(shot: Shot, thresholds: dict | None = None) -> dict:
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    rows = sample_path(shot)
    dt = rows[1]["t"] - rows[0]["t"]
    pan_v = _diffs([r["pan"] for r in rows], dt)
    tilt_v = _diffs([r["tilt"] for r in rows], dt)
    roll_v = _diffs([r["roll"] for r in rows], dt)
    ang_v = [math.sqrt(p * p + t * t + r * r) for p, t, r in zip(pan_v, tilt_v, roll_v)]
    # signed dominant-axis velocity for accel/jerk (pan if it moves, else tilt/roll)
    travel = shot.travel()
    axis = max(("pan", "tilt", "roll"), key=lambda k: abs(travel[k]))
    axis_v = _diffs([r[axis] for r in rows], dt)
    accel = _diffs(axis_v, dt)
    jerk = _diffs(accel, dt) if len(accel) > 1 else [0.0]
    peak_v = max(ang_v) if ang_v else 0.0
    peak_pan_v = max((abs(v) for v in pan_v), default=0.0)
    peak_roll_v = max((abs(v) for v in roll_v), default=0.0)
    dolly_v = _diffs([r["dolly"] for r in rows], dt)
    peak_dolly_v = max((abs(v) for v in dolly_v), default=0.0)
    peak_a = max((abs(v) for v in accel), default=0.0)
    peak_j = max((abs(v) for v in jerk), default=0.0)
    reversals = sum(1 for a, b in zip(axis_v, axis_v[1:])
                    if a * b < 0 and abs(a) > 0.5 and abs(b) > 0.5)
    flags = []
    if peak_pan_v > th["whip_pan_deg_s"]:
        flags.append(f"whip-pan: peak pan velocity {peak_pan_v:.1f} deg/s "
                     f"> {th['whip_pan_deg_s']:.0f} — intentional only as a transition")
    if peak_j > th["jitter_jerk_deg_s3"]:
        flags.append(f"jitter risk: peak jerk {peak_j:.0f} deg/s^3 "
                     f"> {th['jitter_jerk_deg_s3']:.0f} — lengthen the shot or soften easing")
    if peak_a > th["abrupt_accel_deg_s2"]:
        flags.append(f"abrupt accel: {peak_a:.0f} deg/s^2 > {th['abrupt_accel_deg_s2']:.0f}")
    if peak_roll_v > th["roll_rate_deg_s"]:
        flags.append(f"excessive roll rate {peak_roll_v:.1f} deg/s")
    if reversals:
        flags.append(f"{reversals} direction reversal(s) on {axis} axis")
    # Smoothness: saturating penalties; a gentle eased move lands in the 90s.
    score = 100.0
    score -= 42.0 * peak_j / (peak_j + 180.0)
    score -= 26.0 * peak_a / (peak_a + 70.0)
    score -= 18.0 * peak_v / (peak_v + 55.0)
    score -= 6.0 * reversals
    score = max(0.0, min(100.0, score))
    grade = ("cinematic" if score >= 85 else "smooth" if score >= 70
             else "energetic" if score >= 50 else "rough — review")
    return {
        "shot_id": shot.id, "move": shot.move, "duration_s": shot.duration_s,
        "peak_angular_velocity_deg_s": round(peak_v, 2),
        "peak_pan_velocity_deg_s": round(peak_pan_v, 2),
        "peak_dolly_velocity_m_s": round(peak_dolly_v, 2),
        "peak_acceleration_deg_s2": round(peak_a, 2),
        "peak_jerk_deg_s3": round(peak_j, 2),
        "direction_reversals": reversals,
        "smoothness_score": round(score, 1), "grade": grade, "flags": flags,
    }
