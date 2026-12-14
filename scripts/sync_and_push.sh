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

# Un rebase a medias deja marcas de conflicto en los JSON y `mil sync` fallaría en cada ejecución
# (pasó del 4 al 14 de diciembre de 2026): si quedó alguno de una ejecución anterior, se cancela.
if [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ]; then
  echo "Rebase a medias de una ejecución anterior: se cancela."
  git rebase --abort || true
fi

# GitHub Actions también sube datos (intervals.icu) a los mismos ficheros generados: trae lo último
# antes de sincronizar. Si choca, gana la versión local (-X theirs en un rebase) y `mil sync` la rehace.
pull() {
  if ! git pull --rebase --autostash -X theirs -q; then
    git rebase --abort 2>/dev/null || true
    return 1
  fi
}
pull || echo "No se pudo traer lo último de GitHub; sigo con lo local."

mil sync --dias "${MC_DIAS:-14}"

git add data/activities.json data/profile.json data/summary.json plan 2>/dev/null || true
if git diff --cached --quiet; then
  echo "Sin cambios."
  exit 0
fi
git commit -m "datos: sincronización Garmin $(date +%F)"
pull || { echo "No se pudo integrar con GitHub; se reintentará en la próxima ejecución."; exit 1; }
git push
