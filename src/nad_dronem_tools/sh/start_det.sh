#!/usr/bin/env bash
# Detektor (nasz model, tylko klasa 1 = drone, podpis "dron") + opcjonalnie nagrywanie podgladu z ramkami.
# Zmienne: CONF (prog, domyslnie 0.15), ISZ (wejscie YOLO, domyslnie 1600), FPS (nagrywanie), REC=1 wlacza video_recorder.
M=/root/ros_ws/src/drone_detector/models/drone_bird_yolo26n.pt
docker exec knr_drone bash -lc "
tmux kill-session -t det 2>/dev/null
tmux new-session -d -s det \"bash -lc 'source ~/ros_ws/install/setup.bash; ros2 launch drone_bringup suas_detect_gazebo.launch.py model_path:=$M classes:=1 class_names:=ptak,dron conf:=${CONF:-0.15} input_size:=${ISZ:-1600} 2>&1 | tee /root/logs/det.log'\"
if [ '${REC:-0}' = 1 ]; then
  tmux kill-session -t rec 2>/dev/null; sleep 12
  tmux new-session -d -s rec \"bash -lc 'source ~/ros_ws/install/setup.bash; ros2 run drone_camera video_recorder --ros-args -p camera_topic:=/tent_detections/image -p autostart:=true -p fps:=${FPS:-5.0} -p save_directory_base:=/root/logs/video 2>&1 | tee /root/logs/rec.log'\"
fi
sleep 15
grep -E 'Klasy modelu|input_size|FPS|rror' /root/logs/det.log | cut -c1-200 | tail -4
"
