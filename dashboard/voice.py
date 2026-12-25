"""Effets vocaux en direct (Windows) : vrai micro -> effet -> micro virtuel VB-CABLE, que Discord et les jeux écoutent.
Pendant un effet, le micro virtuel devient le micro par défaut de Windows ; l'ancien est remis à l'arrêt.
Sans VB-CABLE, seul « M'écouter » marche : 3 secondes enregistrées en mémoire, rejouées avec l'effet."""
import collections, json, os, threading
import numpy as np
import win

RATE, BLOCK = 48000, 480                                   # 10 ms
SAVED = os.path.join(win.DATA, "micro.json")               # micro par défaut à remettre, même après un plantage


# ---- Effets : chaque bloc mono (float) entre, un bloc de même taille sort ----
class Pitch:
    """Change la hauteur : deux têtes de lecture glissent dans les 40 dernières ms et se relaient en fondu."""
    def __init__(self, ratio, size=2048): self.r, self.w, self.p, self.h = ratio, size, 0.0, np.zeros(size + 2)

    def __call__(self, x):
        n = len(x); buf = np.concatenate((self.h, x)); at = np.arange(n) + len(self.h)
        ph = (self.p + np.arange(1, n + 1) * (1 - self.r) / self.w) % 1; self.p = ph[-1]
        out = np.zeros(n)
        for q in (ph, (ph + .5) % 1):
            pos = at - q * self.w; i = np.floor(pos).astype(int); f = pos - i
            out += (buf[i] * (1 - f) + buf[np.minimum(i + 1, len(buf) - 1)] * f) * np.sin(np.pi * q) ** 2
        self.h = buf[-len(self.h):]; return out


class Echo:
    """Retards avec réinjection (chaque retard dépasse un bloc)."""
    def __init__(self, delays, feedback, mix): self.d = [np.zeros(d) for d in delays]; self.f, self.m = feedback, mix

    def __call__(self, x):
        wet = np.zeros(len(x))
        for k, d in enumerate(self.d):
            y = d[:len(x)]; wet += y; self.d[k] = np.concatenate((d[len(x):], x + y * self.f))
        return x + wet * self.m / len(self.d)


class Ring:
    def __init__(self, hz, mix=1.0): self.s, self.m, self.t = 2 * np.pi * hz / RATE, mix, 0

    def __call__(self, x):
        c = np.sin((self.t + np.arange(len(x))) * self.s); self.t += len(x)
        return x * (1 - self.m) + x * c * self.m * 1.5


class Radio:
    """Bande étroite de talkie-walkie, saturée, avec un souffle quand on parle."""
    def __init__(self):
        t = np.arange(-100, 101); low = lambda f: 2 * f / RATE * np.sinc(2 * f / RATE * t)
        self.k = np.fft.rfft((low(3000) - low(400)) * np.hamming(201), 1024); self.h = np.zeros(200); self.r = np.random.default_rng()

    def __call__(self, x):
        b = np.concatenate((self.h, x)); self.h = b[-200:]
        y = np.fft.irfft(np.fft.rfft(b, 1024) * self.k, 1024)[200:200 + len(x)]; level = np.sqrt(np.mean(y * y))
        return np.tanh(y * 6) * .5 + self.r.normal(0, 1, len(x)) * min(.02, level * .3)


class Mix:
    def __init__(self, *parts): self.p = parts
    def __call__(self, x): return sum(f(x) * g for f, g in self.p)


class Chain:
    def __init__(self, *parts): self.p = parts
    def __call__(self, x):
        for f in self.p: x = f(x)
        return x


EFFECTS = {
    "grave": ("Grave", lambda: Pitch(.78)),
    "demon": ("Démon", lambda: Chain(Mix((Pitch(.55), .8), (Pitch(.72), .5)), lambda x: np.tanh(x * 2.5) * .6, Echo((1801, 2903), .35, .5))),
    "helium": ("Hélium", lambda: Pitch(1.6)),
    "robot": ("Robot", lambda: Chain(Ring(55), Echo((481, 613), .6, .9))),
    "radio": ("Talkie", Radio),
    "echo": ("Écho", lambda: Echo((14400,), .45, .6)),
    "cave": ("Caverne", lambda: Echo((1499, 2203, 3301, 4801), .72, 1.1)),
    "alien": ("Alien", lambda: Chain(Pitch(1.25), Ring(220, .6))),
}
MENU = [{"id": "v-" + k, "label": v[0]} for k, v in EFFECTS.items()]
ACTIONS = {**{"v-" + k: "@voice " + k for k in EFFECTS}, "v-test": "@voice test"}


def render(x, effect):
    """Applique un effet à un enregistrement entier, bloc par bloc comme en direct."""
    f = EFFECTS[effect][1](); x = x[:len(x) // BLOCK * BLOCK]
    return np.clip(np.concatenate([f(b) for b in x.reshape(-1, BLOCK)]), -1, 1).astype("float32")


# ---- Appareils ----
def _devices():
    """(micro réel, entrée du câble virtuel ou None), numéros PortAudio."""
    import sounddevice as sd
    sd._terminate(); sd._initialize()                      # relit les appareils (casque branché, câble installé)
    api = next(i for i, a in enumerate(sd.query_hostapis()) if "WASAPI" in a["name"])
    dev = [(i, d) for i, d in enumerate(sd.query_devices()) if d["hostapi"] == api]
    mics = [i for i, d in dev if d["max_input_channels"] and not d["name"].startswith("CABLE Output")]
    first = sd.query_hostapis(api)["default_input_device"]
    if not mics: raise OSError("aucun micro")
    return first if first in mics else mics[0], next((i for i, d in dev if d["max_output_channels"] and d["name"].startswith("CABLE In")), None)


def _cable_id():
    from pycaw.pycaw import AudioUtilities
    return next((d.id for d in AudioUtilities.GetAllDevices() if (d.FriendlyName or "").startswith("CABLE Output") and int(d.state.value) == 1), None)


def _set_default(ids):
    from pycaw.constants import ERole
    from pycaw.pycaw import AudioUtilities
    for role, dev in ids.items(): AudioUtilities.SetDefaultDevice(dev, [ERole(int(role))])


def restore():
    """Remet le micro par défaut d'avant l'effet."""
    try:
        with open(SAVED, encoding="utf-8") as f: ids = json.load(f)
    except (OSError, ValueError): return
    try: _set_default(ids)
    except Exception as e: print("micro par défaut non remis :", type(e).__name__); return
    os.remove(SAVED)


def _take_default(cable):
    from pycaw.pycaw import AudioUtilities
    e = AudioUtilities.GetDeviceEnumerator()
    ids = {str(r): e.GetDefaultAudioEndpoint(1, r).GetId() for r in (0, 1, 2)}
    os.makedirs(win.DATA, exist_ok=True)
    with open(SAVED, "w", encoding="utf-8") as f: json.dump(ids, f)
    _set_default({r: cable for r in ids})


# ---- Moteur ----
class Live:
    def __init__(self, mic, cable, effect):
        import sounddevice as sd
        self.fx, self.q, self.ready = EFFECTS[effect][1](), collections.deque(maxlen=8), False
        o = dict(samplerate=RATE, blocksize=BLOCK, channels=1, dtype="float32", latency="low",
                 extra_settings=sd.WasapiSettings(auto_convert=True))
        self.streams = [sd.InputStream(device=mic, callback=self.hear, **o), sd.OutputStream(device=cable, callback=self.say, **o)]
        for s in self.streams: s.start()

    def hear(self, data, n, t, status): self.q.append(np.clip(self.fx(data[:, 0].astype(float)), -1, 1))

    def say(self, out, n, t, status):
        if not self.ready: self.ready = len(self.q) >= 3   # petite réserve contre les coupures
        if self.ready and self.q: out[:, 0] = self.q.popleft()
        else: out[:] = 0; self.ready = False

    def stop(self):
        for s in self.streams: s.close()


_live, _lock = None, threading.Lock()
state = {"effect": None, "live": False, "cable": False, "test": ""}
changed = lambda: None


def _set(**kw):
    global state
    state = {**state, **kw}; changed()


def stop():
    global _live
    with _lock:
        if _live: _live.stop(); _live = None
        restore(); _set(effect=None, live=False)


def _choose(effect):
    global _live
    if effect == state["effect"]: stop(); return True      # deuxième appui : voix normale
    with _lock:
        if _live: _live.fx = EFFECTS[effect][1](); _set(effect=effect); return True
        mic, out = _devices(); cable = out is not None and _cable_id()
        if cable:
            _live = Live(mic, out, effect)
            try: _take_default(cable)
            except Exception: _live.stop(); _live = None; restore(); raise
        _set(effect=effect, live=bool(cable), cable=bool(cable))
    return True


def _test():
    import sounddevice as sd
    try:
        with _lock:
            mic = _devices()[0] if not _live else _live.streams[0].device
            o = dict(samplerate=RATE, extra_settings=sd.WasapiSettings(auto_convert=True))
            api = next(a for a in sd.query_hostapis() if "WASAPI" in a["name"])
            _set(test="rec"); x = sd.rec(RATE * 3, channels=1, device=mic, blocking=True, **o)[:, 0].astype(float)
            _set(test="play"); sd.play(render(x, state["effect"]) if state["effect"] else x, device=api["default_output_device"], blocking=True, **o)
    except Exception as e: print("essai de voix :", type(e).__name__, e)
    _set(test="")


def run(what):
    if what == "test":
        if not state["test"]: threading.Thread(target=_test, daemon=True).start()
        return True
    return _choose(what) if what in EFFECTS else False


def start(on_change):
    """Au lancement du dashboard : réparer un arrêt brutal, puis regarder si le câble virtuel est là."""
    global changed
    changed = on_change; restore()
    try: _set(cable=_devices()[1] is not None)
    except Exception as e: print("audio :", type(e).__name__, e)
