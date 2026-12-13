"""The debug UART link to rtl/debug/nexttang_pi_debug_uart_link.vhd.

A command goes out as the letter X, its length (0 for 256) and its bytes; the
board answers 0x01, x, the same length and the bytes its Pi debug slave
clocked back. Status lines the board was sending before the first frame may
still arrive, so the reader skips everything up to that header. Standard
library only: termios sets the port to raw 8N1.

The first replies after the port is opened cannot be trusted as they stand.
Through the bench's FT232R adapter, opening the port left the host being
handed the last packet again and again: the end of a stale status line, then
the first reply, hundreds of kilobytes a second, until the next reply arrived
(Console 138K, 2026-12-12; docs/debugger.md has the figures). The adapter
hands bytes over one or two at a time, so a packet can hold any part of a
reply. A repeated first part puts a second header inside what looks like the
first one's data; a repeated middle part leaves no whole copy of the reply
anywhere; a last part repeated without end leaves no end to count back from.
No reader can undo that. So before the first command on a newly opened port
the link sends runs of the debug slave's no-operation command, each of a
different length so that its reply cannot be taken for a repeat of the one
before, until a reply arrives alone: nothing in front of it and nothing for
40 ms after it. With the port kept open the repeats were not seen, so this
is done once.

The device may also be "tcp:HOST:PORT": the same byte stream carried over the
network by a relay that holds the serial line (Project Slipstream's linkd).
"""

from __future__ import annotations

import os
import select
import socket
import termios
import time

from .protocol import CMD_NOP, DebugError

BAUD_RATES = {115200: termios.B115200, 230400: termios.B230400, 460800: termios.B460800,
              921600: termios.B921600}


class UartLink:
    # A reply arrived alone if nothing follows it for this long: an FT232
    # hands over what it holds at least every 16 ms.
    SILENCE_SECONDS = 0.04
    # Lengths of the runs of CMD_NOP sent to check the line, one after the
    # other. None is 4, the length of most commands, so a late probe reply
    # cannot be taken for a command's.
    PROBES = (2, 3, 5, 6, 7, 8, 9, 10)

    def __init__(self, device: str, baud: int = 115200, timeout: float = 1.0) -> None:
        self.timeout = timeout
        self.pending = bytearray()
        self.checked = False            # the line check has passed on this port
        self.probes_used = 0            # how many replies it took
        self.socket: socket.socket | None = None
        if device.startswith("tcp:"):
            host, _, port = device[4:].rpartition(":")
            self.socket = socket.create_connection((host, int(port)), timeout=timeout)
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.socket.setblocking(False)
            self.fd = self.socket.fileno()
            self.checked = True         # the relay reaches the board over SPI: no serial port is opened
            return
        self.fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        attributes = termios.tcgetattr(self.fd)
        attributes[0] = 0                                   # iflag
        attributes[1] = 0                                   # oflag
        attributes[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attributes[3] = 0                                   # lflag
        attributes[4] = attributes[5] = BAUD_RATES[baud]
        termios.tcsetattr(self.fd, termios.TCSANOW, attributes)
        termios.tcflush(self.fd, termios.TCIOFLUSH)

    def close(self) -> None:
        if self.socket is not None:
            self.socket.close()
        else:
            os.close(self.fd)

    def _drop_input(self) -> None:
        """Forget what has arrived and not been read."""
        if self.socket is None:
            termios.tcflush(self.fd, termios.TCIFLUSH)
            return
        # over the network the relay may still be sending what the board said a
        # moment ago: give it a moment, then take whatever is there
        while select.select([self.fd], [], [], 0.02)[0]:
            if not os.read(self.fd, 4096):
                raise DebugError("the relay closed the line")

    def __enter__(self) -> "UartLink":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _read_some(self, deadline: float) -> None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise DebugError("no reply from the board (is the debugger core loaded?)")
        ready, _, _ = select.select([self.fd], [], [], remaining)
        if ready:
            self.pending += os.read(self.fd, 4096)

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        deadline = time.monotonic() + self.timeout
        while view:
            try:
                view = view[os.write(self.fd, view):]
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise DebugError("the debug UART would not take the frame")
                select.select([], [self.fd], [], 0.05)

    def read_reply(self, header: bytes, length: int) -> bytes:
        """The bytes after the next header, skipping status text before it."""
        deadline = time.monotonic() + self.timeout
        while True:
            at = self.pending.find(header)
            if at >= 0 and len(self.pending) >= at + len(header) + length:
                start = at + len(header)
                reply = bytes(self.pending[start:start + length])
                del self.pending[:start + length]
                return reply
            self._read_some(deadline)

    def check_line(self) -> None:
        """Once after opening: wait until a reply arrives alone (see the top of this file)."""
        if self.checked:
            return
        for used, length in enumerate(self.PROBES, 1):
            self.probes_used = used
            header = bytes([0x01, ord("x"), length])
            size = len(header) + length
            self.pending.clear()
            self._drop_input()
            self.write(b"X" + bytes([length]) + bytes([CMD_NOP]) * length)
            deadline = time.monotonic() + self.timeout
            while True:
                at = self.pending.find(header)
                if at >= 0 and len(self.pending) >= at + size:
                    break
                self._read_some(deadline)
            # This probe's reply is in. With anything in front of it or after
            # it the host is still being handed stale or repeated bytes, and
            # the next probe is sent at once: its reply is what ends them.
            if at == 0 and len(self.pending) == size and \
                    not select.select([self.fd], [], [], self.SILENCE_SECONDS)[0]:
                self.pending.clear()
                self.checked = True
                return
        self.pending.clear()
        raise DebugError(f"the debug UART handed over repeated or stray bytes with each of {len(self.PROBES)} "
                         "replies, so no reply can be trusted (try another USB serial adapter)")

    def exchange(self, sent: bytes) -> bytes:
        if not 1 <= len(sent) <= 256:
            raise ValueError("a command is 1 to 256 bytes")
        self.check_line()
        length = len(sent) & 0xFF
        self.pending.clear()
        self._drop_input()
        self.write(b"X" + bytes([length]) + sent)
        deadline = time.monotonic() + self.timeout
        header = bytes([0x01, ord("x"), length])
        while True:
            at = self.pending.find(header)
            if at >= 0 and len(self.pending) >= at + 3 + len(sent):
                reply = bytes(self.pending[at + 3:at + 3 + len(sent)])
                del self.pending[:at + 3 + len(sent)]
                return reply
            self._read_some(deadline)
