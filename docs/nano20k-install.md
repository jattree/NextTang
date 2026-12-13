# Install NextTang on a Tang Nano 20K

This puts the ZX Spectrum Next core on a Tang Nano 20K from a ready-made file:
[`nexttang-nano20k-v3923-test1.fs`](https://github.com/jattree/NextTang/releases/tag/nano20k-test-1). To build
that file yourself, see [Build the Nano 20K core](nano20k-build.md).

Check the revision printed on your board. This guide covers **v3923** only.
One **v3921** owner reported stable HDMI and boot. The exact image and USB
input path are unconfirmed. See [v3921 trial status](../README.md#try-it-on-a-tang-nano-20k).

> [!WARNING]
> Disconnect the original MiSTeryShield 20K RPi Pico before powering on
> a Nano with test 1 in flash. The Pico drives SPI clock and chip select on
> pins 54 and 56, which test 1 drives as audio outputs. Loading another
> image into SRAM after power-up cannot prevent that conflict at boot.

## What you need

- Tang Nano 20K, v3923
- HDMI screen that accepts 576p at 50 Hz (or 480p at 60 Hz, see [Keys](#keys))
- microSD card, formatted FAT32
- USB keyboard
- USB-C splitter: one USB-C plug for the Nano, a charging input, and a USB-A socket
- USB charger
- A PC with a USB cable, to load the core

A USB hub for a mouse and a pad is optional. So is a Pi Zero W: the same file works with one
fitted (see [Adding a Pi Zero W](#adding-a-pi-zero-w)). It has been run with the Pi on and with the Pi shut down, but not yet with nothing
on the header.

## 1. Prepare the SD card

The Next starts from its own system files. They are not included here.

1. Download System/Next from <https://www.specnext.com/latestdistro/>.
2. Copy everything in the archive to the top level of the FAT32 card.
3. Put the card in the Nano.

Tested with System/Next 26.11.

## 2. Load the core

Take any wires off the Nano's header pins first. The core uses some of those pins as
outputs.

The core replaces the one now in the Nano's flash. Keep that core's file if you want to go
back. Going back is the same command with the other file.

With the Nano plugged straight into the PC, using
[openFPGALoader](https://github.com/trabucayre/openFPGALoader):

```bash
openFPGALoader -b tangnano20k -f nexttang-nano20k-v3923-test1.fs
```

To look before you write, leave out `-f`. The core then runs until the power goes off, and
the flash is not touched. The USB keyboard does not work while a PC is attached.

On Windows, Gowin Programmer can write the same file to the board's external flash. That
route has not been tested by this project.

## 3. Check the USB chip

The USB keyboard goes through a second chip, the BL616, which must run
[FPGA-Companion](https://github.com/MiSTle-Dev/FPGA-Companion). If a keyboard already works
with NanoMig, MiSTeryNano or NextNano on this board, it is there.

If not, follow [the USB chip guide](nano20k-bl616-firmware.md). It also lists which versions
have been tested.

## 4. Connect it up

```text
charger --> USB-C splitter --> Nano's USB-C socket
                 |
                 +-- USB-A socket <-- keyboard, or a hub with keyboard, mouse and pad
```

Do not plug a hub with its own charging input straight into the Nano. See
[why](nano20k-bl616-firmware.md#connecting-a-keyboard-mouse-and-pad).

After a few seconds the Sinclair Next screen appears, then the NextZXOS menu.

## Keys

| Key | What it does |
| --- | --- |
| F1 | Hard reset |
| F3 | 50 Hz or 60 Hz picture. Press it if the screen stays black after the Next starts |
| F4 | Soft reset |
| F8 | CPU speed |
| F9 | Multiface NMI menu |
| F10 | Drive button (DivMMC NMI) |
| Shift | CAPS SHIFT |
| Ctrl or Alt | SYMBOL SHIFT |

A pad works as a Kempston joystick in the left port. On an SNES-style pad, B is fire.

## Adding a Pi Zero W

A Pi Zero W is optional. Wired to the Nano's header, it gives the Next a debugger link, a
serial port to the Pi and the Pi's sound. The test core already has these pins switched on.
It takes ten wires:

![Wiring between a Tang Nano 20K and a Raspberry Pi Zero W](nano20k-pi-zero-wiring.svg)

| For | Nano pin | Pi pin | Pi signal | Which way |
| --- | --- | --- | --- | --- |
| Debug link | 27 | 19 | GPIO 10, SPI MOSI | Pi to Nano |
| Debug link | 26 | 21 | GPIO 9, SPI MISO | Nano to Pi |
| Debug link | 28 | 23 | GPIO 11, SPI SCLK | Pi to Nano |
| Debug link | 25 | 24 | GPIO 8, SPI CE0 | Pi to Nano |
| Serial port | 73 | 8 | GPIO 14, UART TXD | Pi to Nano |
| Serial port | 74 | 10 | GPIO 15, UART RXD | Nano to Pi |
| Sound | 77 | 12 | GPIO 18, I2S bit clock | Pi to Nano |
| Sound | 31 | 35 | GPIO 19, I2S word clock | Pi to Nano |
| Sound | 42 | 40 | GPIO 21, I2S data | Pi to Nano |
| Ground | GND | 25 | GND | |

The Nano pin numbers are the ones in Sipeed's pinout for the board. Pi pin numbers are the
positions on its 40-pin header.

- Each board keeps its own USB power. Only ground is shared: there is no 5V or 3V3 wire.
- All signals are 3.3 V.
- Wire it with both boards off, and with nothing else on the Nano's header.
- Any ground pin on either board will do.

This is the wiring on the project's own v3923 board. To use the debugger from the Pi, see
[the debugger guide](debugger.md#from-a-raspberry-pi-wired-to-the-slave-nano-20k-with-a-pi-zero).
Setting up the Pi itself is not covered here yet.

If you build the core yourself, it needs `--pi-pins 1` for the debug link and serial port,
and `--pi-i2s 1` for the sound. See [the build guide](nano20k-build.md).

## If something is wrong

| What you see | Try |
| --- | --- |
| No picture | F3 for 60 Hz; another HDMI cable or screen |
| Stops at the Next's first screen, or asks for a card | Check that the card is FAT32 and the files are at its top level |
| No power through the splitter | Turn the USB-C plug over; try another charger |
| Keyboard does nothing | Unplug the PC; plug the keyboard straight into the splitter; check step 3 |

Please report what happens, good or bad, in an
[issue](https://github.com/jattree/NextTang/issues). Say which board version, Companion
version and System/Next version you have.

## What is not there yet

The [README](../README.md#current-status) lists what has been tested. In short: no Spec256 on
this board, no Wi-Fi, no 9-pin joysticks on the header, and code in main memory runs slower
than on a real Next at 14 and 28 MHz.
