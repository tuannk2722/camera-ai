import json
import subprocess
import sys
import unittest


class ReplayGeometryTest(unittest.TestCase):
    def test_cli_restores_source_boxes_and_drops_padding(self):
        run = subprocess.run([sys.executable, "-m", "camera_ai", "replay-geometry-check"],
                             capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stderr)
        boxes = json.loads(run.stdout)
        self.assertEqual(boxes["inside"], [14 / 64, 12 / 48, 14 / 64, 8 / 48])
        self.assertEqual(boxes["crossing_padding"], [18 / 64, 6 / 48, 10 / 64, 4 / 48])
        self.assertIsNone(boxes["padding_only"])

    def test_horizontal_padding_and_rounded_resize(self):
        from camera_ai.geometry import CropTransform

        transform = CropTransform(source_size=(100, 80), crop=(12, 20, 13, 24),
                                  resized_size=(16, 30), padding_left=7, padding_top=0)
        # Right half of the resized crop, extending into the right padding.
        self.assertEqual(transform.source_box((15, 15, 20, 20)),
                         (18.5 / 100, 32 / 80, 6.5 / 100, 12 / 80))
        for box in ((23, 0, 1, 1), (7, 0, 0, 1), (7, 0, 1, float("nan"))):
            with self.subTest(box=box):
                self.assertIsNone(transform.source_box(box))
