"""Data models and the camera-move vocabulary."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict

# Default total travel per move: pan_deg, tilt_deg, dolly_m (toward subject +),
# roll_deg, focal_factor (end/start), lateral_m, height_m.
MOVE_PRESETS: dict[str, dict[str, float]] = {
    "static":         dict(pan=0, tilt=0, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "pan_left":       dict(pan=-28, tilt=0, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "pan_right":      dict(pan=28, tilt=0, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "tilt_up":        dict(pan=0, tilt=18, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "tilt_down":      dict(pan=0, tilt=-18, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "dolly_in":       dict(pan=0, tilt=0, dolly=2.4, roll=0, focal=1.0, lateral=0, height=0),
    "dolly_out":      dict(pan=0, tilt=0, dolly=-2.4, roll=0, focal=1.0, lateral=0, height=0),
    "tracking_left":  dict(pan=-10, tilt=0, dolly=0, roll=0, focal=1.0, lateral=-3.0, height=0),
    "tracking_right": dict(pan=10, tilt=0, dolly=0, roll=0, focal=1.0, lateral=3.0, height=0),
    "orbit_left":     dict(pan=-22, tilt=2, dolly=0.4, roll=0, focal=1.0, lateral=-2.6, height=0),
    "orbit_right":    dict(pan=22, tilt=2, dolly=0.4, roll=0, focal=1.0, lateral=2.6, height=0),
    "crane_up":       dict(pan=0, tilt=-8, dolly=-0.6, roll=0, focal=1.0, lateral=0, height=2.2),
    "crane_down":     dict(pan=0, tilt=8, dolly=0.6, roll=0, focal=1.0, lateral=0, height=-2.2),
    "zoom_in":        dict(pan=0, tilt=0, dolly=0, roll=0, focal=1.8, lateral=0, height=0),
    "zoom_out":       dict(pan=0, tilt=0, dolly=0, roll=0, focal=0.55, lateral=0, height=0),
    "roll_cw":        dict(pan=0, tilt=0, dolly=0.3, roll=7, focal=1.0, lateral=0, height=0),
    "roll_ccw":       dict(pan=0, tilt=0, dolly=0.3, roll=-7, focal=1.0, lateral=0, height=0),
    "whip_pan_right": dict(pan=85, tilt=0, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "whip_pan_left":  dict(pan=-85, tilt=0, dolly=0, roll=0, focal=1.0, lateral=0, height=0),
    "push_orbit_right": dict(pan=16, tilt=1, dolly=1.6, roll=0, focal=1.15, lateral=1.8, height=0.2),
    "reveal_crane":   dict(pan=12, tilt=-10, dolly=-1.2, roll=0, focal=0.85, lateral=0, height=2.8),
}

MOVE_LANGUAGE = {
    "static": "locked-off static camera",
    "pan_left": "slow pan left", "pan_right": "slow pan right",
    "tilt_up": "gentle tilt up", "tilt_down": "gentle tilt down",
    "dolly_in": "smooth dolly-in toward the subject",
    "dolly_out": "smooth dolly-out revealing the scene",
    "tracking_left": "lateral tracking shot moving left alongside the subject",
    "tracking_right": "lateral tracking shot moving right alongside the subject",
    "orbit_left": "slow orbital arc to the left around the subject",
    "orbit_right": "slow orbital arc to the right around the subject",
    "crane_up": "rising crane shot", "crane_down": "descending crane shot",
    "zoom_in": "slow zoom-in", "zoom_out": "slow zoom-out",
    "roll_cw": "subtle clockwise Dutch roll", "roll_ccw": "subtle counter-clockwise Dutch roll",
    "whip_pan_right": "fast whip pan right", "whip_pan_left": "fast whip pan left",
    "push_orbit_right": "push-in while arcing right around the subject",
    "reveal_crane": "crane-up reveal pulling back from the subject",
}

@dataclass
class Shot:
    id: str
    scene_intent: str
    subject: str
    duration_s: float
    move: str
    lens_mm: float = 35.0
    easing: str = "ease_in_out"
    intensity: float = 1.0
    subject_speed: str = "still"   # still | slow | fast
    overrides: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "Shot":
        if not isinstance(d, dict):
            raise ValueError("each shot must be a JSON object")
        for key in ("id", "scene_intent", "subject", "duration_s", "move"):
            if key not in d:
                raise ValueError(f"shot missing required field {key!r}: {d!r}")
        shot = cls(
            id=str(d["id"]), scene_intent=str(d["scene_intent"]),
            subject=str(d["subject"]), duration_s=float(d["duration_s"]),
            move=str(d["move"]), lens_mm=float(d.get("lens_mm", 35.0)),
            easing=str(d.get("easing", "ease_in_out")),
            intensity=float(d.get("intensity", 1.0)),
            subject_speed=str(d.get("subject_speed", "still")),
            overrides=dict(d.get("overrides", {})),
        )
        shot.validate()
        return shot

    def validate(self) -> None:
        if self.move not in MOVE_PRESETS:
            raise ValueError(f"shot {self.id}: unknown move {self.move!r}; "
                             f"choose from {sorted(MOVE_PRESETS)}")
        if not (0.5 <= self.duration_s <= 60):
            raise ValueError(f"shot {self.id}: duration_s must be 0.5-60, got {self.duration_s}")
        if not (10 <= self.lens_mm <= 200):
            raise ValueError(f"shot {self.id}: lens_mm must be 10-200, got {self.lens_mm}")
        if not (0.1 <= self.intensity <= 3.0):
            raise ValueError(f"shot {self.id}: intensity must be 0.1-3.0, got {self.intensity}")
        if self.subject_speed not in ("still", "slow", "fast"):
            raise ValueError(f"shot {self.id}: subject_speed must be still|slow|fast")
        bad = set(self.overrides) - {"pan", "tilt", "dolly", "roll", "focal", "lateral", "height"}
        if bad:
            raise ValueError(f"shot {self.id}: unknown override keys {sorted(bad)}")

    def travel(self) -> dict[str, float]:
        """Total camera travel for this shot (preset x intensity, then overrides)."""
        base = MOVE_PRESETS[self.move]
        out = {}
        for k, v in base.items():
            if k == "focal":
                out[k] = 1.0 + (v - 1.0) * self.intensity
            else:
                out[k] = v * self.intensity
        for k, v in self.overrides.items():
            out[k] = float(v)
        return out

@dataclass
class CameraKeyframe:
    t_s: float
    pan_deg: float
    tilt_deg: float
    dolly_m: float
    roll_deg: float
    focal_mm: float
    lateral_m: float
    height_m: float

    def to_dict(self) -> dict:
        return {k: round(v, 4) for k, v in asdict(self).items()}
