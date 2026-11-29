# ROS 2 on the Jetson

QUERRA Fence moves to ROS 2 Humble in three phases. The services that already own the hardware stay as they are,
and ROS 2 nodes are their clients. Nothing fights over a camera or a serial port.

```mermaid
flowchart LR
  subgraph HW["Sensors on the Jetson"]
    USB["USB Arducam"]
    CSI["CSI IMX219"]
    GNSS["u-blox GPS"]
    LD["LD2450 radar<br/>/dev/ttyUSB0"]
  end
  subgraph SIM["Simulation (Mac)"]
    GZ["PX4 SITL + Gazebo<br/>cam_stream.py :5601"]
    REC["recorded mission<br/>/ssd/querra/sim/m1"]
  end
  subgraph OWN["Device owners (host)"]
    HUB["QUERRA panel + hub<br/>:8080 MJPEG · :5602 QFC1"]
    GPSD["gpsd :2947"]
    RAD["ld2450-radar :8077<br/>SSE /events"]
  end
  subgraph ROS["ROS 2 Humble · Docker querra-ros (host network, /ssd)"]
    CAM["hub_camera ×2"]
    GPSN["gpsd_gps"]
    LDN["ld2450"]
    SIMC["sim_camera"]
    DET["fence_detector<br/>YOLO11n v0.5 TensorRT FP16"]
    CONF["alert_confirm<br/>5 of 8 frames · 5 m · conf 0.7"]
    ST["querra_stats"]
    XRCE["micro-ROS agent<br/>UDP 8888 (px4:=true)"]
    PXP["px4_pose"]
  end
  subgraph TOP["Topics"]
    T1["/camera/{usb,csi}/image_raw[/compressed]"]
    T2["/gps/fix · /gps/info"]
    T3["/radar/targets · /radar/points · /radar/markers"]
    TS["/sim/camera/image_raw/compressed<br/>/sim/telemetry · /sim/gps/fix"]
    T4["/detections · /detections/image<br/>/detections/latency_ms"]
    T5["/fence/alerts · /fence/alerts/updates<br/>/fence/alerts/fix · /fence/alerts/count"]
    T6["/fmu/out/* · /fmu/in/*"]
  end
  USB --> HUB
  CSI --> HUB
  GNSS --> GPSD
  LD --> RAD
  HUB --> CAM --> T1
  GPSD --> GPSN --> T2
  RAD --> LDN --> T3
  GZ -- "QFC1 JPEG + telemetry" --> SIMC
  REC --> SIMC
  SIMC --> TS
  TS -- "detector:=sim" --> DET
  T1 -. "detector:=usb" .-> DET
  DET --> T4 --> CONF
  TS -- "telemetry" --> CONF
  CONF --> T5
  PX4["PX4 flight controller<br/>(TELEM / SITL UDP 8888)"] <--> XRCE <--> T6
  T6 --> PXP -- "/px4/telemetry" --> CONF
  T1 & T2 & T3 & TS & T4 & T5 --> BAG["rosbag2 MCAP<br/>/ssd/querra/bags"]
  T1 & T2 & T3 & TS & T4 & T5 --> FOX["foxglove_bridge<br/>127.0.0.1:8765, SSH tunnel"]
  ST -. "stats.json" .-> HUB
```

Solid lines run today; the PX4 link (micro-ROS agent and `px4_pose`) runs with `px4:=true`. The panel's ROS 2 card reads `querra_stats`
(nodes and topic rates) and starts, stops and records through `ros2/ros.sh`.

Ground robot (UGV) simulation on the same stack: [ugv.md](ugv.md) (`./ros.sh ugv tcp://<mac>:5611`).

## Phase 1: sensors on ROS 2 (done)

- **Runtime:** Docker image `querra-ros:humble`, built from `ros:humble-ros-base` (arm64) plus rosbag2 MCAP storage,
  foxglove_bridge, OpenCV and `sensor_msgs_py`. Docker's data-root is `/ssd/docker`, so the image (1.3 GB) and the bags
  stay off the 57 GB eMMC root disk, which has 5.7 GB free. The container uses host networking and stays stopped until
  `./ros.sh start`.
- **Cameras:** `hub_camera` reads the panel hub's MJPEG stream (640 px, about 9 fps). It publishes the JPEG as
  `CompressedImage` without re-encoding. It decodes to a `bgr8` `Image` only while someone subscribes to the raw topic.
- **GPS:** `gpsd_gps` is a gpsd client. `NavSatFix` carries the fix status and a diagonal covariance from gpsd's
  `epx`/`epy`/`epv`. `GpsInfo` carries the fix type, satellites used and seen, HDOP, speed, track and the time since
  the last fix. A report whose lat/lon disagree with its ECEF position by more than 50 m (gpsd 3.22 with a u-blox 7)
  is published as no fix. The panel's hub turns the receiver's NAV-POSLLH back on.
- **Radar:** `ld2450` is a client of the service's `/events` SSE stream and never opens `/dev/ttyUSB0`.
  `RadarTargets` carries the sensor-frame x and y, speed, distance, angle and resolution per occupied slot, plus the
  connected, fps, frames, bad, error and demo fields. `PointCloud2` and `MarkerArray` use the REP 103 radar frame
  (x forward, y left), and the markers show the ±60° / 6 m field and a label per target.
- **TF:** static `base_link` → `usb_camera_optical`, `csi_camera_optical`, `radar` and `gps`. The offsets are
  placeholders until the sensors are measured on the airframe.

Measured on the Jetson (Orin Nano Super, 25 W) with the panel running:

| Topic | Rate |
| --- | --- |
| `/camera/usb/image_raw/compressed`, `/camera/usb/image_raw` | 9.1 Hz |
| `/camera/csi/image_raw/compressed` | 8.1 Hz |
| `/radar/targets`, `/radar/points`, `/radar/markers` | 10.0 Hz |
| `/gps/fix`, `/gps/info` | 1.4–1.6 Hz (gpsd TPV) |

A 20 s MCAP bag of all topics is 5.1 MB (888 messages). The container uses about 5 % CPU and 270 MB RAM while no one
subscribes to raw images.

## Using it

From the panel (`http://mmx-desktop.local:8080`, ROS 2 card): **Start ROS 2** or **Stop**, live node list and topic
rates, **Record bag** for 10, 30 or 60 s with a list of bags and `.tar` downloads, the Foxglove address
(`ws://localhost:8765` through an SSH tunnel, see below), and **Start ROS 2 at boot** (a user crontab line tagged `# querra-ros`, off by default).

From a shell on the Jetson, in `/ssd/querra/ros2`:

```bash
./ros.sh doctor        # docker, data-root on /ssd, image, panel hub, gpsd, radar service, ports, disk
./ros.sh start         # nodes + foxglove_bridge; ./ros.sh start foxglove:=false to skip the bridge
./ros.sh status        # nodes and topic rates
./ros.sh record 30     # MCAP bag to /ssd/querra/bags
./ros.sh demo          # phase 2 on the recorded mission; ./ros.sh demo tcp://<mac>:5601 for the live simulation
./ros.sh start detector:=usb   # detector on the real USB camera
./ros.sh bags | logs | shell | stop | build
```

## Phase 2: detector and confirmation nodes (done)

- **`sim_camera`** (namespace `/sim`) publishes the Gazebo inspection camera and the drone telemetry:
  `/sim/camera/image_raw/compressed`, `/sim/telemetry` (`querra_fence_msgs/Telemetry`) and `/sim/gps/fix`. The source is
  either the live simulation (`tcp://<mac>:5601` from `tools/cam_stream.sh`, the QFC1 stream with JPEG and telemetry) or a
  recording made with `tools/cam_record.py`, replayed at real time and looped. The recorded mission `m1` (171 s, 2,535
  frames, the simulated farm with three faults, no people) is on the Jetson in `/ssd/querra/sim/m1`.
- **`fence_detector`** runs a YOLO11n TensorRT FP16 engine (640×416) through `querra_scout`'s `YOLODetector`, the same
  code as field mode. `engine:=` picks the model. The default is model-v0.5: it knows both world looks and was trained
  on frames compressed like this camera stream (see [ml/README.md](../ml/README.md)). It always takes the newest frame
  and drops the rest, so it never builds a queue. It publishes `/detections` (`vision_msgs/Detection2DArray`, same stamp as the image), `/detections/image`
  (annotated JPEG, only encoded while someone subscribes) and `/detections/latency_ms`. TensorRT 10, CUDA 12.6, the
  engine and `querra_scout` are mounted read-only from JetPack on the host; the image only adds `vision_msgs` and Pillow.
- **`alert_confirm`** is `tools/confirm.py` on ROS 2: it projects each box centre to the ground with the position,
  altitude, heading and camera pitch from `Telemetry`, needs 5 of the last 8 frames to agree within 5 m at conf ≥ 0.7, and
  merges alerts within 10 m; each later sighting refines the alert's position (the mean of all its sightings), and the
  re-fly takes the refined position from the updates. `class_conf:=wire_break=0.75` gives a class its own threshold (empty by default); check a
  setting on the recorded mission first with `tools/eval_mission.py … --reuse --class-conf wire_break=0.75`. It publishes `/fence/alerts` (`FenceAlert`: id, class, lat/lon, max conf, frames,
  sightings; one message per confirmed alert), `/fence/alerts/fix` (`NavSatFix` per new alert, for Foxglove's Map) and
  `/fence/alerts/count`. All three are transient-local, so a late subscriber (Foxglove, a bag) still gets every alert.
  Re-sightings of a known alert go to `/fence/alerts/updates` (volatile), so they never push earlier alerts out of the
  latched history.
- **Launch:** `detector:=none` (default, phase 1 only), `detector:=sim` (sim camera → detector → confirmation) or
  `detector:=usb` (the detector on the real USB camera; no confirmation, since a bench has no fence).

Measured on the Jetson (25 W) with `./ros.sh demo`, the panel and both live cameras running:

| | |
| --- | --- |
| `/sim/camera/image_raw/compressed` | 15 Hz (the recording's rate) |
| `/detections`, `/detections/image` | 15 Hz (99 % of frames) |
| Detector latency, JPEG decode + TensorRT + post-processing | p50 about 26 ms, max 34 ms |
| Jetson | CPU about 50 %, GPU up to 86 %, RAM 4.5 of 7.6 GB, about 9 W |
| Alerts on mission `m1` | 10 confirmed: the three real faults plus 7 false (6 in the offline evaluation of v0.3) |

A 95 s demo bag with only the simulation topics, detections and alerts is 31 MB (8,485 messages).

**Access, locked down.** `foxglove_bridge` and the chat page have no password, so they listen on the Jetson only
(`foxglove_address:=127.0.0.1`, `chat_bind:=127.0.0.1`, the defaults). From your computer:

```bash
ssh -N -L 8765:127.0.0.1:8765 -L 8091:127.0.0.1:8091 <user>@<jetson>   # over the LAN or Tailscale
```

then `ws://localhost:8765` in Foxglove (the app or app.foxglove.dev: the browser connects to your own computer, so
the robot's data never goes to Foxglove's servers) and `http://localhost:8091` for the chat. The bridge is read-only:
no publishing (no commands to PX4 from Foxglove), no parameters, and one service, `/robot/ask`.
`foxglove_address:=0.0.0.0` / `chat_bind:=0.0.0.0` open them to every network the Jetson is on.

Foxglove: connect to `ws://localhost:8765` and import
[`ros2/foxglove/querra-layout.json`](../ros2/foxglove/querra-layout.json): annotated detections, map with the drone track
and alerts, detector latency and alert count, the alert messages, the radar in 3D and both live cameras.

Next: field mode (`field.sh`) becomes a launch file plus `ros2 bag record`, and the panel's Start and Stop call it.

## Talk to the drone (`robot_chat`)

Ask the drone in plain words what it sees, what it has found, where a fault is and what it is doing. `robot_chat`
starts with `detector:=sim` (`chat:=false` turns it off) and answers in three ways:

- **Service `/robot/ask`** (`querra_fence_msgs/srv/Ask`): `ros2 service call /robot/ask querra_fence_msgs/srv/Ask
  "{question: What have you found}"`.
- **Topics `/robot/chat/question` and `/robot/chat/answer`:** every exchange, so it shows in Foxglove and in bags.
- **A page on port 8091:** the annotated camera, the live state and the chat, with spoken answers (the browser's voice).
  For the microphone, open it as `http://localhost:8091` through an SSH tunnel; Chrome allows speech input only on
  secure pages.

There is no language model. `querra_fence_ros/chat.py` builds every answer from the live topics (detections, the
latched alerts with their refined positions, the PX4 or simulator position, the re-fly status and report, the
detector latency), so it never invents a number; a question it does not understand gets the list of what it can
answer. The node only reads: it cannot command the drone.

For a screen share, import [`ros2/foxglove/querra-demo-layout.json`](../ros2/foxglove/querra-demo-layout.json) in
Foxglove: the annotated camera, the map, latency and alert count, the last alert, a Service Call panel for
`/robot/ask` and the drone's last answer. It leaves out the bench cameras and the radar, which show the room the
Jetson is in.

For a screen recording of a live flight, `tools/live_demo.sh` sets everything up (Foxglove with
`querra-recording-layout.json` on the left half, the chat page with `?compact` at the top right, Gazebo at the bottom
right), waits for Enter, flies, and puts the Jetson back on the replay; the Jetson's address goes in
`~/.config/querra/jetson_ssh_config`, outside git (see the top of the script).

## Phase 3: PX4 over uXRCE-DDS

Both parts work in simulation:
- **Part 1:** the alerts use the drone's own pose.
- **Part 2:** the Jetson re-flies the confirmed faults in OFFBOARD mode.

The close-up check in part 2 is not reliable yet; see its results below.

### How it works

- **The agent.** The image contains the micro-ROS agent: a Micro-XRCE-DDS agent built against Humble's own Fast
  DDS, so the container has a single DDS version. With `px4:=true` the launch file starts it on UDP 8888.
  PX4's `uxrce_dds_client` connects to it and publishes `/fmu/out/*`.
- **The messages.** `src/px4_msgs` is a minimal `px4_msgs` package: eight messages copied unchanged from the PX4
  tree the simulation runs (v1.18 beta). A versioned message carries its version in the topic name:
  - `/fmu/out/vehicle_global_position` (v0, no suffix);
  - `/fmu/out/vehicle_local_position_v1`;
  - `/fmu/out/vehicle_status_v5`.

  See [src/px4_msgs/README.md](../ros2/src/px4_msgs/README.md). After a PX4 upgrade, copy the files again.
- **`px4_pose`.** It turns the global position, the local position and the vehicle status into two topics:
  - `/px4/telemetry` (`Telemetry`, source `px4`): position, altitude above the EKF origin, heading, ground speed and
    the flight phase from the PX4 mode (takeoff, inspection, return, land, offboard, disarmed);
  - `/px4/gps/fix` (`NavSatFix`), with the EKF's eph/epv as the covariance.

  With `px4:=true`, `alert_confirm` places detections with `/px4/telemetry` instead of the simulator's
  `/sim/telemetry`.
- **SITL on the Mac.**
  - PX4 SITL's client sends to 127.0.0.1:8888 (`UXRCE_DDS_AG_IP`). Instead of changing PX4 parameters,
    `tools/uxrce_relay.py <jetson>` forwards those datagrams to the Jetson and the agent's replies back.
  - PX4 passes `ROS_DOMAIN_ID` to the agent, and `start.sh` exports 42, the Jetson's domain.
  - Nothing in the PX4 tree is changed.
  - **Over a slow link (Tailscale), no time sync.** PX4 drops every uXRCE-DDS time-sync sample with a round trip over
    10 ms, so with the Jetson reached over the internet (42 ms) its client waited for the sync forever ("Running, disconnected", no
    `/fmu/out/*`). `start.sh` sets `UXRCE_DDS_SYNCT=0` (`PX4_PARAM_UXRCE_DDS_SYNCT`). Nothing here needs synced
    stamps: PX4 clamps incoming stamps to its own clock, and `px4_pose` stamps with ROS time.

```bash
# Mac (three terminals, or one script)
python3 tools/uxrce_relay.py <jetson-ip>
./start.sh headless                 # or ./start.sh with the Gazebo window
tools/cam_stream.sh                 # once Gazebo is up
# Jetson
./ros.sh demo tcp://<mac-ip>:5601 px4:=true
./ros.sh doctor                     # "uXRCE-DDS agent listening on UDP 8888"
```

### Result (2026-11-20, one full simulated inspection flight)

| Check | Result |
| --- | --- |
| PX4 → relay → agent on the Jetson → ROS 2 | connected about 60 s after start (PX4 boot); `/px4/telemetry` at about 18 Hz once connected |
| Flight phases seen from PX4 | inspection → return → disarmed |
| PX4 pose vs the simulator's telemetry (1,916 pairs) | horizontal median 0.62 m, p95 1.77 m, max 2.21 m; altitude 0.05 m; heading 0.4° |
| Real faults, alerts placed with PX4's pose | F1 broken wire at 2.4 m, F2 fallen post at 3.0 m, F3 branch at 4.2 m from the true position |
| False alerts | 5 `wire_break` alerts 12–59 m from any fault: the detector's known false broken wire, not the pose |

The 0.6 m median gap between the two poses is mostly timing. The simulator telemetry travels with the camera frame
(about 0.1 s older at 5 m/s), and `/px4/telemetry` is the newest pose.

### Part 2: re-fly the confirmed faults (`refly:=true`)

`fence_refly` (`querra_fence_ros/refly.py`) takes over after the inspection loop:

1. **When.** At the end of the mission PX4 enters Return (AUTO_RTL). If there are confirmed alerts, the node
   streams `OffboardControlMode` and a `TrajectorySetpoint` (10 Hz) that holds the current position, then sends
   `VehicleCommand` DO_SET_MODE OFFBOARD on `/fmu/in/vehicle_command_v1`.
2. **Where.** It visits the alerts nearest-first.
   - It descends to 6 m.
   - It stops 4.2 m before each fault. At 6 m, the camera's 55° downward pitch then puts the fault in the middle of
     the frame.
   - It faces the fault.
   - The setpoint moves at most 4 m/s horizontally and 1.5 m/s vertically, so the flight stays smooth.
3. **Check.** It hovers 5 s and counts the detector frames that show the alert's class at conf ≥ 0.5. The verdict
   is "verified" when most of the hover frames see it (at least half, and at least 10 frames).
4. **Back.** It sends Return and keeps the offboard stream alive until PX4 is in Return, so the offboard-loss
   failsafe never triggers.
5. **Hand back.** PX4 flies home and lands, and `sim/mission.py`, which only waits for the landing, writes its
   report as usual.

If a pilot or a failsafe changes the mode, the node stops and does nothing more on that flight. Its output goes to
the log and to two topics:
- `/fence/refly/status`: JSON with the state;
- `/fence/refly/report`: JSON with every verdict and its frame counts.

```bash
./ros.sh demo tcp://<mac-ip>:5601 px4:=true refly:=true
```

**Result (2026-11-20, one simulated flight, 5 min 13 s, 852 m).**
- **What worked:** the handover to OFFBOARD, all 8 visits, the Return and the landing. The report includes the
  re-fly track.
- **Close-up verdicts against the truth:**

| Alert | Truth | Frames with the class during the hover |
| --- | --- | --- |
| #2 broken wire | real (F1, 1.9 m) | 74 of 74 |
| #4 fallen post | real (F2) | 60 of 60 |
| #3 fallen post | real (F2, a second alert for the same post) | 0 of 75 |
| #6 branch | real (F3) | 0 of 74 |
| #1, #7, #8 broken wire | false | 36 of 74, 10 of 60, 10 of 70 |
| #5 broken wire | false | 0 of 75 |

**What this shows.** The flight part works. The close-up check does not yet separate real faults from false ones.

The first rule ("at least 3 frames") passed 3 of the 4 false alerts. The majority rule now in the code would have
rejected all 4 false alerts and kept 2 of the 4 real faults. That rule was chosen after this one flight, so it is
not validated.

The real cause is the model. It was trained on frames from 12 m, and at 6 m the branch and one view of the fallen
post look different.

**Next:**
1. Add low-altitude, close-up frames to the synthetic dataset and retrain.
2. Fly several missions to choose the verdict rule on data it was not tuned on.
3. Merge alerts for the same fault before re-flying (#3 and #4 are both F2).

**Result (2026-11-29, refined alert positions, over Tailscale, model-v0.5).** One flight, 4 min 29 s, 833 m:
3 alerts, all 3 real faults, no false alert. The re-fly verified all three from 6 m: the branch in 76 of 76 hover
frames, the fallen post in 75 of 75, the broken wire in 75 of 75. The 21 November flights with the same model and the old fixed positions saw the
branch in 0 of 71 (classic) and 0 of 74 (rich) frames: its alert now sits where the branch is, so the drone stops in the right place.

**Real flight controller:** run the agent on the TELEM serial port instead of UDP:
`micro_ros_agent serial --dev /dev/ttyTHS1 -b 921600`, with `UXRCE_DDS_CFG` set to that port on PX4. Test OFFBOARD
on the bench without propellers first.
