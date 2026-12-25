#!/usr/bin/env bash
# Sincroniza con Garmin, recalcula el resumen y sube los datos al repositorio.
# Pensado para ejecutarse en tu ordenador (IP residencial) cada pocas horas.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .venv/bin/activate ]; then source .venv/bin/activate; fi
echo "=== $(date '+%F %T') ==="

# Si algo falla, avisa con una notificación de macOS: sin ella el fallo solo queda en el log
# (así pasaron 10 días sin sincronizar en diciembre de 2026).
notify_failure() {
  local st=$?
  if [ "$st" -ne 0 ] && command -v osascript >/dev/null; then
    osascript -e "display notification \"Falló la sincronización con Garmin (código $st). Mira ~/Library/Logs/mil-km.log\" with title \"MIL\" sound name \"Basso\"" || true
  fi
}
trap notify_failure EXIT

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
git add -u data/diario.yaml 2>/dev/null || true
# El detalle por carrera se sube automáticamente solo si la carpeta ya está en el repositorio.
if [ -n "$(git ls-files data/detalle)" ]; then git add data/detalle; fi
# Recorridos: solo la copia recortada (data/rutas, la completa, está en .gitignore).
if [ -n "$(git ls-files data/rutas-publicas)" ]; then git add data/rutas-publicas; fi
if git diff --cached --quiet; then
  echo "Sin cambios."
  exit 0
fi
git commit -m "datos: sincronización Garmin $(date +%F)"
pull || { echo "No se pudo integrar con GitHub; se reintentará en la próxima ejecución."; exit 1; }
git push
