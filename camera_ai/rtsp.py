import asyncio
from contextlib import aclosing
from datetime import UTC, datetime
from fractions import Fraction
import json
import os
from pathlib import Path
import random
import sys
from time import monotonic
from uuid import uuid4

from .replay import Frame, SourceError
from .rtsp_worker import MAX_HEIGHT, MAX_WIDTH, OPEN_SECONDS, READ_SECONDS
from .secret_file import resolve_source


async def _connection(uri, camera, transport):
    env = os.environ.copy()
    executable = sys.executable
    if os.name == "nt" and sys.prefix != sys.base_prefix:
        # Launch the actual worker, not the Windows venv launcher and its child.
        executable = sys._base_executable
        env["__PYVENV_LAUNCHER__"] = sys.executable
    start = asyncio.create_task(asyncio.create_subprocess_exec(
        executable, "-m", "camera_ai.rtsp_worker", stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, env=env))
    try:
        proc = await asyncio.shield(start)
    except asyncio.CancelledError:
        proc = await start
        if proc.returncode is None:
            proc.kill()
        await proc.communicate()
        raise

    opened = False
    try:
        proc.stdin.write(json.dumps([uri, transport]).encode())
        await proc.stdin.drain()
        proc.stdin.close()
        epoch, sequence, size = str(uuid4()), 0, None
        while True:
            async with asyncio.timeout(READ_SECONDS if opened else OPEN_SECONDS):
                line = await proc.stdout.readline()
                if not line:
                    raise SourceError("SOURCE_UNAVAILABLE")
                header = json.loads(line)
                if header == "OPEN":
                    opened = True
                    continue
                if isinstance(header, str):
                    raise SourceError(header, int(header == "DECODE_FAILED"))
                w, h, pts, base = header
                if not (0 < w <= MAX_WIDTH and 0 < h <= MAX_HEIGHT):
                    raise SourceError("DECODE_FAILED", 1)
                pixels = await proc.stdout.readexactly(w * h)
            if size and size != (w, h):
                epoch, sequence = str(uuid4()), 0
            size = (w, h)
            sequence += 1
            yield Frame("local-site", camera, epoch, sequence, monotonic() * 1000,
                        datetime.now(UTC), w, h, pixels, pts, Fraction(base) if base else None)
    except TimeoutError:
        raise SourceError("READ_TIMEOUT" if opened else "OPEN_TIMEOUT") from None
    except (OSError, asyncio.IncompleteReadError):
        raise SourceError("SOURCE_UNAVAILABLE") from None
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.communicate()


async def rtsp_frames(secrets_file: Path, ref: str, camera: str, transport: str):
    uri = resolve_source(secrets_file, ref)
    for attempt in range(3):
        try:
            async with aclosing(_connection(uri, camera, transport)) as stream:
                async for frame in stream:
                    yield frame
        except SourceError as exc:
            if exc.reason not in {"SOURCE_UNAVAILABLE", "OPEN_TIMEOUT", "READ_TIMEOUT"} or attempt == 2:
                raise
            await asyncio.sleep(.25 * (2 ** attempt) + random.uniform(0, .1))
