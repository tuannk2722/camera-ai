"""Check synthetic detections against known coordinates on a decoded replay frame."""

from contextlib import closing

from .geometry import CropTransform
from .replay import FIXTURE, SourceError, read_frames


def run_check():
    with closing(read_frames(FIXTURE, "example-entry")) as frames:
        frame = next(frames, None)
    if frame is None:
        raise SourceError("NO_VALID_FRAME")

    # Crop (8, 6, 40, 24), resize by 1.5, then center on a 60 x 60 canvas.
    transform = CropTransform((frame.width, frame.height), (8, 6, 40, 24), (60, 36),
                              padding_left=0, padding_top=12)
    boxes = {
        "inside": transform.source_box((9, 21, 21, 12)),
        "crossing_padding": transform.source_box((15, 3, 15, 15)),
        "padding_only": transform.source_box((15, 2, 15, 10)),
    }
    expected = {"inside": (14 / 64, 12 / 48, 14 / 64, 8 / 48),
                "crossing_padding": (18 / 64, 6 / 48, 10 / 64, 4 / 48),
                "padding_only": None}
    return boxes, boxes == expected
