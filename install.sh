#!/usr/bin/env bash
# Installe (ou met à jour) la partie PC dans ~/.app/ipad-screen. À refaire après chaque modification.
set -euo pipefail
cd "$(dirname "$0")"
for c in iproxy python3 gst-inspect-1.0; do command -v $c >/dev/null || { echo "il manque « $c » : voir les prérequis du README"; exit 1; }; done
gst-inspect-1.0 openh264enc >/dev/null 2>&1 || echo "attention : encodeur openh264enc absent, le 2e écran ne marchera pas (voir README)"
for f in config buttons; do                       # réglages perso : créés une fois, jamais écrasés, hors git
  [ -e dashboard/$f.json ] || { cp dashboard/$f.example.json dashboard/$f.json; echo "créé dashboard/$f.json (valeurs d'exemple à adapter)"; }
  python3 -m json.tool dashboard/$f.json >/dev/null || { echo "dashboard/$f.json : JSON invalide, rien installé"; exit 1; }
done
D="$HOME/.app/ipad-screen"
mkdir -p "$D"/{dashboard,pc-pipeline,shell}
install -m 644 dashboard/{push_cable,providers,server,cube,build_embedded}.py dashboard/{index.html,style.css,app.js} dashboard/{buttons,config}.json "$D/dashboard/"
install -m 755 pc-pipeline/{dashboard-cable.sh,second-screen.sh,second_screen.py} "$D/pc-pipeline/"
install -m 644 shell/ipad.sh "$D/shell/"
echo "installé dans $D — relancer : IpadStop puis IpadDash"
