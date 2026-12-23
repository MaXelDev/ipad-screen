#!/usr/bin/env bash
# Dashboard 100% câble : tunnel USB + pousseur JSON vers l'app iPadScreen (port données, défaut 5902).
# Sur l'iPad : ouvrir iPadScreen (mode Dashboard). Puis lancer ce script sur le PC.
set -euo pipefail
PORT="${1:-5902}"
DIR="$(cd "$(dirname "$0")" && pwd)"
cleanup(){ [ -n "${IP:-}" ] && kill "$IP" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
echo "tunnel USB iproxy $PORT -> iPad:$PORT"
iproxy "$PORT:$PORT" >/dev/null 2>&1 & IP=$!
sleep 2
echo "envoi des données du dashboard par le câble (Ctrl-C pour arrêter)"
python3 "$DIR/../dashboard/push_cable.py" "$PORT"
