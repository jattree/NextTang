// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 NextTang contributors

// Development profile for testing the shared machine's replay and rewind ring.
`define NEXTTANG_ZXNEXT_TOP nexttang_console138k_rewind_ddr3
`define NEXTTANG_ZXNEXT_DDR3
`define NEXTTANG_ZXNEXT_IO
`define NEXTTANG_REWIND
`include "nexttang_console138k_next.v"
`undef NEXTTANG_REWIND
`undef NEXTTANG_ZXNEXT_IO
`undef NEXTTANG_ZXNEXT_DDR3
`undef NEXTTANG_ZXNEXT_TOP
