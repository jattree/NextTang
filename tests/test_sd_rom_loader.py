"""The SD ROM loader finds /machines/nexttang/roms and lands every image."""

from pathlib import Path
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
RTL = REPO_ROOT / "rtl/loader/nexttang_sd_rom_loader.v"

BENCH_HEAD = r"""
`timescale 1ns/1ps
module testbench;
 reg clock=0,reset=1,storage_ready=0,storage_done=0,storage_error=0;
 reg entry_valid=0;reg[7:0]entry_attributes=0;reg[31:0]entry_cluster=0,entry_size=0;
 reg[7:0]entry_name_length=0;wire[7:0]entry_name_index;reg[7:0]name[0:47];
 wire[7:0]entry_name_data=name[entry_name_index];
 reg[7:0]storage_file_byte=0;reg[31:0]storage_file_offset=0;reg storage_file_valid=0;
 wire directory_start;wire[31:0]directory_cluster;wire file_start;wire[31:0]file_cluster,file_size;
 wire rom_write_enable,rom_write_index;wire[13:0]rom_write_address;wire[7:0]rom_write_data;
 wire active,done,error;wire[1:0]error_code;integer i,writes0=0,writes1=0;
 reg[7:0]last_data=0;reg[13:0]last_address=0;
 always #5 clock=~clock;
 always @(posedge clock) if(rom_write_enable) begin
   if(rom_write_index) writes1=writes1+1; else writes0=writes0+1;
   last_data=rom_write_data; last_address=rom_write_address; end
 nexttang_sd_rom_loader #(.ROM_COUNT(@COUNT@)) dut(.*);
 task set_name(input integer length,input [8*48-1:0]text_value);
  begin entry_name_length=length;for(i=0;i<48;i=i+1)name[i]=
    i<length?text_value[(length-1-i)*8+:8]:0;end endtask
 task emit(input[7:0]attr,input[31:0]cluster,input[31:0]size);
  begin entry_attributes=attr;entry_cluster=cluster;entry_size=size;
   @(negedge clock);entry_valid=1;@(negedge clock);entry_valid=0;repeat(40)@(posedge clock);end endtask
 task finish_scan;begin @(negedge clock);storage_done=1;@(negedge clock);storage_done=0;end endtask
 task expect_directory(input[31:0]cluster);
  begin wait(directory_start);#1;if(directory_cluster!=cluster)
    $fatal(1,"directory %0d expected %0d",directory_cluster,cluster);@(negedge clock);end endtask
 task stream_rom(input integer count);
  begin for(i=0;i<count;i=i+1)begin @(negedge clock);storage_file_byte=i[7:0]^8'h5a;
    storage_file_offset=i;storage_file_valid=1;end @(negedge clock);storage_file_valid=0;
    finish_scan();end endtask
 initial begin #4000000;$fatal(1,"timeout");end
"""


def run_bench(rom_count: int, body: str, system: bool = False) -> str:
    bench = BENCH_HEAD.replace("@COUNT@", str(rom_count)) + body + "\nendmodule\n"
    if system:
        bench = bench.replace(".ROM_COUNT(", ".SYSTEM_NEXT(1), .ROM_COUNT(")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "tb.sv"
        output = root / "tb.vvp"
        source.write_text(bench, encoding="ascii")
        compiled = subprocess.run(
            ["iverilog", "-g2012", "-Wall", "-s", "testbench", "-o",
             str(output), str(RTL), str(source)],
            cwd=REPO_ROOT, capture_output=True, text=True, check=False)
        if compiled.returncode != 0:
            raise AssertionError(compiled.stderr)
        run = subprocess.run(["vvp", str(output)], cwd=REPO_ROOT,
                             capture_output=True, text=True, check=False)
        if run.returncode != 0:
            raise AssertionError(run.stdout + run.stderr)
        return run.stdout


class SdRomLoaderTests(unittest.TestCase):
    def test_system_next_layout_and_combined_rom(self) -> None:
        body = r"""
 integer checked=0;
 always @(negedge clock) if(rom_write_enable) begin
   if({rom_write_index,rom_write_address}!==checked[14:0] ||
      rom_write_data!==(checked[7:0]^8'h5a)) $fatal(1,"misrouted byte %0d",checked);
   checked=checked+1;
 end
 initial begin
  repeat(3)@(posedge clock);reset=0;storage_ready=1;
  expect_directory(0);set_name(8,"machines");emit(8'h10,20,0);finish_scan();
  expect_directory(20);set_name(8,"nexttang");emit(8'h10,80,0);
  set_name(4,"NEXT");emit(8'h10,30,0);finish_scan();
  expect_directory(30);set_name(@NAME@);emit(8'h20,99,@SIZE@);finish_scan();
  wait(file_start);#1;if(file_size!=@SIZE@||file_cluster!=99)$fatal(1,"dispatch");
  stream_rom(@TRANSFER@);
  repeat(3)@(posedge clock);#1;
  if(active||done!==(@SIZE@==@TRANSFER@)||error!==(@SIZE@!=@TRANSFER@)||
     checked!=@TRANSFER@) $fatal(1,"transfer");
  $display("SYSTEM_PASS");$finish;
 end
"""
        for count, name in ((1, '6,"48.ROM"'), (2, '7,"128.rom"')):
            size = 16384 * count
            for length in (size, size - 1):
                with self.subTest(count=count, length=length):
                    stimulus = body.replace("@NAME@", name).replace("@SIZE@", str(size))
                    self.assertIn("SYSTEM_PASS", run_bench(
                        count, stimulus.replace("@TRANSFER@", str(length)), system=True))

    def test_128k_pair_is_found_case_insensitively_and_streamed_in_order(self) -> None:
        body = r"""
 initial begin
  for(i=0;i<48;i=i+1)name[i]=0;repeat(3)@(posedge clock);reset=0;
  if(!active||done||error)$fatal(1,"idle state");
  storage_ready=1;
  expect_directory(0);
  set_name(5,"games");emit(8'h10,32'd12,0);
  set_name(8,"Machines");emit(8'h10,32'd20,0);finish_scan();
  expect_directory(20);
  set_name(7,"nextnano");emit(8'h10,32'd29,0);
  set_name(8,"NEXTTANG");emit(8'h10,32'd30,0);finish_scan();
  expect_directory(30);
  set_name(4,"roms");emit(8'h10,32'd40,0);finish_scan();
  expect_directory(40);
  set_name(10,"readme.txt");emit(8'h20,32'd59,32'd100);
  set_name(9,"128-1.ROM");emit(8'h20,32'd61,32'd16384);
  set_name(9,"128-0.rom");emit(8'h20,32'd60,32'd16384);finish_scan();
  wait(file_start);#1;if(file_cluster!=60||file_size!=16384)$fatal(1,"first rom dispatch");
  stream_rom(16384);
  if(writes0!=16384||writes1!=0||last_address!=14'd16383||last_data!=(8'hff^8'h5a))
    $fatal(1,"first rom writes %0d/%0d",writes0,writes1);
  expect_directory(40);
  set_name(9,"128-0.rom");emit(8'h20,32'd60,32'd16384);
  set_name(9,"128-1.rom");emit(8'h20,32'd61,32'd16384);finish_scan();
  wait(file_start);#1;if(file_cluster!=61)$fatal(1,"second rom dispatch");
  stream_rom(16384);repeat(3)@(posedge clock);#1;
  if(writes1!=16384||!done||active||error)$fatal(1,"second rom writes %0d done %0d",writes1,done);
  $display("SD_ROM_LOADER_PASS");$finish;
 end
"""
        self.assertIn("SD_ROM_LOADER_PASS", run_bench(2, body))

    def test_48k_single_rom_ignores_folders_with_the_wrong_name_length(self) -> None:
        body = r"""
 initial begin
  for(i=0;i<48;i=i+1)name[i]=0;repeat(3)@(posedge clock);reset=0;storage_ready=1;
  expect_directory(0);
  set_name(9,"machines2");emit(8'h10,32'd19,0);
  set_name(8,"machines");emit(8'h10,32'd20,0);finish_scan();
  expect_directory(20);set_name(8,"nexttang");emit(8'h10,32'd30,0);finish_scan();
  expect_directory(30);set_name(4,"ROMS");emit(8'h10,32'd40,0);finish_scan();
  expect_directory(40);
  set_name(6,"48.rom");emit(8'h10,32'd70,32'd16384);
  set_name(6,"48.ROM");emit(8'h20,32'd71,32'd16384);finish_scan();
  wait(file_start);#1;if(file_cluster!=71)$fatal(1,"48.rom must be the file, not the folder");
  stream_rom(16384);repeat(3)@(posedge clock);#1;
  if(writes0!=16384||writes1!=0||!done||error)$fatal(1,"48k landing");
  $display("SD_ROM_LOADER_PASS");$finish;
 end
"""
        self.assertIn("SD_ROM_LOADER_PASS", run_bench(1, body))

    def test_incomplete_or_failed_stream_cannot_release_the_cpu(self) -> None:
        for case, stimulus in {
            "truncated": "stream_rom(16383);",
            "gap": "storage_file_valid=1; storage_file_offset=1;",
            "read error on done": "storage_done=1; storage_error=1;",
            "duplicate": """storage_file_valid=1; storage_file_offset=0;
                             @(negedge clock); storage_file_offset=0;""",
        }.items():
            with self.subTest(case=case):
                body = r"""
 initial begin
  repeat(3)@(posedge clock);reset=0;storage_ready=1;
  expect_directory(0);set_name(8,"machines");emit(8'h10,20,0);finish_scan();
  expect_directory(20);set_name(8,"nexttang");emit(8'h10,30,0);finish_scan();
  expect_directory(30);set_name(4,"roms");emit(8'h10,40,0);finish_scan();
  expect_directory(40);set_name(6,"48.rom");emit(8'h20,71,16384);finish_scan();
  wait(file_start); @(negedge clock);
  @STIMULUS@
  repeat(4)@(posedge clock);#1;
  if(done||!error||active||rom_write_enable||directory_start||file_start)
    $fatal(1,"invalid stream did not fail closed");
  $display("BAD_ROM_REJECTED");$finish;
 end
"""
                self.assertIn("BAD_ROM_REJECTED", run_bench(1, body.replace("@STIMULUS@", stimulus)))

    def test_missing_folder_file_and_wrong_size_each_raise_their_code(self) -> None:
        body = r"""
 initial begin
  for(i=0;i<48;i=i+1)name[i]=0;repeat(3)@(posedge clock);reset=0;storage_ready=1;
  expect_directory(0);set_name(5,"games");emit(8'h10,32'd12,0);finish_scan();
  repeat(3)@(posedge clock);#1;if(!error||error_code!=1||active||done)$fatal(1,"folder missing code");
  reset=1;repeat(2)@(posedge clock);reset=0;
  expect_directory(0);set_name(8,"machines");emit(8'h10,32'd20,0);finish_scan();
  expect_directory(20);set_name(8,"nexttang");emit(8'h10,32'd30,0);finish_scan();
  expect_directory(30);set_name(4,"roms");emit(8'h10,32'd40,0);finish_scan();
  expect_directory(40);set_name(9,"128-0.rom");emit(8'h20,32'd60,32'd16384);finish_scan();
  repeat(3)@(posedge clock);#1;if(!error||error_code!=2)$fatal(1,"file missing code");
  reset=1;repeat(2)@(posedge clock);reset=0;
  expect_directory(0);set_name(8,"machines");emit(8'h10,32'd20,0);finish_scan();
  expect_directory(20);set_name(8,"nexttang");emit(8'h10,32'd30,0);finish_scan();
  expect_directory(30);set_name(4,"roms");emit(8'h10,32'd40,0);finish_scan();
  expect_directory(40);set_name(6,"48.rom");emit(8'h20,32'd71,32'd16385);finish_scan();
  repeat(3)@(posedge clock);#1;if(!error||error_code!=3||file_start)$fatal(1,"wrong size code");
  reset=1;repeat(2)@(posedge clock);reset=0;
  expect_directory(0);@(negedge clock);storage_error=1;@(negedge clock);storage_error=0;
  repeat(2)@(posedge clock);#1;if(!error||error_code!=0||active)$fatal(1,"storage error path");
  $display("SD_ROM_LOADER_PASS");$finish;
 end
"""
        self.assertIn("SD_ROM_LOADER_PASS", run_bench(1, body))


if __name__ == "__main__":
    unittest.main()
