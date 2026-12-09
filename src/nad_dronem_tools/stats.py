#!/usr/bin/env python3
"""Statystyki przebiegu z logu pozycji (poses.csv) i logu kontrolera (fc.log).
Uzycie: stats.py POSES.csv FC.log
"""
import csv, re, sys
rows = list(csv.DictReader(open(sys.argv[1])))
fc = open(sys.argv[2]).read().splitlines()
def seg(phase):
    return [r for r in rows if r["faza"] == phase]
lot = seg("lot")
hover = [r for r in seg("czeka") if float(r["horiz_m"]) < 1.5]
for name, rs in (("zawis przed ruszeniem celu", hover), ("poscig (cel w ruchu)", lot), ("po zatrzymaniu celu", seg("koniec"))):
    if not rs:
        print(name, ": brak danych"); continue
    h = [float(r["horiz_m"]) for r in rs]
    dz = [float(r["our_z"]) - float(r["tgt_z"]) for r in rs]
    print(f"{name}: {float(rs[0]['t_sim']):.1f}-{float(rs[-1]['t_sim']):.1f} s, odleglosc pozioma "
          f"sr. {sum(h) / len(h):.2f} m, maks. {max(h):.2f} m, koniec {h[-1]:.2f} m; nad celem {min(dz):.1f}-{max(dz):.1f} m")
if lot:
    d = ((float(lot[-1]["tgt_x"]) - float(lot[0]["tgt_x"])) ** 2 + (float(lot[-1]["tgt_y"]) - float(lot[0]["tgt_y"])) ** 2) ** 0.5
    print(f"cel przesunal sie o {d:.1f} m w linii prostej (trasa: prosta, zawrot, prosta)")
ev = [l for l in fc if re.search(r"POTWIERDZONY|NAD NAMIOTEM|ZGUBIONY|START MISJI|Traceback", l)]
print("zdarzenia kontrolera:")
for l in ev:
    print("  ", re.sub(r"^.*?\]: ", "", l)[:110])
