// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tb_companion_port;
    reg clk=0, reset=1, cs=1, sclk=0, mosi=0;
    always #17.778 clk=~clk;
    wire m, hid, irq_n, take, valid, tv;
    wire [7:0] rx, stamp;
    wire [10:1] keys;
    reg [7:0] tx=0;
    reg send=0, ready=0;
    nexttang_companion_port dut(clk,reset,cs,sclk,mosi,m,irq_n,
        tx,send,take,rx,valid,ready,tv,stamp);
    nexttang_companion_keyboard #(.KEY_MATRIX(0),.READY(1)) keyboard(
        .clock(clk),.reset(reset),.spi_cs_n(cs),.spi_sclk(sclk),
        .spi_mosi(mosi),.spi_miso(hid),.function_keys(keys));
    wire miso = m | hid;
    integer count=0, dates=0, half_period=25;
    reg [119:0] date;
    always @(posedge clk) begin
        if (send && take) send <= 0;
        if (valid && ready) begin
            if (rx !== count[7:0]) $fatal(1,"PUT data %x expected %x",rx,count);
            count <= count+1;
        end
        if (tv) begin
            date <= {date[111:0], stamp};
            dates <= dates+1;
        end
    end
    task automatic x(input [7:0] data, input [7:0] expected);
        integer n;
        reg [7:0] result;
        begin
            for(n=7;n>=0;n=n-1) begin
                mosi=data[n]; sclk=1; #(half_period);
                result[n]=miso; sclk=0; #(half_period);
            end
            if(expected !== 8'hxx && result!==expected) $fatal(1,"MISO %x expected %x",result,expected);
        end
    endtask
    task automatic start(input [7:0] cmd);
        begin cs=0; #17; x(0,8'hxx); x(cmd,0); end
    endtask
    task automatic stop;
        begin cs=1; #51; end
    endtask
    task automatic status(input [7:0] out_count, input [7:0] space);
        begin start(7); x(0,0); x(0,1); x(0,0); x(0,out_count); x(0,space); stop; end
    endtask
    integer i,j;
    initial begin
        #170; reset=0;
        start(0); x(0,0); x(0,'h5c); x(0,'h42); x(0,0); x(0,0); stop;
        status(0,16);
        // GET cannot consume a byte until the last response bit.
        @(negedge clk); tx="A"; send=1;
        #250; if(irq_n!==0) $fatal(1,"port interrupt missing");
        start(5); x('hff,0); x(0,1); stop;
        start(6); x(0,0); x(0,2); stop;
        start(7); x(1,0); x(0,0); x(1,0); stop;
        status(1,16);
        start(7); x(1,0); x(0,0); x(1,0); x(0,"A"); stop;
        status(0,16);
        if(irq_n!==1) $fatal(1,"interrupt stuck");
        // Consecutive full bursts, including the saturated byte count and FIFO wrap.
        for(j=0;j<16;j=j+1) begin
            half_period=20+(j%7);
            ready=0;
            start(7); x(2,0); x(0,0);
            for(i=0;i<16;i=i+1) x(j*16+i,0);
            stop; status(0,0);
            @(negedge clk); ready=1;
            #800; status(0,16);
        end
        if(count!=256) $fatal(1,"lost bytes");
        // 2026-12-13, Sunday, 15:59:28. No partial timestamp.
        start(10); x(0,0); x(1,0); x(126,0); stop;
        if(dates!=0) $fatal(1,"partial timestamp");
        start(10); x(0,0); x(1,0); x(126,0); x(11,0); x(13,0);
        x(15,0); x(59,0); x(28,0); stop; #2400;
        if(dates!=15 || date!=="C28591501131226") $fatal(1,"timestamp %s",date);
        // F3 must still pass through with SYS port enabled.
        cs=0; #20; x(1,0); x(1,0); x('h3c,0); stop; #400;
        if(keys[3]!==1) $fatal(1,"HID press");
        cs=0; #20; x(1,0); x(1,0); x('hbc,0); stop; #400;
        if(keys[3]!==0) $fatal(1,"HID release");
        $display("PASS port 0 status, IRQ, abort, GET, 256 PUT bytes, NTP and F3");
        $finish;
    end
endmodule
