"""Compile a shot list into per-second camera keyframes + tracking constraints."""
from __future__ import annotations
import math
import time
from .easing import apply_easing
from .models import Shot, CameraKeyframe, MOVE_LANGUAGE
from .qc import analyse_shot

def keyframes_for(shot: Shot) -> list[CameraKeyframe]:
    """One keyframe per second plus the exact end frame."""
    travel = shot.travel()
    times = [float(t) for t in range(int(math.floor(shot.duration_s)) + 1)]
    if times[-1] < shot.duration_s:
        times.append(shot.duration_s)
    frames = []
    for t in times:
        p = apply_easing(shot.easing, t / shot.duration_s)
        frames.append(CameraKeyframe(
            t_s=t, pan_deg=travel["pan"] * p, tilt_deg=travel["tilt"] * p,
            dolly_m=travel["dolly"] * p, roll_deg=travel["roll"] * p,
            focal_mm=shot.lens_mm * (1.0 + (travel["focal"] - 1.0) * p),
            lateral_m=travel["lateral"] * p, height_m=travel["height"] * p))
    return frames

def tracking_constraints(shot: Shot) -> dict:
    """Subject-framing constraints a renderer / operator must honour."""
    # Horizontal FOV for a full-frame sensor at this focal length.
    hfov = 2 * math.degrees(math.atan(18.0 / shot.lens_mm))
    speed_factor = {"still": 1.0, "slow": 0.75, "fast": 0.5}[shot.subject_speed]
    return {
        "subject": shot.subject,
        "keep_subject_in": "centre third" if shot.subject_speed != "fast" else "leading third",
        "headroom_fraction": 0.12,
        "horizontal_fov_deg": round(hfov, 1),
        "max_subject_drift_fraction": round(0.18 * speed_factor, 3),
        "focus": "continuous subject tracking" if shot.subject_speed != "still"
                 else "locked on subject, rack only on intent change",
        "min_subject_frame_height_fraction": 0.25 if shot.lens_mm >= 50 else 0.15,
        "note": "Constraints are compiled intent for the render backend, "
                "not a guarantee any model honours them exactly.",
    }

def camera_prompt(shot: Shot) -> str:
    travel = shot.travel()
    parts = [shot.scene_intent.rstrip("."),
             f"Camera: {MOVE_LANGUAGE[shot.move]} over {shot.duration_s:g} seconds",
             f"{shot.lens_mm:g}mm lens"]
    if abs(travel["pan"]) >= 5:
        parts.append(f"pan {'right' if travel['pan'] > 0 else 'left'} "
                     f"{abs(travel['pan']):.0f} degrees with {shot.easing.replace('_', ' ')} easing")
    if abs(travel["dolly"]) >= 0.3:
        parts.append(f"{'push in' if travel['dolly'] > 0 else 'pull back'} "
                     f"{abs(travel['dolly']):.1f} metres")
    if abs(travel["focal"] - 1) >= 0.08:
        parts.append(f"focal length {shot.lens_mm:g}mm to "
                     f"{shot.lens_mm * travel['focal']:.0f}mm")
    parts.append(f"keep {shot.subject} framed in the "
                 f"{'leading' if shot.subject_speed == 'fast' else 'centre'} third, "
                 "stable horizon, no jitter, cinematic motion")
    return ". ".join(parts) + "."

def compile_shot_list(data: dict, thresholds: dict | None = None) -> dict:
    if not isinstance(data, dict) or "shots" not in data:
        raise ValueError("shot list must be a JSON object with a 'shots' array")
    shots = [Shot.from_dict(s) for s in data["shots"]]
    if not shots:
        raise ValueError("shot list contains no shots")
    ids = [s.id for s in shots]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate shot ids: {ids}")
    started = time.perf_counter()
    compiled, cursor = [], 0.0
    for shot in shots:
        frames = keyframes_for(shot)
        compiled.append({
            "id": shot.id, "scene_intent": shot.scene_intent,
            "subject": shot.subject, "move": shot.move,
            "move_language": MOVE_LANGUAGE[shot.move],
            "duration_s": shot.duration_s, "timeline_start_s": round(cursor, 3),
            "timeline_end_s": round(cursor + shot.duration_s, 3),
            "lens_mm": shot.lens_mm, "easing": shot.easing,
            "travel": {k: round(v, 4) for k, v in shot.travel().items()},
            "keyframes": [f.to_dict() for f in frames],
            "tracking": tracking_constraints(shot),
            "qc": analyse_shot(shot, thresholds),
            "camera_prompt": camera_prompt(shot),
        })
        cursor += shot.duration_s
    scores = [c["qc"]["smoothness_score"] for c in compiled]
    plan = {
        "project": data.get("project", "Untitled"),
        "compiled_by": "MotionForge AI 1.0.0",
        "honest_scope": "MotionForge plans/compiles camera motion and emits job "
                        "manifests. A GPU/hosted backend renders footage; no "
                        "footage is fabricated here.",
        "shot_count": len(compiled),
        "total_duration_s": round(cursor, 3),
        "keyframe_count": sum(len(c["keyframes"]) for c in compiled),
        "mean_smoothness_score": round(sum(scores) / len(scores), 1),
        "flagged_shots": [c["id"] for c in compiled if c["qc"]["flags"]],
        "compile_runtime_ms": round((time.perf_counter() - started) * 1000, 2),
        "shots": compiled,
    }
    return plan
