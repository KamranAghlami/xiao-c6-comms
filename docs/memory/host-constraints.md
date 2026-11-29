---
name: host-constraints
description: Dev host is a small shared VPS; run KiCad in memory-capped Docker only
metadata:
  type: project
---

The dev machine is a 1 vCPU / ~2 GB RAM VPS with ~7 production containers (proxy, MQTT,
Node-RED, ...). No KiCad/Java installed on the host. KiCad runs via `tools/kicad.sh`
(`docker run -m 900m`).

**Why:** avoid OOM-ing the user's services; don't modify system packages/Python.
**How to apply:** keep container memory caps; don't run heavy jobs (3D raytrace, big
autoroute passes) in parallel. Python tooling goes in a venv if ever needed on the host.
