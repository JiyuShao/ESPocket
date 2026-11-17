"""Regression tests for the deterministic frame pacing harness."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from frame_pacing_harness import measure_frame_pacing


class FramePacingHarnessTest(unittest.TestCase):
    def test_fixed_trace_counts_completed_frames_and_drops(self):
        # 60 Hz target with one 33 ms gap: one completed period is missed.
        metrics = measure_frame_pacing(
            [0, 16_667, 33_334, 66_668, 83_335],
            window_us=100_000,
            target_period_us=16_667,
        )
        self.assertEqual(metrics["completed_frames"], 5)
        self.assertEqual(metrics["dropped_periods"], 1)
        self.assertEqual(metrics["max_interval_us"], 33_334)
        self.assertAlmostEqual(metrics["completed_fps"], 50.0)

    def test_empty_window_does_not_reuse_stale_fps(self):
        metrics = measure_frame_pacing([], window_us=2_000_000, target_period_us=16_667)
        self.assertEqual(metrics["completed_frames"], 0)
        self.assertEqual(metrics["completed_fps"], 0)
        self.assertEqual(metrics["max_interval_us"], 0)

    def test_cli_uses_frozen_trace_input(self):
        harness = Path(__file__).with_name("frame_pacing_harness.py")
        with tempfile.TemporaryDirectory(prefix="frame-pacing-trace-") as directory:
            trace = Path(directory) / "trace.json"
            trace.write_text(json.dumps({
                "completed_us": [0, 20_000, 40_000],
                "window_us": 100_000,
                "target_period_us": 20_000,
            }))
            result = subprocess.run(
                [sys.executable, str(harness), str(trace)],
                check=True,
                capture_output=True,
                text=True,
            )
        metrics = json.loads(result.stdout)
        self.assertEqual(metrics["completed_frames"], 3)
        self.assertEqual(metrics["dropped_periods"], 0)
        self.assertEqual(metrics["max_interval_us"], 20_000)


if __name__ == "__main__":
    unittest.main()
