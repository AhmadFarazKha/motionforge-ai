"""MotionForge CLI: compile a shot list, or inspect the move vocabulary."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .compiler import compile_shot_list
from .manifests import all_manifests
from .models import MOVE_PRESETS, MOVE_LANGUAGE
from .easing import EASINGS

def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def cmd_compile(args) -> int:
    data = _load(args.shots)
    thresholds = _load(args.config).get("thresholds") if args.config else None
    plan = compile_shot_list(data, thresholds)
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "camera_plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    for name, manifest in all_manifests(plan).items():
        (out / name).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"MotionForge AI — {plan['project']}")
    print(f"Shots compiled : {plan['shot_count']}  "
          f"({plan['total_duration_s']:g}s total, {plan['keyframe_count']} keyframes)")
    print(f"Mean smoothness: {plan['mean_smoothness_score']}/100   "
          f"compile time {plan['compile_runtime_ms']} ms")
    for s in plan["shots"]:
        qc = s["qc"]
        flag = f"  FLAGS: {len(qc['flags'])}" if qc["flags"] else ""
        print(f"  {s['id']:<6} {s['move']:<18} {s['duration_s']:>4g}s  "
              f"{s['lens_mm']:g}mm  smoothness {qc['smoothness_score']:>5}/100 "
              f"({qc['grade']})  peak {qc['peak_angular_velocity_deg_s']} deg/s{flag}")
        for f in qc["flags"]:
            print(f"         ! {f}")
    print(f"Wrote camera_plan.json + 4 manifests to {out}/")
    print("Honest scope: plans/compiles camera motion; GPU backend renders footage.")
    return 0

def cmd_moves(args) -> int:
    print("Camera moves (preset travel at intensity 1.0):")
    for name, p in MOVE_PRESETS.items():
        print(f"  {name:<18} pan {p['pan']:+g}  tilt {p['tilt']:+g}  "
              f"dolly {p['dolly']:+g}m  roll {p['roll']:+g}  focal x{p['focal']:g}"
              f"   — {MOVE_LANGUAGE[name]}")
    print("Easings:", ", ".join(sorted(EASINGS)))
    return 0

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="motionforge",
        description="Camera-choreography compiler for AI video.")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("compile", help="compile a shot-list JSON into plan + manifests")
    c.add_argument("--shots", required=True, help="shot list JSON")
    c.add_argument("--config", help="optional policy JSON with QC thresholds")
    c.add_argument("--out-dir", default="outputs")
    c.set_defaults(func=cmd_compile)
    m = sub.add_parser("moves", help="list camera moves and easings")
    m.set_defaults(func=cmd_moves)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
