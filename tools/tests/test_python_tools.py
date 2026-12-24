import socket
import struct
import threading

import numpy as np
import pytest

from csv_tools import nearest_map, read_csv, write_csv
from xmastree.effects import EFFECTS, by_name
from xmastree.geometry import Tree, synthetic_tree
from xmastree.mapping import SimRig, load_views, save_view, solve
from xmastree.nightdriver import NightDriverClient, pack_frame


@pytest.fixture(scope="module")
def tree():
    return synthetic_tree(300)


# ------------------------------------------------------------------ effects
@pytest.mark.parametrize("cls", EFFECTS, ids=lambda c: c.__name__)
def test_effects_produce_valid_frames(tree, cls):
    eff, dt = cls(tree, seed=0), 1 / 30
    lit = 0.0
    for k in range(150):
        f = eff.frame(k * dt, dt)
        assert f.shape == (tree.n, 3)
        assert np.isfinite(f).all() and f.min() >= 0 and f.max() <= 1
        lit = max(lit, f.max())
    assert lit > 0.3


def test_effects_cope_with_a_tiny_tree():
    small = Tree([[0, 0, 0], [0.5, 0, 0.5], [0, 0.2, 1.0]])
    for cls in EFFECTS:
        assert cls(small).frame(1.0, 1 / 30).shape == (3, 3)


def test_by_name():
    assert by_name("candy cane").__name__ == "CandyCane"
    assert by_name("Bring-up Test").__name__ == "BringUp"
    with pytest.raises(KeyError):
        by_name("nope")


# ------------------------------------------------------------------ geometry
def test_coords_round_trip(tmp_path, tree):
    p = tmp_path / "c.csv"
    tree.save(p)
    assert np.allclose(Tree.load(p).xyz, tree.xyz, atol=1e-4)


def test_load_tolerates_matt_style_rows(tmp_path):
    p = tmp_path / "m.csv"
    p.write_text("X,Y,Z\n[0.1, -0.2, 0.3]\n\n0.4,0.5,0.6\n")
    assert np.allclose(Tree.load(p).xyz, [[0.1, -0.2, 0.3], [0.4, 0.5, 0.6]])


# ------------------------------------------------------------------ protocol
def test_pack_frame_layout():
    data = pack_frame(np.array([[1.0, 0.5, 0.0], [0, 0, 1]]), channel=2, timestamp=12.5)
    cmd, chan, count, sec, usec = struct.unpack("<HHIQQ", data[:24])
    assert (cmd, chan, count, sec, usec) == (3, 2, 2, 12, 500000)
    assert data[24:] == bytes([255, 128, 0, 0, 0, 255])


def test_client_sends_frames_to_a_server():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    received = bytearray()

    def serve():
        conn, _ = srv.accept()
        conn.sendall(b"status reply the client should ignore")
        while chunk := conn.recv(65536):
            received.extend(chunk)
        conn.close()

    th = threading.Thread(target=serve)
    th.start()
    frame = np.zeros((300, 3), np.uint8)
    frame[5] = (9, 8, 7)
    with NightDriverClient("127.0.0.1", srv.getsockname()[1]) as c:
        for _ in range(3):
            c.send(frame)
    th.join(5)
    srv.close()
    assert bytes(received) == pack_frame(frame) * 3


# ------------------------------------------------------------------ mapping
def _errors(found: Tree, truth: Tree) -> np.ndarray:
    return np.linalg.norm(found.xyz - truth.normalised().xyz, axis=1)


def test_solve_recovers_a_simulated_tree(tree):
    rig = SimRig(tree, seed=4)
    found, report = solve({a: rig.observe(a) for a in (0, 90, 180, 270)})
    err = _errors(found, tree)
    assert report.outliers > 0  # the simulation includes bad detections to fix
    assert np.median(err) < 0.03
    assert np.percentile(err, 95) < 0.12


def test_mirror_flag_flips_y(tree):
    rig = SimRig(tree, seed=4)
    views = {a: rig.observe(a) for a in (0, 90, 180, 270)}
    plain, _ = solve(views)
    mirrored, _ = solve(views, mirror=True)
    assert np.allclose(plain.y, -mirrored.y) and np.allclose(plain.x, mirrored.x)


def test_capture_and_solve_end_to_end(tmp_path, monkeypatch):
    """Runs map_capture.py in --simulate mode (renders camera images and finds
    the LEDs in them with OpenCV), then the solver."""
    pytest.importorskip("cv2")
    import sys

    import map_capture

    n = 120
    for angle in (0, 90, 180, 270):
        monkeypatch.setattr(sys, "argv", ["map_capture.py", "--simulate", "--leds", str(n),
                                          "--view", str(angle), "--out", str(tmp_path)])
        map_capture.main()
        assert (tmp_path / f"view_{angle}.jpg").exists()
    found, report = solve(load_views(tmp_path))
    assert found.n == n
    assert np.median(_errors(found, synthetic_tree(n))) < 0.05


def test_view_file_round_trip(tmp_path):
    rows = [(0, 10.0, 20.0, 200.0), (2, 30.0, 40.0, 150.0)]
    save_view(tmp_path / "view_0.csv", rows)
    views = load_views(tmp_path)
    assert np.isnan(views[0][1]).all() and views[0][2].tolist() == [30.0, 40.0, 150.0]


# ------------------------------------------------------------------ CSV
def test_csv_round_trip(tmp_path):
    frames = np.random.default_rng(0).integers(0, 256, (4, 10, 3), dtype=np.uint8)
    write_csv(tmp_path / "a.csv", frames)
    assert (tmp_path / "a.csv").read_text().startswith("FRAME_ID,R_0,G_0,B_0,R_1")
    assert np.array_equal(read_csv(tmp_path / "a.csv"), frames)


def test_nearest_map_is_identity_for_the_same_tree(tree):
    assert np.array_equal(nearest_map(tree, tree), np.arange(tree.n))


def test_nearest_map_between_differently_sized_trees():
    big, small = synthetic_tree(500, height=3.2), synthetic_tree(300)
    m = nearest_map(big, small)
    assert m.shape == (300,) and m.min() >= 0 and m.max() < 500
    # LEDs near the bottom of ours should map to LEDs near the bottom of theirs
    assert big.h[m[:20]].max() < 0.15


def test_quadrant_test_lights_front_right_back_left():
    import numpy as np
    from xmastree.effects import QuadrantTest
    from xmastree.geometry import Tree
    # front (-y, towards the camera in view 0), right (+x), back (+y), left (-x)
    tree = Tree(np.array([[0.1, -0.9, 0.5], [0.9, 0.1, 0.5], [-0.1, 0.9, 1.0], [-0.9, -0.1, 1.5]]))
    eff = QuadrantTest(tree)
    colours = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0.7, 0]]
    for phase in range(4):
        out = eff.frame(phase * 2.0 + 1.0, 0.03)
        for i in range(4):
            assert out[i].tolist() == (colours[i] if i == phase else [0, 0, 0])
    assert eff.frame(9.0, 0.03).tolist() == colours  # all four together


def test_solve_keeps_two_strips_apart():
    """Two strips each wound bottom to top: the jump from the top of the first
    to the bottom of the second mustn't be 'fixed' as an outlier."""
    import numpy as np
    from xmastree.geometry import Tree, synthetic_tree
    from xmastree.mapping import SimRig, solve
    a = synthetic_tree(100, turns=5, seed=1).xyz
    b = synthetic_tree(100, turns=5, seed=2).xyz * [-1, -1, 1]
    true = Tree(np.vstack([a, b]))
    views = {ang: SimRig(true, seed=4).observe(ang) for ang in (0, 90, 180, 270)}
    split, _ = solve(views, strips=[100, 100])
    joined, _ = solve(views)
    ref = true.normalised().xyz

    def err(t, idx):
        return float(np.median(np.linalg.norm(t.xyz[idx] - ref[idx], axis=1)))

    ends = list(range(95, 105))  # either side of the join
    assert err(split, ends) < 0.15
    assert err(split, ends) <= err(joined, ends)


def test_pad_tree_adds_placeholders_on_the_same_cone():
    import numpy as np
    from xmastree.geometry import pad_tree, synthetic_tree
    mapped = synthetic_tree(100, height=4.0, turns=5)
    padded = pad_tree(mapped, 160)
    assert padded.n == 160
    assert np.allclose(padded.xyz[:100], mapped.xyz)
    extra = padded.xyz[100:]
    assert extra[:, 2].min() >= -0.01 and extra[:, 2].max() <= mapped.zmax + 0.05
    assert np.hypot(extra[:, 0], extra[:, 1]).max() < 1.3
    assert pad_tree(mapped, 100) is mapped


def test_gen_header_pads_to_led_count(tmp_path):
    import subprocess
    import sys
    from pathlib import Path
    from xmastree.geometry import synthetic_tree
    tools = Path(__file__).resolve().parents[1]
    csv = tmp_path / "t.csv"
    synthetic_tree(30).save(csv)
    out = subprocess.run([sys.executable, str(tools / "gen_header.py"), str(csv), "--leds", "50",
                          "--out-dir", str(tmp_path)], capture_output=True, text=True, check=True).stdout
    assert "placeholder" in out
    assert "#define TREE_NUM_LEDS 50" in (tmp_path / "tree_coords.h").read_text()
    r = subprocess.run([sys.executable, str(tools / "gen_header.py"), str(csv), "--leds", "20",
                        "--out-dir", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 1 and "set up for 20" in r.stderr
