# Debugging the Next core

The Next core carries the official ZX Spectrum Next Pi debug interface (core
3.02.04 on, `pi_debug_control`): pause, resume and single-step the CPU, read
and write its registers, main memory, banks 5 and 7 and the NextREGs. NextTang
reaches it over the Console's debug UART and adds hardware breakpoints. The
game's memory is never patched and the debugger costs it no cycles while it
runs.

What is verified, and how, is recorded in the wiki
(`raw/debugger-official-interface-2026-11-02.md`).

## Connection

The debug UART is on the Console's PMOD0 socket (J6, between the MODE button and
the GBA header), 115200 baud, 3.3 V: the core transmits on pin 8 (FPGA pin E18,
the status-line port) and receives on pin 9 (G21); pin 3 is ground. Connect a
USB-UART adapter's RXD to pin 8, its TXD to pin 9 and its ground to pin 3, and
leave the socket's 3.3 V pins (1 and 2) unconnected. Only one program may hold the port: close
a terminal watching the status lines first.

## Command line

```bash
host/debug/bin/nexttang-debug status
host/debug/bin/nexttang-debug pause          # stops at an instruction boundary, shows registers
host/debug/bin/nexttang-debug step 3
host/debug/bin/nexttang-debug peek 5C00 40   # Z80 address through the MMU
host/debug/bin/nexttang-debug poke 5800 16 16 16
host/debug/bin/nexttang-debug nextreg 07
host/debug/bin/nexttang-debug resume
```

Numbers are hexadecimal; `--port` names another serial device. Banks 5 and 7
live only in the core's block RAM, and the official interface reaches them
only while the CPU is paused, so pause before reading or writing the screen.

## From a Raspberry Pi wired to the slave (Nano 20K with a Pi Zero)

Boards that put the official Pi debug slave on a Pi's GPIO 8 to 11 (the Nano
20K: header pins 25 CE0, 26 MISO, 27 MOSI, 28 SCLK; machine parameter
`PI_SPI_PINS`) need no UART: run the same tool on the Pi with its spidev
device. SPI must be enabled on the Pi (`dtparam=spi=on`).

```bash
host/debug/bin/nexttang-debug --spi /dev/spidev0.0 status
host/debug/bin/nexttang-debug --spi /dev/spidev0.0 pause
```

Mode 0, one transfer per command, 2 MHz by default (`--spi-speed`); the
slave samples SCLK through synchronisers on the 28 MHz machine clock.
Hardware-verified on a Nano 20K with a Pi Zero W (2026-11-14): status,
NextREGs, pause, registers, memory and resume work. 0.5 to 3 MHz read clean
(300 NextREG reads and 5 x 4 KB peeks each); 4 MHz and above return wrong data.
At 2 MHz a NextREG read takes 0.3 ms and memory reads about 160 KB/s inside one
process; each CLI call adds about 1.5 s of Python start-up on a Zero W.

Wiring (Pi physical pin -> Nano 20K FPGA pin): 19 MOSI -> 27, 21 MISO -> 26,
23 SCLK -> 28, 24 CE0 -> 25, and a ground (the Nano's left header from the
USB-C end runs 27, 28, 25, 26, 29, 30). Build with `--pi-pins 1`. All ten
wires, with the serial port and the sound, are drawn in
[the install guide](nano20k-install.md#adding-a-pi-zero-w).

## DeZog in VS Code

Start the bridge, which serves DZRP on port 11000 as CSpect and JNext do:

```bash
PYTHONPATH=host/debug python3 -m nexttang_debug.dzrp
```

DeZog 3.7 (Marketplace) in `launch.json`:

```json
"remoteType": "cspect",
"cspect": { "hostname": "localhost", "port": 11000 }
```

DeZog 3.8 or later:

```json
"remoteType": "dzrp",
"dzrp": { "port": 11000 }
```

Connecting pauses the machine; stopping the session (or a dropped connection)
clears the breakpoints and lets it run.

## Breakpoints

Ten hardware comparators: eight for DeZog's breakpoints and two for its
step-over and step-out. A breakpoint stops the CPU before the instruction at
its address runs, including when a jump, call, return or interrupt lands
there. A breakpoint DeZog gives a bank fires only while that 8K page is mapped
at the address. Conditions and log points are evaluated by DeZog. Watchpoints
and state save/restore are not available on hardware yet.

A board built with fewer comparators must say so: `--breakpoint-slots 2` for the
Nano 20K images. With fewer than four, none are kept back for stepping: DeZog's
breakpoints and its temporary ones share what is free, and a step with none free
is done as one hardware single step (so a step over a CALL goes into it). Without
the option the bridge writes its temporary breakpoints to comparators 8 and 9,
which such a board does not have, and a step never stops (found 2026-11-17 with
OverSpec's probe, review-tools/dzrp_probe.py --place-loop).

Through a Raspberry Pi instead of the serial cable: with Project Slipstream's
relay running on the Pi (`python3 -m slipstream.linkd --spi /dev/spidev0.0
--share`), start the bridge with `--port tcp:PI:4700 --breakpoint-slots 0`. The
Pi's SPI reaches the debug slave but not the comparators, so breakpoints are not
offered and every step is a hardware single step; everything else is the same
(the probe passes that way too, 2026-11-17).

## Limits

- Pausing stops the CPU only. Video, sound, timers and the copper carry on,
  and an interrupt due during a pause is missed.
- ROM (MMU page FF) reads as FF through the debugger; the interface has no ROM
  access.
- UART speed bounds bulk transfers (about 7 KB/s for reads).
- The host can be handed a reply more than once. On the bench's USB serial
  adapter (sold as an FT232R; Console 138K, Linux 7.3, 2026-12-12), opening
  the port left the host being handed the last packet again and again: the
  end of a stale status line, then the first reply, about 330,000 bytes a
  second on a line that carries 11,520, until the next reply arrived. A bare
  `open()` is enough to start it (20 of 20 sessions); with the port kept open
  it did not happen (0 of 40). How often it happens changes from run to run:
  59 of 60 new sessions in one, 27 of 60 in another. The library used to take
  the first header it found, so when a repeated packet held part of a reply
  it returned other bytes as the data: NextREG 00, which is 0A, read as 01,
  04, 30 or 35. That was 3 of 300 new sessions at the NextZXOS menu and 6 of
  48 first reads after a restart from flash.

  The library now checks the line once for each serial port it opens, before
  the first command: it sends runs of the debug slave's no-operation command,
  each a different length, until one reply arrives alone, with nothing in
  front of it and nothing for 40 ms after it. On the same bench that took one
  to four probes and 41 to 44 ms. The first command's reply then arrived
  alone in 60 of 60 new sessions, and no read was wrong in 160 new sessions
  or in 24 first reads after a restart. If no reply arrives alone in eight
  tries it raises an error. A `tcp:` link is not checked: the relay reaches
  the board over SPI and opens no serial port.

  Whether the adapter or the driver is at fault is not proven. The kernel
  reported `Unable to read latency timer: -32` for this adapter, and it hands
  bytes over as they arrive, not every 16 ms; both point at the adapter not
  being FTDI's own chip. Another adapter has not been tried.

## DZRP interoperability

The table records the out-of-band debugger checks for
[issue 3](https://github.com/jattree/NextTang/issues/3).
JNext 1.3.5 ran headless on 2026-12-13 with its built-in TCP debugger, once
with `--machine 48k` and once with the default Next machine. Both used a
read-only SD image. The Console result is from 2026-11-02, debugger-8 over
UART at 115200 with the host bridge. No guest stub was running in these tests.

| Check | JNext 48K | JNext Next | Console 138K |
| --- | --- | --- | --- |
| C1 INIT | Pass | Pass | Pass |
| C2 malformed length | Pass | Pass | Pass |
| C3 preamble | Pass | Pass | Pass |
| C4 LOOPBACK | Pass | Pass | Pass |
| C5 LOOPBACK size boundaries | Pass | Pass | Pass |
| C6 sequence numbers | Pass | Pass | Pass |
| C7 GET_REGISTERS | Pass | Pass | Pass |
| C8 WRITE_MEM and READ_MEM | Pass | Pass | Pass |
| C9 INIT payload length | Pass | Pass | Pass |
| C10 CONTINUE to breakpoint | Pass | Pass | Pass |
| C11 register state across resume | Pass | Pass | Pass |
| C12 PAUSE while stopped | Pass | Pass | Pass |
| C13 GET_SPRITES | Pass | Pass | Fail, 0 of 20 bytes |
| C14 GET_SPRITE_PATTERNS | Pass | Pass | Fail, 0 of 1024 bytes |
| C15 CLOSE then INIT | Pass | Pass | Pass |
| C16 WRITE_BANK round trip | Pass | Pass | Pass |
| C17 16 KiB WRITE_MEM | Pass | Pass | Pass |
| C24 ADD_BREAKPOINT | Pass | Pass | Pass |
| C25 REMOVE_BREAKPOINT | Pass | Pass | Pass |

Use the [JNext 1.3.5 client](https://github.com/jorgegv/jnext/blob/v1.3.5/test/dzrp/conformance.py)
and [command selection](https://github.com/jorgegv/jnext/blob/v1.3.5/test/00regression/scripts/dzrp-conformance-func.sh)
on a disposable session. The client writes memory and resumes execution.
The Console run kept C13 and C14 but omitted the two sprite commands from
`--require`. The interface has no sprite readback. The JNext checks verified
response sizes and framing, including all-zero sprite data. Guest-side
`dezogif_ng` and real Next hardware still need their own results.
