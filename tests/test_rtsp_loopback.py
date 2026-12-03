"""Opt-in Windows integration with MediaMTX and FFmpeg. Uses only loopback."""

import asyncio
from contextlib import aclosing, ExitStack
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import httpx

from camera_ai.replay import SourceError
from camera_ai.rtsp import _connection
from test_rtsp import restrict_file


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def until(check, seconds=12):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            value = check()
            if value:
                return value
        except httpx.ConnectError:
            pass
        time.sleep(.1)
    raise AssertionError("Loopback check timed out")


@unittest.skipUnless(os.getenv("CAMERA_AI_TEST_MEDIAMTX"), "set CAMERA_AI_TEST_MEDIAMTX for RTSP loopback")
class LoopbackTest(unittest.TestCase):
    async def check_stalled_read(self, port):
        # Cut delivery after setup and the first decoded frame, keeping TCP connected.
        hold = asyncio.Event()
        finished = asyncio.Event()

        async def relay(reader, writer):
            upstream, sender = await asyncio.open_connection("127.0.0.1", port)
            async def copy(source, target, downstream):
                while data := await source.read(65536):
                    if not downstream or not hold.is_set():
                        target.write(data)
                        await target.drain()
            tasks = [asyncio.create_task(copy(reader, sender, False)),
                     asyncio.create_task(copy(upstream, writer, True))]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                writer.close()
                sender.close()
                finished.set()

        server = await asyncio.start_server(relay, "127.0.0.1", 0)
        async with server:
            address = server.sockets[0].getsockname()[1]
            uri = f"rtsp://127.0.0.1:{address}/synthetic"
            async with aclosing(_connection(uri, "stalled", "tcp")) as frames:
                await anext(frames)
                hold.set()
                with self.assertRaisesRegex(SourceError, "READ_TIMEOUT"):
                    async with asyncio.timeout(8):
                        async for _ in frames:
                            pass
            await asyncio.wait_for(finished.wait(), 3)

    def test_cli_udp_and_tcp_reconnect(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            folder = Path(tmp)
            log = stack.enter_context((folder / "gateway.log").open("wb"))
            token = secrets.token_hex(24)
            env = dict(os.environ, CAMERA_AI_OPERATOR_TOKEN=token)
            python = sys.executable
            if os.name == "nt" and sys.prefix != sys.base_prefix:
                python = sys._base_executable
                env["__PYVENV_LAUNCHER__"] = sys.executable

            def launch(args, output=subprocess.DEVNULL):
                child = subprocess.Popen(args, env=env, stdout=output, stderr=output,
                                         stdin=subprocess.DEVNULL)
                def stop():
                    if child.poll() is None:
                        child.terminate()
                    child.wait(5)
                stack.callback(stop)
                return child

            port = free_port()
            config = folder / "media.yml"
            config.write_text(f"rtspAddress: 127.0.0.1:{port}\nrtspTransports: [udp,tcp]\n"
                              "rtpAddress: 127.0.0.1:29240\nrtcpAddress: 127.0.0.1:29241\n"
                              "rtmp: false\nhls: false\nsrt: false\nwebrtc: false\nmoq: false\n"
                              "paths:\n  synthetic: {}\n", encoding="ascii")
            media = launch([os.environ["CAMERA_AI_TEST_MEDIAMTX"], str(config)])
            def ready():
                self.assertIsNone(media.poll())
                with socket.socket() as sock:
                    return sock.connect_ex(("127.0.0.1", port)) == 0
            until(ready)
            uri = f"rtsp://127.0.0.1:{port}/synthetic"
            publish = ["ffmpeg", "-nostdin", "-loglevel", "error", "-re", "-stream_loop", "-1", "-i",
                       "camera_ai/fixtures/entry-synthetic.mkv", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                       "-preset", "ultrafast", "-tune", "zerolatency", "-g", "12", "-f", "rtsp",
                       "-rtsp_transport", "tcp", uri]
            publisher = launch(publish)
            store = folder / "sources.json"
            store.touch()
            restrict_file(store)
            store.write_text(json.dumps({"entry": uri}), encoding="utf-8")
            api_port = free_port()
            cli = [python, "-m", "camera_ai", "--port", str(api_port)]
            launch(cli + ["serve", "--trace-frames", "--secrets-file", str(store), "--state-dir", tmp], log)
            client = stack.enter_context(httpx.Client(base_url=f"http://127.0.0.1:{api_port}",
                                                      headers={"Authorization": f"Bearer {token}"}, trust_env=False))
            until(lambda: client.get("/health/live").is_success)
            path = "/api/v1/probes"
            body = {"adapter": "rtsp", "transport": "tcp", "source_ref": "secret://entry", "camera_key": "tcp-test"}
            res = client.post(path, json=body, headers={"Idempotency-Key": "tcp-reconnect"})
            self.assertEqual(res.status_code, 202, res.text)
            location = res.headers["Location"]
            until(lambda: client.get(location).json()["stats"]["valid_frames"] > 0)
            conflict = client.post(path, json=dict(body, transport="udp"), headers={"Idempotency-Key": "conflict"})
            self.assertEqual(conflict.json()["code"], "RESOURCE_BUSY")
            publisher.terminate()
            publisher.wait(5)
            launch(publish)
            def epochs():
                trace = (folder / "gateway.log").read_text(errors="replace")
                return set(re.findall(r"camera=tcp-test epoch=([\w-]+) seq=1 ", trace))
            until(lambda: len(epochs()) >= 2)
            udp = subprocess.run(cli + ["probe", "--camera-key", "udp-test", "--transport", "udp",
                                        "--source-ref", "secret://entry", "--duration-s", "6"],
                                 env=env, capture_output=True, timeout=12)
            self.assertEqual(udp.returncode, 0, udp.stdout + udp.stderr)
            snapshot = json.loads(udp.stdout)
            stats = snapshot["stats"]
            self.assertEqual((snapshot["reason"], stats["width"], stats["height"]), ("DURATION_REACHED", 64, 48))
            self.assertGreater(stats["valid_frames"], 0)
            self.assertEqual(client.delete(location).json()["reason"], "OPERATOR_CANCELLED")
            asyncio.run(self.check_stalled_read(port))
            trace = (folder / "gateway.log").read_bytes()
            for private in (uri.encode(), token.encode()):
                self.assertNotIn(private, trace)
                self.assertNotIn(private, (folder / "probes.sqlite3").read_bytes())
