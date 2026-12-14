// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 NextTang contributors

`default_nettype none
// Standalone 48K/128K prototype. The CPU and loader share one bus master:
// hold each cycle (including write data) until a rising edge with wait_n,
// then leave a gap of at least one machine clock. All RAM writes must pass
// here, including screen initialisation. Port C must not modify live RAM.
// As on a real machine, screen RAM is undefined until written.
module nexttang_classic_sdr_port #(
    parameter BANKED = 1'b1
) (
    input wire clock,
    input wire reset,
    input wire [15:0] address,
    input wire [7:0] write_data,
    input wire memory_cycle,  // excludes refresh and interrupt acknowledge
    input wire write,
    input wire io_write,      // one pulse per I/O write
    output wire wait_n,
    output wire rom,
    output wire rom_select,
    output wire screen_bank,
    // Port A on nexttang_sdr_sdram_service. Its a_read_data goes directly
    // to the RAM leg of the CPU's read mux.
    output wire a_request,
    output wire a_cycle,
    output wire a_read_n,
    output wire [20:0] a_address,
    output wire [7:0] a_write_data,
    input wire a_wait,
    // Only the first 6912 locations per screen are displayed by the ULA.
    input wire video_clock,
    input wire [12:0] video_address,
    output wire [7:0] video_data
);
    wire [2:0] bank;
    nexttang_spectrum_paging paging (
        .clock(clock), .reset(reset), .io_write(BANKED && io_write),
        .io_address(address), .io_data(write_data), .cpu_address(address),
        .cpu_is_rom(rom), .cpu_bank(bank), .rom_select(rom_select),
        .screen_bank(screen_bank), .paging_locked()
    );

    reg issued = 0;
    always @(posedge clock)
        issued <= a_cycle;
    assign a_cycle = !reset && memory_cycle && !rom;
    assign a_request = a_cycle && !issued;
    assign a_address = {4'd0, bank, address[13:0]};
    assign a_read_n = write;
    assign a_write_data = write_data;
    assign wait_n = !a_cycle || !a_wait;

    // Replicate only the screen window. Index by physical bank, so writes
    // through a paged alias and through 4000h always update the same page.
    localparam integer BITS = BANKED ? 14 : 13;
    wire [13:0] source = {bank[1], address[12:0]};
    wire [13:0] display = {screen_bank, video_address};
    wire screen_write = a_cycle && write && wait_n && !address[13] &&
                        (bank == 3'd5 || (BANKED && bank == 3'd7));
    nexttang_block_ram #(.ADDRESS_BITS(BITS)) screen (
        .clock(clock), .write_enable(screen_write),
        .write_address(source[BITS-1:0]), .write_data(write_data), .read_data(),
        .port_b_clock(video_clock), .port_b_address(display[BITS-1:0]),
        .port_b_data(video_data)
    );
endmodule
`default_nettype wire
