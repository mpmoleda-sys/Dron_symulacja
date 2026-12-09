#!/usr/bin/env python3
"""Ruch drona-celu w Gazebo (set_pose) w CZASIE SYMULACJI + log pozycji obu dronow.

1. Ustawia cel w punkcie startowym i czeka.
2. Gdy nasz dron wisi nad celem (odleglosc pozioma < --trig_r) przez --hold s symulacji,
   cel rusza: prosta --straight m na +x, luk 180 st. o promieniu --radius w prawo, prosta z powrotem.
   Rozped i hamowanie sa lagodne, nos celu jest zwrocony w kierunku lotu.
3. Po dojsciu do konca trasy loguje jeszcze --tail s i konczy.

Log CSV (--log): t_sim, nasz x/y/z, cel x/y/z, odleglosc pozioma, faza.
Na stdout zdarzenia: ZAWIS_START, RUCH_START, RUCH_KONIEC (z czasem symulacji).
"""
import argparse, csv, math, signal, time
from gz.transport13 import Node
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.boolean_pb2 import Boolean

W = "aruco_plain"
OUR, TGT = "iris_with_gimbal", "drone_target"

ap = argparse.ArgumentParser()
ap.add_argument("--start", default="25,6,5")
ap.add_argument("--speed", type=float, default=0.5)      # m/s (czas symulacji)
ap.add_argument("--ramp", type=float, default=3.0)       # s rozpedu / hamowania
ap.add_argument("--hold", type=float, default=12.0)      # s zawisu nad celem przed ruszeniem
ap.add_argument("--trig_r", type=float, default=1.5)     # m, "nad celem" w poziomie
ap.add_argument("--straight", type=float, default=10.0)
ap.add_argument("--radius", type=float, default=5.0)
ap.add_argument("--tail", type=float, default=10.0)
ap.add_argument("--max_wait", type=float, default=400.0)  # s symulacji na zawis
ap.add_argument("--log", default="/root/logs/poses.csv")
ap.add_argument("--now", type=float, default=-1.0)   # >=0: rusz po tylu s symulacji, bez czekania na zawis naszego drona
a = ap.parse_args()
X0, Y0, Z0 = (float(v) for v in a.start.split(","))
L, R, V = a.straight, a.radius, a.speed
S_TOTAL = 2 * L + math.pi * R

node = Node()
st = {"t": None, "pos": {}}
def on_clock(m):
    st["t"] = m.sim.sec + m.sim.nsec * 1e-9
def on_pose(m):
    for p in m.pose:
        if p.name in (OUR, TGT):
            st["pos"][p.name] = (p.position.x, p.position.y, p.position.z)
node.subscribe(Clock, f"/world/{W}/clock", on_clock)
node.subscribe(Pose_V, f"/world/{W}/pose/info", on_pose)

def path(s):
    """Punkt (x, y) i kurs (rad) dla przebytej drogi s."""
    s = min(max(s, 0.0), S_TOTAL)
    if s <= L:
        return X0 + s, Y0, 0.0
    if s <= L + math.pi * R:
        th = (s - L) / R                      # kat przebyty na luku (skret w prawo)
        cx, cy = X0 + L, Y0 - R
        return cx + R * math.sin(th), cy + R * math.cos(th), -th
    d = s - L - math.pi * R
    return X0 + L - d, Y0 - 2 * R, -math.pi

def set_target(x, y, yaw):
    req = Pose(); req.name = TGT
    req.position.x, req.position.y, req.position.z = x, y, Z0
    req.orientation.z, req.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    node.request(f"/world/{W}/set_pose", req, Pose, Boolean, 300)   # odpowiedz nieistotna, sprawdzamy pose/info

stop = {"v": False}
signal.signal(signal.SIGINT, lambda *_: stop.update(v=True))
signal.signal(signal.SIGTERM, lambda *_: stop.update(v=True))

while st["t"] is None or OUR not in st["pos"]:
    time.sleep(0.1)
for _ in range(3):
    set_target(X0, Y0, 0.0); time.sleep(0.2)
time.sleep(0.5)
print(f"start: cel={tuple(round(v, 2) for v in st['pos'].get(TGT, ()))} t_sim={st['t']:.1f} "
      f"trasa={S_TOTAL:.1f} m przy {V} m/s", flush=True)

f = open(a.log, "w", newline="")
w = csv.writer(f)
w.writerow(["t_sim", "our_x", "our_y", "our_z", "tgt_x", "tgt_y", "tgt_z", "horiz_m", "faza"])
phase, t_over, t_move, t_end, s, v_cur, t_prev = "czeka", None, None, None, 0.0, 0.0, st["t"]
t_begin = st["t"]
try:
    while not stop["v"]:
        t = st["t"]; dt = max(0.0, t - t_prev); t_prev = t
        o = st["pos"].get(OUR); g = st["pos"].get(TGT)
        horiz = math.hypot(o[0] - g[0], o[1] - g[1]) if o and g else float("nan")
        if phase == "czeka" and a.now >= 0:
            if t - t_begin >= a.now:
                phase, t_move = "lot", t
                print(f"RUCH_START t_sim={t:.1f}", flush=True)
        elif phase == "czeka":
            if horiz < a.trig_r:
                if t_over is None:
                    t_over = t; print(f"ZAWIS_START t_sim={t:.1f}", flush=True)
                if t - t_over >= a.hold:
                    phase, t_move = "lot", t
                    print(f"RUCH_START t_sim={t:.1f}", flush=True)
            else:
                t_over = None
            if t - t_begin > a.max_wait:
                print("brak zawisu nad celem w max_wait - koniec", flush=True); break
        elif phase == "lot":
            rem = S_TOTAL - s
            v_target = V * min(1.0, (t - t_move) / a.ramp)
            v_target = min(v_target, max(0.05, math.sqrt(2 * (V / a.ramp) * rem)))
            v_cur = v_target
            s = min(S_TOTAL, s + v_cur * dt)
            x, y, yaw = path(s)
            set_target(x, y, yaw)
            if s >= S_TOTAL:
                phase, t_end = "koniec", t
                print(f"RUCH_KONIEC t_sim={t:.1f}", flush=True)
        elif phase == "koniec" and t - t_end >= a.tail:
            break
        if o and g:
            w.writerow([f"{t:.2f}", *(f"{v:.2f}" for v in o), *(f"{v:.2f}" for v in g), f"{horiz:.2f}", phase])
            f.flush()
        time.sleep(0.04)
finally:
    f.close()
    print("zamkniete", flush=True)
