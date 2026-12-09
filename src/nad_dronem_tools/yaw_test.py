#!/usr/bin/env python3
"""Test: pewnosc detekcji celu w zaleznosci od jego obrotu wzgledem naszego drona.
Kamera pionowo w dol (gimbal -90), cel 10 m pod naszym dronem, obroty co --step stopni.
Dla kazdego kata: odsetek klatek z detekcja i srednia/maks. pewnosc z /people_detections przez --dwell s.
"""
import argparse, math, time, threading
import rclpy
from rclpy.node import Node as RosNode
from std_msgs.msg import Float32
from drone_interfaces.msg import TentDetection
from gz.transport13 import Node
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.boolean_pb2 import Boolean

ap = argparse.ArgumentParser()
ap.add_argument("--step", type=float, default=15.0)
ap.add_argument("--dwell", type=float, default=3.0)
ap.add_argument("--gimbal", type=float, default=-90.0)
ap.add_argument("--fwd", type=float, default=0.0)   # przesuniecie celu do przodu [m] (0 = pod dronem)
a = ap.parse_args()
W = "aruco_plain"
gz = Node(); pos = {}
def on_pose(m):
    for p in m.pose:
        if p.name == "iris_with_gimbal":
            o = p.orientation
            pos["our"] = (p.position.x, p.position.y, math.atan2(2 * (o.w * o.z + o.x * o.y), 1 - 2 * (o.y ** 2 + o.z ** 2)))
gz.subscribe(Pose_V, f"/world/{W}/pose/info", on_pose)

rclpy.init(); rn = RosNode("yaw_test")
gp = rn.create_publisher(Float32, "knr_hardware/gimbal_pitch", 10)
dets = []
rn.create_subscription(TentDetection, "/people_detections", lambda m: dets.append((m.detected, m.confidence)), 10)
threading.Thread(target=rclpy.spin, args=(rn,), daemon=True).start()
while "our" not in pos: time.sleep(0.1)
for _ in range(5):
    gp.publish(Float32(data=a.gimbal)); time.sleep(0.2)
time.sleep(2.0)
x, y, yaw0 = pos["our"]
print(f"nasz dron: x={x:.1f} y={y:.1f} yaw={math.degrees(yaw0):.0f} st., gimbal {a.gimbal}")
rel = 0.0
while rel <= 90.0 + 1e-6:
    yaw = yaw0 + math.radians(rel)
    req = Pose(); req.name = "drone_target"
    req.position.x = x + a.fwd * math.cos(yaw0); req.position.y = y + a.fwd * math.sin(yaw0); req.position.z = 5.0
    req.orientation.z, req.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    gz.request(f"/world/{W}/set_pose", req, Pose, Boolean, 300)
    time.sleep(1.0); dets.clear(); time.sleep(a.dwell)
    d = list(dets); hits = [c for ok, c in d if ok]
    print(f"obrot celu {rel:5.1f} st.: detekcja w {len(hits)}/{len(d)} klatek, "
          f"pewnosc sr. {sum(hits) / len(hits) if hits else 0:.2f} maks. {max(hits) if hits else 0:.2f}", flush=True)
    rel += a.step
rclpy.shutdown()
