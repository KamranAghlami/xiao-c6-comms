---
name: user-prefs
description: How the user wants board changes reported and CI used
metadata:
  type: feedback
---

Send a top and a bottom view image after every board change; flat 2D (copper/silk/fab with
components placed) is what they want — 3D renders are not required (said 2026-11-29).
GitHub Actions is fine for builds/tests but its minutes should be used wisely: iterate
locally in Docker, push at phase boundaries.

**Why:** explicit user instructions at project start.
**How to apply:** after any placement/routing change run `hw/scripts/render.sh` (via
`tools/kicad.sh` with the rsvg image) and send `build/img/<board>_{top,bottom}.png`.
