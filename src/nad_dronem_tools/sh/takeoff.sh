#!/usr/bin/env bash
# Uzbrojenie i start przez konsole MAVProxy (sesja tmux 'sitl'), czekanie na wysokosc.
ALT=${1:-15}
docker exec knr_drone bash -lc "
tmux send-keys -t sitl 'mode guided' Enter; sleep 3
tmux send-keys -t sitl 'arm throttle' Enter; sleep 4
tmux send-keys -t sitl 'takeoff $ALT' Enter
source ~/ros_ws/install/setup.bash
for i in \$(seq 1 30); do
  a=\$(timeout 5 ros2 topic echo --once knr_hardware/telemetry drone_interfaces/msg/Telemetry 2>/dev/null | awk '/^alt:/{print \$2}')
  echo \"t=\$((i*3))s alt=\$a\"
  if [ -n \"\$a\" ] && awk -v a=\"\$a\" -v t=$ALT 'BEGIN{exit !(a>t-0.7)}'; then break; fi
  sleep 2
done
tail -n 6 /root/logs/sitl.log | grep -E 'ARM|Arm|takeoff|Mode|GUIDED|PreArm|Got' 
"
