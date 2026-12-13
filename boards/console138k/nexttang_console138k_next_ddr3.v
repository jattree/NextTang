// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 NextTang contributors
//
// The Next on the shared machine (rtl/platform/nexttang_next_machine.v), with
// its whole 2 MB main memory in DDR3, the SD socket on the core's SPI and the
// USB-A sockets as keyboard and joystick. No Spec256: that image is
// nexttang_console138k_zxnext_ddr3.v.

`define NEXTTANG_ZXNEXT_TOP nexttang_console138k_next_ddr3
`define NEXTTANG_ZXNEXT_DDR3
`define NEXTTANG_ZXNEXT_IO
`include "nexttang_console138k_next.v"
`undef NEXTTANG_ZXNEXT_IO
`undef NEXTTANG_ZXNEXT_DDR3
`undef NEXTTANG_ZXNEXT_TOP
