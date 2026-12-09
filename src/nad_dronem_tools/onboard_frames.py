#!/usr/bin/env python3
"""Pelne klatki kamery drona (z nagrania onboard) dla podanych czasow symulacji, obok siebie.
Uzycie: onboard_frames.py PREFIX OUT.jpg T1 T2 ...
"""
import csv, sys
import cv2, numpy as np
pre, out, times = sys.argv[1], sys.argv[2], [float(t) for t in sys.argv[3:]]
rows = list(csv.DictReader(open(pre + "_frames.csv")))
ts = np.array([float(r["t_sim"]) for r in rows])
co = cv2.VideoCapture(pre + "_onboard.mp4")
tiles = []
for t in times:
    i = int(np.argmin(abs(ts - t)))
    co.set(cv2.CAP_PROP_POS_FRAMES, i); _, b = co.read()
    cv2.putText(b, f"t={t:.1f}", (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
    tiles.append(b)
cv2.imwrite(out, np.hstack(tiles)); print("zapisano", out)
