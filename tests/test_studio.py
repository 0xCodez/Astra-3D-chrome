"""Small regression checks for the standalone studio. No Blender, GPU or network."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import chrome
from kit import lens, prism

STYLE = json.loads(chrome.DEFAULT.read_text())


class Commands(unittest.TestCase):
    def test_frames(self):
        self.assertEqual(
            chrome.sequence("0:7:3,120,231:240:4"), [0, 3, 6, 120, 231, 235, 239]
        )
        self.assertEqual(len(chrome.sequence("0:240")), 240)
        for entry in [
            "",
            "240",
            "-1",
            "12,12",
            "40:20",
            "1:10:0",
            "7:8,3",
            "2.0",
            "0:241",
            "0:1:1:1",
        ]:
            with (
                self.subTest(entry=entry),
                self.assertRaises(argparse.ArgumentTypeError),
            ):
                chrome.sequence(entry)

    def test_names(self):
        self.assertEqual(chrome.slug("01-blue_hour"), "01-blue_hour")
        for entry in (
            "",
            "../etc",
            "a/b",
            "foo bar",
            "a..b",
            "/tmp",
            "x" * 57,
            "--take",
        ):
            with (
                self.subTest(entry=entry),
                self.assertRaises(argparse.ArgumentTypeError),
            ):
                chrome.slug(entry)

    def test_new_preserves_existing_work(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(chrome, "HERE", Path(folder)),
        ):
            (chrome.HERE / "examples").mkdir()
            (chrome.HERE / "examples/orbit.py").write_text("# fixture")
            request = SimpleNamespace(slug="02-lens", brief="A silver watch")
            chrome.new(request)
            root = chrome.HERE / "work/02-lens"
            data = json.loads((root / "look.json").read_text())
            self.assertEqual(data["lens"]["marks"], [])
            chrome.validate_style(data)
            (root / "model.py").write_text("edited")
            with self.assertRaises(SystemExit):
                chrome.new(request)
            self.assertEqual((root / "model.py").read_text(), "edited")

    def test_preset(self):
        chrome.validate_style(STYLE)
        for key, value in [
            ("lens", 0),
            ("key", [0, 0, 0]),
            ("eye", STYLE["scene"]["at"]),
            ("weather", [1, 2]),
            ("stop", float("nan")),
        ]:
            changed = deepcopy(STYLE)
            changed["scene"][key] = value
            with self.assertRaises(ValueError):
                chrome.validate_style(changed)

    def test_probe(self):
        job = {"style": STYLE, "width": 420, "frames": [14, 15, 16]}
        stream = dict(
            codec_name="h264",
            pix_fmt="yuv420p",
            width=420,
            height=594,
            nb_read_frames="3",
            avg_frame_rate="24/1",
        )
        chrome.validate_movie(stream, job)
        for key, value in [
            ("nb_read_frames", "2"),
            ("avg_frame_rate", "25/1"),
            ("height", 596),
            ("pix_fmt", "yuv444p"),
        ]:
            with self.assertRaises(ValueError):
                chrome.validate_movie(dict(stream, **{key: value}), job)


class OpticalResponse(unittest.TestCase):
    def setUp(self):
        self.ph = np.full((198, 140, 3), 0.25, dtype=np.float32)
        self.mask = np.ones(self.ph.shape[:2], bool)
        self.params = dict(STYLE["lens"], marks=[], stars=0, screen=0)

    def test_exposure_seeds(self):
        def expose(n, grain):
            return lens.process(
                self.ph, self.mask, dict(self.params, exposure_id=n, grain=grain)
            )[0]

        a, b = expose(0, 1), expose(1, 1)
        np.testing.assert_array_equal(a, expose(0, 1))
        np.testing.assert_array_equal(expose(0, 0), expose(1, 0))
        self.assertGreater(float(np.std(a - b)), 0.005)
        self.assertTrue(np.isfinite(a).all() and 0 <= a.min() <= a.max() <= 1)

    def test_matte_excludes_bright_sky(self):
        self.ph[98:101, 69:72, :] = 20.0
        mark = [(0.5, 0.5, 0.2, 1.0)]
        self.assertTrue(
            prism.samples(self.ph, self.mask, mark, self.params)[0]["peaks"]
        )
        self.mask[:] = False
        self.assertEqual(
            prism.samples(self.ph, self.mask, mark, self.params)[0]["peaks"], []
        )
        self.assertEqual(lens.candidates(self.ph, self.mask, self.params), [])

    def test_tracking_restarts_across_gaps(self):
        records = []
        for frame in [88, 89, 90, 180, 181]:
            visible = frame < 100
            probe = {
                "origin": (frame, 60),
                "scale": (0.2, 2),
                "peaks": [[0, 0, 1, 1.2]] if visible else [],
            }
            records.append({"frame": frame, "probes": [probe]})
        stars = prism.combine("loop", records, 140)
        self.assertEqual([row[0][0] for row in stars[:3]], [88, 89, 90])
        self.assertEqual(stars[3:], [[], []])
        self.assertEqual(prism.combine("loop", [], 140), [])


if __name__ == "__main__":
    unittest.main()
