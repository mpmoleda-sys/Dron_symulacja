"""Tworzy swiat drone_target.sdf z aruco_plain.sdf: namiot zastapiony nieruchomym dronem x500 w powietrzu."""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
x, z = float(sys.argv[3]), float(sys.argv[4])
w = open(src, encoding="utf-8").read()
tent = re.search(r"[ \t]*<include>\s*<name>tent_target</name>.*?</include>\n", w, re.S)
assert tent, "brak bloku tent_target"
new = (f"    <!-- Cel misji: nieruchomy dron x500 zawieszony w powietrzu (zamiast namiotu) -->\n"
       f"    <include>\n      <name>drone_target</name>\n      <pose>{x:g} 0 {z:g} 0 0 0</pose>\n"
       f"      <uri>model://x500_base</uri>\n      <static>true</static>\n    </include>\n")
w = w[:tent.start()] + new + w[tent.end():]
open(dst, "w", encoding="utf-8", newline="\n").write(w)
print("zapisano", dst, "| world name:", re.search(r'<world name="([^"]+)"', w).group(1))
