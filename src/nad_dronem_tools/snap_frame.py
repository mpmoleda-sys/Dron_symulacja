"""Zapisuje jedna klatke podgladu detekcji (/tent_detections/image) i surowa klatke kamery + ostatnia detekcje drona."""
import sys, rclpy, cv2
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
from drone_interfaces.msg import TentDetection

out = sys.argv[1] if len(sys.argv) > 1 else "/root/logs/snap"
class Snap(Node):
    def __init__(self):
        super().__init__("snap_frame")
        self.br, self.got, self.det = CvBridge(), {}, None
        be = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.create_subscription(Image, "/tent_detections/image", lambda m: self.save("det", m), 10)
        self.create_subscription(Image, "/rgb_camera/image", lambda m: self.save("raw", m), be)
        self.create_subscription(TentDetection, "/people_detections", self.on_det, 10)
    def save(self, k, m):
        if k not in self.got:
            img = self.br.imgmsg_to_cv2(m, "bgr8"); cv2.imwrite(f"{out}_{k}.jpg", img); self.got[k] = img.shape
    def on_det(self, m):
        self.det = (m.detected, [round(v, 1) for v in m.bounding_box], round(m.confidence, 2), m.track_id)

rclpy.init(); n = Snap()
for _ in range(100):
    rclpy.spin_once(n, timeout_sec=0.1)
    if len(n.got) == 2 and n.det: break
print("zapisane:", n.got, "| detekcja drona (detected, [x,y,w,h], conf, id):", n.det)
