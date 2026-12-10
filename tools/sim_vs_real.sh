#!/usr/bin/env bash
# Real drone footage beside a simulated flight that copies it (tools/sim_vs_real.py). Stop the main simulation first.
#   tools/sim_vs_real.sh VIDEO.MP4 [--start 40 --end 80] [--model MODEL.pt] [--labels] [--out DIR]
# Renders in the Gazebo Python (PX4's pixi environment), then composes in the training Python ($QUERRA_VENV, default
# ~/.querra-train-venv: Pillow, and Ultralytics for --model).
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PX4_DIR="${PX4_DIR:-$HOME/PX4-Autopilot}"
eval "$(pixi shell-hook --manifest-path "$PX4_DIR/Tools/setup/macos")"   # before set -u (its completion trips on it)
set -eu
bash "$ROOT/tools/make_dataset.sh" --run "$ROOT/tools/sim_vs_real.py" render "$@"
YOLO_AUTOINSTALL=false "${QUERRA_VENV:-$HOME/.querra-train-venv}/bin/python" "$ROOT/tools/sim_vs_real.py" compose "$@"
