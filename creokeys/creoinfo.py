"""Reading Creo's own files: mapkeys from config.pro, and the live trail file (mode and sketch hints)."""
import glob, os, re, threading, time

MAPKEY_HEAD = re.compile(r"^mapkey\s+(\S+)\s?(.*)$")
MAPKEY_CONT = re.compile(r"^mapkey\(continued\)\s?(.*)$")


def parse_mapkeys(paths):
    """Return {name: {"macro": body, "label": label}} from config.pro files; later files win."""
    out = {}
    for p in paths:
        try:
            lines = open(p, encoding="latin-1", errors="replace").read().splitlines()
        except OSError:
            continue
        cur, parts = None, []

        def flush():
            if cur is None:
                return
            body = "".join(parts)
            label = ""
            m = re.search(r"@MAPKEY_LABEL([^;]*);", body)
            if m:
                label = m.group(1).strip()
            m = re.search(r"@MAPKEY_NAME([^;]*);", body)
            name_txt = m.group(1).strip() if m else ""
            body = re.sub(r"@MAPKEY_(NAME|LABEL)[^;]*;", "", body).strip()
            out[cur] = {"macro": body, "label": label or name_txt}

        for raw in lines:
            line = raw.rstrip()
            m = MAPKEY_CONT.match(line)
            if m and cur is not None:
                parts.append(m.group(1).rstrip("\\").rstrip())
                continue
            m = MAPKEY_HEAD.match(line)
            if m:
                flush()
                cur, parts = m.group(1), [m.group(2).rstrip("\\").rstrip()]
                continue
            if cur is not None:
                flush()
                cur, parts = None, []
        flush()
    return out


def default_config_paths():
    paths = sorted(glob.glob(r"C:\Program Files\PTC\Creo *\Common Files\text\config.pro"))
    paths = paths[-1:]
    for p in (r"C:\Users\Public\Documents\config.pro", os.path.join(os.path.expanduser("~"), "Documents", "config.pro"),
              os.path.join(os.path.expanduser("~"), "config.pro")):
        if os.path.exists(p):
            paths.append(p)
    return paths


VIEW_CMDS = ("ProCmdView", "ProCmdNmd", "ProCmdEnv", "ProCmdEditUndo", "ProCmdEditRedo", "ProCmdModelSave")


def classify_pick(text):
    """What a trail selection line ("!Surf:F11(EXTRUDE_4)" without the "!") is: (kind, name) or None.

    Kinds: surface, edge, plane, axis, point, feature, component, dim, cell, view, annotation."""
    s = text.strip()
    name = ""
    m = re.search(r"F\d+\(([^)]*)\)", s)
    if m:
        name = m.group(1)
    if re.match(r"^(r?sd|kd)\d+\s*=", s) or s.startswith(("SEL_PRIM", "ScreenPnt")):
        return None
    if re.match(r"^[dp]\d+:F\d+", s):
        return "dim", name
    if s.startswith("Silh"):
        return "edge", name
    if "Surf:" in s or s.startswith(("IntentSrf", "Surface of")):
        return "surface", name
    if "Edge:" in s or s.startswith(("Edge", "IntentEdg")):
        return "edge", name
    if "(DATUM PLANE)" in s:
        return "plane", re.split(r"[:(]", s)[0]
    if "(AXIS)" in s or "(DATUM AXIS)" in s:
        return "axis", re.split(r"[:(]", s)[0]
    if "(DATUM POINT)" in s:
        return "point", re.split(r"[:(]", s)[0]
    m = re.match(r"^C\d+\(([^)]*)\)", s)
    if m:
        return "component", m.group(1)
    if re.search(r"\.(PRT|ASM)$", s):
        return "component", s.rsplit(".", 1)[0]
    if s.startswith(("Cell:", "Row:Table", "Column:Table")) or "(TABLE)" in s:
        return "cell", ""
    if s.startswith(("View:", "ViewBorder")):
        return "view", s[5:] if s.startswith("View:") else ""
    if re.match(r"^o?a?dd\d+$", s) or re.search(r"\((NOTE|GTOL|SNAP LINE|SET_DATUM_TAG|DRAFT ENTITY)\)", s):
        return "annotation", ""
    if re.match(r"^F\d+\(", s):
        return "feature", name
    return None


class TrailWatcher(threading.Thread):
    """Follows the newest trail.txt.N and keeps a best guess of the Creo mode and whether Sketcher is open.

    Creo.js gives the exact model type; the trail adds what Creo.js can't see (Sketcher) and covers the
    time when the Creo.js page is closed.
    """

    def __init__(self, folder, on_change, poll=0.25):
        super().__init__(daemon=True)
        self.folder = folder
        self.on_change = on_change
        self.poll = poll
        self.mode = "unknown"
        self.sketch = False
        self.stack = []
        self.sel = None          # last thing picked in Creo: {"t": kind, "f": feature or item name}
        self._pick = False       # next "!" line describes a pick
        self.pending_open = False
        self.file = None
        self.files = {}          # trail file -> (pos, stack, partial line)
        self.pos = 0
        self.last_line_at = 0.0
        self.stop = False

    def newest(self):
        files = glob.glob(os.path.join(self.folder, "trail.txt.*"))
        return max(files, key=os.path.getmtime) if files else None

    def feed(self, line):
        """Process one trail line. Returns True if mode or sketch changed."""
        before = (self.mode, self.sketch, tuple(self.stack), self.sel)
        if self._pick and line.startswith("!"):
            self._pick = False
            k = classify_pick(line[1:])
            if k:
                self.sel = {"t": k[0], "f": k[1][:24]}
        if line.startswith("@SEL_REC"):
            self._pick = True
        elif line.startswith("~ Select `main_dlg_cur` `PHTLeft.AssyTree`") and not self.stack:
            self.sel = {"t": "component" if self.mode == "assembly" else "feature", "f": ""}
        elif line.startswith("!ODUI session starting:"):
            m = re.search(r"Feature title : (.*)$", line)
            self.stack.append(m.group(1).strip() if m else "?")
            self.sel = None
        elif line.startswith("!ODUI session finished"):
            if self.stack:
                self.stack.pop()
            self.sel = None
        elif "drawing window" in line:
            self.mode = "drawing"
        elif line.startswith("~ Command `"):
            c = line.split("`")[1].split("@")[0]
            if not c.startswith(VIEW_CMDS):
                self.sel = None          # a command used the selection up
            if c in ("ProCmdModelOpen", "ProCmdModelOpenExe", "ProCmdModelNew", "ProCmdOpenModel"):
                self.pending_open = True
            elif c.startswith("ProCmdDwg") or c.startswith("ProCmdDtl"):
                self.mode = "drawing"
            elif c.startswith("ProCmdComp") or c in ("ProCmdReplComp", "ProCmdMakeActive"):
                self.mode = "assembly"
            elif c.startswith("ProCmdFt") or c in ("ProCmdDatumPlane",):
                if self.mode == "drawing":
                    self.mode = "part"
            if c in ("ProCmdWinCloseGroup",):
                self.stack = []
        elif self.pending_open and re.match(r"^!\s?\d{1,2}-\w{3}-\d{2} \d\d:\d\d:\d\d\s+Start\s+", line):
            p = line.split("Start", 1)[1].strip().split("|")[0].lower()
            if "<" not in p:
                for ext, mode in ((".drw", "drawing"), (".asm", "assembly"), (".prt", "part")):
                    if p.endswith(ext):
                        self.mode = mode
                        self.stack = []
                        self.sel = None
                self.pending_open = False
        # Creo cuts the title to 4 letters ("Feature title : Sket"), also for a sketch inside Extrude etc.
        self.sketch = bool(self.stack) and self.stack[-1].lower().startswith("sket")
        return (self.mode, self.sketch, tuple(self.stack), self.sel) != before

    def run(self):
        buf = ""
        while not self.stop:
            try:
                f = self.newest()
                if f != self.file:
                    # Two Creo sessions write two trail files and take turns being newest: keep each file's
                    # read position and open-tool stack, so switching back picks up where that session was.
                    if self.file:
                        self.files[self.file] = (self.pos, self.stack, buf, self.sel)
                    self.file = f
                    if f in self.files:
                        self.pos, self.stack, buf, self.sel = self.files[f]
                    else:
                        self.pos = os.path.getsize(f) if f else 0  # start at the end: only live lines count
                        self.stack, buf, self.sel = [], "", None
                if f:
                    size = os.path.getsize(f)
                    if size < self.pos:
                        self.pos = 0
                    if size > self.pos:
                        with open(f, "rb") as fh:
                            fh.seek(self.pos)
                            data = fh.read(size - self.pos)
                        self.pos = size
                        buf += data.decode("latin-1", "replace")
                        *lines, buf = buf.split("\n")
                        changed = False
                        for ln in lines:
                            changed |= self.feed(ln.rstrip("\r"))
                        self.last_line_at = time.time()
                        if changed:
                            self.on_change()
            except OSError:
                pass
            time.sleep(self.poll)
