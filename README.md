# xiao-c6-comms

Helmet comms hardware built around a **Seeed XIAO ESP32C6**:

- **carrier** — 17.8 × 21 mm, same footprint as the XIAO, 4-layer. The XIAO plugs in on
  pin headers. I2S class-D amp (MAX98357A), accelerometer (LIS2DH12) for wake-on-motion /
  sleep-on-still / tap, latching JST-GH LiPo connector, battery divider, wake button,
  test pads.
- **mic** — 11 × 10 mm board at the end of a 5-wire cable: ICS-43434 I2S MEMS mic with
  acoustic port hole.

| carrier top | carrier bottom | mic top | mic bottom |
|---|---|---|---|
| ![](docs/images/carrier_top.png) | ![](docs/images/carrier_bottom.png) | ![](docs/images/mic_top.png) | ![](docs/images/mic_bottom.png) |

Schematics: [carrier](docs/carrier_schematic.pdf) · [mic](docs/mic_schematic.pdf).
Design notes, pin map, phases: [docs/design.md](docs/design.md).

## Layout of the repo

```
hw/scripts/design.py   parts, nets, placement (source of truth)
hw/scripts/gen_*.py    generate lib / schematic / placed PCB (KiCad 9 pcbnew API)
hw/scripts/ci.sh       ERC, DRC + schematic parity, PDFs, 2D renders, fab outputs
hw/lib/                project symbols + XIAO socket footprint
hw/carrier, hw/mic     KiCad projects
tools/kicad.sh         run anything in the pinned KiCad Docker image
```

## Build locally

```sh
docker build -t xiao-kicad:9.0.9 tools/          # KiCad 9.0.9 + rsvg-convert
tools/regen.sh                                   # regenerate lib/sch/placed PCB (overwrites routing!)
KICAD_IMAGE=xiao-kicad:9.0.9 tools/kicad.sh hw/scripts/ci.sh build
```

CI runs the same checks on every push touching `hw/`; manual runs / `v*` tags also export
JLCPCB fab files.
