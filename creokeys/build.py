"""Builds one mapkey file per Creo mode from keys.json (and, for modes with keep_config_pro, your config.pro).

Creo mapkeys are global: Creo has no per-mode mapkeys. So every key that keys.json uses in any mode gets a
definition in every mode file, and the Creo Keys page loads the right file each time the mode changes:
- each mode: the command from keys.json, or a do-nothing mapkey if that mode doesn't use the key
- a mode with "keep_config_pro": true: your own config.pro definition of each key, copied line for line
"""
import html, json, os, re

MODES = ("drawing", "part", "assembly", "sketch")
HEAD = re.compile(r"^mapkey\s+(\S+)(\s.*)?$")
CONT = re.compile(r"^mapkey\(continued\)")
# Keys a left hand reaches without moving off the home row much. Anything else gets a warning.
LEFT = set("qwertasdfgzxcvb12345")


def load_layout(path):
    with open(path, encoding="utf-8") as fh:
        lay = json.load(fh)
    modes = lay["modes"]
    out = {}
    for m in MODES:
        spec = modes.get(m, {})
        keys = {}
        if spec.get("same_as"):
            keys.update(modes[spec["same_as"]].get("keys", {}))
        keys.update(spec.get("keys", {}))
        out[m] = {"title": spec.get("title", m.title()), "keys": keys, "keep": bool(spec.get("keep_config_pro"))}
    return out


def raw_mapkeys(paths):
    """{name: [raw config.pro lines]} - the last definition of each name wins, as in Creo."""
    out = {}
    for p in paths:
        try:
            lines = open(p, encoding="latin-1").read().splitlines()
        except OSError:
            continue
        cur = None
        for line in lines:
            if CONT.match(line) and cur is not None:
                out[cur].append(line)
                continue
            m = HEAD.match(line)
            if m:
                cur = m.group(1)
                out[cur] = [line]
                continue
            cur = None
    return out


def label_of(lines):
    m = re.search(r"@MAPKEY_LABEL([^;]*);", "".join(lines))
    if m:
        return m.group(1).strip()
    m = re.search(r"@MAPKEY_NAME([^;]*);", "".join(lines))
    return m.group(1).strip() if m else ""


def entry_body(e):
    if e.get("macro"):
        return e["macro"].strip()
    return "~ Command `%s` ;" % e["cmd"]


def mapkey_text(name, label, body, mode_title):
    label = label.replace(";", ",")
    lines = ["mapkey %s @MAPKEY_NAMECreo Keys (%s): %s;@MAPKEY_LABEL%s;\\" % (name, mode_title, label, label)]
    lines.append("mapkey(continued) %s" % body)
    return lines


def noop_text(name, mode_title):
    return ["mapkey %s @MAPKEY_NAMECreo Keys: not used in %s;@MAPKEY_LABEL(%s: none);" % (name, mode_title, mode_title)]


def managed_keys(layout):
    ks = set()
    for m in MODES:
        if not layout[m]["keep"]:
            ks.update(layout[m]["keys"])
    return sorted(ks, key=lambda k: (len(k), k))


def check(layout, raw):
    """Problems a person should see before using the layout."""
    warn = []
    keys = managed_keys(layout)
    for k in keys:
        if not set(k) <= LEFT:
            warn.append("key %s uses a letter outside the left-hand area" % k)
    # A new key that starts another mapkey (or the other way round) makes Creo wait for the next letter.
    for k in keys:
        for o in raw:                # your own config.pro mapkeys (prefixes inside the layout are on purpose)
            if o != k and o.startswith(k) and k not in raw:
                warn.append("new key %s is the start of existing mapkey %s" % (k, o))
            if o != k and k.startswith(o) and k not in raw:
                warn.append("new key %s starts with existing mapkey %s" % (k, o))
    if not all(layout[m]["keep"] for m in MODES):
        for k in keys:
            if k in raw:
                warn.append("your config.pro mapkey %s is replaced by Creo Keys (pick another key in keys.json, "
                            "or set keep_config_pro on a mode to keep yours there)" % k)
    for m in MODES:
        for k, e in layout[m]["keys"].items():
            if not (e.get("cmd") or e.get("macro")):
                warn.append("%s %s: needs cmd or macro" % (m, k))
    return warn


def build(layout_path, config_paths, out_dir):
    layout = load_layout(layout_path)
    raw = raw_mapkeys(config_paths)
    keys = managed_keys(layout)
    os.makedirs(out_dir, exist_ok=True)
    files, table = {}, {}
    for m in MODES:
        spec = layout[m]
        lines = ["! Creo Keys - %s keys. Made by Creo Keys from keys.json and config.pro. Rebuilt on every start; don't edit." % spec["title"]]
        rows = []
        for k in keys:
            if spec["keep"]:
                if k in raw:
                    lines += raw[k]
                    rows.append((k, label_of(raw[k]) or "(your mapkey)"))
                else:
                    lines += noop_text(k, spec["title"])
            elif k in spec["keys"]:
                e = spec["keys"][k]
                lines += mapkey_text(k, e["label"], entry_body(e), spec["title"])
                rows.append((k, e["label"]))
            else:
                lines += noop_text(k, spec["title"])
        path = os.path.join(out_dir, m + ".pro")
        with open(path, "w", encoding="latin-1", newline="\r\n") as fh:
            fh.write("\n".join(lines) + "\n")
        files[m] = path
        table[m] = rows
    return {"files": files, "keys": keys, "table": table, "warnings": check(layout, raw),
            "titles": {m: layout[m]["title"] for m in MODES}}


KB_ROWS = ["12345", "qwert", "asdfg", "zxcvb"]


def cheatsheet(result, path):
    """A printable page: one card per mode, keys grouped by first letter."""
    parts = []
    for m in MODES:
        rows = sorted(result["table"][m], key=lambda r: (r[0][0], len(r[0]), r[0]))
        cells = "".join("<tr><td class=k>%s</td><td>%s</td></tr>" % (html.escape(k.upper()), html.escape(l)) for k, l in rows)
        parts.append("<section><h2>%s</h2><table>%s</table></section>" % (html.escape(result["titles"][m]), cells))
    doc = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Creo Keys</title><style>
body{font-family:"Segoe UI",sans-serif;margin:16px;color:#1c2430}
h1{font-size:18px;margin:0 0 4px} p{color:#66707c;margin:0 0 12px;font-size:12px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
section{border:1px solid #dde1e6;border-radius:8px;padding:8px 10px;break-inside:avoid}
h2{font-size:14px;margin:0 0 6px} table{border-collapse:collapse;width:100%;font-size:12px}
td{padding:2px 4px;border-top:1px solid #eef1f4} td.k{font-family:Bahnschrift,monospace;font-weight:600;width:42px}
@media print{body{margin:6mm}}
</style></head><body><h1>Creo Keys</h1><p>Same left-hand keys, a different command in each mode. Creo Keys switches them when you change window or open Sketcher.</p>
<div class=grid>""" + "".join(parts) + "</div></body></html>"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)
