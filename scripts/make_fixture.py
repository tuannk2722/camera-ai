"""Encode 24 synthetic gray frames with a moving bright stripe."""

from pathlib import Path

import av


def main():
    path = Path(__file__).resolve().parents[1] / "camera_ai/fixtures/entry-synthetic.mkv"
    path.parent.mkdir(exist_ok=True)
    with av.open(str(path), "w", options={"fflags": "+bitexact"}) as container:
        stream = container.add_stream("ffv1", rate=12)
        stream.width, stream.height, stream.pix_fmt = 64, 48, "gray"
        for sequence in range(24):
            frame = av.VideoFrame(64, 48, "gray")
            plane = frame.planes[0]
            row = bytes(220 if (x - 2 * sequence) % 64 < 8 else 36 for x in range(64))
            plane.update((row + bytes(plane.line_size - 64)) * 48)
            frame.pts = sequence
            container.mux(stream.encode(frame))
        container.mux(stream.encode(None))


if __name__ == "__main__":
    main()
