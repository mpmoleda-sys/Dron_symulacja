#!/usr/bin/env bash
# Montaz porownania z dolu / z gory. Uzycie: ground_video.sh NAZWA "TYTUL" [check]
N=${1:-ground1}; TITLE=${2:-"Z dołu: kamera na ziemi ok. 10 m od celu (tło: niebo)"}
T=/root/ros_ws/src/nad_dronem_tools; L=/root/logs/chase
if [ "$3" = check ]; then
  docker exec knr_drone python3 $T/ground_compose.py $L/$N $L/run3 /dev/null --title "$TITLE" --check $T/${N}_check.jpg
else
  docker exec knr_drone python3 $T/ground_compose.py $L/$N $L/run3 $L/dron_z_dolu_$N.mp4 --title "$TITLE"
fi
