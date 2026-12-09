import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding="utf-8", newline="").read()
items = [  # (model, x, y, yaw): budynek i stojace drzewa za trasa celu (nic miedzy kamera a celem)
    ("Fire station (collapsed)", 20, 22, 0.0),
    ("tree_4", 30, 14, 0.5), ("tree_4", 41, 16, 2.0), ("tree_4", 50, 22, 1.2),
    ("tree_2", 36, 12, 0.9), ("tree_2", 46, 12, 2.4), ("tree_2", 26, 32, 1.7),
    ("Pine Tree", 12, 13, 0.0), ("Oak tree", 56, 15, 1.3),
]
inc = "    <!-- Tlo z drzew i budynku za trasa celu (wariant 2: dron z dolu na tle drzew/budynkow) -->\n"
for k, (m, x, y, yaw) in enumerate(items):
    inc += (f"    <include>\n      <uri>model://{m}</uri>\n      <name>tlo_{k}</name>\n"
            f"      <pose>{x} {y} 0 {1.5708 if m.startswith('tree_') else 0} 0 {yaw}</pose>\n      <static>true</static>\n    </include>\n")
anchor = "    <!-- Kamera obserwatora"
assert t.count(anchor) == 1
t = t.replace(anchor, inc + anchor)
open(dst, "w", encoding="utf-8", newline="").write(t)
print("ok", len(items), "obiektow,", "CRLF" if "\r\n" in t else "LF")
