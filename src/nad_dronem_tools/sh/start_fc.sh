#!/usr/bin/env bash
# Kontroler misji: cel = dron (klasa 1 na /people_detections), cel na wysokosci TH m, lot na ALT m.
# Uzycie: start_fc.sh ALT TH CZAS_OBSERWACJI  (liczby z kropka, np. 15.0 5.0 90)
# Zmienne: SAME=false wylacza wymog ID sciezki; KPVX (4.0) i VMAX (4.0) - predkosc podlotu;
#          KPH (kp_hover, 0.2) - sila korekty w zawisie; LOST (lost_timeout, 3.0) - po ilu s bez detekcji cel jest zgubiony.
ALT=${1:-15.0}; TH=${2:-5.0}; T=${3:-90}
docker exec knr_drone bash -lc "
tmux kill-session -t fc 2>/dev/null
tmux new-session -d -s fc \"bash -lc 'source ~/ros_ws/install/setup.bash; ros2 launch drone_bringup suas_flight_controller.launch.py detection_topic:=/people_detections target_alt:=$ALT target_height:=$TH require_same_track:=${SAME:-true} kp_vx:=${KPVX:-4.0} max_vel:=${VMAX:-4.0} kp_hover:=${KPH:-0.2} lost_timeout:=${LOST:-3.0} > /root/logs/fc.log 2>&1'\"
sleep $T
grep -E 'START|focal|POTWIERDZONY|APPROACH|HOVER|NAD |ZGUBIONY|Error|Traceback' /root/logs/fc.log | cut -c1-200 | tail -n 15
echo ---; tail -n 3 /root/logs/fc.log | cut -c1-220
"
