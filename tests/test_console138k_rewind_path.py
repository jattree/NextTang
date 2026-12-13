"""Exercise all four 2 MiB regions through the real cached, crossed DDR3 path."""

from pathlib import Path
import unittest

from test_machine_clocks import run_testbench
from test_zxnext_memory_port import MEMORY_RTL

RAM = Path(__file__).resolve().parents[1] / "rtl" / "memory"

BENCH = r"""
`timescale 1ns/1ps
module testbench;
    reg clk = 0, ddr = 0, reset = 1;
    always #18 clk = !clk;
    always #5 ddr = !ddr;
    reg req = 0, wr = 0;
    reg [22:0] addr;
    reg [7:0] din;
    wire ack, busy, request, write_byte, stall;
    wire [22:0] byte_addr;
    wire [7:0] byte_data, answer, dout;
    nexttang_zxnext_port_c_mux #(.ADDRESS_BITS(23)) mux (
        .clock(clk), .reset(reset),
        .a_request(1'b0), .a_read_n(1'b0), .a_address(23'd0), .a_write_data(8'd0), .a_wait(),
        .c_request(req), .c_read_n(wr), .c_address(addr), .c_write_data(din),
        .c_ack(ack), .c_read_data(dout), .c_busy(busy),
        .down_request(request), .down_read_n(write_byte), .down_address(byte_addr),
        .down_write_data(byte_data), .down_wait(stall), .down_read_data(answer)
    );

    wire line_req, ready, line_write, response;
    wire [18:0] line_addr;
    wire [127:0] payload, result;
    wire [15:0] enables;
    wire [2:0] faults;
    nexttang_zxnext_memory_port #(.ADDRESS_BITS(23), .CACHE(1)) port (
        .machine_clock(clk), .machine_reset(reset), .memory_available(!reset),
        .core_request(request), .core_read_n(write_byte), .core_address(byte_addr),
        .core_write_data(byte_data), .core_read_data(answer), .core_wait(stall),
        .memory_clock(ddr), .memory_reset(reset), .line_request(line_req),
        .line_ready(ready), .line_write(line_write), .line_address(line_addr),
        .line_write_data(payload), .line_write_enable(enables),
        .line_response_valid(response), .line_read_data(result),
        .fault_timeout(faults[0]), .fault_overrun(faults[1]), .fault_calibration_lost(faults[2])
    );

    wire command, push;
    wire [28:0] physical;
    wire [255:0] data;
    wire [31:0] mask;
    reg [255:0] returned = 0;
    reg [7:0] pipeline = 0;
    nexttang_gowin_ddr3_ui_adapter #(.ADDRESS_BITS(23), .POSTED_WRITES(1)) adapter (
        .clock(ddr), .reset(reset), .line_request(line_req), .line_ready(ready),
        .line_write(line_write), .line_address(line_addr), .line_write_data(payload),
        .line_write_enable(enables), .line_response_valid(response), .line_read_data(result),
        .controller_command_ready(1'b1), .controller_write_data_ready(1'b1),
        .controller_command_enable(command), .controller_address(physical),
        .controller_write_data(data), .controller_write_data_enable(push),
        .controller_write_data_mask(mask), .controller_read_data(returned),
        .controller_read_data_valid(pipeline[7])
    );

    // The four locations have identical cache indexes and differ only in
    // address bits 22 and 21. Check both halves of a 32-byte DDR beat.
    reg [255:0] words [0:3];
    integer lane, i, writes = 0;
    always @(posedge ddr) begin
        pipeline <= {pipeline[6:0], command && !push};
        if (command) begin
            if (physical[28:21] !== 0 || physical[18:0] !== (19'h48120 >> 2))
                $fatal(1,"unexpected beat %h",physical);
            if (push) begin
                writes <= writes + 1;
                for (lane=0; lane<32; lane=lane+1)
                    if (!mask[lane]) words[physical[20:19]][lane*8+:8] <= data[lane*8+:8];
            end else
                returned <= words[physical[20:19]];
        end
    end

    task access_byte(input [1:0] region, input [4:0] offset, input store, input [7:0] value);
        begin
            while (busy) @(negedge clk);
            addr = {region, 16'h2409, offset};
            din = value;
            wr = store;
            req = 1;
            @(negedge clk);
            // The mux must have captured the address and data by now.
            addr = 23'h7fffff;
            din = 0;
            while (!ack) @(negedge clk);
            req = 0;
            if (!store && dout !== value) $fatal(1,"region %d byte %d: %h != %h",region,offset,dout,value);
            @(negedge clk);
        end
    endtask
    initial begin
        #1000000; $fatal(1,"timeout");
    end
    initial begin
        for (i=0; i<4; i=i+1) words[i] = 0;
        repeat (5) @(negedge clk);
        reset = 0;
        for (i=0; i<4; i=i+1) begin
            access_byte(i, 0, 1, 8'h40+i);
            access_byte(i, 31, 1, 8'h80+i);
        end
        for (i=0; i<4; i=i+1) access_byte(i, 0, 0, 8'h40+i);
        for (i=3; i>=0; i=i-1) access_byte(i, 31, 0, 8'h80+i);
        if (faults !== 0 || writes != 8) $fatal(1,"fault %h, %d writes",faults,writes);
        for (i=0; i<4; i=i+1)
            if (words[i] !== {8'h80+i[7:0],240'b0,8'h40+i[7:0]}) $fatal(1,"physical alias");
        $display("ALL_REGIONS_DISTINCT");
        $finish;
    end
endmodule
"""


class RewindPathTest(unittest.TestCase):
    def test_same_offset_in_live_shadow_undo_and_notes(self):
        sources = MEMORY_RTL + [
            RAM / "nexttang_zxnext_port_c_mux.v",
            RAM / "nexttang_cpu_line_cache.v",
            RAM / "nexttang_gowin_ddr3_ui_adapter.v",
        ]
        self.assertIn("ALL_REGIONS_DISTINCT", run_testbench(BENCH, *sources))
