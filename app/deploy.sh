#!/usr/bin/env bash
# Installe l'app sur l'iPad par le câble (SSH) et la lance.  deploy.sh [page|shot fichier.png]
#   (rien) = app complète, compilée si Theos est là, sinon app/prebuilt · page = seulement dashboard.html · shot = capture de l'écran
# Mot de passe root de l'iPad : variable IPAD_PW.
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENSSL_CONF="$PWD/tools/legacy-ssl.cnf" SSHPASS="${IPAD_PW:-alpine}"
APP=/Applications/iPadScreen.app P=2222
C=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=15
   -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa
   -o KexAlgorithms=+diffie-hellman-group1-sha1,diffie-hellman-group14-sha1 -o Ciphers=+aes128-ctr,3des-cbc -o MACs=+hmac-sha1)
ish(){ sshpass -e ssh -p $P "${C[@]}" root@127.0.0.1 "$@"; }
put(){ sshpass -e scp -O -P $P "${C[@]}" "$1" "root@127.0.0.1:$2"; }
MODE="${1:-app}"
if [ "$MODE" != shot ]; then python3 dashboard/build_embedded.py; fi
if [ "$MODE" = app ]; then
  export THEOS="${THEOS:-$HOME/theos}"; export PATH="$THEOS/toolchain/linux/iphone/bin:$PATH"
  if [ ! -d "$THEOS/sdks/iPhoneOS9.3.sdk" ]; then echo "Theos absent : app précompilée"; B=app/prebuilt/iPadScreen; else
  make -C app/iPadScreen 2>&1 | grep -E 'error|\.m:[0-9:]+ warning' || true
  B=$(find app/iPadScreen/.theos/obj -path '*iPadScreen.app/iPadScreen' -newer app/iPadScreen/Makefile | xargs -r ls -t | sed -n 1p)
  [ -n "$B" ] && [ "$B" -nt app/iPadScreen/RootViewController.m ] || { echo "compilation échouée"; exit 1; }
  fi
fi
iproxy $P:22 >/dev/null 2>&1 </dev/null & IP=$!; trap 'kill $IP 2>/dev/null' EXIT; sleep 2
ish true || { echo "SSH refusé : iPad branché et déverrouillé ? OpenSSH installé ? IPAD_PW correct ?"; exit 1; }
if [ "$MODE" = shot ]; then
  ish 'rm -f /var/mobile/Media/ipadscreen-shot.png; uiopen ipadscreen://shot; sleep 4'
  sshpass -e scp -O -P $P "${C[@]}" root@127.0.0.1:/var/mobile/Media/ipadscreen-shot.png "$2"
  python3 -c 'import sys; from PIL import Image; i=Image.open(sys.argv[1]); i.height>i.width and i.rotate(90,expand=True).save(sys.argv[1])' "$2"; exit
fi
[ "$MODE" = page ] || ish "mkdir -p $APP"
put app/iPadScreen/Resources/dashboard.html $APP/dashboard.html
if [ "$MODE" = app ]; then
  ish 'command -v ldid >/dev/null' || { echo "il manque ldid sur l'iPad : Cydia > « Link Identity Editor »"; exit 1; }
  for f in app/iPadScreen/Resources/{Info.plist,config.plist,Icon*.png}; do put "$f" "$APP/${f##*/}"; done
  put "$B" $APP/iPadScreen.new
  put app/ent.plist /var/root/ent.plist
  ish "cd $APP && ldid -S/var/root/ent.plist iPadScreen.new && chmod 755 iPadScreen.new && mv iPadScreen.new iPadScreen && su mobile -c uicache"
fi
ish 'killall iPadScreen 2>/dev/null; sleep 1; uiopen ipadscreen://'
echo "installé et relancé"
