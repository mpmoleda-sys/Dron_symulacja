#!/usr/bin/env python3
"""Porownanie: ten sam przelot celu widziany z dolu (kamera na ziemi, YOLO offline) i z gory (kamera naszego
drona z poscigu run3, ramki z detektora na zywo). Wynik: film 2000x784 + statystyki.

Uzycie: ground_compose.py GROUND_PREFIX TOPDOWN_PREFIX OUT.mp4 [--title "..."] [--speed 2] [--check OUT.jpg]
YOLO jak w misji: imgsz 1600, conf 0.10, tylko klasa 1 (drone). Wyniki YOLO cache'owane w <GROUND_PREFIX>_yolo.csv.
"""
import argparse, csv, math, os, re, subprocess
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("gp"); ap.add_argument("tp"); ap.add_argument("out")
ap.add_argument("--title", default="Z dołu: kamera na ziemi ok. 10 m od celu (tło: niebo)")
ap.add_argument("--speed", type=float, default=2.0)
ap.add_argument("--conf", type=float, default=0.10)
ap.add_argument("--model", default="/root/ros_ws/src/drone_detector/models/drone_bird_yolo26n.pt")
ap.add_argument("--check", default="")
a = ap.parse_args()

def ev(path, name):
    m = re.search(name + r" t_sim=([\d.]+)", open(path).read()); return float(m.group(1))
g_move, g_stop = ev(a.gp + "_mv.log", "RUCH_START"), ev(a.gp + "_mv.log", "RUCH_KONIEC")
t_move = ev(a.tp + "_mv.log", "RUCH_START")
grows = list(csv.DictReader(open(a.gp + "_ground.csv"))); gts = np.array([float(r["t_sim"]) for r in grows])
trows = list(csv.DictReader(open(a.tp + "_frames.csv"))); tts = np.array([float(r["t_sim"]) for r in trows])

# ── 1. YOLO na klatkach z ziemi (cache) ──
ycache = a.gp + "_yolo.csv"
if not os.path.exists(ycache):
    from ultralytics import YOLO
    import torch
    model = YOLO(a.model, task="detect"); dev = 0 if torch.cuda.is_available() else "cpu"
    print("YOLO na", dev, flush=True)
    cap = cv2.VideoCapture(a.gp + "_ground.mp4"); out = []
    while True:
        ok, im = cap.read()
        if not ok: break
        r = model.predict(im, imgsz=1600, conf=a.conf, classes=[1], verbose=False, device=dev)[0]
        if len(r.boxes):
            k = int(r.boxes.conf.argmax()); x1, y1, x2, y2 = r.boxes.xyxy[k].tolist()
            out.append([len(out), f"{float(r.boxes.conf[k]):.3f}", int(x1), int(y1), int(x2), int(y2)])
        else:
            out.append([len(out), "", "", "", "", ""])
        if len(out) % 300 == 0: print("YOLO klatek", len(out), flush=True)
    with open(ycache, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["i", "conf", "x1", "y1", "x2", "y2"]); w.writerows(out)
yolo = list(csv.DictReader(open(ycache)))

# ── 2. ramka detektora w nagraniu z gory (po kolorze) ──
def orange_box(im):
    m = ((im[:, :, 0] < 90) & (im[:, :, 1] > 110) & (im[:, :, 1] < 215) & (im[:, :, 2] > 200)).astype(np.uint8)
    if m.sum() < 25: return None
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); bx, by, bw, bh = st[k, :4]
    return (bx, by, bw, bh) if 6 <= bw <= 200 and 6 <= bh <= 200 else None

# ── 3. co jest za dronem: rzut pozycji celu na obraz (kamera hfov 1.2 rad, 1280x720) i pierscien pikseli wokol ──
HAS_Q = "cam_qw" in grows[0]
FOC_G = 640 / math.tan(0.6)
def rot(qw, qx, qy, qz):
    return np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                     [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                     [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
def proj(r):
    C = np.array([float(r[f"cam_{k}"]) for k in "xyz"]); R = rot(*(float(r[f"cam_{k}"]) for k in ("qw", "qx", "qy", "qz")))
    d = R.T @ (np.array([float(r[f"tgt_{k}"]) for k in "xyz"]) - C)
    return (640 - FOC_G * d[1] / d[0], 360 - FOC_G * d[2] / d[0]) if d[0] > 0.5 else None
YY, XX = np.mgrid[0:720, 0:1280]
def bg_class(im, r):
    if not HAS_Q: return None
    p = proj(r)
    if p is None: return None
    rr = np.hypot(XX - p[0], YY - p[1]); ring = (rr >= 26) & (rr <= 44)
    px = im[ring].astype(int)
    if len(px) < 50: return None
    sky = ((px.min(1) >= 195) & (px.max(1) <= 240) & (px.max(1) - px.min(1) <= 14)).mean()
    return "niebo" if sky > 0.85 else ("drzewa / budynek" if sky < 0.5 else "częściowo niebo")

def hit(i, margin=15):
    """Czy ramka YOLO obejmuje drona. Z orientacja kamery: rzut pozycji celu z Gazebo musi lezec w ramce (+margines).
    Bez niej (nagranie ground1): kamera celuje w drona, wiec srodek ramki musi byc blisko srodka kadru."""
    y = yolo[i]
    x1, y1, x2, y2 = (int(y[k]) for k in ("x1", "y1", "x2", "y2"))
    if HAS_Q:
        p = proj(grows[i])
        return p is not None and x1 - margin <= p[0] <= x2 + margin and y1 - margin <= p[1] <= y2 + margin
    return math.hypot((x1 + x2) / 2 - 640, (y1 + y2) / 2 - 360) < 150

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"; FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f_big, f_mid, f_small = ImageFont.truetype(FONTB, 26), ImageFont.truetype(FONT, 21), ImageFont.truetype(FONTB, 20)
W_C, S_O, BAR = 1280, 720, 64
OR = (255, 165, 0)
pl = lambda v, n=0: f"{v:.{n}f}".replace(".", ",")

i0 = int(np.argmin(abs(gts - (g_move - 2)))); i1 = int(np.argmin(abs(gts - (g_stop + 3))))
cg = cv2.VideoCapture(a.gp + "_ground.mp4"); ct = cv2.VideoCapture(a.tp + "_onboard.mp4")
cnt = {"g": [0, 0], "t": [0, 0]}
def render(i, gim, tim, accumulate=True):
    y = yolo[i]; t_rel = gts[i] - g_move
    gbox = (float(y["conf"]), int(y["x1"]), int(y["y1"]), int(y["x2"]), int(y["y2"])) if y["conf"] else None
    good = gbox is not None and hit(i)
    tbox = orange_box(tim)
    if accumulate and t_rel >= 0:
        cnt["g"][0] += good; cnt["g"][1] += 1; cnt["t"][0] += tbox is not None; cnt["t"][1] += 1
    canvas = np.zeros((BAR + 720, W_C + S_O, 3), np.uint8); canvas[:] = (32, 32, 32)
    canvas[BAR:, :W_C] = gim; canvas[BAR:, W_C:] = tim
    img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(img, "RGBA")
    rg = 100 * cnt["g"][0] / max(1, cnt["g"][1]); rt = 100 * cnt["t"][0] / max(1, cnt["t"][1])
    d.text((16, 16), "Ten sam przelot celu: z dołu i z góry", font=f_big, fill=(255, 255, 255))
    s = f"klatki z wykryciem drona:  z dołu {pl(rg)}%   z góry {pl(rt)}%     (film {pl(a.speed)}× szybciej)"
    d.text((W_C + S_O - 16 - d.textlength(s, font=f_mid), 20), s, font=f_mid, fill=(210, 210, 210))
    for x, txt in ((10, a.title), (W_C + 10, "Z góry: nasz dron 10 m nad celem (film 2)")):
        tw = d.textlength(txt, font=f_small)
        d.rectangle((x - 6, BAR + 8, x + tw + 6, BAR + 36), fill=(0, 0, 0, 150)); d.text((x, BAR + 10), txt, font=f_small, fill=(255, 255, 255))
    bg = bg_class(gim, grows[i])
    if bg:
        txt = f"za dronem: {bg}"; tw = d.textlength(txt, font=f_small)
        d.rectangle((4, BAR + 42, 16 + tw, BAR + 70), fill=(0, 0, 0, 150)); d.text((10, BAR + 44), txt, font=f_small, fill=(255, 255, 255))
    if gbox:
        c, x1, y1, x2, y2 = gbox; y1 += BAR; y2 += BAR
        col = OR if good else (255, 60, 60)
        d.rectangle((x1 - 2, y1 - 2, x2 + 2, y2 + 2), outline=col + (255,), width=3)
        lab = f"dron {pl(c, 2)}" if good else f"pomyłka (to nie dron) {pl(c, 2)}"; tw = d.textlength(lab, font=f_small)
        d.rectangle((x1 - 2, y1 - 32, x1 + tw + 8, y1 - 4), fill=(0, 0, 0, 160)); d.text((x1 + 3, y1 - 30), lab, font=f_small, fill=col + (255,))
    if HAS_Q and not good:   # dron niewykryty: pokaz, gdzie naprawde jest (rzut pozycji z Gazebo)
        p = proj(grows[i])
        if p is not None and 0 <= p[0] < W_C and 0 <= p[1] < 720:
            u, v = p[0], p[1] + BAR; rr = 30
            d.ellipse((u - rr, v - rr, u + rr, v + rr), outline=(255, 255, 255, 230), width=2)
            lab = "dron – niewykryty"; tw = d.textlength(lab, font=f_small)
            d.rectangle((u - tw / 2 - 4, v + rr + 4, u + tw / 2 + 4, v + rr + 32), fill=(0, 0, 0, 150))
            d.text((u - tw / 2, v + rr + 6), lab, font=f_small, fill=(255, 255, 255, 255))
    if tbox:
        bx, by, bw, bh = tbox; bx += W_C; by += BAR
        d.rectangle((bx - 3, by - 3, bx + bw + 3, by + bh + 3), outline=OR + (255,), width=3)
        tw = d.textlength("dron", font=f_small)
        d.rectangle((bx - 3, by - 34, bx + tw + 7, by - 6), fill=(0, 0, 0, 160)); d.text((bx + 2, by - 32), "dron", font=f_small, fill=OR + (255,))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

def top_frame(t_rel):
    j = int(np.argmin(abs(tts - (t_move + t_rel)))); ct.set(cv2.CAP_PROP_POS_FRAMES, j); _, im = ct.read(); return im

if a.check:
    tiles = []
    for frac in (0.15, 0.5, 0.85):
        i = int(i0 + frac * (i1 - i0)); cg.set(cv2.CAP_PROP_POS_FRAMES, i); _, gim = cg.read()
        tiles.append(render(i, gim, top_frame(gts[i] - g_move), accumulate=False))
    cv2.imwrite(a.check, np.vstack(tiles)); print("kontrola:", a.check)
else:
    fps = (len(gts) - 1) / (gts[-1] - gts[0]) * a.speed
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W_C + S_O}x{BAR + 720}",
                           "-r", f"{fps:.3f}", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "24",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    cg.set(cv2.CAP_PROP_POS_FRAMES, i0); last_j = -1; tim = None
    for i in range(i0, i1 + 1):
        ok, gim = cg.read()
        if not ok: break
        j = int(np.argmin(abs(tts - (t_move + gts[i] - g_move))))
        if j != last_j:
            if j != last_j + 1: ct.set(cv2.CAP_PROP_POS_FRAMES, j)
            _, tim = ct.read(); last_j = j
        ff.stdin.write(render(i, gim, tim).tobytes())
    ff.stdin.close(); ff.wait()
    print(f"zapisano {a.out}: {(i1 - i0 + 1) / fps:.1f} s filmu")
# statystyki calego przelotu (od RUCH_START do RUCH_KONIEC)
sel = [k for k in range(len(yolo)) if g_move <= gts[k] <= g_stop]
anyb = [k for k in sel if yolo[k]["conf"]]; good = [k for k in anyb if hit(k)]
confs = [float(yolo[k]["conf"]) for k in good]
print(f"Z DOLU ({a.title}): dron wykryty poprawnie w {len(good)}/{len(sel)} klatek = {100 * len(good) / len(sel):.0f}%, "
      f"pewnosc sr. {np.mean(confs) if confs else 0:.2f}, mediana {np.median(confs) if confs else 0:.2f}; "
      f"ramki nie na dronie (pomylki): {len(anyb) - len(good)} klatek")
if not HAS_Q:
    dc = [math.hypot((int(yolo[k]['x1']) + int(yolo[k]['x2'])) / 2 - 640, (int(yolo[k]['y1']) + int(yolo[k]['y2'])) / 2 - 360) for k in anyb]
    print(f"  (bez orientacji kamery: odleglosc srodka ramki od srodka kadru: mediana {np.median(dc):.0f} px, maks. {max(dc):.0f} px)")
if not a.check:
    print(f"Z GORY (to samo okno przelotu, run3): ramka w {cnt['t'][0]}/{cnt['t'][1]} klatek = {100 * cnt['t'][0] / max(1, cnt['t'][1]):.0f}%")
if HAS_Q:
    cap = cv2.VideoCapture(a.gp + "_ground.mp4"); cap.set(cv2.CAP_PROP_POS_FRAMES, sel[0]); by_bg = {}
    for k in sel:
        ok, im = cap.read()
        if not ok: break
        b = bg_class(im, grows[k]) or "brak rzutu"; e = by_bg.setdefault(b, [0, 0, [], 0])
        e[1] += 1
        if yolo[k]["conf"]:
            if hit(k): e[0] += 1; e[2].append(float(yolo[k]["conf"]))
            else: e[3] += 1
    for b, (h, n, cs, fp) in sorted(by_bg.items(), key=lambda kv: -kv[1][1]):
        print(f"  tlo za dronem '{b}': {n} klatek, dron wykryty w {h} = {100 * h / n:.0f}%, "
              f"pewnosc sr. {np.mean(cs) if cs else 0:.2f}, pomylki w {fp} klatkach")
