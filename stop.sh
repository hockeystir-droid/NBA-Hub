#!/bin/bash
# Stops the Celtics Hub server and the ngrok tunnel started by start.sh
cd "$(dirname "$0")" || exit 1
./start.sh stop-quiet
echo "Stopped."
