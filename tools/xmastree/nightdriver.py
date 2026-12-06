"""Client for the NightDriver colour-data socket (TCP port 49152).

The same wire format is understood by:
  * stock NightDriverStrip firmware built with COLORDATA_SERVER_ENABLED, and
  * this repo's firmware (firmware/), which shows streamed frames in place of
    its own effects for as long as frames keep arriving.

Frame layout (little-endian), as sent by NightDriverServer:
    uint16  command      3 = WIFI_COMMAND_PIXELDATA64
    uint16  channel      0 = all channels
    uint32  pixel count
    uint64  seconds      } presentation time; 0/0 means "show immediately"
    uint64  microseconds }
    then 3 bytes (R, G, B) per pixel
"""
from __future__ import annotations

import socket
import struct
import time

import numpy as np

PORT = 49152
CMD_PIXELDATA64 = 3
HEADER = struct.Struct("<HHIQQ")


def to_bytes(rgb) -> np.ndarray:
    """Accept (N,3) floats in 0..1 or uint8 and return (N,3) uint8."""
    arr = np.asarray(rgb)
    if arr.dtype != np.uint8:
        arr = np.clip(np.rint(arr * 255.0), 0, 255).astype(np.uint8)
    return arr.reshape(-1, 3)


def pack_frame(rgb, channel: int = 0, timestamp: float | None = None) -> bytes:
    """Build one PIXELDATA64 packet. `timestamp` is a Unix time to show the frame
    at (needs NTP on the device); None shows it immediately."""
    px = to_bytes(rgb)
    if timestamp is None:
        sec, usec = 0, 0
    else:
        sec = int(timestamp)
        usec = int(round((timestamp - sec) * 1_000_000))
    return HEADER.pack(CMD_PIXELDATA64, channel, len(px), sec, usec) + px.tobytes()


class NightDriverClient:
    """Keeps a TCP connection to the tree open and reconnects if it drops."""

    def __init__(self, host: str, port: int = PORT, channel: int = 0, timeout: float = 5.0):
        self.host, self.port, self.channel, self.timeout = host, port, channel, timeout
        self.sock: socket.socket | None = None

    def connect(self) -> None:
        self.close()
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = sock

    def send(self, rgb, timestamp: float | None = None) -> None:
        if self.sock is None:
            self.connect()
        try:
            self.sock.sendall(pack_frame(rgb, self.channel, timestamp))
            self._drain()
        except OSError:
            # one reconnect attempt; let a second failure propagate
            time.sleep(0.5)
            self.connect()
            self.sock.sendall(pack_frame(rgb, self.channel, timestamp))

    def _drain(self) -> None:
        """NightDriverStrip sends status replies; read and discard them so the
        receive buffer never fills up."""
        self.sock.setblocking(False)
        try:
            while self.sock.recv(4096):
                pass
        except (BlockingIOError, InterruptedError):
            pass
        finally:
            self.sock.settimeout(self.timeout)

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            finally:
                self.sock = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.close()
