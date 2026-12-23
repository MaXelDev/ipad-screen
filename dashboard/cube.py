"""Cube Hub (facultatif) : ce que font les sessions Claude Code, lu dans ~/.cube-widget (lecture seule).
config.json : "cube_hub" = dossier de Cube Hub (images et module `cubehub`), ou null."""
import base64, io, json, os, sys, time
import providers

ROOT = os.path.expanduser(providers.CFG.get("cube_hub") or "")
if ROOT:
    sys.path.append(ROOT)
    try:
        from cubehub import constants as C, sessions as S
    except Exception as e:          # Cube Hub supprimé, déplacé ou modifié : le reste du dashboard continue
        print("Cube Hub introuvable, cube désactivé :", type(e).__name__); ROOT = ""

_tok = {}       # transcript -> (taille, jetons)


def _tokens(path):
    try: size = os.path.getsize(path)
    except (OSError, TypeError): return None
    old = _tok.get(path)
    if not old or old[0] != size:
        _tok[path] = (size, S.read_context_tokens(path, size) or (old[1] if old else None))
    return _tok[path][1]


def pick(files, now):
    """Session active = dernier message envoyé ; ensuite celles qui attendent, puis les plus récentes."""
    files = [f for f in files if isinstance(f, dict) and isinstance(f.get("sessionID"), str) and S._is_alive(f, now)]
    if not files: return None, []
    at = lambda f, k: S.parse_date(f.get(k)) or 0
    active = max(files, key=lambda f: (at(f, "lastPromptAt"), at(f, "updatedAt")))
    rest = sorted((f for f in files if f is not active), key=lambda f: (f.get("status") != "waiting", -at(f, "statusChangedAt")))
    return active, rest


def state():
    if not ROOT: return providers.OFF
    now, files, d = time.time(), [], C.sessions_directory()
    for n in os.listdir(d) if d.is_dir() else []:
        try:
            if n.endswith(".json"): files.append(json.loads((d / n).read_text(encoding="utf-8")))
        except (OSError, ValueError): pass          # fichier en cours d'écriture : prochain passage
    f, rest = pick(files, now)
    if not f: return {"status": "asleep", "name": "Cube Hub", "label": "aucune session", "sub": "", "others": []}
    s, t = S.Session.from_snapshot(S.Snapshot(f)), _tokens(f.get("transcriptPath"))
    others = [S.Session.from_snapshot(S.Snapshot(o)) for o in rest]
    return {"status": s.status, "name": s.project_name, "label": C.LONG_LABEL[s.status],
            "sub": S.format_duration(s.started_at, now) + (" · " + S.format_tokens(t) if t else ""),
            "others": [{"name": o.project_name, "status": o.status, "label": C.SHORT_LABEL[o.status]} for o in others[:2]]}


def sprite(h=72):
    """Une bande d'images : 21 de travail (bleu), attente (orange), terminé (vert), endormi."""
    if not ROOT: return providers.OFF
    from PIL import Image
    card = C.FRAMES_DIR / "card"
    find = lambda p, n: next((card / p).glob("%02d_*.png" % n))
    ims = [Image.open(p).convert("RGBA") for p in [find("blue/Travail", n) for n in range(1, 22)] +
           [find("orange/Travail", 1), find("green/Travail", 1), find("blue/Sommeil", 10)]]
    w = round(ims[0].width * h / ims[0].height)
    out = Image.new("RGBA", (w * len(ims), h))
    for i, im in enumerate(ims): out.paste(im.resize((w, h), Image.LANCZOS), (i * w, 0))
    b = io.BytesIO(); out.save(b, "PNG", optimize=True)
    ms = [C.Cube.blink_frame_ms if n in C.Cube.working_blink_frames else
          C.Cube.working_long_frames_ms.get(n, C.Cube.working_frame_ms) for n in range(1, 22)]
    return {"uri": "data:image/png;base64," + base64.b64encode(b.getvalue()).decode(), "w": w, "ms": ms}
