# model-v0.12 · model-v0.11's mix with the broken-wire share restored (not adopted)

| | |
|---|---|
| Status | **not adopted**: model-v0.5 stays the default, model-v0.11 stays a candidate |
| Date | 2026-12-12 |
| Parent | model-v0.5 (fine-tuned) |
| Code | `a501635` (training and eval scripts as for model-v0.11) |
| Files | `fence-yolo11n-v0.12.pt`, `.onnx` (416×640); no Jetson engine; sha256 in [models.json](../../models.json) |

## Why

model-v0.11 was the first model to box real fallen posts, but its broken wires were weaker than model-v0.10's on all
17 of model-v0.5's sets ([model-v0.11's record](../model-v0.11/README.md)). The suspected cause was dilution. The
winter and tall-grass frames have no wire boxes, so the share of the mix from sets with wire labels fell from 73% to
57%, and the share of frames with a broken wire from 20.8% to 16.4%. This run tests that: it puts both shares back
where they were in model-v0.10's mix and changes nothing else.

## Data and training

- **Data:** model-v0.11's mix with fewer frames that have no wire boxes:
  - 1,200 winter frames of `drone_yolo_winter_stream` (model-v0.11: 3,600);
  - 2,400 tall-grass frames of `drone_yolo_tall_stream` (3,600);
  - the same 9,600 frames from model-v0.5's sets ([datasets.json](../../datasets.json)).

  13,200 frames, 8,860 of them JPEG ([data.yaml](data.yaml)). Frames from sets with wire labels: 73%; frames with a
  broken wire: 20.8%, both as in model-v0.10's mix. The winter and tall-grass frames carry 97 and 192 fallen-post
  labels (model-v0.11: 278 and 288).
- **Validation:** model-v0.11's 3,000 frames, unchanged.
- **Training:** as model-v0.11. YOLO11n from model-v0.5, 8 epochs at 640 px, batch 8, M2 GPU (MPS), AdamW lr
  0.000909, 3 warm-up epochs, mosaic off for the last 3, 15-minute cooling breaks. **2.2 h of training.**
  - Epoch 1 took 39 minutes: the Mac went to idle sleep 4 seconds after the start and slept, apart from short
    maintenance wakes, until 07:41. `caffeinate -i` did not stop a sleep that was already starting.
  - From epoch 3 on, `caffeinate -s` (no system sleep on mains power) ran beside it. Epochs 2–8 then took 12–17
    minutes each, with validation ([args.yaml](args.yaml), [results.csv](results.csv)).

| Epoch | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| 1 | 0.880 | 0.667 | 0.912 | 0.792 |
| 2 | 0.888 | 0.674 | 0.894 | 0.816 |
| 3 | 0.879 | 0.673 | 0.902 | 0.802 |
| 4 | 0.897 | 0.702 | 0.890 | 0.835 |
| 5 | 0.903 | 0.711 | 0.894 | 0.832 |
| 6 | 0.919 | 0.719 | 0.933 | 0.848 |
| 7 | 0.922 | 0.736 | 0.915 | 0.872 |
| **8** | **0.929** | **0.750** | 0.934 | 0.870 |

Epoch 8 is the model. Final per-class mAP50: post 0.980, wire 0.993, `wire_break` 0.825 (precision 0.90, recall
0.68), `fallen_post` 0.875, `branch` 0.950, cow 0.934, sheep 0.946. The validation set is model-v0.11's, so these
compare directly: mAP50 0.931 → 0.929, `wire_break` 0.800 → 0.825 (model-v0.10: 0.822), `fallen_post` 0.877 → 0.875.
On validation, broken wires came back to model-v0.10's level. The test sets below say otherwise.

## Scores

### The tall-grass test farms: most of model-v0.11's gain lost

The same six winter test farms as model-v0.11's (seeds 440–445, 900 frames), plain and with `--tall-grass`
([eval_tall_grass.json](eval_tall_grass.json)). Compressed like the stream (`-q:v 4`):

| mAP50 | all | post | `fallen_post` | `branch` | cow | sheep |
|---|---|---|---|---|---|---|
| Tall grass: model-v0.10 | 0.729 | 0.812 | 0.130 | 0.870 | 0.951 | 0.883 |
| Tall grass: model-v0.11 | 0.771 | 0.828 | 0.237 | 0.884 | 0.969 | 0.935 |
| Tall grass: **model-v0.12** | 0.741 | 0.814 | **0.174** | 0.883 | 0.949 | 0.887 |
| Plain winter: model-v0.10 | 0.842 | 0.847 | 0.676 | 0.809 | 0.957 | 0.918 |
| Plain winter: model-v0.11 | 0.856 | 0.841 | 0.659 | 0.843 | 0.973 | 0.963 |
| Plain winter: **model-v0.12** | 0.817 | 0.831 | **0.572** | 0.817 | 0.950 | 0.914 |

On the PNG frames: tall grass 0.780 → 0.745 (`fallen_post` 0.291 → 0.216), plain 0.848 → 0.807 (0.639 → 0.565). No
false broken wire from 0.7.

**Fallen posts found from conf 0.5**, by post look (IoU ≥ 0.3; in brackets, `fallen_post` boxes that match no label):

| | Tall grass: v0.10 / v0.11 / **v0.12** | Plain: v0.10 / v0.11 / **v0.12** |
|---|---|---|
| Concrete | 3 (1) / 9 (3) / **4 (1)** of 41 | 28 (11) / 32 (14) / **22 (8)** of 42 |
| White step-in | 0 / 0 / **0** of 18 | 4 / 1 / **0** of 17 |
| Dark step-in | 0 / 0 (1) / **0** of 1 | 0 / 0 (1) / **0** of 3 |

With a third fewer tall-grass frames and two thirds fewer winter frames, the fallen posts fall below both parents'
level on the plain winter test, and most of the tall-grass gain is gone.

### model-v0.5's own sets: broken wires halfway back

The 8 stream sets ([eval_stream.json](eval_stream.json), [benchmark/stream.json](../../benchmark/stream.json)).
`wb_false` is the share of frames with a false broken wire from 0.7.

| Set | mAP50 v0.10 → v0.11 → **v0.12** | `wire_break` mAP50 | `wb_false` |
|---|---|---|---|
| classic flight, mission pasture, JPEG | 0.971 → 0.963 → **0.964** | 0.836 → 0.787 → **0.788** | 0.2% → 0.2% → **0.2%** |
| rich flight, mission pasture, JPEG | 0.960 → 0.944 → **0.960** | 0.784 → 0.687 → **0.772** | 0.2% → 0.8% → **1.0%** |
| classic flight, test seeds 160–162, JPEG | 0.936 → 0.927 → **0.929** | 0.685 → 0.619 → **0.633** | 0.5% → 0.9% → **1.2%** |
| rich flight, test seeds 160–162, JPEG | 0.927 → 0.917 → **0.923** | 0.590 → 0.527 → **0.548** | 0.4% → 0.3% → **0.8%** |
| classic, test seeds 140–142, JPEG | 0.912 → 0.908 → **0.911** | 0.689 → 0.679 → **0.687** | 1.2% → 0.9% → **2.0%** |
| rich, test seeds 140–142, JPEG | 0.928 → 0.919 → **0.924** | 0.741 → 0.706 → **0.719** | 0.4% → 0.9% → **0.8%** |
| classic flight, mission pasture, PNG | 0.974 → 0.972 → **0.972** | 0.865 → 0.841 → **0.848** | 0.0% → 0.0% → **0.0%** |
| rich flight, mission pasture, PNG | 0.974 → 0.963 → **0.968** | 0.887 → 0.815 → **0.827** | 0.0% → 0.0% → **0.0%** |

`wire_break` mAP50 is above model-v0.11's on all 8 (+0.001 to +0.085) and below model-v0.10's on all 8 (−0.002 to
−0.060). False breaks are higher than model-v0.10's on 5 sets and equal on 3, up to 2.0%: one frame in 50.

The 9 shared held-out sets (PNG, [eval_heldout.json](eval_heldout.json)):
- **mAP50:** higher than model-v0.10's on 6, lower on 3 (−0.002 to +0.009). Test seeds 140–142: 0.938 → 0.939
  classic, 0.937 → 0.940 rich.
- **`wire_break` mAP50:** above model-v0.11's on all 9. Against model-v0.10's: higher on 5, lower on 4 (−0.022 to
  +0.007). Both mission pastures are among the lower 4 (classic 0.926 → 0.908, rich 0.892 → 0.870).
- **False breaks:** against model-v0.10, higher on 3, lower on 2 and equal on 4, by at most 0.2 points.

### The mission replay: a false alert with the live rule

The recorded classic mission, 5 of 8 frames from conf 0.7, refined positions ([mission_replay.json](mission_replay.json)).

| | model-v0.10 | model-v0.11 | **model-v0.12** |
|---|---|---|---|
| F1 broken wire: frames that saw it (of 249), best conf | 67, 0.93 | 68, 0.92 | 69, 0.90 |
| False `wire_break` frames, conf ≥ 0.5 / ≥ 0.7 | 17 / 3 | 19 / 6 | **27 / 11** |
| Frames with a break box at the corner (57 m from F1), from 0.5 / 0.7 | 4 / 0 (best 0.665) | 7 / 2 (best 0.779) | **6 / 6** (best 0.80) |
| Confirmed alerts | 3: 3 faults + 0 false | 3 + 0 false | **4: 3 faults + 1 false** |

The three faults are found (0.5, 0.5 and 1.4 m). But the live rule now raises a false broken wire at the corner
57 m from F1, where model-v0.6 and model-v0.7 raised theirs. model-v0.11 had boxes there from 0.7 in 2 frames,
model-v0.12 in 6: enough for 5 of 8.

### The real flight: the real fallen posts lost again

`tools/video_eval.py` on the two videos of 2026-12-08, scored per frame against the owner's fault windows
([real/video_windows.json](real/video_windows.json)). The footage stays out of git.

| From conf 0.5 | model-v0.5 | v0.10 | v0.11 | **model-v0.12** |
|---|---|---|---|---|
| 0004: frames with fallen posts in view (431) with a `fallen_post` box | 0 | 3 | 17 | **0** |
| 0004: vegetation at 1:20 (15 frames) with a `branch` box | 0 | 0 | 0 | 0 |
| 0005: broken wire (60 frames) with a `wire_break` box | 0 | 0 | 0 | 0 |
| 0005: leaning post (68 frames) with a `fallen_post` box | 0 | 0 | 9 | **0** |
| Fault-free frames (1,784) with a fault box | 0 | 2 | 7 | **0** |
| Frames with a cow or sheep box (no animal in view): 0004 / 0005 | 55% / 47% | 9% / 1.3% | 29% / 1.8% | **17%** / 0.9% |
| Alerts | 0 | 0 | 0 | 0 |

On the owner's 28 reviewed frames of video 0005 ([real/reviewed_0005.json](real/reviewed_0005.json)):
- **The leaning post** gets no box from 0.5 in its 11 labels; its best is 0.09 (model-v0.11: 0.59, 2 found).
  `fallen_post` mAP50 is 0.650 (model-v0.10: 0.671, model-v0.11: 0.726).
- **Other classes:** none of the 55 real posts is boxed, and it draws 2 false cows.

The real-beside-simulated demo (0:40–1:20 of 0004, boxes from 0.5, [real/demo_counts.json](real/demo_counts.json)):

| 400 frames, 250 in fault windows | Real: cow | Real: post | Real: `fallen_post` | Sim: `fallen_post` | Tall-grass sim: `fallen_post` |
|---|---|---|---|---|---|
| model-v0.10 | 66 | 246 | 2 (1 in a window) | 78 (55 in a window) | 4 (4) |
| model-v0.11 | 118 (and 15 sheep) | 327 | 10 (8 in a window) | 117 (91) | 9 (9) |
| **model-v0.12** | 100 | 215 | **0** | 70 (49) | 3 (3) |

### Real photos (TTPLA): fewer false fallen posts, a false broken wire

TTPLA, 1,242 drone photos of power lines, with no farm fence in them ([real/ttpla.json](real/ttpla.json)):

| Frames with a false box | v0.11 from 0.7 | **v0.12 from 0.7** | v0.11 from 0.5 | **v0.12 from 0.5** |
|---|---|---|---|---|
| broken wire | 0 | **1** | 3 | 9 |
| fallen post | 8 | **1** | 58 | **10** |
| branch | 4 | 7 | 42 | 54 |
| cow | 12 | 16 | 91 | 127 |
| sheep | 2 | **0** | 13 | **3** |

Fewer false fallen posts, in line with its weaker fallen posts above, and a false broken wire from 0.7 again
(model-v0.9, v0.10 and v0.11: none; model-v0.6 and v0.8: 2). Real cables boxed as wire from 0.5: 152 of 1,231
photos (model-v0.11: 190). Real poles boxed as post: 3 of 333 (10).

## Decision

**Not adopted; model-v0.5 stays the default and model-v0.11 stays a candidate.**

It answers its question, and the answer is no: restoring the broken-wire share of the mix does not give model-v0.10's
broken wires and model-v0.11's fallen posts at once.
- **Broken wires:** back to model-v0.10's level on validation and on the held-out PNG sets, but only halfway on the
  stream sets, below model-v0.10 on all 8.
- **False broken wires:** the most of the three, on the stream sets and in the replay, and one false alert with the
  live rule at the corner 57 m from F1.
- **Fallen posts:** most of model-v0.11's tall-grass gain is lost, the plain winter test falls below both parents, and
  the real fallen posts get no box at all.

## What it teaches, and next

- **The dilution was real but not the whole story.** Putting the shares back raised `wire_break` on every set over
  model-v0.11, so the mix share matters. But it did not reach model-v0.10 on the JPEG stream sets, and the false
  breaks went up, not down. Why they went up is not clear from these runs.
- **The fallen posts need the frames.** A third fewer tall-grass frames and two thirds fewer winter frames cost most of
  what model-v0.11 learned. The tall-grass and winter frames cannot be cut to make room.
- **Next: model-v0.11's full mix, starting from model-v0.10 instead of model-v0.5.** model-v0.10 already has the
  winter look and model-v0.5's broken wires; the tall-grass frames would then build on that rather than compete with
  it.
- **The labelled real frames still decide.** The real fallen posts are boxed in too few frames by any model. The
  drafted frames of video 0004, once reviewed in PatrolBox, give the real test more than 11 faults.
- **The thin-wire fix is now model-v0.13** (planned, [retraining log](../../../docs/retraining-log.md)).

## Files

| File | Content |
|---|---|
| [args.yaml](args.yaml) | Ultralytics arguments (as saved by the last resumed session) |
| [results.csv](results.csv) | Losses and validation metrics per epoch |
| [data.yaml](data.yaml) | The training mix: model-v0.11's with 1,200 winter and 2,400 tall-grass frames |
| [eval_tall_grass.json](eval_tall_grass.json) | `tools/eval_sets.py` on the six winter test farms, plain and with tall grass (q4 and PNG), model-v0.11 and v0.12; per-class and by-post-look scores |
| [eval_stream.json](eval_stream.json) | `tools/eval_sets.py`: the 8 stream sets, model-v0.12 (the others' in the benchmark) |
| [eval_heldout.json](eval_heldout.json) | `tools/eval_sets.py`: the 9 shared held-out sets, model-v0.12 |
| [mission_replay.json](mission_replay.json) | `tools/eval_mission.py` on the recorded classic mission, and the break boxes at the corner 57 m from F1 |
| [real/video_windows.json](real/video_windows.json) | `tools/video_eval.py` on the two real videos of 2026-12-08, model-v0.5, v0.10, v0.11 and v0.12, against the owner's fault windows |
| [real/reviewed_0005.json](real/reviewed_0005.json) | model-v0.11 and v0.12 on the owner's 28 reviewed frames of video 0005 (the frames stay local) |
| [real/demo_counts.json](real/demo_counts.json) | Boxes per class on the real-beside-simulated demo, plain and tall-grass simulated halves |
| [real/ttpla.json](real/ttpla.json) | `tools/ttpla_check.py` on the 1,242 TTPLA photos, model-v0.12 |
