from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

import httpx


class SessionCLITest(unittest.TestCase):
    def test_stop_expiry_and_restart_from_separate_terminals(self):
        python = sys.executable
        env = dict(os.environ, CAMERA_AI_OPERATOR_TOKEN=secrets.token_hex(24))
        if os.name == "nt" and sys.prefix != sys.base_prefix:
            python = sys._base_executable
            env["__PYVENV_LAUNCHER__"] = sys.executable
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        command = [python, "-m", "camera_ai", "--port", str(port)]
        state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        client = self.enterContext(httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False))

        def launch():
            gateway = subprocess.Popen(command + ["serve", "--state-dir", str(state)], env=env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            def kill():
                if gateway.poll() is None:
                    gateway.kill()
                gateway.wait(timeout=5)
            self.addCleanup(kill)
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                self.assertIsNone(gateway.poll(), "gateway exited before startup")
                try:
                    if client.get("/health/live").is_success:
                        return kill
                except httpx.ConnectError:
                    pass
                time.sleep(.05)
            self.fail("gateway did not open its loopback listener")

        def cli(*args):
            result = subprocess.run(command + list(args), env=env, capture_output=True, timeout=12)
            self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
            return json.loads(result.stdout)

        kill = launch()
        invalid = subprocess.run(command + ["session-start", "--duration-s", "0"], env=env,
                                 capture_output=True, timeout=12)
        self.assertEqual(invalid.returncode, 1)
        self.assertEqual(json.loads(invalid.stdout)["code"], "VALIDATION_FAILED")
        first = cli("session-start", "--key", "cli-operator-stop", "--duration-s", "30")
        self.assertEqual(cli("session-status", first["id"]), first)
        self.assertEqual(cli("session-stop", first["id"])["reason"], "OPERATOR_STOPPED")
        timed = cli("session-start", "--key", "cli-expire", "--duration-s", "1")
        time.sleep(1.1)
        self.assertEqual(cli("session-status", timed["id"])["reason"], "DURATION_REACHED")
        args = ("session-start", "--key", "cli-gateway-crash", "--duration-s", "1800")
        interrupted = cli(*args)
        self.assertEqual(interrupted["state"], "ACTIVE")
        kill()
        kill = launch()
        recovered = cli(*args)
        self.assertEqual((recovered["id"], recovered["state"], recovered["reason"]),
                         (interrupted["id"], "STOPPED", "GATEWAY_RESTARTED"))
        self.assertEqual(cli("session-stop", recovered["id"]), recovered)
        resumed = cli("session-start", "--key", "cli-new-session", "--duration-s", "30")
        self.assertNotEqual(resumed["id"], interrupted["id"])
        cli("session-stop", resumed["id"])
        kill()
        with closing(sqlite3.connect(state / "sessions.sqlite3")) as db:
            actions = db.execute("""SELECT actor, action, reason FROM session_audit
                WHERE session_id=? ORDER BY rowid""", (recovered["id"],)).fetchall()
        self.assertEqual(actions, [("operator", "START", "SESSION_STARTED"), ("gateway", "STOP", "GATEWAY_RESTARTED")])
