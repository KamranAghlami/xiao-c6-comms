# xiao-c6-comms — working notes for Claude

Hardware repo: a single XIAO ESP32C6-sized comms PCB (KiCad 9) — the mic is ON this board
(an earlier separate mic board was a misunderstanding and was removed).

- **Source of truth**: `hw/scripts/design.py` (parts, nets, placement). Generators:
  `gen_lib.py` (project lib), `gen_sch.py` (wired schematic + .kicad_pro; sheet layout and
  wiring live in `sch_layout.py`, and `Sheet.verify()` fails generation if the drawing's
  connectivity differs from design.py),
  `gen_pcb.py` (placed PCB; also `--dsn`, `--ses`, `--pours`).
- `tools/route.sh` = place + GND fan-out + Freerouting (Docker, Java 25) + pours; `REUSE_SES=1`
  re-imports the last session if placement didn't change.
- `tools/regen.sh` regenerates lib/sch/**placed** PCB — it overwrites routing. Once the
  board is routed, edit the KiCad files directly (or re-route after regen).
- Run KiCad only via `tools/kicad.sh` (Docker `kicad/kicad:9.0.9`, memory-capped; host is a
  1 vCPU / 2 GB VPS running other services). `tools/Dockerfile` adds `rsvg-convert` for
  the 2D PNG views (`KICAD_IMAGE=xiao-kicad:9.0.9`).
- Checks: `hw/scripts/ci.sh` (ERC, DRC + schematic parity, PDFs, 2D renders, `FAB=1` fab
  outputs). CI (`.github/workflows/hardware.yml`) runs the same script; keep CI runs few
  (path filters, cancel-in-progress) — iterate locally, push at phase boundaries.
- The user wants **top + bottom 2D images sent after every board change** (flat 2D with
  components, not 3D).
- Design decisions / pin map / phases: `docs/design.md`.
- Net names: power nets `GND`/`3V3`/`VBAT` (power symbols); every other net is a local
  label → KiCad names it `/NAME`. `design.kicad_net()` applies this mapping for the PCB.
