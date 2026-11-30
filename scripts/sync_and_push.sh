#!/usr/bin/env bash
# Sincroniza con Garmin, recalcula el resumen y sube los datos al repositorio.
# Pensado para ejecutarse en tu ordenador (IP residencial) cada pocas horas.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .venv/bin/activate ]; then source .venv/bin/activate; fi
echo "=== $(date '+%F %T') ==="

# Al despertar el Mac, la red tarda unos segundos en volver: espera hasta 2 minutos.
for _ in $(seq 1 24); do
  curl -s -o /dev/null --max-time 5 https://connect.garmin.com && break
  sleep 5
done

# GitHub Actions también sube datos (intervals.icu): trae lo último antes de sincronizar.
git pull --rebase --autostash -q || true

mil sync --dias "${MC_DIAS:-14}"

git add data/activities.json data/profile.json data/summary.json plan 2>/dev/null || true
if git diff --cached --quiet; then
  echo "Sin cambios."
  exit 0
fi
git commit -m "datos: sincronización Garmin $(date +%F)"
git pull --rebase -q && git push
