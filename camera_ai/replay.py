"""Read the local synthetic FFV1 fixture. Each open starts a fresh epoch."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from fractions import Fraction
from hashlib import file_digest
from pathlib import Path
from time import monotonic
from uuid import uuid4

import av


FIXTURE = Path(__file__).with_name("fixtures") / "entry-synthetic.mkv"
FIXTURE_SHA256 = "6e981ba74b5cd4e24811451efadc10043fa1c58898c87ee1bc5a3441f284c1fd"
CATALOG = {"fixture://entry-synthetic": FIXTURE}


class SourceError(Exception):
    def __init__(self, reason: str, invalid_frames: int = 0):
        self.reason = reason
        self.invalid_frames = invalid_frames
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class Frame:
    site_id: str
    camera_id: str
    stream_epoch: str
    sequence: int
    received_mono_ms: float
    received_at: datetime
    width: int
    height: int
    image_handle: bytes = field(repr=False)  # Packed gray8 for this synthetic source.
    source_pts: int | None
    time_base: Fraction | None


def read_frames(path: Path, camera_id: str) -> Iterator[Frame]:
    epoch = str(uuid4())
    try:
        file = path.open("rb")
    except OSError as exc:
        raise SourceError("SOURCE_UNAVAILABLE") from exc

    try:
        with file:
            # Some truncated Matroska files still decode a prefix followed by a normal EOF.
            if file_digest(file, "sha256").hexdigest() != FIXTURE_SHA256:
                raise SourceError("DECODE_FAILED")
            file.seek(0)
            with av.open(file, format="matroska") as container:
                yield from _decode(container, camera_id, epoch)
    except (av.FFmpegError, OSError) as exc:
        raise SourceError("DECODE_FAILED") from exc


def _decode(container, camera_id: str, epoch: str) -> Iterator[Frame]:
    if not container.streams.video:
        raise SourceError("NO_VALID_FRAME")
    stream = container.streams.video[0]
    for seq, image in enumerate(container.decode(stream), start=1):
        if image.is_corrupt or not (0 < image.width <= 64 and 0 < image.height <= 48):
            raise SourceError("DECODE_FAILED", invalid_frames=1)
        plane = image.reformat(format="gray").planes[0]
        data = memoryview(plane)
        pixels = b"".join(data[y * plane.line_size:y * plane.line_size + image.width]
                          for y in range(image.height))
        yield Frame("synthetic-site", camera_id, epoch, seq, monotonic() * 1000,
                    datetime.now(UTC), image.width, image.height, pixels,
                    image.pts, image.time_base)
