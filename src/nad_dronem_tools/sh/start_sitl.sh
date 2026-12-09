#!/usr/bin/env bash
# ArduCopter SITL (konsola MAVProxy) w tmux 'sitl'; potem wait_sitl.sh.
docker exec knr_drone bash -lc "
tmux kill-session -t sitl 2>/dev/null
tmux new-session -d -s sitl -x 200 -y 50 \"cd /root && /tools/ardupilot/Tools/autotest/sim_vehicle.py -v ArduCopter -w -f gazebo-iris --model JSON --add-param-file=/root/ros_ws/src/drone_bringup/SITL_param/gazebo_iris.parm --out=udp:172.17.0.1:14550 2>&1 | tee /root/logs/sitl.log\"
sleep 3; tail -n 2 /root/logs/sitl.log
"
