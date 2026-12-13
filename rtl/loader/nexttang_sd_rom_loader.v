// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 NextTang contributors

`default_nettype none

// Loads the machine ROM images from the card before the loader catalog runs,
// so a published bitstream carries no Sinclair code.  It walks
// /machines/nexttang/roms, then streams each named 16 KiB image into the
// writable ROM block RAM.  `done` rises only when every image has landed; the
// board keeps the CPU in reset and the catalog idle until then.
//
// Names are matched case-insensitively against the FAT32 long or short name.
// A missing folder, a missing file or a file that is not exactly ROM_SIZE bytes
// raises `error` with a code the loader overlay can show.
module nexttang_sd_rom_loader #(
    // System/Next uses /machines/next and a combined 32 KiB 128.rom.
    parameter SYSTEM_NEXT = 0,
    parameter integer ROM_COUNT = 1   // 1: 48.rom; 2: 128-0.rom then 128-1.rom
) (
    input  wire        clock,
    input  wire        reset,
    input  wire        storage_ready,
    input  wire        storage_done,
    input  wire        storage_error,
    output reg         directory_start,
    output reg  [31:0] directory_cluster,
    input  wire        entry_valid,
    input  wire [7:0]  entry_attributes,
    input  wire [31:0] entry_cluster,
    input  wire [31:0] entry_size,
    input  wire [7:0]  entry_name_length,
    output reg  [7:0]  entry_name_index,
    input  wire [7:0]  entry_name_data,
    output reg         file_start,
    output reg  [31:0] file_cluster,
    output reg  [31:0] file_size,
    input  wire [7:0]  storage_file_byte,
    input  wire [31:0] storage_file_offset,
    input  wire        storage_file_valid,
    output reg         rom_write_enable,
    output reg         rom_write_index,
    output reg  [13:0] rom_write_address,
    output reg  [7:0]  rom_write_data,
    output reg         active,
    output reg         done,
    output reg         error,
    output reg  [1:0]  error_code   // 1 folder missing, 2 file missing, 3 wrong size
);
    localparam [15:0] ROM_SIZE = SYSTEM_NEXT && ROM_COUNT == 2 ? 16'd32768 : 16'd16384;
    localparam integer FOLDER_LEVELS = 3;
    localparam [2:0] WAIT=0, START=1, SCAN=2, CAPTURE=3, STREAM=4,
                     FINISHED=5, FAILED=6;
    reg [2:0] state = WAIT;
    reg [2:0] level = 0;             // 0..2 folders, 3.. ROM files
    // File size is directory metadata. Count actual bytes and require
    // monotonic offsets before letting the catalog see a usable ROM.
    reg [15:0] received = 0;
    wire stream_fault = state == STREAM && (
        (storage_file_valid && (received == ROM_SIZE ||
                                storage_file_offset != {16'd0, received})) ||
        (storage_done && received != (storage_file_valid ? ROM_SIZE - 1'b1 : ROM_SIZE)));
    reg [31:0] current_cluster = 0;  // folder being scanned
    reg [31:0] candidate_cluster = 0, candidate_size = 0;
    reg [31:0] found_cluster = 0, found_size = 0;
    reg [7:0] candidate_length = 0, capture_index = 0;
    reg candidate_match = 0, found = 0, scan_finished = 0;

    function [7:0] lower;
        input [7:0] character;
        begin lower = character >= "A" && character <= "Z" ?
            character + 8'd32 : character; end
    endfunction
    function [7:0] expected_length;
        input [2:0] at_level;
        begin
            case (at_level)
                0: expected_length = 8;                        // machines
                1: expected_length = SYSTEM_NEXT ? 4 : 8;                        // nexttang
                2: expected_length = 4;                        // roms
                default: expected_length = ROM_COUNT == 1 ? 6 : (SYSTEM_NEXT ? 7 : 9);
            endcase
        end
    endfunction
    function [7:0] expected;
        input [2:0] at_level;
        input [7:0] offset;
        begin
            case (at_level)
                0: case (offset) 0:expected="m";1:expected="a";2:expected="c";
                    3:expected="h";4:expected="i";5:expected="n";6:expected="e";
                    7:expected="s";default:expected=0; endcase
                1: case (offset) 0:expected="n";1:expected="e";2:expected="x";
                    3:expected="t";4:expected="t";5:expected="a";6:expected="n";
                    7:expected="g";default:expected=0; endcase
                2: case (offset) 0:expected="r";1:expected="o";2:expected="m";
                    3:expected="s";default:expected=0; endcase
                3: if (ROM_COUNT == 1)
                       case (offset) 0:expected="4";1:expected="8";2:expected=".";
                        3:expected="r";4:expected="o";5:expected="m";default:expected=0; endcase
                   else if (SYSTEM_NEXT)
                       case (offset) 0:expected="1";1:expected="2";2:expected="8";
                        3:expected=".";4:expected="r";5:expected="o";6:expected="m";
                        default:expected=0; endcase
                   else
                       case (offset) 0:expected="1";1:expected="2";2:expected="8";
                        3:expected="-";4:expected="0";5:expected=".";6:expected="r";
                        7:expected="o";8:expected="m";default:expected=0; endcase
                default: case (offset) 0:expected="1";1:expected="2";2:expected="8";
                        3:expected="-";4:expected="1";5:expected=".";6:expected="r";
                        7:expected="o";8:expected="m";default:expected=0; endcase
            endcase
        end
    endfunction
    wire folder_level = level < FOLDER_LEVELS;
    wire entry_kind_ok = folder_level ? (entry_attributes & 8'h10) != 0
                                      : (entry_attributes & 8'h18) == 0;
    wire last_rom = SYSTEM_NEXT || ROM_COUNT == 1 || level == 3'd4;

    always @(posedge clock) begin
        if (reset) begin
            state <= WAIT; received <= 0; level <= 0; current_cluster <= 0;
            directory_start <= 0; directory_cluster <= 0; entry_name_index <= 0;
            file_start <= 0; file_cluster <= 0; file_size <= 0;
            rom_write_enable <= 0; rom_write_index <= 0; rom_write_address <= 0;
            rom_write_data <= 0; active <= 1; done <= 0; error <= 0; error_code <= 0;
            candidate_cluster <= 0; candidate_size <= 0; found_cluster <= 0;
            found_size <= 0; candidate_length <= 0; capture_index <= 0;
            candidate_match <= 0; found <= 0; scan_finished <= 0;
        end else begin
            directory_start <= 0; file_start <= 0; rom_write_enable <= 0;
            if ((storage_error || stream_fault) && state != FINISHED && state != FAILED) begin
                error <= 1; active <= 0; state <= FAILED;
            end else case (state)
                WAIT: if (storage_ready) begin level <= 0; state <= START; end
                START: begin
                    directory_cluster <= level == 0 ? 32'd0 : current_cluster;
                    directory_start <= 1; found <= 0; scan_finished <= 0;
                    state <= SCAN;
                end
                SCAN: begin
                    if (storage_done || scan_finished) begin
                        if (!found) begin
                            error <= 1; active <= 0;
                            error_code <= folder_level ? 2'd1 : 2'd2;
                            state <= FAILED;
                        end else if (folder_level) begin
                            current_cluster <= found_cluster;
                            // Level 2 is the private roms subdirectory.
                            level <= SYSTEM_NEXT && level == 1 ? 3'd3 : level + 1'b1;
                            state <= START;
                        end else if (found_size != {16'b0, ROM_SIZE}) begin
                            error <= 1; active <= 0; error_code <= 2'd3;
                            state <= FAILED;
                        end else begin
                            file_cluster <= found_cluster; file_size <= {16'b0, ROM_SIZE};
                            received <= 0; file_start <= 1; state <= STREAM;
                        end
                    end else if (entry_valid && !found && entry_kind_ok &&
                                 entry_name_length == expected_length(level)) begin
                        candidate_cluster <= entry_cluster; candidate_size <= entry_size;
                        candidate_length <= entry_name_length;
                        capture_index <= 0; entry_name_index <= 0;
                        candidate_match <= 1; state <= CAPTURE;
                    end
                end
                CAPTURE: begin
                    if (storage_done) scan_finished <= 1;
                    if (lower(entry_name_data) != expected(level, capture_index))
                        candidate_match <= 0;
                    if (capture_index + 1 >= candidate_length) begin
                        if (candidate_match &&
                            lower(entry_name_data) == expected(level, capture_index)) begin
                            found <= 1; found_cluster <= candidate_cluster;
                            found_size <= candidate_size;
                        end
                        state <= SCAN;
                    end else begin
                        capture_index <= capture_index + 1'b1;
                        entry_name_index <= capture_index + 1'b1;
                    end
                end
                STREAM: begin
                    if (storage_file_valid) begin
                        received <= received + 1'b1;
                        rom_write_enable <= 1;
                        rom_write_index <= SYSTEM_NEXT ? storage_file_offset[14] : level == 3'd4;
                        rom_write_address <= storage_file_offset[13:0];
                        rom_write_data <= storage_file_byte;
                    end
                    if (storage_done) begin
                        if (last_rom) begin done <= 1; active <= 0; state <= FINISHED; end
                        else begin level <= level + 1'b1; state <= START; end
                    end
                end
                FINISHED: begin done <= 1; active <= 0; end
                default: begin error <= 1; active <= 0; state <= FAILED; end
            endcase
        end
    end
endmodule

`default_nettype wire
