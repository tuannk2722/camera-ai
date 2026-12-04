"""Replay first-frame recognition using synthetic, already-extracted face embeddings."""

from contextlib import closing

from .face_recognition import Face, Gallery, recognize_faces
from .observation_commit import ObservationCommit, ObservationScope
from .replay import FIXTURE, read_frames
from .replay_result_check import isolated_sessions
from .sessions import CAMERA


async def run_check():
    space = "synthetic-2d-v1"
    gallery = Gallery({"sample-a": ("An", [(1, 0), (2, 0)]), "sample-b": ("Binh", [(0, 1)])},
                      model_space=space, dimension=2, accept=.45, reject=.30, margin=.08)
    known = Face((.25, .25, .125, .125), (1, 0), True)
    ambiguous = Face((.5, .25, .125, .125), (1, 1), True)
    bodies = {"left": (.125, .125, .625, .75), "right": (.25, .125, .625, .75)}
    scenes = {
        "face_only": ([known], {}),
        "overlap": ([known, ambiguous], bodies),
        "reversed": ([ambiguous, known], dict(reversed(bodies.items()))),
        "unique": ([known], {"left": bodies["left"]}),
        "stopped": ([known], {}),
    }
    output = {}
    passed = True
    async with isolated_sessions() as sessions:
        for case, (faces, tracks) in scenes.items():
            session = await sessions.start(CAMERA, case, 30)
            with closing(read_frames(FIXTURE, CAMERA)) as frames:
                frame = next(frames)
            scope = ObservationScope(frame.site_id, CAMERA, session["id"], frame.stream_epoch,
                                     session["config_rev"], "synthetic-gallery-1", "observe", space)
            gate = ObservationCommit(sessions, scope)
            request = gate.issue(frame, 5000)
            matches = recognize_faces(gallery, request.reply_key.model_space, faces, tracks)
            if case == "stopped":
                sessions.stop(session["id"])
            published = []
            reason = gate.commit(request, request.reply_key, lambda: published.extend(matches))
            output[case] = dict(sequence=frame.sequence, commit=reason, faces=published)
            if case == "stopped":
                passed &= reason == "SESSION_ENDED" and not published
            else:
                expected = [(face.bbox, "KNOWN", "sample-a", "An") if face is known
                            else (face.bbox, "UNRESOLVED", None, None) for face in faces]
                observed = [(f["bbox"], f["identity"], f["person_id"], f["name"]) for f in published]
                passed &= reason == "ACCEPTED" and frame.sequence == 1 and observed == expected
                passed &= all(f["track_id"] == ("left" if case == "unique" else None) for f in published)
                sessions.stop(session["id"])
    return output, passed
