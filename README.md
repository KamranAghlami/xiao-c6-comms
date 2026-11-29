# xiao-c6-comms

Helmet comms hardware built around a **Seeed XIAO ESP32C6**:

One 17.8 × 21 mm, 4-layer board — the XIAO's own footprint — that the XIAO plugs onto
via pin headers: I2S class-D amp (MAX98357A), accelerometer (LIS2DH12) for
wake-on-motion / sleep-on-still / tap, I2S MEMS mic (ICS-43434, bottom port through the
PCB), latching JST-GH LiPo connector, battery divider, wake button, test pads.

| top (under the XIAO) | bottom (mirrored view) |
|---|---|
| ![](docs/images/carrier_top.png) | ![](docs/images/carrier_bottom.png) |

Schematic: [docs/carrier_schematic.pdf](docs/carrier_schematic.pdf)

![schematic](docs/images/carrier_schematic.png)
Design notes, pin map, phases: [docs/design.md](docs/design.md). Ordering/assembly: [docs/fab.md](docs/fab.md).

## Layout of the repo

```
hw/scripts/design.py   parts, nets, placement (source of truth)
hw/scripts/gen_*.py    generate lib / schematic / placed PCB (KiCad 9 pcbnew API)
hw/scripts/sch_layout.py  schematic sheet layout + wiring (checked against design.py)
hw/scripts/ci.sh       ERC, DRC + schematic parity, PDFs, 2D renders, fab outputs
hw/lib/                project symbols + XIAO socket footprint
hw/carrier             KiCad project
tools/kicad.sh         run anything in the pinned KiCad Docker image
```

## Build locally

```sh
docker build -t xiao-kicad:9.0.9 tools/          # KiCad 9.0.9 + rsvg-convert
tools/regen.sh                                   # regenerate lib/sch/placed PCB (overwrites routing!)
tools/route.sh                                   # place + GND fan-out + Freerouting + pours
KICAD_IMAGE=xiao-kicad:9.0.9 tools/kicad.sh hw/scripts/ci.sh build
```

CI runs the same checks on every push touching `hw/`; manual runs / `v*` tags also export
JLCPCB fab files.
