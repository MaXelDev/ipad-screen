#!/usr/bin/env python3
"""Génère app/iPadScreen/Resources/dashboard.html : page autonome (CSS+JS en ligne, drapeau câble) pour l'app native iOS 9."""
import hashlib, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "app", "iPadScreen", "Resources", "dashboard.html")


def build():
    """(page, empreinte) ; la page connaît son empreinte, le PC la remplace si elle est ancienne."""
    html = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    css = open(os.path.join(HERE, "style.css"), encoding="utf-8").read()
    js = open(os.path.join(HERE, "app.js"), encoding="utf-8").read()
    html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + css + "\n</style>")
    html = html.replace('<script src="app.js"></script>',
                        '<script>window.__CABLE__=true;</script>\n<script>\n' + js + '\n</script>')
    tag = hashlib.sha1(html.encode()).hexdigest()[:12]
    return html.replace("window.__CABLE__=true;", 'window.__CABLE__=true;window.__PAGE="%s";' % tag), tag


def main():
    html = build()[0]
    open(os.path.normpath(OUT), "w", encoding="utf-8", newline="\n").write(html)
    print("écrit %s (%d octets)" % (os.path.normpath(OUT), len(html)))


if __name__ == "__main__":
    main()
