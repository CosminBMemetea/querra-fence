# ground-v0.3 · thin wire

| | |
|---|---|
| Status | **default** for the ground robot's fault alerts from platform v0.16.0 (`./ros.sh ugv … detect:=true`, broken wires from conf 0.6, fallen posts from 0.5): on real fence conductors far better than [ground-v0.2](../ground-v0.2), and as good on the checks the alerts use when broken wires count from conf 0.6. Passed live on the Jetson with that rule (2026-12-05: 10 of 10 patrols, 50 of 50 faults, 0 false alerts); on the thin-wire patrol forest too (2026-12-06: 10 of 10 patrols, 50 of 50 faults, 0 false alerts), where ground-v0.2 found 30 of 50 and missed both broken wires in every patrol. Not released |
| Date | 2026-11-27 |
| Parent | ground-v0.2 (fine-tuned) |
| Code | `da01160` (`make_ground_dataset.py --fence-look --supersample`) |
| Files | `ground-yolo11n-v0.3.pt` (5,485,786 bytes, sha256 `69bb56a5ae00d1d44aa410abf619d30ed9984f1f8089491ddd94c80a965a1022`), `ground-yolo11n-v0.3.onnx` 416×640 (10,610,502 bytes, sha256 `5e2a2b3fc94aea4db6928da476237a1373d5a5cd4611bfe5a5a63a88916f3da2`); Jetson engine `ground-yolo11n-v0.3-fp16.engine` (8,012,492 bytes, sha256 `8809f041a2c87e8a69d91554dd2fd73ef2954f5099f58c828b40539a26310879`), built from a re-export of the `.pt` (below) |

## Why

Every ground model so far learned strands drawn as 3.6 cm rods, glowing yellow. Ground-v0.2's
[stress test](../ground-v0.2#fence-looks-a-stress-test) drew the same test forests with real conductors: it held on
tape and rope, but on thin wire it lost the wire itself (`wire` mAP50 0.44 on steel, 0.20 on polywire), and broken
wires reached conf 0.7 in 17% and 1% of the frames. Most electric fences are steel wire or polywire. ground-v0.3 adds
training frames drawn in real conductors, thin wire most of all.

## Data

| Dataset | Split | Frames | Role |
|---|---|---|---|
| `ground_yolo_stream` (seeds 500–511), classic look, as ground-v0.2 | train | 3,600 | train |
| `ground_yolo_fp_stream` (seeds 520–525), classic look, fallen-post focus, as ground-v0.2 | train | 1,500 | train |
| `ground_yolo_looks_stream`: 16 new enclosures (seeds 530–545) in real conductors, 6 steel wire, 6 polywire, 2 polyrope, 2 polytape; rendered at 3x supersampling; 3,026 of the 4,000 frames JPEG like the stream | train | 4,000 | train |
| `ground_yolo_stream` (seeds 512–513), as ground-v0.2 | val | 600 | epoch choice |
| `ground_yolo_looks_stream` (seeds 546–547, steel wire and polywire, JPEG `-q:v 4`) | val | 500 | epoch choice |
| `ground_yolo_stream` (seeds 900–902), as ground-v0.2 | test | 600 | scoring only |
| `ground_look_*_q4`: the same 3 test enclosures in each of the 5 looks, as ground-v0.2's stress test | test | 5 × 600 | scoring only |
| The patrol of `forest.json` and of three random forests (seeds 700–702), JPEG `-q:v 4` | test | 3,293 | scoring only |

9,100 training frames, 6,889 of them JPEG like the stream, 3,000 in thin wire. Training labels: broken wires
**1,795** (ground-v0.2: 970), fallen posts 1,348 (908), branches 1,581 (798)
([datasets.json](../../datasets.json), mix in [data.yaml](data.yaml)). The new enclosures come from the same
generator with seeds outside every other range; nothing from the validation, test or patrol worlds was trained on.

## Training

Fine-tuned from ground-v0.2 for 8 epochs at 640 px, **batch 8 on the M2's GPU** (`--device mps`), AdamW lr 0.000909,
3 warm-up epochs, mosaic off for the last 3 ([args.yaml](args.yaml), [results.csv](results.csv)). The first full run
on the GPU: about 9 minutes an epoch where the CPU took about 20 for fewer frames. 1.2 h of training, 2.2 h with the
breaks. The last epoch was the best, and the scores were still rising.

| Epoch | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| 1 | 0.923 | 0.723 | 0.923 | 0.843 |
| 2 | 0.915 | 0.708 | 0.930 | 0.845 |
| 4 | 0.932 | 0.759 | 0.928 | 0.864 |
| 6 | 0.940 | 0.764 | 0.932 | 0.869 |
| **8** | **0.948** | **0.793** | 0.926 | 0.895 |

The validation set now includes 500 thin-wire frames, so these are not comparable with ground-v0.2's 0.956.

Cooling breaks: 15 minutes before training and after epochs 2, 4 and 6, as planned. The laptop's lid was closed just
after training started, and the Mac slept until morning: epoch 1 moved forward only in the short wake-ups macOS makes
overnight, and took 10.6 hours. The computation is the same, so the weights are what an uninterrupted run gives.

## Offline scores

### Fence looks

The same 3 test enclosures in each look, at 3x supersampling, JPEG like the stream, as ground-v0.2's stress test
([fence_looks/looks.json](fence_looks/looks.json); ground-v0.2's numbers in
[its record](../ground-v0.2/fence_looks/looks.json)).

| 600 test frames per look | mAP50 | `wire` mAP50 | Broken wires found from 0.7 | from 0.5 | Fallen posts from 0.7 | Branches from 0.7 |
|---|---|---|---|---|---|---|
| Steel wire, 2.5 mm grey | 0.777 → **0.972** | 0.436 → **0.948** | 17% → **77%** | 31% → **90%** | 63% → **84%** | 83% → 93% |
| Polywire, 3 mm yellow | 0.669 → **0.973** | 0.196 → **0.955** | 1% → **72%** | 3% → **90%** | 55% → **83%** | 84% → 95% |
| Polyrope, 6 mm white | 0.971 → 0.982 | 0.922 → 0.963 | 81% → 84% | 90% → 92% | 78% → 79% | 93% → 95% |
| Polytape, 40 mm white | 0.983 → 0.983 | 0.965 → 0.968 | 78% → 80% | 92% → 92% | 79% → 77% | 87% → 95% |
| Classic (as trained) | 0.977 → 0.980 | 0.962 → 0.969 | 86% → 83% | 92% → 95% | 82% → 84% | 86% → 92% |

- **Thin wire now scores almost like the thick conductors:** the wire is found (`wire` mAP50 0.95 against 0.96–0.97),
  and broken wires from conf 0.5 in 90% of the frames. From 0.7 they are found less often than on thick conductors
  (72–77% against 80–84%): the model is less sure of a wire it sees as a faint line.
- **No look adds false boxes:** at 0.7, at most 0.8% of frames with a false broken wire, 0.2% with a false fallen post,
  none with a false branch.

![The first test frame with a broken wire in view, in each look: ground-v0.2 (left) and ground-v0.3 (right), boxes from conf 0.7](fence_looks/broken-wire-v0.2-v0.3.jpg)

The picture is the first such frame in file order, not a chosen one: a close, long hanging wire, so ground-v0.2 finds
it on steel too; on polywire it does not. ground-v0.3's confidences are a few points lower in every look (0.81–0.85
against 0.85–0.91), as in the tables below.

### Test enclosures

The 3 enclosures of the test seeds in the classic look, JPEG like the stream ([eval_test.json](eval_test.json)).

| mAP50 | ground-v0.2 | **ground-v0.3** |
|---|---|---|
| all classes | 0.979 | **0.981** |
| post | 0.989 | 0.992 |
| wire | 0.961 | 0.968 |
| `wire_break` | 0.982 | 0.975 |
| `fallen_post` | 0.993 | 0.982 |
| `branch` | 0.972 | **0.990** |

Precision 0.945 (0.963), recall 0.944 (0.927), mAP50-95 0.837 (0.813).

### Each fault class at the alert thresholds

Recall / precision / frames with a false box of the class ([thresholds.json](thresholds.json); a box is right when it
overlaps a labelled one of its class by IoU 0.3).

| Test enclosures (600 frames) | ground-v0.2 | **ground-v0.3** |
|---|---|---|
| Broken wires (141) from 0.7 | 0.85 / 0.98 / 0.5% | 0.79 / 0.97 / 0.5% |
| Broken wires from **0.6** | 0.93 / 0.96 / 0.8% | **0.90 / 0.97 / 0.7%** |
| Broken wires from 0.5 | 0.93 / 0.96 / 1.0% | 0.96 / 0.96 / 0.8% |
| Fallen posts (61) from 0.7 | 0.82 / 1.00 / 0.0% | 0.80 / 1.00 / 0.0% |
| Fallen posts from 0.5 (the live rule) | 0.95 / 0.98 / 0.2% | 0.97 / 0.97 / 0.3% |
| Branches (114) from 0.7 | 0.88 / 1.00 / 0.0% | **0.94 / 1.00 / 0.0%** |

| Validation enclosures (600 frames) | ground-v0.2 | **ground-v0.3** |
|---|---|---|
| Broken wires (126) from 0.7 | 0.72 / 0.94 / 1.0% | 0.72 / 0.97 / 0.5% |
| Broken wires from 0.6 | 0.79 / 0.93 / 1.2% | 0.83 / 0.95 / 1.0% |
| Fallen posts (76) from 0.7 | 0.76 / 1.00 / 0.0% | 0.78 / 1.00 / 0.0% |
| Fallen posts from 0.5 | 0.91 / 0.99 / 0.2% | 0.91 / 1.00 / 0.0% |
| Branches (126) from 0.7 | 0.81 / 1.00 / 0.0% | **0.86 / 1.00 / 0.0%** |

One step back: on the test enclosures, broken wires from 0.7 drop from 85% to 79%. They are still found, at lower
confidence: from 0.6 ground-v0.3 finds 90%, more than ground-v0.2 from 0.7 (85%), with a false one in 0.7% of the
frames against 0.5%.
With ground-v0.3, broken wires should count from 0.6 (`class_conf wire_break=0.6`, as fallen posts count from 0.5).

### Four patrols

The patrol of the forest the robot drives and of three random forests never trained on (seeds 700–702), scored as the
alert chain counts: 5 of 8 frames, a find when a fault of its class lies within 4 m ([patrols/](patrols)).

| Patrol | Faults | ground-v0.2, every fault from 0.7 | **ground-v0.3, every fault from 0.7** | ground-v0.3, fallen posts from 0.5 | ground-v0.3, fallen posts 0.5, broken wires 0.6 |
|---|---|---|---|---|---|
| The forest | 5 | 5 of 5, 0 false | **5 of 5, 0 false** | 5 of 5, 0 false | 5 of 5, 0 false |
| Forest 700 | 8 | 8 of 8, 0 false | **8 of 8, 0 false** | 8 of 8, 0 false | 8 of 8, 0 false |
| Forest 701 | 8 | 8 of 8, 0 false | **8 of 8, 0 false** | 8 of 8, 0 false | 8 of 8, 0 false |
| Forest 702 | 8 | 8 of 8, 0 false | **8 of 8, 0 false** | 8 of 8, 0 false | 8 of 8, 0 false |
| **All four** | 29 | 29 of 29, 0 false | **29 of 29, 0 false** | 29 of 29, 0 false | 29 of 29, 0 false |

- **Broken wires:** at 0.7 each shows in 10–16 frames (ground-v0.2: 12–16); B2 in forest 701, 20 frames in view, drops
  from 12 to 10. From 0.6: 13–16.
- **Fallen posts:** 6–7 frames at 0.7, as ground-v0.2; 7–10 from 0.5.
- **Branches:** 13–15 frames (ground-v0.2: 12–15).
- **False frames:** a fault class where the scorer sees none within 4 m. Broken wires: 1 frame (ground-v0.2: 3);
  fallen posts: 2, as ground-v0.2. **Branches: 15 (ground-v0.2: 1).** All 15 lie 4.1–6.4 m from a real branch, in
  runs that continue that branch's own frames (up to 6 in a row in the forest), with the box on foliage over the wire
  at the edge of the frame. In the alert chain they extend the real branch's alert rather than raise one of their own.
  The model now sees branches from farther away, but the same look, a bush behind the wire, could raise a false
  branch on a real fence with bushes: one to watch on real footage.

## A sharper camera

Would a camera with more pixels find thin wire better? The same 3 test forests, seen by a camera of the robot's lens
1,280 and 1,920 pixels wide instead of 640 (`make_ground_dataset.sh --width`, code `1470fe3`), 2x supersampled, JPEG
like the stream ([resolution/resolution.json](resolution/resolution.json)). A 2.5 mm wire 1.9 m away covers 0.35,
0.7 and 1.1 pixels.

![The same broken steel wire, the same part of the frame, at 640, 1,280 and 1,920 pixels](resolution/steel-wire-by-width.jpg)

The camera does record more: at 1,280 and 1,920 pixels the wire is a crisp line. ground-v0.3 cannot use it:

| ground-v0.3, 600 frames | 640 camera | 1,280 camera, shrunk to 640 | 1,920 camera, shrunk to 640 | 1,280 at full size | 1,920 at full size |
|---|---|---|---|---|---|
| Classic: mAP50 | 0.980 | 0.979 | 0.981 | 0.748 | 0.178 |
| Steel wire: mAP50 | 0.972 | 0.980 | 0.976 | 0.742 | 0.181 |
| Steel wire: broken wires from 0.7 / from 0.5 | 77% / 90% | 79% / 94% | 75% / 92% | 38% / 76% | 14% / 40% |
| Polywire: mAP50 | 0.973 | 0.967 | 0.964 | 0.734 | 0.176 |
| Polywire: broken wires from 0.7 / from 0.5 | 72% / 90% | 73% / 90% | 70% / 86% | 32% / 71% | 14% / 39% |

- **Shrunk to the 640 pixels the model reads, a sharper camera adds little**, at most a few points: shrinking the
  frame averages the wire back to what the 640 camera records.
- **At full size the model fails, on the classic look as much as on thin wire**: every post and wire is 2 or 3 times
  larger in pixels than anything it learned (posts mAP50 0.61 at 1,280, 0.15 at 1,920).
- So a sharper camera helps only with a model trained at its size. That is the test still to run: training data
  rendered at 1,280 pixels and a model trained at 1,280 (about four times the computation per frame, on the Jetson
  too: about 14 ms instead of 3.4).

## Live on the Jetson

2026-12-05, as ground-v0.2's series that morning: Gazebo's forest on the Mac, the Jetson over Tailscale, and
`./ros.sh ugv tcp://<mac>:5611 pose:=slam slam:=localization detect:=true
engine:=/models/ground-yolo11n-v0.3-fp16.engine class_conf:=fallen_post=0.5,wire_break=0.6`: the rule this model is
meant to run with, broken wires from conf 0.6, fallen posts from 0.5, the others from 0.7 (`class_conf` became a
launch argument for it). The TensorRT FP16 engine: 3.38 ms median on the GPU, 294 inferences/s
([trtexec.txt](trtexec.txt)).

The engine was built from a re-export of the `.pt` above (its sha256 matches) with the same Ultralytics 8.4.215:
ONNX sha256 `5d0aa9ebf67afd963548a69cfe99b5d2f1d565761652b900d19f11de8ed6a5c2`, 10,610,502 bytes. It differs from the
ONNX recorded above only in the export date that Ultralytics writes into the metadata: two re-exports had
byte-identical graphs and weights (graph sha256 `8626b26a76dbacd2e081eb8269721cfe5a5b987eb3985e381e6973a81b19161a`)
and differed in that field alone.

**10 patrols in a row, each from a clean start** ([live/series.txt](live/series.txt)): **10 of 10 loops completed,
50 of 50 faults found, 0 false alerts**, as ground-v0.1 and ground-v0.2.

| Fault | Alerts | Distance to the fault: median (max) | Lowest alert conf | Steps near it that show it, rule | … at conf 0.7 | Best 8 steps, rule / 0.7 (5 needed) |
|---|---|---|---|---|---|---|
| F1 broken wire | 10 | 1.1 m (1.2) | 0.74 | 11–12 of 11–13 | 10–12 of 11–13 | 8 / 7–8 |
| F2 branch | 10 | 1.0 m (1.1) | 0.94 | 13–15 of 13–15 | 13–15 of 13–15 | 8 / 8 |
| F3 fallen post | 10 | 0.4 m (0.4) | 0.77 | 6–7 of 13–14 | 5–6 of 13–14 | 6–7 / 5–6 |
| F4 broken wire | 10 | 1.0 m (1.2) | 0.84 | 12–14 of 13–14 | 12–13 of 13–14 | 8 / 8 |
| F5 branch | 10 | 0.6 m (0.8) | 0.93 | 10–12 of 11–13 | 10–12 of 11–13 | 8 / 8 |

No false alert with broken wires from 0.6, and every fault found as by ground-v0.2, each alert as close. Broken wires
are a little less confident than with ground-v0.2 (weakest alert 0.74 against 0.81), as offline, but far above the
bar: at 0.7 too they show in 7–8 of the best 8 steps where 5 are needed, so on this fence 0.6 is not needed. The
fallen post as with ground-v0.2: 6–7 steps under the rule, 5–6 at 0.7 (a replay of the logged steps).

**What this does not test:** the patrol forest's fence is the classic look (`FENCE_LOOK` in `sim/gen_world.py`), the
thick strands every ground model trained on. Thin wire is below.

The route: 99.7–99.8% in 673–684 s, off the route 0.18–0.19 m at the 95th percentile, SLAM median 0.26–0.27 m, max
0.94–1.00 m, except patrol 3: 2.98 m at (128, −2), above 1 m for 2.8 s. That is the south stretch between x 100 and
165, where 16 of the 20 patrols of the day's two series had their largest error; a weak spot of the map, not of the
detector. No link gaps, no obstacle stops.

### Thin wire, live

The same forest, faults and route with the fence in 2.5 mm steel wire (`UGV_FENCE_LOOK=steel ./ugv.sh`,
[docs/ugv.md](../../../docs/ugv.md)): the camera renders 3x wider and taller and the relay averages each 3x3 block in
linear light, as this model's thin-wire training frames were made. On 2026-12-06, 10 repeat patrols of each model on
the map taught on that forest (`map:=/ws/maps/forest-steel`), ground-v0.3 with broken wires from 0.6, ground-v0.2 at
its default ([live/steel-series.txt](live/steel-series.txt),
[ground-v0.2's](../ground-v0.2/live/steel-series.txt)). Four check patrols the day before, one of each model on each
of two maps, had shown the same ([live/steel-checks.txt](live/steel-checks.txt)).

| 10 patrols each | ground-v0.2 | **ground-v0.3** |
|---|---|---|
| Loops completed | 10 of 10 | 10 of 10 |
| Faults found, false alerts | 30 of 50, 0 | **50 of 50, 0** |
| F1 broken wire: steps near it that show it | 0 of 10–12, at any conf from 0.5 | **11–12 of 11–12** (9–11 at conf 0.7) |
| F4 broken wire | 1–4 of 13–16; best 8 steps 1–4 (5 needed) | **10–12 of 13–15** (9–12 at 0.7) |
| Lowest broken-wire alert conf | – | 0.76 (F1; 0.69 in the checks) |
| F3 fallen post: steps that show it | 6–7 of 12–14 (4–6 at 0.7) | 6–7 of 11–13 (5–6 at 0.7) |
| Branches found | 20 of 20 | 20 of 20 |
| Alert distance to the fault, median per fault | 1.4–1.7 m | 1.3–2.5 m |

ground-v0.3 per fault (broken wires from 0.6, fallen posts from 0.5, the rest from 0.7):

| Fault | Alerts | Distance to the fault: median (max) | Lowest alert conf | Steps near it that show it, rule | … at conf 0.7 | Best 8 steps, rule / 0.7 (5 needed) |
|---|---|---|---|---|---|---|
| F1 broken wire | 10 | 1.3 m (1.4) | 0.76 | 11–12 of 11–12 | 9–11 of 11–12 | 8 / 7–8 |
| F2 branch | 10 | 1.6 m (1.7) | 0.93 | 10–12 of 10–12 | 10–12 of 10–12 | 8 / 8 |
| F3 fallen post | 10 | 1.4 m (1.5) | 0.78 | 6–7 of 11–13 | 5–6 of 11–13 | 6–7 / 5–6 |
| F4 broken wire | 10 | 2.5 m (2.6) | 0.83 | 10–12 of 13–15 | 9–12 of 13–15 | 8 / 8 |
| F5 branch | 10 | 1.8 m (2.0) | 0.93 | 9–11 of 12–14 | 9–11 of 12–14 | 8 / 8 |

- **ground-v0.2 is blind to the first broken steel wire**, as its offline stress test predicted (17% of the frames
  from 0.7): F1 showed in no step of any patrol, even counted from 0.5. F4 it sees faintly; from 0.6 it would have
  been confirmed in 4 of the 10 patrols, from 0.5 in all 10, but F1 would still be missed, so no threshold makes it a
  thin-wire model. The branches and the fallen post it finds as on the classic fence.
- **ground-v0.3 finds every fault in every patrol**, the broken wires with room: 8 of the best 8 steps under the
  rule, 7–8 at 0.7. The weakest broken-wire alert, 0.76, was above 0.7 in this series, but one in the checks came
  from 0.69, so keep the 0.6 rule on thin wire.
- **The fallen post stays the thin margin**, with both models: 6–7 steps where 5 are needed, as on the classic
  fence.
- **The map is weaker.** The classic fence's 3.6 cm rods are a line in the LiDAR; 2.5 mm wire is barely in it.
  Neither teach run on the steel forest closed its loop (they ended 1.33 m and 0.99 m off; the classic map 0.02 m), so
  the SLAM pose sat 1.2 m from the world on median in all 20 patrols (max 2.1–2.4 m; 1.2–1.8 m in the checks). The
  route was taught in the map's frame, so the robot kept to it as well as on the classic map (0.19–0.20 m at the 95th
  percentile, 686–734 s, no obstacle stop, one link gap in 20 patrols), but alerts land 1.3–2.6 m from their faults
  (classic: 0.4–1.2 m), still inside the 5 m that counts.

## Decision

**Default from v0.16.0.** It fixes what the stress test found, thin wire, and loses nothing on the checks the
alerts use: the classic test set scores higher (mAP50 0.981 against 0.979), and on the four patrols every fault is
found with no false alert, with every class at 0.7, with ground-v0.2's live rule and with broken wires from 0.6.

Live on the Jetson with `class_conf` fallen posts 0.5 and broken wires 0.6 it is as good as ground-v0.2 on the classic
fence (10 patrols, 50 of 50, 0 false alerts), and on steel wire it shows its gain: 50 of 50 faults in 10 patrols,
where ground-v0.2 found 30 of 50 and never the first broken wire. So since 2026-12-06 `ugv.launch.py`'s two defaults
point at it together: `engine` (`/models/ground-yolo11n-v0.3-fp16.engine`) and `class_conf`
(`fallen_post=0.5,wire_break=0.6`; broken wires from 0.6 go with this model). ground-v0.2 is retired and comes back
with `engine:=/models/ground-yolo11n-v0.2-fp16.engine class_conf:=fallen_post=0.5`.

All of it is simulated: the thin wire is the simulator's 3x supersampled render, an approximation of how a real
camera records a wire thinner than a pixel. Real footage is the test that matters.

## Next

1. **Real footage:** the phone walk ([docs/phone-walk.md](../../../docs/phone-walk.md)) and DJI video of a real
   fence, labelled with [docs/labelling.md](../../../docs/labelling.md), scored against ground-v0.2.
2. **Live on the Jetson:** done (above): 10 of 10 patrols, 50 of 50 faults, 0 false alerts, on the classic fence
   and on the steel-wire forest, where ground-v0.2 found 30 of 50. Next, a steel map whose loop closes, so the
   alerts land on the fault again.
3. **The camera:** a 1,280-pixel camera records the wire as a line ([above](#a-sharper-camera)), but only a model
   trained at 1,280 pixels can use it. Render training data at `--width 1280` and train at `imgsz 1280`.
4. **Branches of more than one shape**, and bushes behind the wire as hard negatives.
