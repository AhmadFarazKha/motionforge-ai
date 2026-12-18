"""MotionForge AI tests — stdlib unittest, no network, no GPU."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from motionforge.compiler import compile_shot_list, keyframes_for, camera_prompt, tracking_constraints
from motionforge.easing import apply_easing, EASINGS
from motionforge.manifests import all_manifests, wan_manifest, ffmpeg_zoompan_manifest
from motionforge.models import Shot, MOVE_PRESETS
from motionforge.qc import analyse_shot
from motionforge.cli import main

def shot(**kw):
    base = dict(id="T1", scene_intent="A rider crosses a bridge",
                subject="the rider", duration_s=6, move="pan_right", lens_mm=35)
    base.update(kw)
    return Shot.from_dict(base)

SAMPLE = json.loads((ROOT / "examples" / "lanterns_shot_list.json").read_text())

class TestEasing(unittest.TestCase):
    def test_endpoints(self):
        for name in EASINGS:
            self.assertAlmostEqual(apply_easing(name, 0), 0.0)
            self.assertAlmostEqual(apply_easing(name, 1), 1.0)
    def test_monotonic(self):
        for name in EASINGS:
            vals = [apply_easing(name, t / 20) for t in range(21)]
            self.assertEqual(vals, sorted(vals), name)
    def test_clamps_out_of_range(self):
        self.assertEqual(apply_easing("linear", -1), 0.0)
        self.assertEqual(apply_easing("linear", 2), 1.0)
    def test_unknown_easing_raises(self):
        with self.assertRaises(ValueError):
            apply_easing("bouncey", 0.5)
    def test_ease_in_out_midpoint(self):
        self.assertAlmostEqual(apply_easing("ease_in_out", 0.5), 0.5)

class TestShotValidation(unittest.TestCase):
    def test_unknown_move_raises(self):
        with self.assertRaises(ValueError):
            shot(move="barrel_roll_360")
    def test_duration_bounds(self):
        with self.assertRaises(ValueError):
            shot(duration_s=0.1)
        with self.assertRaises(ValueError):
            shot(duration_s=120)
    def test_lens_bounds(self):
        with self.assertRaises(ValueError):
            shot(lens_mm=5)
    def test_missing_field_raises(self):
        with self.assertRaises(ValueError):
            Shot.from_dict({"id": "X"})
    def test_bad_subject_speed_raises(self):
        with self.assertRaises(ValueError):
            shot(subject_speed="teleporting")
    def test_bad_override_key_raises(self):
        with self.assertRaises(ValueError):
            shot(overrides={"warp": 9})
    def test_intensity_scales_travel(self):
        self.assertAlmostEqual(shot(intensity=0.5).travel()["pan"], 14.0)
    def test_override_wins_over_preset(self):
        self.assertEqual(shot(overrides={"pan": 40}).travel()["pan"], 40.0)
    def test_focal_intensity_interpolates_from_one(self):
        self.assertAlmostEqual(shot(move="zoom_in", intensity=0.5).travel()["focal"], 1.4)

class TestKeyframes(unittest.TestCase):
    def test_one_per_second_plus_end(self):
        frames = keyframes_for(shot(duration_s=6))
        self.assertEqual(len(frames), 7)
        self.assertEqual(frames[0].t_s, 0.0)
        self.assertEqual(frames[-1].t_s, 6.0)
    def test_fractional_duration_gets_end_frame(self):
        frames = keyframes_for(shot(duration_s=4.5))
        self.assertEqual(frames[-1].t_s, 4.5)
        self.assertEqual(len(frames), 6)
    def test_starts_at_zero_travel(self):
        f = keyframes_for(shot(move="orbit_right"))[0]
        self.assertEqual((f.pan_deg, f.dolly_m, f.lateral_m), (0.0, 0.0, 0.0))
        self.assertEqual(f.focal_mm, 35.0)
    def test_ends_at_full_travel(self):
        s = shot(move="dolly_in")
        self.assertAlmostEqual(keyframes_for(s)[-1].dolly_m, 2.4)
    def test_zoom_changes_focal(self):
        frames = keyframes_for(shot(move="zoom_in", lens_mm=24))
        self.assertAlmostEqual(frames[-1].focal_mm, 43.2)
    def test_eased_path_is_not_linear(self):
        frames = keyframes_for(shot(easing="ease_in"))
        mid = frames[3].pan_deg
        self.assertLess(mid, 14.0)  # ease-in lags the linear midpoint

class TestQC(unittest.TestCase):
    def test_gentle_move_scores_cinematic(self):
        qc = analyse_shot(shot(move="orbit_left", duration_s=7))
        self.assertGreaterEqual(qc["smoothness_score"], 85)
        self.assertEqual(qc["flags"], [])
    def test_whip_pan_flagged(self):
        qc = analyse_shot(shot(move="whip_pan_right", duration_s=2, easing="ease_out"))
        self.assertTrue(any("whip-pan" in f for f in qc["flags"]))
        self.assertGreater(qc["peak_pan_velocity_deg_s"], 45)
    def test_static_is_perfectly_smooth(self):
        qc = analyse_shot(shot(move="static"))
        self.assertEqual(qc["peak_angular_velocity_deg_s"], 0.0)
        self.assertGreaterEqual(qc["smoothness_score"], 99)
    def test_shorter_same_move_is_faster_and_rougher(self):
        slow = analyse_shot(shot(duration_s=10))
        fast = analyse_shot(shot(duration_s=2))
        self.assertGreater(fast["peak_pan_velocity_deg_s"], slow["peak_pan_velocity_deg_s"])
        self.assertLess(fast["smoothness_score"], slow["smoothness_score"])
    def test_custom_threshold_can_unflag_whip(self):
        qc = analyse_shot(shot(move="whip_pan_right", duration_s=2, easing="ease_out"),
                          thresholds={"whip_pan_deg_s": 200})
        self.assertFalse(any("whip-pan" in f for f in qc["flags"]))

class TestCompileAndManifests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = compile_shot_list(SAMPLE)
    def test_sample_totals(self):
        self.assertEqual(self.plan["shot_count"], 7)
        self.assertEqual(self.plan["total_duration_s"], 39)
        self.assertEqual(self.plan["keyframe_count"], 46)
    def test_timeline_is_contiguous(self):
        shots = self.plan["shots"]
        for a, b in zip(shots, shots[1:]):
            self.assertEqual(a["timeline_end_s"], b["timeline_start_s"])
    def test_flagged_shots_names_whip(self):
        self.assertEqual(self.plan["flagged_shots"], ["S05"])
    def test_mean_smoothness_in_range(self):
        self.assertTrue(80 <= self.plan["mean_smoothness_score"] <= 100)
    def test_duplicate_ids_rejected(self):
        bad = {"shots": [dict(SAMPLE["shots"][0]), dict(SAMPLE["shots"][0])]}
        with self.assertRaises(ValueError):
            compile_shot_list(bad)
    def test_empty_shot_list_rejected(self):
        with self.assertRaises(ValueError):
            compile_shot_list({"shots": []})
    def test_prompt_embeds_camera_language(self):
        p = camera_prompt(shot(move="dolly_in"))
        self.assertIn("dolly-in", p)
        self.assertIn("35mm", p)
        self.assertIn("the rider", p)
    def test_tracking_fov_wider_for_wide_lens(self):
        wide = tracking_constraints(shot(lens_mm=21))["horizontal_fov_deg"]
        tele = tracking_constraints(shot(lens_mm=85))["horizontal_fov_deg"]
        self.assertGreater(wide, tele)
    def test_all_four_manifests_one_job_per_shot(self):
        manifests = all_manifests(self.plan)
        self.assertEqual(len(manifests), 4)
        for name, m in manifests.items():
            self.assertEqual(len(m["jobs"]), 7, name)
    def test_wan_frame_count_is_4n_plus_1(self):
        for job in wan_manifest(self.plan)["jobs"]:
            self.assertEqual((job["num_frames"] - 1) % 4, 0)
    def test_ffmpeg_manifest_is_data_with_preview_warning(self):
        job = ffmpeg_zoompan_manifest(self.plan)["jobs"][0]
        self.assertEqual(job["command"][0], "ffmpeg")
        self.assertIn("zoompan", " ".join(job["command"]))
        self.assertIn("not final footage", job["preview_only"])
    def test_every_move_has_language(self):
        from motionforge.models import MOVE_LANGUAGE
        self.assertEqual(set(MOVE_PRESETS), set(MOVE_LANGUAGE))

class TestCLI(unittest.TestCase):
    def test_compile_writes_plan_and_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc = main(["compile", "--shots", str(ROOT / "examples" / "lanterns_shot_list.json"),
                       "--out-dir", tmp])
            self.assertEqual(rc, 0)
            names = sorted(p.name for p in Path(tmp).iterdir())
            self.assertEqual(names, ["camera_plan.json", "ffmpeg_zoompan_manifest.json",
                                     "hosted_t2v_manifest.json", "ltx_comfyui_manifest.json",
                                     "wan22_manifest.json"])
    def test_moves_command(self):
        self.assertEqual(main(["moves"]), 0)
    def test_bad_shot_file_returns_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"shots": [{"id": "X"}]}')
            self.assertEqual(main(["compile", "--shots", str(bad), "--out-dir", tmp]), 2)

if __name__ == "__main__":
    unittest.main()
