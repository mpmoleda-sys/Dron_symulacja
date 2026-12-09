#!/usr/bin/env bash
# Gazebo + drone_handler w tmux 'gz'. Uzycie: start_gz.sh [swiat.sdf]
W=${1:-drone_chase.sdf}
docker exec knr_drone bash -lc "
mkdir -p /root/logs
tmux kill-session -t gz 2>/dev/null
tmux new-session -d -s gz \"bash -lc 'source ~/ros_ws/install/setup.bash; ros2 launch drone_bringup gazeboo_ap_sim.launch.py world:=$W 2>&1 | tee /root/logs/gz.log'\"
sleep 25
grep -iE 'error|exception' /root/logs/gz.log | grep -v 'No such' | tail -5
echo ---; tail -n 3 /root/logs/gz.log | cut -c1-200
"
