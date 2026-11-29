"""Convert a kicad-cli position CSV into JLCPCB's CPL column format."""

import csv
import sys

src, dst = sys.argv[1], sys.argv[2]
with open(src) as f, open(dst, "w", newline="") as g:
    w = csv.writer(g)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for row in csv.DictReader(f):
        side = "Top" if row["Side"].lower().startswith("top") else "Bottom"
        w.writerow([row["Ref"], f'{float(row["PosX"]):.3f}mm', f'{float(row["PosY"]):.3f}mm',
                    side, f'{float(row["Rot"]):.0f}'])
