# Build the Nano 20K core

This makes the core file that [the install guide](nano20k-install.md) loads. The steps were
run from a fresh clone on Linux on 2026-12-11.

## What you need

- Linux, Python 3 and Git
- Gowin EDA **V1.9.12.03** (Standard was used here), licensed, with its `gw_sh` command on
  your `PATH`
- Docker, to compile the Next's boot loader from its source

Do not use Gowin EDA V1.9.12.04. The NanoMig project
[found](https://github.com/MiSTle-Dev/NanoMig/commit/473d20dc) that it can ignore a connected
signal and use the default value from the VHDL source instead. This core has many such
defaults, and it has not been tried with that version.

## 1. Get the source

```bash
git clone https://github.com/jattree/NextTang.git
cd NextTang
```

## 2. Build the boot loader

The core carries the Next's own boot loader, the small program that starts the SD card. Its
source is in the official System/Next distribution under GPL-3.0-or-later. This script
fetches a pinned version and compiles it:

```bash
scripts/build_next_ipl.sh "$PWD/build/ipl"
```

`build/ipl/loader.bin` should be 7,468 bytes, with SHA-256
`ffbd832d02f2d588077f2a8ab544bc135f5e78c5758a995a1c5b4ef535353e9b`.

## 3. Build the core

These are the options of the released file, for a Nano with or without a Pi Zero:

```bash
boards/nano20k/build_zxnext.sh --profile first \
  --boot-image "$PWD/build/ipl/loader.bin" \
  --companion 1 --pi-pins 1 --pi-i2s 1 --rtc 1 --rzx 3 --rewind-ring 1 \
  --place 1 --route 2 --output "$PWD/build/nano20k"
```

The core is `build/nano20k/impl/pnr/nexttang_nano20k_zxnext.fs`.

## 4. Check the result

The last lines must say that both timing checks pass:

```text
timing check: setup: pass, 0 endpoints violated, worst slack 0.242 ns
timing check: hold: pass, 0 endpoints violated, worst slack 0.074 ns
```

If a check fails, or nets are left unrouted, do not use the file. The design nearly fills the
chip, so a small change can tip it over. Try other values of `--place` (0 to 2) and
`--route` (1 or 2).

## Main options

| Option | What it does |
| --- | --- |
| `--boot-image FILE` | The boot loader from step 2. Without it the core starts a test ROM, not the Next |
| `--companion 1` | USB keyboard, mouse and pad through the BL616 |
| `--pi-pins 1` | The Pi Zero's debug link and serial port on the header |
| `--pi-i2s 1` | The Pi Zero's sound. Needs `--pi-pins 1` |
| `--rzx 3`, `--rewind-ring 1` | Record, replay and rewind. See [Replay and rewind](replay-and-rewind.md) |
| `--rtc 1` | A clock the Next can read and set |

`boards/nano20k/build_zxnext.sh` describes the rest.

## If you pass the file on

The core contains GPL-3.0-or-later code, including the boot loader. Send
[`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) and [`LICENSE`](../LICENSE) with it,
name the exact commit it was built from, and give the boot loader's source as the
[release](https://github.com/jattree/NextTang/releases/tag/nano20k-test-1) does.

## Experimental direct inputs and sprite storage

The default is still `--controls usb --sprite-lutram 0`. Keep direct switches
disconnected on that image, including during power-up and flash fallback.
These alternatives target passive contacts only. Verify the carrier, onboard
LED loads and pin states before connecting anything. Never connect a powered
controller or apply 5 V. Physical operation remains unverified.

| Option | Right, left, down, up, fire (FPGA pins) | Other connections |
| --- | --- | --- |
| `--controls db9` | 18, 20, 16, 19, 17 | Keeps the Pi interface, debug UART and one LED |
| `--controls matrix` | 18, 20, 31, 19, 17 | Disconnect the Pi and header UART. Use `--pi-pins 0 --pi-i2s 0` |

Matrix rows 0–7 use pins 26, 27, 16, 15, 28, 25, 29, 30. Only the selected
row drives low. Columns 0–4 use pins 73, 74, 80, 85, 77 with pull-ups.
This reuses the two spare SD data pins. Check SD operation, key rollover and
ghosting on the actual assembly. Both options merge active-low switches with
the left joystick and preserve Companion input when enabled.

`--sprite-lutram N` asks Gowin to map the first N of the five 128 × 8 sprite
attribute memories into distributed RAM. This trades logic for BSRAM without
changing the imported sprite HDL. Check the generated GSC, resource report,
timing and sprite behaviour again after any change to the upstream hierarchy.

## v3921 Pico shield trial

The [experimental branch at `3b85eee`](https://github.com/jattree/NextTang/tree/3b85eee5758c87b10511c6931b2f6db62803efa7)
targets the original MiSTeryShield 20K RPi Pico. Only that branch has the
following options. Its Pico hosts USB devices and drives the SPI bus.

| Option | Purpose |
| --- | --- |
| `--pico-shield 1` | Input-only comparison |
| `--pico-shield 2` | Input plus Companion port 0 to UART0 and network time |

Both variants met internal timing with Gowin 1.9.12.03. Physical operation
and external SPI timing remain unverified. The v3923 test 1 recipe above
drives two lines the Pico also drives. [Keep test 1 off the shield](nano20k-install.md),
including at power-up and when falling back to flash.
