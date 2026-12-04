import asyncio
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from camera_ai.jobs import Jobs, Problem
from camera_ai.replay import read_frames
from camera_ai.sessions import Sessions


class SessionsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sessions.sqlite3"
        self.elapsed = 10.0
        self.reads = []

        async def check(camera, ref):
            self.reads.append((camera, ref))

        self.sessions = Sessions(self.path, check, clock=lambda: self.elapsed)
        self.addCleanup(self.sessions.close)

    async def test_deadline_wins_at_boundary_even_if_timer_has_not_run(self):
        session = await self.sessions.start("example-entry", "timed-first", 30)
        self.assertEqual(self.reads, [("example-entry", "fixture://entry-synthetic")])
        start = datetime.fromisoformat(session["started_at"])
        end = datetime.fromisoformat(session["deadline_at"])
        self.assertEqual(end - start, timedelta(seconds=30))
        self.elapsed += 29.999
        self.assertEqual(self.sessions.get(session["id"])["state"], "ACTIVE")
        self.elapsed = 40.0
        stopped = self.sessions.stop(session["id"])
        self.assertEqual((stopped["reason"], stopped["ended_at"]), ("DURATION_REACHED", session["deadline_at"]))
        self.assertEqual(await self.sessions.start("example-entry", "timed-first", 30), stopped)
        self.assertEqual(len(self.reads), 1)
        self.sessions.close()
        with closing(sqlite3.connect(self.path)) as db:
            audit = db.execute("SELECT actor, reason FROM session_audit WHERE session_id=? ORDER BY rowid",
                               (session["id"],)).fetchall()
        self.assertEqual(audit, [("operator", "SESSION_STARTED"), ("gateway", "DURATION_REACHED")])

    async def test_source_failure_does_not_reserve_camera_or_key(self):
        async def missing(camera, ref):
            raise Problem(503, "SOURCE_UNAVAILABLE")

        check = self.sessions.check_source
        self.sessions.check_source = missing
        with self.assertRaises(Problem) as failure:
            await self.sessions.start("example-entry", "retry-source", 5)
        self.assertEqual(failure.exception.code, "SOURCE_UNAVAILABLE")
        self.sessions.check_source = check
        session = await self.sessions.start("example-entry", "retry-source", 5)
        self.assertEqual(session["state"], "ACTIVE")

    async def test_timer_persists_expiry_without_status_poll(self):
        session = await self.sessions.start("example-entry", "timed-without-poll", 1)
        self.elapsed += 1
        await asyncio.sleep(1.1)
        self.sessions.close()
        with closing(sqlite3.connect(self.path)) as db:
            reason, = db.execute("SELECT end_reason FROM sessions WHERE id=?", (session["id"],)).fetchone()
        self.assertEqual(reason, "DURATION_REACHED")

    async def test_stop_and_expiry_while_replay_decoder_is_busy(self):
        release = threading.Event()
        started = threading.Event()

        def reader(path, camera):
            started.set()
            if not release.wait(6):
                raise AssertionError("decoder was still waiting after the session deadline")
            yield from read_frames(path, camera)

        jobs = Jobs(self.path.with_name("probes.sqlite3"), reader)
        self.addAsyncCleanup(jobs.close)
        self.addCleanup(release.set)
        jobs.start("busy-probe", {"adapter": "replay", "camera_key": "entry",
                                  "source_ref": "fixture://entry-synthetic", "duration_s": 30})
        self.assertTrue(await asyncio.to_thread(started.wait, 2))
        first = await self.sessions.start("example-entry", "stop-while-busy", 30)
        self.assertEqual(self.sessions.stop(first["id"])["reason"], "OPERATOR_STOPPED")
        timed = await self.sessions.start("example-entry", "expire-while-busy", 1)
        self.elapsed += 1
        await asyncio.sleep(1.1)
        self.assertFalse(release.is_set())
        self.assertTrue(jobs.active)
        row = self.sessions.db.execute("SELECT end_reason FROM sessions WHERE id=?", (timed["id"],)).fetchone()
        self.assertEqual(row[0], "DURATION_REACHED")

    async def test_failed_audit_rolls_back_and_timer_retries_after_storage_recovers(self):
        db = self.sessions.db
        db.execute("""CREATE TEMP TRIGGER fail_audit BEFORE INSERT ON session_audit
            BEGIN SELECT RAISE(ABORT, 'test storage fault'); END""")
        with self.assertRaises(sqlite3.Error):
            await self.sessions.start("example-entry", "retry-storage", 1)
        self.assertIsNone(db.execute("SELECT id FROM sessions").fetchone())
        db.execute("DROP TRIGGER fail_audit")
        session = await self.sessions.start("example-entry", "retry-storage", 1)
        db.execute("""CREATE TEMP TRIGGER fail_audit BEFORE INSERT ON session_audit
            BEGIN SELECT RAISE(ABORT, 'test storage fault'); END""")
        self.elapsed += 1
        await asyncio.sleep(1.1)
        with self.assertRaises(sqlite3.Error):
            self.sessions.get(session["id"])
        db.execute("DROP TRIGGER fail_audit")
        async with asyncio.timeout(3):
            while not db.execute("SELECT ended_at FROM sessions").fetchone()[0]:
                await asyncio.sleep(.05)
        self.assertEqual(self.sessions.get(session["id"])["reason"], "DURATION_REACHED")
