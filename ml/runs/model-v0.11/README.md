# model-v0.11 · fallen posts in tall grass (candidate)

| | |
|---|---|
| Status | **candidate**: model-v0.5 stays the default |
| Date | 2026-12-11 (scored 2026-12-12) |
| Parent | model-v0.5 (fine-tuned) |
| Code | `0d1aa2e` (`tools/make_dataset.py --tall-grass` from `b6b093c`; training and eval scripts as for model-v0.10) |
| Files | `fence-yolo11n-v0.11.pt`, `.onnx` (416×640); no Jetson engine; sha256 in [models.json](../../models.json) |

## Why

model-v0.10 learned the winter look of the owner's field: the bushes were no longer cows and the standing posts were
found, on real frames too. But the real fallen posts got a box in 3 of 431 frames. In the simulator they were easy, and
in the real field they lie part hidden in tall dry grass. `tools/make_dataset.py --tall-grass` (b6b093c) renders them
that way. On the six winter test farms rendered again with it, model-v0.10's `fallen_post` mAP50 falls from 0.676 to
0.13 ([model-v0.10's record](../model-v0.10/README.md)). The simulator now misses them where the real field does. This
run trains on those frames.

## Data and training

- **Data:** model-v0.10's 13,200 training frames plus the 3,600 frames of `drone_yolo_tall_stream`
  ([datasets.json](../../datasets.json)). These are 24 new winter farms (seeds 450–473) with tall dry grass along the
  fence, in patches and over each fallen post, and 6 fallen posts per farm. The fallen posts lie at an angle to the
  fence and are weathered. A depth camera boxes each one by the part the grass leaves visible, and drops it when less
  than a third shows. Like the winter frames, they have no wire or `wire_break` boxes. 16,800 frames, 11,605 of them
  JPEG ([data.yaml](data.yaml)). One change from model-v0.10: the data.
- **Validation:** model-v0.10's 2,400 frames plus the 600 tall-grass validation frames at `-q:v 4`.
- **Training:** as model-v0.10. YOLO11n from model-v0.5, 8 epochs at 640 px, batch 8, M2 GPU (MPS), AdamW lr
  0.000909, 3 warm-up epochs, mosaic off for the last 3, 15-minute cooling breaks. **2.3 h of training.**
  - Epochs 1–3 took 16–18 minutes each.
  - Epoch 4 took 28 minutes, with memory short and the swap full.
  - The run was paused after epoch 5, the Mac restarted (swap 6 GB → 0.3 GB), and the run resumed from `last.pt`.
  - Epochs 6–8 then took 14 minutes each ([args.yaml](args.yaml), [results.csv](results.csv)).

| Epoch | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| 1 | 0.895 | 0.686 | 0.902 | 0.814 |
| 2 | 0.896 | 0.684 | 0.889 | 0.823 |
| 3 | 0.900 | 0.698 | 0.897 | 0.829 |
| 4 | 0.904 | 0.693 | 0.916 | 0.833 |
| 5 | 0.914 | 0.725 | 0.913 | 0.861 |
| 6 | 0.919 | 0.716 | 0.926 | 0.853 |
| 7 | 0.925 | 0.742 | 0.917 | 0.869 |
| **8** | **0.931** | **0.752** | 0.927 | 0.873 |

Epoch 8 is the model. Final per-class mAP50: post 0.983, wire 0.993, `wire_break` 0.800 (precision 0.90, recall
0.62), `fallen_post` 0.877, `branch` 0.953, cow 0.945, sheep 0.962. The validation set now includes the tall-grass
frames, so mAP50 over all classes is not comparable with model-v0.10's 0.945. `wire_break` is comparable, though: its
labels are all in model-v0.5's 1,800 frames, the same in both runs. There it falls from 0.822 (recall 0.69) to 0.800
(recall 0.62).

## Scores

### The tall-grass test farms: better, still low

The same six winter test farms as model-v0.10's (seeds 440–445, 2 of each post look, 900 frames), plain and with
`--tall-grass`. They were rendered after model-v0.10 and are used for nothing else
([eval_tall_grass.json](eval_tall_grass.json)). Compressed like the stream (`-q:v 4`):

| mAP50 | all | post | `fallen_post` | `branch` | cow | sheep |
|---|---|---|---|---|---|---|
| Tall grass: model-v0.10 | 0.729 | 0.812 | 0.130 | 0.870 | 0.951 | 0.883 |
| Tall grass: **model-v0.11** | **0.771** | **0.828** | **0.237** | **0.884** | **0.969** | **0.935** |
| Plain winter: model-v0.10 | 0.842 | 0.847 | 0.676 | 0.809 | 0.957 | 0.918 |
| Plain winter: **model-v0.11** | **0.856** | 0.841 | 0.659 | **0.843** | **0.973** | **0.963** |

On the PNG frames: tall grass 0.732 → 0.780 (`fallen_post` 0.134 → 0.291), plain 0.833 → 0.848 (0.641 → 0.639). No
false broken wire from 0.7 by either model.

**Fallen posts found from conf 0.5**, by post look (a label is found when a box of its class overlaps it by
IoU ≥ 0.3). In brackets: `fallen_post` boxes that match no label.

| | Tall grass: v0.10 | Tall grass: **v0.11** | Plain: v0.10 | Plain: **v0.11** |
|---|---|---|---|---|
| Concrete | 3 of 41 (1) | **9 of 41** (3) | 28 of 42 (11) | **32 of 42** (14) |
| White step-in | 0 of 18 | 0 of 18 | 4 of 17 | 1 of 17 |
| Dark step-in | 0 of 1 | 0 of 1 (1) | 0 of 3 | 0 of 3 (1) |

Fallen concrete posts in tall grass are found three times as often, but still only 22% of the time. Thin white
step-in posts lying flat are still missed in the grass. Without the grass, v0.11 finds fewer of them than v0.10 did:
1 of 17, down from 4.

![Three tall-grass test frames, the first with a labelled fallen post on farms 340, 341 and 342 (not chosen by result): labels left, model-v0.10 middle, model-v0.11 right. In rows 1 and 2 the post under the grass is hard to see even by eye, and neither model boxes it; in row 3 v0.11 finds the fallen concrete post at 0.57, v0.10 does not](tall-grass-test-examples.jpg)

Seen from steep above at 640 px, some posts the depth camera counts as a third visible are hard to make out by eye.
The test may be harder than the real field there. Part of the low score could be labels no detector can meet at this
size. That is worth checking before the next tall-grass set.

### model-v0.5's own sets: broken wires weaker

The 8 stream sets, posed like the flight and compressed like the stream ([eval_stream.json](eval_stream.json),
[benchmark/stream.json](../../benchmark/stream.json)). `wb_false` is the share of frames with a false broken wire
from 0.7.

| Set | mAP50 v0.5 → v0.10 → **v0.11** | `wire_break` mAP50 | `wb_false` |
|---|---|---|---|
| classic flight, mission pasture, JPEG | 0.963 → 0.971 → **0.963** | 0.79 → 0.84 → **0.79** | 0.0% → 0.2% → **0.2%** |
| rich flight, mission pasture, JPEG | 0.954 → 0.960 → **0.944** | 0.77 → 0.78 → **0.69** | 0.0% → 0.2% → **0.8%** |
| classic flight, test seeds 160–162, JPEG | 0.926 → 0.936 → **0.927** | 0.62 → 0.69 → **0.62** | 0.4% → 0.5% → **0.9%** |
| rich flight, test seeds 160–162, JPEG | 0.914 → 0.927 → **0.917** | 0.52 → 0.59 → **0.53** | 0.3% → 0.4% → **0.3%** |
| classic, test seeds 140–142, JPEG | 0.910 → 0.912 → **0.908** | 0.67 → 0.69 → **0.68** | 1.2% → 1.2% → **0.9%** |
| rich, test seeds 140–142, JPEG | 0.920 → 0.928 → **0.919** | 0.70 → 0.74 → **0.71** | 0.4% → 0.4% → **0.9%** |
| classic flight, mission pasture, PNG | 0.974 → 0.974 → **0.972** | 0.86 → 0.87 → **0.84** | 0.0% → 0.0% → **0.0%** |
| rich flight, mission pasture, PNG | 0.969 → 0.974 → **0.963** | 0.87 → 0.89 → **0.82** | 0.0% → 0.0% → **0.0%** |

mAP50 is lower than model-v0.10's on all 8 stream sets. Against model-v0.5 it is lower on 5, equal on 1 and higher
on 2, by at most 0.010. `wire_break` mAP50 is lower than model-v0.10's on all 8. False breaks rise on 3 sets and fall
on 2, to at most 0.9%: about one frame in 110.

The 9 shared held-out sets (PNG, [eval_heldout.json](eval_heldout.json)):
- **mAP50:** lower than model-v0.10's on 6, higher on 2 and equal on 1 (−0.007 to +0.007).
- **Test seeds 140–142:** 0.938 → 0.933 classic, 0.937 → 0.937 rich.
- **`wire_break` mAP50:** lower on all 9 (classic mission pasture 0.926 → 0.899; rich validation farms 0.878 → 0.844).
- **False breaks:** up on 3 (classic test seeds 0.1% → 0.7%, classic re-fly close-ups 0.5% → 1.0%).
- **`fallen_post`:** higher on 3, lower on 4 and equal on 2.

### The mission replay: the live rule clean, the corner closer

The recorded classic mission, 5 of 8 frames from conf 0.7, refined positions ([mission_replay.json](mission_replay.json)).

| | model-v0.5 | v0.10 | **model-v0.11** |
|---|---|---|---|
| F1 broken wire: frames that saw it (of 249), best conf | 66, 0.87 | 67, 0.93 | 68, 0.92 |
| False `wire_break` frames, conf ≥ 0.5 / ≥ 0.7 | 9 / 1 | 17 / 3 | **19 / 6** |
| Frames with a break box at the corner (57 m from F1), from 0.5 / 0.7 | 5 / 1 | 4 / 0 (best 0.665) | **7 / 2** (best 0.779) |
| Confirmed alerts | 3: 3 faults + 0 false | 3 + 0 false | **3: 3 faults + 0 false** (0.5, 0.5, 1.3 m) |

The live rule raises no false alert. Counting every box from 0.5 (still 5 of 8), it raises one: a broken wire at the
corner where model-v0.6 and model-v0.7 raised theirs (model-v0.10 raised none there). The corner is back near
model-v0.9's level (6 and 2).

### The real flight: the first real fallen posts boxed

`tools/video_eval.py` on the two videos of 2026-12-08 (15 fps, 1280 px), scored per frame against the owner's fault
windows ([real/video_windows.json](real/video_windows.json)). The footage stays out of git.

| From conf 0.5 | model-v0.5 | v0.10 | **model-v0.11** |
|---|---|---|---|
| 0004: frames with fallen posts in view (431) with a `fallen_post` box | 0 | 3 | **17** (2 from 0.7) |
| 0004: vegetation at 1:20 (15 frames) with a `branch` box | 0 | 0 | 0 |
| 0005: broken wire (60 frames) with a `wire_break` box | 0 | 0 | 0 |
| 0005: leaning post (68 frames) with a `fallen_post` box | 0 | 0 | **9** (2 from 0.7) |
| Fault-free frames (1,784) with a fault box | 0 | 2 | 7 `fallen_post` (0 from 0.7) |
| Frames with a cow or sheep box (no animal in view): 0004 / 0005 | 55% / 47% | 9% / 1.3% | **29%** / 1.8% |
| Alerts | 0 | 0 | 0 |

On the owner's 28 reviewed frames of video 0005 ([real/reviewed_0005.json](real/reviewed_0005.json)):
- **The leaning post** gets a box from 0.5 in **2 of its 11** labels, at 0.56 and 0.59, and a box from 0.05 in 6.
  model-v0.10's best was 0.17. `fallen_post` mAP50 is 0.671 → 0.726.
- **Other classes:** it boxes 1 of the 55 real posts and draws 1 false cow and 1 false sheep (model-v0.10: nothing
  from 0.5).

The real-beside-simulated demo (0:40–1:20 of 0004, boxes from 0.5, [real/demo_counts.json](real/demo_counts.json)):

| 400 frames, 250 in fault windows | Real: cow | Real: post | Real: `fallen_post` | Sim: `fallen_post` | Tall-grass sim: `fallen_post` |
|---|---|---|---|---|---|
| model-v0.10 | 66 | 246 | 2 (1 in a window) | 78 (55 in a window) | 4 (4) |
| **model-v0.11** | **118** (and 15 sheep) | **327** | **10 (8 in a window)** | **117 (91)** | **9 (9)** |

The real fallen posts move, for the first time:
- Video 0004: in 17 of 431 frames, up from 3.
- Video 0005's leaning post: in 9 of 68, up from 0.

That is still far from an alert. 5 of 8 frames from 0.7 within 5 m did not happen once. The false animals come back
on 0004: 29% of frames, up from 9% (model-v0.5: 55%). 0005 is almost unchanged.

### Real photos (TTPLA): fewer false faults

TTPLA, 1,242 drone photos of power lines, with no farm fence in them ([real/ttpla.json](real/ttpla.json)):

| Frames with a false box | v0.10 from 0.7 | **v0.11 from 0.7** | v0.10 from 0.5 | **v0.11 from 0.5** |
|---|---|---|---|---|
| broken wire | 0 | 0 | 3 | 3 |
| fallen post | 11 | **8** | 47 | 58 |
| branch | 11 | **4** | 52 | **42** |
| cow | 17 | **12** | 325 | **91** |
| sheep | 0 | 2 | 24 | **13** |

From 0.7, the false fallen posts and branches that model-v0.10 added go down. Real cables boxed as wire from 0.5: 190
of 1,231 photos (model-v0.10: 78). Real poles boxed as post: 10 of 333 (1).

## Decision

**Candidate; model-v0.5 stays the default.**

It does what it was trained for, in part:
- On the tall-grass test, fallen posts go from 0.13 to 0.24 mAP50, while the plain winter test holds.
- It is the first model to box real fallen posts, on both videos and on the reviewed frames.
- On TTPLA its false faults from 0.7 go down.

But it pays for it:
- Broken wires are weaker than model-v0.10's on all 17 of model-v0.5's sets.
- The replay has more false-break frames, and its corner is back near model-v0.9's level.
- The false animals come back on one real video.
- The real fallen posts are still boxed in too few frames for an alert.

It has not flown. Before any model replaces model-v0.5, it must win on the labelled real frames and in 10 simulated
patrols.

## What it teaches, and next

- **Training on fallen posts in tall grass carries over to the real field, but only a little.** The real fallen
  posts were boxed in 3 frames by model-v0.10; with this model it is 26 across the two videos. The direction is
  right. The amount is far from enough.
- **More frames without wire boxes cost broken wires.** The winter and tall-grass frames have no wire boxes, so the
  share of the mix from sets with wire labels falls from 73% to 57%. Same recipe and epochs, and `wire_break` drops
  below model-v0.10's on every set. The next mix should keep the broken-wire share. That could mean fewer winter frames, the wire-labelled frames
  repeated, or more epochs.
- **The tall-grass labels need a look.** Some fallen posts that are "a third visible" to the depth camera are not
  visible at 640 px from above. A rule on contrast or pixel size, as for the thin standing posts, could keep the test
  honest.
- **The labelled real frames decide.** The 149 drafted frames of video 0004, once reviewed in PatrolBox, give the
  real scores, and a fine-tune on real frames is the next honest run.
- **Thin white posts lying flat are still unsolved** (0 of 18 in tall grass). Rotated boxes, or a "fallen" decided
  from the post's angle, remain the open experiment.

## Files

| File | Content |
|---|---|
| [args.yaml](args.yaml) | Ultralytics arguments (as saved by the last resumed session) |
| [results.csv](results.csv) | Losses and validation metrics per epoch |
| [data.yaml](data.yaml) | The training mix: model-v0.10's plus the tall-grass farms |
| [eval_tall_grass.json](eval_tall_grass.json) | `tools/eval_sets.py` on the six winter test farms, plain and with tall grass (q4 and PNG), model-v0.10 and v0.11; per-class and by-post-look scores |
| [eval_stream.json](eval_stream.json) | `tools/eval_sets.py`: the 8 stream sets, model-v0.11 (the others' in the benchmark) |
| [eval_heldout.json](eval_heldout.json) | `tools/eval_sets.py`: the 9 shared held-out sets, model-v0.11 |
| [mission_replay.json](mission_replay.json) | `tools/eval_mission.py` on the recorded classic mission, and the break boxes at the corner 57 m from F1 |
| [tall-grass-test-examples.jpg](tall-grass-test-examples.jpg) | Three tall-grass test frames: labels, model-v0.10, model-v0.11 |
| [real/video_windows.json](real/video_windows.json) | `tools/video_eval.py` on the two real videos of 2026-12-08, model-v0.5, v0.10 and v0.11, against the owner's fault windows |
| [real/reviewed_0005.json](real/reviewed_0005.json) | model-v0.10 and v0.11 on the owner's 28 reviewed frames of video 0005 (the frames stay local) |
| [real/demo_counts.json](real/demo_counts.json) | Boxes per class on the real-beside-simulated demo, plain and tall-grass simulated halves |
| [real/ttpla.json](real/ttpla.json) | `tools/ttpla_check.py` on the 1,242 TTPLA photos, model-v0.11 |
