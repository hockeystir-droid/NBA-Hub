#!/bin/sh
# Schedule scripts/backup_db.py to run every day at 12:30 (macOS launchd). If the Mac is asleep then, it runs on wake.
#   sh scripts/install_daily_backup.sh            install (run from the project folder, with the venv active)
#   sh scripts/install_daily_backup.sh test       run the backup once right now through the scheduler
#   sh scripts/install_daily_backup.sh remove     uninstall
set -e
LABEL="com.celtics.hub.backup"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/celtics-backup.log"
DOMAIN="gui/$(id -u)"

case "${1:-install}" in
  remove)
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"; echo "daily backup removed"; exit 0 ;;
  test)
    launchctl kickstart -k "$DOMAIN/$LABEL"; echo "started; wait ~10 seconds, then run:  tail -5 $LOG"; exit 0 ;;
esac

PROJECT="$(pwd)"
PY="$PROJECT/.venv/bin/python"
[ -f "$PROJECT/scripts/backup_db.py" ] || { echo "run this from the project folder (celtics-backend)"; exit 1; }
[ -x "$PY" ] || { echo "cannot find $PY (is the venv at .venv?)"; exit 1; }
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$PY</string><string>-m</string><string>scripts.backup_db</string></array>
  <key>WorkingDirectory</key><string>$PROJECT</string>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin</string></dict>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>12</integer><key>Minute</key><integer>30</integer></dict>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PL

launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST"
echo "installed: the backup now runs every day at 12:30 (log: $LOG)"
echo "try it now:  sh scripts/install_daily_backup.sh test"
