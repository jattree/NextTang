# NextTang SD card layout

NextTang preserves the official System/Next games hierarchy so one FAT32 card
can remain useful in both environments. The standalone loaders search these folders.

```text
/games/Classic48/    48K .tap and supported .tzx files
/games/Classic128/   128K .tap and supported .tzx files
/games/Spec256/      NextTang Spec256 packs
```

Checksum-valid VFAT long filenames are part of the loader contract. The first
hardware checkpoint catalogs files directly in the selected machine folder;
recursive browsing is future work. Other official folders—including
`/machines/next`, `/nextzxos`, `/dot`, `/sys` and `/tmp`—belong to System/Next
and are left untouched.

ROMs are user-supplied assets and are never bundled by NextTang. Each loader
core reads its ROM from the card at boot, before the menu appears, so the
bitstreams carry no ROM at all:

```text
/machines/nexttang/roms/48.rom      48K and Spec256 cores, 16,384 bytes
/machines/nexttang/roms/128-0.rom   128K core, ROM 0 (editor), 16,384 bytes
/machines/nexttang/roms/128-1.rom   128K core, ROM 1 (48K BASIC), 16,384 bytes
```

Folder and file names are matched without regard to case. A missing folder,
a missing file or a file of the wrong size stops the loader with `ERROR ROM`
on the menu overlay; the machine is never released without a complete ROM.
`tools/storage/make_card.py` writes this layout from files you point it at
and `--check` audits an existing card.

NextTang core bitstreams are distributable project outputs, not ROMs. TangCore
continues to own its existing core directory and `.bin` packaging; the loader
inside a running Spectrum core does not reconfigure the FPGA.

Current evidence boundary: the read-only SDHC/FAT32/LFN stack, fragmented FAT
walking, shared menu and backpressured TAP/TZX stream pass simulation. Separate
48K and 128K exact-C images place, route and pass setup/hold timing. The 48K
image has mounted the physical card, cataloged `/games/Classic48`, streamed
`FINDERS KEEPERS.TZX` through the ROM loader, reached gameplay and returned to
the still-resident loader menu. The 128K image has streamed ordinary-speed
Spellbound into multi-room gameplay across its local-SRAM/DDR3 bank split; a
Three Weeks in Paradise turbo-loader remains incompatible. A timing-clean
local-memory Spec256 image has cataloged `/games/Spec256`, streamed and accepted
one exact Jetpac pack and reached enhanced gameplay. These are bounded hardware
results. The combined Spec256/DDR3 profile and broader card compatibility
remain unverified.

On 13 December 2026, two Console 138K diagnostic builds based on `dc6519f`
used System/Next ROMs and injected key presses. The 48K and 128K Sanxion
TAP files both reached gameplay screens. The 128K load took about 13 minutes.
Physical key input and audio still need checking on these builds.

On 13 December 2026 the Console 138K System/Next ROM variants at
`95148d0` reached all three menus from an existing card. Separate temporary
builds of `3a849af` with a single injected Enter press reached the 48K startup
screen and the 128K system menu. These checks did not exercise physical keys
or the separate NextTang ROM layout. The old Spec256 selector also listed
raw snapshots, then stalled in reset on a rejected header.

The standalone Spec256 loader looks for `.ntsp` packs (also legacy
`.ntsp256`). Raw `.256` files used by other tools and `.sna` snapshots
cannot boot this loader. The menu shows up to eight packs. `ERROR SPC`
means the directory contains no recognised pack or the decoder rejected
a pack. Check the extension and the version-2 header and CRC, then reset.
A matching filename alone does not verify a pack. The classic loaders hide
SNA/Z80 files until atomic snapshot restore exists.

## Preparing an empty staging directory

For example, with the paths to your own files in shell variables, run

```sh
stage=$(mktemp -d)
python3 tools/storage/make_card.py --card "$stage" --rom-48 "$rom48" \
    --rom-128-0 "$rom128_0" --rom-128-1 "$rom128_1" \
    --classic48 "$tapes48" --classic128 "$tapes128" --spec256 "$packs"
python3 tools/storage/make_card.py --card "$stage" --check
```

Omit unused inputs. Missing optional files are listed as skipped, so check
that the ROMs needed by the selected loader are present. The tool rejects
conflicting files and card-side symlinks. It does not format a card, obtain
ROMs, convert games or validate the contents of a correctly sized ROM.
Keep user files out of release packages.

The Console driver also accepts `--system-next-roms` for the three standalone
profiles `48k-loader`, `128k-loader` and `spec256-loader`. This selects the
existing System/Next files directly. The 48K and Spec256 designs require
`/machines/next/48.rom` (16 KiB). The 128K design requires a single
`/machines/next/128.rom` (32 KiB, ROM 0 first). This option only changes
the ROM lookup. Game directories are unchanged. The staging tool always
uses the separate NextTang layout.
