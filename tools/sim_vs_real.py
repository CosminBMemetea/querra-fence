"""Real drone footage beside a simulated flight that copies it: a side-by-side video for demos.

    tools/sim_vs_real.sh VIDEO.MP4 [--start 40 --end 80] [--model MODEL.pt] [--out DIR]

The simulated half flies a winter farm (tools/make_dataset.py --winter, the posts of --post-look) at the real
flight's height and speed, read from DJI's subtitles (VIDEO.SRT), with the camera at the real gimbal angle (--pitch).
Where the owner's ground truth (ground_truth.json beside the video) has a fault in view, the same fault lies on the
simulated fence a little ahead of the drone (--ahead): fallen posts lying in the grass along a window, a branch, a
broken wire. The SRT has no heading, so the route follows the simulated fence, turned --toward it; the real drone's
turns on the spot are not copied. With --model, the same detector draws its boxes on both halves: the gap between
simulation and reality, frame by frame.

Two steps, each in its own Python (tools/sim_vs_real.sh runs both):
  render   the Gazebo Python (tools/make_dataset.sh --run): DIR/sim/*.png, DIR/sim_labels/*.txt, DIR/meta.json
  compose  the training Python (Pillow, Ultralytics for --model): DIR/real/*.jpg, DIR/frames/, DIR/demo.mp4, still.jpg

The real footage and its output stay on this machine (default ~/querra-data/demos/...), out of git.
"""
import argparse
import glob
import json
import math
import os
import random
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from dji_srt import Track, read_srt  # noqa: E402

CLASSES = ["post", "wire", "wire_break", "fallen_post", "branch", "cow", "sheep"]
COLOURS = ["#4f8ff7", "#2fc6d8", "#f2503f", "#f5a524", "#b57cf2", "#f472b6", "#e9e7e0"]   # as PatrolBox
HALF_W, HALF_H = 640, 360            # each half, 16:9; the sim camera's 640x400 is cut to it (same horizontal view)


def args_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("render", "compose"))
    ap.add_argument("video")
    ap.add_argument("--srt", help="DJI subtitles (default: VIDEO.SRT)")
    ap.add_argument("--truth", help="the owner's fault windows (default: ground_truth.json beside the video)")
    ap.add_argument("--start", type=float, default=40.0, help="seconds into the video")
    ap.add_argument("--end", type=float, default=80.0)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--out", help="default ~/querra-data/demos/<video>_<start>-<end>")
    ap.add_argument("--post-look", default="concrete", help="sim/gen_world.py POST_LOOKS (default concrete)")
    ap.add_argument("--fence-look", default="polywire", help="sim/gen_world.py FENCE_LOOKS (default polywire)")
    ap.add_argument("--pitch", type=float, default=11.4, help="camera degrees below the horizon (the real gimbal)")
    ap.add_argument("--offset", type=float, default=6.0, help="m between the drone and the fence (the 2026-12-08 frames: "
                    "about 6, the row of posts running from the near left to the far right)")
    ap.add_argument("--toward", type=float, default=16.0, help="degrees the camera turns from the route to the fence")
    ap.add_argument("--ahead", type=float, default=10.0, help="m ahead of the drone where a real fault is placed")
    ap.add_argument("--post-spacing", type=float, default=4.0, help="m between posts (the fence of 2026-12-08: about 4)")
    ap.add_argument("--fallen-every", type=float, default=18.0, help="m between the fallen posts of a long window "
                    "(the real clips: a few posts down among standing ones)")
    ap.add_argument("--seed", type=int, default=6000, help="the simulated farm")
    ap.add_argument("--supersample", type=int, default=2)
    ap.add_argument("--settle", type=int, default=3, help="frames to wait after moving the camera")
    ap.add_argument("--label-max-m", type=float, default=12.0)
    ap.add_argument("--tall-grass", action="store_true", help="render: tall dry grass, the fallen posts weathered and "
                    "at an angle in it (make_dataset.py --tall-grass)")
    ap.add_argument("--model", help="compose: draw this detector's boxes on both halves")
    ap.add_argument("--conf", type=float, default=0.5, help="compose: the detector's boxes from this confidence")
    ap.add_argument("--labels", action="store_true", help="compose: draw the simulator's labels on the simulated half")
    a = ap.parse_args()
    a.video = os.path.abspath(os.path.expanduser(a.video))
    stem = os.path.splitext(os.path.basename(a.video))[0]
    a.srt = a.srt or next((os.path.splitext(a.video)[0] + e for e in (".SRT", ".srt")
                           if os.path.exists(os.path.splitext(a.video)[0] + e)), None)
    a.truth = a.truth or os.path.join(os.path.dirname(a.video), "ground_truth.json")
    a.out = os.path.abspath(os.path.expanduser(a.out or "~/querra-data/demos/%s_%g-%g" % (stem, a.start, a.end)))
    if a.end <= a.start:
        ap.error("--end must be after --start")
    return a


def real_faults(a):
    """The owner's fault windows of this video that overlap [start, end]: (class, from_s, to_s)."""
    if not os.path.exists(a.truth):
        return []
    truth = json.load(open(a.truth))
    name = os.path.basename(a.video)
    for v in truth.get("videos", {}).values():
        if v.get("video") == name:
            return [(f["class"], max(f["from_s"], a.start), min(f["to_s"], a.end)) for f in v.get("faults", [])
                    if f["to_s"] > a.start and f["from_s"] < a.end]
    return []


# ---------------------------------------------------------------- render (Gazebo Python)

def render(a):
    import numpy as np
    import make_dataset as md
    geo, gen_world = md.geo, md.gen_world
    if not a.srt:
        raise SystemExit("no subtitles for %s: the flight's height and speed come from them (--srt)" % a.video)
    track = Track(read_srt(a.srt))
    n = int(round((a.end - a.start) * a.fps))
    times = [a.start + k / a.fps for k in range(n)]
    along, alt, d = [], [], 0.0
    for k, t in enumerate(times):
        p = track.at(t)
        if k and p and p[4]:
            d += p[4] / a.fps
        along.append(d)
        alt.append(p[2] if p else (alt[-1] if alt else 5.0))
    s_at = lambda t: along[max(0, min(n - 1, int(round((t - a.start) * a.fps))))]   # noqa: E731

    gen_world.LOOK = "rich"
    gen_world.POST_LOOK, gen_world.FENCE_LOOK = a.post_look, a.fence_look
    md.STYLE.update(v="v4", winter=True, breaks=0, fallen=0, low=0.0, post_tilt=None, label_max_m=a.label_max_m,
                    tall=a.tall_grass)
    md.frost_texture()
    cfg, light = md.random_layout(a.seed)
    cfg["fence"]["post_spacing_m"] = a.post_spacing
    f = geo.Fence(dict(cfg, faults=[]))
    route, corners = md.flight_route(cfg, f)
    nr = len(route)
    i0 = (corners[0] + 20) % nr                    # start 10 m past a corner
    rnd = random.Random(a.seed)

    def on_route(s):
        i = i0 + s / 0.5
        j = int(math.floor(i))
        u = i - j
        (ax, ay), (bx, by) = route[j % nr], route[(j + 1) % nr]
        (px, py), (qx, qy) = route[(j - 2) % nr], route[(j + 3) % nr]
        return ax + (bx - ax) * u, ay + (by - ay) * u, qx - px, qy - py

    def nearest_post(x, y):
        return min(range(1, len(f.posts) - 2), key=lambda k: math.hypot(f.posts[k]["x"] - x, f.posts[k]["y"] - y))

    # the real clip's faults on the simulated fence, a little ahead of where the drone is when they come into view
    faults, used, placed = [], set(), []
    tall = random.Random(a.seed + 1)
    for cls, t0, t1 in real_faults(a):
        s0, s1 = s_at(t0) + a.ahead, s_at(t1) + a.ahead
        every = a.fallen_every
        spots = [s0] if cls != "fallen_post" else [s0 + j * every for j in range(max(1, int((s1 - s0) / every) + 1))]
        for s in spots:
            x, y, _, _ = on_route(s)
            k = nearest_post(x, y)
            if k in used:
                continue
            used.add(k)
            if cls == "fallen_post":
                faults.append({"id": "P%d" % len(faults), "type": "post_down", "post": k,
                               "tilt_deg": round(rnd.uniform(80, 90), 1)})
                if a.tall_grass:            # its own sequence: the posts stay where they were without it
                    md.tall_fallen(faults[-1], tall)
            elif cls == "branch":
                faults.append({"id": "T%d" % len(faults), "type": "branch_short", "segment": k})
            elif cls == "wire_break":
                faults.append({"id": "B%d" % len(faults), "type": "wire_break", "segment": k, "strand": 1})
            else:
                continue
            placed.append({"class": cls, "real_window_s": [t0, t1], "along_m": round(s, 1), "post": k})
    cfg["faults"] = faults
    cfg["herd"], cfg["escaped"] = {"cows": 0, "sheep": 0}, []     # the real clips have no animals in view
    cfg["_render"]["break_styles"] = {str(ft["segment"]): "ground" for ft in faults if ft["type"] == "wire_break"}
    f = geo.Fence(cfg)

    for sub in ("sim", "sim_labels"):
        os.makedirs(os.path.join(a.out, sub), exist_ok=True)
    for old in glob.glob(os.path.join(a.out, "sim*", "*")):
        os.remove(old)
    wpath = os.path.join(a.out, "world.sdf")
    md.write_world(cfg, light, wpath, a.supersample)
    _, objs = md.ground_truth(cfg)
    log = open(os.path.join(a.out, "world.gz.log"), "w")
    gz = subprocess.Popen(["gz", "sim", "-r", "-s", "--verbose=1", wpath], stdout=log, stderr=subprocess.STDOUT)
    node, fr = md.Node(), md.Frames(a.supersample)
    node.subscribe(md.Image, "/ds_cam/image", fr.cb)
    poses, retries = [], [0]
    try:
        for _ in range(450):
            if fr.count >= 3:
                break
            md.time.sleep(0.2)
        else:
            raise SystemExit("no camera frames from Gazebo (see %s)" % log.name)
        pitch = math.radians(a.pitch)
        for k, t in enumerate(times):
            x, y, tx, ty = on_route(along[k])
            ox, oy = f.outward(tx, ty)                          # the fence is on the other side
            shift = a.offset - md.FLIGHT["route_offset_m"]     # the route runs 2.5 m outside the fence
            x, y = x + ox * shift, y + oy * shift
            side = 1.0 if tx * -oy - ty * -ox > 0 else -1.0
            yaw = math.atan2(ty, tx) + side * math.radians(a.toward)
            z = alt[k]
            req = md.Pose()
            req.name = "ds_cam"
            req.position.x, req.position.y, req.position.z = x, y, z
            req.orientation.w, req.orientation.x, req.orientation.y, req.orientation.z = md.quat(0.0, pitch, yaw)
            img, fails = None, {"set_pose": 0, "no_frame": 0}
            for _ in range(30):                     # as make_dataset: Gazebo is sometimes slow to answer, so wait
                with fr.lock:
                    n0 = fr.count
                ok, _ = node.request("/world/%s/set_pose" % md.WORLD, req, md.Pose, md.Boolean, 2000)
                if not ok:
                    fails["set_pose"] += 1
                    md.time.sleep(0.3)
                    continue
                img = fr.wait_new(n0, k=a.settle)
                if img is not None:
                    break
                fails["no_frame"] += 1
            retries[0] += fails["set_pose"] + fails["no_frame"]
            if img is None:
                raise SystemExit("frame %d: no image after moving the camera %s (Gazebo %s, %d frames received)"
                                 % (k, fails, "stopped" if gz.poll() is not None else "running", fr.count))
            md.write_png(os.path.join(a.out, "sim", "%05d.png" % k), img)
            with open(os.path.join(a.out, "sim_labels", "%05d.txt" % k), "w") as fh:
                for c, cx, cy, bw, bh in md.labels_for(objs, np.array([x, y, z]), md.rot(0.0, pitch, yaw)):
                    fh.write("%d %.6f %.6f %.6f %.6f\n" % (c, cx, cy, bw, bh))
            poses.append([round(x, 2), round(y, 2), round(z, 2), round(math.degrees(yaw), 1)])
            if k % 50 == 0:
                print("[sim_vs_real] simulated %d of %d frames" % (k, n), flush=True)
    finally:
        gz.terminate()
        try:
            gz.wait(10)
        except subprocess.TimeoutExpired:
            gz.kill()
        subprocess.run(["pkill", "-f", wpath])
        log.close()
    date = re.search(r"\d{4}-\d{2}-\d{2}", open(a.srt, encoding="utf-8", errors="replace").read(4000))
    meta = {"video": os.path.basename(a.video), "start": a.start, "end": a.end, "fps": a.fps, "times": times,
            "alt_m": [round(v, 2) for v in alt], "along_m": [round(v, 2) for v in along], "poses": poses,
            "date": date.group(0) if date else None, "pitch_deg": a.pitch, "toward_deg": a.toward, "offset_m": a.offset,
            "post_look": a.post_look, "fence_look": a.fence_look, "seed": a.seed, "faults": placed,
            "real_faults": real_faults(a)}
    json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    print("[sim_vs_real] %d simulated frames in %s (%d retries); faults placed: %s"
          % (n, a.out, retries[0], [p["class"] for p in placed]))


# ---------------------------------------------------------------- compose (training Python)

def compose(a):
    from PIL import Image, ImageDraw, ImageFont
    from jpeg_like_stream import find_ffmpeg
    meta = json.load(open(os.path.join(a.out, "meta.json")))
    ffmpeg = find_ffmpeg()
    real_dir, frames_dir = os.path.join(a.out, "real"), os.path.join(a.out, "frames")
    for d in (real_dir, frames_dir):
        os.makedirs(d, exist_ok=True)
        for old in glob.glob(os.path.join(d, "*")):
            os.remove(old)
    subprocess.run([ffmpeg, "-v", "error", "-y", "-ss", "%.3f" % meta["start"], "-i", a.video,
                    "-t", "%.3f" % (meta["end"] - meta["start"]), "-vf",
                    "fps=%g,scale=%d:%d" % (meta["fps"], HALF_W, HALF_H), "-q:v", "2",
                    os.path.join(real_dir, "%05d.jpg")], check=True)
    real = sorted(glob.glob(os.path.join(real_dir, "*.jpg")))
    sim = sorted(glob.glob(os.path.join(a.out, "sim", "*.png")))
    n = min(len(real), len(sim))
    model = None
    if a.model:
        from ultralytics import YOLO
        model = YOLO(os.path.expanduser(a.model))

    def font(size):
        for p in ("/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()
    big, small = font(17), font(14)
    head, foot = 40, 34
    in_view = lambda t: sorted({c.replace("_", " ") for c, t0, t1 in meta["real_faults"] if t0 <= t <= t1})  # noqa: E731

    def boxes(img):
        if model is None:
            return []
        r = model.predict(img, conf=a.conf, imgsz=640, verbose=False)[0]
        return [(model.names[int(c)], b, s) for c, b, s in zip(r.boxes.cls.tolist(), r.boxes.xyxy.tolist(),
                                                               r.boxes.conf.tolist())]

    def draw_boxes(d, dx, dy, items):
        for name, (x0, y0, x1, y1), s in items:
            col = COLOURS[CLASSES.index(name)] if name in CLASSES else "#ffffff"
            d.rectangle([dx + x0, dy + y0, dx + x1, dy + y1], outline=col, width=2)
            tag = name if s is None else "%s %.2f" % (name, s)
            tw = d.textlength(tag, font=small)
            d.rectangle([dx + x0, dy + y0 - 17, dx + x0 + tw + 6, dy + y0], fill=col)
            d.text((dx + x0 + 3, dy + y0 - 16), tag, fill="#101113", font=small)

    cut = (400 - HALF_H) // 2
    still = n // 2
    if meta["real_faults"]:
        t0 = meta["real_faults"][0][1]
        still = max(0, min(n - 1, int(round((t0 + 1.5 - meta["start"]) * meta["fps"]))))
    for k in range(n):
        t = meta["times"][k]
        r = Image.open(real[k]).convert("RGB")
        s = Image.open(sim[k]).convert("RGB")
        s = s.resize((HALF_W, int(s.height * HALF_W / s.width))).crop((0, cut, HALF_W, cut + HALF_H))
        canvas = Image.new("RGB", (2 * HALF_W, head + HALF_H + foot), "#141518")
        canvas.paste(r, (0, head))
        canvas.paste(s, (HALF_W, head))
        d = ImageDraw.Draw(canvas)
        draw_boxes(d, 0, head, boxes(r))
        draw_boxes(d, HALF_W, head, boxes(s))
        if a.labels:
            for line in open(sim[k].replace("/sim/", "/sim_labels/").replace(".png", ".txt")):
                c, x, y, w, h = map(float, line.split())
                y0, y1 = (y - h / 2) * 400 - cut, (y + h / 2) * 400 - cut
                if y1 > 0 and y0 < HALF_H:
                    draw_boxes(d, HALF_W, head, [(CLASSES[int(c)], ((x - w / 2) * HALF_W, max(0, y0),
                                                                    (x + w / 2) * HALF_W, min(HALF_H, y1)), None)])
        d.text((12, 10), "Real · DJI Mini 4 Pro" + (" · " + meta["date"] if meta.get("date") else ""), fill="#ecebe7", font=big)
        d.text((HALF_W + 12, 10), "Simulated · Gazebo, winter look · %s posts" % meta["post_look"].replace("_", " "),
               fill="#ecebe7", font=big)
        seen = in_view(t)
        if seen:
            tag = "owner: " + ", ".join(seen) + " in view"
            d.rectangle([HALF_W - d.textlength(tag, font=small) - 18, head + 8, HALF_W - 6, head + 28], fill="#f5a524")
            d.text((HALF_W - d.textlength(tag, font=small) - 12, head + 10), tag, fill="#101113", font=small)
        m, sec = divmod(t, 60)
        left = "%d:%04.1f · %.1f m up · camera %.0f° down" % (m, sec, meta["alt_m"][k], meta["pitch_deg"])
        left += " · " + ("boxes: %s from %.2f" % (os.path.basename(a.model), a.conf) if model else "no detector")
        d.text((12, head + HALF_H + 9), left, fill="#b1b0aa", font=small)
        right = "same height, speed and camera angle; the fence and route are generated"
        d.text((2 * HALF_W - 12 - d.textlength(right, font=small), head + HALF_H + 9), right, fill="#85847d", font=small)
        canvas.save(os.path.join(frames_dir, "%05d.png" % k))
        if k == still:
            canvas.save(os.path.join(a.out, "still.jpg"), quality=90)
    out = os.path.join(a.out, "demo.mp4")
    enc = [ffmpeg, "-v", "error", "-y", "-framerate", "%g" % meta["fps"], "-i", os.path.join(frames_dir, "%05d.png")]
    if subprocess.run(enc + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", out]).returncode:
        subprocess.run(enc + ["-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p", out], check=True)
    print("[sim_vs_real] %s (%d frames at %g fps) and still.jpg" % (out, n, meta["fps"]))


def main():
    a = args_parser()
    (render if a.step == "render" else compose)(a)


if __name__ == "__main__":
    main()
