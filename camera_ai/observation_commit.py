"""Validate a local worker result on the gateway event loop immediately before publication."""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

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


class ObservationCommit:
    def __init__(self, sessions: Sessions, scope: ObservationScope):
        self.sessions = sessions
        self.scope = scope
        self.last_sequence = 0

    def update_scope(self, scope: ObservationScope):
        old = self.scope
        if (old.camera_id, old.site_id, old.session_id, old.stream_epoch) != (
                scope.camera_id, scope.site_id, scope.session_id, scope.stream_epoch):
            self.last_sequence = 0
        self.scope = scope

    def commit(self, issued: ObservationScope, frame: Frame, max_age_ms: float,
               publish: Callable[[], None]) -> str:
        if issued != self.scope or (frame.site_id, frame.camera_id, frame.stream_epoch) != (
                issued.site_id, issued.camera_id, issued.stream_epoch):
            return "SCOPE_CHANGED"
        session = self.sessions.get(issued.session_id)
        if session["state"] != "ACTIVE":
            return "SESSION_ENDED"
        if (session["site_id"], session["camera_key"], session["config_rev"]) != (
                issued.site_id, issued.camera_id, issued.config_rev):
            return "SCOPE_CHANGED"
        if not 0 <= monotonic() * 1000 - frame.received_mono_ms < max_age_ms:
            return "FRAME_EXPIRED"
        if frame.sequence <= self.last_sequence:
            return "OUT_OF_ORDER"
        publish()
        self.last_sequence = frame.sequence
        return "ACCEPTED"
