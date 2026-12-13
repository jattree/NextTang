"""Nano build options must replace conflicting outputs as well as adding inputs."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from test_machine_clocks import run_testbench

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards/nano20k"
DRIVER = BOARD / "build_zxnext.sh"


class DirectControlsTest(unittest.TestCase):
    def test_all_switch_and_usb_combinations(self):
        result = run_testbench(r"""
module testbench;
    reg clk=0;
    always #5 clk=!clk;
    reg [4:0] physical;
    reg [11:0] pad;
    reg [6:0] usb;
    reg [4:0] uart;
    wire [11:0] joystick;
    wire [6:0] columns;
    nexttang_direct_controls dut (
        .clock(clk), .stick_n(~physical), .columns_n(~physical),
        .usb_joystick(pad), .usb_columns(usb), .uart_keys(uart),
        .joystick(joystick), .columns(columns));
    integer i,j,k;
    initial begin
        for (i=0;i<32;i=i+1) begin
            physical=i;
            repeat(2) @(negedge clk);
            for (j=0;j<32;j=j+1) begin
                pad={7'h59,j[4:0]};
                usb={2'b10,~j[4:0]};
                for (k=0;k<32;k=k+1) begin
                    uart=k;
                    #1;
                    if (joystick !== {7'h59,i[4:0]|j[4:0]}) $fatal(1,"pad");
                    if (columns !== {2'b10,~(i[4:0]|j[4:0]|k[4:0])}) $fatal(1,"columns");
                end
            end
        end
        physical=0; pad=0; usb=127; uart=0;
        repeat(2) @(negedge clk);
        if (columns !== 127 || joystick !== 0) $fatal(1,"release");
        $display("PASS");
        $finish;
    end
endmodule
""", ROOT / "rtl/input/nexttang_direct_controls.v")
        self.assertIn("PASS", result)

    def test_incompatible_options_are_rejected_before_synthesis(self):
        for args in (["--controls", "unknown"], ["--sprite-lutram", "6"],
                     ["--controls", "matrix", "--pi-pins", "1"],
                     ["--pi-i2s", "1", "--controls", "matrix"]):
            with self.subTest(args=args):
                result = subprocess.run([DRIVER, "--profile", "first", "--print-sources", *args],
                                        capture_output=True)
                self.assertEqual(result.returncode, 2)

    def test_actual_driver_inputs_for_each_pinout(self):
        # Stop at the vendor boundary. Inspect the generated project it sees.
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "gw_sh"
            stub.write_text("#!/bin/sh\necho REACHED_VENDOR\nexit 1\n")
            stub.chmod(0o700)
            for mode, count in (("usb", 0), ("db9", 3), ("matrix", 5)):
                with self.subTest(mode=mode):
                    out = Path(tmp) / mode
                    out.mkdir()
                    result = subprocess.run(
                        [DRIVER, "--profile", "first", "--output", out, "--controls", mode,
                         "--sprite-lutram", str(count)], capture_output=True, text=True,
                        env={**os.environ, "PATH": tmp + os.pathsep + os.environ["PATH"]})
                    self.assertIn("REACHED_VENDOR", result.stderr)
                    project = next(out.glob("*.tcl")).read_text()
                    shell = (out / "nexttang_nano20k_zxnext.v").read_text()
                    self.assertEqual("`define NEXTTANG_MATRIX" in shell, mode == "matrix")
                    self.assertEqual("`define NEXTTANG_DB9" in shell, mode != "usb")
                    pins, = re.findall(r"add_file \{([^}]+\.cst)\}", project)
                    loc = re.findall(r'IO_LOC "(.*?)" ([0-9,]+);', Path(pins).read_text())
                    signals = dict(loc)
                    numbers = [pin for _, group in loc for pin in group.split(",")]
                    self.assertEqual(len(loc), len(signals))
                    self.assertEqual(len(numbers), len(set(numbers)))
                    self.assertEqual("led[0]" in signals, mode == "usb")
                    self.assertEqual("ready_led" in signals, mode == "db9")
                    for name in ("pi_ce0_n", "debug_uart_rx", "sd_dat1", "sd_dat2"):
                        self.assertEqual(name in signals, mode != "matrix")
                    if mode != "usb":
                        self.assertEqual([int(signals[f"stick_n[{i}]"]) for i in range(5)],
                                         [18,20,31 if mode == "matrix" else 16,19,17])
                    if mode == "matrix":
                        for name, expected in (("row", [26,27,16,15,28,25,29,30]),
                                               ("col", [73,74,80,85,77])):
                            self.assertEqual([int(signals[f"matrix_{name}_n[{i}]"])
                                              for i in range(len(expected))], expected)
                    gsc, = re.findall(r"add_file \{([^}]+\.gsc)\}", project)
                    rules = Path(gsc).read_text()
                    self.assertEqual(re.findall(r"sprite_mod/attr(\d)/ram", rules),
                                     list(map(str, range(count))))
                    self.assertIn("syn_romstyle=logic", rules)
