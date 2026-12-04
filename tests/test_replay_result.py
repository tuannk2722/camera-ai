import json
import subprocess
import sys
import unittest


class ReplayResultTest(unittest.TestCase):
    def test_cli_commits_only_current_observations(self):
        run = subprocess.run([sys.executable, "-m", "camera_ai", "replay-result-check"],
                             capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stderr)
        results = json.loads(run.stdout)
        expected = {"valid": "ACCEPTED", "new_epoch": "ACCEPTED", "stop": "SESSION_ENDED",
                    "expired": "SESSION_ENDED", "epoch": "SCOPE_CHANGED",
                    "config": "SCOPE_CHANGED", "gallery": "SCOPE_CHANGED",
                    "policy": "SCOPE_CHANGED", "model": "SCOPE_CHANGED",
                    "reordered": "OUT_OF_ORDER", "duplicate": "OUT_OF_ORDER",
                    "stale": "FRAME_EXPIRED", "wrong_request": "RESULT_MISMATCH",
                    "wrong_frame": "RESULT_MISMATCH", "wrong_model": "RESULT_MISMATCH",
                    "restored_scope": "SCOPE_CHANGED"}
        self.assertEqual({name: row["reason"] for name, row in results.items()}, expected)
        for row in results.values():
            self.assertEqual(row["published"], int(row["reason"] == "ACCEPTED"))
