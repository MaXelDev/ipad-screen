#!/usr/bin/env bash
# Installe (ou met à jour) la partie PC dans ~/.app/ipad-screen. À refaire après chaque modification.
# Le Studio (app de réglages) est compilé ici si Rust est présent ; ./install.sh --sans-studio pour s'en passer.
set -euo pipefail
cd "$(dirname "$0")"
D="$HOME/.app/ipad-screen"; C="${XDG_CONFIG_HOME:-$HOME/.config}/ipad-screen"
for c in iproxy python3 gst-inspect-1.0; do command -v $c >/dev/null || { echo "il manque « $c » : voir les prérequis du README"; exit 1; }; done
python3 -c 'import psutil, PIL' 2>/dev/null || { echo "il manque psutil ou Pillow : voir les prérequis du README"; exit 1; }
gst-inspect-1.0 openh264enc >/dev/null 2>&1 || echo "attention : encodeur openh264enc absent, le 2e écran ne marchera pas (voir README)"

# Réglages perso : dans ~/.config/ipad-screen, créés une fois, jamais écrasés. Les anciens (à côté du code) sont repris.
mkdir -p "$C"
for f in config buttons; do
  if [ ! -e "$C/$f.json" ]; then
    for old in dashboard/$f.json "$D/dashboard/$f.json" dashboard/$f.example.json; do
      [ -e "$old" ] && { cp "$old" "$C/$f.json"; echo "créé $C/$f.json (depuis $old)"; break; }
    done
  fi
  python3 -m json.tool "$C/$f.json" >/dev/null || { echo "$C/$f.json : JSON invalide, rien installé"; exit 1; }
done

mkdir -p "$D"/{dashboard,pc-pipeline,shell}
install -m 644 dashboard/{push_cable,providers,server,cube,build_embedded,layout,cards,linux,claude_usage,discord_rpc,sounds,studio}.py dashboard/{index.html,style.css,app.js} dashboard/{buttons,config}.example.json "$D/dashboard/"
install -m 755 pc-pipeline/{dashboard-cable.sh,second-screen.sh,second_screen.py} "$D/pc-pipeline/"
install -m 644 shell/ipad.sh "$D/shell/"

# Studio : programme déjà compilé (livré à côté), sinon compilé maintenant
if [ "${1:-}" != "--sans-studio" ]; then
  if [ ! -x studio/ipad-studio ]; then
    if command -v cargo >/dev/null; then echo "compilation du Studio (quelques minutes la première fois)…"; (cd studio && cargo build --release --locked); fi
  fi
  for b in studio/ipad-studio studio/target/release/ipad-studio; do [ -x "$b" ] && { STUDIO="$b"; break; }; done
  if [ -n "${STUDIO:-}" ]; then
    install -m 755 "$STUDIO" "$D/ipad-studio.new"; mv -f "$D/ipad-studio.new" "$D/ipad-studio"
    S="${XDG_DATA_HOME:-$HOME/.local/share}"; mkdir -p "$S/applications" "$S/icons/hicolor/256x256/apps"
    install -m 644 studio/icon.png "$S/icons/hicolor/256x256/apps/ipad-studio.png"
    cat > "$S/applications/ipad-studio.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=iPad Screen Studio
Comment=Personnaliser le dashboard de l'iPad
Exec="$D/ipad-studio"
Icon=ipad-studio
Categories=Settings;Utility;
StartupWMClass=ipad-studio
EOF
    echo "Studio installé : « iPad Screen Studio » dans les applications"
  else echo "Studio non installé : il faut Rust (sudo dnf install cargo), puis relancer ./install.sh"; fi
fi
echo "installé dans $D — relancer : IpadStop puis IpadDash"
