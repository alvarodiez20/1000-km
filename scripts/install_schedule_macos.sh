#!/usr/bin/env bash
# Instala una tarea launchd que ejecuta sync_and_push.sh cada 3 horas en punto (00:05, 03:05, ...)
# y al iniciar sesión.
#
# Se usa StartCalendarInterval y no StartInterval a propósito: StartInterval solo cuenta el tiempo
# que el Mac está despierto, así que en un portátil que duerme casi todo el día puede no ejecutarse
# nunca. Con StartCalendarInterval, si el Mac dormía a la hora programada, launchd lanza la tarea
# en cuanto se despierta.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.mil.sync.plist"
LOG="$HOME/Library/Logs/mil-km.log"
mkdir -p "$(dirname "$LOG")"

HOURS=""
for h in 0 3 6 9 12 15 18 21; do
  HOURS+="    <dict><key>Hour</key><integer>$h</integer><key>Minute</key><integer>5</integer></dict>
"
done

cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.mil.sync</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>-lc</string><string>$REPO/scripts/sync_and_push.sh</string></array>
  <key>StartCalendarInterval</key>
  <array>
$HOURS  </array>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict></plist>
PL
plutil -lint "$PLIST" >/dev/null
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Instalado: cada 3 horas y al iniciar sesión. Log en $LOG"
echo "Para quitarlo: launchctl unload $PLIST && rm $PLIST"
