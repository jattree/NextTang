"""The host debugger must speak the official Pi debug protocol over the UART.

host/debug/nexttang_debug drives the official pi_debug_control through the
board's UART framing (rtl/debug/nexttang_pi_debug_uart_link.vhd). Here a
pseudo-terminal stands in for the FT232R and a small model of the slave
answers each frame with the byte layout the core simulation checked
(tests/sim/zxnext/tb_zxnext_trace.vhd with PI_DEBUG): which reply byte carries
the answer for each command, and how many bytes a memory read clocks.
"""

from __future__ import annotations

import os
import pty
import sys
import threading
import tty
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "host" / "debug"))

from nexttang_debug.protocol import DebugError, PiDebug  # noqa: E402
from nexttang_debug.uart import UartLink  # noqa: E402


class SlaveModel:
    """The official slave's replies, by byte position, for whole commands."""

    def __init__(self) -> None:
        self.sram = bytearray(0x200000)
        self.bram = {5: bytearray(0x4000), 7: bytearray(0x2000)}
        self.nextregs = bytearray(256)
        self.nextregs[0] = 0x0A
        self.cpu = bytearray(0x1C)
        self.paused = False

    def reply(self, sent: bytes) -> bytes:
        out = bytearray(len(sent))
        command = sent[0]
        if command == 0xA1:
            out[2], out[3] = 0x10, 0xFF
        elif command == 0xA2:
            out[2] = (0x40 if self.paused else 0x00) | 0x18
        elif command == 0xA4:
            self.paused = True
        elif command == 0xA5:
            self.paused = False
        elif command == 0xA7:
            address = sent[1] << 16 | sent[2] << 8 | sent[3]
            count = max(sent[4] << 8 | sent[5], 1)
            out[7:7 + count] = self.sram[address:address + count]
        elif command == 0xA8:
            address = sent[1] << 16 | sent[2] << 8 | sent[3]
            data = sent[6:]
            self.sram[address:address + len(data)] = data
        elif command == 0xA9:
            address = sent[1] << 8 | sent[2]
            bank, offset = (7, address & 0x1FFF) if address & 0x8000 else (5, address & 0x3FFF)
            count = max(sent[3] << 8 | sent[4], 1)
            out[6:6 + count] = self.bram[bank][offset:offset + count]
        elif command == 0xAA:
            address = sent[1] << 8 | sent[2]
            bank, offset = (7, address & 0x1FFF) if address & 0x8000 else (5, address & 0x3FFF)
            data = sent[5:]
            self.bram[bank][offset:offset + len(data)] = data
        elif command == 0xAB:
            out[3] = self.nextregs[sent[1]]
        elif command == 0xAC:
            self.nextregs[sent[1]] = sent[2]
        elif command == 0xAD:
            out[3] = self.cpu[sent[1]]
        elif command == 0xAE:
            self.cpu[sent[1]] = sent[2]
        return bytes(out)


def board(fd: int, model: SlaveModel, stop: threading.Event, mangle=None, seen=None) -> None:
    """The board's UART link: X, length, bytes in; 0x01, x, length, replies out.

    mangle(number, frame) gives the bytes that reach the host for the reply
    with that number (from 1), for tests of what a USB serial adapter can make
    of one. seen collects the commands that arrived.
    """
    buffer = bytearray()
    number = 0
    os.write(fd, b"status line 0123\r\n")   # left over from before the session
    while not stop.is_set():
        try:
            buffer += os.read(fd, 1024)
        except OSError:
            return
        while len(buffer) >= 2:
            start = buffer.find(b"X")
            if start < 0:
                buffer.clear()
                break
            length = buffer[start + 1] or 256
            if len(buffer) < start + 2 + length:
                break
            sent = bytes(buffer[start + 2:start + 2 + length])
            del buffer[:start + 2 + length]
            number += 1
            if seen is not None:
                seen.append(sent)
            frame = bytes([0x01, ord("x"), length & 0xFF]) + model.reply(sent)
            os.write(fd, mangle(number, frame) if mangle is not None else frame)


class DebugHostTest(unittest.TestCase):
    def setUp(self) -> None:
        self.master, slave = pty.openpty()
        tty.setraw(self.master)
        self.model = SlaveModel()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=board, args=(self.master, self.model, self.stop), daemon=True)
        self.thread.start()
        self.link = UartLink(os.ttyname(slave))
        os.close(slave)
        self.debug = PiDebug(self.link)

    def tearDown(self) -> None:
        self.stop.set()
        self.link.close()
        os.close(self.master)

    def test_identity_and_status(self) -> None:
        version = self.debug.version()
        self.assertEqual((version.version, version.capabilities), (1, 0xFF))
        self.assertIn("cpu registers", version.names)
        self.assertFalse(self.debug.status().paused)
        self.assertTrue(self.debug.pause().paused)
        self.debug.resume()
        self.assertFalse(self.debug.status().paused)

    def test_main_memory_round_trip_across_frames(self) -> None:
        data = bytes(range(256)) * 3
        self.debug.write_memory(0x41F00, data)
        self.assertEqual(self.debug.read_memory(0x41F00, len(data)), data)
        self.assertEqual(self.model.sram[0x41F00:0x41F00 + len(data)], data)

    def test_bank_ram_and_nextregs(self) -> None:
        self.debug.write_bank_ram(7, 0x1F00, b"\xDE\xAD")
        self.assertEqual(self.debug.read_bank_ram(7, 0x1F00, 2), b"\xDE\xAD")
        self.assertEqual(self.debug.nextreg(0x00), 0x0A)
        self.debug.set_nextreg(0x07, 3)
        self.assertEqual(self.debug.nextreg(0x07), 3)

    def test_registers_by_pair(self) -> None:
        self.debug.set_register("PC", 0x8123)
        self.debug.set_register("IX", 0x5A5B)
        registers = self.debug.registers()
        self.assertEqual(registers["PC"], 0x8123)
        self.assertEqual(registers["IX"], 0x5A5B)

    def test_interrupt_mode_and_flags(self) -> None:
        # State register: 00, IM (T80's IStatus: 0, 1, 2), 0, HALT, IFF2, IFF1.
        for mode in (0, 1, 2):
            self.model.cpu[0x1A] = mode << 4 | 0b0101
            registers = self.debug.registers()
            self.assertEqual(registers["IM"], mode)
            self.assertEqual((registers["HALT"], registers["IFF2"], registers["IFF1"]), (1, 0, 1))


def probes(count: int) -> list[bytes]:
    """The first `count` line-check frames' commands: runs of CMD_NOP."""
    return [bytes([0xA0]) * length for length in UartLink.PROBES[:count]]


READ_NEXTREG_0 = bytes([0xAB, 0, 0, 0])


class LineCheckTest(unittest.TestCase):
    """What the host is handed for the first replies on a newly opened port.

    Measured on the Console 138K through an FT232R on 2026-12-12: bytes were
    handed over more than once, in place: the end of a status line many times
    over, then the first reply again and again until the second arrived. The
    byte streams here are the shapes captured then. The link must not take a
    command's reply from such a stream.
    """

    def start(self, mangle=None) -> PiDebug:
        self.master, slave = pty.openpty()
        tty.setraw(self.master)
        self.model = SlaveModel()
        self.seen: list[bytes] = []
        self.stop = threading.Event()
        threading.Thread(target=board, args=(self.master, self.model, self.stop, mangle, self.seen),
                         daemon=True).start()
        self.link = UartLink(os.ttyname(slave))
        os.close(slave)
        self.addCleanup(os.close, self.master)
        self.addCleanup(self.link.close)
        self.addCleanup(self.stop.set)
        return PiDebug(self.link)

    def only_first(self, shape):
        return lambda number, frame: shape(frame) if number == 1 else frame

    def test_first_reply_repeated_until_the_second_arrives(self) -> None:
        # What 59 of 60 sessions looked like: the last 30 bytes of a status
        # line 28 times, the first reply over and over, then the second reply
        # behind repeats of the first, and from the third on a reply alone.
        frames: list[bytes] = []

        def bench(number: int, frame: bytes) -> bytes:
            frames.append(frame)
            if number == 1:
                return b"  0cb6b680 00666690 ffff001b\r\n" * 28 + frame * 1500
            if number == 2:
                return frames[0] * 19 + frame
            return frame

        debug = self.start(bench)
        self.model.sram[0x100:0x110] = bytes(range(0x40, 0x50))
        self.assertEqual(debug.nextreg(0x00), 0x0A)
        self.assertEqual(debug.read_memory(0x100, 16), bytes(range(0x40, 0x50)))
        self.assertEqual(self.seen[:3], probes(3))
        self.assertEqual(self.link.probes_used, 3)
        self.assertEqual(len(self.seen), 5)

    def test_more_stale_bytes_than_a_reply_could_be(self) -> None:
        # 5,928 bytes of the first reply's repeats came in front of a second
        # reply once. The second probe waits for its own reply behind them.
        frames: list[bytes] = []

        def bench(number: int, frame: bytes) -> bytes:
            frames.append(frame)
            return frames[0] * 1200 + frame if number == 2 else frame * 3 if number == 1 else frame

        debug = self.start(bench)
        self.assertEqual(debug.nextreg(0x00), 0x0A)
        self.assertEqual(self.seen, probes(3) + [READ_NEXTREG_0])

    def test_status_text_before_the_first_reply(self) -> None:
        # The end of a status line the board was sending, then the reply:
        # that reply did not arrive alone, the next does.
        debug = self.start(self.only_first(lambda frame: b"0169a682 ffff001b\r\n" + frame))
        self.assertEqual(debug.nextreg(0x00), 0x0A)
        self.assertEqual(self.seen, probes(2) + [READ_NEXTREG_0])
        self.assertEqual(self.link.probes_used, 2)

    def test_reply_start_handed_over_twice(self) -> None:
        # The shape that read NextREG 00 as 01 with the old reader, and its
        # neighbours: the header and one to three reply bytes, then the whole
        # reply. The first header in the stream is followed by bytes of the
        # second.
        for repeated in (4, 5, 6):
            with self.subTest(repeated=repeated):
                debug = self.start(lambda number, frame: b"5\r\n" * 25 + frame[:repeated] + frame
                                   if number <= 2 else frame)
                self.assertEqual(debug.nextreg(0x00), 0x0A)
                self.assertEqual(self.seen, probes(3) + [READ_NEXTREG_0])

    def test_single_bytes_handed_over_several_times(self) -> None:
        debug = self.start(self.only_first(lambda frame: b"a\r\n" * 19 + frame[:1] * 4 + frame))
        self.assertEqual(debug.nextreg(0x00), 0x0A)

    def test_a_later_piece_of_the_reply_handed_over_twice(self) -> None:
        # No reader could put this one right: the reply is not in the stream
        # in one piece anywhere.
        debug = self.start(self.only_first(lambda frame: frame[:4] + frame[2:4] + frame[4:]))
        self.assertEqual(debug.nextreg(0x00), 0x0A)

    def test_repeats_through_several_replies(self) -> None:
        debug = self.start(lambda number, frame: frame[:2] * 3 + frame if number <= 4 else frame)
        self.model.sram[0x12340:0x12350] = bytes(range(16))
        self.assertEqual(debug.read_memory(0x12340, 16), bytes(range(16)))
        self.assertEqual(self.seen[:5], probes(5))          # four spoiled, the fifth alone
        self.assertEqual(len(self.seen), 6)

    def test_gives_up_when_no_reply_ever_arrives_alone(self) -> None:
        debug = self.start(lambda number, frame: frame[:2] + frame)
        with self.assertRaisesRegex(DebugError, "repeated or stray bytes"):
            debug.nextreg(0x00)
        self.assertEqual(self.seen, probes(len(UartLink.PROBES)))    # the command was never sent
        self.assertFalse(self.link.checked)

    def test_checked_once_for_an_opened_port(self) -> None:
        debug = self.start()
        debug.nextreg(0x00)
        self.assertTrue(self.link.checked)
        before = len(self.seen)
        for register in range(8):
            debug.nextreg(register)
        self.assertEqual(self.seen[before:], [bytes([0xAB, register, 0, 0]) for register in range(8)])

    def test_data_that_looks_like_a_header_is_data(self) -> None:
        # A 16-byte memory read is a 23-byte command, so its reply header is
        # 01 78 17. Those bytes in the data are returned as data.
        data = bytes([0x01, 0x78, 0x17]) * 5 + b"\xaa"
        debug = self.start()
        self.model.sram[0x12340:0x12350] = data
        self.assertEqual(debug.read_memory(0x12340, 16), data)


class SpiLinkTest(unittest.TestCase):
    """host/debug/nexttang_debug/spi.py without a Pi: the ioctl numbers and the
    transfer layout the Linux spidev driver expects."""

    def test_ioctl_numbers_match_linux(self) -> None:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host" / "debug"))
        from nexttang_debug import spi
        # values from linux/spi/spidev.h on 64-bit and 32-bit ARM alike
        self.assertEqual(spi.SPI_IOC_WR_MODE, 0x40016B01)
        self.assertEqual(spi.SPI_IOC_WR_BITS_PER_WORD, 0x40016B03)
        self.assertEqual(spi.SPI_IOC_WR_MAX_SPEED_HZ, 0x40046B04)
        self.assertEqual(spi.spi_ioc_message(1), 0x40206B00)

    def test_transfer_layout(self) -> None:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host" / "debug"))
        from nexttang_debug import spi
        packed = spi.pack_transfer(0x1122334455667788, 0x99AABBCCDDEEFF00, 7, 500_000)
        self.assertEqual(len(packed), spi.TRANSFER_SIZE)
        self.assertEqual(packed[16:20], (7).to_bytes(4, "little"))
        self.assertEqual(packed[20:24], (500_000).to_bytes(4, "little"))
        self.assertEqual(packed[26], 8)   # bits_per_word


if __name__ == "__main__":
    unittest.main()
