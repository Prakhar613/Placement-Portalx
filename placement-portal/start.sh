#!/usr/bin/env bash
# Used on the server. Django stays private on 127.0.0.1; only Node is public ($PORT).
set -e
export REALTIME_URL="http://127.0.0.1:${PORT:-4000}"   # Django must call Node on the same port
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
cd "$(dirname "$0")/backend"
python manage.py migrate --noinput
if [ "$SEED_DEMO" = "1" ]; then python manage.py seed_demo; fi   # does nothing if data exists
gunicorn config.wsgi --bind 127.0.0.1:8000 --workers 1 --threads 4 &
node ../realtime/server.js &
wait -n   # if either process stops, exit so the host restarts both
exit 1
