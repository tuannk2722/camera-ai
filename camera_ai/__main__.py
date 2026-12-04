import argparse
import json
import logging
import os
from pathlib import Path
import sys
from time import sleep
from uuid import UUID, uuid4

import httpx


def main():
    for output in (sys.stdout, sys.stderr):
        if not output.isatty():
            output.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Camera AI · Probe và phiên quan sát cục bộ")
    parser.add_argument("--port", type=int, default=8765)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Mở gateway trên 127.0.0.1")
    serve.add_argument("--state-dir", type=Path, default=Path(".state"))
    serve.add_argument("--secrets-file", type=Path, help="File JSON riêng của tài khoản gateway, đường dẫn tuyệt đối ngoài repo")
    serve.add_argument("--trace-frames", action="store_true")
    probe = commands.add_parser("probe", help="Đo fixture và in snapshot JSON cuối")
    probe.add_argument("--source-ref", default="fixture://entry-synthetic")
    probe.add_argument("--transport", choices=("udp", "tcp"), help="Bắt buộc với secret://")
    probe.add_argument("--camera-key", default="example-entry")
    probe.add_argument("--duration-s", default=30, type=int)
    probe.add_argument("--key", help="Dùng lại khóa để retry cùng job trong 24 giờ")
    probe.add_argument("--no-wait", action="store_true")
    for name in ("get", "cancel"):
        commands.add_parser(name).add_argument("id", type=UUID)
    session = commands.add_parser("session-start", help="Bắt đầu phiên quan sát cho camera tổng hợp example-entry")
    session.add_argument("--duration-s", type=int, required=True, help="Thời hạn từ 1 đến 1800 giây")
    session.add_argument("--key", help="Dùng lại khóa để lấy cùng phiên và thời hạn")
    commands.add_parser("session-status", help="Xem trạng thái phiên").add_argument("id", type=UUID)
    commands.add_parser("session-stop", help="Dừng phiên theo ID").add_argument("id", type=UUID)
    commands.add_parser("replay-result-check", help="Kiểm kết quả worker AC-08 bằng replay cô lập")
    commands.add_parser("replay-geometry-check", help="Kiểm tọa độ khung AC-09 trên replay tổng hợp")
    commands.add_parser("replay-face-check", help="Kiểm danh tính từng mặt trên frame replay đầu tiên")
    args = parser.parse_args()
    if args.command == "replay-geometry-check":
        from .replay import SourceError
        from .replay_geometry_check import run_check

        try:
            boxes, passed = run_check()
        except SourceError as exc:
            print(json.dumps({"code": exc.reason}))
            return 1
        print(json.dumps(boxes))
        return int(not passed)
    if args.command in ("replay-result-check", "replay-face-check"):
        import asyncio
        from .jobs import Problem
        from .replay import SourceError

        try:
            if args.command == "replay-face-check":
                from .replay_face_check import run_check
                results, passed = asyncio.run(run_check())
            else:
                from .replay_result_check import run_check
                results = asyncio.run(run_check())
                passed = all(row["published"] == int(case in ("valid", "new_epoch"))
                             for case, row in results.items())
        except (Problem, SourceError) as exc:
            print(json.dumps({"code": exc.code if isinstance(exc, Problem) else exc.reason}))
            return 1
        print(json.dumps(results))
        return int(not passed)
    token = os.environ.get("CAMERA_AI_OPERATOR_TOKEN")
    if not token or not token.isascii() or not token.isprintable() or any(c.isspace() for c in token):
        parser.error("Cần đặt CAMERA_AI_OPERATOR_TOKEN thành chuỗi ASCII in được, không có khoảng trắng.")
    if not 1 <= args.port <= 65535:
        parser.error("Port phải thuộc khoảng 1–65535.")
    if args.command == "serve":
        import uvicorn
        from .api import create_app

        if args.trace_frames:
            logging.basicConfig(level=logging.INFO)
            logging.getLogger("camera_ai.replay").setLevel(logging.DEBUG)
        app = create_app(args.state_dir / "probes.sqlite3", token, secrets_file=args.secrets_file)
        uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, proxy_headers=False)
        return 0

    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", trust_env=False,
                          headers={"Authorization": f"Bearer {token}"}, timeout=5) as client:
            if args.command == "probe":
                body = {
                    "adapter": "rtsp" if args.source_ref.startswith("secret://") else "replay",
                    "camera_key": args.camera_key,
                    "source_ref": args.source_ref, "duration_s": args.duration_s,
                }
                if args.transport:
                    body["transport"] = args.transport
                response = client.post("/api/v1/probes", json=body,
                                       headers={"Idempotency-Key": args.key or str(uuid4())})
                while response.is_success and not args.no_wait:
                    snapshot = response.json()
                    if snapshot["state"] not in {"QUEUED", "RUNNING"}:
                        break
                    sleep(0.1)
                    response = client.get(f"/api/v1/probes/{snapshot['id']}")
            elif args.command == "session-start":
                response = client.post("/admin/v1/cameras/example-entry/sessions",
                                       json={"duration_s": args.duration_s},
                                       headers={"Idempotency-Key": args.key or str(uuid4())})
            elif args.command == "session-status":
                response = client.get(f"/admin/v1/sessions/{args.id}")
            elif args.command == "session-stop":
                response = client.post(f"/admin/v1/sessions/{args.id}/stop")
            else:
                path = f"/api/v1/probes/{args.id}"
                response = client.get(path) if args.command == "get" else client.delete(path)
            result = response.json()
            print(json.dumps(result, ensure_ascii=True))
            return int(not response.is_success or result.get("state") == "FAILED")
    except (httpx.HTTPError, ValueError):
        print("Gateway loopback không trả về kết quả hợp lệ.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
