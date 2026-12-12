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
