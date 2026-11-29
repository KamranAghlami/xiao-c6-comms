---
name: single-board
description: The whole design (incl. the I2S mic) is ONE XIAO-sized PCB — no separate mic board
metadata:
  type: feedback
---

Everything in the spec, including the ICS-43434 mic and its port hole, goes on the single
XIAO-sized carrier PCB. The spec's mention of "the cable to the mic" misled me into making a
separate mic board; the user corrected this on 2026-11-29.

**Why:** user correction — "we're designing a single pcb".
**How to apply:** don't split functions onto extra boards unless the user asks; ask when the
spec reads ambiguously about board partitioning.
