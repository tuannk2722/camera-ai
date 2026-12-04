"""Validate a local worker result on the gateway event loop immediately before publication."""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import isfinite
from time import monotonic
from uuid import uuid4

from .jobs import Problem
from .replay import Frame
from .sessions import Sessions


@dataclass(frozen=True)
class ObservationScope:
    site_id: str
    camera_id: str
    session_id: str
    stream_epoch: str
    config_rev: str
    gallery_rev: str
    policy_rev: str
    model_space: str


@dataclass(frozen=True)
class FrameKey:
    site_id: str
    camera_id: str
    stream_epoch: str
    sequence: int

    @classmethod
    def from_frame(cls, frame: Frame):
        return cls(frame.site_id, frame.camera_id, frame.stream_epoch, frame.sequence)


@dataclass(frozen=True)
class ObservationReplyKey:
    request_id: str
    frame_key: FrameKey
    model_space: str


@dataclass(frozen=True)
class ObservationRequest:
    reply_key: ObservationReplyKey
    received_mono_ms: float
    deadline_mono_ms: float
    generation: object = field(repr=False)


class ObservationCommit:
    def __init__(self, sessions: Sessions, scope: ObservationScope):
        self.sessions = sessions
        self._scope = scope
        self._generation = object()
        self._last_sequence = 0

    def update_scope(self, scope: ObservationScope) -> None:
        old = self._scope
        if scope == old:
            return
        if (old.site_id, old.camera_id, old.session_id, old.stream_epoch) != (
                scope.site_id, scope.camera_id, scope.session_id, scope.stream_epoch):
            self._last_sequence = 0
        # A rollback can restore equal revision values. Work issued before the change stays invalid.
        self._generation = object()
        self._scope = scope

    def _session_error(self) -> str | None:
        scope = self._scope
        session = self.sessions.get(scope.session_id)
        if session["state"] != "ACTIVE":
            return "SESSION_ENDED"
        if (session["site_id"], session["camera_key"], session["config_rev"]) != (
                scope.site_id, scope.camera_id, scope.config_rev):
            return "SCOPE_CHANGED"
        return None

    def issue(self, frame: Frame, max_age_ms: float) -> ObservationRequest:
        scope = self._scope
        if (frame.site_id, frame.camera_id, frame.stream_epoch) != (
                scope.site_id, scope.camera_id, scope.stream_epoch):
            raise Problem(409, "SCOPE_CHANGED")
        reason = self._session_error()
        if reason:
            raise Problem(409, reason)
        if not isfinite(max_age_ms) or max_age_ms <= 0:
            raise ValueError("max_age_ms must be finite and positive")
        key = ObservationReplyKey(str(uuid4()), FrameKey.from_frame(frame), scope.model_space)
        return ObservationRequest(key, frame.received_mono_ms, frame.received_mono_ms + max_age_ms, self._generation)

    def commit(self, issued: ObservationRequest, reply: ObservationReplyKey,
               publish: Callable[[], None]) -> str:
        if issued.generation is not self._generation:
            return "SCOPE_CHANGED"
        if reply != issued.reply_key:
            return "RESULT_MISMATCH"
        reason = self._session_error()
        if reason:
            return reason
        if not issued.received_mono_ms <= monotonic() * 1000 < issued.deadline_mono_ms:
            return "FRAME_EXPIRED"
        sequence = issued.reply_key.frame_key.sequence
        if sequence <= self._last_sequence:
            return "OUT_OF_ORDER"
        publish()
        self._last_sequence = sequence
        return "ACCEPTED"
