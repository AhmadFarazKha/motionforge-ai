# MotionForge AI

**A camera-choreography compiler for AI video** — pure Python standard library, zero runtime dependencies, Python 3.10+.

MotionForge AI takes a shot list (scene intent, subject, duration, camera move, lens) and compiles it the way a compiler treats source code: per-second camera keyframes (pan / tilt / dolly / roll / focal length / lateral / height, shaped by easing curves), subject-tracking constraints, a motion-smoothness QC pass (velocity, acceleration and jerk scoring that flags whip-pans and jitter before you spend GPU time), and ready-to-run job manifests for Wan 2.2, LTX-Video in ComfyUI, hosted text-to-video APIs, and an ffmpeg zoompan framing preview — with precise camera language embedded in every prompt.

> **Honest scope:** MotionForge *plans and compiles* camera motion and emits job manifests. It does not render footage and never fabricates any — a GPU or hosted backend renders the actual video from the emitted manifests.

> Built by **Ahmad Faraz Khan**, Senior Full-Stack AI Engineer, based in Islamabad, Pakistan, working with teams in Rawalpindi, across Pakistan, and remote worldwide.

![Camera paths chart](outputs/camera_chart.png)

![CLI output](outputs/cli_output.png)

## The problem

AI video generators are good at texture and bad at cinematography. You type "cinematic dolly shot" and get a random drift, a jittery pan, or a subject that slides out of frame — and you only find out after a slow, expensive render. Typical local demos stop at one lucky prompt. There is no planning layer where a director can say *"orbit left 22 degrees over seven seconds on a 40mm lens, ease in-out cubic, keep the elder in the centre third"* and have that intent compiled, checked for smoothness, and translated into the dialect each backend understands.

MotionForge AI is that planning layer, deterministically:

- **A move vocabulary, not adjectives** — 21 named moves (dolly, orbit, tracking, crane, whip pan, push-orbit, reveal crane…) each with real travel values in degrees/metres, scalable by intensity and overridable per axis.
- **Eased keyframe paths** — 7 easing curves shape per-second keyframes for pan, tilt, dolly, roll, focal length, lateral and height, so motion starts and settles like a real camera head instead of snapping linearly.
- **Smoothness QC before rendering** — the path is re-sampled at 10 Hz; finite differences give peak angular velocity, acceleration and jerk. A 0–100 score plus named flags (whip-pan, jitter risk, abrupt accel, excessive roll, direction reversals) catch the shots that would look broken.
- **Subject-tracking constraints** — framing third, headroom, horizontal FOV from the actual lens, max subject drift by subject speed, and focus behaviour, compiled per shot.
- **Four backend manifests** — Wan 2.2 jobs (4n+1 frame counts), LTX-Video/ComfyUI workflow hints, a generic hosted text-to-video shape, and an ffmpeg zoompan preview manifest — each carrying the camera prompt, negative prompt, keyframes and tracking constraints.

## Features

| Area | What it does |
|---|---|
| Shot-list input | JSON: `id`, `scene_intent`, `subject`, `duration_s`, `move`, `lens_mm`, `easing`, `intensity`, `subject_speed`, per-axis `overrides`; fully validated |
| Move presets | 21 moves with degree/metre travel values; intensity scaling; focal travel interpolates from 1.0 |
| Easing | linear, ease-in, ease-out, ease-in-out, smoothstep, ease-in-out-cubic, ease-out-sine |
| Keyframes | One per second plus exact end frame; pan/tilt/dolly/roll/focal/lateral/height; contiguous timeline |
| Smoothness QC | 10 Hz resampling; peak velocity/acceleration/jerk; 0–100 score + grade; whip-pan/jitter/abrupt/roll/reversal flags; configurable thresholds |
| Tracking | Framing third, headroom, lens-derived FOV, drift budget, focus mode |
| Camera prompts | Move language + degrees/metres/focal range + easing + framing, embedded per shot |
| Manifests | `wan22_manifest.json`, `ltx_comfyui_manifest.json`, `hosted_t2v_manifest.json`, `ffmpeg_zoompan_manifest.json` (commands as data, never executed) |
| CLI | `motionforge compile` and `motionforge moves` |
| Demo | Original fictional 7-shot short, camera-path/smoothness chart, CLI screenshot, measured numbers |

## Architecture

```mermaid
flowchart TD
    A["Shot list JSON<br/>intent · subject · duration · move · lens"] --> B["Validation<br/>moves · bounds · overrides"]
    B --> C["Keyframe compiler<br/>21 move presets × intensity<br/>7 easing curves, per-second frames"]
    C --> D["Smoothness QC<br/>10 Hz resample · velocity / accel / jerk<br/>whip-pan + jitter flags"]
    C --> E["Subject tracking<br/>framing third · FOV · drift budget"]
    C --> F["Camera prompt builder<br/>degrees · metres · focal · easing"]
    D --> G["camera_plan.json"]
    E --> G
    F --> H["wan22_manifest.json"]
    F --> I["ltx_comfyui_manifest.json"]
    F --> J["hosted_t2v_manifest.json"]
    F --> K["ffmpeg_zoompan_manifest.json<br/>framing preview only"]
    H --> L["GPU / hosted render backend<br/>(renders actual footage)"]
    I --> L
    J --> L
```

## Measured results (bundled sample)

Sample: *Lanterns over the Indus*, an original fictional short written for this project (7 shots, 39 s). Numbers below are from `outputs/measured.json`, produced by `scripts/run_demo.py` on this machine.

| Metric | Measured |
|---|---|
| Shots compiled | 7 |
| Total duration | 39 s |
| Camera keyframes emitted | 46 |
| Distinct moves used | 7 (reveal crane, dolly-in, tracking, orbit, whip pan, crane-up, push-orbit) |
| Mean smoothness score | **92.2 / 100** |
| Best shot | S02 dolly-in, 100.0 / 100 |
| Flagged shots | 1 — S05 whip pan, peak pan velocity 82.9 deg/s (threshold 45), correctly flagged as transition-only |
| Manifests emitted | 4 (Wan 2.2, LTX-ComfyUI, hosted T2V, ffmpeg zoompan), 7 jobs each |
| Compile runtime | under 10 ms (exact value in `measured.json`) |
| Runtime dependencies | 0 |
| Tests | 40 passing (`python -m unittest discover -s tests`) |

Per-shot smoothness: S01 89.0 · S02 100.0 · S03 96.1 · S04 86.2 · S05 79.4 (flagged) · S06 98.1 · S07 96.9.

## Setup

Requires Python 3.10+. The package itself has **zero runtime dependencies**; `Pillow` is only needed to regenerate the demo chart/CLI images.

### Linux / macOS

```bash
git clone https://github.com/AhmadFarazKha/motionforge-ai.git
cd motionforge-ai
python3 -m motionforge compile \
  --shots examples/lanterns_shot_list.json \
  --config examples/policy.json \
  --out-dir outputs
```

### Windows (PowerShell)

```powershell
git clone https://github.com/AhmadFarazKha/motionforge-ai.git
cd motionforge-ai
py -m motionforge compile `
  --shots examples\lanterns_shot_list.json `
  --config examples\policy.json `
  --out-dir outputs
```

### Demo images + measured numbers (optional)

```bash
pip install Pillow   # demo only, not a runtime dependency
python3 scripts/run_demo.py
```

Windows PowerShell: `py -m pip install Pillow` then `py scripts\run_demo.py`.

### Tests

```bash
python3 -m unittest discover -s tests -v
```

## Usage

```bash
# Compile a shot list into plan + 4 manifests
python3 -m motionforge compile --shots my_shots.json --out-dir outputs

# List the 21 camera moves and 7 easings
python3 -m motionforge moves
```

Shot-list JSON (`examples/lanterns_shot_list.json`):

```json
{
  "project": "My short",
  "shots": [
    {"id": "S01", "scene_intent": "Dawn mist over a wide river",
     "subject": "the boatman", "duration_s": 6, "move": "reveal_crane",
     "lens_mm": 24, "easing": "ease_in_out_cubic", "subject_speed": "slow"},
    {"id": "S02", "scene_intent": "Close on hands lighting a lantern",
     "subject": "the hands", "duration_s": 5, "move": "dolly_in",
     "lens_mm": 50, "easing": "smoothstep", "intensity": 1.2,
     "overrides": {"dolly": 3.0}}
  ]
}
```

QC thresholds (`examples/policy.json`) are configurable: whip-pan velocity, jitter jerk, abrupt acceleration and roll-rate limits.

Rendering: feed `outputs/wan22_manifest.json` jobs to your Wan 2.2 pipeline, build the LTX workflow from `ltx_comfyui_manifest.json` in ComfyUI, POST the hosted manifest to your provider, or run the ffmpeg zoompan commands on a reference still to preview framing before spending GPU time. MotionForge never executes these itself.

## Project structure

```
motionforge-ai/
├── motionforge/       # package: models, easing, compiler, qc, manifests, cli
├── tests/             # 40 stdlib unittest tests
├── examples/          # fictional shot list + QC policy config
├── scripts/run_demo.py
├── outputs/           # plan, 4 manifests, chart, CLI shot, measured.json, demo video
├── pyproject.toml
└── README.md
```

## Limitations (read this)

- **Planning, not rendering.** No footage is produced; manifests are data for a GPU/hosted backend. There is no fake footage anywhere in this project.
- **Backends may not honour keyframes exactly.** Prompt-embedded camera language is a strong hint, not a guarantee; models without camera-control inputs can drift. The QC score rates the *planned* path, not a rendered result.
- **Smoothness is a calibrated heuristic.** Velocity/acceleration/jerk thresholds reflect common cinematography practice, not a learned perceptual model; an intentional whip pan will (correctly) be flagged for a human decision.
- **zoompan preview is framing only.** It approximates zoom/pan on a still; it cannot reproduce true dolly, orbit or parallax, and each manifest job says so.
- Subject tracking constraints are compiled intent; enforcing them in a render depends on the backend's control features.

## Roadmap

- Per-frame (24 fps) keyframe export and Bezier/spline path segments between moves
- Multi-move compound shots (e.g. dolly-in then orbit) with blended transitions
- Camera-control adapter for backends that accept pose trajectories
- Rendered-output QC: estimate optical-flow jerk on returned clips and compare with plan
- Storyboard thumbnail strip generated from keyframe framing

## Credits and licenses

- Sample short *Lanterns over the Indus* — original fictional shot list written for this project; any resemblance to real films is coincidental.
- Manifests target [Wan 2.2](https://github.com/Wan-Video/Wan2.2) (Apache-2.0), [LTX-Video](https://github.com/Lightricks/LTX-Video) via [ComfyUI](https://github.com/comfyanonymous/ComfyUI) (GPL-3.0), and [FFmpeg](https://ffmpeg.org) (LGPL/GPL depending on build); none are bundled, and their licenses apply to those tools, not to this planner.
- Demo chart/CLI images rendered with [Pillow](https://python-pillow.org) (HPND license); not a runtime dependency.
- This project is released under the MIT License — see [LICENSE](LICENSE).

## Author

**Ahmad Faraz Khan** — Senior Full-Stack AI Engineer specialising in generative AI, AI video tools, computer vision, LLM/RAG systems and production ML. Based in Islamabad, Pakistan, collaborating with teams in Rawalpindi and across Pakistan, and open to remote roles worldwide.

GitHub: https://github.com/AhmadFarazKha/motionforge-ai
