"""Layer 2 kept outside the memory the board serves must show as transparent.

rtl/video/layer2.vhd takes a map of the 16 KiB units of memory it can read.
Keep the old two-range mask as a sparse-map regression. Also exercise the
Console 138K mirror (banks 8 through 31) against the unrestricted path.
A mid-line switch to bank 32 makes a real request disagree with its earlier
prediction. This checks the core's contract, not a DDR controller.
"""

from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
LAYER2_RTL = REPO_ROOT / "rtl" / "video" / "layer2.vhd"

TESTBENCH = r"""
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity testbench is
    generic (console_map : boolean := false);
end entity;

architecture sim of testbench is
    signal clock_28 : std_logic := '0';
    signal clock_7 : std_logic := '0';
    signal sc : unsigned(1 downto 0) := "00";
    signal hc : unsigned(8 downto 0) := (others => '0');
    signal vc : unsigned(8 downto 0) := to_unsigned(10, 9);
    signal bank : std_logic_vector(6 downto 0) := "0001000";
    signal windowed_en, open_en : std_logic;
    function visible_units return std_logic_vector is
        variable mask : std_logic_vector(127 downto 0) := (others => '0');
    begin
        if console_map then
            mask(47 downto 24) := (others => '1');
        else
            mask(28 downto 24) := (others => '1');
            mask(38 downto 34) := (others => '1');
        end if;
        return mask;
    end function;
    signal requested, predicted : std_logic_vector(20 downto 0);
    signal prefetch_toggle : std_logic;
    signal memory_data, pixel : std_logic_vector(7 downto 0);
    signal done : boolean := false;
begin
    clock_28 <= not clock_28 after 5 ns when not done;
    clock_7 <= not clock_7 after 20 ns when not done;

    process (clock_28) begin
        if rising_edge(clock_28) then
            sc <= sc + 1;
        end if;
    end process;

    process (clock_7) begin
        if rising_edge(clock_7) then
            if hc = 319 then
                hc <= (others => '0');
            else
                hc <= hc + 1;
            end if;
        end if;
    end process;

    windowed: entity work.layer2
        generic map (
            g_unit_visible => visible_units
        )
        port map (
            i_CLK_7 => clock_7, i_CLK_28 => clock_28, i_sc => std_logic_vector(sc),
            i_phc => std_logic_vector(hc), i_pvc => std_logic_vector(vc),
            i_whc => std_logic_vector(hc), i_wvc => std_logic_vector(vc),
            i_layer2_en => '1', i_resolution => "00", i_palette_offset => "0000",
            i_scroll_x => (others => '0'), i_scroll_y => (others => '0'),
            i_clip_x1 => x"00", i_clip_x2 => x"ff", i_clip_y1 => x"00", i_clip_y2 => x"bf",
            i_layer2_active_bank => bank,
            o_layer2_sram_addr => open, o_layer2_req_t => open,
            i_layer2_sram_di => x"00",
            o_layer2_en => windowed_en, o_layer2_pixel => open
        );

    -- SRAM unit = RAM bank + 16. Answer the actual address with a bank marker.
    memory_data <= x"31" when unsigned(requested(20 downto 14)) = 47 else x"32";

    unwindowed: entity work.layer2
        port map (
            i_CLK_7 => clock_7, i_CLK_28 => clock_28, i_sc => std_logic_vector(sc),
            i_phc => std_logic_vector(hc), i_pvc => std_logic_vector(vc),
            i_whc => std_logic_vector(hc), i_wvc => std_logic_vector(vc),
            i_layer2_en => '1', i_resolution => "00", i_palette_offset => "0000",
            i_scroll_x => (others => '0'), i_scroll_y => (others => '0'),
            i_clip_x1 => x"00", i_clip_x2 => x"ff", i_clip_y1 => x"00", i_clip_y2 => x"bf",
            i_layer2_active_bank => bank,
            i_phc_la => std_logic_vector(hc + 8),
            o_layer2_pf_addr => predicted, o_layer2_pf_req_t => prefetch_toggle,
            o_layer2_sram_addr => requested, o_layer2_req_t => open,
            i_layer2_sram_di => memory_data,
            o_layer2_en => open_en, o_layer2_pixel => pixel
        );

    process
        variable windowed_count, open_count : natural;
        variable announced : std_logic_vector(20 downto 0);
        variable previous : std_logic;

        procedure count_line is
        begin
            windowed_count := 0;
            open_count := 0;
            -- Settle the pipeline, then count one whole line.
            for i in 1 to 8 loop
                wait until rising_edge(clock_7);
            end loop;
            for i in 1 to 320 loop
                wait until rising_edge(clock_7);
                if windowed_en = '1' then windowed_count := windowed_count + 1; end if;
                if open_en = '1' then open_count := open_count + 1; end if;
            end loop;
        end procedure;
    begin
        bank <= "0001000";          -- bank 8, inside the window
        count_line;
        report "BANK8 " & integer'image(windowed_count) & " " & integer'image(open_count);
        assert open_count > 200 and windowed_count = open_count
            report "bank 8 should show the same line in both" severity failure;

        if console_map then
            bank <= std_logic_vector(to_unsigned(31, 7));
            count_line;
            assert open_count > 200 and windowed_count = open_count
                report "bank 31 should still be visible" severity failure;

            -- In the middle of an active line, save a prediction, change NR12
            -- during its eight-pixel lead, then inspect the matching request.
            wait until falling_edge(clock_7) and hc = 64;
            previous := prefetch_toggle;
            wait until falling_edge(clock_7);
            assert prefetch_toggle /= previous and open_en = '1' and pixel = x"31"
                report "expected an active bank 31 prefetch" severity failure;
            announced := predicted;
            bank <= std_logic_vector(to_unsigned(32, 7));
            for i in 1 to 8 loop wait until falling_edge(clock_7); end loop;
            assert unsigned(announced(20 downto 14)) = 47 and
                   unsigned(requested(20 downto 14)) = 48 and
                   announced(13 downto 0) = requested(13 downto 0)
                report "bank switch must invalidate the earlier address" severity failure;
            wait until falling_edge(clock_7);
            assert open_en = '1' and pixel = x"32" and windowed_en = '0'
                report "bank 32 must be visible only on the unrestricted path" severity failure;
            count_line;
            assert open_count > 200 and windowed_count = 0
                report "bank 32 outside the mirror must remain hidden" severity failure;
        else
            bank <= "0010000";          -- bank 16, outside it
            count_line;
            report "BANK16 " & integer'image(windowed_count) & " " & integer'image(open_count);
            assert windowed_count = 0
                report "bank 16 must be hidden by the window" severity failure;
            assert open_count > 200
                report "without a window bank 16 must still show" severity failure;

            bank <= "0010010";          -- bank 18, the second range
            count_line;
            report "BANK18 " & integer'image(windowed_count) & " " & integer'image(open_count);
            assert open_count > 200 and windowed_count = open_count
                report "bank 18 should show the same line in both" severity failure;

        end if;
        report "LAYER2_WINDOW_PASS";
        done <= true;
        wait;
    end process;
end architecture;
"""


class Layer2WindowTest(unittest.TestCase):
    def test_layer2_outside_the_window_is_transparent(self) -> None:
        self.check_window("false")

    def test_console_mirror_and_bank_switch_during_prefetch(self) -> None:
        self.check_window("true")

    def check_window(self, console_map: str) -> None:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            tb = work / "testbench.vhd"
            tb.write_text(TESTBENCH, encoding="utf-8")
            for source in (LAYER2_RTL, tb):
                analysed = subprocess.run(
                    ["ghdl", "-a", "--std=08", "-fsynopsys",
                     f"--workdir={work}", str(source)],
                    cwd=REPO_ROOT, check=False, capture_output=True, text=True,
                )
                self.assertEqual(analysed.returncode, 0, analysed.stderr)
            result = subprocess.run(
                ["ghdl", "-r", "--std=08", "-fsynopsys",
                 f"--workdir={work}", "testbench", f"-gconsole_map={console_map}", "--stop-time=1ms"],
                cwd=work, check=False, capture_output=True, text=True,
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertIn("LAYER2_WINDOW_PASS", output)


if __name__ == "__main__":
    unittest.main()
