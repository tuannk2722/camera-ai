import asyncio
import json
import os
import re
from pathlib import Path
import tempfile
import time
import unittest
from uuid import uuid4

from camera_ai.jobs import Jobs
from camera_ai.replay import SourceError
from camera_ai.rtsp import _connection
from camera_ai.secret_file import resolve_source
from camera_ai.source_setup import write_new


REQUEST = {"adapter": "rtsp", "source_ref": "secret://entry", "camera_key": "gate",
           "transport": "tcp", "duration_s": 30}


def restrict_file(path):
    if os.name != "nt":
        path.chmod(0o600)
        return
    import win32api
    import win32security as sec
    token = sec.OpenProcessToken(win32api.GetCurrentProcess(), 8)
    sid = sec.GetTokenInformation(token, sec.TokenUser)[0]
    acl = sec.ACL()
    acl.AddAccessAllowedAce(sec.ACL_REVISION, 0x1F01FF, sid)
    sec.SetNamedSecurityInfo(str(path), sec.SE_FILE_OBJECT,
                             sec.DACL_SECURITY_INFORMATION | sec.PROTECTED_DACL_SECURITY_INFORMATION
                             | sec.OWNER_SECURITY_INFORMATION, sid, None, acl, None)


class RtspTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sources.json"
        self.db = Path(directory.name) / "probes.sqlite3"
        self.path.write_text("{}", encoding="utf-8")
        restrict_file(self.path)
        self.jobs = Jobs(self.db, secrets_file=self.path)
        self.addAsyncCleanup(self.jobs.close)

    async def test_unprovisioned_ref_is_terminal(self):
        result = self.jobs.start(str(uuid4()), REQUEST)
        await asyncio.gather(*self.jobs.readers.values())
        self.assertEqual(self.jobs.get(result["id"])["reason"], "SOURCE_UNAVAILABLE")

    @unittest.skipUnless(os.name == "nt", "Windows provisioning")
    async def test_provision_owner_only_and_preserve_existing_file(self):
        path = self.path.with_name("new.json")
        sources = {"entry": "rtsp://127.0.0.1/synthetic"}
        write_new(path, sources)
        self.assertEqual(resolve_source(path, "secret://entry"), sources["entry"])
        with self.assertRaises(OSError):
            write_new(path, {})
        self.assertEqual(resolve_source(path, "secret://entry"), sources["entry"])

    async def test_open_timeout_is_distinct_from_auth_failure(self):
        async def refuse(reader, writer):
            try:
                while True:
                    request = await reader.readuntil(b"\r\n\r\n")
                    seq = re.search(rb"CSeq: (\d+)", request).group(1)
                    if request.startswith(b"OPTIONS "):
                        reply = b"200 OK\r\nPublic: OPTIONS, DESCRIBE, SETUP, PLAY"
                    else:
                        reply = b'401 Unauthorized\r\nWWW-Authenticate: Basic realm="test"'
                    writer.write(b"RTSP/1.0 " + reply + b"\r\nCSeq: " + seq + b"\r\n\r\n")
                    await writer.drain()
            except (asyncio.IncompleteReadError, ConnectionResetError):
                pass
            finally:
                writer.close()

        async def hold(reader, writer):
            try:
                await reader.read()
            except ConnectionResetError:
                pass
            finally:
                writer.close()

        for handler, reason in ((refuse, "AUTH_FAILED"), (hold, "OPEN_TIMEOUT")):
            server = await asyncio.start_server(handler, "127.0.0.1", 0)
            async with server:
                port = server.sockets[0].getsockname()[1]
                stream = _connection(f"rtsp://127.0.0.1:{port}/entry", "gate", "tcp")
                with self.assertRaisesRegex(SourceError, reason):
                    await asyncio.wait_for(anext(stream), 8)

    async def test_reject_shared_secret_file(self):
        self.path.write_text('{"entry":"rtsp://127.0.0.1/example"}', encoding="utf-8")
        if os.name == "nt":
            import win32security as sec
            sd = sec.GetFileSecurity(str(self.path), sec.DACL_SECURITY_INFORMATION)
            acl = sd.GetSecurityDescriptorDacl()
            acl.AddAccessAllowedAce(sec.ACL_REVISION, 0x120089, sec.CreateWellKnownSid(sec.WinWorldSid))
            sd.SetSecurityDescriptorDacl(1, acl, 0)
            sec.SetFileSecurity(str(self.path), sec.DACL_SECURITY_INFORMATION, sd)
        else:
            self.path.chmod(0o644)
        with self.assertRaisesRegex(SourceError, "SOURCE_UNAVAILABLE"):
            resolve_source(self.path, "secret://entry")

    async def test_cancel_during_open_keeps_loop_responsive(self):
        connected = asyncio.Event()
        released = asyncio.Event()

        async def stall(reader, writer):
            connected.set()
            try:
                await reader.read()
            except ConnectionResetError:
                pass  # Windows reports the terminated decoder socket as a reset.
            finally:
                writer.close()
                released.set()

        server = await asyncio.start_server(stall, "127.0.0.1", 0)
        async with server:
            port = server.sockets[0].getsockname()[1]
            uri = f"rtsp://private:private-marker@127.0.0.1:{port}/test"
            self.path.write_text(json.dumps({"entry": uri}), encoding="utf-8")
            job = self.jobs.start(str(uuid4()), REQUEST)
            await asyncio.wait_for(connected.wait(), 5)
            start = time.monotonic()
            self.assertEqual(self.jobs.finish(job["id"], "OPERATOR_CANCELLED")["reason"], "OPERATOR_CANCELLED")
            self.assertLess(time.monotonic() - start, .5)
            await asyncio.wait_for(released.wait(), 3)
            self.assertNotIn(b"private-marker", self.db.read_bytes())
