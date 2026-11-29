# Design notes — XIAO ESP32C6 comms carrier

One board, **17.8 × 21.0 mm** (the XIAO's own footprint), **4 layers**
(F.Cu signal / In1 GND plane / In2 signal / B.Cu signal, GND pours on all layers):
XIAO socket, I2S amp, accelerometer, I2S MEMS mic, battery connector + divider, button,
test pads.

The XIAO plugs into the carrier's top via 2× 1×7 2.54 mm female headers (or is soldered
directly on male pins). Parts on the carrier's top sit *under* the module (all < 1 mm tall);
the battery connector, button and test pads are on the bottom.

## Spec → implementation

| Spec item | Implementation |
|---|---|
| XIAO ESP32C6 + footprint | `U1` custom footprint `XIAO_ESP32C6_Socket`: 14 header holes + 2 link holes under the XIAO's **BAT+ / BAT−** pads (positions from Seeed's `XIAO-ESP32-C6-SMD` footprint, pads 23/24) |
| Battery connector, 2-pin latching | `J1` JST-GH `SM02B-GHS-TB` (positive lock), bottom side, USB end. Pin 1 = **+** |
| Battery → XIAO battery pads | `U1` pads 15/16 → short wire or press-fit pogo pin up to the XIAO BAT+/BAT− pads |
| Accelerometer | `U3` **LIS2DH12TR** (LGA-12 2×2): activity/inactivity (sleep-to-wake / return-to-sleep), single/double click. I2C addr **0x19** (SA0 = 3V3), CS = 3V3 (I2C mode). INT1 → D1 (LP GPIO, deep-sleep wake). INT2 unused |
| Accel decoupling 100 nF (+1 µF) | `C3` 100 nF, `C4` 1 µF |
| I2C pull-ups | `R1`, `R2` 4.7 kΩ to 3V3 |
| I2S class-D amp | `U2` **MAX98357AETE+T**, VDD = **VBAT** (more headroom than 3V3, keeps amp current off the XIAO LDO) |
| Amp decoupling | `C1` 10 µF 0603 + `C2` 100 nF, at the VDD pins |
| Gain, software-controlled | `R7` 100 kΩ from **D10** to GAIN: D10 driven **low → 15 dB**, D10 **hi-Z → 9 dB**. The GAIN pin is sampled when the amp powers up / leaves shutdown, so FW sets D10 first, then raises AMP_SD (to verify at bring-up). Fine volume = digital scaling of samples |
| Shutdown pull-down | `R6` 100 kΩ on SD_MODE. D3 driven high (3.3 V > 1.4 V) = on, left channel |
| Battery divider | `R3`/`R4` 1 MΩ / 1 MΩ (1 %) → D0 (ADC1_CH0). 4.2 V → 2.1 V, ~2 µA drain |
| Divider cap | `C5` 100 nF on the divider output |
| Tactile button | `SW1` PTS810 (bottom), 3V3 → D2 (LP GPIO, active high → ext1 wake with INT1) |
| Button pull-down | `R5` 100 kΩ |
| Debounce cap | `C6` 100 nF BTN→GND (optional, DNP if unwanted) |
| I2S series R on BCLK/WS | `R8`, `R9` 33 Ω at the XIAO pins (source end), feeding both amp and mic |
| Status LED | **Not fitted** — all 11 GPIOs are used; the XIAO's own user LED (GPIO15) is used instead |
| Test pads | `TP1–TP9` (bottom, Ø1 mm): BCLK, WS, DOUT, DIN, SDA, SCL, ACC_INT, BTN, GND |
| I2S MEMS mic | `U4` **ICS-43434** (bottom port) on the top side at the far (antenna) end, under the XIAO |
| Mic decoupling | `C7` 100 nF |
| L/R tie | `R10` 0 Ω link L/R → GND (left slot) |
| Acoustic port hole | 0.5 mm NPTH under the mic port (part of the footprint); sound enters from the **bottom** face — keep it uncovered in the enclosure |
| (extra) | `J2` speaker wire pads (2.0 mm pitch THT) |

## XIAO pin map

| XIAO | GPIO | Net | Why this pin |
|---|---|---|---|
| D0 | 0 | VBAT_SENSE | ADC1 + LP |
| D1 | 1 | ACC_INT | LP GPIO → deep-sleep ext1 wake |
| D2 | 2 | BTN | LP GPIO → deep-sleep ext1 wake |
| D3 | 21 | AMP_SD | plain GPIO; floats in deep sleep → R6 keeps amp off |
| D4 | 22 | SDA | |
| D5 | 23 | SCL | |
| D6 | 16 (U0TXD) | I2S_DOUT → amp DIN | toggles during ROM boot log — harmless, amp is in shutdown |
| D7 | 17 (U0RXD) | I2S_DIN ← mic SD | input only |
| D8 | 19 | BCLK | |
| D9 | 20 | WS | |
| D10 | 18 | GAIN_CTL | |
| 3V3 / GND | | 3V3 / GND | accel, mic, pull-ups, button |
| 5V | | — | unused |

Only GPIO0–7 can wake the C6 from deep sleep, and the XIAO exposes just GPIO0–2 — hence
VBAT_SENSE / ACC_INT / BTN on D0–D2. Both wake sources are active-high (ext1 "any high").

## Mechanical / RF notes

- Header rows at x = ±7.62 mm (15.24 mm apart), 2.54 mm pitch; USB-C end = −y.
- The XIAO's antenna is at the end opposite USB; keep metal/cable bundles away from that end
  in the enclosure. The carrier's GND plane sits ≥ 2.5 mm below the module.
- Bottom-side JST-GH faces out of the USB end.

## Phases

| Phase | Scope | Status |
|---|---|---|
| 0 | Repo, KiCad-in-Docker tooling, CI | done |
| 1 | Schematic from `design.py`, ERC clean | done |
| 2 | Placement on the 4-layer XIAO-sized board, placement DRC + parity clean, 2D views | done |
| 3 | Routing (GND fan-out script + Freerouting), GND pours, DRC clean with 0 unrouted | done |
| 4 | Fab outputs (JLCPCB gerbers/drill/BOM/CPL), LCSC part numbers verified, tagged release — see `docs/fab.md` | done (rev A) |
| 5 | (optional) bring-up firmware built in CI: tone out, mic loopback, accel wake, VBAT read | |

## Routing flow

`tools/route.sh`: regenerate placed board → fan out every SMD GND pad to the In1 plane
(stub + 0.5/0.25 mm via, locked) → Freerouting 2.5 (Docker, Java 25) on the remaining nets →
import session → GND pours (solid connections on outer/In2 layers, thermal on In1) → fill.
Freerouting necks traces down to ~0.11 mm at fine-pitch pads, so min track is 0.10 mm
(JLCPCB 4-layer minimum is 0.09 mm). Default track 0.15 mm, power/speaker 0.4 mm.
