#!/usr/bin/env bash
# Zatrzymuje wszystkie sesje symulacji w kontenerze (fc, det, mv, cr, rec, sitl, gz) i dobija procesy.
docker exec knr_drone bash -c '
for s in fc det mv cr rec sitl gz; do tmux kill-session -t $s 2>/dev/null; done
sleep 3
pkill -f "gz sim" ; pkill -f arducopter ; pkill -f mavproxy ; pkill -f ros2 ; pkill -f rqt_image_view ; pkill -f yolo_detector ; pkill -f drone_handler
sleep 3
pgrep -af "gz sim|arducopter|mavproxy|yolo|drone_handler|suas" || echo "wszystko zatrzymane"
'
