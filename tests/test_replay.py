from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from camera_ai.replay import FIXTURE, SourceError, read_frames


class ReplayTest(unittest.TestCase):
    def test_missing_and_truncated_video_have_distinct_reasons(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "entry.mkv"
            with self.assertRaisesRegex(SourceError, "SOURCE_UNAVAILABLE"):
                list(read_frames(file, "entry"))
            file.write_bytes(FIXTURE.read_bytes()[:-64])
            with self.assertRaisesRegex(SourceError, "DECODE_FAILED"):
                list(read_frames(file, "entry"))

    def test_decoded_frames_keep_pixels_geometry_pts_and_epoch(self):
        frames = list(read_frames(FIXTURE, "entry"))
        self.assertEqual(len(frames), 24)
        self.assertEqual([f.sequence for f in frames], list(range(1, 25)))
        self.assertEqual({(f.width, f.height) for f in frames}, {(64, 48)})
        self.assertEqual(len({f.stream_epoch for f in frames}), 1)
        self.assertEqual({f.camera_id for f in frames}, {"entry"})
        self.assertEqual(len({f.site_id for f in frames}), 1)
        self.assertTrue(all(f.received_at.utcoffset().total_seconds() == 0 for f in frames))
        times = [f.received_mono_ms for f in frames]
        self.assertEqual(times, sorted(times))
        pts = [f.source_pts * f.time_base for f in frames]
        self.assertEqual(len(set(pts)), 24)
        self.assertEqual(pts, sorted(pts))
        self.assertNotEqual(frames[0].image_handle, frames[-1].image_handle)
        self.assertEqual(len(frames[0].image_handle), 64 * 48)
        with closing(read_frames(FIXTURE, "entry")) as second:
            self.assertNotEqual(next(second).stream_epoch, frames[0].stream_epoch)
