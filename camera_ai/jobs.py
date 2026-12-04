"""Single-process, event-loop-owned probe jobs and their SQLite retry records."""

import asyncio
from collections.abc import Callable, Iterator
from contextlib import aclosing, closing
from dataclasses import dataclass
from datetime import UTC, datetime
import json
import logging
from pathlib import Path
import sqlite3
from time import monotonic, time
from uuid import uuid4

from .replay import CATALOG, Frame, SourceError, read_frames
from .rtsp import rtsp_frames


log = logging.getLogger("camera_ai.replay")
RETRY_WINDOW_S = 24 * 3600
MAX_ACTIVE = 16


class Problem(Exception):
    def __init__(self, status: int, code: str):
        self.status, self.code = status, code
        super().__init__(code)


@dataclass
class ActiveProbe:
    snapshot: dict
    source: tuple[str, str, str]
    started: float
    deadline: float
    timer: asyncio.TimerHandle


class Jobs:
    def __init__(self, path: Path, reader: Callable[[Path, str], Iterator[Frame]] = read_frames,
                 *, secrets_file: Path | None = None):
        self.reader = reader
        self.secrets_file = secrets_file
        self.active: dict[str, ActiveProbe] = {}
        self.readers: dict[tuple[str, str, str], asyncio.Task] = {}
        self.frame_checks: dict[tuple[str, str, str], set[asyncio.Future]] = {}
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=1, isolation_level=None)
        try:
            # One gateway owns this file. A second process must not interrupt live jobs.
            self.db.execute("PRAGMA locking_mode=EXCLUSIVE")
            self.db.execute("""CREATE TABLE IF NOT EXISTS probes (
                id TEXT PRIMARY KEY, retry_key TEXT UNIQUE NOT NULL, payload TEXT NOT NULL,
                created REAL NOT NULL, snapshot TEXT NOT NULL)""")
            self.db.execute("""UPDATE probes SET snapshot = json_set(snapshot,
                '$.state', 'FAILED', '$.reason', 'PROBE_INTERRUPTED')
                WHERE json_extract(snapshot, '$.state') IN ('RUNNING', 'QUEUED')""")
        except Exception:
            self.db.close()
            raise

    def start(self, key: str, request: dict) -> dict:
        now = time()
        self.db.execute("""DELETE FROM probes WHERE created < ?
            AND json_extract(snapshot, '$.state') NOT IN ('QUEUED', 'RUNNING')""",
                        (now - RETRY_WINDOW_S,))
        payload = json.dumps(request, sort_keys=True)
        row = self.db.execute("SELECT payload, snapshot FROM probes WHERE retry_key=?", (key,)).fetchone()
        if row:
            if row[0] != payload:
                raise Problem(409, "IDEMPOTENCY_CONFLICT")
            return json.loads(row[1])
        if request["adapter"] == "rtsp" and self.secrets_file is None:
            raise Problem(503, "SERVICE_UNAVAILABLE")
        if len(self.active) >= MAX_ACTIVE:
            raise Problem(429, "RATE_LIMITED")

        job_id = str(uuid4())
        camera = request["camera_key"]
        source = (camera, request["source_ref"], request.get("transport", ""))
        for existing, task in self.readers.items():
            if existing[:2] == source[:2] and not task.done() and (existing != source or task.cancelling()):
                raise Problem(409, "RESOURCE_BUSY")
        snapshot = {
            "id": job_id, "camera_key": camera, "state": "QUEUED", "reason": None,
            "created_at": datetime.fromtimestamp(now, UTC).isoformat(),
            "stats": {"valid_frames": 0, "invalid_frames": 0, "width": None, "height": None,
                      "elapsed_ms": 0, "first_frame_ms": None},
        }
        self.db.execute("INSERT INTO probes VALUES (?, ?, ?, ?, ?)",
                        (job_id, key, payload, now, json.dumps(snapshot)))
        loop = asyncio.get_running_loop()
        started = monotonic()
        duration = request["duration_s"]
        timer = loop.call_later(duration, self.finish, job_id, "DURATION_REACHED")
        self.active[job_id] = ActiveProbe(snapshot, source, started, started + duration, timer)
        self._ensure_reader(source)
        return snapshot

    def _ensure_reader(self, source):
        if source not in self.readers or self.readers[source].done():
            task = asyncio.create_task(self._stream(source))
            self.readers[source] = task
            task.add_done_callback(lambda done: self._reader_done(source, done))

    async def check_replay(self, camera: str, ref: str):
        source = (camera, ref, "")
        check = asyncio.get_running_loop().create_future()
        try:
            async with asyncio.timeout(4):
                reader = self.readers.get(source)
                if reader and reader.cancelling():
                    await asyncio.wait({reader})
                self.frame_checks.setdefault(source, set()).add(check)
                self._ensure_reader(source)
                reason = await check
                if reason:
                    raise Problem(503, reason)
        except TimeoutError:
            raise Problem(503, "READ_TIMEOUT") from None
        finally:
            checks = self.frame_checks.get(source)
            if checks and check in checks:
                checks.remove(check)
                if not checks:
                    del self.frame_checks[source]
                self._cancel_unused_reader(source)

    def _resolve_checks(self, source, reason=None):
        for check in self.frame_checks.pop(source, ()):
            if not check.done():
                check.set_result(reason)

    def _reader_done(self, source, task):
        if self.readers.get(source) is task:
            del self.readers[source]

    def get(self, job_id: str) -> dict:
        row = self.db.execute("SELECT snapshot FROM probes WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise Problem(404, "NOT_FOUND")
        return json.loads(row[0])

    def save(self, snapshot: dict):
        self.db.execute("UPDATE probes SET snapshot=? WHERE id=?",
                        (json.dumps(snapshot), snapshot["id"]))

    def subscribers(self, source: tuple[str, str, str]) -> list[ActiveProbe]:
        return [job for job in self.active.values() if job.source == source]

    def finish(self, job_id: str, reason: str) -> dict:
        job = self.active.get(job_id)
        if job is None:
            return self.get(job_id)
        snap = job.snapshot
        stats = snap["stats"]
        stats["elapsed_ms"] = (monotonic() - job.started) * 1000
        state = "FAILED"
        if reason == "OPERATOR_CANCELLED":
            state = "CANCELLED"
        elif reason in ("DURATION_REACHED", "END_OF_FILE"):
            if stats["valid_frames"]:
                state = "SUCCEEDED"
            else:
                reason = "NO_VALID_FRAME"
        snap.update(state=state, reason=reason)
        self.save(snap)
        del self.active[job_id]
        job.timer.cancel()
        self._cancel_unused_reader(job.source)
        return snap

    def _cancel_unused_reader(self, source):
        if not self.subscribers(source) and not self.frame_checks.get(source):
            task = self.readers.get(source)
            if task and not task.cancelling() and task is not asyncio.current_task():
                task.cancel()

    async def _replay(self, camera, ref):
        if ref not in CATALOG:
            raise SourceError("SOURCE_UNAVAILABLE")
        with closing(self.reader(CATALOG[ref], camera)) as frames:
            start = monotonic()
            first_pts = None
            while True:
                # Disk I/O and decoding must not hold the gateway's timers or STOP.
                read = asyncio.get_running_loop().run_in_executor(None, next, frames, None)
                try:
                    frame = await asyncio.shield(read)
                except asyncio.CancelledError:
                    # The iterator owns a PyAV container. Finish next() before closing it.
                    await read
                    raise
                if frame is None:
                    return
                if frame.source_pts is not None and frame.time_base is not None:
                    pts = float(frame.source_pts * frame.time_base)
                    if first_pts is None:
                        first_pts = pts
                    await asyncio.sleep(max(0, start + pts - first_pts - monotonic()))
                yield frame

    async def _stream(self, source: tuple[str, str, str]):
        camera, ref, transport = source
        reason = "PROBE_INTERRUPTED"
        try:
            frames = (rtsp_frames(self.secrets_file, ref, camera, transport) if transport
                      else self._replay(camera, ref))
            async with aclosing(frames):
                async for frame in frames:
                    now = monotonic()
                    self._resolve_checks(source)
                    log.debug("camera=%s epoch=%s seq=%d pts=%s time_base=%s size=%dx%d received_mono_ms=%.3f received_at=%s",
                              camera, frame.stream_epoch, frame.sequence, frame.source_pts,
                              frame.time_base, frame.width, frame.height, frame.received_mono_ms,
                              frame.received_at.isoformat())
                    for job in self.subscribers(source):
                        snap = job.snapshot
                        if now >= job.deadline:
                            self.finish(snap["id"], "DURATION_REACHED")
                            continue
                        stats = snap["stats"]
                        elapsed = (now - job.started) * 1000
                        if not stats["valid_frames"]:
                            stats["first_frame_ms"] = elapsed
                        stats.update(elapsed_ms=elapsed, width=frame.width, height=frame.height)
                        stats["valid_frames"] += 1
                        snap["state"] = "RUNNING"
                        self.save(snap)
                    if not self.subscribers(source):
                        return
            reason = "END_OF_FILE"
        except SourceError as exc:
            reason = exc.reason
            for job in self.subscribers(source):
                job.snapshot["stats"]["invalid_frames"] += exc.invalid_frames
        except asyncio.CancelledError:
            return
        except Exception:
            log.exception("Replay worker interrupted for camera=%s", camera)
        finally:
            # A cancelled reader can unwind after another request has reopened its source.
            if self.readers.get(source) is asyncio.current_task():
                self._resolve_checks(source, "NO_VALID_FRAME" if reason == "END_OF_FILE" else reason)
                for job in self.subscribers(source):
                    self.finish(job.snapshot["id"], reason)

    async def close(self):
        tasks = list(self.readers.values())
        try:
            for job_id in list(self.active):
                self.finish(job_id, "PROBE_INTERRUPTED")
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            self.db.close()
