# KiCad + SVG->PNG converter for the 2D board views.
ARG KICAD_TAG=9.0.9
FROM kicad/kicad:${KICAD_TAG}
USER root
RUN apt-get update && apt-get install -y --no-install-recommends librsvg2-bin && rm -rf /var/lib/apt/lists/*
USER kicad
