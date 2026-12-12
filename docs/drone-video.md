# Real fence video · DJI Mini 4 Pro

Every model so far was trained and scored in simulation. A video of a real fence, filmed from the view the drone
models learned, is the first test of how they do in the real world. `tools/video_eval.py` runs a model over the
video with the Jetson's alert rule and shows what it would have raised.

## The flight

Film the way the simulated drone flies, so that model-v0.5 sees what it was trained on:

| | Setting | The simulated drone |
|---|---|---|
| Video | 4K, 30 fps, 16:9, normal colour (not D-Log M) | 640×400, 15 fps |
| Height | 12 m above the take-off point | 11–13 m |
| Gimbal | 55° down | 52–58° down |
| Position | 2–3 m beside the fence, flying along it, camera ahead | 1.5–3.5 m beside |
| Speed | about 3 m/s | 3–4 m/s |

- In DJI Fly, turn on **Video Subtitles** (camera settings). The drone then writes a `.SRT` next to each video,
  with its GPS position and height for every frame. With it, alerts get a position on the map and the sightings
  must agree on a spot on the ground, as in flight. Without it the tool still works, by frames only.
- Fly forward with the camera ahead, not sideways: the SRT has no heading, so the tool takes the direction of travel.
- A second pass at 6 m with the gimbal at 55° matches the drone's close look before it raises an alert.
- Save the route as a waypoint flight, so later flights repeat it.
- A fault to find helps: a wire unclipped and hanging, a branch laid across the wires. Note where it is.
- Before flying: register as an operator (EU: the Mini 4 Pro with its standard battery is class C0, but it has a
  camera) and check the local zone map.

## Run the model over it

Copy the `.MP4` and its `.SRT` from the drone's card to the Mac, into the same folder, then:

```bash
~/.querra-train-venv/bin/python tools/video_eval.py ~/Movies/DJI_20261125120000_0001_D.MP4 --pitch 55
```

It decodes the video at 15 fps and 1280 px wide (like the field camera on the Jetson), runs the detector, and
confirms an alert when the same fault class (conf ≥ 0.7) shows in 5 of the last 8 frames within 5 m on the ground.
Results go to `run/video/<video name>/`:

- `annotated.mp4`: every box; fault boxes that count toward an alert are thick, and each alert shows for 2 s
- `alerts.json`: time, class, confidence and, with the SRT, the position and a map link
- `alerts/`: the frame that confirmed each alert
- `detections.jsonl`: every box in every frame, for scoring later

Options: `--model` (default model-v0.5), `--start`/`--end` (seconds), `--pitch` (the gimbal angle you flew with),
`--hfov` (69.7°: the Mini's 82.1° diagonal lens across a 16:9 frame from the full sensor), `--no-video` (faster).
A 10-minute flight takes about 5 minutes on the Mac.

**Tested** on a recorded simulated mission turned into an MP4 with a DJI-style SRT (2,535 frames): 5 alerts on the
3 faults, none false, each 2.3–5.8 m from its fault; the same as `tools/eval_mission.py` gives with the drone's own
heading. A 4K H.265 clip runs at about 30 frames per second.

To turn the footage into a real test set, label frames of it with `tools/label_drafts.py`
([labelling.md](labelling.md)): model-v0.5 drafts the boxes, you correct them, and any model can be scored on them.

## Real beside simulated: the demo

```bash
tools/sim_vs_real.sh ~/querra-data/real/<flight>/DJI_..._0004_D.MP4 --start 40 --end 80 \
    --model ~/querra-data/models/fence-yolo11n-v0.5.pt
```

It puts a stretch of a real flight next to a simulated flight that copies it, as one video: the real clip on the
left, Gazebo on the right, the same detector's boxes on both. The simulated drone flies a winter farm
(`tools/make_dataset.py --winter`, concrete posts by default) at the real height and speed from the SRT, with the
camera at the real gimbal angle (`--pitch`, 11.4°), 6 m from the fence (`--offset`) and turned 16° toward it
(`--toward`). Where the owner's `ground_truth.json` has a fault in view, the same fault lies on the simulated fence
10 m ahead of the drone: fallen posts every 18 m along a window, a branch, a broken wire. A tag on the real half says
when the owner saw a fault there.

- `demo.mp4` (10 fps) and `still.jpg` (a frame just inside the first fault window) go to
  `~/querra-data/demos/<video>_<start>-<end>/`, with the frames of both halves and `meta.json` (the poses and where
  each fault was placed). They show the real field, so they stay out of git.
- `--labels` also draws the simulator's own labels on the simulated half; without `--model` there are no boxes.
- It renders in the Gazebo Python and composes in the training one (Pillow, Ultralytics). 40 s of flight takes about
  3 minutes. Stop the main simulation first.
- What it copies: height, speed, camera angle, the kind of posts, the faults and when they come into view. What it
  does not: the route (the SRT has no heading, so the simulated drone follows its own fence and does not turn on the
  spot) and the exact spacing and look of the real field.

**First run** (video 0004, 0:40–1:20, model-v0.5): the row of white posts, the posts lying in the grass and the bare
bushes read alike on both halves, and the model fails alike on both. At conf 0.5 it boxes a 'cow' on bushes and
buildings in 361 of the 400 real frames and 375 of the 400 simulated ones, and draws no fault box on either half, so
none of the fallen posts. The simulator now reproduces the real problem, which is what training on it needs.

**Second run** (the same clip and simulated frames, [model-v0.10](../ml/runs/model-v0.10/README.md), trained on that
winter look): the 'cow' boxes all but go (66 real frames and 2 simulated), and the standing posts are boxed (246 real
frames and 303 simulated, from 13 and 48). On the simulated half the fallen posts are found, in 55 of the 250 frames
inside the fault windows. On the real half they get a box in 1. The real fallen posts lie part hidden in tall dry
grass, and the simulator's do not yet. Run it with `--out` to a new folder to keep both versions side by side.

**Third run** (the same clip and model-v0.10, with `--tall-grass`): tall dry grass along the fence and over the
fallen posts, which lie at an angle and weathered, as the real ones do. model-v0.10 now boxes the simulated fallen
posts in 4 of the 250 frames inside the fault windows (55 without the grass); on the real half it was 1. The
simulator fails where the real field does again, now for the fallen posts, which is what training on it needs.

**Fourth run** (the same clip, [model-v0.11](../ml/runs/model-v0.11/README.md), trained on those tall-grass farms):
the real fallen posts get a box in 8 of the 250 window frames, up from 1. That is the first movement on the real
half, but still far from an alert. The simulated fallen posts are boxed in 9 frames with the tall grass and 91
without it. The real 'cow' boxes rise again, from 66 to 118 frames, plus 15 'sheep'.

**Fifth run** (the same clip, [model-v0.12](../ml/runs/model-v0.12/README.md), model-v0.11's mix with fewer winter
and tall-grass frames): the real fallen posts lose their boxes again, 0 of the 250 window frames. The simulated fallen
posts are boxed in 3 frames with the tall grass and 49 without it, and the real 'cow' boxes are in 100 frames.

## Limits

- Flat ground: positions assume the fence is at the take-off height.
- The SRT has no heading or gimbal angle; turning on the spot or changing the gimbal mid-flight puts positions off.
- The DJI live view (RTMP from the RC 2, 720p) is not wired to the Jetson yet; this is for recorded video.
