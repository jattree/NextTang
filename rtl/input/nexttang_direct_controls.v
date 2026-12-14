// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 NextTang contributors
`default_nettype none

// Passive active-low controls alongside the existing Companion and UART paths.
// A disconnected input is pulled high. The membrane scans one row at a time.
module nexttang_direct_controls (
    input wire clock,
    input wire [4:0] stick_n,      // fire, up, down, left, right
    input wire [4:0] columns_n,
    input wire [11:0] usb_joystick,
    input wire [6:0] usb_columns,
    input wire [4:0] uart_keys,
    output wire [11:0] joystick,
    output wire [6:0] columns
);
    reg [4:0] stick_meta = 0, stick_sync = 0;
    reg [4:0] col_meta = 5'h1f, col_sync = 5'h1f;
    always @(posedge clock) begin
        stick_meta <= ~stick_n;
        stick_sync <= stick_meta;
        col_meta <= columns_n;
        col_sync <= col_meta;
    end
    assign joystick = usb_joystick | {7'b0, stick_sync};
    assign columns = usb_columns & {2'b11, ~uart_keys & col_sync};
endmodule

`default_nettype wire
