"""Exercise the official-core inventory using a tiny, isolated Git history."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_official_core.py"


class OfficialMergeTest(unittest.TestCase):
    def test_additions_renames_and_manual_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            upstream = root / "upstream"
            src = upstream / "cores/zxnext/src"
            src.mkdir(parents=True)
            (root / "scripts").mkdir()
            (root / "docs").mkdir()
            script = root / "scripts" / SCRIPT.name
            script.write_bytes(SCRIPT.read_bytes())

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                     "-c", "commit.gpgsign=false", *args], cwd=upstream, text=True,
                ).strip()

            git("init", "-q")
            (src / "old.vhd").write_text("old")
            (src / "keep.vhd").write_text("before")
            git("add", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            blob = git("rev-parse", "HEAD:cores/zxnext/src/keep.vhd")
            manifest = root / "docs" / "upstream-official-files.tsv"
            manifest.write_text(
                "path\tofficial_path\tofficial_blob\tsource\n"
                f"keep.vhd\tcores/zxnext/src/keep.vhd\t{blob}\tmister-kept\n"
            )
            before = manifest.read_bytes()
            (src / "old.vhd").rename(src / "renamed.vhd")
            (src / "keep.vhd").write_text("changed")
            (src / "new dma.vhd").write_text("new")
            (upstream / "elsewhere.vhd").write_text("unrelated")
            git("add", "-A")
            git("commit", "-qm", "next")
            cmd = [sys.executable, script, "--upstream", upstream, "--to", "HEAD", "--since"]
            result = subprocess.run([*cmd, base], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.count("NEW "), 2)
            self.assertIn("new dma.vhd", result.stdout)
            self.assertIn("renamed.vhd", result.stdout)
            self.assertIn("LOOK ", result.stdout)
            self.assertNotIn("elsewhere.vhd", result.stdout)
            self.assertEqual(manifest.read_bytes(), before)
            invalid = subprocess.run([*cmd, "missing", "--write"], capture_output=True, text=True)
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn("upstream revision unavailable", invalid.stderr)
            self.assertEqual(manifest.read_bytes(), before)
