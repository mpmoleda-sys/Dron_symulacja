#!/usr/bin/env python3
"""Krotka wersja filmu v1 (kamera drona, cel nieruchomy): wyciecie podlotu i poczatku zawisu, przyspieszenie,
polskie podpisy faz, podpis ramki "dron" zamiast starego "czlowiek" (nagranie sprzed parametru class_names).

Uzycie: compose_v1.py WEJSCIE.mp4 WYJSCIE.mp4 [--speed 2] [--pre 4] [--dur 30] [--approach 7.5] [--check OUT.jpg]
--dur = ile sekund nagrania wziac (30 s przy 2x daje 15 s filmu); --approach = czas APPROACH->HOVER z logu (7,5 s).
"""
import argparse, subprocess
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--speed", type=float, default=2.0)
ap.add_argument("--pre", type=float, default=4.0)
ap.add_argument("--dur", type=float, default=30.0)
ap.add_argument("--approach", type=float, default=7.5)
ap.add_argument("--check", default="")
ap.add_argument("--relabel", action="store_true")   # zamien stary podpis "czlowiek" na "dron" (domyslnie: oryginal)
a = ap.parse_args()

# ── 1. poczatek podlotu = pierwszy wyrazny ruch obrazu (gimbal + lot), po 15 s nagrania ──
c = cv2.VideoCapture(a.src); fps = c.get(cv2.CAP_PROP_FPS); diffs = []; prev = None
while True:
    ok, im = c.read()
    if not ok: break
    g = cv2.cvtColor(cv2.resize(im, (240, 240)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    diffs.append(0.0 if prev is None else float(np.abs(g - prev).mean())); prev = g
i_app = next(i for i in range(int(15 * fps), len(diffs) - 3) if diffs[i] > 3.0 and min(diffs[i + 1:i + 4]) > 2.0)
i_hov = i_app + int(round(a.approach * fps))
i0 = max(0, i_app - int(a.pre * fps)); i1 = min(len(diffs), i0 + int(a.dur * fps))
print(f"fps {fps:.1f}; podlot od {i_app / fps:.1f} s, zawis od {i_hov / fps:.1f} s; wycinek {i0 / fps:.1f}-{i1 / fps:.1f} s")

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f_big, f_mid, f_small = ImageFont.truetype(FONTB, 28), ImageFont.truetype(FONT, 19), ImageFont.truetype(FONTB, 20)
S, BAR = 960, 92

def relabel(im):
    """Usuwa stary napis nad ramka (inpaint) i zwraca prostokat ramki (x, y, w, h) albo None."""
    m = ((im[:, :, 0] < 90) & (im[:, :, 1] > 110) & (im[:, :, 1] < 215) & (im[:, :, 2] > 200)).astype(np.uint8)
    if m.sum() < 20: return im, None
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_HEIGHT]))          # ramka = najwyzszy element, napis jest niski
    bx, by, bw, bh = st[k, :4]
    if bh < 12: return im, None
    text = ((lab > 0) & (lab != k)).astype(np.uint8) * 255
    # caly pasek starego napisu ("czlowiek 0.93 #9", Hershey 0.5, linia bazowa 5 px nad ramka)
    text[max(0, by - 20):max(0, by - 1), max(0, bx - 3):min(S, bx + 190)] = 255
    text[by:by + bh + 1, bx:bx + bw + 1] = 0
    text = cv2.dilate(text, np.ones((3, 3), np.uint8), iterations=1)
    return cv2.inpaint(im, text, 5, cv2.INPAINT_TELEA), (bx, by, bw, bh)

def frame(i, im):
    im, box = relabel(im) if a.relabel else (im, None)
    canvas = np.zeros((S + BAR, S, 3), np.uint8); canvas[:] = (32, 32, 32); canvas[BAR:] = im
    img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(img, "RGBA")
    if i < i_app:
        ph, info = "1/3  Start misji: kamera drona szuka celu", ""
    elif i < i_hov:
        ph, info = "2/3  Cel wykryty: podlot nad drona-cel", ""
    else:
        ph, info = "3/3  Zawis nad celem", "wg Gazebo: 0,3 m od celu w poziomie, 10,2 m nad nim"
    d.text((14, 10), ph, font=f_big, fill=(255, 255, 255))
    line2 = f"cel stoi w miejscu   (film {a.speed:.0f}× szybciej)" + (f"   ·   {info}" if info else "")
    d.text((14, 56), line2, font=f_mid, fill=(210, 210, 210))
    txt = "Kamera naszego drona + YOLO" + (" (klasa: dron)" if a.relabel else "")
    tw = d.textlength(txt, font=f_small)
    d.rectangle((4, BAR + 8, 16 + tw, BAR + 36), fill=(0, 0, 0, 150)); d.text((10, BAR + 10), txt, font=f_small, fill=(255, 255, 255))
    if box:
        bx, by, bw, bh = box; by += BAR
        d.rectangle((bx - 3, by - 3, bx + bw + 3, by + bh + 3), outline=(255, 165, 0, 255), width=3)
        lw = d.textlength("dron", font=f_small)
        d.rectangle((bx - 3, by - 34, bx + lw + 7, by - 6), fill=(0, 0, 0, 160))
        d.text((bx + 2, by - 32), "dron", font=f_small, fill=(255, 165, 0, 255))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

c = cv2.VideoCapture(a.src)
if a.check:
    tiles = []
    for t in (i_app - 2 * fps, i_app + 3 * fps, i_hov + 5 * fps):
        c.set(cv2.CAP_PROP_POS_FRAMES, int(t)); _, im = c.read(); tiles.append(cv2.resize(frame(int(t), im), (480, 526)))
    cv2.imwrite(a.check, np.hstack(tiles)); print("kontrola:", a.check); raise SystemExit
c.set(cv2.CAP_PROP_POS_FRAMES, i0)
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{S}x{S + BAR}",
                       "-r", f"{fps * a.speed:.3f}", "-i", "-", "-vf", "fps=24", "-c:v", "libx264", "-preset", "medium",
                       "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
n = 0
for i in range(i0, i1):
    ok, im = c.read()
    if not ok: break
    ff.stdin.write(frame(i, im).tobytes()); n += 1
ff.stdin.close(); ff.wait()
print(f"zapisano {a.out}: {n} klatek zrodla -> {n / (fps * a.speed):.1f} s filmu")
