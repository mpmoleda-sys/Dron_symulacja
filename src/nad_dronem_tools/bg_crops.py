#!/usr/bin/env python3
"""Powiekszone wycinki wokol rzutu drona (z Gazebo) dla klatek z danym tlem: czy dron jest widoczny.
Uzycie: bg_crops.py PREFIX OUT.jpg [N=10]
"""
import csv, math, sys
import cv2, numpy as np
P, out = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 10
rows = list(csv.DictReader(open(P + "_ground.csv"))); yolo = list(csv.DictReader(open(P + "_yolo.csv")))
def rot(qw, qx, qy, qz):
    return np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                     [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                     [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
F = 640 / math.tan(0.6)
def proj(r):
    C = np.array([float(r[f"cam_{k}"]) for k in "xyz"]); R = rot(*(float(r[f"cam_{k}"]) for k in ("qw", "qx", "qy", "qz")))
    d = R.T @ (np.array([float(r[f"tgt_{k}"]) for k in "xyz"]) - C); return 640 - F * d[1] / d[0], 360 - F * d[2] / d[0]
cap = cv2.VideoCapture(P + "_ground.mp4"); YY, XX = np.mgrid[0:720, 0:1280]; tiles = []
idx = np.linspace(150, len(rows) - 150, 60).astype(int)
for i in idx:
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(i)); ok, im = cap.read()
    u, v = proj(rows[i]); ring = (np.hypot(XX - u, YY - v) >= 26) & (np.hypot(XX - u, YY - v) <= 44); px = im[ring].astype(int)
    sky = ((px.min(1) >= 195) & (px.max(1) <= 240) & (px.max(1) - px.min(1) <= 14)).mean()
    if sky >= 0.5: continue
    x0, y0 = int(u) - 60, int(v) - 60
    c = cv2.copyMakeBorder(im, 60, 60, 60, 60, cv2.BORDER_CONSTANT)[y0 + 60:y0 + 180, x0 + 60:x0 + 180]
    c = cv2.resize(c, (240, 240), interpolation=cv2.INTER_NEAREST)
    cv2.drawMarker(c, (120, 120), (0, 0, 255), cv2.MARKER_CROSS, 60, 1)
    cv2.putText(c, f"#{i} {'YOLO' if yolo[i]['conf'] else '-'}", (4, 20), 0, 0.6, (0, 0, 255), 2); tiles.append(c)
    if len(tiles) == N: break
while len(tiles) % 5: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(out, np.vstack([np.hstack(tiles[k:k + 5]) for k in range(0, len(tiles), 5)])); print("zapisano", len(tiles))
