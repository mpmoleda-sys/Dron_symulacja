#!/usr/bin/env bash
# Ruch celu (tmux 'mv') + kamera obserwatora z nagrywaniem (tmux 'cr').
# Uzycie: start_chase.sh NAZWA [START x,y,z] [PREDKOSC] [HOLD]
# Wyjscie pythona idzie prosto do pliku (bez tee), zeby Ctrl+C w stop_chase.sh trafial tylko w python.
N=${1:-run1}; S=${2:-25,5,5}; V=${3:-0.5}; H=${4:-12}
T=/root/ros_ws/src/nad_dronem_tools
docker exec knr_drone bash -lc "
mkdir -p /root/logs/chase
tmux kill-session -t mv 2>/dev/null; tmux kill-session -t cr 2>/dev/null
tmux new-session -d -s mv \"bash -lc 'python3 -u $T/move_target.py --start $S --speed $V --hold $H --log /root/logs/chase/${N}_poses.csv > /root/logs/chase/${N}_mv.log 2>&1'\"
tmux new-session -d -s cr \"bash -lc 'source ~/ros_ws/install/setup.bash; python3 -u $T/chase_rec.py --out /root/logs/chase/$N --preview /root/logs/chase/${N}_preview.jpg > /root/logs/chase/${N}_cr.log 2>&1'\"
sleep 10
cat /root/logs/chase/${N}_mv.log; tail -n 3 /root/logs/chase/${N}_cr.log
ls -la /root/logs/chase/ | grep ${N}_
"
