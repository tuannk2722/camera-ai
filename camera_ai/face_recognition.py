"""Match individual face observations and optionally associate them with body tracks."""

from collections import Counter
from dataclasses import dataclass
from math import hypot, isfinite, sumprod


def _unit(vector, dimension):
    if vector is None or len(vector) != dimension or not all(map(isfinite, vector)):
        return None
    scale = max(map(abs, vector))
    if scale == 0:
        return None
    scaled = tuple(value / scale for value in vector)
    norm = hypot(*scaled)
    return tuple(value / norm for value in scaled)


class Gallery:
    """One local gallery snapshot, with samples grouped by immutable person ID."""

    def __init__(self, people, *, model_space, dimension, accept, reject, margin):
        if not (model_space and dimension > 0 and -1 <= reject < accept <= 1
                and isfinite(margin) and margin > 0):
            raise ValueError("Invalid matcher configuration")
        self.model_space = model_space
        self.dimension = dimension
        self.accept = accept
        self.reject = reject
        self.margin = margin
        self._people = {}
        for person_id, (name, samples) in people.items():
            units = tuple(_unit(vector, dimension) for vector in samples)
            if not units or None in units:
                raise ValueError("Invalid gallery sample")
            self._people[person_id] = name, units

    def identify(self, vector, model_space, quality_ok):
        if not self._people:
            return "UNRESOLVED", None, None, "EMPTY_GALLERY"
        if model_space != self.model_space:
            return "UNRESOLVED", None, None, "MODEL_SPACE_MISMATCH"
        if not quality_ok:
            return "UNRESOLVED", None, None, "LOW_QUALITY"
        query = _unit(vector, self.dimension)
        if query is None:
            return "UNRESOLVED", None, None, "INVALID_EMBEDDING"
        ranking = []
        for person_id, (name, samples) in self._people.items():
            score = max(sumprod(query, sample) for sample in samples)
            ranking.append((min(1.0, max(-1.0, score)), person_id, name))
        ranking.sort(reverse=True)
        best, person_id, name = ranking[0]
        if best < self.reject:
            return "UNREGISTERED", None, None, "BELOW_REJECT"
        if best < self.accept:
            return "UNRESOLVED", None, None, "BELOW_ACCEPT"
        if len(ranking) > 1 and best - ranking[1][0] < self.margin:
            return "UNRESOLVED", None, None, "AMBIGUOUS_IDENTITY"
        return "KNOWN", person_id, name, "MATCH"


@dataclass(frozen=True)
class Face:
    bbox: tuple[float, float, float, float]
    embedding: tuple[float, ...] | None
    quality_ok: bool
    single_face: bool = True


def _edges(box):
    x, y, w, h = box
    if not (0 <= x < x + w <= 1 and 0 <= y < y + h <= 1):
        raise ValueError("Expected a normalized source box")
    return x, y, x + w, y + h


def recognize_faces(gallery, model_space, faces, bodies):
    """Return one label per face. Track evidence requires an unambiguous one-to-one link."""
    body_edges = {track: _edges(box) for track, box in bodies.items()}
    results = []
    competing_faces = Counter()
    for face in faces:
        left, top, right, bottom = _edges(face.bbox)
        overlaps = [track for track, (x1, y1, x2, y2) in body_edges.items()
                    if x1 < right and left < x2 and y1 < bottom and top < y2]
        competing_faces.update(overlaps)
        track_id = None
        if face.single_face and len(overlaps) == 1:
            track, = overlaps
            x1, y1, x2, y2 = body_edges[track]
            if x1 <= left and y1 <= top and right <= x2 and bottom <= y2:
                track_id = track
        if face.single_face:
            identity, person_id, name, reason = gallery.identify(face.embedding, model_space, face.quality_ok)
        else:
            identity, person_id, name, reason = "UNRESOLVED", None, None, "AMBIGUOUS_CROP"
        results.append(dict(bbox=face.bbox, identity=identity, person_id=person_id,
                            name=name, reason=reason, track_id=track_id))
    for result in results:
        if competing_faces[result["track_id"]] > 1:
            result["track_id"] = None
    return results
