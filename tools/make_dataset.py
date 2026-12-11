"""Auto-labelled YOLO dataset from the Gazebo pasture (ground truth from geo.py / gen_world.py).

For each random farm layout (fence polygon, faults, herd, light, ground colour) it writes a world
with a free-flying copy of the drone's inspection camera (640x400, hfov 1.204 rad), starts a
headless Gazebo, moves the camera to random drone-like poses (altitude, pitch, yaw, small roll),
grabs the rendered frame and projects the known 3D geometry into it to write YOLO labels.

Classes: 0 post, 1 wire, 2 wire_break, 3 fallen_post, 4 branch, 5 cow, 6 sheep
Run with tools/make_dataset.sh (Gazebo Python env). Output: $QF_DATASET (default ~/querra-data/fence_yolo)
--look rich renders the rich world (sky, textured grass, hills) with a random sun, fill light and grass tint.
Occlusion is ignored (a post behind a tree keeps its box); boxes come from dense 3D samples.
--fence-look steel|polywire|polyrope|polytape draws the strands as real conductors at their real size instead of the
classic 3.6 cm glowing yellow rods (sim/gen_world.py FENCE_LOOKS); a comma-separated list gives the layouts one look each,
in turn. The layouts, poses and labels stay the same. --supersample K renders the camera K times wider and taller and
averages it back down in linear light (tools/supersample.py), so a wire thinner than a pixel shows as a faint line.
--no-wire-labels steel,polywire: layouts drawn in these looks get no wire or wire_break boxes. From the flight a 2.5 mm
wire is a tenth of a pixel: a label on it would teach the model to box, or to break, a wire it cannot see.
--breaks N puts N broken wires on each farm instead of the style's 2-4 (0: farms with no broken wire, negatives for
wire_break); fallen posts and branches stay. --corner-share P places that share of the v4 flight poses within 12 m of a
fence corner (the measured flights: 48%), where the strands of two spans line up and look like one.
The real site (the owner's footage of 2026-12-08), all off by default so earlier datasets stay byte-identical:
--post-look concrete|stepin_white|stepin_dark draws those posts (sim/gen_world.py POST_LOOKS, labelled from the same
shapes; a comma-separated list gives the layouts one each, in turn); --post-tilt 18-28,80-90 leans fallen posts or lays
them flat instead of 62 degrees; --winter (with --look rich) is overcast, frost on dry grass (tools/make_textures.py
--frost), flat to the horizon, bare trees and bushes, few animals; --low-share P flies that share of the poses 3-9 m up
with the camera 5-20 degrees down along the fence, almost half of them toward a fault 3-14 m ahead; --label-max-m 12
labels no fence part farther (animals at any distance), as docs/labelling.md asks of real frames; --fallen-posts N puts N fallen posts on each farm.
A post thinner than wood (concrete, step-in) is labelled only while it is at least a pixel thick in the image.
--tall-grass (with --winter) grows tall dry grass, 30-80 cm, in a strip along the fence, in patches over the fields and
over each fallen post, as on the owner's footage. Fallen posts then fall at an angle to the fence, weathered to the low
contrast of the real ones, and a concrete post lying flat shows the foot that was in the ground. A depth camera beside
the colour one tells which parts of a fallen post the grass hides: it is boxed by the part that shows, and not at all
when less than a third of it does. Occlusion still counts for fallen posts only.
"""
import argparse
import copy
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import threading
import time
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim"))
import geo  # noqa: E402
import gen_world  # noqa: E402
import bare_plants  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
from supersample import cam_rate, downsample, rgb  # noqa: E402

# World look (--look, or GARDIAN_DATASET_LOOK). "classic" (default) is the flat-green world model-v0.1..v0.3 were trained
# on; its light and ground are randomised by exact-string edits of the generated XML, so old datasets stay reproducible.
# "rich" randomises the sun, the sky fill, the ambient light and the grass tint through gen_world's templates (v0.4).
gen_world.LOOK = os.environ.get("GARDIAN_DATASET_LOOK", "classic")
RICH_TEMPLATES = (gen_world.SCENE_RICH, gen_world.SUN_RICH, gen_world.GROUND_TINT, gen_world.GROUND_MESH)

from gz.transport13 import Node  # noqa: E402
from gz.msgs10.image_pb2 import Image  # noqa: E402
from gz.msgs10.pose_pb2 import Pose  # noqa: E402
from gz.msgs10.boolean_pb2 import Boolean  # noqa: E402

BASE_CONFIG = geo.load_config
CLASSES = ["post", "wire", "wire_break", "fallen_post", "branch", "cow", "sheep"]
W, H, HFOV = 640, 400, 1.204
FX = (W / 2) / math.tan(HFOV / 2)
WORLD = "pasture"


# ---------------------------------------------------------------- layouts
STYLE = {"v": "v1", "mission": False, "refly": 0.2, "flight": 0.7, "breaks": None, "corner": None,
         "post_tilt": None, "winter": False, "low": 0.0, "label_max_m": 70.0, "fallen": None, "tall": False}
# v4 flight poses come from ml/flight_poses.json: offset, heading against the route, camera pitch (55 deg minus the body
# pitch), roll and distance to the nearest corner, measured in PX4 SITL logs of mission flights
# (tools/flight_poses_from_ulog.py). A share of the frames fly the route the other way round.
FLIGHT_POSES = os.path.join(ROOT, "ml", "flight_poses.json")
FLIGHT = {"reverse": 0.1, "route_offset_m": 2.5}
DEAD_COLOURS = {"grey": (0.35, 0.33, 0.30), "live": None, "dull": (0.62, 0.58, 0.45), "dark": (0.22, 0.22, 0.22)}


def break_rods(a, b, style):
    """Rods of a broken strand between attach points a and b (the same geometry in the world and the labels)."""
    def at(p0, p1, t, z):
        return (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, z)
    out = []
    if style == "hang":       # both ends hang down to the ground (v1)
        for (p0, p1, frac) in ((a, b, 0.32), (b, a, 0.38)):
            mid = at(p0, p1, 0.12, p0[2] * 0.35)
            out += [(p0, mid), (mid, at(p0, p1, frac, 0.02))]
    elif style == "ground":   # snapped wire lying along the fence line on the grass
        for (p0, p1, frac) in ((a, b, 0.45), (b, a, 0.48)):
            g = at(p0, p1, 0.06, 0.02)
            out += [(p0, g), (g, at(p0, p1, frac, 0.02))]
    else:                     # one_end: still tied at one post, the loose end drags on the ground past mid-span
        g = at(a, b, 0.7, 0.03)
        out += [(a, at(a, b, 0.35, a[2] * 0.5)), (at(a, b, 0.35, a[2] * 0.5), g)]
        out += [(b, at(b, a, 0.08, 0.02))]
    return out


def build_fence_v2(fence, render, gate_open=False):
    """gen_world.build_fence with a configurable dead-wire colour and break style. In a real-conductor fence look
    (gen_world.FENCE_LOOK) the strands, dead or not, are drawn by gen_world.strand in that look."""
    v = gen_world.Visuals()
    classic = gen_world.FENCE_LOOK == "classic"

    def wire(p0, p1, r, m):
        if classic:
            v.rod(p0, p1, r, m)
        else:
            gen_world.strand(v, p0, p1, r=r)
    P = fence.posts
    WIRE, DEAD = gen_world.WIRE, gen_world.WIRE_DEAD
    if render.get("dead") in DEAD_COLOURS:
        c = DEAD_COLOURS[render["dead"]]
        DEAD = WIRE if c is None else gen_world.mat(*c)
    fallen = fallen_faults(fence) if render.get("tall") else {}
    for i, p in enumerate(P):
        if i in fallen:                 # --tall-grass: weathered, at an angle, the foot out of the ground
            m, foot, foot_m = fallen_look(p, fallen[i])
            gen_world.draw_post(v, p, m, foot, foot_m)
        else:
            gen_world.draw_post(v, p)
    broken_seg = {seg: st for (seg, st) in fence.broken}
    styles = render.get("break_styles", {})
    for k in range(len(P) - 1):
        for st in range(len(fence.heights)):
            a, b = fence.attach(k, st), fence.attach(k + 1, st)
            if broken_seg.get(k) == st:
                for p0, p1 in break_rods(a, b, styles.get(str(k), "hang")):
                    wire(p0, p1, 0.018, DEAD)
                continue
            dead = any(bs == st and k > seg for seg, bs in fence.broken)
            wire(a, b, 0.018, DEAD if dead else WIRE)
    g, f0 = P[-1], P[0]
    mat = gen_world.mat
    wire((g["x"], g["y"], 1.0), (f0["x"], f0["y"], 1.0), 0.012, WIRE)
    v.box((0.25, 0.06, 0.06), ((g["x"] + f0["x"]) / 2, (g["y"] + f0["y"]) / 2, 1.0, 0, 0, math.atan2(f0["y"] - g["y"], f0["x"] - g["x"])), mat(0.08, 0.08, 0.08))
    ox, oy = f0["out"]
    ex, ey = f0["x"] + ox * 0.35, f0["y"] + oy * 0.35
    v.box((0.32, 0.22, 0.38), (ex, ey, 1.05, 0, 0, 0), mat(0.18, 0.2, 0.22))
    v.sphere(0.04, (ex + ox * 0.12, ey + oy * 0.12, 1.2, 0, 0, 0), mat(1, 0.1, 0.05, emissive=(1, 0.1, 0.05)), shadows=False)
    s1 = P[2]
    v.box((0.3, 0.01, 0.16), (s1["x"] + s1["out"][0] * 0.06, s1["y"] + s1["out"][1] * 0.06, 0.8, 0, 0, math.atan2(s1["tan"][1], s1["tan"][0])), mat(0.98, 0.8, 0.05))
    return v


def random_layout(seed):
    rnd = random.Random(seed)
    if STYLE["mission"]:
        cfg = copy.deepcopy(BASE_CONFIG())
        cfg["_render"] = {"dead": "grey", "break_styles": {}}
        return cfg, None
    base = BASE_CONFIG()
    cfg = copy.deepcopy(base)
    cfg["seed"] = seed
    n = rnd.randint(6, 9)
    cx, cy, r0 = 65.0, 55.0, rnd.uniform(38, 60)
    angs = sorted(2 * math.pi * (i + rnd.uniform(-0.25, 0.25)) / n for i in range(n))
    poly = [[round(cx + math.cos(a) * r0 * rnd.uniform(0.75, 1.2), 1), round(cy + math.sin(a) * r0 * rnd.uniform(0.75, 1.2), 1)] for a in angs]
    cfg["fence"]["polygon"] = poly
    cfg["fence"]["post_spacing_m"] = round(rnd.uniform(4.5, 7.0), 1)
    lo = round(rnd.uniform(0.4, 0.6), 2)
    cfg["fence"]["strand_heights_m"] = [lo, round(lo + rnd.uniform(0.35, 0.55), 2)]
    nposts = len(geo.Fence(dict(cfg, faults=[])).posts)
    used, faults = set(), []

    def pick():
        for _ in range(200):
            k = rnd.randint(2, nposts - 4)
            if all(abs(k - u) > 3 for u in used):
                used.add(k)
                return k
        return None
    nb = rnd.randint(3, 4) if STYLE["v"] in ("v2", "v3", "v4") else rnd.randint(2, 3)
    if STYLE["breaks"] is not None:     # --breaks (drawn above anyway, so the rest of the farm keeps its random sequence)
        nb = STYLE["breaks"]
    for i in range(nb):
        k = pick()
        if k is not None:
            faults.append({"id": "B%d" % i, "type": "wire_break", "segment": k, "strand": rnd.randint(0, 1)})
    n_down = rnd.randint(1, 2)
    if STYLE["fallen"] is not None:     # --fallen-posts (drawn above anyway, as --breaks)
        n_down = STYLE["fallen"]
    for i in range(n_down):
        k = pick()
        if k is not None:
            faults.append({"id": "P%d" % i, "type": "post_down", "post": k})
    for i in range(rnd.randint(1, 2)):
        k = pick()
        if k is not None:
            faults.append({"id": "T%d" % i, "type": "branch_short", "segment": k})
    cfg["faults"] = faults
    if STYLE["v"] in ("v2", "v3", "v4"):
        cfg["_render"] = {"dead": rnd.choice(["grey", "grey", "live", "live", "dull", "dark"]),
                          "break_styles": {str(f["segment"]): rnd.choice(["hang", "ground", "one_end"]) for f in faults if f["type"] == "wire_break"}}
    else:
        cfg["_render"] = {"dead": "grey", "break_styles": {}}
    cfg["herd"] = {"cows": rnd.randint(8, 16), "sheep": rnd.randint(6, 12)}
    cfg["escaped"] = [{"kind": rnd.choice(["cow", "cow", "sheep"]), "near_fault": rnd.choice(faults)["id"],
                       "distance_m": rnd.uniform(3, 18)} for _ in range(rnd.randint(3, 6))]
    light = dict(elev=rnd.uniform(25, 80), azim=rnd.uniform(0, 360), intensity=rnd.uniform(0.7, 1.35),
                 ambient=rnd.uniform(0.35, 0.7), tint=rnd.uniform(-0.08, 0.08),
                 ground=(rnd.uniform(0.25, 0.42), rnd.uniform(0.38, 0.52), rnd.uniform(0.12, 0.24)))
    if gen_world.look() == "rich":  # own draws, so classic layouts keep their exact random sequence
        light.update(elev=rnd.uniform(18, 72), intensity=rnd.uniform(0.9, 1.45), fill=rnd.uniform(0.1, 0.35),
                     ambient=rnd.uniform(0.36, 0.56), tint=rnd.uniform(-0.06, 0.06),
                     ground=(rnd.uniform(0.80, 1.0), rnd.uniform(0.85, 1.0), rnd.uniform(0.70, 1.0)))
    # The real-site options draw from their own sequence, so a layout without them stays exactly as it was.
    site = random.Random(seed * 31 + 7)
    if STYLE["post_tilt"]:              # fallen posts as on the real fence: lying flat, or leaning
        for ft in faults:
            if ft["type"] == "post_down":
                lo, hi = site.choice(STYLE["post_tilt"])
                ft["tilt_deg"] = round(site.uniform(lo, hi), 1)
    line_h = gen_world.POST_LOOKS[gen_world.POST_LOOK]["line"][0]
    if line_h < 1.2:                    # step-in posts: two strands below their top, as on the real fence
        lo = round(site.uniform(0.3, 0.45), 2)
        cfg["fence"]["strand_heights_m"] = [lo, round(min(line_h - 0.12, lo + site.uniform(0.35, 0.5)), 2)]
    if STYLE["winter"]:
        light["winter"] = dict(ambient=site.uniform(0.55, 0.72), sun=site.uniform(0.3, 0.6), fill=site.uniform(0.25, 0.45),
                               elev=site.uniform(35, 80), azim=site.uniform(0, 360), ground=site.uniform(0.80, 0.96),
                               sky=site.uniform(0.76, 0.86), bush_seed=site.randrange(10 ** 6))
        cfg["herd"] = {"cows": site.randint(0, 6), "sheep": site.randint(0, 4)}   # the real site: no animals in view
    if STYLE["tall"]:                   # its own sequence too: the same farm, with tall grass and harder fallen posts
        tall = random.Random(seed * 53 + 11)
        for ft in faults:
            if ft["type"] == "post_down":
                tall_fallen(ft, tall)
        cfg["_render"]["tall"] = True
    return cfg, light


# --tall-grass: fallen posts as in the owner's footage of 2026-12-08. The lying concrete posts there are dirty: their
# brightest pixels are about 185 (sRGB) where a standing post's are 207, and the frosted grass around reaches 180.
WEATHERED = {"square": [gen_world.mat(0.70, 0.68, 0.62), gen_world.mat(0.62, 0.60, 0.55), gen_world.mat(0.76, 0.74, 0.68)],
             "white": [gen_world.mat(0.84, 0.84, 0.80), gen_world.mat(0.76, 0.75, 0.70)]}
FOOT = {"square": (0.45, [gen_world.mat(0.30, 0.26, 0.21), gen_world.mat(0.38, 0.33, 0.27)]),   # soil on the buried part
        "rod": (0.15, [gen_world.mat(0.20, 0.20, 0.21)])}                                    # a step-in post's spike
VISIBLE_MIN = 1 / 3                     # share of a fallen post's points in view that must show past the grass


def tall_fallen(ft, rnd):
    """How a fallen post lies under --tall-grass: its fall direction (degrees from straight out; a lying post falls
    either way, a leaning one leans out), its weathering, and how much tall grass covers it (0.2-1)."""
    lying = ft.get("tilt_deg", 62) > 69
    ft["fall_deg"] = round(rnd.uniform(-75, 75) + (180 if lying and rnd.random() < 0.4 else 0), 1) if lying else \
        round(rnd.uniform(-30, 30), 1)
    ft["weather"] = rnd.randrange(6)
    ft["cover"] = round(rnd.uniform(0.2, 1.0), 2)


def fallen_look(p, ft):
    """(material or None, foot length, foot material) of fallen post p under --tall-grass (ft: its fault)."""
    if not ft or "weather" not in ft:
        return None, 0.0, None
    shape = gen_world.post_shape(p)[2]
    w = ft["weather"]
    if shape == "square":
        m = WEATHERED["square"][w % 3]
    elif gen_world.POST_LOOK == "stepin_white":
        m = WEATHERED["white"][w % 2]
    else:                               # dark step-in: dark either way
        m = None
    foot, feet = FOOT["square" if shape == "square" else "rod"]
    if p["tilt"] < math.radians(69):    # leaning: its foot is still in the ground
        return m, 0.0, None
    return m, foot, feet[w % len(feet)]


def fallen_faults(fence):
    """{post index: its post_down fault} of a fence."""
    return {ft["post"]: ft for ft in fence.faults if ft["type"] == "post_down"}


# Winter, as on the owner's footage of 2026-12-08: overcast (no shadows, a pale grey sky), frost on dry grass, bare
# trees and bushes, a wood's edge in the distance. The bushes stand clear of the wires: no vegetation fault, but plenty
# of shapes that are neither a cow nor a fault (model-v0.5 boxed 'cow' on bushes in 95% of the real frames).
RICH_LEAVES = list(gen_world.LEAF_RICH)
# bare crowns seen from afar: dark grey-brown, some reddish (the real tree line and hawthorns)
WINTER_LEAVES = [gen_world.mat(0.27, 0.22, 0.19), gen_world.mat(0.33, 0.23, 0.20), gen_world.mat(0.24, 0.21, 0.19),
                 gen_world.mat(0.30, 0.26, 0.22), gen_world.mat(0.37, 0.24, 0.21)]
# dry grass under frost, as in the near ground of the real frames: straw, grey, dark dead clumps, rimed white
GRASS = [(0.36, gen_world.mat(0.66, 0.60, 0.46)), (0.30, gen_world.mat(0.52, 0.50, 0.44)),
         (0.14, gen_world.mat(0.33, 0.29, 0.24)), (0.20, gen_world.mat(0.80, 0.81, 0.80))]
TWIG = [gen_world.mat(0.20, 0.17, 0.15), gen_world.mat(0.26, 0.19, 0.16), gen_world.mat(0.30, 0.25, 0.21),
        gen_world.mat(0.33, 0.20, 0.17)]
# the wood's edge 200-400 m away: haze greys it to about (84, 83, 86) sRGB in the real frames, a faint red in places
FOREST = [gen_world.mat(0.17, 0.16, 0.16), gen_world.mat(0.19, 0.16, 0.16), gen_world.mat(0.15, 0.15, 0.16),
          gen_world.mat(0.20, 0.17, 0.16), gen_world.mat(0.16, 0.16, 0.17)]
SCENERY_RICH = gen_world.build_scenery_rich
TERRAIN_H = gen_world.Terrain.h
ADD_BROADLEAF, ADD_FIR = gen_world.add_broadleaf, gen_world.add_fir
BRANCH_LEAF = re.compile(r'<visual name="v\d+"><pose>([^<]+)</pose><geometry><sphere><radius>0\.750</radius></sphere>'
                         r'</geometry>.*?</visual>')


class WinterPlants:
    """The bare trees and bushes of one winter world: a few mesh variants (sim/bare_plants.py) placed many times, each
    with a faint see-through crown or core, as the twigs read from afar."""

    def __init__(self, folder, seed):
        rnd = random.Random(seed)
        self.folder, self.trees, self.bushes = folder, [], []
        for k in range(5):
            m, crown = bare_plants.tree(rnd, 8.0)
            self.trees.append((os.path.join(folder, "tree_%d.obj" % k), crown))
            m.write(self.trees[-1][0])
        for k in range(6):
            self.bushes.append(os.path.join(folder, "bush_%d.obj" % k))
            bare_plants.bush(rnd, 1.0).write(self.bushes[-1])

    poly = None      # the fence, set per world: trees far from it are thinned out (the real site is open land)

    def tree(self, v, x, y, z0, rnd, scale=1.0, shadows=True):
        """In place of gen_world.add_broadleaf and add_fir: a bare tree about 8 m tall at scale 1. Its twigs alone make
        the crown (a see-through crown shape rendered as a pale disc against the sky)."""
        path, _ = rnd.choice(self.trees)
        s, yaw = scale * rnd.uniform(0.85, 1.2), rnd.uniform(0, 2 * math.pi)
        if self.poly and geo.dist_to_polyline(self.poly, x, y)[0] > 30 and rnd.random() < 0.7:
            return
        v.mesh(path, s, (x, y, z0, 0, 0, yaw), rnd.choice(TWIG), shadows=False)

    def bush(self, v, rnd, x, y, r, z0=0.0):
        h, yaw = rnd.uniform(0.75, 1.3), rnd.uniform(0, 2 * math.pi)
        v.mesh(rnd.choice(self.bushes), (r, r * rnd.uniform(0.8, 1.2), r * h), (x, y, z0, 0, 0, yaw), rnd.choice(TWIG),
               shadows=False)
        v.ellipsoid((r * 0.62, r * 0.55, r * h * 0.45), (x, y, z0 + r * h * 0.42, 0, 0, yaw), rnd.choice(WINTER_LEAVES),
                    shadows=False, transparency=rnd.uniform(0.35, 0.6))


# --tall-grass: unmown dry grass, darker than the frosted short grass and full of shadow between the blades (video
# 0005 by the leaning post: mean about 108, 105, 91 sRGB, from 45 to 160)
# (a first render with blades a third lighter came out at 125 where the short grass beside it was 113: the wrong way)
TALL_GRASS = [(0.36, gen_world.mat(0.44, 0.39, 0.28)), (0.23, gen_world.mat(0.35, 0.33, 0.28)),
              (0.24, gen_world.mat(0.20, 0.18, 0.14)), (0.07, gen_world.mat(0.60, 0.61, 0.60)),
              (0.10, gen_world.mat(0.24, 0.25, 0.16))]
THATCH = [gen_world.mat(0.13, 0.12, 0.09), gen_world.mat(0.19, 0.17, 0.13)]   # the dead mat under it, frost-free


def tall_grass(v, fence, on_line, folder, rnd):
    """Tall dry grass, 30-80 cm: an unmown strip along parts of the fence, patches over the fields (so tall grass is
    no sign of a fault), and clumps over each fallen post, how many set by its fault's cover. Each clump has a dark mat
    of short dead blades at its foot and tall ones over it; one mesh per colour."""
    meshes = [bare_plants.Mesh() for _ in TALL_GRASS]
    weights = [wt for wt, _ in TALL_GRASS]
    mats = [bare_plants.Mesh() for _ in THATCH]

    def clump(x, y, r, h, toward=None, foot=True):
        bare_plants.tall_tussock(rnd.choices(meshes, weights)[0], rnd, x, y, r, h, toward=toward,
                                 base=rnd.choice(mats) if foot else None)
    s = rnd.uniform(0, 10)
    while s < fence.length:             # the strip: runs of 5-30 m over about 45% of the fence, 0.3-1.2 m either side
        run = rnd.uniform(5, 30)
        if rnd.random() < 0.45:
            half = rnd.uniform(0.3, 1.2)
            for _ in range(int(run * 2 * half * 5)):
                x, y = on_line(fence, (s + rnd.uniform(0, run)) % fence.length, rnd.uniform(-half, half))
                clump(x, y, rnd.uniform(0.15, 0.3), rnd.uniform(0.3, 0.6))
        s += run + rnd.uniform(0, 8)
    for _ in range(int(fence.length / 25)):   # patches 1-4 m across the fields, lower toward their edge
        cx, cy = on_line(fence, rnd.uniform(0, fence.length), rnd.choice((-1, 1)) * rnd.uniform(1.5, 30))
        R = rnd.uniform(1.0, 4.0)
        for _ in range(int(math.pi * R * R * 3.5)):
            a, d = rnd.uniform(0, 2 * math.pi), R * math.sqrt(rnd.random())
            clump(cx + d * math.cos(a), cy + d * math.sin(a), rnd.uniform(0.15, 0.3),
                  rnd.uniform(0.35, 0.7) * (1 - 0.4 * d / R))
    for i, ft in fallen_faults(fence).items():
        p = fence.posts[i]
        cover = ft.get("cover", 0.6)
        if p["tilt"] > math.radians(69):     # lying: clumps along it, the blades bent over it, no dark mat on it
            top = gen_world.post_top(p, gen_world.post_shape(p)[0] + fallen_look(p, ft)[1])
            fx, fy = p.get("fall", p["out"])
            for _ in range(int(math.hypot(top[0] - p["x"], top[1] - p["y"]) * 8 * cover) + 2):
                t, side = rnd.random(), rnd.gauss(0, 0.4)
                ax, ay = p["x"] + (top[0] - p["x"]) * t, p["y"] + (top[1] - p["y"]) * t
                clump(ax - fy * side, ay + fx * side, rnd.uniform(0.1, 0.25), rnd.uniform(0.35, 0.75), toward=(ax, ay),
                      foot=abs(side) > 0.38)
        else:                                # leaning: around its foot
            for _ in range(int(10 * cover) + 3):
                a, d = rnd.uniform(0, 2 * math.pi), rnd.uniform(0, 0.8)
                clump(p["x"] + d * math.cos(a), p["y"] + d * math.sin(a), rnd.uniform(0.1, 0.25), rnd.uniform(0.4, 0.8),
                      toward=(p["x"], p["y"]), foot=d > 0.3)
    for name, group, materials in (("tall", meshes, [m for _, m in TALL_GRASS]), ("thatch", mats, THATCH)):
        for k, (m, mat) in enumerate(zip(group, materials)):
            path = os.path.join(folder, "%s_%d.obj" % (name, k))
            m.write(path)
            v.mesh(path, 1.0, (0, 0, 0, 0, 0, 0), mat, shadows=False)


def winter_scenery(w, plants):
    def on_line(fence, s, d):
        k = max(0, min(len(fence.posts) - 2, next((i for i, p in enumerate(fence.posts) if p["s"] > s), 1) - 1))
        a, b = fence.posts[k], fence.posts[k + 1]
        t = (s - a["s"]) / max(1e-3, b["s"] - a["s"])
        return a["x"] + (b["x"] - a["x"]) * t + a["out"][0] * d, a["y"] + (b["y"] - a["y"]) * t + a["out"][1] * d

    def build(cfg, fence, terrain):
        plants.poly = fence.poly
        v = SCENERY_RICH(cfg, fence, terrain)
        rnd = random.Random(w["bush_seed"])
        # the twigs of a fallen branch fault: bare twigs where the rich look puts leaf balls (labels unchanged)
        items = []
        for it in v.items:
            m = BRANCH_LEAF.match(it)
            if not m:
                items.append(it)
                continue
            x, y, z = (float(t) for t in m.group(1).split()[:3])
            tv = gen_world.Visuals()
            tv.n = 10 ** 6 + len(items) * 4
            plants.bush(tv, rnd, x, y, 0.85, z0=max(0.0, z - 0.55))
            items += tv.items
        v.items = items
        # tussocks of dry grass over a band 30 m either side of the fence, where the low flight looks: real grass has
        # height, so it keeps its detail at a low angle where a ground texture blurs. Four meshes, one per colour.
        grass = [bare_plants.Mesh() for _ in GRASS]
        weights = [w for w, _ in GRASS]
        for band, density in ((15, 2.0), (30, 0.6)):          # dense near the fence, sparser further out
            for _ in range(int(fence.length * 2 * band * density * (1 if band == 15 else 0.5))):
                d = rnd.uniform(-band, band) if band == 15 else rnd.choice((-1, 1)) * rnd.uniform(15, band)
                x, y = on_line(fence, rnd.uniform(0, fence.length), d)
                bare_plants.tussock(rnd.choices(grass, weights)[0], rnd, x, y, rnd.uniform(0.06, 0.22))
        for k, (m, (_, mat)) in enumerate(zip(grass, GRASS)):
            path = os.path.join(plants.folder, "grass_%d.obj" % k)
            m.write(path)
            v.mesh(path, 1.0, (0, 0, 0, 0, 0, 0), mat, shadows=False)
        if cfg.get("_render", {}).get("tall"):   # its own sequence: the rest of the farm stays as without it
            tall_grass(v, fence, on_line, plants.folder, random.Random(w["bush_seed"] + 1))
        # bushes along the fence, often a few together, clear of the wires
        for _ in range(int(fence.length / 5)):
            s0, side = rnd.uniform(0, fence.length), rnd.choice((-1, 1))
            for _ in range(rnd.choice((1, 1, 2, 3))):
                r = rnd.uniform(0.4, 1.3)
                x, y = on_line(fence, (s0 + rnd.uniform(-1.5, 1.5)) % fence.length, side * rnd.uniform(1.3 + r, 10.0))
                plants.bush(v, rnd, x, y, r)
        # and scattered over the fields on both sides
        for _ in range(70):
            r = rnd.uniform(0.5, 1.6)
            x, y = on_line(fence, rnd.uniform(0, fence.length), rnd.choice((-1, 1)) * rnd.uniform(10, 80))
            if geo.dist_to_polyline(fence.poly, x, y)[0] > 1.5 + r:     # a point far inside may near the far side
                plants.bush(v, rnd, x, y, r)
        # the edge of a wood, 220-380 m out, never across the farmyard and the road: a dense band of crowns several
        # rows deep, bare trees along its front so its top edge is twiggy
        farm = math.atan2(-15 - terrain.cy, -30 - terrain.cx)
        for _ in range(20):
            a = rnd.uniform(0, 2 * math.pi)
            if abs((a - farm + math.pi) % (2 * math.pi) - math.pi) > math.radians(50):
                break
        d, length = rnd.uniform(220, 380), rnd.uniform(220, 420)
        ux, uy = math.cos(a), math.sin(a)
        wood = [bare_plants.Mesh() for _ in range(3)]          # the crowns as three meshes: three draw calls, not 700
        for _ in range(int(length / 0.6)):
            along, depth = rnd.uniform(-length / 2, length / 2), rnd.uniform(4, 60)
            x, y = terrain.cx + ux * (d + depth) - uy * along, terrain.cy + uy * (d + depth) + ux * along
            r, h = rnd.uniform(1.5, 3.0), rnd.uniform(10, 19)
            rnd.choice(wood).blob((x, y, h * 0.6), (r, r * rnd.uniform(0.8, 1.1), h * rnd.uniform(0.25, 0.42)), rnd.uniform(0, 3))
        for k, m in enumerate(wood):
            path = os.path.join(plants.folder, "wood_%d.obj" % k)
            m.write(path)
            v.mesh(path, 1.0, (0, 0, 0, 0, 0, 0), FOREST[k], shadows=False)
        for _ in range(int(length / 4)):
            along = rnd.uniform(-length / 2, length / 2)
            x, y = terrain.cx + ux * (d + rnd.uniform(0, 4)) - uy * along, terrain.cy + uy * (d + rnd.uniform(0, 4)) + ux * along
            v.mesh(rnd.choice(plants.trees)[0], rnd.uniform(1.4, 2.2), (x, y, 0, 0, 0, rnd.uniform(0, 6.3)),
                   rnd.choice(FOREST), shadows=False)
        return v
    return build


def frost_texture():
    """The winter ground texture is generated (tools/make_textures.py --frost, seeded, 10 MB) rather than kept in git:
    made here when it is missing or from an older, smaller version."""
    import make_textures
    path = os.path.join(make_textures.OUT, "frost_albedo.png")
    if os.path.exists(path):
        with open(path, "rb") as fh:
            if struct.unpack(">I", fh.read(24)[16:20])[0] == 2048:
                return
    print("[dataset] writing the frost texture (tools/make_textures.py --frost)", flush=True)
    make_textures.frost()


def winter_light(w):
    """gen_world's rich scene, sun and ground tint for an overcast winter day."""
    el, az = math.radians(w["elev"]), math.radians(w["azim"])
    d = (-math.cos(el) * math.cos(az), -math.cos(el) * math.sin(az), -math.sin(el))
    a, s = w["ambient"], w["sky"]
    gen_world.SCENE_RICH = ("    <scene>\n      <grid>false</grid>\n      <ambient>%.2f %.2f %.2f 1</ambient>\n"
                            "      <background>%.3f %.3f %.3f 1</background>\n      <shadows>false</shadows>\n    </scene>"
                            % (a, a + 0.01, a + 0.03, s * 0.94, s * 0.97, s))
    gen_world.SUN_RICH = ('    <light name="sun" type="directional">\n      <pose>0 0 300 0 0 0</pose>\n'
                          '      <cast_shadows>false</cast_shadows>\n      <intensity>%.2f</intensity>\n'
                          '      <direction>%.3f %.3f %.3f</direction>\n      <diffuse>0.95 0.96 1.0 1</diffuse>\n'
                          '      <specular>0.1 0.1 0.1 1</specular>\n    </light>\n'
                          '    <light name="sky_fill" type="directional">\n      <cast_shadows>false</cast_shadows>\n'
                          '      <intensity>%.2f</intensity>\n      <direction>%.3f %.3f -0.75</direction>\n'
                          '      <diffuse>0.85 0.88 0.92 1</diffuse>\n      <specular>0 0 0 1</specular>\n    </light>'
                          % (w["sun"], d[0], d[1], d[2], w["fill"], -d[0] * 0.7, -d[1] * 0.7))
    g = w["ground"]
    gen_world.GROUND_TINT = "%.3f %.3f %.3f 1" % (g, g, g)


def rich_light(light):
    """Sets gen_world's rich-look sky, sun, fill light and grass tint for one layout (None: the defaults)."""
    scene, sun, tint, _ = RICH_TEMPLATES
    if light is not None and light.get("elev") is not None:
        el, az = math.radians(light["elev"]), math.radians(light["azim"])
        d = (-math.cos(el) * math.cos(az), -math.cos(el) * math.sin(az), -math.sin(el))
        fd = (-d[0] * 0.7, -d[1] * 0.7, -0.75)  # the fill comes from the side of the sky opposite the sun
        a, t = light["ambient"], light["tint"]
        scene = scene.replace("<ambient>0.46 0.48 0.52 1</ambient>", "<ambient>%.2f %.2f %.2f 1</ambient>" % (a + t, a + 0.02, a + 0.06 - t))
        sun = sun.replace("<intensity>1.25</intensity>", "<intensity>%.2f</intensity>" % light["intensity"])
        sun = sun.replace("<direction>0.55 0.42 -0.62</direction>", "<direction>%.3f %.3f %.3f</direction>" % d)
        sun = sun.replace("<intensity>0.25</intensity>", "<intensity>%.2f</intensity>" % light["fill"])
        sun = sun.replace("<direction>-0.4 -0.5 -0.75</direction>", "<direction>%.3f %.3f %.3f</direction>" % fd)
        tint = "%.3f %.3f %.3f 1" % light["ground"]
        assert scene != RICH_TEMPLATES[0] and sun.count("<intensity>") == 2, "gen_world rich templates changed"
    gen_world.SCENE_RICH, gen_world.SUN_RICH, gen_world.GROUND_TINT = scene, sun, tint


def write_world(cfg, light, path, ss=1):
    gen_world.geo.load_config = lambda path=None: cfg
    gen_world.OUT = path
    gen_world.build_fence = lambda fence, gate_open=False: build_fence_v2(fence, cfg["_render"], gate_open)
    rich = gen_world.look() == "rich"
    winter = (light or {}).get("winter")
    plants = WinterPlants(os.path.splitext(path)[0] + "_plants", winter["bush_seed"]) if winter else None
    gen_world.LEAF_RICH, gen_world.build_scenery_rich = (WINTER_LEAVES, winter_scenery(winter, plants)) if winter else \
        (RICH_LEAVES, SCENERY_RICH)
    gen_world.add_broadleaf, gen_world.add_fir = (plants.tree, plants.tree) if winter else (ADD_BROADLEAF, ADD_FIR)
    gen_world.Terrain.h = (lambda self, x, y: 0.0) if winter else TERRAIN_H   # the real site: flat to the horizon
    gen_world.GROUND_TILE_M = 48.0 if winter else 14.0   # the frost texture is drawn for a 48 m tile (make_textures.py)
    if rich:  # every layout gets its own terrain mesh next to its world (the main simulation's mesh is not touched)
        gen_world.GROUND_MESH = os.path.splitext(path)[0] + "_ground.obj"
        rich_light(light)
        if winter:
            winter_light(winter)
    gen_world.main()
    cam = cam_xml(ss, depth=bool(cfg.get("_render", {}).get("tall")))
    s = open(path).read()
    s = re.sub(r"\s*<include>\s*<uri>model://x500_fence</uri>.*?</include>", "", s, flags=re.S)
    if rich:
        s = s.replace("<uri>model://pasture_ground/meshes/ground.obj</uri>", "<uri>file://%s</uri>" % gen_world.GROUND_MESH)
        if winter:
            assert "grass_albedo.png" in s, "gen_world's ground texture changed"
            s = s.replace("grass_albedo.png", "frost_albedo.png")
        s = s.replace("  </world>", cam + "\n  </world>")
        with open(path, "w") as f:
            f.write(s)
        return
    if light is None:  # mission world: keep the default sun and ground
        light = dict(elev=None)
    if light["elev"] is None:
        s = s.replace("  </world>", cam + "\n  </world>")
        with open(path, "w") as f:
            f.write(s)
        return
    el, az = math.radians(light["elev"]), math.radians(light["azim"])
    d = (-math.cos(el) * math.cos(az), -math.cos(el) * math.sin(az), -math.sin(el))
    s = s.replace("<intensity>1.1</intensity>", "<intensity>%.2f</intensity>" % light["intensity"])
    s = s.replace("<direction>-0.45 0.4 -0.8</direction>", "<direction>%.3f %.3f %.3f</direction>" % d)
    a, t = light["ambient"], light["tint"]
    s = s.replace("<ambient>0.55 0.55 0.55 1</ambient>", "<ambient>%.2f %.2f %.2f 1</ambient>" % (a + t, a, a - t))
    g = "%.3f %.3f %.3f 1" % light["ground"]
    s = s.replace("<ambient>0.30 0.45 0.18 1</ambient><diffuse>0.30 0.45 0.18 1</diffuse>",
                  "<ambient>%s</ambient><diffuse>%s</diffuse>" % (g, g))
    s = s.replace("  </world>", cam + "\n  </world>")
    with open(path, "w") as f:
        f.write(s)


def cam_xml(ss=1, depth=False):
    """The dataset camera, at ss times the drone camera's size when supersampled (averaged back down in Frames).
    depth (--tall-grass): a depth camera on the same mount at the drone camera's size, as often as the colour one."""
    d = ('<sensor name="depth" type="depth_camera"><camera><horizontal_fov>%.3f</horizontal_fov><image><width>%d</width>'
         '<height>%d</height><format>R_FLOAT32</format></image><clip><near>0.2</near><far>400</far></clip></camera>'
         '<always_on>1</always_on><update_rate>%d</update_rate><topic>/ds_cam/depth</topic></sensor>'
         % (HFOV, W, H, cam_rate(ss))) if depth else ""
    return ('<model name="ds_cam"><pose>0 0 12 0 0.96 0</pose><link name="link"><gravity>false</gravity>'
            '<inertial><mass>1</mass><inertia><ixx>1</ixx><ixy>0</ixy><ixz>0</ixz><iyy>1</iyy><iyz>0</iyz><izz>1</izz></inertia></inertial>'
            '<sensor name="cam" type="camera"><camera><horizontal_fov>%.3f</horizontal_fov><image><width>%d</width><height>%d</height></image>'
            '<clip><near>0.2</near><far>400</far></clip></camera><always_on>1</always_on><update_rate>%d</update_rate>'
            '<topic>/ds_cam/image</topic></sensor>%s</link></model>' % (HFOV, W * ss, H * ss, cam_rate(ss), d))


CAM_XML = cam_xml(1)


# ---------------------------------------------------------------- ground truth as 3D point samples
def line(a, b, n):
    t = np.linspace(0, 1, n)[:, None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def rod(a, b, r, step=0.08):
    n = max(2, int(math.dist(a, b) / step))
    pts = line(a, b, n)
    out = [pts]
    for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
        out.append(pts + np.array([dx, dy, 0]))
    return np.vstack(out)


def box_points(cx, cy, yaw, xr, yr, zr, n=6):
    xs, ys, zs = np.linspace(*xr, n), np.linspace(*yr, n), np.linspace(*zr, n)
    g = np.array(np.meshgrid(xs, ys, zs)).reshape(3, -1).T
    c, s = math.cos(yaw), math.sin(yaw)
    return np.stack([cx + g[:, 0] * c - g[:, 1] * s, cy + g[:, 0] * s + g[:, 1] * c, g[:, 2]], 1)


def ground_truth(cfg):
    f = geo.Fence(cfg)
    P = f.posts
    objs = []  # (class, points, min_inside_fraction)
    wood = gen_world.POST_LOOK == "wood"
    fallen = fallen_faults(f) if cfg.get("_render", {}).get("tall") else {}
    for i, p in enumerate(P):
        h, r, _, _ = gen_world.post_shape(p)
        top = gen_world.post_top(p, h + fallen_look(p, fallen.get(i))[1])   # with the foot of a post lying flat
        pad = 0.05 if wood else 0.02                  # wood: as every dataset before; thin posts: a box close to the post
        o = ("fallen_post" if p["tilt"] > 0.3 else "post", rod((p["x"], p["y"], 0.0), top, r + pad, 0.05), 0.5,
             None if wood else 2 * r)                 # a thin post is labelled only where it is thick enough to see
        objs.append(o + (True,) if i in fallen else o)   # --tall-grass: boxed by the part the grass does not hide
    broken = {seg: st for seg, st in f.broken}
    for k in range(len(P) - 1):
        wires = []
        for st in range(len(f.heights)):
            a, b = f.attach(k, st), f.attach(k + 1, st)
            if broken.get(k) == st:
                style = cfg.get("_render", {}).get("break_styles", {}).get(str(k), "hang")
                pts = [line(p0, p1, 30) for p0, p1 in break_rods(a, b, style)]
                objs.append(("wire_break", np.vstack(pts), 0.35))
            else:
                wires.append(line(a, b, 80))
        if wires:
            objs.append(("wire", np.vstack(wires), 0.3))
    g, f0 = P[-1], P[0]
    objs.append(("wire", line((g["x"], g["y"], 1.0), (f0["x"], f0["y"], 1.0), 60), 0.3))
    for ft in cfg["faults"]:
        if ft["type"] == "branch_short":
            ax, ay, _ = f.fault_anchor(ft)
            ox, oy = f.fault_out(ft)
            tx, ty = ax + ox * 4.0, ay + oy * 4.0
            start = (tx - ox * 0.3, ty - oy * 0.3, 3.2)
            end = (ax - ox * 2.2, ay - oy * 2.2, 0.05)
            pts = [rod(start, end, 0.13)]
            for fr in (0.45, 0.7, 0.92):
                c = np.array([start[j] + (end[j] - start[j]) * fr for j in range(3)]) + np.array([0, 0, 0.4])
                u = np.random.default_rng(0).normal(size=(60, 3))
                pts.append(c + 0.75 * u / np.linalg.norm(u, axis=1)[:, None])
            objs.append(("branch", np.vstack(pts), 0.4))
    cow_top = 1.45 if gen_world.look() == "rich" else 1.6  # the rich cow has no box-shaped head and horns
    for a in geo.herd_layout(cfg, f):
        if a["kind"] == "cow":
            pts = box_points(a["x"], a["y"], a["yaw"], (-1.05, 1.55), (-0.4, 0.4), (0, cow_top))
        else:
            pts = box_points(a["x"], a["y"], a["yaw"], (-0.62, 0.8), (-0.36, 0.36), (0, 1.05))
        objs.append((a["kind"], pts, 0.45))
    return f, objs


# ---------------------------------------------------------------- camera
def rot(roll, pitch, yaw):
    cr, sr, cp, sp, cy, sy = math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return Rz @ Ry @ Rx


def quat(roll, pitch, yaw):
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    return (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)


def project(pts, c, R):
    d = (pts - c) @ R  # columns of R: forward, left, up
    x, y, z = d[:, 0], d[:, 1], d[:, 2]
    front = x > 0.3
    u = np.full(len(pts), -1e9)
    v = np.full(len(pts), -1e9)
    u[front] = W / 2 - FX * y[front] / x[front]
    v[front] = H / 2 - FX * z[front] / x[front]
    return u, v, front, x


def hidden_by(zbuf, u, v, dist, thick):
    """Which points the depth image (zbuf, W x H, metres along the camera axis) shows something nearer than: grass in
    front of a fallen post. A point on the post's far side lies up to its thickness behind its near face, and the ground
    under a post lying flat is level with it, so up to thickness + 7 cm (+ 0.5% of the distance) behind still shows."""
    z = zbuf[np.clip(v.astype(int), 0, H - 1), np.clip(u.astype(int), 0, W - 1)]
    return np.isfinite(z) & (z < dist - ((thick or 0.1) + 0.07 + 0.005 * dist))


def labels_for(objs, c, R, zbuf=None):
    """YOLO boxes of the objects in view. zbuf (--tall-grass): the depth image, so a fallen post is boxed by the part
    that shows past the grass, and not at all when less than VISIBLE_MIN of it does."""
    out = []
    for cls, pts, min_frac, *extra in objs:
        thick, occludable = (extra + [None, False])[:2]
        far = 70.0 if cls in ("cow", "sheep") else STYLE["label_max_m"]   # animals are boxed at any distance
        if np.min(np.linalg.norm(pts[:, :2] - c[:2], axis=1)) > far:
            continue
        u, v, front, depth = project(pts, c, R)
        inside = front & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        if inside.sum() < 3 or inside.mean() < min_frac:
            continue
        if occludable and zbuf is not None:
            seen = inside.copy()
            seen[inside] = ~hidden_by(zbuf, u[inside], v[inside], depth[inside], thick)
            if seen.sum() < 3 or seen.sum() < VISIBLE_MIN * inside.sum():
                continue
            inside = seen
        if thick and FX * thick / depth[inside].min() < 1.0:
            continue    # thinner than a pixel at its nearest: a step-in post 10 m off is a box around nothing
        x0, x1, y0, y1 = u[inside].min(), u[inside].max(), v[inside].min(), v[inside].max()
        if max(x1 - x0, y1 - y0) < (8 if cls in ("post", "wire") else 6):
            continue
        pad = 3
        x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W - 1, x1 + pad), min(H - 1, y1 + pad)
        out.append((CLASSES.index(cls), (x0 + x1) / 2 / W, (y0 + y1) / 2 / H, (x1 - x0) / W, (y1 - y0) / H))
    return out


def tree_spots(cfg, f):
    """Trees next to the fence (gen_world): the tree of each branch fault and the three shade trees in the paddock."""
    cx = sum(p[0] for p in f.poly) / len(f.poly)
    cy = sum(p[1] for p in f.poly) / len(f.poly)
    out = [(cx + 8, cy + 10), (cx + 13, cy + 5), (cx + 4, cy + 15)]
    for ft in cfg["faults"]:
        if ft["type"] == "branch_short":
            ax, ay, _ = f.fault_anchor(ft)
            ox, oy = f.fault_out(ft)
            out.append((ax + ox * 4.0, ay + oy * 4.0))
    return out


_ROUTES = {}


def flight_route(cfg, f):
    """The inspection route of this farm (geo.mission_path: outside the fence, rounded corners), every 0.5 m, and the
    route indices closest to the fence corners."""
    if id(f) not in _ROUTES:
        pts = geo.mission_path(cfg, f)
        dense = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(bx - ax, by - ay) / 0.5))
            dense += [(ax + (bx - ax) * j / n, ay + (by - ay) * j / n) for j in range(n)]
        corners = [min(range(len(dense)), key=lambda i: math.hypot(dense[i][0] - cx, dense[i][1] - cy)) for cx, cy in f.poly]
        _ROUTES[id(f)] = (dense, corners)
    return _ROUTES[id(f)]


_SAMPLES = []


def flight_pose(rnd, f, cfg):
    """Like the real inspection flight. A measured sample (ml/flight_poses.json) sets the offset from the fence, the
    heading against the route, the camera pitch, the roll and the distance to the nearest corner. It is placed on this
    farm's route at that distance from a random corner (48% of the samples are within 12 m of one)."""
    if not _SAMPLES:
        _SAMPLES.extend(json.load(open(FLIGHT_POSES))["samples"])
    route, corners = flight_route(cfg, f)
    n = len(route)
    if STYLE["corner"] is None:
        s = rnd.choice(_SAMPLES)
    else:                               # --corner-share: near a corner with this probability
        near = rnd.random() < STYLE["corner"]
        s = rnd.choice([x for x in _SAMPLES if (x["corner_m"] < 12) == near])
    if s["corner_m"] < 12:
        along = math.sqrt(max(0.0, s["corner_m"] ** 2 - s["offset_m"] ** 2))
        i = (rnd.choice(corners) + int(rnd.choice((-1, 1)) * along / 0.5)) % n
    else:
        for _ in range(50):
            i = rnd.randrange(n)
            if min(math.hypot(route[i][0] - cx, route[i][1] - cy) for cx, cy in f.poly) >= 12:
                break
    d = -1 if rnd.random() < FLIGHT["reverse"] else 1
    (ax, ay), (bx, by) = route[(i - 2 * d) % n], route[(i + 2 * d) % n]
    tx, ty = bx - ax, by - ay
    ox, oy = f.outward(tx, ty)
    shift = s["offset_m"] - FLIGHT["route_offset_m"]
    x, y = route[i][0] + ox * shift, route[i][1] + oy * shift
    yaw = math.atan2(ty, tx) - math.radians(s["heading_dev_deg"])   # compass deviation -> ENU yaw
    return (x, y, s["alt_m"] + rnd.uniform(-0.5, 0.5), math.radians(s["roll_deg"]),
            math.radians(s["cam_pitch_deg"] + rnd.uniform(-1, 1)), yaw)


def low_pose(rnd, f):
    """Like the owner's flight of 2026-12-08: 3-9 m up, the camera 5-20 degrees down (gimbal about 11), flying along
    the fence on either side of it, up to 8 m away, looking along it."""
    P = f.posts
    k = rnd.randrange(len(P) - 1)
    t, off = rnd.random(), rnd.choice((-1, 1)) * rnd.uniform(0.5, 8.0)
    a, b = P[k], P[k + 1]
    x = a["x"] + (b["x"] - a["x"]) * t + a["out"][0] * off
    y = a["y"] + (b["y"] - a["y"]) * t + a["out"][1] * off
    yaw = math.atan2(a["tan"][1], a["tan"][0]) + (math.pi if rnd.random() < 0.5 else 0) + math.radians(rnd.uniform(-35, 35))
    if f.faults and rnd.random() < 0.45:   # flying up to a fault, 3-14 m ahead: inside the labelled range
        fx, fy, s0 = f.fault_anchor(rnd.choice(f.faults))
        s = s0 + rnd.choice((-1, 1)) * rnd.uniform(3, 14)
        k = max(0, min(len(P) - 2, next((i for i, p in enumerate(P) if p["s"] > s), len(P) - 1) - 1))
        a, b = P[k], P[k + 1]
        t = min(1.0, max(0.0, (s - a["s"]) / max(1e-3, b["s"] - a["s"])))
        x = a["x"] + (b["x"] - a["x"]) * t + a["out"][0] * off
        y = a["y"] + (b["y"] - a["y"]) * t + a["out"][1] * off
        yaw = math.atan2(fy - y, fx - x) + math.radians(rnd.uniform(-20, 20))
    return x, y, rnd.uniform(3, 9), math.radians(rnd.uniform(-3, 3)), math.radians(rnd.uniform(5, 20)), yaw


def sample_pose(rnd, f, cfg, animals):
    P = f.posts
    if STYLE["low"] and rnd.random() < STYLE["low"]:   # no draw without --low-share: older datasets keep their poses
        return low_pose(rnd, f)
    if STYLE["v"] == "v4" and (STYLE["mission"] or rnd.random() < STYLE["flight"]):
        return flight_pose(rnd, f, cfg)
    if STYLE["v"] in ("v3", "v4") and not STYLE["mission"] and rnd.random() < STYLE["refly"]:
        # like the re-fly hover (fence_refly): ~6 m up, stopped alt/tan(55 deg) short of an alert, from any direction
        if cfg["faults"] and rnd.random() < 0.7:
            tx, ty, _ = f.fault_anchor(rnd.choice(cfg["faults"]))
        else:  # the same look at a sound stretch of fence (a false alert being re-checked)
            p = rnd.choice(P)
            tx, ty = p["x"], p["y"]
        trees = tree_spots(cfg, f)
        for _ in range(20):  # a drone does not hover inside a tree crown
            x0, y0 = tx + rnd.uniform(-1.5, 1.5), ty + rnd.uniform(-1.5, 1.5)
            alt, pitch, yaw = rnd.uniform(4.5, 8.0), math.radians(rnd.uniform(48, 62)), rnd.uniform(-math.pi, math.pi)
            dist = alt / math.tan(pitch)
            x, y = x0 - dist * math.cos(yaw), y0 - dist * math.sin(yaw)
            if all(math.hypot(x - a, y - b) > 6.5 for a, b in trees):
                break
        return x, y, alt, math.radians(rnd.uniform(-4, 4)), pitch, yaw
    if STYLE["mission"] or rnd.random() < (0.6 if STYLE["v"] in ("v2", "v3", "v4") else 0.45):  # like the inspection flight: outside the fence, flying along it
        k = rnd.randrange(len(P) - 1)
        a, b = P[k], P[k + 1]
        t = rnd.random()
        x, y = a["x"] + (b["x"] - a["x"]) * t, a["y"] + (b["y"] - a["y"]) * t
        off = rnd.uniform(0.5, 7)
        if STYLE["mission"]:
            off = rnd.uniform(1.5, 3.5)
        x, y = x + a["out"][0] * off, y + a["out"][1] * off
        yaw = math.atan2(a["tan"][1], a["tan"][0]) + (math.pi if rnd.random() < 0.5 else 0) + math.radians(rnd.uniform(-20, 20))
        alt, pitch = rnd.uniform(7, 17), math.radians(rnd.uniform(42, 68))
        if STYLE["mission"]:
            off, alt, pitch = rnd.uniform(1.5, 3.5), rnd.uniform(11, 13), math.radians(rnd.uniform(52, 58))
    else:  # look at a fault, an animal or a random fence point
        r = rnd.random()
        if r < 0.45 and cfg["faults"]:
            tx, ty, _ = f.fault_anchor(rnd.choice(cfg["faults"]))
        elif r < 0.75 and animals:           # a winter farm may have none (then a fence point, below)
            an = rnd.choice(animals)
            tx, ty = an["x"], an["y"]
        else:
            p = rnd.choice(P)
            tx, ty = p["x"], p["y"]
        tx, ty = tx + rnd.uniform(-5, 5), ty + rnd.uniform(-5, 5)
        alt, pitch, yaw = rnd.uniform(5, 20), math.radians(rnd.uniform(35, 80)), rnd.uniform(-math.pi, math.pi)
        dist = alt / math.tan(pitch)
        x, y = tx - dist * math.cos(yaw), ty - dist * math.sin(yaw)
    roll = math.radians(rnd.uniform(-5, 5))
    return x, y, alt, roll, pitch, yaw


# ---------------------------------------------------------------- io
def write_png(path, rgb):
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[i].tobytes() for i in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                 chunk(b"IDAT", zlib.compress(raw, 3)) + chunk(b"IEND", b""))


class Frames:
    def __init__(self, ss=1):
        self.lock, self.ss = threading.Lock(), ss
        self.count, self.img, self.step = 0, None, 0
        self.dcount, self.depth = 0, None

    def dcb(self, msg):
        """The depth camera (--tall-grass): W x H floats."""
        if msg.width != W or msg.height != H:
            return
        a = np.frombuffer(msg.data, dtype=np.float32)[: H * W].reshape(H, W)
        with self.lock:
            self.depth, self.dcount = a.copy(), self.dcount + 1

    def wait_pair(self, n0, d0, k=3, timeout=5):
        """The first colour and depth frames after k new ones of each, or (None, None)."""
        t = time.time()
        while time.time() - t < timeout:
            with self.lock:
                if self.count >= n0 + k and self.dcount >= d0 + k:
                    img, depth = self.img, self.depth
                    break
            time.sleep(0.005)
        else:
            return None, None
        return self.colour(img), depth

    def cb(self, msg):
        if msg.width != W * self.ss or msg.height != H * self.ss:
            return
        if self.ss > 1:                           # keep the raw bytes; averaged down only for the frames that are saved
            with self.lock:
                self.img, self.step, self.count = msg.data, msg.step, self.count + 1
            return
        a = rgb(msg.data, msg.step, W, H)
        with self.lock:
            self.img = a.copy()
            self.count += 1

    def colour(self, img):
        return img if self.ss == 1 else downsample(rgb(img, self.step, W * self.ss, H * self.ss), self.ss)

    def wait_new(self, n0, k=3, timeout=5):
        t = time.time()
        while time.time() - t < timeout:
            with self.lock:
                if self.count >= n0 + k:
                    img = self.img
                    break
            time.sleep(0.005)
        else:
            return None
        return self.colour(img)
        return None


def run_layout(li, seed, n_frames, split, out, args):
    gen_world.POST_LOOK = args.post_looks[li % len(args.post_looks)]   # before the layout: step-in posts set the strands
    cfg, light = random_layout(seed)
    gen_world.FENCE_LOOK = args.looks[li % len(args.looks)]
    wpath = os.path.join(out, "worlds", "layout_%02d.sdf" % li)
    os.makedirs(os.path.dirname(wpath), exist_ok=True)
    write_world(cfg, light, wpath, args.supersample)
    f, objs = ground_truth(cfg)
    animals = geo.herd_layout(cfg, f)
    log = open(os.path.join(out, "worlds", "layout_%02d.gz.log" % li), "w")
    os.makedirs(os.path.join(out, "poses", split), exist_ok=True)
    poses = open(os.path.join(out, "poses", split, "L%02d.jsonl" % li), "w")   # labels can be redone without a render
    gz = subprocess.Popen(["gz", "sim", "-r", "-s", "--verbose=1", wpath], stdout=log, stderr=subprocess.STDOUT)
    node = Node()
    fr = Frames(args.supersample)
    node.subscribe(Image, "/ds_cam/image", fr.cb)
    tall = bool(cfg["_render"].get("tall"))
    if tall:
        node.subscribe(Image, "/ds_cam/depth", fr.dcb)
    t0 = time.time()
    while (fr.count < 3 or (tall and fr.dcount < 3)) and time.time() - t0 < 90:
        time.sleep(0.2)
    if fr.count < 3 or (tall and fr.dcount < 3):
        gz.terminate()
        raise RuntimeError("layout %d: no camera frames (colour %d, depth %d; see %s)" % (li, fr.count, fr.dcount, log.name))
    rnd = random.Random(seed * 7 + 1)
    counts = [0] * len(CLASSES)
    saved = 0
    fails = {"set_pose": 0, "no_frame": 0}
    streak = 0
    try:
        while saved < n_frames:
            if streak and streak % 25 == 0:
                print("[dataset] layout %d: %d failures in a row %s, %d saved" % (li, streak, fails, saved), flush=True)
            if streak >= 100:
                raise RuntimeError("layout %d: giving up after %d failures %s" % (li, streak, fails))
            x, y, z, roll, pitch, yaw = sample_pose(rnd, f, cfg, animals)
            req = Pose()
            req.name = "ds_cam"
            req.position.x, req.position.y, req.position.z = x, y, z
            q = quat(roll, pitch, yaw)
            req.orientation.w, req.orientation.x, req.orientation.y, req.orientation.z = q
            with fr.lock:
                n0, d0 = fr.count, fr.dcount
            ok, rep = node.request("/world/%s/set_pose" % WORLD, req, Pose, Boolean, 1000)
            if not ok:
                fails["set_pose"] += 1; streak += 1
                time.sleep(0.2)
                continue
            img, zbuf = fr.wait_pair(n0, d0, k=args.settle) if tall else (fr.wait_new(n0, k=args.settle), None)
            if img is None:
                fails["no_frame"] += 1; streak += 1
                continue
            streak = 0
            labs = labels_for(objs, np.array([x, y, z]), rot(roll, pitch, yaw), zbuf)
            if not labs and rnd.random() < 0.7:
                continue  # keep only some empty frames
            if gen_world.FENCE_LOOK in args.no_wire_labels:  # after the draw above: the same poses as with the labels
                labs = [lb for lb in labs if CLASSES[lb[0]] not in ("wire", "wire_break")]
            name = "L%02d_%04d" % (li, saved)
            write_png(os.path.join(out, "images", split, name + ".png"), img)
            with open(os.path.join(out, "labels", split, name + ".txt"), "w") as fh:
                for c, cx, cy, bw, bh in labs:
                    fh.write("%d %.6f %.6f %.6f %.6f\n" % (c, cx, cy, bw, bh))
                    counts[c] += 1
            poses.write(json.dumps({"name": name, "x": round(x, 4), "y": round(y, 4), "z": round(z, 4), "roll": round(roll, 6),
                                    "pitch": round(pitch, 6), "yaw": round(yaw, 6), "seed": seed, "layout": li,
                                    "post_look": gen_world.POST_LOOK, "fence_look": gen_world.FENCE_LOOK}) + "\n")
            saved += 1
    finally:
        gz.terminate()
        try:
            gz.wait(10)
        except subprocess.TimeoutExpired:
            gz.kill()
        subprocess.run(["pkill", "-f", wpath])
        log.close()
        poses.close()
    extra = "" if (gen_world.FENCE_LOOK, args.supersample) == ("classic", 1) else ", fence %s, supersample %d%s" % (
        gen_world.FENCE_LOOK, args.supersample, ", no wire labels" if gen_world.FENCE_LOOK in args.no_wire_labels else "")
    extra += "" if args.breaks is None else ", breaks %d" % args.breaks
    extra += "" if args.corner_share is None else ", corners %.0f%%" % (100 * args.corner_share)
    extra += "" if gen_world.POST_LOOK == "wood" else ", posts %s" % gen_world.POST_LOOK
    extra += ", winter" if (light or {}).get("winter") else ""
    extra += ", tall grass" if tall else ""
    extra += "" if not args.low_share else ", low poses %.0f%%" % (100 * args.low_share)
    print("[dataset] layout %d (%s, %s%s, seed %d): %d frames in %.0f s, faults %s, light elev %.0f, boxes %s" % (
        li, split, gen_world.look(), extra, seed, saved, time.time() - t0, [ft["type"] for ft in cfg["faults"]], (light or {}).get("elev") or 0,
        dict(zip(CLASSES, counts))), flush=True)
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.environ.get("QF_DATASET", os.path.expanduser("~/querra-data/fence_yolo")))
    ap.add_argument("--layouts", type=int, default=10)
    ap.add_argument("--val-layouts", type=int, default=2)
    ap.add_argument("--frames", type=int, default=350)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--settle", type=int, default=3, help="frames to wait after moving the camera")
    ap.add_argument("--style", choices=("v1", "v2", "v3", "v4"), default="v1", help="v2: 3-4 breaks, varied dead-wire colour, varied break shapes, more flight-like poses; v3: v2 plus re-fly hover poses (4.5-8 m, see --refly-share); v4: v3 farms with inspection-flight poses on the mission route, half near corners (see --flight-share)")
    ap.add_argument("--flight-share", type=float, default=0.7, help="v4: share of inspection-flight poses (the rest as v3)")
    ap.add_argument("--refly-share", type=float, default=0.2, help="v3: share of re-fly hover poses (1.0 for a re-fly test set)")
    ap.add_argument("--look", choices=("classic", "rich"), default=gen_world.LOOK, help="world look (default classic, or GARDIAN_DATASET_LOOK)")
    ap.add_argument("--split", choices=("train", "val", "test"), help="force every layout into this split")
    ap.add_argument("--mission-world", action="store_true", help="the real fence.json pasture with flight-like poses only (evaluation)")
    ap.add_argument("--fence-look", default="classic",
                    help="strands as %s (default classic: 3.6 cm glowing rods); a comma-separated list gives the layouts "
                         "one look each, in turn" % ", ".join(sorted(gen_world.FENCE_LOOKS)))
    ap.add_argument("--supersample", type=int, default=1, help="render the camera K times larger, averaged down")
    ap.add_argument("--no-wire-labels", default="", help="fence looks whose layouts get no wire or wire_break boxes "
                    "(comma-separated, e.g. steel,polywire: too thin to see from the flight)")
    ap.add_argument("--breaks", type=int, help="broken wires per farm instead of the style's (0: no broken wire)")
    ap.add_argument("--corner-share", type=float, help="v4: share of flight poses within 12 m of a corner (measured: 0.48)")
    ap.add_argument("--post-look", default="wood",
                    help="posts as %s (default wood); a comma-separated list gives the layouts one look each, in turn"
                    % ", ".join(sorted(gen_world.POST_LOOKS)))
    ap.add_argument("--fallen-posts", type=int, help="fallen posts per farm instead of 1-2")
    ap.add_argument("--post-tilt", help="fallen posts' tilt in degrees, ranges drawn at random per post, e.g. "
                    "'18-28,80-90' (leaning, lying flat); default 62 as before")
    ap.add_argument("--winter", action="store_true", help="with --look rich: overcast, frost on dry grass, bare trees "
                    "and bushes, few animals (the owner's footage of 2026-12-08)")
    ap.add_argument("--low-share", type=float, default=0.0, help="share of poses like the 2026-12-08 flight: 3-9 m up, "
                    "camera 5-20 degrees down, along the fence")
    ap.add_argument("--label-max-m", type=float, default=70.0, help="no boxes for fence parts farther than this (m; "
                    "animals up to 70 m); docs/labelling.md leaves out fence parts beyond about 12 m in real frames")
    ap.add_argument("--tall-grass", action="store_true", help="with --winter: tall dry grass along the fence, in patches "
                    "and over fallen posts, which fall at an angle and are weathered; fallen posts boxed by what shows")
    args = ap.parse_args()
    args.post_looks = args.post_look.split(",")
    if any(x not in gen_world.POST_LOOKS for x in args.post_looks):
        ap.error("unknown post look in %s (known: %s)" % (args.post_look, ", ".join(sorted(gen_world.POST_LOOKS))))
    if args.winter and args.look != "rich":
        ap.error("--winter needs --look rich")
    if args.tall_grass and not args.winter:
        ap.error("--tall-grass needs --winter")
    if args.winter:
        frost_texture()
    tilt = [tuple(float(v) for v in r.split("-")) for r in args.post_tilt.split(",")] if args.post_tilt else None
    args.no_wire_labels = [x for x in args.no_wire_labels.split(",") if x]
    args.looks = args.fence_look.split(",")
    bad = [x for x in args.looks + args.no_wire_labels if x not in gen_world.FENCE_LOOKS]
    if bad:
        ap.error("unknown fence look %s (known: %s)" % (", ".join(bad), ", ".join(sorted(gen_world.FENCE_LOOKS))))
    gen_world.LOOK = args.look
    for d in ("images/train", "images/val", "images/test", "labels/train", "labels/val", "labels/test"):
        os.makedirs(os.path.join(args.out, d), exist_ok=True)
    with open(os.path.join(args.out, "data.yaml"), "w") as fh:
        if (args.fence_look, args.supersample) != ("classic", 1):
            fh.write("# fence look %s, supersample %d\n" % (args.fence_look, args.supersample))
        if args.breaks is not None or args.corner_share is not None:
            fh.write("# breaks %s, corner share %s\n" % (args.breaks, args.corner_share))
        if args.post_look != "wood" or tilt or args.winter or args.low_share or args.label_max_m != 70:
            fh.write("# posts %s, post tilt %s, winter %s, low-pose share %s, labels to %s m\n"
                     % (args.post_look, args.post_tilt, args.winter, args.low_share, args.label_max_m))
        if args.tall_grass:
            fh.write("# tall grass: fallen posts weathered, at an angle, boxed by the part that shows\n")
        fh.write("path: %s\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n" % args.out +
                 "".join("  %d: %s\n" % (i, c) for i, c in enumerate(CLASSES)))
    for li in range(args.start, args.layouts):
        split = args.split or ("val" if li >= args.layouts - args.val_layouts else "train")
        STYLE.update(v=args.style, mission=args.mission_world, refly=args.refly_share, flight=args.flight_share,
                     breaks=args.breaks, corner=args.corner_share, post_tilt=tilt, winter=args.winter, fallen=args.fallen_posts,
                     low=args.low_share, label_max_m=args.label_max_m, tall=args.tall_grass)
        for attempt in range(3):
            try:
                run_layout(li, args.seed + li, args.frames, split, args.out, args)
                break
            except RuntimeError as exc:
                print("[dataset] %s, retrying" % exc, flush=True)


if __name__ == "__main__":
    main()
