# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the experimental external Pico separately from the onboard BL616."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards/nano20k"
SIM = ROOT / "tests/sim/input"


class PicoShield(unittest.TestCase):
    def test_pins_and_options(self):
        constraints = (BOARD / "nano20k_v3921_pico.cst").read_text()
        pins = {int(pin): name for name, pin in re.findall(
            r'IO_LOC "(.*?)" (\d+);', constraints)}
        self.assertEqual([pins[n] for n in (42, 41, 56, 54, 51)],
                         ["companion_miso", "companion_mosi", "companion_cs_n",
                          "companion_sclk", "companion_irq_n"])
        self.assertFalse(set(pins) & {*range(15, 21), *range(25, 32), 48, 71, 72})
        cmd = [BOARD / "build_zxnext.sh", "--profile", "first", "--print-sources"]
        plain = subprocess.check_output(cmd, text=True)
        self.assertIn("nano20k_v3923.cst", plain)
        self.assertNotIn("nexttang_companion_port.v", plain)
        shield = cmd + ["--pico-shield", "2"]
        plan = subprocess.check_output(shield, text=True)
        self.assertIn("nano20k_v3921_pico.cst", plan)
        self.assertNotIn("nano20k_v3923.cst", plan)
        self.assertIn("nexttang_companion_port.v", plan)
        for flag, value in (("--pi-pins", "1"), ("--esp-uart", "2"), ("--audio", "3")):
            self.assertEqual(subprocess.run(shield + [flag, value], capture_output=True).returncode, 2)

    def test_port(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "port"
            subprocess.run(["iverilog", "-g2012", "-s", "tb_companion_port", "-o", out,
                            SIM / "tb_companion_port.sv", ROOT / "rtl/input/nexttang_companion_keyboard.v",
                            ROOT / "rtl/input/nexttang_companion_port.v"], check=True)
            self.assertIn("PASS port 0", subprocess.check_output(["vvp", out], text=True))

    def test_uart(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = ["misc/debounce", "core/memory/nexttang_sdpram", "core/memory/nexttang_dpram2",
                     "serial/fifop", "serial/uart_tx", "serial/uart_rx", "serial/uart"]
            opts = ["--std=08", "-fsynopsys"]
            subprocess.run(["ghdl", "-a", *opts, *(ROOT / f"rtl/{f}.vhd" for f in files),
                            SIM / "tb_companion_uart.vhd"], cwd=tmp, check=True)
            subprocess.run(["ghdl", "-e", *opts, "tb_companion_uart"], cwd=tmp, check=True)
            text = subprocess.check_output(["ghdl", "-r", *opts, "tb_companion_uart",
                                            "--ieee-asserts=disable-at-0", "--stop-time=1ms"],
                                           cwd=tmp, text=True)
            self.assertIn("PASS UART0", text)
