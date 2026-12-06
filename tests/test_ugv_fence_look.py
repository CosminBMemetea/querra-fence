"""The patrol forest in a real fence conductor (sim/gen_forest.py --fence-look, UGV_FENCE_LOOK): the classic world
stays as it was, a thin-wire world gets the supersampled camera, and the relay's fast averaging gives the dataset's
frames (tools/supersample.py)."""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gen_forest  # noqa: E402
import gen_world  # noqa: E402


@pytest.fixture
def forest(tmp_path, monkeypatch):
    """Runs gen_forest's CLI into tmp_path; returns (meta, world SDF, robot SDF)."""
    monkeypatch.setattr(gen_forest, "OUT", str(tmp_path / "forest.sdf"))
    monkeypatch.setattr(gen_forest, "META", str(tmp_path / "forest_meta.json"))
    monkeypatch.setattr(gen_forest, "GROUND_OBJ", str(tmp_path / "ground" / "meshes" / "ground.obj"))
    monkeypatch.setattr(gen_forest, "ROBOT_SDF", str(tmp_path / "robot" / "model.sdf"))
    monkeypatch.setattr(gen_world, "FENCE_LOOK", "classic")
    monkeypatch.delenv("UGV_FENCE_LOOK", raising=False)
    monkeypatch.delenv("UGV_SUPERSAMPLE", raising=False)
    os.makedirs(tmp_path / "ground" / "meshes")

    def run(*argv, env=None):
        for k, v in (env or {}).items():
            monkeypatch.setenv(k, v)
        gen_forest.cli(list(argv))
        return (json.load(open(gen_forest.META)), open(gen_forest.OUT).read(), open(gen_forest.ROBOT_SDF).read())
    return run


def test_classic_by_default(forest):
    meta, world, robot = forest()
    assert meta["fence_look"] == "classic" and meta["camera_supersample"] == 1
    assert "<width>640</width><height>400</height>" in robot
    assert "<radius>0.0180</radius>" in world or "<radius>0.018</radius>" in world


@pytest.mark.parametrize("how", ["flag", "env"])
def test_steel_wire_gets_the_supersampled_camera(forest, how):
    meta, world, robot = forest("--fence-look", "steel") if how == "flag" else forest(env={"UGV_FENCE_LOOK": "steel"})
    assert meta["fence_look"] == "steel" and meta["camera_supersample"] == 3
    assert meta["robot"]["camera"]["width"] == 640                     # what the relay delivers, after averaging
    assert "<width>1920</width><height>1200</height>" in robot
    assert gen_world.WIRE not in world and gen_world.WIRE_DEAD not in world


def test_supersampling_can_be_set(forest):
    meta, _, robot = forest("--fence-look", "polywire", "--supersample", "2")
    assert meta["camera_supersample"] == 2 and "<width>1280</width><height>800</height>" in robot
    with pytest.raises(SystemExit):
        forest("--fence-look", "barbed")


def test_main_keeps_the_look_a_dataset_set(forest, monkeypatch, tmp_path):
    """tools/make_ground_dataset.py sets gen_world.FENCE_LOOK and calls main() without a look."""
    monkeypatch.setattr(gen_world, "FENCE_LOOK", "polyrope")
    gen_forest.main()
    assert json.load(open(gen_forest.META))["fence_look"] == "polyrope"


def test_the_live_averaging_matches_the_datasets():
    np = pytest.importorskip("numpy")
    from supersample import downsample, downsample_live
    for k in (2, 3, 4):
        a = np.random.default_rng(k).integers(0, 256, (40 * k, 64 * k, 3), dtype=np.uint8)
        assert np.abs(downsample(a, k).astype(int) - downsample_live(a, k).astype(int)).max() <= 1
    a = np.full((12, 12, 3), 60, np.uint8)
    a[:, 5] = 230                                     # a 1 px wire at 3x: a faint line, as in training
    assert (downsample_live(a, 3) == downsample(a, 3)).all() and downsample_live(a, 3)[0, 1, 0] > 60
