#!/usr/bin/env bash
# Lancement à la main (sans IpadDash) : attend que l'app iPadScreen passe en mode 2e écran.
exec python3 "$(dirname "$0")/second_screen.py" --wait
