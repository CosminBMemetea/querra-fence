# Querra Fence · Gardian X500

[English](README.md) · [Polski](README.pl.md) · [Română](README.ro.md) · [Português](README.pt.md) · **Deutsch** · [Español](README.es.md) · [Hrvatski](README.hr.md) · [Български](README.bg.md) · [Dansk](README.da.md)

<img src="docs/assets/icon.svg" width="72" align="right" alt="Querra-Fence-Icon">

**Sicherer Zaun: Schützen Sie Ihre Tiere vor Raubtieren.** Projektseite mit den Sensoren und der Roadmap:
**[cosminbmemetea.github.io/querra-fence](https://cosminbmemetea.github.io/querra-fence/?lang=de)**

Autonome Kontrolle von Elektrozäunen mit einer PX4 **Holybro X500**, durchgehend simuliert in **Gazebo Harmonic**.
Die Drohne fliegt selbstständig die Zaunlinie ab, findet Schäden (gerissener Draht, umgefallener Pfahl, ein Ast, der
die Drähte kurzschließt), misst, wo der Zaun Spannung verliert, erkennt Tiere, die aus der Koppel ausgebrochen sind,
landet und schreibt einen Bericht mit den GPS-Koordinaten jedes Fundes.

Die ausführliche Dokumentation in `docs/` ist auf Englisch.

[![Live-Demo, 2 Min. 42 s: Foxglove mit den Erkennungen des Jetson links, der Chat oben rechts, die Drohne in Gazebo unten rechts](docs/media/live-demo-poster.jpg)](https://cosminbmemetea.github.io/querra-fence/media/live-demo.mp4)

**Live-Demo, 2 Min. 42 s, mit Ton, auf Englisch** (Bild anklicken). Die Drohne fliegt auf einem Mac über einen
simulierten Hof. Ein echter NVIDIA Jetson, über das Internet erreicht, führt den Detektor aus, bestätigt die Schäden,
übernimmt die Steuerung der Drohne, um jeden aus der Nähe zu prüfen, und beantwortet Fragen in einem Chat aus den
laufenden ROS-2-Topics. Die Stimme, die die Antworten des Chats vorliest, wurde im Schnitt hinzugefügt, Wort für Wort.

## In 60 Sekunden: was echt ist, was simuliert ist

| Stand | Was dazugehört |
|---|---|
| **Echt** | Der PX4-Flugcode: die Kontrollmission und der Nahflug, den der Jetson im OFFBOARD-Modus fliegt. Der NVIDIA Jetson Orin Nano Super und alles, was darauf läuft: ROS 2 Humble, der YOLO11n-Detektor als TensorRT-FP16-Engine (etwa 15 Bilder pro Sekunde), die Alarmbestätigung und der Chat. Die Verbindung zwischen Mac und Jetson, über das Internet (Tailscale). Die Sensoren auf dem Prüfstand (zwei Kameras, GPS, ein LD2450-Radar) als ROS-2-Topics. |
| **Simuliert** | Die Drohne, der Hof, der Zaun mit seinen Schäden und die Kamerabilder: Gazebo Harmonic mit PX4 SITL. Die Trainingsdaten des Detektors: nur synthetische Höfe. Die Zaunspannung. |
| **Nicht behauptet** | Noch ist keine echte Drohne geflogen. Keine Validierung im Feld. Keine Raubtiererkennung. Alle Erkennungswerte (Präzision, Recall) stammen aus der Simulation; die einzigen bisher getesteten echten Bilder sind die Fotos von Stromleitungen unten, auf Fehlalarme. |

**Bisherige Ergebnisse**

- **Sechs Live-Flüge** am 29. November 2026, mit dem Jetson über das Internet erreicht: jedes Mal 3 Alarme, alle echte
  Schäden, und alle 3 jedes Mal aus der Nähe bestätigt ([Flugprotokolle](ml/runs/model-v0.5/live/flights.json)).
- **Ein einzelnes Bild ist nie ein Alarm:** 5 der letzten 8 Bilder müssen denselben Schaden auf 5 m genau am Boden
  verorten.
- **Echte Fotos, Fehlalarme:** auf 1242 Drohnenfotos von Stromleitungen, ohne Weidezaun darin, hatten 2 Bilder eine
  falsche Schadensbox mit Konfidenz 0,7 oder mehr ([model-v0.5](ml/runs/model-v0.5/README.md#real-photos-power-lines-ttpla)).
- **Bekannte Lücken:** auf dünnem echtem Draht (2,5 mm Stahl, 3 mm Polydraht) aus 12 m Höhe findet das Modell keinen
  gerissenen Draht. Die Tierklassen funktionieren auf echten Bildern nicht (eine falsche Kuh auf 25% dieser Fotos); kein
  Alarm nutzt sie. Der nächste Nachweis: echte Zaunaufnahmen, auf denen kein Modell trainiert wurde.

Details: [Simulation und Wirklichkeit](#simulation-und-wirklichkeit) und [ml/README.md](ml/README.md) (auf Englisch).

![Die Weide nach einem Kontrollflug: gelbe Route, orange Strahlen an Schäden, rote an ausgebrochenen Tieren](docs/media/result-overview.jpg)

<p>
  <img src="docs/media/dronecam.gif" width="49%" alt="Die Kontrollkamera fliegt am gerissenen Draht vorbei, die ausgebrochenen Kühe sind markiert">
  <img src="docs/media/takeoff.gif" width="49%" alt="X500 startet von seinem Landeplatz neben dem Zaun">
</p>

## Feld-Steuerpanel

Der Jetson betreibt ein Web-Dashboard auf Port 8080 (`http://<jetson>.local:8080`) für ein Handy im Hotspot oder
einen Laptop. Es zeigt beide Kameras live, die Ziele des LD2450-Radars und den GPS-Fix und startet und stoppt die
Datenerfassung mit dem Zaundetektor v0.3. Es funktioniert offline, auf Englisch oder Polnisch. Code und Architektur
liegen in [`jetson/panel/`](jetson/panel/). Die Radarkarte hat eine abklingende Belegungs-Heatmap (an/aus und Löschen),
und die ROS-2-Karte startet und stoppt ROS 2, zeigt die Topic-Raten und zeichnet Bags auf.

<img src="docs/img/panel-demo.gif" width="960" alt="QUERRA-Panel: Live-Kameras, Radar-Heatmap, GPS (Position unscharf), Start und Stopp der Datenerfassung, ROS-2-Karte, Englisch zu Polnisch">

<img src="docs/img/panel-demo-phone.gif" width="300" alt="QUERRA-Panel auf einem Handy"> <img src="docs/img/panel-desktop.png" width="560" alt="QUERRA-Panel am Desktop">

Die GPS-Koordinaten sind in diesen Aufnahmen unscharf gemacht.

Desktop-Launcher: `sudo apt install ./querra-fence-panel_0.6.0_arm64.deb` legt ein **Querra Fence**-Icon ins Dock des
Jetson, das das Panel wieder öffnet (und es bei Bedarf startet). Siehe [packaging/deb/](packaging/deb/).

## ROS 2 (Phasen 1–3)

Die Sensoren des Jetson sind auch ROS-2-Humble-Topics. Die Knoten laufen in Docker auf der SSD und sind Clients der
Dienste, denen die Hardware gehört: Kameras vom Panel-Hub, GPS von gpsd, Radar vom Dienst ld2450-radar. Sie
veröffentlichen `sensor_msgs`-Bilder, `NavSatFix`, Radarziele, `PointCloud2` und Marker. Aufzeichnungen sind
rosbag2-MCAP-Dateien, und Foxglove verbindet sich mit `ws://localhost:8765` über einen SSH-Tunnel zum Jetson. Nutzen Sie die ROS-2-Karte im Panel oder
`ros2/ros.sh`. Details stehen in [docs/ros2.md](docs/ros2.md).

Phase 2 bringt den Zaundetektor nach ROS 2: `fence_detector` führt die TensorRT-FP16-Engine des Modells YOLO11n v0.3
auf der Jetson-GPU aus (etwa 15 Hz, 20–30 ms pro Bild von JPEG bis zu den Boxen) und veröffentlicht
`vision_msgs/Detection2DArray` sowie ein annotiertes Bild. `alert_confirm` macht aus Erkennungen nur dann
`/fence/alerts`, wenn 5 der letzten 8 Bilder am Boden auf 5 m übereinstimmen. `./ros.sh demo` (oder **Demo** im Panel)
spielt eine aufgezeichnete Gazebo-Mission durch die ganze Kette ab; `./ros.sh demo tcp://<mac>:5601` nutzt die
Live-Simulation. Foxglove-Layout: [`ros2/foxglove/querra-layout.json`](ros2/foxglove/querra-layout.json).

Phase 3 bindet PX4 selbst an: `./ros.sh demo tcp://<mac>:5601 px4:=true` startet einen micro-ROS-Agenten auf UDP 8888.
Der uXRCE-DDS-Client von PX4 veröffentlicht dort `/fmu/out/*`, und `px4_pose` macht aus Position und Kurs der Drohne
selbst `/px4/telemetry`, womit dann die Alarme verortet werden. Auf dem Mac leitet `tools/uxrce_relay.py <jetson>` den
Client von PX4 SITL an den Jetson weiter, an PX4 ändert sich also nichts. In einem simulierten Flug stimmte die
PX4-Pose mit der Telemetrie des Simulators auf 0,6 m (Median) überein, und die drei echten Schäden wurden 2,4 m, 3,0 m
und 4,2 m von ihrer wahren Position gemeldet. Mit `refly:=true` übernimmt der Jetson nach der Kontrollrunde: Er schaltet
PX4 in OFFBOARD, fliegt tief über jeden bestätigten Schaden, um ihn aus der Nähe anzusehen, und gibt mit Return zurück.
In SITL hat der ganze Flug funktioniert: 8 Anflüge, dann Rückkehr und Landung. Die Nahprüfung ist noch nicht
zuverlässig, weil der Detektor in 12 m und nicht in 6 m Höhe trainiert wurde. Details und die ehrlichen Zahlen:
[docs/ros2.md](docs/ros2.md#phase-3-px4-over-uxrce-dds).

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
    REF["fence_refly<br/>(refly:=true)"]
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
  T5 --> REF -- "OFFBOARD setpoints" --> T6
  T1 & T2 & T3 & TS & T4 & T5 --> BAG["rosbag2 MCAP<br/>/ssd/querra/bags"]
  T1 & T2 & T3 & TS & T4 & T5 --> FOX["foxglove_bridge<br/>127.0.0.1:8765, SSH tunnel"]
  ST -. "stats.json" .-> HUB
```

## Was ein Flug macht

| Schritt | Was passiert |
|---|---|
| Planen | Das Zaunpolygon aus `fence.json` wird zu einer geglätteten Route 2,5 m außerhalb des Drahts, mit 56 Wegpunkten |
| Fliegen | PX4 startet auf 12 m, fliegt die 414 m Zaun mit 5 m/s ab, kehrt zurück und landet (etwa 2,5 min) |
| Erkennen | Eine geneigte Kontrollkamera und ein simulierter EM-Sensor melden Schäden, Spannungsverlust und Tiere außerhalb des Polygons |
| Bericht | `reports/raport_*.json` für Software, `raport_*.html` mit Karte, Tabellen und Spannungsprofil |

Ergebnis des Beispielflugs in [`docs/sample-report`](docs/sample-report/sample-report.html):
**3 von 3 Schäden** gefunden, **3 von 3 ausgebrochenen Tieren** gefunden, Spannung am oberen Draht direkt nach dem Riss
verloren, **9 von 24 Tieren** gezählt (ein Flug entlang des Zauns sieht nur 10 bis 15 m in die Koppel hinein).

## Demo

**Kontrollkamera.** Was die Drohne aus 12 m sieht, mit den Erkennungen im Bild.

<p>
  <img src="docs/media/dronecam-F1.jpg" width="49%" alt="Gerissener oberer Draht, von der Drohne aus gesehen">
  <img src="docs/media/dronecam-S10.jpg" width="49%" alt="Umgefallener Pfahl und ein ausgebrochenes Schaf außerhalb des Zauns">
</p>

**Die drei Schäden am Boden.**

![Gerissener oberer Draht, umgefallener Pfahl, Ast auf den Drähten](docs/media/faults.jpg)

**Vor dem Start.** Die X500 auf ihrem Landeplatz und das Weidezaungerät am Anfang des Zauns.

<p>
  <img src="docs/media/x500-on-pad.jpg" width="49%" alt="X500 auf dem Landeplatz">
  <img src="docs/media/fence-energizer.jpg" width="49%" alt="Weidezaungerät und die ersten Zaunpfähle">
</p>

**Der Bericht.** Er öffnet sich in der Sprache, in der der Flug lief, und hat ein Menü mit neun Sprachen: EN, RO, PL,
PT, DE, ES, HR, BG, DA.

<img src="docs/media/report.png" width="640" alt="Kontrollbericht mit Karte, Schadenstabelle, ausgebrochenen Tieren und Spannungsdiagramm">

## Schnellstart

Getestet auf einem Mac mit Apple Silicon (M2, 8 GB) mit PX4 `main` (v1.18 beta) und Gazebo Harmonic 8.10.

1. PX4 einmal für die Simulation bauen, mit dem Gazebo-Setup von PX4:

   ```bash
   git clone --recursive https://github.com/PX4/PX4-Autopilot.git ~/PX4-Autopilot
   cd ~/PX4-Autopilot
   ./Tools/setup/macos.sh --sim-tools
   source .venv/bin/activate
   make px4_sitl
   ```

2. Die Kontrolle starten:

   ```bash
   git clone https://github.com/CosminBMemetea/querra-fence.git
   cd querra-fence
   ./start.sh
   ```

   Gazebo öffnet sich, die Drohne fliegt, die Erkennungen erscheinen im Terminal, und der Bericht öffnet sich im
   Browser. **Enter** für einen weiteren Flug, **Strg+C** schließt alles.

| Befehl | Was er macht |
|---|---|
| `./start.sh` | Vollautomatischer Kontrollflug mit Bericht (Standard) |
| `./start.sh manual` | Nur die Simulation; die PX4-Konsole (`pxh>`) bleibt für eigene Befehle im Terminal |
| `./start.sh headless` | Wie der Standard ohne Gazebo-Fenster; am leichtesten auf einem Laptop |
| `./start.sh mission` | Nur der Kontrollflug, in einer bereits laufenden Simulation |
| `./start.sh demo` | Ein gefilmter Flug, der alles in `docs/media` neu erzeugt |
| `./start.sh guard` | Boden + Luft: eine Bodenstation am Tor (RGB, Wärmebild, iToF, Zaunmonitor) schickt die Drohne, wenn sie ein Problem sieht; ihre Kameras sind RTSP-Streams ([Details](docs/ground-station.md)) |
| `./stop.sh` | Beendet alle Prozesse, auch Reste eines abgestürzten Laufs |
| `tools/install_launcher.sh` | Legt ein per Doppelklick startbares `Gardian Sim.command` auf den Schreibtisch |

Hängen Sie `--lang <Code>` an einen beliebigen Modus an (oder setzen Sie `GARDIAN_LANG`), um Terminal und Bericht in
einer anderen Sprache zu bekommen: `en` (Standard), `ro`, `pl`, `pt`, `de`, `es`, `hr`, `bg` oder `da`. Die Sprache des
Berichts lässt sich auch nachträglich umstellen. PX4 an anderer Stelle: `PX4_DIR=/pfad/zu/PX4-Autopilot ./start.sh`.
Im PX4-Verzeichnis wird nichts verändert.

## Bodenstation + Drohne

`./start.sh guard` fügt eine Bodenstation im Jetson-Stil auf einem Mast am Tor hinzu: RGB- und Wärmebildkamera am Mast,
ein iToF-Tiefensensor am Torpfosten und ein Zaunmonitor am anderen Ende des Drahts. Sie wacht ständig und schickt die
Drohne, wenn ein Tier durch das Tor geht oder die Zaunspannung abfällt. Ihre Kameras werden als RTSP-Streams
veröffentlicht, sodass ein echter Jetson seine Modelle auf der Simulation laufen lassen kann, bevor er ins Feld geht.
Siehe [docs/ground-station.md](docs/ground-station.md).

**Fragen Sie den Jetson, was er sieht.** `brain/server.py` läuft auf dem Jetson: Es nimmt die RTSP-Bilder und den
Live-Zustand (`sim/state_server.py`), beantwortet getippte Fragen mit einem lokalen Bild-Sprach-Modell (Ollama), das
sich auf Sensordaten stützt, und spricht die Antwort (Piper). Einrichtung und Ablauf: [docs/jetson-brain.md](docs/jetson-brain.md).

![Simulierte Streams der Bodenstation](docs/media/ground-cameras.png)

## Echter Sensor: LD2450-Radar am Jetson

Die erste echte Hardware der Bodenstation ist ein HiLink LD2450, ein 24-GHz-mmWave-Radar, das bis zu 3 Ziele verfolgt.
Es ist über einen USB-Seriell-Adapter CH340 mit dem Jetson verbunden.
`radar/` liest es aus und stellt eine Live-Radarseite bereit:
- Ziele auf einem ±60°-Fächer, mit flüssiger Bewegung, Spuren und einer Heatmap;
- Entfernung, Winkel, Geschwindigkeit und Bewegungsart jedes Ziels;
- ein 60-Sekunden-Entfernungsdiagramm und ein Aktivitätsprotokoll.

Es ist als Debian-Paket verpackt, das als Systemdienst läuft und ein App-Icon auf den Desktop legt:

```bash
sudo apt install ./ld2450-radar_1.0.1_all.deb     # von der Release-Seite
# dann "LD2450 Radar" öffnen, oder http://<jetson>:8077 von jedem Gerät im Netzwerk
```

Details, Verkabelung und die JSON/SSE-API stehen in [radar/README.md](radar/README.md).

![LD2450-Radar auf dem Jetson](docs/media/ld2450-radar.png)

## So funktioniert es

```mermaid
flowchart LR
  cfg[fence.json] --> gen[gen_world.py]
  gen --> world[Gazebo world<br/>pasture.sdf]
  px4[PX4 SITL<br/>X500] <-->|gz_bridge| world
  mission[mission.py<br/>route · arming · detector] <-->|MAVLink| px4
  mission --> events[(events.jsonl)]
  events --> director[director.py<br/>animals · camera · markers]
  director <-->|gz-transport| world
  mission --> report[report JSON + HTML]
```

| Pfad | Aufgabe |
|---|---|
| `fence.json` | Einzige Quelle der Wahrheit: Zaunpolygon, Pfähle, Schäden, Herde, ausgebrochene Tiere, Flug- und Kameraeinstellungen |
| `sim/gen_world.py` | Erzeugt die Gazebo-Welt: Zweidrahtzaun mit isoliertem Tor und Weidezaungerät, Schäden, Bäume, Hof, Herde; Look „rich“ (Himmel, texturiertes Gras, Hügel) oder der ursprüngliche „classic“ |
| `models/x500_fence` | Die X500 von PX4 plus eine Kontrollkamera mit 640×400 bei 15 fps, 55° nach unten geneigt, leichter als die serienmäßige 1280×960 |
| `sim/mission.py` | pymavlink: PX4-Parameter für ruhigen Flug, Missions-Upload, Scharfschalten als GCS, Detektor, Bericht |
| `sim/director.py` | Gazebo-Python: grasende und wandernde Tiere, Verfolgerkamera, geplante Route und Erkennungsmarker |
| `sim/geo.py` | Gemeinsame Geometrie: Pfähle, Schadensorte, Außenroute, Punkt im Polygon, lokal ⇄ GPS, Spannungsmodell |
| `sim/report.py` | HTML-Bericht mit SVG-Karte, Spannungsprofil und einem Sprachmenü (neun Sprachen) |
| `sim/i18n.py` | Jede Meldung, die ein Mensch liest, in neun Sprachen (EN, RO, PL, PT, DE, ES, HR, BG, DA) |
| `tools/` | Demo-Aufnahme, Medien-Generator, Szenario-Rekorder, Desktop-Starter, Grastexturen (`make_textures.py`), Standbilder (`snap_world.sh`) |
| `ground/`, `brain/` | Simulierter Knoten der Bodenstation; das Jetson-Gehirn, das Fragen dazu beantwortet, was es sieht |
| `radar/` | LD2450-mmWave-Radar am Jetson: Live-Webansicht und Debian-Paket |

## Konfiguration

Das ganze Szenario steht in `fence.json`. Ändern und neu starten; die Welt wird neu erzeugt.
Der Standard-Look „rich“ bringt Himmel, tiefe Sonne, texturiertes Gras, Hügel und einen Hof; die Koppel bleibt eben.
`"look": "classic"` in `fence.json` (oder `GARDIAN_LOOK=classic`) holt die ursprüngliche flache, grüne Welt zurück,
die die Trainingsdaten des Detektors weiter verwenden.

```json
"fence":   { "polygon": [[10, 6], [70, -4], [128, 14], ...], "post_spacing_m": 6.0, "strand_heights_m": [0.55, 1.0] },
"faults":  [{ "id": "F1", "type": "wire_break", "segment": 22, "strand": 1 }, ...],
"herd":    { "cows": 14, "sheep": 10 },
"mission": { "altitude_m": 12.0, "speed_ms": 5.0, "offset_outside_m": 2.5, "camera_pitch_deg": 55 }
```

Koordinaten sind lokale Meter (x nach Osten, y nach Norden) um `origin`, das die GPS-Position der Weide festlegt.

## Zaundetektor auf dem Jetson (YOLO11n)

Die Simulation trainiert jetzt die echte Wahrnehmung der Drohne. `tools/make_dataset.py` rendert zufällige Höfe in
Gazebo und beschriftet jedes Bild aus der bekannten 3D-Geometrie: 7 Klassen, ohne Handarbeit. Ein auf diesen Bildern
trainiertes YOLO11n läuft als TensorRT-FP16-Engine auf einem Jetson Orin Nano. Der Jetson liest die simulierte
Drohnenkamera über das LAN (`tools/cam_stream.py`), während PX4 die Mission fliegt, und protokolliert jede Erkennung mit GPS.

| Modell | Val mAP50 | Auf dem Jetson (simulierte Mission) | Release |
|---|---|---|---|
| v0.1 · Checkpoint aus Epoche 2 | 0.72 | gerissener Draht F1 gefunden (0.78); schwach beim umgefallenen Pfahl | `model-v0.1` |
| v0.2 · 25 Epochen | 0.921 | 13.3 fps; F1, F2, F3 alle gefunden (0.94 / 0.96 / 0.84); 385 Bilder mit falschem gerissenem Draht | `model-v0.2` |
| v0.3 · mit gezielten Daten feinjustiert | 0.916 (Testset 0.912) | `wire_break` Test-mAP50 0.58 → 0.68; mit GPS-Bestätigung 5 von 8 Fehlalarme 33 → 6, alle Schäden gefunden | `model-v0.3` |
| v0.4 · beide Weltansichten | 0.956 (Testset 0.938 classic, 0.938 rich) | Welt rich: 3 von 3 Schäden (v0.3: 1 von 3); Mission classic: 13 Fehlalarme (v0.3: 5), daher nur für Live-Flüge in Gazebo | `model-v0.4` |
| v0.5 · Flugposen, Stream-JPEG | 0.952 (Testset 0.937 classic, 0.937 rich) | trainiert auf Bildern in Flugpose, komprimiert wie der Kamerastream: 3 von 3 Schäden und 0 Fehlalarme in beiden Live-Flügen (v0.4: 13 classic, 6 rich); das Standardmodell | `model-v0.5` |

![v0.2 auf dem Jetson: gerissener Draht, umgefallener Pfahl, Ast und der falsche gerissene Draht, den v0.3 reduziert](docs/img/v0.2-jetson-faults.jpg)

- [Trainingsprotokoll](docs/retraining-log.md): was jede Version verpasst hat und was sich geändert hat.
- [Model Card](docs/model-card.md): Daten, Metriken, Grenzen und Reproduktion.
- [Modelle und Daten](ml/README.md): Register aller Modelle und Datensätze, Trainingsprotokolle und sha256 der Modelldateien.
- [Jetson-Integration](docs/jetson-integration.md): die Kameraquelle `sim:`, der Detektor und der Feldmodus in querra-scout.

## Bodenroboter unter den Bäumen (Simulation, Phase 0)

Unter dem Kronendach sieht die Drohne den Zaun nicht und kann nicht sicher fliegen, und GNSS liegt mehrere Meter
daneben. Dort kann ein kleiner Bodenroboter patrouillieren: eine eingezäunte Waldkoppel, ein Wildgehege, ein
Zoogehege. Phase 0 läuft in Gazebo: 500 m Zaun durch einen prozedural erzeugten Wald mit fünf Schäden, ein
Skid-Steer-Roboter mit 16-Strahl-LiDAR, Kamera, IMU und GNSS, das unter den Kronen schlechter wird, und das
„Gehirn“ der Patrouille in ROS 2 auf dem Jetson.

![Der Waldstreifen im LiDAR des Bodenroboters: Baumstämme mit orangem Band, wo sie die von SLAM genutzte Schicht schneiden, der Zaundraht als orange Linie, die Kronen darüber, der gefahrene Weg in Weiß](docs/media/ugv-lidar-forest.jpg)

- **Teach and Repeat mit slam_toolbox:** Der Roboter fährt die Runde einmal und baut dabei eine Karte, danach
  lokalisiert er sich bei jeder Patrouille darauf. In 10 von 10 Patrouillen schaffte er die ganze Runde, 0,18 m neben
  der Route (95. Perzentil), die SLAM-Position im Median 0,26 m von der wahren und durchgehend unter 1 m. Unter den
  Bäumen lag GNSS im Median 4,3 m daneben, und nur mit Radodometrie blieb der Roboter nach etwa 100 m stecken.
- **Auf dem Orin Nano** braucht der ganze Bodenroboter-Stack etwa 1,2 der 6 Kerne.
- **Schäden vom Boden aus:** der Bodensicht-Detektor ground-v0.3 läuft auf der Seitenkamera des Roboters, auf dem
  Jetson. In 10 Live-Patrouillen fand er jedes Mal alle 5 Schäden, 50 von 50, ohne einen Fehlalarm, und ebenso mit dem
  Zaun aus dünnem Stahldraht, wo ground-v0.2 jeden gerissenen Draht übersah.

Starten: `./ugv.sh` auf dem Mac und `./ros.sh ugv tcp://<mac>:5611 pose:=slam slam:=localization detect:=true` auf dem Jetson. Details, Abbildungen und Ergebnisse: [docs/ugv.md](docs/ugv.md).

## Simulation und Wirklichkeit

Der Flug ist echter PX4-Code: dieselbe Mission, dieselben Parameter und MAVLink-Befehle würden eine echte X500 steuern.
Die Wahrnehmung ist noch nicht echt, und die Boxen in den Demo-Bildern sagen das:

- **Die Erkennung** in `sim/mission.py` nutzt noch die wahren Positionen aus Gazebo, um zu zeigen, was die Kamera
  melden würde. Das Bildmodell, das sie ersetzt, läuft bereits auf dem Jetson (siehe [Zaundetektor](#zaundetektor-auf-dem-jetson-yolo11n)).
- **Die Zaunspannung** kommt aus einem einfachen Stromkreismodell entlang des Zauns. Eine echte Version braucht einen
  Sensor, der die Impulse des Weidezaungeräts aus der Luft auffängt, oder feste Spannungsmonitore am Zaun.
- **Abdeckung**: Aus 12 m sieht die Kamera etwa 10 bis 15 m zu jeder Seite. Für die ganze Herde braucht es einen zusätzlichen Rasterflug.

## Roadmap

1. Einen Detektor auf dem Kamerastream aus Gazebo trainieren, dann auf echten Zaunfotos (gerissener Draht, schiefer
   Pfahl, Bewuchs, Rinder, Schafe)
2. Den Zaun aus einer GPS-Begehung oder einer KML/GeoJSON-Datei importieren statt aus lokalen Metern
3. Gimbal und Wärmebildkamera für Nachtkontrollen
4. Rasterflug, um die ganze Herde zu zählen
5. Alarme aufs Handy und eine Karte offener Schäden
6. Das LD2450-Radar als echter Torzähler im Wachmodus, statt des simulierten iToF-Sensors
7. Hardware: X500 V2, Pixhawk, Raspberry Pi 5 oder Jetson als Bordrechner, mit demselben MAVLink-Missionscode
8. Real und simuliert nebeneinander: ein echtes Drohnenvideo neben einem simulierten Flug in gleicher Höhe, mit gleicher Geschwindigkeit und gleichem Kamerawinkel, mit den Boxen desselben Detektors auf beiden Seiten, um die Lücke zwischen Simulation und Realität zu zeigen und wie jedes neue Modell sie schließt

Die nächtliche Raubtierwache (Wärmebildkamera und Radar am Tor) ist geplant; siehe die
[Projektseite](https://cosminbmemetea.github.io/querra-fence/?lang=de#roadmap).

## Hinweise

- Die Simulation spricht neun Sprachen (`--lang pl`, `--lang de`, …). Logs sind immer auf Englisch. In den JSON-Daten
  wird Text, den ein Mensch liest, in allen Sprachen gespeichert.
- Linux ist noch nicht getestet. Die Skripte erwarten die macOS-Gazebo-Umgebung von PX4 (`Tools/setup/macos/.pixi`) und
  öffnen den Bericht mit `open`.
- Die Logs jedes Laufs liegen in `run/`: `mission.log`, `px4.log`, `gz_server.log`, `director.log`.
  Die zwei Fehler „Unable to load Ogre Plugin“ in `gz_server.log` sind unter macOS normal; die Kamera rendert trotzdem.

## Lizenz

QUERRA Fence ist freie Open-Source-Software unter der **GNU Affero General Public License v3.0 oder später**
([LICENSE](LICENSE)). Sie dürfen sie nutzen, untersuchen, ändern und weitergeben, auch kommerziell. Wenn Sie eine
geänderte Version weitergeben oder als Dienst betreiben, den andere über ein Netzwerk nutzen, müssen Sie ihnen den
Quellcode unter derselben Lizenz anbieten.

- Die trainierten Zaunmodelle in den [Releases](https://github.com/CosminBMemetea/querra-fence/releases) stehen unter derselben Lizenz (sie sind mit Ultralytics YOLO11
  trainiert, das ebenfalls unter AGPL-3.0 steht).
- `ros2/src/px4_msgs` enthält aus PX4 kopierte Nachrichtendefinitionen und behält die BSD-3-Clause-Lizenz von PX4
  ([ihre LICENSE](ros2/src/px4_msgs/LICENSE)).
