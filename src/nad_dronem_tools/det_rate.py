#!/usr/bin/env python3
"""Odsetek klatek z detekcja drona w zawisie i poscigu, z logu detektora (linie FPS co ~2 s).
Uzycie: det_rate.py DET.log FC.log CZAS_ZAWISU_I_POSCIGU_S
"""
import re, sys
det, fc, dur = open(sys.argv[1]).read().splitlines(), open(sys.argv[2]).read(), float(sys.argv[3])
t_h = float(re.search(r"\[(\d+\.\d+)\] \[suas_flight_controller\]: NAD NAMIOTEM", fc).group(1))
hits = tot = 0; fps = []; windows = []
for l in det:
    m = re.search(r"\[(\d+\.\d+)\].*FPS: ([\d.]+).*czlowiek: (\d+)/(\d+)", l)
    if m and t_h <= float(m.group(1)) <= t_h + dur:
        h, n = int(m.group(3)), int(m.group(4)); hits += h; tot += n; fps.append(float(m.group(2)))
        windows.append(h / n if n else 0)
print(f"okno {dur:.0f} s od HOVER: detekcja w {hits}/{tot} klatek = {100 * hits / tot:.0f}%, "
      f"detektor {sum(fps) / len(fps):.1f} kl./s")
print(f"w oknach 2-sekundowych: najgorsze {100 * min(windows):.0f}%, najlepsze {100 * max(windows):.0f}%, "
      f"okien bez zadnej detekcji: {sum(1 for w in windows if w == 0)}/{len(windows)}")
