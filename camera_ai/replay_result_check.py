"""Exercise the observation commit boundary against isolated, short-lived replay sessions."""

import asyncio
from contextlib import asynccontextmanager, closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from .jobs import Jobs
from .observation_commit import FrameKey, ObservationCommit, ObservationScope
from .replay import FIXTURE, read_frames
from .sessions import CAMERA, Sessions


@asynccontextmanager
async def isolated_sessions():
    with TemporaryDirectory() as directory:
        path = Path(directory)
        jobs = Jobs(path / "probes.sqlite3")
        try:
            with closing(Sessions(path / "sessions.sqlite3", jobs.check_replay)) as sessions:
                yield sessions
        finally:
            await jobs.close()


async def run_check():
    async with isolated_sessions() as sessions:
        return await exercise(sessions)


async def exercise(sessions):
    results = {}
    changes = {"config": "config_rev", "gallery": "gallery_rev",
               "policy": "policy_rev", "model": "model_space"}
    cases = ("valid", *changes, "epoch", "new_epoch", "duplicate", "reordered", "stale", "stop", "expired",
             "wrong_request", "wrong_frame", "wrong_model", "restored_scope")
    for case in cases:
        session = await sessions.start(CAMERA, case, 1 if case == "expired" else 30)
        with closing(read_frames(FIXTURE, CAMERA)) as frames:
            first, second = next(frames), next(frames)
        scope = ObservationScope(first.site_id, CAMERA, session["id"], first.stream_epoch,
                                 session["config_rev"], "gallery-1", "policy-1", "synthetic-gray8")
        gate = ObservationCommit(sessions, scope)
        published = []
        if case in ("duplicate", "reordered", "new_epoch"):
            prior = first if case == "duplicate" else second
            request = gate.issue(prior, 5000)
            if gate.commit(request, request.reply_key, lambda: published.append(sum(prior.image_handle))) != "ACCEPTED":
                raise RuntimeError("Initial replay observation could not be committed")
        if case == "new_epoch":
            with closing(read_frames(FIXTURE, CAMERA)) as frames:
                first = next(frames)
            scope = replace(scope, stream_epoch=first.stream_epoch)
            gate.update_scope(scope)

        request = gate.issue(first, 1 if case == "stale" else 5000)
        reply = request.reply_key
        if case == "wrong_request":
            reply = gate.issue(first, 5000).reply_key
        elif case == "wrong_frame":
            reply = replace(reply, frame_key=FrameKey.from_frame(second))
        elif case == "wrong_model":
            reply = replace(reply, model_space="other-model")

        release = asyncio.Event()
        received = asyncio.Event()

        async def worker():
            value = sum(first.image_handle)
            received.set()
            await release.wait()
            return gate.commit(request, reply, lambda: published.append(value))

        before = len(published)
        async with asyncio.TaskGroup() as group:
            task = group.create_task(worker())
            await received.wait()
            if case in changes:
                gate.update_scope(replace(scope, **{changes[case]: "changed"}))
            elif case == "restored_scope":
                gate.update_scope(replace(scope, gallery_rev="gallery-2"))
                gate.update_scope(scope)
            elif case == "epoch":
                with closing(read_frames(FIXTURE, CAMERA)) as frames:
                    gate.update_scope(replace(scope, stream_epoch=next(frames).stream_epoch))
            elif case == "stop":
                sessions.stop(session["id"])
            elif case == "expired":
                await asyncio.sleep(1)
            elif case == "stale":
                await asyncio.sleep(.01)
            release.set()
        results[case] = {"reason": task.result(), "published": len(published) - before}
        sessions.stop(session["id"])
    return results
