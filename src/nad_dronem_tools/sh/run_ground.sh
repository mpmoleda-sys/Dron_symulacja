#!/usr/bin/env bash
# Przelot celu po trasie z misji (bez naszego drona) + nagrywanie kamera z ziemi (widok z dolu).
# Uzycie: run_ground.sh NAZWA   -> /root/logs/chase/NAZWA_ground.mp4/.csv, NAZWA_poses.csv, NAZWA_mv.log
N=${1:-ground1}
T=/root/ros_ws/src/nad_dronem_tools
docker exec knr_drone bash -lc "
mkdir -p /root/logs/chase
tmux kill-session -t mv 2>/dev/null; tmux kill-session -t gr 2>/dev/null
tmux new-session -d -s gr \"bash -lc 'python3 -u $T/ground_rec.py --out /root/logs/chase/$N > /root/logs/chase/${N}_gr.log 2>&1'\"
sleep 3
tmux new-session -d -s mv \"bash -lc 'python3 -u $T/move_target.py --start 25,5,5 --speed 0.4 --now 6 --tail 5 --log /root/logs/chase/${N}_poses.csv > /root/logs/chase/${N}_mv.log 2>&1'\"
for i in \$(seq 1 90); do grep -q zamkniete /root/logs/chase/${N}_mv.log 2>/dev/null && break; sleep 3; done
tmux send-keys -t gr C-c
for i in \$(seq 1 20); do grep -q zamkniete /root/logs/chase/${N}_gr.log && break; sleep 1; done
cat /root/logs/chase/${N}_mv.log; tail -n 1 /root/logs/chase/${N}_gr.log
"
