#!/usr/bin/env python3
"""Kamera na ziemi patrzy w gore na drona-cel (jak zdjecia w zbiorze uczacym: dron widziany z dolu).
Model chase_cam jedzie po ziemi razem z celem: stala odleglosc (--dist m w poziomie, kamera na --cam_z m),
zawsze wycelowana w cel. Zapis: <out>_ground.mp4 + <out>_ground.csv (t_sim, pozycja kamery i celu).
Zatrzymanie: SIGINT albo --duration s.
"""
import argparse, csv, math, queue, signal, threading, time
import numpy as np, cv2
from gz.transport13 import Node
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.boolean_pb2 import Boolean

W, TGT, CAM = "aruco_plain", "drone_target", "chase_cam"
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="/root/logs/chase/ground")
ap.add_argument("--dist", type=float, default=9.5)
ap.add_argument("--cam_z", type=float, default=1.5)
ap.add_argument("--az", type=float, default=-90.0)      # kierunek od celu do kamery (st.), -90 = kamera na poludnie od celu
ap.add_argument("--fps", type=float, default=15.0)
ap.add_argument("--duration", type=float, default=600.0)
a = ap.parse_args()

gz = Node(); pos = {}
def on_pose(m):
    for p in m.pose:
        if p.name in (TGT, CAM):
            o = p.orientation
            pos[p.name] = (p.position.x, p.position.y, p.position.z, o.w, o.x, o.y, o.z)
gz.subscribe(Pose_V, f"/world/{W}/pose/info", on_pose)
frames = queue.Queue(maxsize=30)
def on_img(m):
    im = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3)
    try:
        frames.put_nowait((m.header.stamp.sec + m.header.stamp.nsec * 1e-9, cv2.cvtColor(im, cv2.COLOR_RGB2BGR), dict(pos)))
    except queue.Full:
        pass
gz.subscribe(Image, "/chase_cam/image", on_img)

stop = threading.Event()
def aim():
    sm = None
    while not stop.is_set():
        g = pos.get(TGT)
        if g:
            g = np.array(g[:3]); sm = g if sm is None else sm + 0.35 * (g - sm)
            az = math.radians(a.az)
            cx, cy, cz = sm[0] + a.dist * math.cos(az), sm[1] + a.dist * math.sin(az), a.cam_z
            yaw = math.atan2(sm[1] - cy, sm[0] - cx)
            pitch = -math.atan2(sm[2] - cz, math.hypot(sm[0] - cx, sm[1] - cy))   # ujemny = w gore
            req = Pose(); req.name = CAM
            req.position.x, req.position.y, req.position.z = cx, cy, cz
            sz, cz_, sp, cp = math.sin(yaw / 2), math.cos(yaw / 2), math.sin(pitch / 2), math.cos(pitch / 2)
            req.orientation.w, req.orientation.x, req.orientation.y, req.orientation.z = cz_ * cp, -sz * sp, cz_ * sp, sz * cp
            gz.request(f"/world/{W}/set_pose", req, Pose, Boolean, 300)
        time.sleep(0.03)
threading.Thread(target=aim, daemon=True).start()
signal.signal(signal.SIGINT, lambda *_: stop.set()); signal.signal(signal.SIGTERM, lambda *_: stop.set())

vw = None; i = 0; t0 = time.time()
f = open(a.out + "_ground.csv", "w", newline=""); w = csv.writer(f)
w.writerow(["i", "t_sim", "cam_x", "cam_y", "cam_z", "cam_qw", "cam_qx", "cam_qy", "cam_qz",
            "tgt_x", "tgt_y", "tgt_z", "tgt_qw", "tgt_qx", "tgt_qy", "tgt_qz"])
try:
    while not stop.is_set() and time.time() - t0 < a.duration:
        try:
            t, im, p = frames.get(timeout=0.5)
        except queue.Empty:
            continue
        if vw is None:
            vw = cv2.VideoWriter(a.out + "_ground.mp4", cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (im.shape[1], im.shape[0]))
        vw.write(im)
        w.writerow([i, f"{t:.3f}", *(f"{v:.4f}" for v in p.get(CAM, (np.nan,) * 7)), *(f"{v:.4f}" for v in p.get(TGT, (np.nan,) * 7))])
        i += 1
        if i % 150 == 0:
            f.flush(); print(f"klatek {i}, t_sim={t:.1f}", flush=True)
finally:
    stop.set()
    if vw is not None: vw.release()
    f.close(); print(f"zamkniete: {i} klatek", flush=True)
