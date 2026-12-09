#!/usr/bin/env python3
"""Kamera obserwatora (model chase_cam) + nagranie surowych klatek do montazu.

- Co klatke ustawia chase_cam (set_pose) tak, by patrzyla na punkt miedzy dronami
  (wygladzone), z odleglosci zaleznej od rozstawu dronow.
- Na kazda klatke z /chase_cam/image (czas symulacji) zapisuje:
  * klatke obserwatora do <out>_chase.mp4,
  * ostatni podglad detektora (/tent_detections/image) do <out>_onboard.mp4 (720x720),
  * wiersz CSV: t_sim, wiek podgladu, pozycje i orientacja kamery oraz obu dronow (do podpisow w montazu).
- Zatrzymanie: SIGINT (Ctrl+C) -> pliki sa domykane w finally.
"""
import argparse, csv, math, queue, signal, threading, time
import numpy as np, cv2, rclpy
from rclpy.node import Node as RosNode
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image as RosImage
from gz.transport13 import Node
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.boolean_pb2 import Boolean

W = "aruco_plain"
OUR, TGT, CAM = "iris_with_gimbal", "drone_target", "chase_cam"
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="/root/logs/chase/run")
ap.add_argument("--fps", type=float, default=15.0)
ap.add_argument("--depress", type=float, default=35.0)   # st. w dol
ap.add_argument("--az", type=float, default=-100.0)      # kierunek od celu do kamery (st., 0 = +x)
ap.add_argument("--preview", default="")                 # jpg z pierwszej pelnej klatki (kontrola kadru)
ap.add_argument("--duration", type=float, default=900.0)
a = ap.parse_args()

gz = Node()
pos = {}
def on_pose(m):
    for p in m.pose:
        if p.name in (OUR, TGT, CAM):
            o = p.orientation
            pos[p.name] = (p.position.x, p.position.y, p.position.z, o.w, o.x, o.y, o.z)
gz.subscribe(Pose_V, f"/world/{W}/pose/info", on_pose)

frames = queue.Queue(maxsize=30)
def on_img(m):
    a_ = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3)
    t = m.header.stamp.sec + m.header.stamp.nsec * 1e-9
    try:
        frames.put_nowait((t, cv2.cvtColor(a_, cv2.COLOR_RGB2BGR), dict(pos)))
    except queue.Full:
        pass
gz.subscribe(Image, "/chase_cam/image", on_img)

# ── podglad detektora (ROS) ──
rclpy.init()
rn = RosNode("chase_rec")
onboard = {"img": None, "t": 0.0}
def on_onboard(m):
    if m.encoding in ("bgr8", "rgb8"):
        img = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3)
        if m.encoding == "rgb8":
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        onboard["img"] = cv2.resize(img, (720, 720), interpolation=cv2.INTER_AREA)
        onboard["t"] = time.time()
be = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.BEST_EFFORT)
rn.create_subscription(RosImage, "/tent_detections/image", on_onboard, be)
threading.Thread(target=rclpy.spin, args=(rn,), daemon=True).start()

# ── sterowanie kamera (osobny watek, set_pose blokuje ~70 ms) ──
stop = threading.Event()
def aim_loop():
    look, dist = None, None
    while not stop.is_set():
        o, g = pos.get(OUR), pos.get(TGT)
        if o and g:
            mid = np.array([(o[0] + g[0]) / 2, (o[1] + g[1]) / 2, (o[2] + g[2]) / 2])
            sep = math.hypot(o[0] - g[0], o[1] - g[1])
            d_want = min(30.0, max(19.0, 1.2 * sep + 8.0))
            look = mid if look is None else look + 0.2 * (mid - look)
            dist = d_want if dist is None else dist + 0.05 * (d_want - dist)
            dep, az = math.radians(a.depress), math.radians(a.az)
            h = dist * math.cos(dep)
            cx, cy, cz = look[0] + h * math.cos(az), look[1] + h * math.sin(az), look[2] + dist * math.sin(dep)
            yaw = math.atan2(look[1] - cy, look[0] - cx)
            pitch = dep
            req = Pose(); req.name = CAM
            req.position.x, req.position.y, req.position.z = cx, cy, cz
            sz, cz_, sp, cp = math.sin(yaw / 2), math.cos(yaw / 2), math.sin(pitch / 2), math.cos(pitch / 2)
            req.orientation.w, req.orientation.x, req.orientation.y, req.orientation.z = cz_ * cp, -sz * sp, cz_ * sp, sz * cp
            gz.request(f"/world/{W}/set_pose", req, Pose, Boolean, 300)
        time.sleep(0.03)
threading.Thread(target=aim_loop, daemon=True).start()

signal.signal(signal.SIGINT, lambda *_: stop.set())
signal.signal(signal.SIGTERM, lambda *_: stop.set())

vw_c = vw_o = None
f = open(a.out + "_frames.csv", "w", newline="")
cw = csv.writer(f)
hdr = ["i", "t_sim", "onboard_age_s"]
for n in ("cam", "our", "tgt"):
    hdr += [f"{n}_{k}" for k in ("x", "y", "z", "qw", "qx", "qy", "qz")]
cw.writerow(hdr)
blank = np.zeros((720, 720, 3), np.uint8)
i, t0, saved_prev = 0, time.time(), False
try:
    while not stop.is_set() and time.time() - t0 < a.duration:
        try:
            t, img, p = frames.get(timeout=0.5)
        except queue.Empty:
            continue
        if vw_c is None:
            hh, ww = img.shape[:2]
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            vw_c = cv2.VideoWriter(a.out + "_chase.mp4", fourcc, a.fps, (ww, hh))
            vw_o = cv2.VideoWriter(a.out + "_onboard.mp4", fourcc, a.fps, (720, 720))
        ob = onboard["img"]
        vw_c.write(img)
        vw_o.write(ob if ob is not None else blank)
        row = [i, f"{t:.3f}", f"{time.time() - onboard['t']:.2f}" if ob is not None else ""]
        for n in (CAM, OUR, TGT):
            row += [f"{v:.4f}" for v in p.get(n, (float('nan'),) * 7)]
        cw.writerow(row)
        if a.preview and not saved_prev and i > 45 and ob is not None:
            cv2.imwrite(a.preview, np.hstack([cv2.resize(img, (1280, 720)), ob])); saved_prev = True
        i += 1
        if i % 150 == 0:
            f.flush(); print(f"klatek {i}, t_sim={t:.1f}", flush=True)
finally:
    stop.set()
    if vw_c is not None:
        vw_c.release(); vw_o.release()
    f.close()
    print(f"zamkniete: {i} klatek", flush=True)
    rn.destroy_node()
    try:
        rclpy.shutdown()
    except Exception:
        pass
