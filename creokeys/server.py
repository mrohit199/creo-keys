"""Creo Keys helper: tracks the Creo mode and tells the Creo Keys page which mapkey file to load.

Keyboard only, listens on 127.0.0.1 only.
- The Creo Keys page (in Creo's browser, mapkey ck) reports the model type of the active window.
- The trail watcher adds Sketcher, which Creo.js can't see.
- On each change the page loads modes\\<mode>.pro into Creo, which redefines the shared keys.
"""
import argparse, glob, json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import build, creoinfo

VERSION = "0.2.0"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "CreoKeys")
LINK_TIMEOUT = 3.0


CREOJS_GLOBS = (r"C:\Program Files\PTC\Creo *\Common Files\apps\creojs\creojsweb\creojs.js",
                r"C:\Program Files\PTC\Creo *\Parametric\apps\creojs\creojsweb\creojs.js",
                r"C:\Program Files\PTC\Creo *\Common Files\text\javascript\creojs.js",
                r"D:\PTC\Creo *\Common Files\apps\creojs\creojsweb\creojs.js")


def find_creojs():
    """Creo's own creojs.js (newest Creo first). CREOKEYS_CREOJS overrides."""
    env = os.environ.get("CREOKEYS_CREOJS")
    if env and os.path.exists(env):
        return env
    for g in CREOJS_GLOBS:
        hits = sorted(glob.glob(g))
        if hits:
            return hits[-1]
    return None


class Hub:
    def __init__(self, layout_path, config_paths, trail_dir):
        self.lock = threading.Lock()
        self.layout_path = layout_path
        self.config_paths = config_paths
        self.creo_mode = "none"
        self.creo_seen = 0.0
        self.keyset = "drawing"          # until the page reports the first mode
        self.loaded = None               # what the page last loaded: {"set", "gen", "ok", "method", "error", "at"}
        self.gen = 0
        self.result = None
        self.rebuild()
        self.trail = None
        if trail_dir:
            self.trail = creoinfo.TrailWatcher(trail_dir, lambda: None)
            self.trail.start()

    def rebuild(self):
        r = build.build(self.layout_path, self.config_paths, os.path.join(DATA, "modes"))
        build.cheatsheet(r, os.path.join(DATA, "cheatsheet.html"))
        with self.lock:
            self.result = r
            self.gen += 1                # makes the page load the current mode's file again
        return r

    def linked(self):
        return time.time() - self.creo_seen < LINK_TIMEOUT

    def want(self):
        """The key set for what Creo shows now. Unknown modes keep the last set."""
        sketch = bool(self.trail and self.trail.sketch)
        m = self.creo_mode
        if m in ("part", "assembly") and sketch:
            return "sketch"
        if m in build.MODES:
            return m
        return self.keyset

    def state(self):
        want = self.want()
        self.keyset = want
        return {"mode": self.creo_mode, "sketch": bool(self.trail and self.trail.sketch), "set": want, "gen": self.gen,
                "file": self.result["files"][want], "loaded": self.loaded, "linked": self.linked()}


class Handler(BaseHTTPRequestHandler):
    hub = None
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body) if ctype == "application/json" else body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if self.headers.get("Origin") == "null":      # a page opened from a local file may read the state
            self.send_header("Access-Control-Allow-Origin", "null")
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}") if n else {}
        except ValueError:
            return {}

    def is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def do_GET(self):
        if not self.is_local():
            return self.send(403, {"error": "local only"})
        p = urlparse(self.path).path
        h = self.hub
        if p in ("/", "/creo"):
            with open(os.path.join(HERE, "web", "creo.html"), "rb") as fh:
                return self.send(200, fh.read(), "text/html; charset=utf-8")
        if p == "/creojs.js":
            path = find_creojs()
            if not path:
                return self.send(404, "// creojs.js not found", "text/javascript")
            with open(path, "rb") as fh:
                return self.send(200, fh.read(), "text/javascript")
        if p == "/cheatsheet":
            with open(os.path.join(DATA, "cheatsheet.html"), "rb") as fh:
                return self.send(200, fh.read(), "text/html; charset=utf-8")
        if p == "/api/status":
            r = h.result
            t = h.trail
            age = None
            if t and t.file:
                try:
                    age = round(time.time() - os.path.getmtime(t.file))
                except OSError:
                    pass
            return self.send(200, {"version": VERSION, "creojs": find_creojs(), "state": h.state(), "table": r["table"], "titles": r["titles"],
                                   "warnings": r["warnings"], "trail": t.file if t else None, "trailDir": t.folder if t else None,
                                   "trailAge": age, "stack": t.stack[-3:] if t else []})
        if p == "/api/keys":       # the current mode's file as single-line mapkeys, for the SetConfigOption fallback
            st = h.state()
            return self.send(200, {"set": st["set"], "gen": st["gen"], "mapkeys": one_line_mapkeys(st["file"])})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.is_local():
            return self.send(403, {"error": "local only"})
        p = urlparse(self.path).path
        d = self.body()
        h = self.hub
        if p == "/api/creo/state":
            h.creo_mode = str(d.get("mode", "none"))
            h.creo_seen = time.time()
            return self.send(200, h.state())
        if p == "/api/creo/loaded":
            h.loaded = {k: d.get(k) for k in ("set", "gen", "ok", "method", "error")}
            h.loaded["at"] = time.time()
            log(h.loaded)
            return self.send(200, {"ok": True})
        if p == "/api/rebuild":
            try:
                r = h.rebuild()
                return self.send(200, {"ok": True, "keys": len(r["keys"]), "warnings": r["warnings"]})
            except (OSError, ValueError, KeyError) as e:
                return self.send(200, {"ok": False, "error": str(e)})
        return self.send(404, {"error": "not found"})


def one_line_mapkeys(path):
    """[(name, body)] with continued lines joined: SetConfigOption takes one value per call."""
    out = []
    for name, lines in build.raw_mapkeys([path]).items():
        parts = []
        for i, ln in enumerate(lines):
            s = ln[len("mapkey %s" % name):] if i == 0 else ln[len("mapkey(continued)"):]
            s = s[1:] if s.startswith(" ") else s          # the one space after the keyword
            s = s.rstrip("\r\n")
            parts.append(s[:-1] if s.endswith("\\") else s)
        out.append([name, "".join(parts)])
    return out


def trail_dir_from(config_paths):
    """trail_dir from config.pro (last one wins), with $VAR / %VAR% expanded; else the home folder."""
    found = None
    for p in config_paths:
        try:
            for line in open(p, encoding="latin-1"):
                parts = line.strip().split(None, 1)
                if len(parts) == 2 and parts[0].lower() == "trail_dir":
                    found = parts[1].strip().strip('"')
        except OSError:
            pass
    if found:
        d = os.path.expandvars(os.path.expanduser(found))
        if os.path.isdir(d):
            return d
    return os.path.expanduser("~")


def log(entry):
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, "switch.log"), "a", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), json.dumps(entry)))
    except OSError:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(prog="creokeys")
    ap.add_argument("--port", type=int, default=8796)
    ap.add_argument("--layout", default=None, help="keys.json")
    ap.add_argument("--mapkeys", nargs="*", default=None, help="config.pro files to read (clash warnings, keep_config_pro modes, trail_dir)")
    ap.add_argument("--trail-dir", default=None, help="folder with trail.txt.N (default: trail_dir in config.pro, else your home folder)")
    a = ap.parse_args(argv)
    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(HERE)
    cfgs = a.mapkeys if a.mapkeys is not None else creoinfo.default_config_paths()
    hub = Hub(a.layout or os.path.join(base, "keys.json"), cfgs, a.trail_dir or trail_dir_from(cfgs))
    Handler.hub = hub
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    except OSError as e:
        print("Creo Keys is already running (port %d busy): %s" % (a.port, e), flush=True)
        return
    srv.daemon_threads = True
    r = hub.result
    print("Creo Keys %s  |  %d shared keys  |  mode files in %s" % (VERSION, len(r["keys"]), os.path.join(DATA, "modes")), flush=True)
    for w in r["warnings"]:
        print("  note: " + w, flush=True)
    print("trail:     %s" % (hub.trail.newest() if hub.trail else None) + "  (folder %s)" % (hub.trail.folder if hub.trail else None), flush=True)
    print("creojs.js: %s" % (find_creojs() or "NOT FOUND - set CREOKEYS_CREOJS to its full path"), flush=True)
    print("In Creo: run mapkey ck  (opens http://127.0.0.1:%d/creo). Leave this window open." % a.port, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
