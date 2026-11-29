# Fabrication & assembly (JLCPCB), rev A

Outputs come from `FAB=1 hw/scripts/ci.sh` (or a manual CI run with *fab* ticked, or any
`v*` tag): `build/carrier/fab/` → `carrier_gerbers.zip`, `carrier_bom.csv`, `carrier_cpl.csv`.

## PCB order

| Setting | Value |
|---|---|
| Layers | 4, stackup JLC04161H-7628 (1.6 mm) — any standard 1.6 mm 4-layer is fine |
| Size | 17.8 × 21.0 mm (consider panelising, or order "by panel" with rails) |
| Min track / space | 0.10 / 0.15 mm (necked-down traces at fine-pitch pads) |
| Vias | 0.25 mm drill / 0.5 mm pad, tented (no filling needed) |
| Surface finish | **ENIG** recommended (LGA-12 accelerometer, LGA mic, 0.5 mm QFN) |
| Copper | 1 oz outer, 0.5 oz inner |

## Assembly

- Both sides have SMD parts: **top** (under the XIAO) — U2 amp, U3 accel, U4 mic, passives;
  **bottom** — J1 JST-GH, SW1, R5, C6.
- **U4 ICS-43434 is not in the JLC catalogue** → consign it, or hand-place it (LGA, hot air).
  Keep its 0.5 mm port hole free of paste/flux; don't wash with the hole uncovered.
- J1 uses the pin-compatible XY-SM02B-GHS-TB (C54582897); the JST original (C189893) was
  out of stock when checked.
- Check every part's rotation in JLC's placement preview (QFN/LGA pin 1 especially);
  KiCad-to-JLC rotation offsets are not applied automatically.
- Not assembled (excluded from BOM/CPL): U1 XIAO (2× 1×7 2.54 mm female headers,
  hand-soldered), J2 speaker wire pads, TP1–TP9.

## Hand finishing

1. Solder the two 1×7 female headers on the top.
2. Battery link: wire (or press-fit pogo pin) from `U1` pad 15 → XIAO **BAT+** and pad 16 →
   XIAO **BAT−**, the two holes in the middle of the board under the XIAO's battery pads.
3. Speaker on J2 (`SPK+`/`SPK−`, 4–8 Ω).
4. LiPo on J1 — **pin 1 = +**; check your cable's polarity, GH battery leads vary.
