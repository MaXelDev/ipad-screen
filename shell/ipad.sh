# À charger depuis ~/.bashrc ou ~/.zshrc :  source ~/.app/ipad-screen/shell/ipad.sh
_ipad_dir="$HOME/.app/ipad-screen"
IpadDash(){   mkdir -p ~/.cache; setsid -f "$_ipad_dir/pc-pipeline/dashboard-cable.sh" >~/.cache/ipaddash.log 2>&1; echo "dashboard lancé (journal : ~/.cache/ipaddash.log)"; }
IpadScreen(){ mkdir -p ~/.cache; setsid -f "$_ipad_dir/pc-pipeline/second-screen.sh" >>~/.cache/ipadscreen.log 2>&1; echo "2e écran en attente de l'iPad (journal : ~/.cache/ipadscreen.log)"; }
IpadScreenOff(){ pkill -f pc-pipeline/second_screen.py && echo "2e écran retiré" || echo "2e écran déjà arrêté"; }
IpadStop(){   local p; for p in pc-pipeline/second-screen.sh pc-pipeline/dashboard-cable.sh pc-pipeline/second_screen.py dashboard/push_cable.py "iproxy 5901" "iproxy 5902"; do pkill -f "$p"; done; echo "iPad : tout est arrêté"; }
