"""The Console 138K's shared-machine profile, and the profiles beside it.

`shared-ddr3` builds the Console 138K on `rtl/platform/nexttang_next_machine.v`,
the board-independent Next machine the Tang Nano 20K uses, with no Spec256. It
stands beside `diagnostic-ddr3`, which carries Spec256 in its own top and is the
image verified on the board, so adding it must not change what that profile
builds.

Nothing in `make check` elaborates these tops (the core is VHDL and the DDR3
controller is vendor source kept outside Git), so these tests pin what can be
checked without the vendor tools: what each profile hands to the build.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
BOARD = REPO_ROOT / "boards" / "console138k"
DRIVER = BOARD / "build_zxnext.sh"

SPEC256_ONLY = [
    "rtl/cpu/nexttang_zxnext_spec256_lanes.vhd",
    "rtl/video/nexttang_spec256_overlay.v",
    "rtl/video/nexttang_spec256_background_rules.v",
    "rtl/video/nexttang_spec256_background_store.v",
    "rtl/memory/nexttang_spec256_plane_cache.v",
    "rtl/input/nexttang_spec256_uart_loader.v",
]
# The Next-keymap keyboard path. The shell names these modules inside a
# generate block that NEXT_KEYMAP 0 leaves out, and the list carries them so
# switching it on needs no build change.
NEXT_KEYBOARD = [
    "rtl/input/nexttang_usb_report_events.v",
    "rtl/input/nexttang_usb_next_keyboard.v",
    "rtl/input/keymaps.vhd",
    "rtl/input/membrane.vhd",
]
SWAPPED = {
    "boards/console138k/nexttang_console138k_zxnext_ddr3.v":
        "boards/console138k/nexttang_console138k_next_ddr3.v",
    "boards/console138k/console138k_zxnext_ddr3.sdc":
        "boards/console138k/console138k_next_ddr3.sdc",
    "boards/console138k/console138k_zxnext.gsc":
        "boards/console138k/console138k_next.gsc",
}


def sources(profile: str, vendor: str) -> list[str]:
    """The profile's build inputs, repository paths made relative."""
    done = subprocess.run(
        ["bash", str(DRIVER), "--profile", profile,
         "--vendor-source", vendor, "--print-sources"],
        capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr
    prefix = str(REPO_ROOT) + "/"
    return [line[len(prefix):] if line.startswith(prefix) else line
            for line in done.stdout.split()]


class SharedMachineProfileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vendor = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.vendor.cleanup)
        cls.spec256 = sources("diagnostic-ddr3", cls.vendor.name)
        cls.shared = sources("shared-ddr3", cls.vendor.name)

    def test_repository_inputs_exist(self) -> None:
        for path in self.shared:
            if path.startswith(self.vendor.name):
                continue        # Sipeed's generated DDR3 controller, outside Git
            with self.subTest(path=path):
                self.assertTrue((REPO_ROOT / path).is_file(), path)

    def test_shared_profile_builds_the_shared_machine_without_spec256(self) -> None:
        self.assertIn("rtl/platform/nexttang_next_machine.v", self.shared)
        self.assertEqual(
            [path for path in self.shared if "spec256" in path.lower()], [])
        self.assertNotIn(
            "boards/console138k/nexttang_console138k_zxnext_ddr3.v", self.shared)

    def test_it_differs_from_the_spec256_profile_by_exactly_this(self) -> None:
        expected = [SWAPPED.get(path, path) for path in self.spec256
                    if path not in SPEC256_ONLY]
        wrapper = expected.index(
            "boards/console138k/nexttang_console138k_next_ddr3.v")
        expected[wrapper:wrapper] = NEXT_KEYBOARD
        self.assertEqual(self.shared, expected)

    def test_spec256_profile_keeps_its_own_top_and_constraints(self) -> None:
        for path in list(SWAPPED) + SPEC256_ONLY + [
                "boards/console138k/console138k_zxnext_ddr3.cst"]:
            with self.subTest(path=path):
                self.assertIn(path, self.spec256)
        for path in SWAPPED.values():
            with self.subTest(path=path):
                self.assertNotIn(path, self.spec256)

    def test_both_images_use_the_same_pins(self) -> None:
        pins = "boards/console138k/console138k_zxnext_ddr3.cst"
        self.assertIn(pins, self.shared)
        self.assertEqual(
            [path for path in self.shared if path.endswith(".cst")], [pins])


class SharedShellTest(unittest.TestCase):
    """What the wrapper and the shell must agree on with the build."""

    def test_wrapper_names_its_own_top_and_includes_the_shell(self) -> None:
        wrapper = (BOARD / "nexttang_console138k_next_ddr3.v").read_text()
        self.assertEqual(
            re.findall(r"^`define NEXTTANG_ZXNEXT_TOP (\S+)", wrapper, re.M),
            ["nexttang_console138k_next_ddr3"])
        self.assertEqual(
            re.findall(r'^`include "(\S+)"', wrapper, re.M),
            ["nexttang_console138k_next.v"])
        self.assertTrue((BOARD / "nexttang_console138k_next.v").is_file())

    def test_shell_builds_on_the_shared_machine_only(self) -> None:
        shell = (BOARD / "nexttang_console138k_next.v").read_text()
        code = re.sub(r"//[^\n]*", "", shell)
        self.assertEqual(len(re.findall(r"\bnexttang_next_machine\b", code)), 1)
        # The core is instantiated once, inside the machine, never here.
        self.assertEqual(re.findall(r"^\s*zxnext\b", code, re.M), [])

    def test_timing_paths_name_the_machine_level(self) -> None:
        """The core sits one level down, in `machine`. A constraint that still
        names it at the top matches nothing, and Gowin drops it with a warning
        instead of failing."""
        timing = (BOARD / "console138k_next_ddr3.sdc").read_text()
        code = "\n".join(line for line in timing.splitlines()
                         if not line.lstrip().startswith(("#", "//")))
        cells = re.findall(r"\bcore/\S+", code)
        self.assertTrue(cells, "expected constraints on the core's cells")
        stale = [match.group(0)
                 for match in re.finditer(r"(\S*)\bcore/\S+", code)
                 if not match.group(1).endswith("machine/")]
        self.assertEqual(stale, [])


if __name__ == "__main__":
    unittest.main()
