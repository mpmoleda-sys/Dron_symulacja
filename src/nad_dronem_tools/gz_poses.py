"""Wypisuje pozycje modeli iris_with_gimbal i drone_target z gz topic /world/<swiat>/pose/info (jedna wiadomosc)."""
import re, subprocess, sys
world = sys.argv[1] if len(sys.argv) > 1 else "aruco_plain"
txt = subprocess.run(["gz", "topic", "-e", "-n", "1", "-t", f"/world/{world}/pose/info"],
                     capture_output=True, text=True, timeout=20).stdout
for blk in re.findall(r"pose \{(.*?)\n\}", txt, re.S):
    name = re.search(r'name: "([^"]+)"', blk)
    if name and name.group(1) in ("iris_with_gimbal", "drone_target"):
        p = re.search(r"position \{([^}]*)\}", blk)
        body = p.group(1) if p else ""
        pos = {k: float(m.group(1)) if (m := re.search(rf"\b{k}: ([-\d.e]+)", body)) else 0.0 for k in "xyz"}
        print(f"{name.group(1):18s} x={pos['x']:7.2f} y={pos['y']:7.2f} z={pos['z']:6.2f}")
