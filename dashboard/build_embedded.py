#!/usr/bin/env python3
"""Génère app/iPadScreen/Resources/dashboard.html : page autonome (CSS+JS en ligne, drapeau câble) pour l'app native iOS 9."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "app", "iPadScreen", "Resources", "dashboard.html")


def main():
    html = open(os.path.join(HERE, "index.html")).read()
    css = open(os.path.join(HERE, "style.css")).read()
    js = open(os.path.join(HERE, "app.js")).read()
    html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + css + "\n</style>")
    html = html.replace('<script src="app.js"></script>',
                        '<script>window.__CABLE__=true;</script>\n<script>\n' + js + '\n</script>')
    open(os.path.normpath(OUT), "w").write(html)
    print("écrit %s (%d octets)" % (os.path.normpath(OUT), len(html)))


if __name__ == "__main__":
    main()
