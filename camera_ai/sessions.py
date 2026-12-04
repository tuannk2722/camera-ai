"""Gateway-owned TIMED / OBSERVE sessions for the local synthetic camera."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sqlite3
from time import monotonic
from uuid import uuid4

from .jobs import Problem


CAMERA = "example-entry"
SOURCE = "fixture://entry-synthetic"


@dataclass
class RunningSession:
    id: str
    deadline: float
    timer: asyncio.TimerHandle


class Sessions:
    def __init__(self, path: Path, check_source: Callable[[str, str], Awaitable[None]],
                 *, clock: Callable[[], float] = monotonic):
        self.clock = clock
        self.check_source = check_source
        self.active: RunningSession | None = None
        self.start_lock = asyncio.Lock()
        self.db = sqlite3.connect(path, timeout=1)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA locking_mode=EXCLUSIVE")
            self.db.execute("PRAGMA foreign_keys=ON")
            with self.db:
                self.db.execute("BEGIN EXCLUSIVE")
                version, = self.db.execute("PRAGMA user_version").fetchone()
                if version == 0:
                    self._create_schema()
                elif version != 1:
                    raise ValueError("Phiên bản SQLite của phiên quan sát chưa được hỗ trợ.")
                interrupted = self.db.execute("SELECT id FROM sessions WHERE ended_at IS NULL").fetchall()
                for row in interrupted:
                    self._end(row["id"], "gateway", "GATEWAY_RESTARTED", datetime.now(UTC).isoformat())
        except BaseException:
            self.db.close()
            raise

    def _create_schema(self):
        self.db.execute("""CREATE TABLE sessions (
            id TEXT PRIMARY KEY, camera_key TEXT NOT NULL, retry_key TEXT UNIQUE NOT NULL,
            duration_s INTEGER NOT NULL CHECK(duration_s BETWEEN 1 AND 1800),
            config_rev TEXT NOT NULL, started_at TEXT NOT NULL, deadline_at TEXT NOT NULL,
            ended_at TEXT, end_reason TEXT, CHECK ((ended_at IS NULL) = (end_reason IS NULL)))""")
        self.db.execute("""CREATE UNIQUE INDEX active_camera ON sessions(camera_key)
            WHERE ended_at IS NULL""")
        self.db.execute("""CREATE TABLE session_audit (
            session_id TEXT NOT NULL REFERENCES sessions(id), camera_key TEXT NOT NULL,
            actor TEXT NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL, at TEXT NOT NULL)""")
        self.db.execute("PRAGMA user_version=1")

    def _audit(self, session_id, actor, action, reason, at):
        self.db.execute("""INSERT INTO session_audit (session_id, camera_key, actor, action, reason, at)
            SELECT id, camera_key, ?, ?, ?, ? FROM sessions WHERE id=?""",
                        (actor, action, reason, at, session_id))

    def _end(self, session_id, actor, reason, at):
        self.db.execute("UPDATE sessions SET ended_at=?, end_reason=? WHERE id=?",
                        (at, reason, session_id))
        self._audit(session_id, actor, "STOP", reason, at)

    @staticmethod
    def _snapshot(row):
        return {
            "id": row["id"], "camera_key": row["camera_key"], "site_id": "synthetic-site",
            "purpose": "OBSERVE", "intent": "TIMED", "compute_mode": "LOCAL",
            "config_rev": row["config_rev"], "duration_s": row["duration_s"],
            "started_at": row["started_at"], "deadline_at": row["deadline_at"],
            "ended_at": row["ended_at"], "state": "STOPPED" if row["ended_at"] else "ACTIVE",
            "reason": row["end_reason"],
        }

    async def start(self, camera: str, key: str, duration: int) -> dict:
        if camera != CAMERA:
            raise Problem(404, "NOT_FOUND")
        async with self.start_lock:
            self._expire_due()
            row = self.db.execute("SELECT * FROM sessions WHERE retry_key=?", (key,)).fetchone()
            if row:
                if row["duration_s"] != duration:
                    raise Problem(409, "IDEMPOTENCY_CONFLICT")
                return self._snapshot(row)
            if self.active:
                raise Problem(409, "RESOURCE_BUSY")
            await self.check_source(camera, SOURCE)
            session_id = str(uuid4())
            now = datetime.now(UTC)
            deadline = self.clock() + duration
            with self.db:
                self.db.execute("""INSERT INTO sessions
                    (id, camera_key, retry_key, duration_s, config_rev, started_at, deadline_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                                (session_id, camera, key, duration, "synthetic-fixture-v1",
                                 now.isoformat(), (now + timedelta(seconds=duration)).isoformat()))
                self._audit(session_id, "operator", "START", "SESSION_STARTED", now.isoformat())
            timer = asyncio.get_running_loop().call_later(max(0, deadline - self.clock()), self._on_timer, session_id)
            self.active = RunningSession(session_id, deadline, timer)
            return self.get(session_id)

    def _on_timer(self, session_id):
        if not self.active or self.active.id != session_id:
            return
        try:
            self._expire_due()
        except sqlite3.Error:
            # Retry the atomic end/audit write. Reads still enforce the original deadline.
            delay = 1.0
        else:
            if not self.active:
                return
            # A loop timer may fire a clock tick early.
            delay = max(0, self.active.deadline - self.clock())
        self.active.timer = asyncio.get_running_loop().call_later(delay, self._on_timer, session_id)

    def _expire_due(self):
        if self.active and self.clock() >= self.active.deadline:
            row = self._row(self.active.id)
            self._finish_active("gateway", "DURATION_REACHED", row["deadline_at"])

    def _finish_active(self, actor, reason, at):
        with self.db:
            self._end(self.active.id, actor, reason, at)
        self.active.timer.cancel()
        self.active = None

    def _row(self, session_id):
        row = self.db.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if row is None:
            raise Problem(404, "NOT_FOUND")
        return row

    def get(self, session_id: str) -> dict:
        self._expire_due()
        return self._snapshot(self._row(session_id))

    def stop(self, session_id: str) -> dict:
        self._expire_due()
        if self.active and self.active.id == session_id:
            self._finish_active("operator", "OPERATOR_STOPPED", datetime.now(UTC).isoformat())
        return self._snapshot(self._row(session_id))

    def close(self):
        if self.active:
            self.active.timer.cancel()
        self.db.close()
