#!/usr/bin/env bash
# Sprawdza, czy nagrania sie odczytuja: liczba klatek, rozmiar, fps.
docker exec knr_drone bash -c '
pgrep -af "chase_rec|move_target" || echo "procesy zakonczone"
for f in "$@"; do
  printf "%s: " "$f"
  ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames,width,height,r_frame_rate -of csv=p=0 "$f"
done' _ "$@"
