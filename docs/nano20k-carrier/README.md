# NextTang Nano 20K carrier

**Design study · 13 December 2026** · [All 40 header contacts](pins.csv) · [Prototype parts list](bom.md)

The idea is a socketed motherboard for a Spectrum-style case. Keep the Nano's
HDMI, microSD and USB support. Add a real keyboard membrane, two passive DB9
joysticks, switchable VGA/RGB, stereo audio, tape, Wi-Fi and a clock. Leave
out the Spectrum expansion edge connector. This side project can proceed
independently of Next core 03.03.03.

**There is no carrier PCB, firmware or compatible bitstream yet.** The pin
map describes a proposed design. Keep the carrier disconnected from stock,
recovery and direct-input images. Some pins change direction or purpose.
For the existing board, use the [Nano install guide](../nano20k-install.md).

## Two different Raspberry Pi jobs

| Module | Proposed job | If absent |
| --- | --- | --- |
| RP2040 Pico | Scan the membrane, joysticks and front buttons. Present them to the Nano's BL616 over USB. | Ordinary USB peripherals remain the fallback to test. |
| Pi Zero W | Run AlpineNext for Next/Pi acceleration. Keep SPI, UART1 and I²S available. | The base machine should boot without acceleration. |

Reserve a footprint and all nine signals plus ground for the Zero W on every
carrier. The Pico cannot run AlpineNext. The [existing Zero W wiring](../nano20k-install.md#adding-a-pi-zero-w)
is the starting point for the accelerator.

## Why an existing Pico shield needs a different image

**Keep the MiSTeryShield Pico disconnected from Nano test 1, including
flash fallback.** There is a risk of two outputs driving the same wire.
The [original Pico layout](https://github.com/MiSTle-Dev/Boards/blob/28edc8dd266e217504998f13fa1f5aa26c17aaf6/misteryshield20k_rpipico/MiSTeryShield20kRPiPicoUSB.kicad_pcb)
and the [dual DB9 layout](https://github.com/MiSTle-Dev/Boards/blob/28edc8dd266e217504998f13fa1f5aa26c17aaf6/misteryshield20k_rpipico_dual_db9/misteryshield20k_rpipico_dual_db9.kicad_pcb)
route the Pico's SPI bus through J7. Compare the
[test 1 pin assignments](https://github.com/jattree/NextTang/blob/785eb13ac697101a7d8975772523d9dc11c8155a/boards/nano20k/nano20k_v3923.cst)
and [output drivers](https://github.com/jattree/NextTang/blob/785eb13ac697101a7d8975772523d9dc11c8155a/boards/nano20k/nexttang_nano20k_zxnext.v#L917-L925).

| Shield J7 | FPGA pin | Pico shield function | NextTang test 1 |
| --- | --- | --- | --- |
| 5 | 42 | MISO | Pi I²S input |
| 6 | 41 | MOSI | Unassigned |
| 7 | 56 | Pico drives chip select | FPGA drives amplifier bit clock |
| 8 | 54 | Pico drives SPI clock | FPGA drives amplifier data |
| 9 | 51 | IRQ | Amplifier enable |

The shield uses the Pico as the SPI master. The proposed carrier instead
connects the Pico as a USB device to the onboard BL616. A shield-specific
experiment would need its own pin audit, including joystick lines, and a
separate FPGA image. Check the exact PCB revision before any trial.

## How the 34 signals fit

Read [pins.csv](pins.csv) from above with USB-C at the top, J6 on the left
and J5 on the right. Positions count down each header. Direction is relative
to the FPGA. OD means open drain. Leave the display ribbon disconnected.
The six supply and ground contacts are separate from this count.

| Use | FPGA package pins | Count |
| --- | --- | ---: |
| Preserve BL616, SD, HDMI DDC, addressable LED and LCD backlight | 75/76/86, 80/85, 52/53, 79, 49 | 9 |
| Pi Zero W SPI, UART and I²S input | 25–28, 73/74, 77/31/42 | 9 |
| ESP-01 UART0 and reset | 71/72/48 | 3 |
| Stereo DAC taps and onboard amplifier enable | 56/55/54, 51 | 4 |
| Packed video and MIC | 15–20 | 6 |
| Conditioned EAR input | 41 | 1 |
| Physical RTC in place of header debug UART | 29/30 | 2 |
| **Total** | **No spare signals** | **34** |

After the first four rows, nine signals remain. Parallel RGB333, two sync
signals, EAR, MIC and I²C would need 15. Packing video and MIC saves six.
Isolate the debug UART before connecting an RTC and disable the internal
RTC at address 0x68. Keep the Pi UART separate.

The header positions match Sipeed's [v3921](https://dl.sipeed.com/fileList/TANG/Nano_20K/2_Schematic/v3921_3922/Tang_Nano_20K_3921_Schematics.pdf)
and [v3923](https://dl.sipeed.com/fileList/TANG/Nano_20K/2_Schematic/v3923/Tang_Nano_20K_3923_Schematics.pdf)
schematics. The BL616 wiring differs by revision. Qualify each separately.

## First prototype with no joystick hardware

Use switches to simulate two sticks. Start with a reproduction 16K/48K
rubber-key membrane or an 8 × 5 switch matrix. Before selecting the two
ribbon sockets, measure pitch, exposed contact side, tail order and clearance.

| Pico GPIO | Proposed connection |
| --- | --- |
| GP0–7 | Select one row low at a time and release the other seven. |
| GP8–12 | Read five pulled-up columns. Reserve GP13–14 for a possible 8 × 7 extension. |
| GP15–17 | Parallel load (active low), clock and serial input for two chained 3.3 V 74HC165s, one per stick. |
| GP18–20 | Reset, M1 and Drive via F1, F9 and F10. Provide a recovery path independent of USB. |

Try a composite USB keyboard and two gamepads through the powered splitter
and hub described in the install guide. Confirm that the core sees each pad
independently. Check chords, both shifts, ghosting, input latency, unplug
and reconnect, and simultaneous use with a regular keyboard. Defer extended
membranes and external joysticks until the matrix and input protection work.

## Analogue video is the main feasibility test

Send three transfers per 14.0625 MHz pixel. Pin 15 carries a 42.1875 MHz
strobe, pin 16 marks the first transfer and pins 17–20 carry D0–D3.

| Transfer | D3 | D2–D0 |
| --- | --- | --- |
| First | HS_N | Red |
| Second | VS_N | Green |
| Third | MIC | Blue |

Send black during blanking. A separate receiver must recover framing,
regenerate regular sync and line-double for VGA. HDMI frame alignment can
shorten the final 128K 60 Hz line to 112 of the usual 456 counts. Test that
case before selecting a receiver or DAC. Aim for a single switched DE-15
output for 31 kHz VGA or 15 kHz RGB alongside HDMI.

The isolated sender passed 8,192 ideal input combinations in Icarus. A
Gowin V1.9.12.03 placement probe checked 48 package positions and reported
a generic clock routing warning (PR1014). It had no external timing checks.
Neither experiment establishes electrical margins or a working core.

## Before PCB layout

1. Prove the Pico input path first. Record the board revision, BL616 firmware,
   FPGA image and USB topology with the result.
2. Check accessible pins, voltage banks and directions before using a Console
   138K as a bench receiver. Scope the six LED-loaded outputs on a short
   fixture with ground returns. Keep this link off breadboards. Verify
   capture timing and sync across 50/60 Hz modes while HDMI is active.
3. Close timing on an integrated build. Test Pi absent and fitted, including
   AlpineNext, debug and Pi audio. Check stereo output, ESP reset and current
   peaks, RTC access and conditioned tape levels.
4. On the bench keep supply rails separate with a common signal ground.
   Verify isolation during power sequencing, programming, fallback boot
   and Pi shutdown. Measure peak loads before designing a protected single
   USB-C supply. Check case fit and connector access before routing.
