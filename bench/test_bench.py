"""python3 -m unittest discover bench    (needs cc, libx11-dev, Xvfb)"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import fixtures  # noqa: E402
import measure  # noqa: E402


class Fixtures(unittest.TestCase):
    def test_deterministic_sizes_and_needles(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for d in map(pathlib.Path, (a, b)):
                fixtures.make_repo(d / "repo", 200)
                fixtures.make_log(d / "big.log", 1_000_003)
            files = sorted(p.relative_to(a) for p in pathlib.Path(a).rglob("*") if p.is_file())
            self.assertEqual(len(files), 201)
            for f in files:
                self.assertEqual((pathlib.Path(a) / f).read_bytes(), (pathlib.Path(b) / f).read_bytes())
            self.assertEqual((pathlib.Path(a) / "big.log").stat().st_size, 1_000_003)
            hits = [f for f in files if fixtures.NEEDLE in (pathlib.Path(a) / f).read_text()]
            self.assertEqual(len(hits), fixtures.NEEDLE_FILES)


class Measure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.app = f"{cls.dir.name}/known_app"
        subprocess.run(["cc", "-O1", str(HERE / "known_app.c"), "-o", cls.app, "-lX11"], check=True)
        measure.become_subreaper()

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_known_app(self):
        r = measure.run_once([self.app], {}, timeout=10, settle=0.3, drop=False)
        # Upper bounds are loose: a busy machine only ever makes these later.
        self.assertGreater(r["window_ms"], 300)
        self.assertLess(r["window_ms"], 700)
        self.assertGreater(r["content_ms"], 800)
        self.assertLess(r["content_ms"], 1400)
        self.assertEqual(r["processes"], 2)
        self.assertAlmostEqual(r["pss_mb"], 64, delta=6)  # shared 64 MB counted once
        self.assertGreater(r["rss_mb"], 120)  # RSS counts it twice
        self.assertEqual(measure.descendants(os.getpid()), set())  # nothing left running

    def test_crash_is_an_error_not_a_result(self):
        with self.assertRaisesRegex(RuntimeError, "exited with 3"):
            measure.run_once([self.app, "crash"], {}, timeout=5, settle=0, drop=False)
        self.assertEqual(measure.descendants(os.getpid()), set())


if __name__ == "__main__":
    unittest.main()
