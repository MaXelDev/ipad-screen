"""Connexion à un port de l'iPad par le câble, sans iproxy : on parle au service USB d'Apple
(« Apple Mobile Device Service » sous Windows, usbmuxd sous Linux). python usbmux.py = liste des appareils."""
import os, plistlib, socket, struct, sys

ERRORS = {2: "appareil débranché", 3: "app fermée sur l'iPad", 5: "service USB d'Apple trop ancien"}


class MuxError(OSError): pass


def _service():
    try:
        if os.name == "nt": return socket.create_connection(("127.0.0.1", 27015), timeout=5)
        s = socket.socket(socket.AF_UNIX); s.settimeout(5); s.connect("/var/run/usbmuxd"); return s
    except OSError:
        raise MuxError("service USB d'Apple absent ou arrêté") from None


def _read(s, n):
    b = b""
    while len(b) < n:
        d = s.recv(n - len(b))
        if not d: raise MuxError("le service USB d'Apple a coupé")
        b += d
    return b


def _ask(s, kind, **args):
    body = plistlib.dumps(dict(MessageType=kind, ClientVersionString="ipad-screen", ProgName="ipad-screen",
                               kLibUSBMuxVersion=3, **args))
    s.sendall(struct.pack("<IIII", 16 + len(body), 1, 8, 1) + body)      # taille, version, plist, étiquette
    size = struct.unpack("<IIII", _read(s, 16))[0]
    return plistlib.loads(_read(s, size - 16))


def devices():
    """Appareils branchés par câble (ceux du Wi-Fi sont ignorés)."""
    with _service() as s:
        found = _ask(s, "ListDevices").get("DeviceList", [])
    return [d for d in found if d.get("Properties", {}).get("ConnectionType") == "USB"]


def connect(port):
    """Socket reliée au port de l'iPad : essaie chaque appareil branché, garde le premier où l'app répond."""
    found = devices()
    if not found: raise MuxError("aucun iPad branché")
    for d in found:
        s = _service()
        try:
            n = _ask(s, "Connect", DeviceID=d["DeviceID"], PortNumber=socket.htons(port)).get("Number", -1)
            if n == 0: s.settimeout(None); return s
        except BaseException: s.close(); raise
        s.close()
    raise MuxError(ERRORS.get(n, "refus du service USB (%s)" % n))


if __name__ == "__main__":
    for d in devices(): print(d["DeviceID"], hex(d["Properties"].get("ProductID", 0)))
    if len(sys.argv) > 1: print(connect(int(sys.argv[1])))
