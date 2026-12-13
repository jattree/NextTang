"""Run the actual trace scripts through GHDL elaboration without generating traces.

The classic profile lint gate never sees this bench. A missing RZX player
previously broke both scripts even with replay disabled.
"""

from pathlib import Path
import shutil
import subprocess
import unittest


RUNNERS = Path(__file__).resolve().parent / "sim" / "zxnext"


@unittest.skipUnless(shutil.which("ghdl") and shutil.which("sjasmplus"),
                     "trace elaboration requires GHDL and sjasmplus")
class TraceElaborationTest(unittest.TestCase):
    def test_clock_and_lane_runners(self):
        for name in ("run_equivalence.sh", "run_spec256_follow.sh"):
            with self.subTest(runner=name):
                result = subprocess.run(
                    [RUNNERS / name, "--elaborate-only"],
                    capture_output=True, text=True, timeout=120,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
