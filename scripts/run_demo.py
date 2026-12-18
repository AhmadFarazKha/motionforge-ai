#!/usr/bin/env python3
"""Run the MotionForge AI demo on the bundled fictional shot list.

Produces from real output only: outputs/camera_plan.json + 4 manifests
(via the real CLI), outputs/camera_chart.png (pan/focal paths + smoothness),
outputs/cli_output.png (real CLI text rendered), outputs/measured.json.
Chart/CLI images need Pillow; the motionforge package is pure stdlib.
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from motionforge.compiler import compile_shot_list  # noqa: E402

BG, PANEL, TEXT, MUTED = (11, 18, 38), (16, 24, 52), (248, 250, 252), (148, 163, 184)
ACCENT, GREEN, AMBER, RED = (56, 189, 248), (34, 197, 94), (245, 158, 11), (244, 63, 94)
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")

def font(size, bold=False, mono=False):
    from PIL import ImageFont
    name = "DejaVuSansMono-Bold.ttf" if mono and bold else \
        "DejaVuSansMono.ttf" if mono else \
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)

def run_cli() -> str:
    proc = subprocess.run(
        [sys.executable, "-m", "motionforge", "compile",
         "--shots", "examples/lanterns_shot_list.json",
         "--config", "examples/policy.json", "--out-dir", "outputs"],
        cwd=ROOT, capture_output=True, text=True, check=True)
    return proc.stdout

def camera_chart(plan, path: Path) -> None:
    from PIL import Image, ImageDraw
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((48, 34), "MotionForge AI — compiled camera paths", font=font(40, True), fill=TEXT)
    d.text((48, 88), f"{plan['project']}  ·  {plan['shot_count']} shots  ·  "
                     f"{plan['total_duration_s']:g}s  ·  {plan['keyframe_count']} keyframes  ·  "
                     f"mean smoothness {plan['mean_smoothness_score']}/100",
           font=font(24), fill=MUTED)
    # top panel: pan angle over timeline
    x0, y0, x1, y1 = 90, 150, 1550, 500
    d.rounded_rectangle([x0, y0, x1, y1], 16, fill=PANEL, outline=(51, 65, 105), width=2)
    d.text((x0 + 20, y0 + 14), "Pan angle per shot (deg, eased keyframes)", font=font(23, True), fill=ACCENT)
    total = plan["total_duration_s"]
    colours = [ACCENT, GREEN, AMBER, (167, 139, 250), RED, (45, 212, 191), (251, 146, 60)]
    for i, s in enumerate(plan["shots"]):
        pts = []
        for k in s["keyframes"]:
            x = x0 + 30 + (s["timeline_start_s"] + k["t_s"]) / total * (x1 - x0 - 60)
            y = (y0 + y1) / 2 + 20 - k["pan_deg"] * 1.55
            pts.append((x, y))
        if len(pts) > 1:
            d.line(pts, fill=colours[i % len(colours)], width=5)
        for x, y in pts:
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=colours[i % len(colours)])
        d.text((pts[0][0], y1 - 38), s["id"], font=font(20, True), fill=colours[i % len(colours)])
    mid_y = (y0 + y1) / 2 + 20
    d.line([(x0 + 30, mid_y), (x1 - 30, mid_y)], fill=(71, 85, 105), width=1)
    # bottom panel: smoothness bars
    bx0, by0, bx1, by1 = 90, 540, 1550, 845
    d.rounded_rectangle([bx0, by0, bx1, by1], 16, fill=PANEL, outline=(51, 65, 105), width=2)
    d.text((bx0 + 20, by0 + 14), "Motion-smoothness QC score per shot (/100)", font=font(23, True), fill=ACCENT)
    n = len(plan["shots"])
    slot = (bx1 - bx0 - 80) / n
    for i, s in enumerate(plan["shots"]):
        score = s["qc"]["smoothness_score"]
        colour = GREEN if score >= 85 else AMBER if score >= 70 else RED
        bar_h = score / 100 * 165
        x = bx0 + 40 + i * slot
        d.rounded_rectangle([x, by1 - 60 - bar_h, x + slot - 36, by1 - 60], 8, fill=colour)
        d.text((x, by1 - 60 - bar_h - 34), f"{score:g}", font=font(24, True), fill=TEXT)
        d.text((x, by1 - 48), s["id"], font=font(20, True), fill=MUTED)
        d.text((x, by1 - 26), s["move"][:16], font=font(16), fill=MUTED)
    img.save(path)

def cli_image(text: str, path: Path) -> None:
    from PIL import Image, ImageDraw
    lines = text.rstrip("\n").split("\n")
    fnt = font(25, mono=True)
    probe = Image.new("RGB", (10, 10))
    pd = ImageDraw.Draw(probe)
    width = int(max(pd.textlength(l, font=fnt) for l in lines)) + 80
    height = 70 + len(lines) * 36 + 30
    img = Image.new("RGB", (max(width, 1100), height), (8, 12, 30))
    d = ImageDraw.Draw(img)
    d.ellipse([28, 22, 46, 40], fill=RED); d.ellipse([56, 22, 74, 40], fill=AMBER)
    d.ellipse([84, 22, 102, 40], fill=GREEN)
    d.text((120, 18), "python -m motionforge compile --shots examples/lanterns_shot_list.json",
           font=font(21, mono=True), fill=MUTED)
    y = 70
    for line in lines:
        colour = RED if "!" in line or "FLAGS" in line else \
            ACCENT if line.startswith("MotionForge") else TEXT
        d.text((40, y), line, font=fnt, fill=colour)
        y += 36
    img.save(path)

def main() -> None:
    cli_text = run_cli()
    print(cli_text)
    data = json.loads((ROOT / "examples" / "lanterns_shot_list.json").read_text())
    policy = json.loads((ROOT / "examples" / "policy.json").read_text())
    plan = compile_shot_list(data, policy.get("thresholds"))
    out = ROOT / "outputs"; out.mkdir(exist_ok=True)
    camera_chart(plan, out / "camera_chart.png")
    cli_image(cli_text, out / "cli_output.png")
    measured = {
        "project": plan["project"], "shots": plan["shot_count"],
        "total_duration_s": plan["total_duration_s"],
        "keyframes": plan["keyframe_count"],
        "mean_smoothness_score": plan["mean_smoothness_score"],
        "flagged_shots": plan["flagged_shots"],
        "compile_runtime_ms": plan["compile_runtime_ms"],
        "moves_used": sorted({s["move"] for s in plan["shots"]}),
        "per_shot": [{"id": s["id"], "move": s["move"], "duration_s": s["duration_s"],
                      "lens_mm": s["lens_mm"],
                      "smoothness": s["qc"]["smoothness_score"],
                      "peak_angular_velocity_deg_s": s["qc"]["peak_angular_velocity_deg_s"],
                      "peak_jerk_deg_s3": s["qc"]["peak_jerk_deg_s3"],
                      "flags": s["qc"]["flags"]} for s in plan["shots"]],
        "manifests": ["wan22_manifest.json", "ltx_comfyui_manifest.json",
                      "hosted_t2v_manifest.json", "ffmpeg_zoompan_manifest.json"],
        "runtime_dependencies": 0,
    }
    (out / "measured.json").write_text(json.dumps(measured, indent=2))
    print(json.dumps(measured, indent=2))

if __name__ == "__main__":
    main()
