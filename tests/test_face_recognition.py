import json
import math
import subprocess
import sys
import unittest


class FaceRecognitionTest(unittest.TestCase):
    def test_first_frame_names_stay_with_faces_in_every_scene(self):
        run = subprocess.run([sys.executable, "-m", "camera_ai", "replay-face-check"],
                             capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 0, (run.stdout, run.stderr))
        scenes = json.loads(run.stdout)
        for case in ("face_only", "overlap", "reversed", "unique"):
            with self.subTest(case=case):
                scene = scenes[case]
                self.assertEqual((scene["sequence"], scene["commit"]), (1, "ACCEPTED"))
                faces = {tuple(face["bbox"]): face for face in scene["faces"]}
                known = faces[(0.25, 0.25, 0.125, 0.125)]
                self.assertEqual((known["identity"], known["person_id"], known["name"]),
                                 ("KNOWN", "sample-a", "An"))
                self.assertEqual(known["track_id"], "left" if case == "unique" else None)
                if case in ("overlap", "reversed"):
                    other = faces[(0.5, 0.25, 0.125, 0.125)]
                    self.assertEqual((other["identity"], other["person_id"], other["name"]),
                                     ("UNRESOLVED", None, None))
                    self.assertIsNone(other["track_id"])
        self.assertEqual(scenes["stopped"]["faces"], [])
        self.assertEqual(scenes["stopped"]["commit"], "SESSION_ENDED")

    def test_cosine_thresholds_distinct_people_and_rejected_inputs(self):
        from camera_ai.face_recognition import Gallery

        people = {"a": ("A", [(2, 0), (3, 0)])}
        def match(vector, *, samples=people, space="test", quality=True):
            gallery = Gallery(samples, model_space="test", dimension=2,
                              accept=.8, reject=0, margin=.1)
            return gallery.identify(vector, space, quality)

        self.assertEqual(match((4, 3)), ("KNOWN", "a", "A", "MATCH"))
        self.assertEqual(match((0, 1))[0], "UNRESOLVED")
        self.assertEqual(match((-1, 0))[0], "UNREGISTERED")
        tied = {**people, "b": ("B", [(1, 0)])}
        self.assertEqual(match((1, 0), samples=tied)[3], "AMBIGUOUS_IDENTITY")
        for vector in (None, (0, 0), (math.nan, 0), (1,), (math.inf, 1)):
            self.assertEqual(match(vector)[3], "INVALID_EMBEDDING")
        self.assertEqual(match((1, 0), space="other")[3], "MODEL_SPACE_MISMATCH")
        self.assertEqual(match((1, 0), quality=False)[3], "LOW_QUALITY")
        self.assertEqual(match((1, 0), samples={})[3], "EMPTY_GALLERY")

    def test_two_known_faces_keep_names_when_competing_for_one_body(self):
        from camera_ai.face_recognition import Face, Gallery, recognize_faces

        gallery = Gallery({"a": ("An", [(1, 0)]), "b": ("Binh", [(0, 1)])},
                          model_space="s", dimension=2, accept=.45, reject=.30, margin=.08)
        faces = [Face((.1, .1, .1, .1), (0, 1), True),
                 Face((.5, .2, .1, .1), (1, 0), True)]
        matches = recognize_faces(gallery, "s", faces, {"body": (0, 0, 1, 1)})
        self.assertEqual([(m["name"], m["track_id"]) for m in matches],
                         [("Binh", None), ("An", None)])

    def test_single_crop_containing_inseparable_faces_cannot_name_either(self):
        from camera_ai.face_recognition import Face, Gallery, recognize_faces

        gallery = Gallery({"a": ("An", [(1, 0)])}, model_space="s", dimension=2,
                          accept=.45, reject=.30, margin=.08)
        crop = Face((.25, .25, .5, .5), (1, 0), True, single_face=False)
        result, = recognize_faces(gallery, "s", [crop], {})
        self.assertEqual((result["identity"], result["name"], result["reason"]),
                         ("UNRESOLVED", None, "AMBIGUOUS_CROP"))
