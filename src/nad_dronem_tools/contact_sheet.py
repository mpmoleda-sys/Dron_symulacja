#!/usr/bin/env python3
"""Zestaw klatek (obserwator | kamera drona) dla podanych czasow symulacji + przechyl naszego drona.
Uzycie: contact_sheet.py PREFIX OUT.jpg T1 T2 ...  (PREFIX = /root/logs/chase/run1)
"""
import csv, math, sys
import cv2, numpy as np

pre, out, times = sys.argv[1], sys.argv[2], [float(t) for t in sys.argv[3:]]
rows = list(csv.DictReader(open(pre + "_frames.csv")))
ts = np.array([float(r["t_sim"]) for r in rows])
cc, co = cv2.VideoCapture(pre + "_chase.mp4"), cv2.VideoCapture(pre + "_onboard.mp4")
tiles = []
for t in times:
    i = int(np.argmin(abs(ts - t))); r = rows[i]
    qw, qx, qy, qz = (float(r[f"our_{k}"]) for k in ("qw", "qx", "qy", "qz"))
    pitch = math.degrees(math.asin(max(-1, min(1, 2 * (qw * qy - qz * qx)))))
    yaw = math.degrees(math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz)))
    cc.set(cv2.CAP_PROP_POS_FRAMES, i); co.set(cv2.CAP_PROP_POS_FRAMES, i)
    _, a = cc.read(); _, b = co.read()
    a = cv2.resize(a, (640, 360)); b = cv2.resize(b, (360, 360))
    tile = np.hstack([a, b])
    txt = (f"t={t:.1f} our=({float(r['our_x']):.1f},{float(r['our_y']):.1f},{float(r['our_z']):.1f}) "
           f"pitch={pitch:+.0f} yaw={yaw:+.0f}")
    cv2.putText(tile, txt, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    tiles.append(tile)
cv2.imwrite(out, np.vstack(tiles)); print("zapisano", out, len(tiles))
