#!/bin/bash
# Starts the Celtics Hub server AND the ngrok tunnel together, restarts either if it stops, and keeps the Mac awake.
#   ./start.sh        run here (Ctrl-C stops everything)
#   ./start.sh bg     run in the background (survives closing Terminal)
#   ./stop.sh         stop everything
cd "$(dirname "$0")" || exit 1
mkdir -p logs
if [ "$1" = "bg" ]; then
  "$0" stop-quiet
  nohup "$0" run >> logs/start.log 2>&1 &
  echo "Started in the background. Logs are in the logs folder (server.log, ngrok.log). Stop with ./stop.sh"
  exit 0
fi
if [ "$1" = "stop-quiet" ]; then
  pkill -f "start.sh run" 2>/dev/null; pkill -f "ngrok http" 2>/dev/null; kill -9 $(lsof -ti :8000) 2>/dev/null; sleep 1; exit 0
fi
[ "$1" = "run" ] || "$0" stop-quiet
source .venv/bin/activate
trap 'kill 0' INT TERM
( while true; do uvicorn app.main:app --host 0.0.0.0 --port 8000 >> logs/server.log 2>&1; echo "$(date) server stopped, restarting" >> logs/server.log; sleep 3; done ) &
( while true; do ngrok http 8000 --domain=detergent-bulldozer-lagged.ngrok-free.dev --log=stdout >> logs/ngrok.log 2>&1; echo "$(date) ngrok stopped, restarting" >> logs/ngrok.log; sleep 5; done ) &
caffeinate -i -w $$ &
echo "Server on http://localhost:8000 and tunnel to detergent-bulldozer-lagged.ngrok-free.dev are starting. Ctrl-C to stop."
tail -f logs/server.log logs/ngrok.log
