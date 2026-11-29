"""Summarise a kicad-cli ERC/DRC JSON report and fail on real problems.

usage: check_reports.py erc|drc report.json [--allow-unrouted]
"""

import argparse
import collections
import json
import sys

ap = argparse.ArgumentParser()
ap.add_argument("kind", choices=["erc", "drc"])
ap.add_argument("report")
ap.add_argument("--allow-unrouted", action="store_true")
a = ap.parse_args()

r = json.load(open(a.report))
viol = []
if a.kind == "erc":
    for sheet in r.get("sheets", []):
        viol += sheet.get("violations", [])
else:
    viol = list(r.get("violations", []))
    viol += [dict(v, type="schematic_parity:" + v.get("type", "")) for v in r.get("schematic_parity", [])]
    unrouted = r.get("unconnected_items", [])

counts = collections.Counter((v["severity"], v["type"]) for v in viol)
for (sev, typ), n in sorted(counts.items()):
    print(f"  {sev:8s} {typ:40s} x{n}")

errors = [v for v in viol if v["severity"] == "error" or v["type"].startswith("schematic_parity")]
for v in errors[:30]:
    items = "; ".join(i.get("description", "") for i in v.get("items", []))
    print(f"::error::{a.kind.upper()} {v['type']}: {v['description']} [{items}]")

fail = bool(errors)
if a.kind == "drc":
    print(f"  unrouted connections: {len(unrouted)}")
    if unrouted and not a.allow_unrouted:
        print(f"::error::DRC: {len(unrouted)} unrouted connections")
        fail = True

print(f"{a.kind.upper()} {'FAIL' if fail else 'PASS'}: {len(errors)} errors, "
      f"{len(viol) - len(errors)} warnings")
sys.exit(1 if fail else 0)
