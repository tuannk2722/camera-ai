import asyncio
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from uuid import uuid4

from camera_ai.jobs import Jobs, MAX_ACTIVE, Problem, RETRY_WINDOW_S
from camera_ai.replay import SourceError, read_frames


INPUT = {"adapter": "replay", "source_ref": "fixture://entry-synthetic",
         "camera_key": "entry", "duration_s": 30}


class JobsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "jobs.sqlite3"

    async def test_source_check_shares_probe_and_keeps_event_loop_free(self):
        opens = []
        release = threading.Event()

        def reader(path, camera):
            opens.append(camera)
            if not release.wait(2):
                raise SourceError("READ_TIMEOUT")
            yield from read_frames(path, camera)

        jobs = Jobs(self.path, reader)
        self.addAsyncCleanup(jobs.close)
        probe = jobs.start("share-with-session", INPUT)
        check = asyncio.create_task(jobs.check_replay(INPUT["camera_key"], INPUT["source_ref"]))
        try:
            async with asyncio.timeout(1):
                while not opens:
                    await asyncio.sleep(.01)
            self.assertFalse(check.done())
            self.assertEqual(jobs.finish(probe["id"], "OPERATOR_CANCELLED")["state"], "CANCELLED")
        finally:
            release.set()
        await asyncio.wait_for(check, 1)
        self.assertEqual(opens, ["entry"])
        await asyncio.gather(*jobs.readers.values())
        self.assertFalse(jobs.readers)

    async def test_source_check_reports_decoder_error_and_releases_reader(self):
        def broken_reader(path, camera):
            raise SourceError("DECODE_FAILED")
            yield

        jobs = Jobs(self.path, broken_reader)
        self.addAsyncCleanup(jobs.close)
        with self.assertRaises(Problem) as caught:
            await jobs.check_replay(INPUT["camera_key"], INPUT["source_ref"])
        self.assertEqual((caught.exception.status, caught.exception.code), (503, "DECODE_FAILED"))
        await asyncio.sleep(0)
        self.assertFalse(jobs.readers)

    async def test_two_probes_share_reader_and_cancel_independently(self):
        opens = []

        def reader(path, camera):
            opens.append(camera)
            yield from read_frames(path, camera)

        jobs = Jobs(self.path, reader)
        self.addAsyncCleanup(jobs.close)
        first = jobs.start("first-key", INPUT)
        second = jobs.start("second-key", dict(INPUT, duration_s=1))
        await asyncio.sleep(0.2)
        cancelled = jobs.finish(first["id"], "OPERATOR_CANCELLED")
        await asyncio.wait_for(asyncio.gather(*jobs.readers.values(), return_exceptions=True), 4)
        completed = jobs.get(second["id"])
        self.assertEqual(opens, ["entry"])
        self.assertEqual(cancelled["reason"], "OPERATOR_CANCELLED")
        self.assertEqual(jobs.get(first["id"]), cancelled)
        self.assertEqual(completed["reason"], "DURATION_REACHED")
        self.assertGreater(completed["stats"]["valid_frames"], cancelled["stats"]["valid_frames"])

    async def test_active_limit_retry_and_expired_key(self):
        jobs = Jobs(self.path)
        self.addAsyncCleanup(jobs.close)
        keys = [str(uuid4()) for _ in range(MAX_ACTIVE)]
        old = [jobs.start(key, INPUT)["id"] for key in keys]
        with self.assertRaises(Problem) as caught:
            jobs.start("one-more", INPUT)
        self.assertEqual(caught.exception.status, 429)
        self.assertEqual(jobs.start(keys[0], INPUT)["id"], old[0])
        jobs.finish(old[0], "OPERATOR_CANCELLED")
        jobs.db.execute("UPDATE probes SET created=? WHERE id=?",
                        (time.time() - RETRY_WINDOW_S - 1, old[0]))
        self.assertNotEqual(jobs.start(keys[0], INPUT)["id"], old[0])

    async def test_process_loss_preserves_job_and_retry_key(self):
        # Crash before graceful shutdown so next startup must recover the durable row.
        program = """
import asyncio, os, sys
from pathlib import Path
from camera_ai.jobs import Jobs
async def crash():
    jobs = Jobs(Path(sys.argv[1]))
    print(jobs.start('crash-key', %r)['id'], flush=True)
    os._exit(0)
asyncio.run(crash())
""" % INPUT
        result = await asyncio.to_thread(subprocess.run, [sys.executable, "-c", program, str(self.path)],
                                         capture_output=True, text=True, timeout=15, check=True)
        jobs = Jobs(self.path)
        self.addAsyncCleanup(jobs.close)
        recovered = jobs.start("crash-key", INPUT)
        self.assertEqual(recovered["id"], result.stdout.strip())
        self.assertEqual(recovered["reason"], "PROBE_INTERRUPTED")
        with self.assertRaises(sqlite3.OperationalError):
            await asyncio.to_thread(Jobs, self.path)
