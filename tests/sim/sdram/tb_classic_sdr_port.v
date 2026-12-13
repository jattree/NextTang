// Test the 48K and 128K maps through the Nano SDRAM controller and its pins.
`timescale 1ns/1ps
module tb;
    parameter BANKED = 1'b1;
    reg mclk=0, clk28=0, reset=1;
    always #5.926 mclk = !mclk;
    initial begin #5.926; forever #17.778 clk28 = !clk28; end

    reg [15:0] address=0;
    reg [7:0] data=0;
    reg cycle=0, write=0, io=0;
    reg [12:0] pixel=0;
    wire wait_n, rom, sel, screen, pulse, active, port_write, busy, ready, fault;
    wire [20:0] ad;
    wire [7:0] wd, rd, video;
    wire sclk, cs_n, ras_n, cas_n, we_n;
    wire [10:0] sa;
    wire [1:0] sba;
    wire [3:0] dqm;
    wire [31:0] dq;
    nexttang_classic_sdr_port #(.BANKED(BANKED)) bus (
        .clock(clk28), .reset(reset), .address(address), .write_data(data),
        .memory_cycle(cycle), .write(write), .io_write(io), .wait_n(wait_n),
        .rom(rom), .rom_select(sel), .screen_bank(screen), .a_request(pulse),
        .a_cycle(active), .a_read_n(port_write), .a_address(ad), .a_write_data(wd),
        .a_wait(busy), .video_clock(clk28), .video_address(pixel), .video_data(video));
    nexttang_sdr_sdram_service #(.WORD_CACHE(2)) dut (
        .machine_clock(clk28), .memory_clock(mclk), .reset(reset), .ready(ready),
        .a_request(pulse), .a_cycle_request(active), .a_read_n(port_write), .a_address(ad),
        .a_write_data(wd), .a_read_data(rd), .a_wait(busy),
        .c_request(1'b0), .c_read_n(1'b0), .c_address(23'd0), .c_write_data(8'd0),
        .b_pf_toggle(1'b0), .b_pf_address(21'd0), .b_toggle(1'b0), .b_address(21'd0),
        .fault_timeout(fault), .sdram_clk(sclk), .sdram_cke(), .sdram_cs_n(cs_n),
        .sdram_ras_n(ras_n), .sdram_cas_n(cas_n), .sdram_we_n(we_n), .sdram_addr(sa),
        .sdram_ba(sba), .sdram_dqm(dqm), .sdram_dq(dq));
    `include "tests/sim/sdram/sdr_model.vh"

    integer requests=0, waits=0;
    always @(posedge clk28) begin
        if (pulse) requests <= requests+1;
        if (!wait_n) waits <= waits+1;
        if (fault) $fatal(1,"controller timeout");
    end
    task automatic page(input [7:0] value);
        begin
            @(negedge clk28); io=1; address=16'h7ffd; data=value;
            @(negedge clk28); io=0;
        end
    endtask
    task automatic access(input [15:0] at, input [7:0] value, input writing);
        integer start;
        begin
            @(negedge clk28); address=at; cycle=1; write=writing; data=value; start=requests;
            @(posedge clk28);
            while(!wait_n) @(posedge clk28);
            if (!writing && rd!==value) $fatal(1,"read %h got %h expected %h",at,rd,value);
            repeat(2) @(posedge clk28); // extended strobes must not duplicate a request
            @(negedge clk28); cycle=0;
            if (requests-start !== (at>=16384)) $fatal(1,"request count %h",at);
        end
    endtask
    task automatic picture(input [7:0] value);
        begin
            @(posedge clk28); #1;
            if(video!==value) $fatal(1,"screen %h got %h expected %h",pixel,video,value);
        end
    endtask
    integer bank, offset;
    initial begin #5000000; $fatal(1,"watchdog"); end
    initial begin
        repeat(10) @(negedge clk28); reset=0; wait(ready);
        access(16'h0000,8'hff,1);
        if (rom!==1) $fatal(1,"ROM decode");
        for(offset=0;offset<6912;offset=offset+1) begin
            pixel=offset;
            access(16'h4000+offset,offset,1);
            picture(offset);
        end
        pixel=13'h1aff;
        for(bank=0;bank<(BANKED?8:1);bank=bank+1) begin
            page(bank);
            access(16'hdaff,8'h80+bank,1);
            access(16'hfaff,8'h40+bank,1);
        end
        for(bank=0;bank<(BANKED?8:1);bank=bank+1) begin
            page(bank);
            access(16'hdaff,8'h80+bank,0);
            access(16'hfaff,8'h40+bank,0);
        end
        page(8'h3f); page(0); // paging lock must also lock the display
        if ({sel,screen}!=={2{BANKED[0]}}) $fatal(1,"paging lock");
        if (BANKED) begin
            picture(8'h87);
            access(16'h5aff,8'h85,0);
            access(16'h9aff,8'h82,0);
            access(16'hdaff,8'h87,0);
        end else begin
            picture(8'hff);
            access(16'hdaff,8'h80,0);
        end
        if (waits==0 || refreshes<5) $fatal(1,"no stalls/refresh");
        $display("PASS banked=%d requests=%d wait cycles=%d refresh=%d",BANKED,requests,waits,refreshes);
        $finish;
    end
endmodule
