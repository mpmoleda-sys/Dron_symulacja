#!/usr/bin/env bash
# Czeka az SITL sie skompiluje i zlapie GPS (max ~10 min), potem wypisuje stan.
for i in $(seq 1 56); do
  if docker exec knr_drone grep -q "using GPS" /root/logs/sitl.log 2>/dev/null; then break; fi
  if docker exec knr_drone grep -qE "Build failed|error:" /root/logs/sitl.log 2>/dev/null; then break; fi
  sleep 10
done
docker exec knr_drone bash -c 'grep -nE "error:|Build failed|using GPS|PreArm" /root/logs/sitl.log | tail -6; echo ---; tail -n 4 /root/logs/sitl.log; echo ---; grep -E "ready to arm|onnected" /root/logs/gz.log | tail -3'
