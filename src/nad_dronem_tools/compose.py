#!/usr/bin/env python3
"""Montaz filmu z nagran chase_rec.py: widok z boku | kamera drona, polskie podpisy faz,
oznaczenia dronow (rzut pozycji z Gazebo na obraz kamery obserwatora), przyspieszenie.

Uzycie: compose.py PREFIX OUT.mp4 [--speed 2] [--pre 4] [--post 6] [--check OUT.jpg T1 T2 ...]
PREFIX = /root/logs/chase/run3  (pliki _chase.mp4, _onboard.mp4, _frames.csv, _poses.csv, _mv.log)
"""
import argparse, csv, math, re, subprocess
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("prefix"); ap.add_argument("out")
ap.add_argument("--speed", type=float, default=2.0)
ap.add_argument("--pre", type=float, default=4.0)
ap.add_argument("--post", type=float, default=6.0)
ap.add_argument("--hfov", type=float, default=1.2)
ap.add_argument("--check", nargs="*", default=None)   # OUT.jpg T1 T2 ... -> tylko klatki kontrolne
a = ap.parse_args()
P = a.prefix

# ── czasy faz ──
mv = open(P + "_mv.log").read()
def ev(name):
    m = re.search(name + r" t_sim=([\d.]+)", mv); return float(m.group(1)) if m else None
t_hover, t_move, t_stop = ev("ZAWIS_START"), ev("RUCH_START"), ev("RUCH_KONIEC")
poses = list(csv.DictReader(open(P + "_poses.csv")))
x0 = float(poses[0]["our_x"]); y0 = float(poses[0]["our_y"])
t_app = next(float(r["t_sim"]) for r in poses
             if math.hypot(float(r["our_x"]) - x0, float(r["our_y"]) - y0) > 0.3)
t_start, t_end = t_app - a.pre, t_stop + a.post
PHASES = [(t_app, "1/5  Szukanie: kamera drona wypatruje celu"),
          (t_hover, "2/5  Cel wykryty: podlot nad drona-cel"),
          (t_move, "3/5  Zawis nad celem"),
          (t_stop, "4/5  Cel odlatuje: nasz dron leci nad nim"),
          (1e9, "5/5  Cel się zatrzymał: zawis nad celem")]
def phase(t):
    for lim, txt in PHASES:
        if t < lim: return txt

rows = list(csv.DictReader(open(P + "_frames.csv")))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f_big, f_mid, f_small = ImageFont.truetype(FONTB, 30), ImageFont.truetype(FONT, 22), ImageFont.truetype(FONTB, 20)
W_C, H_C, S_O, BAR = 1280, 720, 720, 64
W, H = W_C + S_O, H_C + BAR
FOC = (W_C / 2) / math.tan(a.hfov / 2)
COL_OUR, COL_TGT = (90, 220, 255), (255, 165, 0)     # RGB

def rot(qw, qx, qy, qz):
    return np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                     [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                     [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
def project(r, who, dz=0.0):
    C = np.array([float(r[f"cam_{k}"]) for k in "xyz"])
    R = rot(*(float(r[f"cam_{k}"]) for k in ("qw", "qx", "qy", "qz")))
    Pw = np.array([float(r[f"{who}_{k}"]) for k in "xyz"]) + [0, 0, dz]
    d = R.T @ (Pw - C)
    if d[0] <= 0.5: return None
    return (W_C / 2 - FOC * d[1] / d[0], H_C / 2 - FOC * d[2] / d[0])
def pl(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")

def frame(i, cc, co):
    r = rows[i]; t = float(r["t_sim"])
    ok1, ch = cc.read(); ok2, ob = co.read()
    if not (ok1 and ok2): return None
    canvas = np.zeros((H, W, 3), np.uint8); canvas[:] = (32, 32, 32)
    canvas[BAR:, :W_C] = ch; canvas[BAR:, W_C:] = ob
    # ramka detektora (pomaranczowa, BGR 0,165,255) jest cienka, a jej napis za drobny po skalowaniu,
    # wiec szukamy jej po kolorze i dopisujemy czytelny podpis klasy
    box = None
    m = (ob[:, :, 0] < 90) & (ob[:, :, 1] > 110) & (ob[:, :, 1] < 215) & (ob[:, :, 2] > 200)
    if m.sum() > 25:
        n_, lab_, st_, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        k = 1 + int(np.argmax(st_[1:, cv2.CC_STAT_AREA]))
        bx, by, bw, bh = st_[k, :4]
        if 6 <= bw <= 200 and 6 <= bh <= 200:
            box = (W_C + bx, BAR + by, bw, bh)
    img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(img, "RGBA")
    if box:
        bx, by, bw, bh = box
        d.rectangle((bx - 3, by - 3, bx + bw + 3, by + bh + 3), outline=(255, 165, 0, 255), width=3)
        tw = d.textlength("dron", font=f_small)
        d.rectangle((bx - 3, by - 34, bx + tw + 7, by - 6), fill=(0, 0, 0, 160))
        d.text((bx + 2, by - 32), "dron", font=f_small, fill=(255, 165, 0, 255))
    # pasek: faza + liczby z Gazebo
    d.text((16, 14), phase(t), font=f_big, fill=(255, 255, 255))
    ox, oy, oz = (float(r[f"our_{k}"]) for k in "xyz"); tx, ty, tz = (float(r[f"tgt_{k}"]) for k in "xyz")
    info = (f"odległość w poziomie: {pl(math.hypot(ox - tx, oy - ty))} m   nad celem: {pl(oz - tz)} m   "
            f"czas: {int(t - t_start)} s   (film {pl(a.speed, 0)}× szybciej)")
    d.text((W - 16 - d.textlength(info, font=f_mid), 22), info, font=f_mid, fill=(210, 210, 210))
    # tytuly paneli
    for x, txt in ((10, "Widok z boku (kamera obserwatora)"), (W_C + 10, "Kamera naszego drona + YOLO (klasa: dron)")):
        tw = d.textlength(txt, font=f_small)
        d.rectangle((x - 6, BAR + 8, x + tw + 6, BAR + 36), fill=(0, 0, 0, 150))
        d.text((x, BAR + 10), txt, font=f_small, fill=(255, 255, 255))
    # oznaczenia dronow na widoku z boku
    for who, lab, col in (("our", "nasz dron", COL_OUR), ("tgt", "cel", COL_TGT)):
        p = project(r, who)
        if p is None: continue
        u, v = p[0], p[1] + BAR
        if not (0 <= u < W_C and BAR <= v < H): continue
        rr = 26
        d.ellipse((u - rr, v - rr, u + rr, v + rr), outline=col + (255,), width=3)
        tw = d.textlength(lab, font=f_small)
        lx, ly = u - tw / 2, v - rr - 28
        d.rectangle((lx - 4, ly - 2, lx + tw + 4, ly + 24), fill=(0, 0, 0, 140))
        d.text((lx, ly), lab, font=f_small, fill=col + (255,))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

ts = np.array([float(r["t_sim"]) for r in rows])
cc, co = cv2.VideoCapture(P + "_chase.mp4"), cv2.VideoCapture(P + "_onboard.mp4")
if a.check:
    tiles = []
    for t in (float(x) for x in a.check[1:]):
        i = int(np.argmin(abs(ts - t)))
        cc.set(cv2.CAP_PROP_POS_FRAMES, i); co.set(cv2.CAP_PROP_POS_FRAMES, i)
        tiles.append(frame(i, cc, co))
    cv2.imwrite(a.check[0], np.vstack(tiles)); print("klatki kontrolne:", a.check[0]); raise SystemExit
i0, i1 = int(np.argmin(abs(ts - t_start))), int(np.argmin(abs(ts - t_end)))
src_fps = (len(ts) - 1) / (ts[-1] - ts[0])
fps = src_fps * a.speed
cc.set(cv2.CAP_PROP_POS_FRAMES, i0); co.set(cv2.CAP_PROP_POS_FRAMES, i0)
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                       "-r", f"{fps:.3f}", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "24",
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
n = 0
for i in range(i0, i1 + 1):
    fr = frame(i, cc, co)
    if fr is None: break
    ff.stdin.write(fr.tobytes()); n += 1
ff.stdin.close(); ff.wait()
print(f"fazy [s sym.]: podlot {t_app:.1f}, zawis {t_hover:.1f}, ruch {t_move:.1f}, stop {t_stop:.1f}")
print(f"zapisano {a.out}: {n} klatek, {fps:.1f} kl./s, {n / fps:.1f} s filmu (z {t_end - t_start:.0f} s symulacji)")
