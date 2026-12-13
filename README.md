<p align="center">
  <img src="./assets/readme/hero.png" width="100%" alt="NextTang: ZX Spectrum Next on Sipeed Tang FPGA">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL v3" src="https://img.shields.io/github/license/jattree/NextTang?style=flat-square&amp;color=0ea5e9"></a>
  <a href="https://github.com/jattree/NextTang/actions/workflows/quality.yml"><img alt="Quality checks" src="https://img.shields.io/github/actions/workflow/status/jattree/NextTang/quality.yml?branch=main&amp;style=flat-square&amp;label=quality"></a>
  <a href="#current-status"><img alt="Status: Next core, Spec256 and debugger on hardware" src="https://img.shields.io/badge/status-Next_core_%7C_Spec256_%7C_debugger_on_hardware-f97316?style=flat-square"></a>
  <a href="#hardware-targets"><img alt="Targets: Console 138K with Pi 5, Console 60K, Tang Nano 20K" src="https://img.shields.io/badge/targets-Console_138K_%2B_Pi_5_%7C_60K_%7C_Nano_20K-334155?style=flat-square"></a>
  <a href="https://t.me/NextTang"><img alt="Telegram: NextTang" src="https://img.shields.io/badge/Telegram-NextTang-26A5E4?style=flat-square&amp;logo=telegram&amp;logoColor=white"></a>
  <a href="https://www.youtube.com/@JonOverDoesIt"><img alt="YouTube: JonOverDoesIt" src="https://img.shields.io/badge/YouTube-JonOverDoesIt-FF0000?style=flat-square&amp;logo=youtube&amp;logoColor=white"></a>
  <a href="https://github.com/jattree/NextTang/issues"><img alt="Open issues" src="https://img.shields.io/github/issues/jattree/NextTang?style=flat-square"></a>
  <a href="https://ko-fi.com/jonoverdoesit"><img src="https://img.shields.io/badge/Support%20JonOverDoesIt-Ko--fi-FF5E5B?logo=kofi&logoColor=white" alt="Support JonOverDoesIt on Ko-fi"></a>
</p>

<p align="center">
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="#hardware-targets">Hardware targets</a> ·
  <a href="docs/provenance.md">Provenance</a> ·
  <a href="docs/toolchain.md">Toolchain</a> ·
  <a href="https://t.me/NextTang">Telegram</a> ·
  <a href="https://www.youtube.com/@JonOverDoesIt">YouTube</a> ·
  <a href="#contributing">Contributing</a> ·
  <a href="#references">References</a>
</p>

## Current status

> [!IMPORTANT]
> The Tang Console 138K and the Tang Nano 20K both run the ZX Spectrum Next
> core, official core 3.02.05, and both boot NextZXOS from the SD card. There
> is a [test core for the Nano 20K](#try-it-on-a-tang-nano-20k). On the 138K
> the official Pi debug interface works with NextTang's host debugger and
> hardware breakpoints. Next games, classic 48K and 128K games and Spec256
> games in 256 colours were verified on the 138K on official core 3.02.03.
> This tree carries Spec256 on 3.02.05 with the debugger: its Next side has
> run on the board, and Spec256 has not been rerun on it. It is not yet a
> complete Next.

Evidence levels are kept apart throughout: **planned** means nothing is built
yet; **simulation** means a testbench passes; **build** means the exact image
places and routes with timing met; **hardware** means it was seen working on a
board, within the stated limits.

| Feature | Board | Level | Notes |
| --- | --- | --- | --- |
| Next core, official 3.02.03 | Console 138K | Hardware | NextZXOS 2.09 boots from the card (10 of 10 repeat boots); 28, 14, 7 and 3.5 MHz; Next games at full speed; 48K and 128K games from tape files; 50 or 60 Hz HDMI; USB keyboard and joystick |
| Next core, official 3.02.05 | Console 138K | Hardware | Image of 2026-12-11 (`main` with the Tang Nano 20K work merged, profile `diagnostic-ddr3`): NextZXOS v2.10 from the SD card; 19 of 19 on the board's feature pass (boot, LoRes, Layer 2, tilemap, NextBASIC, sprite, ULA+, ULANext, line interrupt, zxnDMA, CTC, Kempston joystick, beeper, three AY chips, DAC, Multiface NMI menu) in the second of two runs on 2026-12-12, the first failing one check on the fault named next; a USB keyboard types in NextBASIC; written to the board's flash and restarted from it. The host now [checks for repeated serial replies](docs/debugger.md#limits) before the first command on a newly opened port. With the debugger off the merged core matches 3.02.03 cycle for cycle over 2,000,000 cycles in simulation. Broad game testing was done on 3.02.03 |
| Spec256 inside the Next core | Console 138K | Hardware (on 3.02.03) | One `.256` per game, started from the NextZXOS browser by the `.SPEC256` dot command. In a recorded survey all 38 conversions tried loaded, showed colour and reached gameplay; that is a gameplay survey, not full-game compatibility |
| Pi debug interface and host debugger | Console 138K | Hardware | Over the debug UART: pause, registers, memory, single steps and breakpoints on jump, call, return and relative-jump targets, optionally page-qualified; 17 of 19 checks in dezogif_ng's DZRP conformance subset (the two sprite commands are not reachable). DeZog itself in VS Code not yet tried |
| Combined 3.02.05 + Spec256 + debugger | Console 138K | Hardware for the Next side; build for Spec256 | This tree; the image in the 3.02.05 row above is built from it. The debugger's pause, registers, memory, single step and NextREG access were used on that image on the board. Spec256 games have not been rerun on this combination |
| Pi 5 over PCIe | Console 138K + Pi 5 | Hardware (test design) | 5 GT/s x1 link up at boot with no steps on the Pi, including from flash (a cold start of both boards linked once with the same fix); the Pi reads and writes FPGA memory, and the Tang writes into the Pi's RAM at 475 MB/s with every byte checked. A Gen3 build links at 8 GT/s and writes at 935 MB/s with the Pi at its unofficial Gen3 setting; 5 GT/s stays the default. The Next core over PCIe is not built yet. See [boards/console138k/pcie-pi5](boards/console138k/pcie-pi5/) |
| Next core | Tang Nano 20K (v3923) + Pi Zero W | Hardware | Official core 3.02.05 with HDMI picture and sound, NextZXOS from the SD card (System/Next 26.11, NextZXOS v2.10, firmware 1.45), and a USB keyboard, mouse and SNES-style pad through a USB hub and the onboard BL616 ([how to connect them](docs/nano20k-bl616-firmware.md#connecting-a-keyboard-mouse-and-pad)). Image of 2026-12-11 (commit `785eb13`): 20 of 20 on the feature pass (boot, sprites, tilemap, LoRes, Layer 2, ULA+, DMA, CTC, joystick, mouse, beeper, three AY chips, DAC, Multiface). The Pi Zero W's I2S audio comes out of the HDMI on the matching channels (checked on an image of the same day, commit `8bc2187`). Verified on November's images and still built in: the Pi as the debug interface over SPI (clean up to 3 MHz), the Pi as a Next accelerator over UART 1 with the official AlpineNext image (`.p3`, `.ximg`, `nextspi`), and RZX recording with rewind checkpoints kept on the board. Main memory is the board's SDRAM: code there ran at full speed up to 7 MHz, 94 to 98% at 14 MHz and 72 to 84% at 28 MHz ([measurements](docs/nano20k-cpu-timing.md), November). A real-time clock interface is built in but not verified. The image uses 97% of the GW2AR-18's logic blocks |
| Next core on the shared machine | Console 138K | Hardware | Profile `shared-ddr3`: the Console 138K built on [`rtl/platform/nexttang_next_machine.v`](rtl/platform/nexttang_next_machine.v), the board-independent machine the Tang Nano 20K uses, with official core 3.02.05 and the debugger and without Spec256. Image of 2026-12-12 (commit `e56e7f4`) on the one reference board: 20 of 20 on the feature pass (the list in the row above) loaded into SRAM and again started from flash; 8 of 8 restarts from flash reached NextZXOS (reconfigured over JTAG, not a power-off start); NextZXOS came back after a soft and a hard reset, each made with the debug UART's function-key command (F4, F1) and with the debugger; 50/60 Hz switched both ways (F3 the same way). A 30-minute memory soak at 28 MHz, started from flash, made 238 passes over 8K pages 32 to 221 with a zxnDMA copy in each: 0 errors. Keys, joystick and mouse were driven from the debug UART: on a USB keyboard one key press has been tried, and no USB pad and no game. In the reference board's flash since 2026-12-12. Use `diagnostic-ddr3` for Spec256 |
| Rewind checkpoints | Console 138K | Hardware (limited) | The separate [`rewind-ddr3` experiment](docs/replay-and-rewind.md#console-138k-checkpoint-experiment) restored six memory regions and the accumulator in two fixed memory maps. Full game replay remains open. |
| Next core | Console 60K | Planned | Board evaluation follows the 3.03.03 work. No NextTang build yet. |
| Official core 3.03.03 | Console 138K first | Planned | [Track the source upgrade](https://github.com/jattree/NextTang/issues/8). The current source base is 3.02.05. |

### Try it on a Tang Nano 20K

> [!WARNING]
> Keep the original MiSTeryShield 20K RPi Pico disconnected from Nano test 1.
> The Pico and FPGA both drive pins 54 and 56. This also applies at power-up
> if test 1 is in flash, even when you plan to load another image into SRAM.

The ready-made test core targets **v3923** only.
[Download test 1](https://github.com/jattree/NextTang/releases/tag/nano20k-test-1), then follow
[the install guide](docs/nano20k-install.md). To make the same file from source, see
[the build guide](docs/nano20k-build.md). To add a Pi Zero W, see
[the wiring](docs/nano20k-install.md#adding-a-pi-zero-w).

**v3921** has one contributor report of stable HDMI and boot. The exact
image and USB input path are unconfirmed. The [original Pico shield trial](https://github.com/jattree/NextTang/tree/3b85eee5758c87b10511c6931b2f6db62803efa7)
uses a separate build for the original MiSTeryShield 20K RPi Pico.
Both variants met internal timing. Simulations exercised input and the UART
bridge. Input and Wi-Fi still need testing on the shield. See the
[v3921 build options](docs/nano20k-build.md#v3921-pico-shield-trial).

### The Next core

The Next core is the official ZX Spectrum Next core, merged file by file onto
the MiSTer port it started from; three MiSTer pieces are kept (see
[provenance](docs/provenance.md)). It moves to each official release with
[`scripts/merge_official_core.py`](scripts/merge_official_core.py), a
three-way merge of every official file against the version last taken, so
NextTang's own changes inside official files stay small and are marked
`NextTang`. The current base is 3.02.05 (official branch `30205`).

On the Console 138K, the 2 MB main memory lives in DDR3 behind a 16 KiB CPU line cache, its CPU
runs on the 28 MHz machine clock with speed and contention enables, the HDMI
frame store is in DDR3, and Layer 2 is mirrored into block RAM for banks 8 to
31. The official System/Next boot loader, built from its GPL source, loads
`TBBLUE.FW` from the card. On 3.02.03, Sanxion ran at 7 MHz and Trashman at
3.5 MHz from tape files, Castlevania: Spectral Interlude loaded as a 128K
game to its title and menu with music, and Gods – Fogjaw Edition played at
full speed with clean Layer 2. F1 (hard reset), F4 (soft reset), F8 (CPU
speed) and F3 (50/60 Hz, with the HDMI output following) work from the USB
keyboard. Not done yet: Layer 2 in banks 32 and above. The bring-up is shown
in [Episode 6](https://youtu.be/sYmfuHmmCgw) and the slower speeds in
[Episode 7](https://youtu.be/IYaPcpsD9Rs).

Bank 5's CPU-port write is registered, as proposed in
[RetroSilicon/NextNano issue #14](https://github.com/RetroSilicon/NextNano/issues/14)
for layout-dependent corruption on Gowin parts. NextTang has not seen that
fault; the change matches the core without it cycle for cycle in simulation,
and the 3.02.05 images verified on both boards carry it.

### Spec256 inside the Next core

Each game is one `.256` file in Alberto Conde's
[SPEC256_MISTER](https://github.com/albconde/SPEC256_MISTER) format, read
unmodified, picked in the NextZXOS browser and loaded by the `.SPEC256` dot
command ([`firmware/spec256dot/`](firmware/spec256dot/)). The game runs on the
Next's own Z80 while eight more Z80s follow its control flow, one 28 MHz
clock tick behind, each with its own bit of colour data. For 48K games the
384 KiB of colour planes reuse the Layer 2 memory widened for the Next core;
128K games get extra colour banks in DDR3, and painted backgrounds live in
DDR3 too, chosen once a frame by each game's own rules. An optional per-game
setting (OPT1 byte 8, bit 0) makes FLASH cells blink, as some menus need; it
is hardware-verified, and files without it behave as before.

`.256` files that use [ZX-Poly](https://github.com/raydac/zxpoly)'s video
modes 4, 6 and 7 are supported too.

[`tools/spec256/patch256.py`](tools/spec256/) applies English text patches
to the user's own copy of a Spanish conversion; the patches change only
text.

### Debugging

The core carries the official Pi debug interface (`pi_debug_control`), the
one the Next team's Pi tools use. On the Console an FPGA SPI master plays the
Pi's part, so a host reaches it over the debug UART; NextTang adds ten
hardware PC breakpoints, optionally qualified by an 8K page. The host side,
[`host/debug/`](host/debug/), has a command line (`nexttang-debug`) and a DZRP
bridge for [DeZog](https://github.com/maziac/DeZog) that follows
[JNext](https://github.com/jorgegv/jnext)'s DZRP server. Four defects found in
the official single-step and register-write paths are fixed in NextTang's CPU
and reproduced in simulation. In this tree the Spec256 colour CPUs take the
debugger's pauses and breakpoint stops too, and stay in lockstep through them
in simulation; a register the debugger writes changes only the main CPU. See
[docs/debugger.md](docs/debugger.md).

### Raspberry Pi 5 over PCIe

The Console 138K with a Raspberry Pi 5 is NextTang's flagship pairing, with
the Pi as debug host over PCIe. On the bench the
Pi 5 links to the Console at 5 GT/s, x1, at boot, with no steps on the Pi:
the Tang replays its SerDes boot registers once the Pi's reference clock is a
steady 100 MHz, which clears the stuck state the Pi's 54 MHz boot clock left.
The Pi reads and writes FPGA memory, and the Tang writes into the Pi's RAM at
475 MB/s. A Gen3 build of the same design links at 8 GT/s and writes at
935 MB/s, with the Pi at a setting Raspberry Pi does not officially support
on the Pi 5, so 5 GT/s stays the default. Details and results are in
[boards/console138k/pcie-pi5](boards/console138k/pcie-pi5/). Not yet shown:
the Next core or the debugger over PCIe.

### Standalone platform profiles

The [Console 138K driver](boards/console138k/build_spectrum48.sh) builds
`48k-loader`, `128k-loader` and `spec256-loader` as separate FPGA images.
Each needs your own ROMs on the SD card. The [card guide](docs/sd-card-layout.md)
covers the default layout and the `--system-next-roms` option. These are
development builds. Standalone Nano 20K versions are planned.

In earlier Console tests, the 48K profile booted a user-supplied ROM through the T80 and the standard
upstream ULA with its upper 32 KiB in DDR3, and loaded TZX images through the
ROM's tape path. The 128K profile has booted the 128 menu and loaded
Spellbound from the SD card. The standalone Spec256 runtime played Jetpac,
Chuckie Egg and others in colour from private game packs. Three Weeks in
Paradise's turbo loader and the combined Spec256/SD/DDR3 standalone image
remain unverified.

| Area | Current evidence |
| --- | --- |
| JTAG and programming | Hardware-verified 6 MHz scan and volatile SRAM loading; Gowin `GW5AST-138`, IDCODE `0x1081b` |
| Clocks | The 50 MHz board input, in-range 1125 MHz video VCO, 75/375 MHz HDMI clocks and 28/14/7/3.5 MHz machine tree are in every hardware-running image |
| UART | Hardware-decoded through an external FT232RL; carries status lines, host commands and the debugger |
| HDMI | 720p output, 50 and 60 Hz, with game audio, hardware-verified. Tested on one monitor and one capture card, not every sink |
| DDR3 | Hardware-verified on the 30354 1 GB Hynix SOM: calibration, every usable address-line position and the final beat; it holds the Next's 2 MB main memory, the frame store and Spec256's 128K colour banks and backgrounds. Exhaustive every-cell testing remains open |
| SD | The Next core uses the card through NextZXOS. The standalone profiles' own read-only FAT32 loader has bounded hardware passes |
| USB HID | Direct FPGA-hosted keyboard and one controller, hardware-verified with the exact devices tested; hubs and broad device compatibility unverified |

Generated bitstreams, vendor work products, ROMs, games, packs and captures
remain outside Git. The hardware progression is shown on the
[JonOverDoesIt YouTube channel](https://www.youtube.com/@JonOverDoesIt).

## Companion projects

- [NexClash](https://github.com/bleughb/nexclash): Dean Woodyatt's patcher
  that turns a Spectrum game into a Next `.nex` in which the game's figures
  are Next hardware sprites, coloured from painted sprite sheets. Its builds
  use only stock Next features.
- [.nxc](https://github.com/jattree/nxc): a patch format and tools that carry
  such builds as patches, applied to the user's own copy of the game.

## What NextTang is

NextTang is an independent, community-developed port of the
[ZX Spectrum Next](https://www.specnext.com/) FPGA implementation to
[Sipeed Tang Console](https://wiki.sipeed.com/hardware/en/tang/tang-console/mega-console.html)
boards. The first and flagship target is the Tang Console 138K paired with a
Raspberry Pi 5. The Tang Nano 20K with a Pi Zero runs the same core from the same
source tree, and the Tang Console 60K is planned on it.

The project starts from the actively maintained
[MiSTer ZXNext core](https://github.com/MiSTer-devel/ZXNext_MISTer), which is a
port of the [official ZX Spectrum Next FPGA sources](https://gitlab.com/SpectrumNext/ZX_Spectrum_Next_FPGA).
It replaces the MiSTer-specific platform layer with a Gowin/Tang platform
shell rather than reimplementing the Next specification from scratch, and
follows each official core release that publishes its VHDL.

The project grew from the community discussion about the unavailable
[NextNano v0.1 corresponding source](https://github.com/RetroSilicon/NextNano/issues/1).
NextTang does not depend on that source becoming available, but future
cooperation or code sharing is welcome where technically and legally possible.

## Goals

- Boot and run ZX Spectrum Next software on supported Tang Console boards.
- Keep the ZXNext logic close to its upstream source and isolate board-specific
  clocks, memory, video, audio, storage, and input behind narrow interfaces.
- Support the Console 138K, Console 60K and Nano 20K from one source tree
  rather than through divergent forks.
- Add developer-oriented hardware debugging: halt, step, registers, MMU state,
  page-aware breakpoints, watchpoints, and triggered instruction tracing.
- Publish source, build instructions, exact tool versions, test artifacts, and
  known compatibility limits.

## Non-goals

- Claiming endorsement by or equivalence to official ZX Spectrum Next hardware.
- Treating emulator or alternate-FPGA results as official-hardware proof.
- Redistributing NextZXOS, ROMs, games, or other third-party copyrighted files.
- Making the first bitstream wait for the complete debugger.

## Hardware targets

| Target | Intended role | Status |
| --- | --- | --- |
| Tang Console 138K with a Raspberry Pi 5 | Flagship: the full core, deepest debugging, the Pi 5 as host over PCIe | `GW5AST-LV138PG484AC1/I0` on the 30354 1 GB SOM. The Next core, Spec256 and the debugger are hardware-verified as recorded above; the Pi 5 PCIe link is hardware-verified with a test design only |
| Tang Console 60K | Shared-source release target | Evaluation planned after the 3.03.03 work |
| Tang Nano 20K | Parallel development target, with Pi0 support through the official Pi debug interface | `GW2AR-LV18QN88C8/I7`, board v3923. Hardware-verified as recorded above. Board revisions v3921 and v3923 differ and must be named with any result |

All targets will use the same core and debugger protocol. Features
that depend on available FPGA resources will be discovered at runtime through a
capability bitmap instead of creating incompatible tools.

### Tang Nano 20K: USB chip (BL616) firmware

The Nano 20K's USB-C socket belongs to a second chip, a Bouffalo BL616, which
runs two programs: Sipeed's factory FPGA Partner (the USB debugger that loads
bitstreams) and the FPGA-Companion, which passes a USB keyboard, mouse or
joypad to the FPGA when the board is powered without a PC. NextTang uses the
FPGA-Companion and never writes the FPGA Partner.

For more than one USB device, put the hub **behind** a USB-C splitter: charger into
the splitter, splitter into the Nano, hub in the splitter's USB-A socket. The hub
tested here powers the Nano when plugged straight into it, but is never seen there
as a USB device.

| | |
| --- | --- |
| On the reference board (v3923) since 2026-11-22 | FPGA-Companion [v1.4.36](https://github.com/MiSTle-Dev/FPGA-Companion/releases/tag/v1.4.36) with three NextTang changes: a HID parser fix and a mouse movement clamp (both since merged upstream, [#246](https://github.com/MiSTle-Dev/FPGA-Companion/pull/246) and [#247](https://github.com/MiSTle-Dev/FPGA-Companion/pull/247)), and keyboard lock lights that follow their keys. 754,384 bytes, SHA-256 `33f98da0...e34c708a` |
| 2026-11-21 to 2026-11-22 | [MiSTle-Dev/FPGA-Companion](https://github.com/MiSTle-Dev/FPGA-Companion) at commit [`c6eb3d6`](https://github.com/MiSTle-Dev/FPGA-Companion/commit/c6eb3d68eb6cf2681a8d11aeec672cb1865157cc) (`1.4.35-1-gc6eb3d6`), unmodified source, built here with `TANG_BOARD=nano20k_v3923`; 750,160 bytes, SHA-256 `51a12c8e...347fd716` |
| Before | The NextNano v1.0 release file `fpga_companion_tn20k_3923.bin` from [RetroSilicon/NextNano](https://github.com/RetroSilicon/NextNano/releases), confirmed byte for byte by reading the chip back |
| Why | Release 1.4.36 includes `c6eb3d6`, which sets the HID interrupt transfer timeout to 0, a fix for USB mice that is not in 1.4.35 |
| How | Hold UPDATE while plugging in USB (the chip appears as `349b:6160`), back up the flash, then write the file at `0x40000` only with Bouffalo's `BLFlashCommand` |
| Evidence | 2026-12-11, with the program now on the chip and the hub behind the splitter: a keyboard, a mouse, and an SNES-style pad with all 12 buttons. With `c6eb3d6`: the chip's SHA-256 matched the file; the FPGA Partner region read back unchanged; the board still enumerated as the debugger and booted the NextTang image. Tested on 2026-11-22, powered through a USB-C splitter: a USB keyboard types (letters, Shift as CAPS SHIFT, Ctrl or Alt as SYMBOL SHIFT), and a Trust USB mouse, which did not work with the earlier file, gives movement in all four directions (slow and fast), three buttons and the wheel at the Kempston mouse ports |

Build steps, the exact update commands and recovery are in
[`docs/nano20k-bl616-firmware.md`](docs/nano20k-bl616-firmware.md).

## Planned build profiles

| Profile | Purpose | Expected targets |
| --- | --- | --- |
| `release` | Smallest compatible core without development instrumentation | 138K, 60K and Nano 20K |
| `debug-lite` | Halt, step, state inspection, and a small breakpoint set | 60K and 138K if synthesis permits |
| `debug-full` | Extended watchpoints and deep triggered trace | 138K initially |

Resource availability is not assumed. Each profile must pass synthesis and
timing analysis on its exact FPGA device and board revision.

## Planned architecture

```text
rtl/                 Shared ZXNext RTL
platform/common/     Shared platform and capability interfaces
boards/nano20k/      Nano 20K top level and constraints
boards/console60k/   60K top level, constraints, PLL, and memory IP
boards/console138k/  138K top level, constraints, PLL, and memory IP
debug/               Debug control, breakpoints, watchpoints, and trace
host/                Host-side protocol tools and debugger integration
sim/                 Portable simulations and fixtures
tests/               Build, compatibility, and hardware smoke tests
docs/                Architecture, provenance, and verification records
```

The [starter roadmap](ROADMAP.md) turns this structure into milestones with
explicit completion evidence.

## Developer setup

The repository has deterministic quality checks and fail-closed synthesis entry
points. The Next core for the Console 138K is built by
[`boards/console138k/build_zxnext.sh`](boards/console138k/build_zxnext.sh). For the
Tang Nano 20K, follow [its build guide](docs/nano20k-build.md).

`make check` drives three external tools directly and fails without them, on
either toolchain: `iverilog` for the Verilog testbenches, `ghdl` for the VHDL
testbenches and `sjasmplus` for the diagnostic boot ROM. `make doctor` names any
that are missing. On Debian or Ubuntu:

```bash
sudo apt-get install iverilog ghdl
```

`sjasmplus` is not packaged; build it from the tag pinned in
[`toolchain/versions.env`](toolchain/versions.env), as
[`.github/workflows/quality.yml`](.github/workflows/quality.yml) does.

```bash
cp .env.example .env.local
make doctor
make check
make show-config
make TOOLCHAIN=vendor TARGET=console138k PROFILE=release synth
```

With Verilator installed, [HDL lint](docs/toolchain.md) checks 22 classic
profiles and five Next profiles, including the 138K rewind experiment.
`make check` also elaborates the clock and Spec256 trace benches. Run the
simulations separately to compare traces.

The Next core with its main memory in DDR3 needs Sipeed's generated DDR3
controller and PLL sources, which carry no redistribution grant, and a boot
loader image, such as the System/Next IPL built from its GPL source by
[`scripts/build_next_ipl.sh`](scripts/build_next_ipl.sh). Both stay outside
Git:

```bash
mkdir -p /tmp/nexttang-zxnext
boards/console138k/build_zxnext.sh \
  --toolchain vendor \
  --profile diagnostic-ddr3 \
  --vendor-source /absolute/path/to/ddr_memory_test_uart/src \
  --boot-image /absolute/path/to/loader.bin \
  --output /tmp/nexttang-zxnext
```

`--profile shared-ddr3` takes the same inputs and builds the board on the
machine the Tang Nano 20K uses, without Spec256 (see the status table).

The hardware-verified destructive DDR3 diagnostic has a separate build entry
because its generated Gowin controller and PLL sources cannot be redistributed
by this repository. Generate or obtain the matching files locally, keep them
outside Git, then provide their containing directory explicitly:

```bash
mkdir -p /tmp/nexttang-ddr3-build
boards/console138k/build_ddr3.sh \
  --toolchain vendor \
  --profile diagnostic \
  --vendor-source /absolute/path/to/ddr_memory_test_uart/src \
  --output /tmp/nexttang-ddr3-build
```

The driver requires an empty output directory, checks fresh reports and timing,
and records repository and vendor-source hashes beside the generated bitstream.

The first hardware-verified machine/DDR integration uses the same private
vendor-source boundary. It keeps the lower 16 KiB local for the ULA and serves
the upper 32 KiB from DDR3:

```bash
mkdir -p /tmp/nexttang-spectrum48-ddr
NEXTTANG_48K_ROM=/absolute/path/to/48.rom \
boards/console138k/build_spectrum48.sh \
  --toolchain vendor \
  --profile ula-ddr-upper \
  --vendor-source /absolute/path/to/generated/ddr3/source \
  --output /tmp/nexttang-spectrum48-ddr
```

The ROM and generated Gowin DDR3/PLL sources are user-supplied build inputs and
are not redistributed by this repository.

See the [toolchain guide](docs/toolchain.md) for the provisional Gowin and
open-source tool versions and supported target/profile combinations. Other
target, profile and toolchain combinations remain unimplemented and fail closed.
Board integrations must implement the documented
[build-driver contract](boards/README.md).

Public technical decisions and verification evidence belong in the relevant
documentation, GitHub issue, or pull request so contributors can inspect and
reproduce them.

## Contributing

The project is at the stage where early hardware and toolchain experience has
high leverage. Useful contribution areas include:

- Tang Console 60K or 138K board ownership and repeatable hardware testing;
- Gowin EDA, [Yosys](https://github.com/YosysHQ/yosys),
  [nextpnr](https://github.com/YosysHQ/nextpnr), or
  [Project Apicula](https://github.com/YosysHQ/apicula) experience;
- mixed VHDL/SystemVerilog integration;
- DDR3, HDMI, SD, USB HID, and onboard USB controller firmware;
- Z80N/Next compatibility testing; and
- FPGA trace and source-debugger design.

Read [CONTRIBUTING.md](CONTRIBUTING.md), then start with a
[GitHub issue](https://github.com/jattree/NextTang/issues) stating
which board and exact silicon revision you have, which operating system and
toolchain you can use, and the area you would like to work on. Small,
independently verifiable contributions are preferred.

Project discussion, coordination, announcements, and roadmap updates are hosted
in the [NextTang Telegram group](https://t.me/NextTang). Less technical project
updates and build videos are on the [JonOverDoesIt YouTube channel](https://www.youtube.com/@JonOverDoesIt).

## References

- [Official ZX Spectrum Next FPGA repository](https://gitlab.com/SpectrumNext/ZX_Spectrum_Next_FPGA)
- [MiSTer ZXNext core](https://github.com/MiSTer-devel/ZXNext_MISTer)
- [Pinned upstream and per-file provenance audit](docs/provenance.md)
- [Adjacent Tang project evidence and reuse boundaries](docs/adjacent-projects.md)
- YouTube channel CLI: moved on 2026-12-09 to `~/Dev_Projects/YT/tools/jonoverdoesit-youtube` (see its `docs/youtube-cli.md`)
- [Sipeed Tang Console documentation](https://wiki.sipeed.com/hardware/en/tang/tang-console/mega-console.html)
- [Sipeed Tang Mega 138K examples](https://github.com/sipeed/TangMega-138K-example)
- [ZXSpectrumNextTests](https://github.com/MrKWatkins/ZXSpectrumNextTests)
- [DeZog Remote Protocol](https://github.com/maziac/DeZog/blob/main/design/DeZogProtocol.md)
- [JNext emulator and debugger](https://github.com/jorgegv/jnext)
- [dezogif](https://github.com/maziac/dezogif) and
  [dezogif_ng](https://github.com/jorgegv/dezogif_ng), DZRP debug stubs for real Next hardware
- [NextNano source discussion](https://github.com/RetroSilicon/NextNano/issues/1)

## Independence and license

NextTang is not affiliated with or endorsed by SpecNext Ltd, Sipeed, MiSTer,
or RetroSilicon. Product and project names belong to their respective owners.

Original work in this repository is released under the
[GNU General Public License v3.0](LICENSE). Imported source will retain its
copyright, attribution, modification notices, and license terms. The
[upstream audit and import policy](docs/provenance.md) records the selected
baseline before any upstream HDL is committed. Synthesized releases containing
the audited BSD-style components must include
[the third-party notices](THIRD_PARTY_NOTICES.md).
