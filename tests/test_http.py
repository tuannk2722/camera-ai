import concurrent.futures
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from jsonschema import Draft202012Validator, FormatChecker
import uvicorn
import yaml

from camera_ai.api import create_app
from camera_ai.replay import CATALOG


ROOT = Path(__file__).resolve().parents[1]
INPUT = {"adapter": "replay", "source_ref": "fixture://entry-synthetic", "camera_key": "entry"}
CONTRACT = yaml.safe_load((ROOT / "docs/spec/openapi.m0.yaml").read_text(encoding="utf-8"))
SESSION_CONTRACT = yaml.safe_load((ROOT / "docs/spec/openapi.admin-sessions.yaml").read_text(encoding="utf-8"))


def check_body(response, name, contract=CONTRACT):
    schema = {"$ref": f"#/components/schemas/{name}", "components": contract["components"]}
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(response.json())


class GatewayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = tempfile.TemporaryDirectory()
        cls.addClassCleanup(state.cleanup)
        cls.token = secrets.token_hex(32)
        app = create_app(Path(state.name) / "probes.sqlite3", cls.token)
        sock = socket.socket()
        cls.addClassCleanup(sock.close)
        sock.bind(("127.0.0.1", 0))
        cls.port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()

        def stop():
            server.should_exit = True
            thread.join(5)
            if thread.is_alive():
                raise RuntimeError("Gateway did not stop")

        cls.addClassCleanup(stop)
        deadline = time.monotonic() + 8
        while not server.started:
            if not thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("Gateway did not start")
            time.sleep(0.02)
        cls.client = httpx.Client(base_url=f"http://127.0.0.1:{cls.port}", trust_env=False,
                                  headers={"Authorization": f"Bearer {cls.token}"}, timeout=5)
        cls.addClassCleanup(cls.client.close)

    def start(self, body=INPUT, key=None, **headers):
        return self.client.post("/api/v1/probes", json=body,
                                headers={"Idempotency-Key": key or str(uuid4()), **headers})

    def problem(self, response, status, code):
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.headers["content-type"], "application/problem+json")
        check_body(response, "Problem")
        self.assertEqual((response.json()["status"], response.json()["code"]), (status, code))

    def test_liveness_auth_and_validation(self):
        response = self.client.get("/health/live", headers={"Authorization": ""})
        self.assertEqual((response.status_code, response.json()), (200, {"status": "alive"}))
        self.problem(self.start(Authorization="Bearer invalid"), 401, "UNAUTHENTICATED")
        self.problem(self.start(Origin="http://example.invalid"), 403, "FORBIDDEN")
        self.problem(self.start(key="short"), 422, "VALIDATION_FAILED")
        for change in ({"extra": 1}, {"transport": "tcp"}, {"camera_key": "bad/key"},
                       {"duration_s": True}, {"duration_s": "1"}, {"duration_s": 1801}, {"adapter": "rtsp"},
                       {"source_ref": "rtsp://private-value"}, {"source_ref": "C:/private-value"}):
            with self.subTest(change=change):
                result = self.start(dict(INPUT, **change))
                self.problem(result, 422, "VALIDATION_FAILED")
                self.assertNotIn("private-value", result.text)
        self.problem(self.start(dict(INPUT, adapter="rtsp", transport="tcp", source_ref="secret://entry")),
                     503, "SERVICE_UNAVAILABLE")
        self.problem(self.client.get(f"/api/v1/probes/{uuid4()}"), 404, "NOT_FOUND")

    def test_concurrent_retry_conflict_and_cancel(self):
        key = str(uuid4())
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(lambda _: self.start(key=key), range(2)))
        for res in responses:
            self.assertEqual(res.status_code, 202)
            check_body(res, "Probe")
        self.assertEqual(responses[0].json()["id"], responses[1].json()["id"])
        path = responses[0].headers["Location"]
        self.assertEqual(path, f"/api/v1/probes/{responses[0].json()['id']}")
        self.problem(self.start(dict(INPUT, duration_s=2), key=key), 409, "IDEMPOTENCY_CONFLICT")
        result = self.client.delete(path)
        check_body(result, "Probe")
        self.assertEqual(result.json()["reason"], "OPERATOR_CANCELLED")
        self.assertEqual(self.client.delete(path).json(), result.json())
        self.assertEqual(self.start(dict(INPUT, duration_s=30.0), key=key).json(), result.json())

    def test_unknown_fixture_is_a_terminal_job(self):
        start = self.start(dict(INPUT, source_ref="fixture://unknown"))
        self.assertEqual(start.status_code, 202)
        result = self.client.get(start.headers["Location"])
        check_body(result, "Probe")
        self.assertEqual(result.json()["reason"], "SOURCE_UNAVAILABLE")
        self.assertEqual(result.json()["stats"]["valid_frames"], 0)
        self.assertIsNone(result.json()["stats"]["width"])

    def test_local_session_retry_and_targeted_stop(self):
        path = "/admin/v1/cameras/example-entry/sessions"
        body = {"duration_s": 30}
        key = {"Idempotency-Key": str(uuid4())}
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            attempts = list(pool.map(lambda _: self.client.post(path, json=body, headers=key), range(2)))
        for response in attempts:
            self.assertEqual(response.status_code, 201, response.text)
            check_body(response, "Session", SESSION_CONTRACT)
        session = attempts[0].json()
        self.assertEqual(session, attempts[1].json())
        self.assertEqual((session["purpose"], session["intent"], session["state"]),
                         ("OBSERVE", "TIMED", "ACTIVE"))
        location = attempts[0].headers["Location"]
        self.assertEqual(self.client.get(location).json(), session)
        conflict = self.client.post(path, json={"duration_s": 31}, headers=key)
        self.assertEqual((conflict.status_code, conflict.json()["code"]), (409, "IDEMPOTENCY_CONFLICT"))
        new_key = {"Idempotency-Key": str(uuid4())}
        self.assertEqual(self.client.post(path, json=body, headers=new_key).status_code, 409)
        response = self.client.post(location + "/stop")
        check_body(response, "Session", SESSION_CONTRACT)
        stopped = response.json()
        self.assertEqual((stopped["state"], stopped["reason"]), ("STOPPED", "OPERATOR_STOPPED"))
        second = self.client.post(path, json=body, headers=new_key)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(self.client.post(location + "/stop").json(), stopped)
        self.assertEqual(self.client.get(second.headers["Location"]).json()["state"], "ACTIVE")
        self.assertEqual(self.client.post(path, json=body, headers=key).json(), stopped)
        self.client.post(second.headers["Location"] + "/stop").raise_for_status()

    def test_local_session_permissions_validation_and_source_errors(self):
        path = "/admin/v1/cameras/example-entry/sessions"
        key = {"Idempotency-Key": str(uuid4())}
        body = {"duration_s": 30}
        missing = f"/admin/v1/sessions/{uuid4()}"
        for method, url in (("POST", path), ("GET", missing), ("POST", missing + "/stop")):
            for headers, status, code in (({"Authorization": "Bearer invalid"}, 401, "UNAUTHENTICATED"),
                                          ({"Origin": "http://example.invalid"}, 403, "FORBIDDEN")):
                res = self.client.request(method, url, json=body, headers=key | headers)
                self.problem(res, status, code)
                check_body(res, "Problem", SESSION_CONTRACT)
        self.problem(self.client.get(missing), 404, "NOT_FOUND")
        self.problem(self.client.post(missing + "/stop"), 404, "NOT_FOUND")
        self.problem(self.client.post(path.replace("example-entry", "other"), json=body, headers=key), 404, "NOT_FOUND")
        for invalid in ({}, {"duration_s": True}, {"duration_s": 1801}, {"duration_s": "1"},
                        {"duration_s": 0}, dict(body, purpose="MONITOR")):
            self.problem(self.client.post(path, json=invalid, headers=key), 422, "VALIDATION_FAILED")
        self.problem(self.client.post(path, json=body), 422, "VALIDATION_FAILED")
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "input.mkv"
            with patch.dict(CATALOG, {"fixture://entry-synthetic": fixture}):
                for reason in ("SOURCE_UNAVAILABLE", "DECODE_FAILED"):
                    response = self.client.post(path, json=body, headers=key)
                    self.assertEqual((response.status_code, response.json()["code"]), (503, reason))
                    check_body(response, "Problem", SESSION_CONTRACT)
                    self.assertNotIn(tmp, response.text)
                    fixture.write_bytes(b"invalid")
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(lambda k: self.client.post(path, json=body, headers=k),
                                    (key, {"Idempotency-Key": str(uuid4())})))
        self.assertEqual(sorted(res.status_code for res in replies), [201, 409])
        winner = next(res for res in replies if res.status_code == 201)
        loser = next(res for res in replies if res.status_code == 409)
        self.assertEqual(loser.json()["code"], "RESOURCE_BUSY")
        self.client.post(winner.headers["Location"] + "/stop").raise_for_status()

    def test_cli_and_http_retrieve_same_terminal_result(self):
        key = str(uuid4())
        run = subprocess.run(
            [sys.executable, "-m", "camera_ai", "--port", str(self.port), "probe",
             "--camera-key", "entry", "--key", key],
            env=dict(os.environ, CAMERA_AI_OPERATOR_TOKEN=self.token),
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["reason"], "END_OF_FILE")
        self.assertEqual(result["stats"]["valid_frames"], 24)
        res = self.start(key=key)
        check_body(res, "Probe")
        self.assertEqual(res.json(), result)
        self.assertEqual(self.client.delete(res.headers["Location"]).json(), result)
