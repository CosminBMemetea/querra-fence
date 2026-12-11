"""The simulator's fence looks (sim/gen_world.py) and the supersampled camera's averaging (tools/make_ground_dataset.py):
the classic look stays exactly what every model so far was trained on, the real looks are real sizes, and a wire
thinner than a pixel becomes a faint line, not nothing."""
import os
import re
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim"))
import geo  # noqa: E402
import gen_world  # noqa: E402


@pytest.fixture
def look(monkeypatch):
    def use(name):
        monkeypatch.setattr(gen_world, "FENCE_LOOK", name)
        return gen_world.build_fence(geo.Fence(geo.load_config(os.path.join(ROOT, "forest.json")))).xml()
    return use


def radii(xml):
    return [float(r) for r in re.findall(r"<cylinder><radius>([\d.]+)</radius>", xml)]


def test_classic_is_the_trained_look(look):
    xml = look("classic")
    assert 0.018 in radii(xml)                                         # 3.6 cm rods
    assert "<emissive>0.550 0.420 0.050 1</emissive>" in xml           # glowing yellow, live strands
    assert gen_world.WIRE_DEAD in xml                                  # grey strands without current after a break


@pytest.mark.parametrize("name, size", [("steel", 0.0013), ("polywire", 0.0015), ("polyrope", 0.003)])
def test_real_wire_is_its_real_size_and_does_not_glow(look, name, size):
    xml = look(name)
    thin = [r for r in radii(xml) if r < 0.01]
    assert thin and set(thin) == {size}
    assert gen_world.WIRE not in xml and gen_world.WIRE_DEAD not in xml    # one colour, live or dead


def test_tape_is_a_ribbon_on_edge(look):
    xml = look("polytape")
    tapes = re.findall(r"<box><size>[\d.]+ 0\.002 0\.040</size></box>", xml)
    assert len(tapes) > 100 and gen_world.WIRE not in xml


def test_every_look_has_the_same_strands(look):
    """Only the drawing changes: the same number of conductor pieces (and so the same labels) in every look."""
    n = {name: look(name).count("<visual") for name in gen_world.FENCE_LOOKS}
    assert len(set(n.values())) == 1


# ------------------------------------------------------------------ supersampling

@pytest.fixture(scope="module")
def mg():
    np = pytest.importorskip("numpy")
    for m in ("gz", "gz.transport13", "gz.msgs10", "gz.msgs10.image_pb2", "gz.msgs10.pose_pb2", "gz.msgs10.boolean_pb2"):
        sys.modules.setdefault(m, types.SimpleNamespace(Node=object, Image=object, Pose=object, Boolean=object))
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import make_ground_dataset
    return make_ground_dataset, np


def test_a_wire_thinner_than_a_pixel_becomes_a_faint_line(mg):
    m, np = mg
    a = np.full((40, 40, 3), 60, np.uint8)
    a[:, 17] = 230                                                     # 1 px of 4: a quarter of the light
    d = m.downsample(a, 4)
    assert d.shape == (10, 10, 3)
    assert d[0, 4, 0] == 132 and d[0, 3, 0] == 60 and d[0, 5, 0] == 60    # averaged in linear light, not 102 in sRGB


def test_flat_areas_do_not_change(mg):
    m, np = mg
    assert (m.downsample(np.full((9, 9, 3), 123, np.uint8), 3) == 123).all()


def test_the_supersampled_camera_sends_fewer_frames(mg):
    """At 30 per second the 4x frames (12 MB) piled up faster than Python read them and filled memory and swap."""
    m, _ = mg
    assert m.cam_rate(1) == 30
    assert all(m.cam_rate(k) * (m.W * k) * (m.H * k) * 3 <= 50e6 for k in (2, 3, 4))   # about 40 MB/s
    assert "<update_rate>6</update_rate>" in m.cam_xml(3) and "<width>1920</width>" in m.cam_xml(3)


# ------------------------------------------------------------------ the drone's dataset tool (tools/make_dataset.py)

@pytest.fixture
def drone_fence(mg, monkeypatch):
    """The drone dataset's fence (its own builder, with dead-wire colours and break shapes) for one random farm."""
    md = sys.modules["make_dataset"]
    cfg, _ = md.random_layout(161)

    def use(name):
        monkeypatch.setattr(gen_world, "FENCE_LOOK", name)
        return md.build_fence_v2(geo.Fence(cfg), cfg["_render"]).xml()
    return use


def test_the_drone_fence_keeps_its_look_in_classic(drone_fence):
    xml = drone_fence("classic")
    assert {0.018, 0.012} <= set(radii(xml))                           # strands and the gate wire as before
    assert "<emissive>0.550 0.420 0.050 1</emissive>" in xml


@pytest.mark.parametrize("name, size", [("steel", 0.0013), ("polywire", 0.0015), ("polyrope", 0.003)])
def test_the_drone_fence_draws_real_wire(drone_fence, name, size):
    xml = drone_fence(name)
    assert set(r for r in radii(xml) if r < 0.01) == {size}             # strands, broken pieces and the gate wire
    assert 0.018 not in radii(xml) and gen_world.WIRE not in xml and gen_world.WIRE_DEAD not in xml


def test_the_drone_fence_has_the_same_strands_in_every_look(drone_fence):
    assert len({drone_fence(name).count("<visual") for name in gen_world.FENCE_LOOKS}) == 1


def test_the_drone_camera_supersamples(mg):
    m, np = mg
    md = sys.modules["make_dataset"]
    assert md.CAM_XML == md.cam_xml(1) and "<width>640</width>" in md.CAM_XML and "<update_rate>30</update_rate>" in md.CAM_XML
    assert "<width>1920</width><height>1200</height>" in md.cam_xml(3) and "<update_rate>6</update_rate>" in md.cam_xml(3)
    fr = md.Frames(2)
    raw = np.full((md.H * 2, md.W * 2, 3), 60, np.uint8)
    raw[:, 9] = 230                                                    # 1 px of 2 at the 2x size
    fr.cb(types.SimpleNamespace(width=md.W * 2, height=md.H * 2, step=md.W * 2 * 3, data=raw.tobytes()))
    fr.cb(types.SimpleNamespace(width=md.W, height=md.H, step=md.W * 3, data=b""))   # a frame of the wrong size: ignored
    img = fr.wait_new(0, k=1, timeout=0.1)
    assert img.shape == (md.H, md.W, 3) and img[0, 4, 0] > 150 and img[0, 5, 0] == 60


def test_a_wider_ground_camera_keeps_the_labels_and_slows_its_frames(mg, monkeypatch):
    """--width: the same lens with more pixels. Labels are in fractions of the frame, so they must not move; the
    larger frames come fewer per second, colour and depth."""
    m, np = mg
    pts = np.array([[3.0, 0.4, 0.9], [3.0, 0.2, 0.5], [3.2, -0.1, 0.2]])
    objs = [("post", pts, 0.0)]
    R, c = np.eye(3), np.array([0.0, 0.0, 0.7])
    small = m.labels_for(objs, c, R, None)
    monkeypatch.setattr(m, "W", m.W); monkeypatch.setattr(m, "H", m.H)
    monkeypatch.setattr(m, "FX", m.FX); monkeypatch.setattr(m, "SCALE", m.SCALE)
    m.set_width(1920)
    assert (m.W, m.H, m.SCALE) == (1920, 1200, 3.0)
    big = m.labels_for(objs, c, R, None)
    assert small and len(big) == len(small) and np.allclose(big[0][1:], small[0][1:], atol=0.002)
    xml = m.cam_xml(2)
    assert "<width>3840</width>" in xml and "<update_rate>2</update_rate>" in xml        # colour: 3840x2400, 55 MB/s
    assert "<update_rate>6</update_rate><topic>/ds_cam/depth" in xml                    # depth: 1920x1200 floats


# ------------------------------------------------------------------ negatives for wire_break (--breaks, --corner-share)

def test_breaks_zero_gives_a_farm_without_broken_wire(mg, monkeypatch):
    """--breaks 0: no broken wire, the other faults stay, and the farm itself (fence, posts, herd) is the same as
    with the style's breaks, since the number is drawn either way."""
    md = sys.modules["make_dataset"]
    monkeypatch.setitem(md.STYLE, "v", "v4")
    with_breaks, _ = md.random_layout(364)
    monkeypatch.setitem(md.STYLE, "breaks", 0)
    without, _ = md.random_layout(364)
    kinds = [f["type"] for f in without["faults"]]
    assert "wire_break" not in kinds and {"post_down", "branch_short"} <= set(kinds)
    assert "wire_break" in [f["type"] for f in with_breaks["faults"]]
    assert without["fence"] == with_breaks["fence"] and without["_render"]["break_styles"] == {}


def test_corner_share_puts_flight_poses_near_corners(mg, monkeypatch):
    md = sys.modules["make_dataset"]
    import random as rnd_mod
    monkeypatch.setitem(md.STYLE, "v", "v4")
    cfg, _ = md.random_layout(364)
    f = geo.Fence(cfg)

    def near_share(share):
        monkeypatch.setitem(md.STYLE, "corner", share)
        rnd = rnd_mod.Random(0)
        poses = [md.flight_pose(rnd, f, cfg) for _ in range(300)]
        return sum(min(((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 for cx, cy in f.poly) < 12 for x, y, *_ in poses) / 300
    assert near_share(0.9) == pytest.approx(0.9, abs=0.06) and near_share(0.0) == 0.0


# ------------------------------------------------------------------ tall grass and harder fallen posts (--tall-grass)

def test_tall_grass_changes_only_the_fallen_posts(mg, monkeypatch):
    """--tall-grass draws from its own sequence: the same farm, fence, herd and faults, the fallen posts with a fall
    direction, a weathering and a grass cover."""
    md = sys.modules["make_dataset"]
    monkeypatch.setitem(md.STYLE, "v", "v4")
    monkeypatch.setitem(md.STYLE, "post_tilt", [(18, 28), (80, 90)])
    plain, _ = md.random_layout(442)
    monkeypatch.setitem(md.STYLE, "tall", True)
    tall, _ = md.random_layout(442)
    assert tall["fence"] == plain["fence"] and tall["herd"] == plain["herd"]
    strip = lambda ft: {k: v for k, v in ft.items() if k not in ("fall_deg", "weather", "cover")}  # noqa: E731
    assert [strip(ft) for ft in tall["faults"]] == plain["faults"]
    down = [ft for ft in tall["faults"] if ft["type"] == "post_down"]
    assert down and all({"fall_deg", "weather", "cover"} <= set(ft) and 0.2 <= ft["cover"] <= 1 for ft in down)
    assert tall["_render"]["tall"] and "tall" not in plain["_render"]
    assert all(abs(ft["fall_deg"]) <= 30 for ft in down if ft["tilt_deg"] < 69)     # leaning: still leans out


def test_a_fallen_post_falls_where_its_fault_says():
    cfg = geo.load_config(os.path.join(ROOT, "forest.json"))
    k = 5
    straight = geo.Fence(dict(cfg, faults=[{"id": "P0", "type": "post_down", "post": k, "tilt_deg": 90}]))
    turned = geo.Fence(dict(cfg, faults=[{"id": "P0", "type": "post_down", "post": k, "tilt_deg": 90, "fall_deg": 90}]))
    p, q = straight.posts[k], turned.posts[k]
    assert "fall" not in p                                             # no fall_deg: as every world before
    top_p, top_q = gen_world.post_top(p, 1.0), gen_world.post_top(q, 1.0)
    out = (top_p[0] - p["x"], top_p[1] - p["y"])
    side = (top_q[0] - q["x"], top_q[1] - q["y"])
    assert abs(out[0] * side[0] + out[1] * side[1]) < 1e-9             # turned 90 degrees from straight out
    assert turned.attach(k, 0)[:2] != straight.attach(k, 0)[:2]        # the wire follows the post


def test_a_post_lying_flat_shows_its_foot(monkeypatch):
    monkeypatch.setattr(gen_world, "POST_LOOK", "concrete")
    cfg = geo.load_config(os.path.join(ROOT, "forest.json"))
    p = geo.Fence(dict(cfg, faults=[{"id": "P0", "type": "post_down", "post": 5, "tilt_deg": 90}])).posts[5]
    plain, footed = gen_world.Visuals(), gen_world.Visuals()
    gen_world.draw_post(plain, p)
    soil = gen_world.mat(0.3, 0.26, 0.21)
    gen_world.draw_post(footed, p, gen_world.mat(0.7, 0.68, 0.62), 0.45, soil)
    assert len(footed.items) == len(plain.items) + 1 and soil in footed.xml()
    again = gen_world.Visuals()
    gen_world.draw_post(again, p, None, 0.0, None)
    assert again.xml() == plain.xml()                                  # the defaults draw what they always drew


def test_grass_in_front_hides_a_fallen_post(mg):
    """A fallen post is boxed by the part the depth image shows, and not at all when less than a third shows."""
    md = sys.modules["make_dataset"]
    np = mg[1]
    pts = md.rod((10.0, -0.8, 0.05), (10.0, 0.8, 0.05), 0.07)          # a post lying across the view, 10 m ahead
    obj = [("fallen_post", pts, 0.5, 0.1, True)]
    c, R = np.array([0.0, 0.0, 3.0]), md.rot(0.0, 0.29, 0.0)
    _, _, _, dist = md.project(pts, c, R)
    clear = np.full((md.H, md.W), 50.0, np.float32)                     # only ground far behind
    full = md.labels_for(obj, c, R, clear)
    assert full and full == md.labels_for(obj, c, R)                    # nothing in front: the same box as without depth
    grass = clear.copy()
    u, v, _, _ = md.project(pts, c, R)
    left = u < md.W / 2
    grass[v[left].astype(int).min() - 2:v[left].astype(int).max() + 3, :md.W // 2] = dist.min() - 1.0   # its left half
    half = md.labels_for(obj, c, R, grass)
    assert half and half[0][3] < 0.7 * full[0][3]                       # boxed by the right half only
    grass[:, :] = dist.min() - 1.0
    assert md.labels_for(obj, c, R, grass) == []                        # all hidden: no box
    own = np.full((md.H, md.W), dist.min(), np.float32)                 # the post's own near face
    assert md.labels_for(obj, c, R, own) == full


def test_the_ground_tool_reads_the_drone_posts(mg):
    """make_ground_dataset reuses make_dataset.ground_truth, whose posts carry their thickness (and, with --tall-grass,
    whether grass can hide them): its labels must read those longer entries."""
    m, np = mg
    pts = np.array([[3.0, 0.4, 0.9], [3.0, 0.2, 0.5], [3.2, -0.1, 0.2]])
    objs = [("post", pts, 0.0, 0.1), ("fallen_post", pts, 0.0, 0.1, True)]
    assert len(m.labels_for(objs, np.array([0.0, 0.0, 0.7]), np.eye(3), None)) == 2
