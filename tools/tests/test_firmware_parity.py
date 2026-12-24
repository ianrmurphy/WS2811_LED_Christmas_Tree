"""Builds the firmware's effects and frame parser on the PC (needs g++) and
checks them against the Python versions."""
import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest

from gen_header import write_headers
from xmastree.effects import EFFECTS
from xmastree.geometry import Tree, synthetic_tree
from xmastree.nightdriver import pack_frame

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "firmware" / "src"
HOST = Path(__file__).resolve().parent / "host"

pytestmark = pytest.mark.skipif(shutil.which("g++") is None, reason="needs g++")

STATELESS = ["RotatingPlane", "CandyCane", "RisingRainbow", "Fire", "Lighthouse",
             "GiftRibbon", "Shockwave", "Scanner", "BringUp", "QuadrantTest",
             "VerticalStripes", "SixSectors", "EightSectors", "PlaneSweep", "Checkerboard", "Orbits"]


@pytest.fixture(scope="module")
def build(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fw")
    tree = Tree(np.round(synthetic_tree(300).xyz, 4))  # headers store 4 decimals
    write_headers(tree, "test", tmp)
    exe = tmp / "effects_dump"
    subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{SRC}", f"-I{tmp}",
                    str(HOST / "effects_dump.cpp"), str(SRC / "effects.cpp"), "-o", str(exe)], check=True)
    parser = tmp / "parser_test"
    subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{SRC}",
                    str(HOST / "parser_test.cpp"), "-o", str(parser)], check=True)
    return tree, exe, parser


def run_effect(exe, index, times):
    out = subprocess.run([str(exe), str(index)] + [str(t) for t in times],
                         capture_output=True, text=True, check=True).stdout
    frames, cur = [], None
    for line in out.splitlines():
        if line.startswith("t "):
            cur = []
            frames.append(cur)
        else:
            cur.append([float(v) for v in line.split()])
    return [np.array(f) for f in frames]


def test_same_effect_list(build):
    _, exe, _ = build
    out = subprocess.run([str(exe), "names"], capture_output=True, text=True, check=True).stdout
    names = [line.split("|") for line in out.splitlines()]
    assert [(n, c == "1") for n, c in names] == [(cls.name, cls.in_cycle) for cls in EFFECTS]


@pytest.mark.parametrize("name", STATELESS)
def test_stateless_effects_match_python(build, name):
    tree, exe, _ = build
    index = [cls.__name__ for cls in EFFECTS].index(name)
    times = [0.0, 1.3, 7.77, 42.5]
    for t, fw in zip(times, run_effect(exe, index, times)):
        py = np.clip(EFFECTS[index](tree).frame(t, 1 / 30), 0, 1)
        assert fw.shape == py.shape
        assert np.abs(fw - py).max() < 0.01, f"{name} differs at t={t}"


@pytest.mark.parametrize("cls", [c for c in EFFECTS if c.__name__ not in STATELESS], ids=lambda c: c.__name__)
def test_stateful_effects_stay_in_range(build, cls):
    tree, exe, _ = build
    index = EFFECTS.index(cls)
    for fw in run_effect(exe, index, [0.5, 3.0, 12.0, 30.0]):
        assert fw.shape == (tree.n, 3)
        assert np.isfinite(fw).all() and fw.min() >= 0 and fw.max() <= 1
        assert fw.max() > 0.05  # something is lit


def run_parser(exe, data: bytes, chunk: int) -> list[str]:
    return subprocess.run([str(exe), str(chunk)], input=data, capture_output=True, check=True).stdout.decode().split("\n")[:-1]


def test_parser_accepts_python_frames_in_any_chunking(build):
    _, _, parser = build
    a = np.zeros((300, 3), np.uint8)
    a[0], a[1], a[2] = (255, 0, 0), (0, 255, 0), (0, 0, 255)
    big = np.full((500, 3), 7, np.uint8)            # more pixels than the buffer holds
    compressed = struct.pack("<IIII", 0x44415645, 5, 900, 0x12345678) + b"\x01\x02\x03\x04\x05"
    stream = (pack_frame(a) + compressed + pack_frame(big) + pack_frame(np.zeros((0, 3), np.uint8))
              + pack_frame(a / 255.0, timestamp=1765000000.25))
    expected = ["frame 300 255 0 0 0 255 0 0 0 255", "frame 300 7 7 7 7 7 7 7 7 7", "frame 0",
                "frame 300 255 0 0 0 255 0 0 0 255", "end"]  # floats 0..1 are scaled to 0..255
    for chunk in (1, 7, 24, 100, 4096):
        assert run_parser(parser, stream, chunk) == expected


def test_parser_rejects_other_commands(build):
    _, _, parser = build
    bad = struct.pack("<HHIQQ", 9, 0, 3, 0, 0) + b"\x00" * 9
    assert run_parser(parser, bad, 64) == ["error"]


# ---------------------------------------------------------------- USB serial
INCLUDE = ROOT / "firmware" / "include"


@pytest.fixture(scope="module")
def serial_exe(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("serial")
    exe = tmp / "serial_test"
    subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{HOST / 'fake_arduino'}",
                    f"-I{SRC}", f"-I{INCLUDE}", str(HOST / "serial_test.cpp"), str(SRC / "serial_cmd.cpp"),
                    str(SRC / "effects.cpp"), "-o", str(exe)], check=True)
    return exe


def firmware_leds() -> int:
    from xmastree.geometry import firmware_led_count
    return firmware_led_count()


def run_serial(exe, data: bytes, chunk: int, gap_ms: int = 1) -> str:
    return subprocess.run([str(exe), str(chunk), str(gap_ms)], input=data, capture_output=True,
                          check=True).stdout.decode()


def frame_of(n: int, first=(1, 2, 3)) -> bytes:
    px = np.full((n, 3), 13, np.uint8)  # 13 is a carriage return: must not end a command line
    px[0] = first
    return pack_frame(px)


def test_serial_frames_and_commands_mix(serial_exe):
    n = firmware_leds()
    data = b"effect 2\r\n" + frame_of(n) + b"brightness 80\n" + frame_of(n, (9, 8, 7)) + b"next\r\n"
    for chunk in (1, 7, 64, 4096):
        out = run_serial(serial_exe, data, chunk)
        assert out.count("[frame") == 2, out
        assert f"[frame {n} 1 2 3]" in out and f"[frame {n} 9 8 7]" in out
        assert "[effect 2]" in out and "brightness 80/255" in out and "[next]" in out
        assert "unknown command" not in out


def test_serial_frame_drops_half_typed_command(serial_exe):
    n = firmware_leds()
    out = run_serial(serial_exe, b"eff" + frame_of(n) + b"wifi\n", 5)
    assert f"[frame {n} 1 2 3]" in out and "[wifi]" in out and "unknown command" not in out


def test_serial_oversized_frame_is_capped(serial_exe):
    n = firmware_leds()
    out = run_serial(serial_exe, frame_of(n + 50) + b"on\n", 33)
    assert f"[frame {n} 1 2 3]" in out and "[power 1]" in out


def test_serial_gives_up_on_a_truncated_frame(serial_exe):
    n = firmware_leds()
    data = frame_of(n)[:40]
    out = run_serial(serial_exe, data + b"wifi\n", 40, gap_ms=600)  # 600 ms silence after the half frame
    assert "[frame" not in out and "[wifi]" in out


def test_serial_client_writes_frames():
    serial = pytest.importorskip("serial")  # noqa: F841
    from xmastree.link import SerialClient
    rgb = np.arange(30, dtype=np.uint8).reshape(10, 3)
    client = SerialClient("loop://", reset_wait=0)
    client.connect()
    try:
        client.ser.write(b"boot noise")  # comes straight back on loop://
        client.send(rgb)                  # drains the noise and its own echo
        assert client.ser.in_waiting == 0
        client.ser.timeout = 1
        client.ser.write(pack_frame(rgb))
        assert client.ser.read(24 + 30) == pack_frame(rgb)
    finally:
        client.close()


def playlist_of(out: str) -> list[int]:
    """Effect numbers in the last playlist printed."""
    block = out.rsplit("playlist ", 1)[1].split("\n")[1:]
    return [int(line.lstrip("> ").split()[0]) for line in block if line.strip() and line.lstrip("> ")[:2].strip().isdigit()]


def test_serial_playlist_command(serial_exe):
    run = lambda text: run_serial(serial_exe, text.encode(), 4096)
    default = [i for i, c in enumerate(EFFECTS) if c.in_cycle]  # every effect except the tests
    assert 12 not in default and 13 not in default
    assert playlist_of(run("playlist\n")) == default
    assert playlist_of(run("playlist 0 2 5-7\n")) == [0, 2, 5, 6, 7]
    assert playlist_of(run("playlist fire, candy cane, 11\n")) == [2, 6, 11]
    assert playlist_of(run("playlist 1 2 3\nplaylist add quadrant, 0\n")) == [0, 1, 2, 3, 13]
    assert playlist_of(run("playlist remove 4-11\n")) == [i for i in default if not 4 <= i <= 11]
    assert playlist_of(run("playlist 3\nplaylist default\n")) == default
    out = run("playlist 99\nplaylist\n")
    assert "isn't an effect number" in out and playlist_of(out) == default
    out = run("playlist nosuch\n")
    assert 'no effect "nosuch"' in out
    out = run(f"playlist remove 0-{len(EFFECTS) - 1}\nplaylist\n")
    assert "at least one effect" in out and playlist_of(out) == default
    out = run("playlist 1 2\nlist\n")
    assert out.count("(not in playlist)") == len(EFFECTS) - 2
