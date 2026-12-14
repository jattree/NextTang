"""TAP conversion through the common dual-clock tape loader."""

from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT=Path(__file__).resolve().parents[1]
SOURCES=[REPO_ROOT/"rtl/memory/nexttang_rom.v",REPO_ROOT/"rtl/input/nexttang_tzx_player.v",
 REPO_ROOT/"rtl/loader/nexttang_async_byte_fifo.v",REPO_ROOT/"rtl/loader/nexttang_tzx_stream.v",
 REPO_ROOT/"rtl/loader/nexttang_tap_to_tzx_stream.v",REPO_ROOT/"rtl/loader/nexttang_classic_tape_loader.v"]

class ClassicTapeLoaderTests(unittest.TestCase):
 def test_tap_block_reaches_finished_waveform(self)->None:
  tap=b"\x01\x00\x00"
  assigns="\n".join(f"image[{i}]=8'h{b:02x};" for i,b in enumerate(tap))
  bench=f"""`timescale 1ns/1ps
module testbench;reg write_clock=0,tape_clock=0,write_reset=1,tape_reset=1,content_start=0,play_start=0;
reg[2:0]content_format=1;reg[7:0]content_byte=0;reg content_valid=0,content_done=0;reg tape_enable=1;
wire file_pause,ear,active,finished,fault,fault_unsupported;wire[7:0]current_block;
wire[16:0]byte_position;reg[7:0]image[0:2];integer i,toggles=0;reg previous=0;
always #5 write_clock=~write_clock;always #7 tape_clock=~tape_clock;
always@(posedge tape_clock)begin previous<=ear;if(ear!=previous)toggles<=toggles+1;end
nexttang_classic_tape_loader #(.CLOCK_HZ(1000),.STANDARD_PILOT_LENGTH(2),.STANDARD_SYNC1_LENGTH(2),
.STANDARD_SYNC2_LENGTH(2),.STANDARD_ZERO_LENGTH(2),.STANDARD_ONE_LENGTH(3),
.HEADER_PILOT_PULSES(3),.DATA_PILOT_PULSES(2))dut(.*);
initial begin {assigns} repeat(3)@(posedge write_clock);write_reset=0;tape_reset=0;
@(negedge write_clock);content_start=1;@(negedge write_clock);content_start=0;
for(i=0;i<3;i=i+1)begin wait(!file_pause);@(negedge write_clock);content_byte=image[i];content_valid=1;
@(negedge write_clock);content_valid=0;end @(negedge write_clock);content_done=1;
@(negedge write_clock);content_done=0;repeat(5)@(negedge tape_clock);
if(active||finished)$fatal(1,"played before gate");play_start=1;
@(negedge tape_clock);play_start=0;wait(finished);#1;if(fault||toggles<20)$fatal(1,"tap f=%0d t=%0d",fault,toggles);
$display("CLASSIC_TAP_LOADER_PASS");$finish;end initial begin #200000;$fatal(1,"timeout");end endmodule"""
  self.run_bench(bench)

 def test_inflight_sectors_allow_tap_expansion_and_fifo_wrap(self) -> None:
  # SD backpressure only applies at a sector boundary. The shortest TAP
  # blocks expand from three bytes to six. Split length fields across
  # sectors and keep the reader idle until the first sector is buffered.
  self.run_bench(r"""
module testbench;
 reg write_clock=0,tape_clock=0,write_reset=1,tape_reset=1;
 reg content_start=0,content_valid=0,content_done=0,play_start=0,tape_enable=1;
 reg [2:0] content_format=1;
 reg [7:0] content_byte;
 wire file_pause,ear,active,finished,fault,fault_unsupported;
 wire [7:0] current_block;
 wire [16:0] byte_position;
 integer i;
 always #5 write_clock=~write_clock;
 always #7 tape_clock=~tape_clock;
 nexttang_classic_tape_loader #(.CLOCK_HZ(25),.STANDARD_PILOT_LENGTH(2),
   .STANDARD_SYNC1_LENGTH(2),.STANDARD_SYNC2_LENGTH(2),
   .STANDARD_ZERO_LENGTH(2),.STANDARD_ONE_LENGTH(3),
   .HEADER_PILOT_PULSES(3),.DATA_PILOT_PULSES(2)) dut(.*);
 initial begin
   repeat(5) @(negedge write_clock);
   write_reset=0; tape_reset=0; content_start=1;
   @(negedge write_clock); content_start=0;
   for(i=0;i<1536;i=i+1)begin
     if(i%512==0)begin
       if(i==512)begin
         @(negedge tape_clock); play_start=1;
         @(negedge tape_clock); play_start=0;
       end
       wait(!file_pause);
     end
     repeat(9) @(negedge write_clock);
     case(i%3)
       0: content_byte=1;
       1: content_byte=0;
       2: content_byte=8'hff;
     endcase
     content_valid=1;
     @(negedge write_clock); content_valid=0;
     if(fault) $fatal(1,"fault at byte %0d overflow=%b",i,dut.fifo_overflow);
   end
   repeat(5) @(negedge write_clock);
   content_done=1; @(negedge write_clock); content_done=0;
   wait(finished); #1;
   if(fault || byte_position!=3082) $fatal(1,"length %0d",byte_position);
   $display("CLASSIC_TAP_LOADER_PASS"); $finish;
 end
 initial begin #20000000; $fatal(1,"timeout"); end
endmodule
""")

 def run_bench(self, bench: str) -> None:
  with tempfile.TemporaryDirectory()as directory:
   root=Path(directory);src=root/"tb.sv";out=root/"tb.vvp";src.write_text(bench,encoding="ascii")
   c=subprocess.run(["iverilog","-g2012","-s","testbench","-o",str(out),*(str(x)for x in SOURCES),str(src)],cwd=REPO_ROOT,capture_output=True,text=True,check=False)
   self.assertEqual(c.returncode,0,c.stderr);r=subprocess.run(["vvp",str(out)],cwd=REPO_ROOT,capture_output=True,text=True,check=False)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertIn("CLASSIC_TAP_LOADER_PASS",r.stdout)

if __name__=="__main__":unittest.main()
