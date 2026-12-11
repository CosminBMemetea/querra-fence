# model-v0.10 · the owner's winter field (candidate)

| | |
|---|---|
| Status | **candidate**: model-v0.5 stays the default |
| Date | 2026-12-11 |
| Parent | model-v0.5 (fine-tuned) |
| Code | `7d31037` (the winter look of `tools/make_dataset.py`, from `4104ceb`; training and eval scripts as for model-v0.9) |
| Files | `fence-yolo11n-v0.10.pt`, `.onnx` (416×640); no Jetson engine; sha256 in [models.json](../../models.json) |

## Why

The first real footage (DJI Mini 4 Pro, 2026-12-08, [drone-video.md](../../../docs/drone-video.md)) showed model-v0.5
blind on a real fence. In the 431 frames with fallen posts in view it drew no fault box. It boxed a 'cow' on bushes
in 55% of the frames from conf 0.5, with no animal in view. The simulator then learned the look of that field: frost on
dry grass, bare bushes and trees, concrete and thin step-in posts, polywire, a low camera
([datasets.json](../../datasets.json): `drone_yolo_winter`). Rendered beside the real flight, model-v0.5 fails alike on
both halves, so the simulator reproduces the real problem. This run trains on those frames.

## Data and training

- **Data:** model-v0.5's 9,600 training frames plus the 3,600 winter frames of `drone_yolo_winter_stream` (24 farms,
  seeds 400–423, 8 of each post look: concrete, white step-in, dark step-in). The winter frames have 4 fallen posts per
  farm, leaning 18–28° or lying flat. 70% of their poses copy the real flight: 3–9 m up, camera 5–20° down. They have
  **no wire or `wire_break` boxes**: 3 mm polywire is under half a pixel. Fence parts are boxed up to 12 m away, as in
  real labels, and animals at any distance. 13,200 frames, 8,862 of them JPEG ([data.yaml](data.yaml)).
- **Validation:** model-v0.5's 1,800 frames plus the 600 winter validation frames at `-q:v 4`.
- **Training:** as model-v0.9: YOLO11n from model-v0.5, 8 epochs at 640 px, batch 8, M2 GPU (MPS), AdamW lr 0.000909,
  3 warm-up epochs, mosaic off for the last 3, 15-minute cooling breaks. **2.4 h of training**, 3.2 h with the breaks.
  Epoch 1 took 55 minutes, with the screen locked and 6.8 of 7.2 GB of swap in use; the others 11–14 minutes
  ([args.yaml](args.yaml), [results.csv](results.csv)).

| Epoch | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| 1 | 0.911 | 0.706 | 0.915 | 0.833 |
| 2 | 0.911 | 0.721 | 0.913 | 0.846 |
| 3 | 0.914 | 0.701 | 0.901 | 0.846 |
| 4 | 0.911 | 0.723 | 0.912 | 0.845 |
| 5 | 0.927 | 0.734 | 0.928 | 0.860 |
| 6 | 0.930 | 0.747 | 0.938 | 0.857 |
| 7 | 0.935 | 0.754 | 0.926 | 0.882 |
| **8** | **0.945** | **0.774** | 0.935 | 0.891 |

Epoch 8 is the model. Final per-class mAP50: post 0.987, wire 0.993, `wire_break` 0.822 (precision 0.90, recall
0.69), `fallen_post` 0.952, `branch` 0.963, cow 0.938, sheep 0.961. The validation set includes the winter frames, so
these are not comparable with model-v0.5's 0.952.

## Scores

### The winter test farms: learned

900 frames from 6 new winter farms (seeds 440–445, 2 of each post look), rendered after training and used for
nothing else ([eval_winter.json](eval_winter.json)). Compressed like the stream (`-q:v 4`):

| mAP50 | all | post | `fallen_post` | `branch` | cow | sheep |
|---|---|---|---|---|---|---|
| model-v0.5 | 0.038 | 0.000 | 0.000 | 0.001 | 0.137 | 0.054 |
| **model-v0.10** | **0.842** | **0.847** | **0.676** | **0.809** | **0.957** | **0.918** |

PNG frames: 0.046 → 0.833. No false broken wire from 0.7 by either model. By post look, from conf 0.5 (a label is
found when a box of its class overlaps it by IoU ≥ 0.3):

| model-v0.10 | Posts found | Fallen posts found | Branches found |
|---|---|---|---|
| Concrete (2 farms) | 268 of 307 (87%) | **28 of 42 (67%)** | 14 of 18 |
| Dark step-in | 53 of 58 (91%) | 0 of 3 | 14 of 19 |
| White step-in | 69 of 137 (50%) | **4 of 17 (24%)** | 18 of 26 |

model-v0.5 found 1 post in all 6 farms and no fallen post or branch, and drew 597 post boxes on bushes, tussocks
and trees (model-v0.10: 91, some of them real posts beyond the 12 m labels). Fallen concrete posts are learned. A thin step-in
post lying in the grass is a line one or two pixels wide and mostly still missed.

![Three winter test frames, the first with a fallen post on each farm look, model-v0.5 left, model-v0.10 right: the thin step-in posts lying in rows 1 and 2 get no box from either; the concrete farm in row 3 gets the fallen post, a post and the cow](winter-test-examples.jpg)

### model-v0.5's own sets: held

The 8 stream sets, posed like the flight and compressed like the stream ([eval_stream.json](eval_stream.json),
[benchmark/stream.json](../../benchmark/stream.json)). `wb_false` is the share of frames with a false broken wire
from 0.7.

| Set | mAP50 v0.5 → **v0.10** | `wire_break` mAP50 | `wire_break` P / R | `wb_false` v0.5 → **v0.10** | v0.9 |
|---|---|---|---|---|---|
| classic flight, mission pasture, JPEG | 0.963 → 0.971 | 0.79 → 0.84 | 1.00 / 0.69 → 0.98 / 0.71 | 0.0% → 0.2% | 0.0% |
| rich flight, mission pasture, JPEG | 0.954 → 0.960 | 0.77 → 0.78 | 0.93 / 0.71 → 0.95 / 0.71 | 0.0% → 0.2% | 0.2% |
| classic flight, test seeds 160–162, JPEG | 0.926 → 0.936 | 0.62 → 0.69 | 0.71 / 0.58 → 0.70 / 0.61 | 0.4% → 0.5% | 0.8% |
| rich flight, test seeds 160–162, JPEG | 0.914 → 0.927 | 0.52 → 0.59 | 0.73 / 0.33 → 0.76 / 0.46 | 0.3% → 0.4% | 0.4% |
| classic, test seeds 140–142, JPEG | 0.910 → 0.912 | 0.67 → 0.69 | 0.76 / 0.54 → 0.74 / 0.58 | 1.2% → 1.2% | 1.6% |
| rich, test seeds 140–142, JPEG | 0.920 → 0.928 | 0.70 → 0.74 | 0.80 / 0.52 → 0.78 / 0.61 | 0.4% → 0.4% | 0.4% |
| classic flight, mission pasture, PNG | 0.974 → 0.974 | 0.86 → 0.87 | 1.00 / 0.68 → 0.99 / 0.75 | 0.0% → 0.0% | 0.0% |
| rich flight, mission pasture, PNG | 0.969 → 0.974 | 0.87 → 0.89 | 1.00 / 0.78 → 0.94 / 0.75 | 0.0% → 0.0% | 0.0% |

mAP50 higher on 7 of 8 sets and equal on 1; `wire_break` mAP50 higher on all 8. False breaks rise by 0.1–0.2
points on 4 sets, about one frame in 400 to 750, and are at or below model-v0.9's on 7 of the 8.

The 9 shared held-out sets (PNG, [eval_heldout.json](eval_heldout.json)): mAP50 higher on 5 and equal on 1 (−0.004
to +0.008); `wire_break` mAP50 higher on 7 (classic mission pasture 0.865 → 0.926, recall 0.72 → 0.86); test seeds
140–142: 0.937 → 0.938 classic, 0.937 → 0.937 rich. `fallen_post` mAP50 is lower on 5 of the 9 (up to −0.028, on the
rich validation farms), perhaps because the winter farms count a post leaning 18–28° as fallen.

### The mission replay: clean

The recorded classic mission, 5 of 8 frames from conf 0.7, refined positions ([mission_replay.json](mission_replay.json)).

| | model-v0.5 | v0.9 | **model-v0.10** |
|---|---|---|---|
| F1 broken wire: frames that saw it (of 249), best conf | 66, 0.87 | 68, 0.90 | 67, **0.93** |
| False `wire_break` frames, conf ≥ 0.5 / ≥ 0.7 | 9 / 1 | 23 / 5 | **17 / 3** |
| Frames with a break box at the corner (57 m from F1), from 0.5 / 0.7 | 5 / 1 | 6 / 2 | **4 / 0** (best 0.665) |
| Confirmed alerts | 3: 3 faults + 0 false | 3 + 0 false | **3: 3 faults + 0 false** (0.4, 0.5, 1.5 m) |

No false alert even counting every box from 0.35.

### The real flight: fewer false animals, real faults still missed

`tools/video_eval.py` on the two videos of 2026-12-08 (15 fps, 1280 px), scored per frame against the owner's fault
windows ([real/video_windows.json](real/video_windows.json)). The frames are not labelled yet, and the footage stays
out of git.

| From conf 0.5 | model-v0.5 | **model-v0.10** |
|---|---|---|
| 0004: frames with fallen posts in view (431) with a `fallen_post` box | 0 | **3** (0 from 0.7) |
| 0004: vegetation at 1:20 (15 frames) with a `branch` box | 0 | 0 |
| 0005: broken wire (60 frames), leaning post (68) with a box of that class | 0, 0 | 0, 0 |
| Fault-free frames (1,784) with a fault box | 0 | 2 `fallen_post` (0 from 0.7) |
| Frames with a cow or sheep box (no animal in view): 0004 / 0005 | **55% / 47%** | **9% / 1.3%** |
| Alerts | 0 | 0 |

The real-beside-simulated demo (0:40–1:20 of 0004, the same simulated frames as model-v0.5's demo, boxes from 0.5;
[real/demo_counts.json](real/demo_counts.json)):

| 400 frames, 250 in fault windows | Real: cow | Real: post | Real: `fallen_post` | Sim: cow | Sim: post | Sim: `fallen_post` |
|---|---|---|---|---|---|---|
| model-v0.5 | 361 | 13 | 0 | 375 | 48 | 0 |
| **model-v0.10** | **66** | **246** | 2 (1 in a window) | **2** | **303** | **78** (55 in a window) |

The simulator half moved as the winter test said it would. The real half moved partly. The bushes are no longer cows,
and the standing posts are seen in most frames. But the posts lying in the real grass are still missed. On the
simulated half the fallen post is boxed in 55 of the 250 frames inside the windows; on the real half, in 1. The
simulator's fallen posts are easier than the real ones: clean shapes on short grass, where the real ones are part
hidden in tall dry grass.

### Real photos (TTPLA): new false fallen posts and branches

TTPLA, 1,242 drone photos of power lines, with no farm fence in them ([real/ttpla.json](real/ttpla.json)):

| Frames with a false box | model-v0.5 from 0.7 | **v0.10 from 0.7** | model-v0.5 from 0.5 | **v0.10 from 0.5** |
|---|---|---|---|---|
| broken wire | 0 | 0 | 5 | 3 |
| fallen post | 1 | **11** | 15 | **47** |
| branch | 1 | **11** | 13 | **52** |
| cow | 316 (25%) | **17 (1.4%)** | 1,042 (84%) | **325 (26%)** |
| sheep | 0 | 0 | 7 | 24 |

The false cows mostly go, as on the real flight. But false fallen posts and branches rise tenfold from 0.7, to 0.9% of
photos each. The fallen posts are white parking lines and concrete poles seen from above, a white bar lying flat in
the frame. The branches are cables seen against the ground and a pylon's shadow. The winter farms taught a shortcut:
a white bar on the ground is a fallen post. On a farm that is often right. An alert needs 5 of 8 frames within 5 m, so
single photos do not raise one, but these are the boxes to watch in flight. Real cables boxed as wire: 78 of 1,231
photos from 0.5 (model-v0.5: 144).

![Eight TTPLA photos with model-v0.10's false fault boxes from 0.5: parking lines and poles seen from above as fallen posts (top), cables and a shadow as branches (bottom)](real/ttpla-false-faults.jpg)

Photos: TTPLA, Apache-2.0.

## Decision

**Candidate; model-v0.5 stays the default.** The winter frames do in the simulator what they were made for, and
model-v0.5's own sets hold. It scores 0.842 on unseen winter farms (model-v0.5: 0.038), with mAP50 higher on 7 of the
8 stream sets and a clean mission replay with fewer false-break frames than model-v0.9. On the real flight the false
cows nearly go and the standing posts are seen. But the real faults are still missed, so it is not better than
model-v0.5 where it counts most, and it has not flown. On TTPLA it adds false fallen posts and branches on white
bars, cables and shadows. Before it can be the default: score it on the labelled real frames, then run 10 simulated
patrols.

## What it teaches, and next

- **The look of the simulator was the gap for posts and animals.** The bushes are no longer cows and the standing
  posts are found, on real frames too. Making the simulator look like the real field worked.
- **Fallen posts in the simulator are too easy.** They are boxed well on the simulated half and hardly on the real one.
  Real fallen posts lie part hidden in tall grass. Next data: posts sunk into the grass, at random angles, with grass
  over them.

  *Later the same day:* `tools/make_dataset.py --tall-grass` (b6b093c) does that, and the six winter test farms were
  rendered again with it (`drone_yolo_winter_tall`; same farms, faults and settings, only the grass and the fallen
  posts' look changed). model-v0.10's fallen_post mAP50 drops from 0.676 to 0.13 (q4; PNG 0.641 to 0.134). From
  conf 0.5 it finds 3 of 41 concrete posts (28 of 42 without the grass) and 0 of 18 white step-in posts (4 of 17).
  mAP50 over all classes falls from 0.842 to 0.729, almost all of it fallen posts; branches go up (0.809 to 0.87).
  On the demo clip the simulated fallen posts get a box in 4 of 250 window frames (55 without the grass; the real half:
  1). The simulator now misses them where the real field does: that is the set to train the next model on
  ([eval_tall_grass.json](eval_tall_grass.json)).
- **The labelled real frames decide.** The 177 drafted frames from 2026-12-08 in PatrolBox give the first real
  scores. A model fine-tuned on some of them is the honest next run. *Later:* on the owner's 28 reviewed frames of
  video 0005 ([real/reviewed_0005.json](real/reviewed_0005.json)), model-v0.10 gives the leaning post at most 0.17,
  in 5 of its 11 frames, and draws no other fallen-post box; model-v0.5 gives it nothing. Neither boxes a real post or
  wire from 0.5, and model-v0.5 draws 15 false cows (model-v0.10: none).
- **Thin white posts lying flat** are found 24% of the time even in the simulator. A box around a thin diagonal line is
  mostly background. Rotated boxes, or a "fallen" decided from the post's measured angle, may fit them better. The
  winter set saved every frame's pose, so such labels can be made without rendering again.
- **Keep TTPLA as the guard.** It caught the white-bar shortcut that no simulated set shows.

## Files

| File | Content |
|---|---|
| [args.yaml](args.yaml) | Ultralytics arguments (as saved by the last resumed session) |
| [results.csv](results.csv) | Losses and validation metrics per epoch |
| [data.yaml](data.yaml) | The training mix: model-v0.5's plus the winter farms |
| [eval_winter.json](eval_winter.json) | `tools/eval_sets.py` on the winter test farms (q4 and PNG), both models; per-class and by-post-look scores |
| [eval_tall_grass.json](eval_tall_grass.json) | The same farms plain and with `--tall-grass` (q4 and PNG), both models; model-v0.10's fallen posts by post look (added later) |
| [eval_stream.json](eval_stream.json) | `tools/eval_sets.py`: the 8 stream sets, model-v0.10 (model-v0.5's in the benchmark) |
| [eval_heldout.json](eval_heldout.json) | `tools/eval_sets.py`: the 9 shared held-out sets, model-v0.10 |
| [mission_replay.json](mission_replay.json) | `tools/eval_mission.py` on the recorded classic mission, and the break boxes at model-v0.7's false-alert corner |
| [real/video_windows.json](real/video_windows.json) | `tools/video_eval.py` on the two real videos of 2026-12-08, both models, against the owner's fault windows |
| [real/demo_counts.json](real/demo_counts.json) | Boxes per class on both halves of the real-beside-simulated demo, both models |
| [real/ttpla.json](real/ttpla.json) | `tools/ttpla_check.py` on the 1,242 TTPLA photos, model-v0.10 |
| [real/reviewed_0005.json](real/reviewed_0005.json) | Both models on the owner's 28 reviewed frames of video 0005 (added later; the frames stay local) |
