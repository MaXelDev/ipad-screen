<img src="docs/icon.png" width="128" align="right" alt="">

# iPad Screen

Donner une seconde vie à un vieil iPad 2 : un **dashboard** du PC, par le câble USB, sans Mac et sans compte Apple. Sous **Windows** et sous **Fedora / GNOME** (avec en plus un 2e écran tactile). Tout se personnalise à la souris avec **iPad Screen Studio**.

**[Télécharger la dernière version](https://github.com/MaXelDev/ipad-screen/releases/latest)** : `iPadScreen-Setup-….exe` (Windows) ou `ipad-screen-…-linux.tar.gz` (Fedora).

![iPad Screen Studio](docs/studio.png)
*iPad Screen Studio : on glisse les cartes sur l'aperçu, l'iPad suit en direct. Données inventées.*

![Dashboard](docs/dashboard.png)
*Aperçu généré sur PC avec des données inventées. Le rendu sur l'iPad diffère légèrement (police).*

- **Dashboard** : heure, météo, musique en cours (avec commandes et volume), CPU, RAM, température, disque, réseau, et en option trams, tâches Notion, mails urgents, quota Claude et sessions Claude Code avec le cube de [Cube Hub](https://github.com/Harlo9/cube-hub).
- **Boutons** : lancer des apps ou des commandes sur le PC, une ou plusieurs à la fois.
- **[Studio](#ipad-screen-studio)** : pages, cartes, boutons, jeux, thème et services, sans toucher à un fichier.
- **Cartes au choix** : notes à cocher, agenda (.ics), prévisions, compte à rebours, minuteur, actus RSS, photos, courbes, programmes gourmands, volume par app, raccourcis, résultat d'une commande.
- **Grande horloge** plein écran quand le PC est éteint ou débranché, ou en touchant l'heure (3 doigts pour revenir). Sur batterie sans PC : luminosité à 10 %, et veille automatique permise à 20 % de batterie.
- **Batterie de l'iPad** dans la carte Horloge et sur la grande horloge (demande la dernière version de l'app iPad).
- **Jeux** (Windows) : jeux installés avec leur pochette, jeu en cours en plein cadran avec son fond animé, temps de partie et courbes CPU / GPU / température, avec les bruitages dans un onglet.
- **Discord et bruitages** : salon vocal, qui parle, micro et casque, volume de chaque app, sons de Discord, de tes serveurs et les tiens.
- **2e écran (Fedora / GNOME)** : moniteur supplémentaire en 1024×768, jusqu'à 60 images/s, avec le toucher.
- **Tout passe par le câble** : ni Wi-Fi ni serveur exposé.

![Mode gaming](docs/gaming.png)
*Mode gaming sur l'iPad, avec des données inventées.*

| | Windows | Fedora / GNOME |
|---|---|---|
| Dashboard, boutons, musique, volume | oui | oui |
| Température | oui, si le PC la donne à Windows | oui |
| Studio, cartes, thèmes, pages, micro, capture | oui | oui |
| GPU | oui | cartes AMD et Intel récentes |
| Discord, bruitages, volume par app | oui | oui |
| Jeux, raccourcis clavier | oui | non |
| 2e écran tactile | non | oui |

> **Toutes les valeurs du dépôt sont des exemples inventés** (position, identifiants, serveurs). Les tiennes restent hors du dépôt : `%APPDATA%\ipad-screen` (Windows) ou `~/.config/ipad-screen` (Fedora).

## Testé sur
iPad 2 Wi-Fi (`iPad2,1`), iOS 9.3.5, avec Fedora 44 / GNOME 50 (Wayland) et avec Windows 11 (64 bits, processeur et graphique Intel). D'autres iPad 32 bits, distributions ou cartes graphiques peuvent marcher, mais ce n'est pas vérifié. Le 2e écran a besoin de GNOME (Mutter) : il ne marche ni sous KDE ni sous Windows, qui ne sait pas créer d'écran virtuel sans pilote.

## Installation : dans l'ordre
1. [Préparer l'iPad 2](#1-préparer-lipad-2) (une seule fois).
2. Installer la partie PC : [Windows](#2-partie-pc--windows) ou [Fedora](#2-partie-pc--fedora).
3. [Copier l'app sur l'iPad](#3-copier-lapp-sur-lipad) depuis le PC (une seule fois).

### 1. Préparer l'iPad 2
**Le jailbreak se fait à tes risques.** Fais une sauvegarde et n'utilise pas un iPad qui contient des données importantes.

1. **Jailbreak.** Sur iOS 8.0 à 9.3.6 en 32 bits, [Carbon](https://ios.cfw.guide/using-carbon/) se lance depuis Safari, sans compte Apple. Cydia apparaît une fois terminé.
2. **Le rendre permanent (iOS 9.3.5 et 9.3.6).** Dans Cydia, installe l'untether [iocaste](https://github.com/staturnzz/iocaste) comme l'explique le [guide Carbon](https://ios.cfw.guide/using-carbon/), sans quitter Cydia pendant l'installation. Sinon, le jailbreak est à refaire après chaque redémarrage. Jusqu'à iOS 9.3.4, Carbon est déjà permanent.
3. **Dans Cydia, installe** :
   - **OpenSSH**, indispensable pour copier l'app depuis le PC ;
   - **Link Identity Editor** (`ldid`), qui signe l'app.
4. Ensuite, n'utilise jamais « Effacer contenu et réglages » et refuse les mises à jour d'iOS.

### 2. Partie PC : Windows
1. Installe le service USB d'Apple, gratuit : **[Appareils Apple](https://apps.microsoft.com/detail/9np83lwlpz9k)** (Microsoft Store), ou dans un terminal `winget install Apple.AppleMobileDeviceSupport`. Avec l'app du Store, ouvre-la une fois.
2. Télécharge `iPadScreen-Setup-….exe` dans les [releases](https://github.com/MaXelDev/ipad-screen/releases/latest) et lance-le. Pas de droits administrateur, Python est inclus.
3. **L'installateur n'est pas signé** (un certificat coûte cher pour un projet perso) : Windows affiche « Windows a protégé votre ordinateur ». Clique sur **Informations complémentaires**, puis **Exécuter quand même**. Pour vérifier ton fichier, compare `Get-FileHash iPadScreen-Setup-….exe` (PowerShell) avec l'empreinte SHA-256 écrite dans la release.

Tout s'installe dans `%LOCALAPPDATA%\ipad-screen`. Tes réglages sont dans `%APPDATA%\ipad-screen` et survivent aux mises à jour. Désinstallation : Paramètres > Applications.

### 2. Partie PC : Fedora
```
sudo dnf install usbmuxd libusbmuxd-utils sshpass libsecret playerctl wireplumber \
  python3-gobject python3-pillow python3-psutil pipewire-gstreamer \
  gstreamer1-plugins-base gstreamer1-plugins-bad-free gstreamer1-plugin-openh264
```
`gstreamer1-plugin-openh264` vient du dépôt `fedora-cisco-openh264`. Télécharge ensuite `ipad-screen-…-linux.tar.gz` dans les [releases](https://github.com/MaXelDev/ipad-screen/releases/latest) :
```
tar xf ipad-screen-*-linux.tar.gz && cd ipad-screen-*/
./install.sh
echo 'source ~/.app/ipad-screen/shell/ipad.sh' >> ~/.bashrc    # ou ~/.zshrc
```
Ouvre ensuite un nouveau terminal. **iPad Screen Studio** apparaît dans les applications. L'archive de la release contient déjà le Studio compilé ; depuis le dépôt git, `install.sh` le compile lui-même s'il trouve Rust (`sudo dnf install cargo`), ou s'en passe avec `./install.sh --sans-studio`.

Tu avais une version avant la 1.2 ? Tes `config.json` et `buttons.json` sont recopiés tout seuls dans `~/.config/ipad-screen`.

### 3. Copier l'app sur l'iPad
Branche l'iPad, déverrouille-le et touche « Se fier ». L'app est fournie déjà compilée (`app/prebuilt/`) : pas besoin de Mac ni de Theos.

**Windows** : **iPad Screen Studio** > **Système** > **Installer sur l'iPad** (ou la case proposée à la fin de l'installation). La fenêtre propose d'abord de changer le mot de passe d'OpenSSH, connu de tous (`alpine`) : fais-le. Elle demande ensuite le mot de passe root et copie l'app.

**Fedora** : change le mot de passe, puis copie l'app.
```
export OPENSSL_CONF=$PWD/tools/legacy-ssl.cnf
iproxy 2222:22 &
ssh -p 2222 -oHostKeyAlgorithms=+ssh-rsa -oKexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1 root@127.0.0.1
```
Sur l'iPad : `passwd`, puis `passwd mobile`, puis `exit`. Sur le PC :
```
kill %1
read -rs IPAD_PW && export IPAD_PW     # tape le mot de passe root, rien ne s'affiche
app/deploy.sh
```
Si l'icône **iPadScreen** n'apparaît pas, redémarre l'iPad. Une fois l'app installée, tu peux désinstaller OpenSSH : il ne sert qu'à la mettre à jour.

## Utilisation
### Windows
Ouvre **iPadScreen** sur l'iPad, puis **iPad Screen** dans le menu Démarrer. Rien ne s'affiche sur le PC : tout est sur l'iPad. Le menu Démarrer contient aussi **Arrêter** et **iPad Screen Studio**. L'installateur propose de lancer le dashboard avec Windows.

### Fedora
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

## iPad Screen Studio
L'app de réglages, en Rust, la même sous Windows et Linux. Chaque changement est enregistré tout seul et s'affiche sur l'iPad en moins de deux secondes. `Ctrl+Z` annule.

- **Disposition** : glisse une carte de la liste vers l'iPad pour l'ajouter, dans l'iPad pour la déplacer, hors de l'iPad pour l'enlever. Clique dessus pour sa taille, son titre, sa couleur et ses options. Jusqu'à 9 pages, à partir de 7 modèles ; sur l'iPad, on change de page en glissant le doigt. Une page peut s'ouvrir toute seule quand un jeu se lance.
- **Boutons** : app, site, fichier, musique, volume, micro, capture, raccourci clavier, bruitage, page, commande… et plusieurs actions à la suite. Chaque bouton peut être limité à certaines pages.
- **Jeux** (Windows) : ordre, jeux cachés, ajouts, dossiers, et tes propres images.
- **Bruitages** : ajoute tes `.mp3` et `.wav` (sous Linux : `.ogg`, `.opus` et `.flac` aussi).
- **Thème** : 10 ambiances, toutes les couleurs, coins, transparence, fond d'écran avec flou, pluie, neige, étoiles ou braises, et lumière baissée la nuit.
- **Services** : ville, Discord, Claude, trams, Notion, mails. Les mots de passe vont dans le coffre-fort du système et ne sont jamais réaffichés.
- **Système** : marche, arrêt, démarrage avec le PC, journal, export et import (le même fichier marche sous Windows et Linux), 15 sauvegardes automatiques.

![Thèmes du Studio](docs/studio-theme.png)

Le Studio ne fait qu'écrire trois fichiers, que l'on peut aussi modifier à la main (relus en direct) : `config.json`, `buttons.json` et `layout.json`. Leur format est décrit en tête de `dashboard/layout.py` et plus bas.

## Discord et bruitages
Cartes **Discord**, **Bruitages** et **Volumes** du Studio, ou la page toute prête **Vocal**.

- **Discord** : ouvert ou fermé, en vocal ou non, volume de Discord seul. Pour voir qui est dans le salon et qui parle, et couper micro et casque dans Discord : **Studio** > **Services** > **Relier Discord**, et suis les étapes (2 minutes, gratuit).
- **Bruitages** : corne de brume, ba dum tss, trombone, coin-coin, grillons, applaudissements. Avec Discord relié et en vocal, ils passent par le soundboard de Discord : tout le salon entend, et les sons de tes serveurs apparaissent aussi. Sinon, toi seul entends. Ajoute les tiens (`.mp3`, `.wav`) depuis le Studio, ou dans le dossier `sons` de tes réglages : ceux-là se jouent sur le PC seulement.

## Jeux (Windows)
La carte **Jeux** est là d'office.

- **Mes jeux** : Steam, Minecraft (SKlauncher, Minecraft Launcher, Prism, et [Horizon](https://playhorizon.dev), la version en Rust) et Roblox sont trouvés tout seuls, le dernier joué d'abord. Touche une pochette pour lancer. Pour en ajouter :
```json
"games": [{"name": "Mon jeu", "cmd": "@open D:\\Jeux\\MonJeu\\jeu.exe", "exe": "jeu.exe", "cover": "D:\\Jeux\\MonJeu\\pochette.jpg"}],
"games_folders": ["D:\\Jeux"]
```
  Avec `games_folders`, chaque sous-dossier compte comme un jeu, et les nouveaux apparaissent tout seuls. `"games_first": ["Minecraft"]` garde un jeu en tête de liste.
- **Images** : l'affiche, le fond et le logo de chaque jeu viennent de Steam, d'après son nom ; le fond de Minecraft vient de SKlauncher s'il est installé. Elles restent sur ton PC (`"online_images": false` interdit la recherche). Pour choisir les tiennes, mets-les dans `%APPDATA%\ipad-screen\images` : `roblox-fond.jpg`, `roblox-affiche.jpg` ou `roblox-logo.png`.
- **En jeu** : le jeu prend tout le cadran, dès que tu touches sa pochette. Son fond bouge lentement, avec le temps de partie et 5 minutes de courbes (bleu CPU, vert GPU, jaune température). Rien n'est injecté dans les jeux : pas d'images par seconde, mais rien non plus pour gêner un anti-triche.
- **Température** : celle que le PC donne à Windows, en général le processeur. Rouge à partir de 90 °C. `--` si le PC ne la donne pas. La température propre d'une carte NVIDIA ou AMD n'est pas lue.


## Boutons, à la main
Le Studio suffit pour presque tout. Voici ce qu'il écrit dans `buttons.json`, relu dès l'enregistrement.
### Windows
```json
{"id": "steam", "label": "Steam", "kind": "app", "icon": "Steam", "cmd": "@app Steam"},
{"id": "soiree", "label": "Soirée jeu", "kind": "cmd", "icon": "gamepad", "cmd": ["@app Discord", "@app Steam"]}
```
`icon` d'une app : son nom dans le menu Démarrer, ou le chemin d'une image ou d'un `.exe`.

| `cmd` | Effet |
|---|---|
| `@app Nom` | ouvre une app du menu Démarrer |
| `@open adresse` | ouvre un site, un fichier ou un dossier |
| `@media play`, `next`, `prev` | musique en cours |
| `@volume +5`, `-5`, `mute` | volume général ; `@volume Discord.exe -10` (Linux : `@volume Discord -10`) pour une seule app |
| `@mic` | coupe ou rétablit le micro partout (tuile rouge quand il est coupé) |
| `@capture`, `@captures` | capture l'écran dans `Images\Captures iPad Screen` ; ouvre ce dossier |
| `@keys ctrl+shift+m` | raccourci clavier |
| `@sound s-2` | bruitage |
| `@lock` | verrouille le PC |
| autre chose | commande lancée par `cmd.exe` |

Plusieurs commandes : une liste, comme ci-dessus. Les champs `id`, `kind` et `icon` sont décrits dans le tableau suivant.

### Fedora
Tout est dans `~/.config/ipad-screen/buttons.json`. Les commandes `@app`, `@open`, `@media`, `@volume`, `@mic`, `@capture`, `@captures`, `@lock` et `@page` marchent aussi. **Pas besoin de toucher à l'iPad** : le PC lui envoie les boutons et les logos.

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
| `icon` | pour `app` : nom d'une icône installée ou chemin d'une image. Pour `cmd` : `music`, `moon`, `code`, `briefcase`, `lock`, `terminal`, `folder`, `globe`, `play`, `gamepad`, `mic`, `camera`, `record`… (tous visibles dans le Studio) |
| `cmd` | commande shell lancée sur le PC, avec tes droits. Pour en lancer plusieurs : `code & firefox &` (avec `;`, chaque app attendrait la fermeture de la précédente) |

- Trouver le nom d'une icône : regarde la ligne `Icon=` du fichier `.desktop` dans `/usr/share/applications`.
- App Flatpak : `"cmd": "flatpak run org.exemple.App"`.
- La rangée est prévue pour environ 8 tuiles, « 2e écran » compris.
- La tuile devient **verte** quand le PC a lancé la commande, **rouge** s'il ne répond pas.

Pour un nouveau pictogramme, ajoute un tracé SVG à `ICON` dans `dashboard/app.js`, puis relance `./install.sh` et `IpadDash`. Il apparaît aussi dans le Studio.

## Services, à la main
Studio > **Services** fait tout cela. Dans `config.json`, laisse `null` pour ce que tu n'utilises pas. Exemple complet, **valeurs inventées** :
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
Sous Windows, dans PowerShell (rangé dans le Gestionnaire d'identification) :
```
& "$env:LOCALAPPDATA\ipad-screen\runtime\python.exe" "$env:LOCALAPPDATA\ipad-screen\ipad_screen.py" --secret notion_token
```

| Carte | Réglage | Secrets à ranger |
|---|---|---|
| Météo ([Open-Meteo](https://open-meteo.com)) | `latitude`, `longitude` | aucun |
| Trams (**réseau TCL de Lyon seulement**, [data.grandlyon.com](https://data.grandlyon.com)) | un `stop_ids` par quai | `grandlyon_user`, `grandlyon_password` |
| Aujourd'hui (Notion) | noms des colonnes : `date` (date), `status` (état), `kind` (sélection) | `notion_token` |
| Mails Gmail | libellé dont les non-lus sont affichés | `gmail_client_id`, `gmail_client_secret`, `gmail_refresh_token` (OAuth, accès `gmail.readonly`) |
| Mails IMAP | dossier affiché en entier | `imap_user`, `imap_password` |
| Claude (quota) | Windows : case à cocher de l'installateur. Sinon `quota_cmd`, commande de ton choix | aucun |
| Claude (cube) | `cube_hub` : voir [Cube Hub](#cube-hub-facultatif) | aucun |

Sous Windows, les pourcentages viennent de Claude Code lui-même, par sa [« status line »](https://code.claude.com/docs/en/statusline) : ils se mettent à jour quand tu lui parles dans un terminal. Sans réinstaller : `ipad_screen.py --claude` (et `--claude off` pour l'enlever), avec le `python.exe` ci-dessus.

La commande `quota_cmd` doit afficher deux lignes de cette forme :
```
session : 34 % utilisés, remise à zéro le 23/12 à 18:00
semaine : 58 % utilisés, remise à zéro le 28/12 à 16:00
```
Pour une autre ville ou un autre service, remplace la fonction correspondante dans `dashboard/providers.py` en gardant le même format de sortie.

## Cube Hub (facultatif)
![Cube Hub dans la carte Claude](docs/cube-hub.png)

La carte Claude peut afficher le petit cube de **[Cube Hub](https://github.com/Harlo9/cube-hub)**, un projet de [Harlo9](https://github.com/Harlo9) (licence MIT) : bleu quand Claude Code travaille, orange quand il attend ta réponse, vert quand il a fini, endormi sans session. Elle montre la session active et deux autres au maximum.

L'original est une app macOS. Sous Linux, installe d'abord le **[portage Fedora / GNOME](https://github.com/MaXelDev/cube-hub)** en suivant son README : il se place dans `~/.app/cube-hub` et se branche à Claude Code. Sous Windows, prends la [version Windows](https://github.com/MaXelDev/cube-hub/releases) et indique `"~/AppData/Local/cube-hub"`.

Indique ensuite son dossier dans le Studio (**Services** > Claude Code), ou dans `config.json` :
```json
"cube_hub": "~/.app/cube-hub"
```
Sans Cube Hub, laisse `null` : le reste du dashboard fonctionne normalement.

## Comment ça marche
- À la connexion, le PC remplace la page de l'app si elle est ancienne : modifier `index.html`, `style.css` ou `app.js` ne demande pas SSH.
- `iproxy` ouvre un tunnel USB du PC vers l'iPad (sous Windows : `usbmux.py`, qui parle au service d'Apple). L'app n'écoute qu'en local : 5902 pour les données et les boutons, 5901 pour la vidéo.
- Le Studio se branche au dashboard comme un deuxième iPad, en local, avec un jeton que seul ton compte peut lire. Une carte absente de toutes les pages n'est jamais calculée.
- **L'iPad n'envoie que l'`id` d'un bouton**, jamais une commande. Le PC n'exécute que ce qui est dans `buttons.json`.
- 2e écran : moniteur virtuel Mutter → H.264 (openh264) → décodeur de l'iPad. Le protocole est décrit en tête de `pc-pipeline/second_screen.py`.

| Dossier | Contenu |
|---|---|
| `dashboard/` | page affichée, sources de données, pont avec l'iPad |
| `pc-pipeline/` | 2e écran et lancement |
| `app/` | app iPad (Objective-C) et installation |
| `studio/` | iPad Screen Studio (Rust, egui) |
| `shell/` | commandes `IpadDash`, `IpadScreen`, `IpadStop` |

## Dépannage
| Problème | À vérifier |
|---|---|
| Windows : rien sur l'iPad | app ouverte ? Service « Apple Mobile Device Service » ou app Appareils Apple lancés ? Journal : `%APPDATA%\ipad-screen\ipaddash.log` |
| Windows : capture refusée (tuile rouge) | le jeu est en plein écran exclusif : passe-le en « plein écran fenêtré » |
| « en attente du PC » | `IpadDash` lancé ? iPad déverrouillé et branché ? Journal : `~/.cache/ipaddash.log` |
| 2e écran bloqué sur « Connexion au PC… » | `~/.cache/ipadscreen.log`, et `gst-inspect-1.0 openh264enc` |
| « SSH refusé » | OpenSSH installé ? `IPAD_PW` correct ? |
| L'image saccade ou décroche | essaie un autre câble |
| Un bouton devient vert mais rien ne s'ouvre | teste sa commande dans un terminal |

## Développer
- Aperçu sans iPad : `python3 dashboard/server.py`, puis http://localhost:8080. Tests : `python3 dashboard/test_dashboard.py`.
- Safari 9 ne gère ni `grid`, ni `gap` en flexbox, ni ES6. Un navigateur récent le masque : vérifie avec `app/deploy.sh shot capture.png`, ou sans SSH : `pkill -USR1 -f push_cable.py`, puis `afcclient get ipadscreen-shot.png` (avec `OPENSSL_CONF=tools/legacy-ssl.cnf`).
- Recompiler l'app : [Theos](https://theos.dev) dans `~/theos`, une [chaîne pour Linux](https://github.com/kabiroberai/swift-toolchain-linux), le SDK `iPhoneOS9.3` ([theos/sdks](https://github.com/theos/sdks)), et `app/liblaunch.tbd` copié dans `usr/lib/system/` de ce SDK. `app/deploy.sh` compile alors tout seul.

- Windows : `python -m venv windows\.venv`, puis `windows\.venv\Scripts\pip install -r windows\requirements.txt`. Lancement : `windows\ipad_screen.py`. Tests : `dashboard\test_dashboard.py` et `dashboard\test_win.py`. Fichiers de release : `windows\tools\build_installer.py 1.2.0` (il faut aussi [Rust](https://rustup.rs) et Inno Setup 6).
- Studio : `cd studio && cargo run`. Sous Fedora : `sudo dnf install cargo` d'abord ; `cargo build --release` crée `target/release/ipad-studio` (environ 8 Mo). Tests, avec de vrais clics simulés : `cargo test`. Captures de chaque écran : `IPAD_STUDIO_SHOTS=dossier cargo test pictures`.
- À chaque envoi sur GitHub, tout est compilé et testé dans un conteneur Fedora (`.github/workflows/fedora.yml`), qui garde aussi l'archive Linux prête à installer.

## Limites connues
- Copie de l'app sur l'iPad depuis Windows : le tunnel USB et l'archive sont testés, mais pas encore une copie complète sur un vrai iPad.
- L'installation de l'app sur un iPad neuf avec `app/deploy.sh` a été simulée, mais pas encore refaite sur un vrai iPad.
- L'interface est en français.

## Licence
[MIT](LICENSE). Projet indépendant, sans lien avec Apple, GNOME ou les services cités. Style inspiré de [PhoneBox](https://github.com/ersinkoc/phonebox), cube de [Cube Hub](https://github.com/Harlo9/cube-hub) (MIT, © Harlo9).
- Logo : `app/icon/icon.svg` et `icon-small.svg` (tailles de 40 pixels et moins). Les `.png` et `windows/icon.ico` en sont tirés.
