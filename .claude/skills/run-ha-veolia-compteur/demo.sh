#!/usr/bin/env bash
# start | stop | restart | reset | status
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
export DEMO_DIR=${DEMO_DIR:-/tmp/ha-veolia-demo} DEMO_PORT=${DEMO_PORT:-8129}
export CARD_DIR=${CARD_DIR:-$(dirname "$repo")/ha-veolia-compteur-card}
export PYTHONDONTWRITEBYTECODE=1
venv=$DEMO_DIR/venv pidfile=$DEMO_DIR/server.pid log=$DEMO_DIR/server.log

running() { [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; }

install() {
  cmp -s "$here/requirements.txt" "$venv/installed.txt" && return
  echo "Installing Home Assistant in $venv (once)"
  uv venv -q --clear --python 3.14 "$venv"
  # Everything is pinned: otherwise Home Assistant installs the packages of its components
  # while it starts, without a word, and that can take minutes.
  uv pip install -q --python "$venv/bin/python" -r "$here/requirements.txt"
  cp "$here/requirements.txt" "$venv/installed.txt"
}

start() {
  if running; then echo "Already running: http://127.0.0.1:$DEMO_PORT"; return; fi
  [ -f "$CARD_DIR/dist/ha-veolia-compteur-card.js" ] ||
    { echo "Card not found in $CARD_DIR. Clone ha-veolia-compteur-card next to this repository or set CARD_DIR." >&2; exit 1; }
  mkdir -p "$DEMO_DIR"
  install
  # venv/bin on PATH: Home Assistant calls uv and must target this environment.
  VIRTUAL_ENV=$venv PATH="$venv/bin:$PATH" nohup "$venv/bin/python" "$here/server.py" > "$log" 2>&1 < /dev/null &
  echo $! > "$pidfile"
  for _ in $(seq 90); do
    if grep -q '^READY' "$log"; then grep '^READY' "$log"; return; fi
    running || break
    sleep 1
  done
  echo "Did not start:" >&2; tail -30 "$log" >&2; stop; exit 1
}

stop() {
  if running; then
    kill "$(cat "$pidfile")"
    for _ in $(seq 20); do running || break; sleep 0.5; done
    if running; then kill -9 "$(cat "$pidfile")"; fi
  fi
  rm -f "$pidfile"
}

case "${1:-}" in
  start) start ;;
  stop) stop; echo stopped ;;
  restart) stop; start ;;
  reset) stop; rm -rf "${DEMO_DIR:?}/config" "$DEMO_DIR/session.json" "$DEMO_DIR/outage"; start ;;
  status) if running; then echo "running: http://127.0.0.1:$DEMO_PORT"; else echo stopped; fi ;;
  *) echo "usage: $0 start|stop|restart|reset|status" >&2; exit 2 ;;
esac
