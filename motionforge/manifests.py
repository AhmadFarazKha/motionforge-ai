"""Job manifests for render backends. Manifests are data — nothing is executed.

Targets: Wan 2.2 (open text/image-to-video), LTX-Video via ComfyUI node
graphs, a generic hosted text-to-video API shape, and an ffmpeg zoompan
preview manifest for checking framing on a still before spending GPU time.
"""
from __future__ import annotations
import math

NEGATIVE = ("jitter, shaky camera, warped geometry, morphing subject, "
            "extra limbs, text, watermark, abrupt cuts inside the shot")

def wan_manifest(plan: dict, fps: int = 16, width: int = 832, height: int = 480) -> dict:
    jobs = []
    for s in plan["shots"]:
        frames = int(round(s["duration_s"] * fps))
        frames = frames + (1 - frames % 4) % 4  # round up to a 4n+1 frame count
        jobs.append({
            "shot_id": s["id"], "model": "wan2.2-t2v (backend-defined checkpoint)",
            "prompt": s["camera_prompt"], "negative_prompt": NEGATIVE,
            "width": width, "height": height, "fps": fps,
            "num_frames": frames, "seed": None,
            "camera_keyframes": s["keyframes"],
            "tracking": s["tracking"],
            "note": "Camera language is embedded in the prompt; keyframes are "
                    "carried for backends/control nets that accept them.",
        })
    return {"backend": "wan2.2", "project": plan["project"], "jobs": jobs}

def ltx_comfyui_manifest(plan: dict, fps: int = 24, width: int = 768, height: int = 512) -> dict:
    jobs = []
    for s in plan["shots"]:
        jobs.append({
            "shot_id": s["id"],
            "workflow_hint": "LTX-Video in ComfyUI: CheckpointLoader -> "
                             "CLIPTextEncode(prompt/negative) -> EmptyLTXVLatentVideo "
                             "-> LTXVConditioning -> KSampler -> VAEDecode -> SaveAnimatedWEBP/MP4",
            "positive_prompt": s["camera_prompt"], "negative_prompt": NEGATIVE,
            "width": width, "height": height, "fps": fps,
            "length_frames": int(round(s["duration_s"] * fps)) + 1,
            "camera_keyframes": s["keyframes"], "tracking": s["tracking"],
        })
    return {"backend": "ltx-video-comfyui", "project": plan["project"], "jobs": jobs}

def hosted_manifest(plan: dict) -> dict:
    jobs = []
    for s in plan["shots"]:
        jobs.append({
            "shot_id": s["id"], "endpoint_shape": "POST /v1/text-to-video (provider-defined)",
            "prompt": s["camera_prompt"], "negative_prompt": NEGATIVE,
            "duration_s": s["duration_s"], "aspect_ratio": "16:9",
            "camera": {"move": s["move"], "move_language": s["move_language"],
                       "lens_mm": s["lens_mm"], "easing": s["easing"],
                       "keyframes": s["keyframes"]},
            "subject_tracking": s["tracking"],
        })
    return {"backend": "hosted-text-to-video", "project": plan["project"], "jobs": jobs}

def ffmpeg_zoompan_manifest(plan: dict, still: str = "reference_still.png",
                            fps: int = 24, width: int = 1280, height: int = 720) -> dict:
    """Preview manifest: approximate each move on a still with zoompan.

    This is a framing preview only — zoompan cannot reproduce true dolly,
    orbit or parallax, and the manifest says so per shot.
    """
    jobs = []
    for s in plan["shots"]:
        travel = s["travel"]
        frames = max(2, int(round(s["duration_s"] * fps)))
        z_start = 1.0
        z_end = max(1.0, min(2.5, travel["focal"] + max(0.0, travel["dolly"]) * 0.12))
        if travel["dolly"] < 0 or travel["focal"] < 1:
            z_start, z_end = max(1.0, min(2.5, 1.0 / max(0.4, travel["focal"])
                                         + abs(travel["dolly"]) * 0.1)), 1.0
        pan_px = travel["pan"] / 60.0 * width  # rough deg->px framing shift
        z_expr = f"{z_start:.3f}+({z_end - z_start:.3f})*on/{frames}"
        x_expr = f"iw/2-(iw/zoom/2)+({pan_px:.0f})*on/{frames}"
        vf = (f"zoompan=z='{z_expr}':x='{x_expr}':y='ih/2-(ih/zoom/2)'"
              f":d={frames}:s={width}x{height}:fps={fps}")
        jobs.append({
            "shot_id": s["id"], "move": s["move"],
            "command": ["ffmpeg", "-y", "-loop", "1", "-i", still,
                        "-vf", vf, "-t", f"{s['duration_s']:g}",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        f"preview_{s['id']}.mp4"],
            "preview_only": "zoompan approximates zoom/pan framing on a still; "
                            "it is not dolly/orbit/parallax and not final footage.",
        })
    return {"backend": "ffmpeg-zoompan-preview", "project": plan["project"],
            "input_still": still, "jobs": jobs}

def all_manifests(plan: dict) -> dict[str, dict]:
    return {
        "wan22_manifest.json": wan_manifest(plan),
        "ltx_comfyui_manifest.json": ltx_comfyui_manifest(plan),
        "hosted_t2v_manifest.json": hosted_manifest(plan),
        "ffmpeg_zoompan_manifest.json": ffmpeg_zoompan_manifest(plan),
    }
