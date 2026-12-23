# iPad Screen

Donner une seconde vie à un vieil iPad 2 : un **dashboard** du PC et un **2e écran tactile**, par le câble USB, sans Mac et sans compte Apple.

![Dashboard](docs/dashboard.png)
*Aperçu généré sur PC avec des données inventées. Le rendu sur l'iPad diffère légèrement (police).*

- **Dashboard** : heure, météo, musique en cours (avec commandes et volume), CPU, RAM, température, disque, réseau, et en option trams, tâches Notion, mails urgents, quota Claude et sessions Claude Code avec le cube de [Cube Hub](https://github.com/Harlo9/cube-hub).
- **Boutons** : lancer des apps ou des commandes sur le PC.
- **Grande horloge** plein écran quand le PC est éteint ou débranché, ou en touchant l'heure (3 doigts pour revenir). Sur batterie sans PC : luminosité à 10 %, et veille automatique permise à 20 % de batterie.
- **2e écran** : moniteur supplémentaire GNOME en 1024×768, jusqu'à 60 images/s, avec le toucher.
- **Tout passe par le câble** : ni Wi-Fi ni serveur exposé.

> **Toutes les valeurs du dépôt sont des exemples inventés** (position, identifiants, serveurs). Les tiennes vont dans `dashboard/config.json` et `dashboard/buttons.json`, que git ignore.

## Testé sur
iPad 2 Wi-Fi (`iPad2,1`), iOS 9.3.5, avec Fedora 44 et GNOME 50 (Wayland). D'autres iPad 32 bits ou distributions peuvent marcher, mais ce n'est pas vérifié. Le 2e écran a besoin de GNOME (Mutter) ; il ne marchera pas sous KDE ou Windows.

## Prérequis

### Sur l'iPad : jailbreak + OpenSSH
**Le jailbreak se fait à tes risques.** Fais une sauvegarde et n'utilise pas un iPad qui contient des données importantes.

1. **Jailbreak.** Sur iOS 8.0 à 9.3.6 en 32 bits, [Carbon](https://ios.cfw.guide/using-carbon/) se lance depuis Safari, sans compte Apple. Cydia apparaît une fois terminé.
2. **Le rendre permanent (iOS 9.3.5 et 9.3.6).** Dans Cydia, installe l'untether [iocaste](https://github.com/staturnzz/iocaste) comme l'explique le [guide Carbon](https://ios.cfw.guide/using-carbon/), sans quitter Cydia pendant l'installation. Sinon, le jailbreak est à refaire après chaque redémarrage. Jusqu'à iOS 9.3.4, Carbon est déjà permanent.
3. **Dans Cydia, installe** :
   - **OpenSSH**, indispensable pour copier l'app depuis le PC ;
   - **Link Identity Editor** (`ldid`), qui signe l'app.
4. Ensuite, n'utilise jamais « Effacer contenu et réglages » et refuse les mises à jour d'iOS.

### Sur le PC (Fedora)
```
sudo dnf install usbmuxd libusbmuxd-utils sshpass libsecret playerctl wireplumber \
  python3-gobject python3-pillow pipewire-gstreamer \
  gstreamer1-plugins-base gstreamer1-plugins-bad-free gstreamer1-plugin-openh264
```
`gstreamer1-plugin-openh264` vient du dépôt `fedora-cisco-openh264`.

## Installation

### 1. Partie PC
```
git clone https://github.com/MaXelDev/ipad-screen.git
cd ipad-screen
./install.sh
echo 'source ~/.app/ipad-screen/shell/ipad.sh' >> ~/.bashrc    # ou ~/.zshrc
```
Ouvre ensuite un nouveau terminal.

### 2. Changer le mot de passe de l'iPad
OpenSSH arrive avec un mot de passe connu de tous (`alpine`). Branche l'iPad, déverrouille-le, touche « Se fier », puis :
```
export OPENSSL_CONF=$PWD/tools/legacy-ssl.cnf
iproxy 2222:22 &
ssh -p 2222 -oHostKeyAlgorithms=+ssh-rsa -oKexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1 root@127.0.0.1
```
Sur l'iPad : `passwd`, puis `passwd mobile`, puis `exit`. Termine par `kill %1` sur le PC.

### 3. App iPad
```
read -rs IPAD_PW && export IPAD_PW     # tape le mot de passe root, rien ne s'affiche
app/deploy.sh
```
L'app est fournie déjà compilée (`app/prebuilt/`) : pas besoin de Mac ni de Theos. Si l'icône **iPadScreen** n'apparaît pas, redémarre l'iPad.

Une fois l'app installée, tu peux désinstaller OpenSSH : il ne sert qu'à la mettre à jour.

## Utilisation

| Commande | Effet |
|---|---|
| `IpadDash` | lance le dashboard (ouvre l'app sur l'iPad) |
| `IpadStop` | arrête tout |
| `IpadScreen` | 2e écran seul, sans le dashboard |
| `IpadScreenOff` | retire le 2e écran, sans arrêter le dashboard |

- Touche la tuile **2e écran** pour étendre le bureau. Règle sa position dans Paramètres > Écrans.
- Touche avec **3 doigts** pour revenir au dashboard. L'écran reste actif côté PC : les fenêtres y sont encore au retour. Pour le retirer : `IpadScreenOff`.

Au premier lancement, les cartes facultatives indiquent « Non configuré » :

![Première installation](docs/premiere-installation.png)

## Ajouter une app ou une commande
Tout est dans `dashboard/buttons.json` (créé par `install.sh`). **Pas besoin de toucher à l'iPad** : le PC lui envoie les boutons et les logos.

**Une app**, affichée avec son logo :
```json
{"id": "gimp", "label": "GIMP", "kind": "app", "icon": "org.gimp.GIMP", "cmd": "gimp"}
```
**Une commande**, affichée avec un pictogramme et un nom :
```json
{"id": "sauvegarde", "label": "Sauvegarde", "kind": "cmd", "icon": "folder", "cmd": "~/scripts/sauvegarde.sh"}
```

| Champ | Valeur |
|---|---|
| `id` | nom unique, en minuscules et chiffres, sans espace (`screen` et `refresh` sont réservés) |
| `kind` | `app` (logo), `cmd` (pictogramme) ou `media` (boutons du lecteur, à garder) |
| `icon` | pour `app` : nom d'une icône installée ou chemin d'une image. Pour `cmd` : `music`, `moon`, `code`, `briefcase`, `lock`, `terminal`, `folder`, `globe`, `play` |
| `cmd` | commande shell lancée sur le PC, avec tes droits. Pour en lancer plusieurs : `code & firefox &` (avec `;`, chaque app attendrait la fermeture de la précédente) |

Puis applique :
```
./install.sh && IpadStop; IpadDash
```
- Trouver le nom d'une icône : regarde la ligne `Icon=` du fichier `.desktop` dans `/usr/share/applications`.
- App Flatpak : `"cmd": "flatpak run org.exemple.App"`.
- La rangée est prévue pour environ 8 tuiles, « 2e écran » compris.
- La tuile devient **verte** quand le PC a lancé la commande, **rouge** s'il ne répond pas.

Pour un nouveau pictogramme, ajoute un tracé SVG à `ICON` dans `dashboard/app.js`, puis `./install.sh` et relance `IpadDash`.

## Configurer les cartes
Dans `dashboard/config.json`, laisse `null` pour ce que tu n'utilises pas. Exemple complet, **valeurs inventées** :
```json
{
  "secrets_service": "ipad-screen",
  "latitude": 48.8584,
  "longitude": 2.2945,
  "trams": {"stop_ids": [11111, 22222], "lines": ["T1", "T2"]},
  "notion": {"database": "00000000000000000000000000000000",
             "title": "Nom", "date": "Échéance", "status": "État", "done": "Terminé",
             "kind": "Type", "exam": "Examen"},
  "gmail": {"label": "Urgent"},
  "imap": {"name": "Travail", "host": "imap.example.com", "port": 993, "folder": "INBOX/Urgent"},
  "quota_cmd": ["python3", "/chemin/vers/quota.py"],
  "cube_hub": null
}
```
Les mots de passe ne vont **jamais** dans ce fichier, mais dans le trousseau du PC. La valeur est demandée sans s'afficher :
```
secret-tool store --label="iPad Screen" service ipad-screen key notion_token
```

| Carte | Réglage | Secrets à ranger |
|---|---|---|
| Météo ([Open-Meteo](https://open-meteo.com)) | `latitude`, `longitude` | aucun |
| Trams (**réseau TCL de Lyon seulement**, [data.grandlyon.com](https://data.grandlyon.com)) | un `stop_ids` par quai | `grandlyon_user`, `grandlyon_password` |
| Aujourd'hui (Notion) | noms des colonnes : `date` (date), `status` (état), `kind` (sélection) | `notion_token` |
| Mails Gmail | libellé dont les non-lus sont affichés | `gmail_client_id`, `gmail_client_secret`, `gmail_refresh_token` (OAuth, accès `gmail.readonly`) |
| Mails IMAP | dossier affiché en entier | `imap_user`, `imap_password` |
| Claude (quota) | commande de ton choix | aucun |
| Claude (cube) | `cube_hub` : voir [Cube Hub](#cube-hub-facultatif) | aucun |

La commande `quota_cmd` doit afficher deux lignes de cette forme :
```
session : 34 % utilisés, remise à zéro le 23/12 à 18:00
semaine : 58 % utilisés, remise à zéro le 28/12 à 16:00
```
Pour une autre ville ou un autre service, remplace la fonction correspondante dans `dashboard/providers.py` en gardant le même format de sortie.

## Cube Hub (facultatif)
![Cube Hub dans la carte Claude](docs/cube-hub.png)

La carte Claude peut afficher le petit cube de **[Cube Hub](https://github.com/Harlo9/cube-hub)**, un projet de [Harlo9](https://github.com/Harlo9) (licence MIT) : bleu quand Claude Code travaille, orange quand il attend ta réponse, vert quand il a fini, endormi sans session. Elle montre la session active et deux autres au maximum.

L'original est une app macOS. Sous Linux, installe d'abord le **[portage Fedora / GNOME](https://github.com/MaXelDev/cube-hub-fedora)** en suivant son README : il se place dans `~/.app/cube-hub` et se branche à Claude Code.

Indique ensuite son dossier dans `dashboard/config.json`, puis lance `./install.sh` et relance `IpadDash` :
```json
"cube_hub": "~/.app/cube-hub"
```
Sans Cube Hub, laisse `null` : le reste du dashboard fonctionne normalement.

## Comment ça marche
- À la connexion, le PC remplace la page de l'app si elle est ancienne : modifier `index.html`, `style.css` ou `app.js` ne demande pas SSH.
- `iproxy` ouvre un tunnel USB du PC vers l'iPad. L'app n'écoute qu'en local : 5902 pour les données et les boutons, 5901 pour la vidéo.
- **L'iPad n'envoie que l'`id` d'un bouton**, jamais une commande. Le PC n'exécute que ce qui est dans `buttons.json`.
- 2e écran : moniteur virtuel Mutter → H.264 (openh264) → décodeur de l'iPad. Le protocole est décrit en tête de `pc-pipeline/second_screen.py`.

| Dossier | Contenu |
|---|---|
| `dashboard/` | page affichée, sources de données, pont avec l'iPad |
| `pc-pipeline/` | 2e écran et lancement |
| `app/` | app iPad (Objective-C) et installation |
| `shell/` | commandes `IpadDash`, `IpadScreen`, `IpadStop` |

## Dépannage
| Problème | À vérifier |
|---|---|
| « en attente du PC » | `IpadDash` lancé ? iPad déverrouillé et branché ? Journal : `~/.cache/ipaddash.log` |
| 2e écran bloqué sur « Connexion au PC… » | `~/.cache/ipadscreen.log`, et `gst-inspect-1.0 openh264enc` |
| « SSH refusé » | OpenSSH installé ? `IPAD_PW` correct ? |
| L'image saccade ou décroche | essaie un autre câble |
| Un bouton devient vert mais rien ne s'ouvre | teste sa commande dans un terminal |

## Développer
- Aperçu sans iPad : `python3 dashboard/server.py`, puis http://localhost:8080. Tests : `python3 dashboard/test_dashboard.py`.
- Safari 9 ne gère ni `grid`, ni `gap` en flexbox, ni ES6. Un navigateur récent le masque : vérifie avec `app/deploy.sh shot capture.png`, ou sans SSH : `pkill -USR1 -f push_cable.py`, puis `afcclient get ipadscreen-shot.png` (avec `OPENSSL_CONF=tools/legacy-ssl.cnf`).
- Recompiler l'app : [Theos](https://theos.dev) dans `~/theos`, une [chaîne pour Linux](https://github.com/kabiroberai/swift-toolchain-linux), le SDK `iPhoneOS9.3` ([theos/sdks](https://github.com/theos/sdks)), et `app/liblaunch.tbd` copié dans `usr/lib/system/` de ce SDK. `app/deploy.sh` compile alors tout seul.

## Limites connues
- L'installation de l'app sur un iPad neuf avec `app/deploy.sh` a été simulée, mais pas encore refaite sur un vrai iPad.
- L'interface est en français.

## Licence
[MIT](LICENSE). Projet indépendant, sans lien avec Apple, GNOME ou les services cités. Style inspiré de [PhoneBox](https://github.com/ersinkoc/phonebox), cube de [Cube Hub](https://github.com/Harlo9/cube-hub) (MIT, © Harlo9).
