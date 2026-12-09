#!/usr/bin/env python3
"""Klatki kontrolne kamery z ziemi: cel w podanych punktach trasy, kamera jak w ground_rec.py (9,5 m na poludnie, 1,5 m).
Uzycie: ground_snap.py OUT.jpg x1,y1 x2,y2 ...
"""
import math, sys, time
import numpy as np, cv2
from gz.transport13 import Node
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.boolean_pb2 import Boolean
W = "aruco_plain"; gz = Node(); last = {}
gz.subscribe(Image, "/chase_cam/image", lambda m: last.update(img=(time.time(), m)))
def setp(name, x, y, z, yaw=0.0, pitch=0.0):
    r = Pose(); r.name = name; r.position.x, r.position.y, r.position.z = x, y, z
    sz, cz, sp, cp = math.sin(yaw / 2), math.cos(yaw / 2), math.sin(pitch / 2), math.cos(pitch / 2)
    r.orientation.w, r.orientation.x, r.orientation.y, r.orientation.z = cz * cp, -sz * sp, cz * sp, sz * cp
    gz.request(f"/world/{W}/set_pose", r, Pose, Boolean, 300)
tiles = []
for p in sys.argv[2:]:
    x, y = (float(v) for v in p.split(",")); z = 5.0
    setp("drone_target", x, y, z)
    cx, cy, cz = x, y - 9.5, float(__import__("os").environ.get("CAM_Z", "1.5"))
    setp("chase_cam", cx, cy, cz, yaw=math.atan2(y - cy, x - cx), pitch=-math.atan2(z - cz, 9.5))
    t0 = time.time(); time.sleep(1.0)
    while last.get("img", (0,))[0] < t0 + 0.8: time.sleep(0.05)
    m = last["img"][1]; im = cv2.cvtColor(np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3), cv2.COLOR_RGB2BGR)
    cv2.putText(im, p, (10, 40), 0, 1.2, (0, 0, 255), 3); tiles.append(cv2.resize(im, (640, 360)))
while len(tiles) % 2: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(sys.argv[1], np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)])); print("zapisano", sys.argv[1])
