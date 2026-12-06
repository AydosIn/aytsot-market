#!/bin/sh
# Run one marketplace locally: ./run.sh            -> Bozor on :8000
# Two marketplaces side by side: ./run.sh two      -> Bozor on :8000, Savdo on :8001
cd "$(dirname "$0")"
PY=.venv/bin/python
start() { # name slug accent port
  MARKET_NAME=$1 MARKET_SLUG=$2 MARKET_ACCENT=$3 $PY manage.py migrate -v0
  [ -f "db-$2.sqlite3.seeded" ] || { MARKET_NAME=$1 MARKET_SLUG=$2 MARKET_ACCENT=$3 $PY manage.py seed && touch "db-$2.sqlite3.seeded"; }
  MARKET_NAME=$1 MARKET_SLUG=$2 MARKET_ACCENT=$3 $PY manage.py runserver 0.0.0.0:$4 --noreload
}
if [ "$1" = "two" ]; then
  start Savdo savdo "#c2410c" 8001 &
fi
start Bozor bozor "#7000ff" 8000
