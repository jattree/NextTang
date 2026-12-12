// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 NextTang contributors
//
// A USB keyboard through the Tang Nano 20K's on-board BL616 running the
// FPGA-Companion firmware (github.com/harbaum/FPGA-Companion, Apache-2.0;
// protocol in its SPI.md, written here from that description).
//
// The BL616 is the SPI master (MODE 1: clock idles low, both sides shift out
// on the rising edge and sample on the falling edge, about 20 MHz) and the
// FPGA the target. Each message is framed by chip select and starts with a
// target byte and a command byte. This module answers just enough for the
// Companion to accept the FPGA and then takes its keyboard messages:
//
//   SYS (0) STATUS (0)   reply bytes 3-6: 5c 42 00 00 (READY 1) or 7c 42 00 00
//                        (READY 0). With 5c 42 the Companion treats the FPGA
//                        as ready and runs its start-up: it polls the SD card
//                        status 200 times 10 ms apart (zeros here: no card),
//                        finds no core config (no menu, no OSD; F12 is kept
//                        back), reads the DB9 state and the lights once, then
//                        waits for the interrupt line. Only a ready FPGA gets
//                        its interrupt served, which the lights need. With
//                        any other answer the Companion treats the FPGA as
//                        not ready: it re-polls STATUS every 250 ms and its
//                        USB task still forwards input (what NextNano
//                        answers; this module's only answer until
//                        2026-11-25). On 2026-11-14 a 5c 42 answer gave about
//                        200 messages (the SD card poll) and then no keys,
//                        with NextNano's older firmware on the BL616; the
//                        start-up above is read from FPGA-Companion 1.4.36
//                        and PR #248. On 2026-12-11 5c 42 again gave no keys,
//                        with a 1.4.36 build from before PR #248's command 5;
//                        the same image answering 7c 42 worked. 5c 42 with the
//                        PR #248 firmware is not yet tried on the board.
//   SYS (0) IRQ_CTRL (5) byte 2 acknowledges (not needed here: see below);
//                        reply byte 3 is the pending interrupts, bit 1 (HID)
//                        while the lights wait to be read.
//   HID (1) GET_LEDS (5) reply byte 3: bit 7 set (this core gives lights),
//                        bits 0-2 Num, Caps and Scroll Lock (FPGA-Companion
//                        PR #248). The first one arms the interrupt, which
//                        stays armed across machine resets; old firmware
//                        never sends it and so never gets an interrupt.
//                        Every other request reads zeros.
//
// lights_irq_n (FPGA pin 69 to the BL616) is low while the core's lights
// differ from the ones the Companion last read. The BL616 takes it as a low
// level, serves it by reading IRQ_CTRL and then GET_LEDS, and the line goes
// high again once the read lights match; a change in between keeps it low.
// The lights are counted from the key presses for now (Num, Caps and Scroll
// Lock toggle), and cleared by a machine reset.
//   HID (1) KEYBOARD (1) byte 2 is the USB HID usage code with bit 7 set on
//                        release; a modifier is 0x68 + its bit in the boot
//                        report (0x68 left control ... 0x6f right GUI).
//
//   HID (1) JOYSTICK (3) bytes 2 to 6: which joystick (0, 1, ...), the
//                        classic byte (bit 0 right, 1 left, 2 down, 3 up,
//                        4 to 7 fire buttons 1 to 4), analogue X and Y (not
//                        used here) and eight more buttons. Joystick 0 is
//                        given as the Next's left port and 1 as its right,
//                        in the core's order MODE X Z Y START A C B U D L R.
//                        Both firmware paths (SDL-mapped HID pads and Xbox
//                        pads) fill fire 1 to 4 from the bottom, right, left
//                        and top face buttons and extra buttons 0 to 3 from
//                        the left shoulder, right shoulder, Back/Select and
//                        Start (seen with a DragonRise SNES pad and an 8BitDo
//                        M30 in Xbox mode, 2026-11-25). They are laid out as
//                        on a SNES pad on a Mega Drive: left face A, bottom B
//                        (the Kempston fire), right C, left shoulder X, top
//                        Y, right shoulder Z, Start START and Select MODE.
//                        Extra buttons 4 to 7 (the SDL path's analogue
//                        triggers, the sticks' clicks) have no Next button.
//   HID (1) MOUSE (2)    bytes 2 to 4: buttons (bit 0 left, 1 right, 2
//                        middle), movement right and movement down, signed;
//                        byte 5, when the mouse has a wheel, its movement.
//                        Kept here as the Kempston mouse's counters: X counts
//                        up to the right and Y up the screen, each wrapping
//                        at 256, and four bits of wheel.
//
// Both firmware lines send joystick and mouse messages in this form
// (FPGA-Companion's SPI.md and hid.c; checked 2026-11-17). Not yet tried
// with a real pad or mouse.
//
// Only byte 2 of a keyboard message is used. Two firmware lines send keys this way: upstream
// FPGA-Companion since 2026-10 follows byte 2 with a filler and PS/2 set-2
// codes, while the build NextNano ships for the on-board BL616 (RetroSilicon's
// FPGA-Companion-wip, from an older upstream) sends byte 2 alone. Reading the
// PS/2 bytes (until 2026-11-14) gives no keys with NextNano's firmware, which
// Jon's board most likely runs (it ran NextNano). Byte 2 keeps a boot-report
// image (modifier bits and up to six held usages) that
// nexttang_usb_keyboard_matrix turns into the forty-key matrix and F1-F10.
//
// The SPI side runs on the BL616's own clock: at 20 MHz there is half a
// clock period (25 ns) between the target seeing a byte boundary and the first
// bit of the reply, too little for an oversampled design at 28 MHz, so every
// reply depends only on the message's target, command and byte position, all
// known in the SPI clock domain. Received scan codes cross to `clock` by a
// toggle; bytes are 400 ns apart at 20 MHz, many clocks of `clock`.
//
// seen goes high once a STATUS request has been answered (the Companion is
// there and talking) and stays high through machine resets: a ready
// Companion polls STATUS only at its start, and the top level gives pin 69
// to the interrupt only while seen is high. keyboard_message on each
// keyboard message received.

`default_nettype none

module nexttang_companion_keyboard #(
    // 1: the 40-key Spectrum matrix (keys) and F1-F10 from the held usages;
    // 0: no matrix (keys = 0; a Next-keymap path takes the events from
    // keyboard_message instead), F1-F10 straight from the events
    parameter integer KEY_MATRIX = 1,
    // 1: answer STATUS as a ready FPGA (5c 42), so the Companion serves the
    // lights interrupt; 0: as not ready (7c 42), the answer until 2026-11-25
    parameter integer READY = 1
) (
    input  wire        clock,           // machine domain
    input  wire        reset,
    // the BL616's SPI
    input  wire        spi_cs_n,
    input  wire        spi_sclk,
    input  wire        spi_mosi,
    output wire        spi_miso,
    output wire        lights_irq_n,           // to the BL616: lights to read (low)
    // results, `clock` domain
    output wire [39:0] keys,
    output wire [10:1] function_keys,
    output reg         seen = 1'b0,
    output reg         keyboard_message = 1'b0,
    output wire [7:0]  message_byte,           // the usage byte, valid with keyboard_message
    // joysticks 0 and 1, active high: MODE X Z Y START A C B U D L R
    output wire [11:0] joystick_left,
    output wire [11:0] joystick_right,
    // the Kempston mouse's counters and buttons (middle, right, left)
    output reg  [7:0]  mouse_x = 8'd0,
    output reg  [7:0]  mouse_y = 8'd0,
    output reg  [2:0]  mouse_buttons = 3'd0,
    output reg  [3:0]  mouse_wheel = 4'd0
);
    // ---------------------------------------------------- SPI clock domain
    reg [2:0] bit_count = 3'd0;
    reg [3:0] byte_count = 4'd0;           // saturates at 15
    reg [6:0] shift_in = 7'd0;
    reg [7:0] target = 8'd0;
    reg [7:0] command = 8'd0;
    reg [7:0] rx_data = 8'd0;
    // what rx_data is: 1 a keyboard usage byte, 3 status answered; joystick
    // 4 its number, 5 the classic byte, 6 the extra buttons; mouse 8 buttons,
    // 9 movement right, 10 movement down, 11 wheel; 12 the lights just read
    reg [3:0] rx_kind = 4'd0;
    reg       rx_toggle = 1'b0;
    // from the machine domain, still while chip select is low (see there)
    reg [2:0] leds_shadow = 3'd0;
    reg       pending_shadow = 1'b0;
    reg [2:0] sent_leds = 3'd0;            // the lights in this GET_LEDS reply

    wire [7:0] byte_in = {shift_in, spi_mosi};
    always @(negedge spi_sclk or posedge spi_cs_n) begin
        if (spi_cs_n) begin
            bit_count <= 3'd0;
            byte_count <= 4'd0;
        end else begin
            shift_in <= byte_in[6:0];
            bit_count <= bit_count + 3'd1;
            if (bit_count == 3'd7) begin
                if (byte_count != 4'd15) byte_count <= byte_count + 4'd1;
                if (byte_count == 4'd0) target <= byte_in;
                if (byte_count == 4'd1) command <= byte_in;
                // hand interesting bytes to the machine domain
                if (target == 8'd1 && command == 8'd1 && byte_count == 4'd2) begin
                    rx_data <= byte_in; rx_kind <= 4'd1; rx_toggle <= !rx_toggle;
                end else if (target == 8'd0 && command == 8'd0 && byte_count == 4'd6) begin
                    rx_data <= 8'd0; rx_kind <= 4'd3; rx_toggle <= !rx_toggle;
                end else if (target == 8'd1 && command == 8'd3 &&
                             (byte_count == 4'd2 || byte_count == 4'd3 || byte_count == 4'd6)) begin
                    rx_data <= byte_in; rx_toggle <= !rx_toggle;
                    rx_kind <= byte_count == 4'd2 ? 4'd4 : byte_count == 4'd3 ? 4'd5 : 4'd6;
                end else if (target == 8'd1 && command == 8'd2 && byte_count >= 4'd2 && byte_count <= 4'd5) begin
                    rx_data <= byte_in; rx_toggle <= !rx_toggle;
                    rx_kind <= 4'd6 + byte_count;       // 8 to 11
                end else if (target == 8'd1 && command == 8'd5 && byte_count == 4'd3) begin
                    rx_data <= {5'd0, sent_leds}; rx_kind <= 4'd12; rx_toggle <= !rx_toggle;
                end
            end
        end
    end

    // The reply byte for the byte about to start, from what the message has
    // said so far (target and command arrive in bytes 0 and 1).
    reg [7:0] reply;
    always @* begin
        reply = 8'h00;
        if (target == 8'd0 && command == 8'd0) begin
            case (byte_count)
                4'd3: reply = READY != 0 ? 8'h5c : 8'h7c;   // see "STATUS" above
                4'd4: reply = 8'h42;
                default: reply = 8'h00;     // core ID 0, cold boot flag 0
            endcase
        end else if (target == 8'd0 && command == 8'd5 && byte_count == 4'd3)
            reply = {6'd0, pending_shadow, 1'b0};           // IRQ_CTRL: HID pending
        else if (target == 8'd1 && command == 8'd5 && byte_count == 4'd3)
            reply = {1'b1, 4'd0, leds_shadow};              // GET_LEDS
    end

    reg [6:0] shift_out = 7'd0;
    reg       miso_bit = 1'b0;
    always @(posedge spi_sclk or posedge spi_cs_n) begin
        if (spi_cs_n) begin
            miso_bit <= 1'b0;
        end else if (bit_count == 3'd0) begin
            miso_bit <= reply[7];
            shift_out <= reply[6:0];
            if (target == 8'd1 && command == 8'd5 && byte_count == 4'd3)
                sent_leds <= leds_shadow;
        end else begin
            miso_bit <= shift_out[6];
            shift_out <= {shift_out[5:0], 1'b0};
        end
    end
    assign spi_miso = miso_bit;

    // ------------------------------------------------------ machine domain
    reg [2:0] toggle_sync = 3'b000;
    reg [7:0] modifiers = 8'd0;
    reg [6:0] held [0:5];                  // usages held down, 0 = empty slot
    integer   slot;
    reg       placed;
    initial for (slot = 0; slot < 6; slot = slot + 1) held[slot] = 7'd0;
    reg [7:0] joystick_number = 8'd0;
    reg [7:0] classic_0 = 8'd0, classic_1 = 8'd0;
    reg [3:0] extra_0 = 4'd0, extra_1 = 4'd0;
    // MODE = Select (extra 2), X = left shoulder (extra 0), Z = right
    // shoulder (extra 1), Y = top face (fire 4), START = Start (extra 3),
    // A = left face (fire 3), C = right face (fire 2), B = bottom face (fire 1)
    assign joystick_left = {extra_0[2], extra_0[0], extra_0[1], classic_0[7],
                            extra_0[3], classic_0[6], classic_0[5], classic_0[4],
                            classic_0[3], classic_0[2], classic_0[1], classic_0[0]};
    assign joystick_right = {extra_1[2], extra_1[0], extra_1[1], classic_1[7],
                             extra_1[3], classic_1[6], classic_1[5], classic_1[4],
                             classic_1[3], classic_1[2], classic_1[1], classic_1[0]};

    assign     message_byte = rx_data;
    wire       release_key = rx_data[7];
    wire [6:0] usage = rx_data[6:0];
    wire       is_modifier = usage[6:3] == 4'b1101;    // 0x68-0x6f

    // Keyboard lights. The SPI side reads leds_shadow and pending_shadow, which
    // change only while chip select has been high for two clocks: a reply
    // byte is read at least three bytes (1.2 us) after chip select falls, by
    // when they have long been still. leds_sent is what the last GET_LEDS
    // reply carried (taken in the SPI domain, so a change during the read
    // keeps the line low).
    reg  [2:0] cs_sync = 3'b111;
    reg  [2:0] leds = 3'd0;                // Num, Caps, Scroll Lock
    reg  [2:0] leds_sent = 3'd0;
    reg        armed = 1'b0;               // a GET_LEDS has been answered
    wire       pending = armed && leds != leds_sent;
    wire       rx_event = toggle_sync[2] != toggle_sync[1];
    assign     lights_irq_n = !pending;
    always @(posedge clock) begin
        cs_sync <= {cs_sync[1:0], spi_cs_n};
        if (cs_sync[2] && cs_sync[1]) begin
            leds_shadow <= leds;
            pending_shadow <= pending;
        end
    end

    always @(posedge clock) begin
        toggle_sync <= {toggle_sync[1:0], rx_toggle};
        keyboard_message <= 1'b0;
        // through resets: a ready Companion asks STATUS and arms the lights
        // only at its start, maybe while the machine is still held in reset
        if (rx_event && rx_kind == 4'd3)
            seen <= 1'b1;
        if (rx_event && rx_kind == 4'd12) begin
            armed <= 1'b1;
            leds_sent <= rx_data[2:0];
        end
        if (reset) begin
            modifiers <= 8'd0;
            for (slot = 0; slot < 6; slot = slot + 1) held[slot] <= 7'd0;
            leds <= 3'd0;
        end else if (rx_event) begin
            // rx_data and rx_kind have been still since the toggle moved
            case (rx_kind)
                4'd4: joystick_number <= rx_data;
                4'd5: if (joystick_number == 8'd0) classic_0 <= rx_data;
                      else if (joystick_number == 8'd1) classic_1 <= rx_data;
                4'd6: if (joystick_number == 8'd0) extra_0 <= rx_data[3:0];
                      else if (joystick_number == 8'd1) extra_1 <= rx_data[3:0];
                4'd8: mouse_buttons <= rx_data[2:0];
                4'd9: mouse_x <= mouse_x + rx_data;
                4'd10: mouse_y <= mouse_y - rx_data;
                4'd11: mouse_wheel <= mouse_wheel + rx_data[3:0];
                default: ;
            endcase
            if (rx_kind == 4'd1) begin
                keyboard_message <= 1'b1;
                if (!release_key) begin
                    if (usage == 7'h53) leds[0] <= !leds[0];   // Num Lock
                    if (usage == 7'h39) leds[1] <= !leds[1];   // Caps Lock
                    if (usage == 7'h47) leds[2] <= !leds[2];   // Scroll Lock
                end
                if (is_modifier)
                    modifiers[usage[2:0]] <= !release_key;
                else if (usage != 7'd0) begin
                    // a release clears every slot with this usage; a press
                    // takes the first free slot unless already held
                    placed = 1'b0;
                    for (slot = 0; slot < 6; slot = slot + 1) begin
                        if (held[slot] == usage) begin
                            if (release_key) held[slot] <= 7'd0;
                            placed = 1'b1;
                        end
                    end
                    if (!release_key && !placed) begin
                        for (slot = 0; slot < 6; slot = slot + 1) begin
                            if (!placed && held[slot] == 7'd0) begin
                                held[slot] <= usage;
                                placed = 1'b1;
                            end
                        end
                    end
                end
            end
        end
    end

    generate
    if (KEY_MATRIX != 0) begin : key_matrix
        // One decoder visits the six held usages in turn and the result is
        // published every six clocks (0.2 us at 28 MHz), instead of six copies
        // of the decoder side by side (about 200 LUTs on the Nano 20K). Each
        // published snapshot is the OR of all six slots as they stood during its
        // pass, so several keys that make the same Spectrum key (or CAPS/SYMBOL
        // SHIFT) still hold it while any one of them is down.
        reg  [2:0]  scan_slot = 3'd0;
        reg  [39:0] scan_keys = 40'd0;
        reg  [10:1] scan_functions = 10'd0;
        reg  [39:0] keys_q = 40'd0;
        reg  [10:1] functions_q = 10'd0;
        wire [39:0] slot_keys;
        wire [10:1] slot_functions;
        nexttang_usb_keyboard_matrix decode (
            .device_type(2'd1), .modifiers(modifiers),
            .key1({1'b0, held[scan_slot]}), .key2(8'd0), .key3(8'd0),
            .key4(8'd0), .key5(8'd0), .key6(8'd0),
            .keys(slot_keys), .function_keys(slot_functions));
        always @(posedge clock) begin
            if (scan_slot == 3'd5) begin
                keys_q <= scan_keys | slot_keys;
                functions_q <= scan_functions | slot_functions;
                scan_keys <= 40'd0;
                scan_functions <= 10'd0;
                scan_slot <= 3'd0;
            end else begin
                scan_keys <= scan_keys | slot_keys;
                scan_functions <= scan_functions | slot_functions;
                scan_slot <= scan_slot + 3'd1;
            end
        end
        assign keys = keys_q;
        assign function_keys = functions_q;
    end else begin : events_only
        // F1-F10 (usages 0x3A-0x43) held while their key is down
        reg [10:1] functions_q = 10'd0;
        always @(posedge clock) begin
            if (reset)
                functions_q <= 10'd0;
            else if (keyboard_message && usage >= 7'h3A && usage <= 7'h43)
                functions_q[usage - 7'h39] <= !release_key;
        end
        assign keys = 40'd0;
        assign function_keys = functions_q;
    end
    endgenerate
endmodule

`default_nettype wire
