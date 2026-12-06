"""How the tools reach the tree: WiFi (TCP, --host) or USB serial (--port).

Both carry the same NightDriver frames (see nightdriver.py). Over USB the
firmware reads them from the serial port it also uses for typed commands; a
frame starts with the byte 0x03, which can't be typed, so the two don't mix.

USB is slower than WiFi: at 115200 baud a frame of N pixels takes
(24 + 3N) * 10 / 115200 seconds, about 35 frames a second for 100 pixels or
12 for 300. That is plenty for mapping, which lights one LED at a time.
"""
from __future__ import annotations

import argparse
import time

from .nightdriver import NightDriverClient, pack_frame

DEFAULT_BAUD = 115200


class SerialClient:
    """Sends frames to the tree over a USB serial port.

    `port` is a name such as COM5 or /dev/ttyUSB0 (or a pyserial URL such as
    loop:// for testing). Close `pio device monitor` first: only one program
    can have the port open at a time.
    """

    def __init__(self, port: str, baud: int = DEFAULT_BAUD, channel: int = 0, reset_wait: float = 2.0):
        self.port, self.baud, self.channel, self.reset_wait = port, baud, channel, reset_wait
        self.ser = None

    def connect(self) -> None:
        try:
            import serial
        except ImportError:
            raise SystemExit("USB streaming needs pyserial: pip install pyserial") from None
        self.close()
        ser = serial.serial_for_url(self.port, baudrate=self.baud, timeout=0, write_timeout=5, do_not_open=True)
        # Holding DTR and RTS low stops most ESP32 boards resetting when the port
        # opens. Some still reset, so wait for the boot messages and throw them away.
        ser.dtr = False
        ser.rts = False
        try:
            ser.open()
        except serial.SerialException as e:
            raise SystemExit(f"could not open {self.port}: {e}\n"
                             "Is the serial monitor still open? Close it and try again.\n"
                             "To list the serial ports: python -m serial.tools.list_ports") from None
        self.ser = ser
        if self.reset_wait:
            time.sleep(self.reset_wait)
        self.ser.reset_input_buffer()

    def send(self, rgb, timestamp: float | None = None) -> None:
        if self.ser is None:
            self.connect()
        self.ser.write(pack_frame(rgb, self.channel, timestamp))
        self.ser.flush()  # wait until it's sent, so frames don't queue up behind each other
        self._drain()

    def _drain(self) -> None:
        """Discard anything the board prints, so its buffer never fills."""
        n = self.ser.in_waiting
        if n:
            self.ser.read(n)

    def close(self) -> None:
        if self.ser is not None:
            try:
                self.ser.close()
            finally:
                self.ser = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.close()


def add_link_args(ap: argparse.ArgumentParser) -> None:
    g = ap.add_argument_group("connection (WiFi or USB)")
    g.add_argument("--host", default="xmastree.local", help="tree's WiFi address (default %(default)s)")
    g.add_argument("--port", help="use USB instead: serial port, e.g. COM5 or /dev/ttyUSB0")
    g.add_argument("--baud", type=int, default=DEFAULT_BAUD, help="USB speed (default %(default)s)")


def open_link(args):
    """A not-yet-connected client for --port (USB) if given, else --host (WiFi)."""
    if getattr(args, "port", None):
        return SerialClient(args.port, args.baud)
    return NightDriverClient(args.host)


def describe(args) -> str:
    return f"USB {args.port}" if getattr(args, "port", None) else args.host
