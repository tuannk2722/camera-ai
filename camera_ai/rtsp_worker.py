"""One FFmpeg connection. The parent passes the URI through stdin and owns the deadline."""

import json
import sys

import av


OPEN_SECONDS = 4
READ_SECONDS = 3
MAX_WIDTH = 4096
MAX_HEIGHT = 2160


def send(message, pixels=b""):
    out = sys.stdout.buffer
    out.write(json.dumps(message).encode("ascii") + b"\n")
    out.write(pixels)
    out.flush()


def main():
    uri, transport = json.load(sys.stdin)
    timeout_reason = "OPEN_TIMEOUT"
    try:
        # The parent enforces wall-clock deadlines and kills this process on expiry.
        # FFmpeg may turn an interrupted negotiation into "invalid data".
        # Longer native timeouts also bound I/O if the gateway itself exits.
        with av.open(uri, format="rtsp", timeout=(OPEN_SECONDS + 2, READ_SECONDS + 2),
                     options={"rtsp_transport": transport, "allowed_media_types": "video",
                              "max_pixels": str(MAX_WIDTH * MAX_HEIGHT)}) as container:
            if not container.streams.video:
                send("NO_VALID_FRAME")
                return
            send("OPEN")
            timeout_reason = "READ_TIMEOUT"
            for image in container.decode(video=0):
                w, h = image.width, image.height
                if image.is_corrupt or not (0 < w <= MAX_WIDTH and 0 < h <= MAX_HEIGHT):
                    send("DECODE_FAILED")
                    return
                plane = image.reformat(format="gray").planes[0]
                data = memoryview(plane)
                pixels = b"".join(data[y * plane.line_size:y * plane.line_size + w] for y in range(h))
                base = str(image.time_base) if image.time_base else None
                send([w, h, image.pts, base], pixels)
        send("SOURCE_UNAVAILABLE")  # EOF on a live stream is a disconnect.
    except (av.error.HTTPUnauthorizedError, av.error.HTTPForbiddenError, PermissionError):
        send("AUTH_FAILED")
    except (av.error.TimeoutError, av.error.ExitError, TimeoutError):
        send(timeout_reason)
    except av.error.InvalidDataError:
        send("DECODE_FAILED")
    except (av.FFmpegError, OSError):
        send("SOURCE_UNAVAILABLE")


if __name__ == "__main__":
    main()
