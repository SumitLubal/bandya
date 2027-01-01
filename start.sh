#!/bin/bash
# starts Bandya and opens its window. ./start.sh --sim = practice without the real arm
cd "$(dirname "$(readlink -f "$0")")"; U=http://127.0.0.1:7871; mkdir -p logs
if curl -sf -m 1 $U/door >/dev/null; then curl -s -m 3 -X POST -H 'X-Bandya: 1' $U/on >/dev/null; for i in $(seq 60); do sleep .5; [ "$(curl -s -m 1 -o /dev/null -w '%{http_code}' $U/door)" = 404 ] && break; done
elif ! curl -s -m 1 $U >/dev/null; then .venv/bin/python -W ignore app.py "$@" >> logs/app.log 2>&1 & P=$!; for i in $(seq 60); do curl -s -m 1 $U >/dev/null && break; kill -0 $P 2>/dev/null || { echo "Bandya could not start, see logs/app.log"; tail -5 logs/app.log; exit 1; }; sleep .5; done; fi
for b in chrome google-chrome google-chrome-stable chromium; do command -v $b >/dev/null && { $b --app=$U --window-size=1280,900 >/dev/null 2>&1 & break; }; done || xdg-open $U
[ -n "$P" ] && { trap "kill -TERM $P" INT TERM; wait $P; wait $P 2>/dev/null; }
