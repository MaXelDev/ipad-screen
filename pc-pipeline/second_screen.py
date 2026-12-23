#!/usr/bin/env python3
"""2e écran : moniteur virtuel GNOME -> H.264 -> câble -> app iPadScreen, et toucher iPad -> GNOME.
Lancé par la tuile « 2e écran » (via push_cable.py) ; le moniteur et ses fenêtres
restent quand l'iPad quitte ce mode, et la vidéo reprend au retour. Arrêt : IpadScreenOff, IpadStop ou GNOME.
  --wait : attend que l'app passe en mode 2e écran (lancement à la main).

PC -> iPad : [longueur u32][type u8][données]   1 = avcC (SPS/PPS), 2 = image, 3 = image clé (AVCC)
iPad -> PC : 6 octets [type u8][doigt u8][x u16][y u16]   0 posé, 1 bougé, 2 levé, 8 = image clé svp, 9 = image reçue
"""
import collections, fcntl, os, signal, socket, struct, subprocess, sys, threading, time
import gi
gi.require_version("Gst", "1.0"); gi.require_version("GstVideo", "1.0")
from gi.repository import Gio, GLib, GLibUnix, Gst, GstVideo

PORT, W, H, FPS, KBPS = 5901, 1024, 768, 60, 12000
MAX_INFLIGHT = 3        # images envoyées mais pas encore reçues : au-delà on saute, sinon le retard s'accumule
SC, RD = "org.gnome.Mutter.ScreenCast", "org.gnome.Mutter.RemoteDesktop"


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


class Monitor:
    """Moniteur virtuel lié à une session RemoteDesktop (nécessaire pour injecter le toucher)."""
    def __init__(self, on_node, on_closed):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.rd = self.call(RD, "/org/gnome/Mutter/RemoteDesktop", RD, "CreateSession", None, "(o)")[0]
        sid = self.call(RD, self.rd, "org.freedesktop.DBus.Properties", "Get",
                        GLib.Variant("(ss)", (RD + ".Session", "SessionId")), "(v)")[0]
        sc = self.call(SC, "/org/gnome/Mutter/ScreenCast", SC, "CreateSession",
                       GLib.Variant("(a{sv})", ({"remote-desktop-session-id": GLib.Variant("s", sid)},)), "(o)")[0]
        self.stream = self.call(SC, sc, SC + ".Session", "RecordVirtual",
                                GLib.Variant("(a{sv})", ({"cursor-mode": GLib.Variant("u", 1)},)), "(o)")[0]
        self.bus.signal_subscribe(SC, SC + ".Stream", "PipeWireStreamAdded", self.stream, None,
                                  Gio.DBusSignalFlags.NONE, lambda *a: on_node(a[5][0]))
        self.bus.signal_subscribe(RD, RD + ".Session", "Closed", self.rd, None,
                                  Gio.DBusSignalFlags.NONE, lambda *a: on_closed("arrêté depuis GNOME"))
        self.call(RD, self.rd, RD + ".Session", "Start")

    def call(self, dest, path, iface, method, args=None, reply="()"):
        return self.bus.call_sync(dest, path, iface, method, args, GLib.VariantType(reply), 0, 5000, None)

    def touch(self, kind, slot, x, y):
        if kind == 2: name, args = "NotifyTouchUp", GLib.Variant("(u)", (slot,))
        else: name, args = ("NotifyTouchDown", "NotifyTouchMotion")[kind], GLib.Variant("(sudd)", (self.stream, slot, x, y))
        self.bus.call(RD, self.rd, RD + ".Session", name, args, None, 0, 1000, None, self.touch_done)

    def touch_done(self, bus, res):
        try: bus.call_finish(res)
        except GLib.Error as e: log("toucher refusé :", e.message)


class Streamer:
    def __init__(self, sock):
        self.sock, self.loop, self.lock = sock, GLib.MainLoop(), threading.Lock()
        self.sent = self.acked = self.skipped = 0
        self.times, self.lat = collections.deque(), []
        self.config = self.pipe = None
        self.monitor = Monitor(self.start, self.stop)

    def start(self, node):
        self.pipe = Gst.parse_launch(
            # keepalive : écran immobile -> l'image est renvoyée et sa netteté remonte ; rattrape aussi une image sautée
            f"pipewiresrc path={node} do-timestamp=true keepalive-time=200 ! "
            f"video/x-raw,width={W},height={H},max-framerate={FPS}/1 ! videoconvert name=conv n-threads=2 ! video/x-raw,format=I420,colorimetry=bt601 ! "
            f"openh264enc name=enc usage-type=screen complexity=low rate-control=bitrate bitrate={KBPS * 1000} "
            f"max-bitrate={KBPS * 1500} gop-size=100000 multi-thread=4 ! "
            "h264parse ! video/x-h264,stream-format=avc,alignment=au ! appsink name=out sync=false emit-signals=true")
        self.pipe.get_by_name("conv").get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, self.gate)
        self.pipe.get_by_name("out").connect("new-sample", self.on_sample)
        bus = self.pipe.get_bus(); bus.add_signal_watch()
        bus.connect("message::error", lambda b, m: self.stop("erreur vidéo : " + m.parse_error()[0].message))
        self.pipe.set_state(Gst.State.PLAYING)
        # GNOME ne crée l'écran tactile qu'au premier toucher, qui est perdu : on le dépense ici, dans un coin vide
        self.monitor.touch(0, 0, W - 1, H - 1); self.monitor.touch(2, 0, 0, 0)

    def gate(self, pad, info):
        if not self.sock: return Gst.PadProbeReturn.DROP      # iPad sur le dashboard : ne rien encoder
        if self.sent - self.acked >= MAX_INFLIGHT:
            self.skipped += 1; return Gst.PadProbeReturn.DROP
        return Gst.PadProbeReturn.OK

    def packet(self, kind, data): self.sock.sendall(struct.pack(">IB", len(data), kind) + data)

    def on_sample(self, sink):
        s = sink.emit("pull-sample"); b = s.get_buffer()
        cfg = s.get_caps().get_structure(0).get_value("codec_data")
        cfg = cfg.extract_dup(0, cfg.get_size())
        with self.lock:
            if not self.sock: return Gst.FlowReturn.OK
            try:
                if cfg != self.config: self.config = cfg; self.packet(1, cfg)
                self.sent += 1; self.times.append(time.monotonic())
                self.packet(2 if b.has_flags(Gst.BufferFlags.DELTA_UNIT) else 3, b.extract_dup(0, b.get_size()))
            except OSError: pass            # le lecteur voit aussi la coupure et attend le retour de l'iPad
        return Gst.FlowReturn.OK

    def key_frame(self):
        if self.pipe:
            self.pipe.get_by_name("enc").get_static_pad("src").send_event(
                GstVideo.video_event_new_upstream_force_key_unit(Gst.CLOCK_TIME_NONE, True, 0))

    def reader(self):
        while True:
            self.serve(self.sock)
            log("l'iPad a quitté le 2e écran, le moniteur reste")
            old = self.sock
            try: old.shutdown(socket.SHUT_RDWR)     # débloque un envoi en cours, qui tient le verrou
            except OSError: pass
            with self.lock: self.sock = None
            old.close()
            sock = connect(True)
            with self.lock:                         # l'app a tout oublié : renvoyer la config et une image clé
                self.config, self.sent, self.acked = None, 0, 0
                self.times.clear(); self.sock = sock
            self.key_frame(); log("l'iPad est revenu")

    def serve(self, sock):
        """Lit le toucher et les accusés jusqu'à la coupure, puis relève les doigts encore posés."""
        f, down = sock.makefile("rb"), set()
        while True:
            try: m = f.read(6)
            except OSError: m = b""
            if len(m) < 6: break
            kind, slot, x, y = struct.unpack(">BBHH", m)
            if kind <= 2:
                (down.discard if kind == 2 else down.add)(slot)
                self.monitor.touch(kind, slot, x * (W - 1) / 65535, y * (H - 1) / 65535)
            elif kind == 9 and self.times:
                self.lat.append(time.monotonic() - self.times.popleft()); self.acked += 1
            elif kind == 8: self.key_frame()
        for slot in down: self.monitor.touch(2, slot, 0, 0)

    def report(self):
        l, self.lat = sorted(self.lat), []
        if len(l) > 50:
            log(f"{len(l) / 5:.0f} i/s, câble {l[len(l) // 2] * 1000:.0f} ms (95 % < {l[len(l) * 95 // 100] * 1000:.0f}), sautées {self.skipped}")
        self.skipped = 0
        return True

    def stop(self, why):
        log(why); self.loop.quit()

    def run(self):
        threading.Thread(target=self.reader, daemon=True).start()
        GLib.timeout_add(5000, self.report)
        for sig in (signal.SIGINT, signal.SIGTERM): GLibUnix.signal_add(0, sig, lambda: self.stop("arrêt demandé"))
        log("2e écran démarré"); self.loop.run()
        if self.pipe: self.pipe.set_state(Gst.State.NULL)   # Mutter retire le moniteur quand ce processus se termine


def connect(wait):
    """iproxy accepte toujours ; si l'app n'est pas en mode 2e écran elle referme aussitôt."""
    end = time.time() + 10
    while wait or time.time() < end:
        try:
            s = socket.create_connection(("127.0.0.1", PORT), timeout=.6)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if s.recv(1) == b"R": s.settimeout(None); return s      # l'app dit « prêt »
            s.close()
        except OSError: pass
        time.sleep(.3)
    raise TimeoutError("l'app n'est pas en mode 2e écran")


def main():
    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ipad-second-screen.lock"), "w")
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: sys.exit("déjà lancé")      # il attend le retour de l'iPad et reprend tout seul
    try: os.ftruncate(1, 0)                     # journal neuf ; ouvert en ajout, un « déjà lancé » ne l'efface pas
    except OSError: pass
    Gst.init(None)
    proxy = None if "--no-proxy" in sys.argv else subprocess.Popen(
        ["iproxy", f"{PORT}:{PORT}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    try:
        sock = connect("--wait" in sys.argv)
        Streamer(sock).run()
    except Exception as e: log("échec :", e)
    finally:
        if proxy: proxy.terminate()
        sys.stdout.flush(); os._exit(0)      # threads GStreamer/lecteur encore vivants : ne pas passer par la finalisation Python


if __name__ == "__main__":
    main()
