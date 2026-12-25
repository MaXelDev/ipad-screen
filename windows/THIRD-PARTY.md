# Logiciels tiers fournis dans l'installateur Windows

| Logiciel | Licence |
|---|---|
| [Python](https://www.python.org) | PSF (`runtime/LICENSE.txt`) |
| [Pillow](https://python-pillow.github.io) | MIT-CMU |
| [psutil](https://github.com/giampaolo/psutil), [pywin32-ctypes](https://github.com/enthought/pywin32-ctypes) | BSD |
| [keyring](https://github.com/jaraco/keyring), jaraco.*, more-itertools, [comtypes](https://github.com/enthought/comtypes), [pycaw](https://github.com/AndreMiras/pycaw), [PyWinRT](https://github.com/pywinrt/pywinrt) | MIT |
| typing_extensions | PSF |
| [egui / eframe](https://github.com/emilk/egui) et les autres bibliothèques Rust d'iPad Screen Studio | MIT, Apache-2.0, BSD, ISC, Zlib, BSL-1.0, Unicode-3.0 |
| Polices d'egui (Ubuntu, Noto Emoji, Hack) | Ubuntu Font Licence, OFL-1.1, MIT |

Le texte de chaque licence est dans `runtime/Lib/site-packages/*.dist-info`. Le service USB d'Apple n'est pas fourni. Liste exacte des bibliothèques Rust : `studio/Cargo.lock` dans le dépôt (`cargo metadata` donne la licence de chacune).
