# ground-v0.2 · more fallen posts

| | |
|---|---|
| Status | **retired**: the default on main for a day (2026-12-05), replaced by [ground-v0.3](../ground-v0.3) before a platform release shipped it: on thin steel wire it found 30 of 50 faults in 10 live patrols, ground-v0.3 50 of 50. Still selectable with `engine:=/models/ground-yolo11n-v0.2-fp16.engine class_conf:=fallen_post=0.5`. Better than [ground-v0.1](../ground-v0.1) on every offline check, and as good live on the classic fence (2026-12-05: 10 of 10 patrols, 50 of 50 faults, 0 false alerts). Released as [ground-v0.2](https://github.com/CosminBMemetea/querra-fence/releases/tag/ground-v0.2) with platform v0.14.0 |
| Date | 2026-11-26 |
| Parent | ground-v0.1 (fine-tuned) |
| Code | `5ab9979` (`make_ground_dataset.py --focus --posts-down`) |
| Files | `ground-yolo11n-v0.2.pt` (5,485,786 bytes, sha256 `5a8a9dafca3f312bc118969129c5d3d3cc5f421e4c9b778e99c7523cf71af9f0`), `ground-yolo11n-v0.2.onnx` 416×640 (10,610,502 bytes, sha256 `0eb81e25f9f943849fd084992002eb55681495841fda169ba1e84f5ab45cf8c9`); Jetson engine `ground-yolo11n-v0.2-fp16.engine` (8,198,364 bytes, sha256 `722dddae7fff6062a1298fe80bb0ab615a1ad87f51a109064e1cdbe4679b1420`) |

## Why

ground-v0.1 found every fault in 10 live patrols, but only because fallen posts count from conf 0.5. At 0.7, the
threshold of the other faults, the first live patrols missed F3, offline it missed 4 of the 8 fallen posts in three
new forests, and on its test forests 0.7 kept 52% of them. The fallen post was its rarest class: 372 labels
against 812 broken wires and 693 branches. ground-v0.2 adds fallen-post data.

## Data

| Dataset | Split | Frames | Role |
|---|---|---|---|
| `ground_yolo_stream` (seeds 500–511), as ground-v0.1 | train | 3,600 | train |
| `ground_yolo_fp_stream`: 6 new enclosures (seeds 520–525) with 4–6 fallen posts each, 70% of the poses near a fault and 70% of those near a fallen post; 1,143 frames JPEG like the stream | train | 1,500 | train |
| `ground_yolo_stream` (seeds 512–513), as ground-v0.1 | val | 600 | epoch choice |
| `ground_yolo_stream` (seeds 900–902), as ground-v0.1 | test | 600 | scoring only |
| The patrol of `forest.json` and of three random forests (seeds 700–702), JPEG `-q:v 4` | test | 3,293 | scoring only |

Training labels: fallen posts **908** (ground-v0.1: 372), broken wires 970, branches 798
([datasets.json](../../datasets.json), mix in [data.yaml](data.yaml)). The new enclosures come from the same
generator with seeds outside every other range; nothing from the validation, test or patrol worlds was trained on.

## Training

Fine-tuned from ground-v0.1 for 8 epochs at 640 px, batch 16, on the laptop CPU (Apple M2, 8 GB). AdamW, lr 0.000909,
3 warm-up epochs, mosaic off for the last 3 ([args.yaml](args.yaml), [results.csv](results.csv)). 2.4 h of
training, 3.0 h with the breaks. The last epoch was the best, and the scores were still rising.

| Epoch | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| 1 | 0.923 | 0.731 | 0.913 | 0.873 |
| 2 | 0.922 | 0.714 | 0.897 | 0.869 |
| 4 | 0.932 | 0.733 | 0.937 | 0.879 |
| 6 | 0.946 | 0.759 | 0.926 | 0.894 |
| **8** | **0.956** | **0.786** | 0.946 | 0.900 |

ground-v0.1 ended at 0.933 / 0.736 on the same validation frames.

Cooling breaks: `tools/train_with_breaks.py` stopped after epoch 2 for 15 minutes. A VS Code restart ended that
break, and the run was restarted detached (`( nohup … & )`). A shell without job control starts such a job with
Ctrl+C (SIGINT) ignored, the training process inherited that, and the stop for the next break did nothing: epochs 3–8
ran in one session of 1.8 h. The weights are what an uninterrupted run gives; the laptop just got fewer breaks. Since
then the script resets SIGINT before it starts training and terminates a run that ignores the stop.

## Offline scores

### Test enclosures

The 3 enclosures of the test seeds, JPEG like the stream ([eval_test.json](eval_test.json)).

| mAP50 | ground-v0.1 | **ground-v0.2** |
|---|---|---|
| all classes | 0.957 | **0.979** |
| post | 0.980 | 0.989 |
| wire | 0.950 | 0.961 |
| `wire_break` | 0.957 | **0.982** |
| `fallen_post` | 0.942 | **0.993** |
| `branch` | 0.958 | **0.972** |

Precision 0.963 (0.928), recall 0.927 (0.909), mAP50-95 0.813 (0.764).

### Each fault class at the alert thresholds

The alerts count a sighting from a confidence threshold, so this is the table that matters: recall and precision per
fault class, and the frames with a false box of that class ([thresholds.json](thresholds.json); a box is right when
it overlaps a labelled one of its class by IoU 0.3).

| Test enclosures (600 frames) | ground-v0.1 | **ground-v0.2** |
|---|---|---|
| Fallen posts (61) from **0.7**: recall / precision / frames with a false one | 0.52 / 1.00 / 0.0% | **0.82 / 1.00 / 0.0%** |
| Fallen posts from 0.5 (the live rule today) | 0.90 / 0.95 / 0.5% | **0.95 / 0.98 / 0.2%** |
| Broken wires (141) from 0.7 | 0.83 / 0.97 / 0.7% | 0.85 / 0.98 / 0.5% |
| Branches (114) from 0.7 | 0.88 / 0.99 / 0.2% | 0.88 / 1.00 / 0.0% |

| Validation enclosures (600 frames) | ground-v0.1 | **ground-v0.2** |
|---|---|---|
| Fallen posts (76) from **0.7** | 0.62 / 1.00 / 0.0% | **0.76 / 1.00 / 0.0%** |
| Fallen posts from 0.5 | 0.86 / 0.97 / 0.3% | 0.91 / 0.99 / 0.2% |
| Broken wires (126) from 0.7 | 0.68 / 0.93 / 1.2% | 0.72 / 0.94 / 1.0% |
| Branches (126) from 0.7 | 0.76 / 1.00 / 0.0% | 0.81 / 1.00 / 0.0% |

Better or equal everywhere the alerts look. One step back where they don't: broken-wire recall below 0.7 (test at
0.5: 0.94 → 0.93; validation at 0.6: 0.84 → 0.79), with no more false broken wires at any threshold.

### Four patrols

The patrol of the forest the robot drives and of three random forests never trained on (seeds 700–702), one frame
every 0.5 m, scored by `tools/ground_patrol_eval.py` as the alert chain counts: 5 of 8 frames, a find when a fault of
its class lies within 4 m ([patrols/](patrols)).

| Patrol | Faults | ground-v0.1, every fault from 0.7 | **ground-v0.2, every fault from 0.7** | ground-v0.2, fallen posts from 0.5 |
|---|---|---|---|---|
| The forest | 5 | 5 of 5, 0 false | **5 of 5, 0 false** | 5 of 5, 0 false |
| Forest 700 | 8 | 7 of 8, 0 false | **8 of 8, 0 false** | 8 of 8, 0 false |
| Forest 701 | 8 | 6 of 8, 0 false | **8 of 8, 0 false** | 8 of 8, 0 false |
| Forest 702 | 8 | 7 of 8, 0 false | **8 of 8, 0 false** | 8 of 8, 0 false |
| **All four** | 29 | 25 of 29, 0 false | **29 of 29, 0 false** | 29 of 29, 0 false |

![Every fallen post on the four patrols: frames that show it at conf 0.7](fallen-posts-conf0.7.png)

- **Fallen posts:** at 0.7 each shows in 6–7 frames (ground-v0.1: 4–6); from 0.5, in 7–10 (ground-v0.1: 7–8).
- **The other faults** hardly moved: broken wires in 12–16 frames, branches in 12–15, each within 2 frames of
  ground-v0.1.
- **False frames:** a fault class where the scorer sees none. In the forest, one frame with a branch on a bush behind
  the wire (ground-v0.1: 4); it never lasts 5 of 8 frames. The others are the real faults seen from 4.1–6.9 m, just
  beyond the 4 m the scorer matches within: a broken wire in forests 701 and 702, and fallen post P1 in forest 702.

### Fence looks: a stress test

Every ground model so far learned one fence look: strands drawn as rods 3.6 cm thick, glowing yellow, and grey where a
break cut the current. A real fence's conductors are 2.5 mm steel, 3 mm polywire, 6 mm polyrope or 4 cm tape, and none
glows. The same 3 test forests were rendered in each look (`make_ground_dataset.sh --fence-look`, code `da01160`), at 3x
supersampling so that a wire thinner than a pixel shows as the faint line a camera records, and compressed like the
stream ([fence_looks/looks.json](fence_looks/looks.json)).

| ground-v0.2, 600 test frames per look | mAP50 | `wire` mAP50 | Broken wires found from 0.7 | Fallen posts from 0.7 | Branches from 0.7 |
|---|---|---|---|---|---|
| Classic (as trained) | 0.977 | 0.962 | 86% | 82% | 86% |
| Polytape, 40 mm white | **0.983** | 0.965 | 78% | 79% | 87% |
| Polyrope, 6 mm white | **0.971** | 0.922 | 81% | 78% | 93% |
| Steel wire, 2.5 mm grey | 0.777 | **0.436** | **17%** | 63% | 83% |
| Polywire, 3 mm yellow | 0.669 | **0.196** | **1%** | 55% | 84% |

- **Thick conductors are fine:** on tape and rope the model scores as on the look it learned, so it learned the fence,
  not the yellow.
- **Thin wire is not:** the wire itself is mostly missed and broken wires almost never reach 0.7. Fallen posts drop too
  (the dragged-down wires are part of how the model sees them). Posts and branches hold. No look adds false boxes
  (0-0.8% of frames at 0.7).
- **The rendering is not the cause:** the classic look supersampled scores 0.977, the original test set 0.979.
- **Part of it is the camera.** 640 pixels across 100 degrees: a 2.5 mm wire 1.9 m away covers half a pixel. A real
  robot needs about 2,000 pixels across, a narrower lens or a closer route to see it as a line.

ground-v0.1 is lower in every look (steel 0.752, polywire 0.649).

![One broken wire, close up, in each look: found (red) or not](fence_looks/broken-wire-by-look.jpg)

## Live on the Jetson

2026-12-05. Gazebo's forest on the Mac; on the Jetson, `./ros.sh ugv tcp://<mac>:5611 pose:=slam
slam:=localization detect:=true engine:=/models/ground-yolo11n-v0.2-fp16.engine`, with today's alert rule (fallen
posts from conf 0.5, the others from 0.7). The engine was built on the Jetson from the released ONNX (TensorRT 10.3
FP16: 3.42 ms median on the GPU, 291 inferences/s, [trtexec.txt](trtexec.txt)). This time the Mac and the Jetson
were on different networks, linked over Tailscale (about 40 ms round trip); ground-v0.1's series ran on one Wi-Fi.

**10 patrols in a row, each from a clean start** (`tools/ugv_series.sh 10 … detect:=true engine:=…`, with `MAC_IP`
and `JETSON_SSH_OPTS` for Tailscale; [live/series.txt](live/series.txt)): **10 of 10 loops completed, 50 of 50
faults found, 0 false alerts**, as ground-v0.1.

| Fault | Alerts | Distance to the fault: median (max) | Lowest alert conf | 0.5 m steps near it that show it, live rule | … at conf 0.7 |
|---|---|---|---|---|---|
| F1 broken wire | 10 | 1.2 m (1.3) | 0.81 | 11–12 of 12 | 11–12 of 12 |
| F2 branch | 10 | 0.9 m (1.1) | 0.91 | 12–14 of 13–15 | 12–14 of 13–15 |
| F3 fallen post | 10 | 0.4 m (0.4) | **0.76** (ground-v0.1: 0.58) | 6–7 of 12–14 (5 needed) | **5–6** of 12–14 |
| F4 broken wire | 10 | 1.0 m (1.2) | 0.80 | 12–13 of 12–14 | 12–13 of 12–14 |
| F5 branch | 10 | 0.5 m (0.7) | 0.92 | 10–12 of 11–13 | 10–12 of 11–13 |

The same faults as ground-v0.1, each alert as close to its fault, and the fallen post with more confidence: its
weakest alert scored 0.76 where ground-v0.1's scored 0.58. Under the live rule the fallen post shows in as many steps
as with ground-v0.1 (6–7, 5 needed).

**Fallen posts at conf 0.7.** Live, 5–6 steps near F3 show it at 0.7, one fewer than the 6–7 offline frames, as
ground-v0.1's patrols suggested. A replay of the logged steps with every class at 0.7 (5 of 8 consecutive steps
within 5 m of the post; a replay, not the alert node) confirms F3 in 10 of 10 patrols, with no step to spare in some.
`class_conf` stays at fallen posts from 0.5: one step fewer would miss the post.

The route: 99.7–99.8% in 673–681 s, off the route 0.17–0.19 m at the 95th percentile, SLAM median 0.26–0.27 m, max
0.84–0.99 m, except patrol 3: 1.67 m, near F2 at (162, 5), the stretch where two other patrols also had their largest
error. No obstacle stops. Link gaps over 1 s: 3 in patrol 5 (the longest 1.28 s) and 1 in patrol 6, none in the
others; ground-v0.1's series on one Wi-Fi had none. They changed no alert.

**Thin wire, live:** on the same forest with its fence in 2.5 mm steel wire, 10 repeat patrols (2026-12-06) found 30
of 50 faults with no false alert: both broken wires missed in every patrol, as its stress test predicted offline
([live/steel-series.txt](live/steel-series.txt)). F1 showed in no step, even counted from conf 0.5; F4 in 1–4 of
13–16 steps at 0.7 (5 of the best 8 needed). The branches and the fallen post as on the classic fence. ground-v0.3
found 50 of 50 there ([ground-v0.3, thin wire live](../ground-v0.3#thin-wire-live)).

## Decision

**Default for a day, then retired.** It met the goal set for it offline: every fallen post found with every fault
class at 0.7, in all four patrols, with no false alert and no class worse at the thresholds the alerts use. Live on
the Jetson it was as good as ground-v0.1 (50 of 50, 0 false) with a more confident fallen post, the bar the release
set for the default, so on 2026-12-05 `ugv.launch.py`'s `engine` pointed at it, with fallen posts from 0.5 (live at
0.7 the fallen post showed in 5–6 steps where 5 are needed).

The next day [ground-v0.3](../ground-v0.3) replaced it: as good on the classic fence, and on thin steel wire 50 of
50 faults where ground-v0.2 found 30 of 50 and never the first broken wire, even counted from 0.5 (above). Run it
with `engine:=/models/ground-yolo11n-v0.2-fp16.engine class_conf:=fallen_post=0.5`; its broken wires were tested at
0.7, not at ground-v0.3's 0.6.

## Next

1. **ground-v0.3:** trained on a mix of fence looks, thin wire most of all (above). Done:
   [ground-v0.3](../ground-v0.3) finds thin wire almost as well as thick conductors.
2. **Live on the Jetson:** done (above): 10 of 10 patrols, 50 of 50 faults, 0 false alerts. Left: a few patrols
   with every fault from 0.7 through the alert node itself, which needs `ugv_alerts`' `class_conf` as a launch
   argument; the replay says the margin is one step at most.
3. **Branches of more than one shape:** every branch fault is the same model, so the branch score says little yet.
4. **The real walk:** the first real ground-view images ([docs/ugv.md](../../../docs/ugv.md)).
