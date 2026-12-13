// SPDX-License-Identifier: GPL-3.0-or-later
// Companion SYS port 0 on an external Pico W. The SPI master moves bytes,
// not serial samples. The other side uses the Next's existing UART0 FIFOs.
// MODE 1, MSB first, SCLK <= 25 MHz, clk = 28.125 MHz. Independent of the
// HID decoder: both return zero outside their own reply bits.
`default_nettype none
module nexttang_companion_port (
    input wire clk, reset,
    input wire cs_n, sclk, mosi,
    output reg miso,
    output wire irq_n,
    input wire [7:0] tx_byte,
    input wire tx_valid,
    output wire tx_take,
    output wire [7:0] rx_byte,
    output wire rx_valid,
    input wire rx_ready,
    output wire time_valid,
    output wire [7:0] time_byte
);
    reg [2:0] bit_index = 0;
    reg [3:0] index = 0;
    reg [6:0] shift = 0;
    wire [7:0] incoming = {shift,mosi};
    reg sys = 0, port_zero = 0;
    reg [7:0] cmd = 0, op = 0;
    // One event per completed SPI byte at most. Its payload is held for
    // >= 8.9 clk periods. A short or aborted GET never consumes a byte.
    reg event_toggle = 0;
    reg [7:0] payload = 0;
    reg [1:0] kind = 0;
    localparam PUT = 2'd1, GET = 2'd2, TIME = 2'd3;
    reg [2:0] event_sync = 0;
    wire arrived = event_sync[2] != event_sync[1];
    always @(posedge clk) event_sync <= {event_sync[1:0],event_toggle};

    // Advertise one byte to GET, as used by sys_port_get. Hold its data
    // through the final falling edge and interrupt until read.
    reg [7:0] held = 0;
    reg pending = 0;
    assign tx_take = tx_valid && !pending && !reset;
    assign irq_n = !pending;
    always @(posedge clk) begin
        if (tx_take) begin held <= tx_byte; pending <= 1; end
        if ((arrived && kind == GET) || reset) pending <= 0;
    end

    // Each STATUS grants at most one 16-byte PUT burst. Do not report new
    // space until the previous burst has drained to the UART receive FIFO.
    reg [7:0] queue [0:15];
    reg [4:0] wr = 0, rd = 0;
    assign rx_valid = wr != rd && !reset;
    assign rx_byte = queue[rd[3:0]];
    wire full = wr == {~rd[4],rd[3:0]};
    reg space = 0;
    always @(posedge clk) begin
        space <= (wr == rd) && !reset;
        if (arrived && kind == PUT && !full) begin
            queue[wr[3:0]] <= payload;
            wr <= wr + 1'b1;
        end
        if (rx_valid && rx_ready) rd <= rd + 1'b1;
        if (reset) begin wr <= 0; rd <= 0; end
    end

    // The SPI clock can stop. Synchronize the two flags on the incoming
    // frame, ahead of the first reply. held is stable while pending is set.
    reg [1:0] available = 0, credit = 0;
    always @(negedge sclk) begin
        available <= {available[0],pending};
        credit <= {credit[0],space};
    end
    reg [47:0] stamp = 0;
    reg ntp = 0;
    always @(negedge sclk or posedge cs_n) begin
        if (cs_n) begin
            index <= 0;
            bit_index <= 0;
        end else begin
            shift <= incoming[6:0];
            bit_index <= bit_index + 1'b1;
            if (bit_index == 7) begin
                if (index != 15) index <= index + 1'b1;
                if (index == 0) sys <= incoming == 0;
                if (index == 1) cmd <= incoming;
                if (index == 2) op <= incoming;
                if (index == 3) begin
                    port_zero <= incoming == 0;
                    ntp <= incoming[0];
                end
                if (sys && cmd == 7 && port_zero && index >= 4 && op == 2) begin
                    payload <= incoming;
                    kind <= PUT;
                    event_toggle <= ~event_toggle;
                end
                if (sys && cmd == 7 && port_zero && index == 5 && op == 1 && available[1]) begin
                    kind <= GET;
                    event_toggle <= ~event_toggle;
                end
                if (sys && cmd == 10 && op == 0 && ntp && index >= 4 && index <= 9) begin
                    stamp <= {stamp[39:0],incoming};
                    if (index == 9) begin
                        kind <= TIME;
                        event_toggle <= ~event_toggle;
                    end
                end
            end
        end
    end
    reg [7:0] answer;
    always @* begin
        answer = 0;
        if (sys && cmd == 5 && index == 3) answer[0] = available[1];
        if (sys && cmd == 6 && index == 3) answer[1] = available[1];
        if (sys && cmd == 7 && op == 0) begin
            if (index == 3) answer = 1; // one serial port, type 0
            if (index == 4 && !port_zero) answer = 8'hff;
            if (index == 5 && port_zero) answer[0] = available[1];
            if (index == 6 && port_zero) answer[4] = credit[1];
        end
        if (sys && cmd == 7 && op == 1 && index == 5 && port_zero && available[1])
            answer = held;
    end
    reg [6:0] response = 0;
    always @(posedge sclk or posedge cs_n) begin
        if (cs_n) miso <= 0;
        else if (bit_index == 0) begin
            miso <= answer[7];
            response <= answer[6:0];
        end else begin
            miso <= response[6];
            response <= {response[5:0],1'b0};
        end
    end

    // SYS_TIME_SET sends struct tm fields. Feed the existing RTC setter
    // C + ss mm hh weekday dd MM yy. Repeated subtraction keeps division
    // off the critical path. Sunday (tm_wday 0) is register value 1.
    wire [7:0] year = stamp[47:40], month = stamp[39:32];
    wire [4:0] day = stamp[28:24];
    wire [2:0] weekday = stamp[31:29];
    wire [7:0] hour = stamp[23:16], minute = stamp[15:8], second = stamp[7:0];
    reg [55:0] fields = 0;
    reg [2:0] left = 0;
    reg [3:0] tens = 0;
    reg [1:0] state = 0;
    localparam IDLE=0, PREFIX=1, DIVIDE=2, ONES=3;
    assign time_valid = state == PREFIX || (state == DIVIDE && fields[7:0] < 10) || state == ONES;
    assign time_byte = state == PREFIX ? "C" : {4'h3, state == ONES ? fields[3:0] : tens};
    always @(posedge clk) begin
        if (reset) state <= IDLE;
        else case (state)
            IDLE: if (arrived && kind == TIME && year >= 100 && year < 200 &&
                    month < 12 && day > 0 && weekday < 7 && hour < 24 &&
                    minute < 60 && second < 60) begin
                fields <= {year - 8'd100,month + 8'd1,3'd0,day,
                           5'd0,weekday + 3'd1,hour,minute,second};
                left <= 7;
                tens <= 0;
                state <= PREFIX;
            end
            PREFIX: state <= DIVIDE;
            DIVIDE: if (fields[7:0] >= 10) begin
                tens <= tens + 1'b1;
                fields[7:0] <= fields[7:0] - 8'd10;
            end else state <= ONES;
            ONES: begin
                fields <= {8'd0,fields[55:8]};
                left <= left - 1'b1;
                tens <= 0;
                state <= left == 1 ? IDLE : DIVIDE;
            end
        endcase
    end
endmodule
`default_nettype wire
