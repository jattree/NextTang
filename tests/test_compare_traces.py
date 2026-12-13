"""The sparse ZXNext comparison must account for every sampled cycle."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

COMPARE = Path(__file__).resolve().parent / "sim" / "zxnext" / "compare_traces.py"


class CompareTracesTest(unittest.TestCase):
    def compare(self, left, right, *args):
        with tempfile.TemporaryDirectory() as work:
            paths = [Path(work) / name for name in ("left", "right")]
            for path, samples in zip(paths, (left, right)):
                # The low bit of the 141-bit word is uart_tx.
                path.write_text("".join(f"{cycle} {word:036X}\n" for cycle, word in samples))
            return subprocess.run(
                [sys.executable, str(COMPARE), *paths, *args], check=False, capture_output=True, text=True,
            )

    def test_difference_only_at_final_sample(self):
        result = self.compare([(0, 0), (10, 1)], [(0, 0), (10, 0)])
        self.assertEqual(result.returncode, 1)
        self.assertIn("first difference at cycle 10: uart_tx", result.stdout)
        self.assertRegex(result.stdout, r"uart_tx\s+1\n")

    def test_limit_clips_a_span_between_changes(self):
        result = self.compare([(0, 0), (10, 1)], [(0, 1), (10, 0)], "--limit", "3")
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stdout, r"uart_tx\s+3\n")

    def test_limit_excludes_change_on_boundary(self):
        result = self.compare([(0, 0), (3, 1)], [(0, 0), (10, 0)], "--limit", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("identical over 3 cycles", result.stdout)

    def test_nonpositive_limits_cannot_hide_differences(self):
        for limit in ("0", "-1"):
            with self.subTest(limit=limit):
                result = self.compare([(0, 0)], [(0, 1)], "--limit", limit)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--limit must be positive", result.stderr)

    def test_identical_malformed_words_are_not_a_match(self):
        with tempfile.TemporaryDirectory() as work:
            trace = Path(work) / "broken"
            trace.write_text("0 broken\n")
            result = subprocess.run([sys.executable, str(COMPARE), trace, trace],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("invalid trace word", result.stderr)

    def test_matching_prefix_does_not_hide_a_truncated_trace(self):
        short = [(0, 1), (3, 1)]
        long = [(0, 1), (4, 0), (10, 1)]
        for left, right in ((short, long), (long, short)):
            with self.subTest(left=left):
                result = self.compare(left, right)
                self.assertEqual(result.returncode, 2)
                self.assertIn("different lengths", result.stderr)
                self.assertNotIn("identical", result.stdout)

    def test_limit_requires_both_traces_to_cover_every_requested_cycle(self):
        short = [(0, 1), (3, 1)]
        long = [(0, 1), (10, 1)]
        for left, right in ((short, long), (long, short), (short, short)):
            with self.subTest(left=left, right=right):
                result = self.compare(left, right, "--limit", "5")
                self.assertEqual(result.returncode, 2)
                self.assertIn("only 4 of 5 requested cycles", result.stderr)

    def test_prefix_can_end_at_the_last_sample_of_one_trace(self):
        result = self.compare([(0, 1), (3, 1)], [(0, 1), (4, 0), (10, 1)], "--limit", "4")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("identical over 4 cycles", result.stdout)

    def test_missing_initial_sample_is_not_a_match(self):
        for samples in ([], [(1, 0)]):
            with self.subTest(samples=samples):
                result = self.compare(samples, samples)
                self.assertEqual(result.returncode, 2)
                self.assertIn("cycle 0", result.stderr)

    def test_duplicate_or_decreasing_cycles_are_invalid(self):
        for end in (3, 2):
            with self.subTest(end=end):
                result = self.compare([(0, 0), (3, 1), (end, 0)], [(0, 0), (4, 0)])
                self.assertEqual(result.returncode, 2)
                self.assertIn("must increase", result.stderr)
