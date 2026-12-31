#!/bin/bash
# Prepara la macchina cloud di Academic OS (da incollare nel campo "Setup script").
apt-get update -qq || true
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  libreoffice-impress libreoffice-writer poppler-utils fonts-liberation fonts-dejavu fonts-crosextra-carlito
pip install --break-system-packages -q python-docx python-pptx pillow pillow-heif
