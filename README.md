# Creo Keys

> **This project has moved.** Creo Keys now lives in [creo-automation-toolkit](https://github.com/mrohit199/creo-automation-toolkit/tree/main/creo-keys), together with my other Creo tools. This copy is archived and no longer updated.

Mode-aware left-hand mapkeys for PTC Creo Parametric. The same short keys do a different job in each Creo mode:
`q` is Dimension in a drawing, Edit Definition in a part or assembly, and Dimension in Sketcher.
`xv` is General View in a drawing, View Normal in a part, Sketch View in Sketcher. Your right hand stays on the mouse.

![The Creo Keys page in Creo's browser, showing the Sketch keys](docs/page-sketch.png)

## Why it needs a helper

Creo has no per-mode mapkeys: every mapkey in config.pro is global. So Creo Keys swaps them. It keeps one small
mapkey file per mode and loads the right one into the running Creo the moment the mode changes, with the Creo.js call
`pfcBaseSession.LoadConfigFile` (or `SetConfigOption`, one mapkey at a time, if that call is missing).

| Piece | What it does |
| --- | --- |
| `Start-CreoKeys.cmd` | Starts the helper (Python, standard library only, or a built `CreoKeys.exe`). Leave the window open. It listens on `127.0.0.1:8796` only. |
| Creo Keys page in Creo (mapkey `ck`) | Every 0.3 s reads the active window's model type (part / assembly / drawing), asks the helper which key set to use, and loads it. Shows the current keys. Keep it loaded and collapse the browser panel. |
| Trail watcher | Reads the live `trail.txt.N` to see Sketcher open and close, also inside Extrude, Revolve and other tools (Creo.js can't see Sketcher). |
| `keys.json` | The layout. Edit it, then press **Rebuild keys** on the page. |

## The default keys

All commands are standard Creo command names (`ProCmd...`), the same names Creo writes in its trail file. The part,
assembly and Sketcher keys are tested in live Creo 10; the drawing set is newer, so if a drawing key doesn't do what its
label says, change its `cmd` in `keys.json` (record the action as a mapkey and copy the `ProCmd` name).
`-` means the key does nothing in that mode.

| Key | Drawing | Part | Assembly | Sketch |
| --- | --- | --- | --- | --- |
| Q | Dimension | Edit Definition | Edit Definition | Dimension |
| QW | Ordinate dimension | - | - | Reference dimension |
| B | Break | Hide | Hide | - |
| CC | - | - | - | Corner |
| D | Open model | Open selected part | Open selected part | Line |
| ED | - | Extrude | Extrude | - |
| SS | - | Sketch | Sketch | - |
| WA | Custom symbol | - | Assemble | Coincident |
| WF | - | Round | Round | Fillet |
| WG | Geometric tolerance | Datum Plane | Datum Plane | - |
| WQ | Center text | Open generic | Open generic | Sketch OK (done) |
| WS | Erase | Mirror | Mirror | - |
| WT | Text font | Insert Here | Insert Here | - |
| WW | Underline text | - | Activate | Equal |
| WX | Close window | Close window | Close window | Sketch Cancel |
| WZ | - | - | Replace | Symmetric |
| XB | Show annotations | Show | Show | Rectangle |
| XC | Jog | Chamfer | Chamfer | - |
| XD | Projection view | Suppress | Suppress | Centerline |
| XF | Flip arrows | Family Table | Family Table | - |
| XG | Regenerate model | Pattern | Pattern | Project |
| XR | Edit attachment | Relations | Relations | References |
| XS | Snap line | Remove (flexible) | Remove (flexible) | Offset |
| XT | - | Draft | Draft | - |
| XV | General view | View Normal | View Normal | Sketch View |
| XX | Measure | Measure | Measure | Measure |

Mnemonics: `q` = the main action, `x?` = views and tools, `w?` = finish, edit and constraints. Every key uses only
left-hand letters (`qwert asdfg zxcvb 12345`); `build.py` warns if you add one that doesn't.

## Requirements

- Windows, PTC Creo Parametric with Creo.js (tested on Creo 10; Creo.js ships with Creo).
- Python 3.8+ (standard library only), or build a stand-alone `CreoKeys.exe` once with `tools\build_exe.ps1`
  (needs PyInstaller) for PCs without Python. No admin rights needed.

## First run

Download the repo (green **Code** button > Download ZIP, or `git clone`) and unzip it anywhere, for example in Documents.

1. Add the `ck` mapkey to the config.pro Creo loads at start-up (usually the one in Creo's start-in folder) (a dated backup is saved first):
   `powershell -ExecutionPolicy Bypass -File tools\install_mapkey.ps1 -ConfigPro "C:\path\to\config.pro"`.
   Restart Creo. (Or paste `creo_keys_mapkey.pro` into config.pro yourself.)
2. Double-click `Start-CreoKeys.cmd`. Leave the window open (minimise it).
3. In Creo, run `ck`. The page shows a green dot and `DRAWING`, `PART`, `ASSEMBLY` or `SKETCH`.
4. Open a part and press `q` with a feature selected: Edit Definition.
5. Start a sketch: the page shows `SKETCH`. `q` = Dimension, `wq` = OK.
6. If a switch fails, the page says why. The log is `%LOCALAPPDATA%\CreoKeys\switch.log`.

## Your own mapkeys

- Two-letter keys share a first letter with one-letter keys (`q` and `qw`), so after `q` Creo waits a moment for a
  possible `w`. That is normal Creo mapkey behaviour.
- Mapkeys that are not in `keys.json` are never touched and work everywhere as before.
- If one of your config.pro mapkeys has the same name as a Creo Keys key, Creo Keys replaces it while it runs, and the
  helper prints a note at start. Pick another key in `keys.json`, or keep yours for a whole mode with
  `"keep_config_pro": true` (for example on `drawing`, if you already have your own drawing mapkeys): that mode then
  copies your config.pro definitions line for line.
- A key can run a recorded mapkey body instead of one command: put it in `"macro"` in place of `"cmd"`
  (copy the text after `mapkey <name>` from a recorded mapkey, joined into one line).
- The helper reads config.pro from the usual places (Creo's `Common Files\text`, `C:\Users\Public\Documents`,
  your Documents and home folder) or the files you pass with `--mapkeys`.

## Print a cheat sheet

- `%LOCALAPPDATA%\CreoKeys\cheatsheet.html` is rebuilt on every start: one card per mode.
- `python tools\postit.py` makes an A4 PDF with four 3 x 3 in post-it squares (needs `pip install reportlab`).

## Known limits

- Creo has one embedded browser. Opening another page there stops the switching (keys stay on the last mode) until
  you run `ck` again.
- Sketcher is seen from the trail file, so Creo must write its trail where the helper looks: `trail_dir` from
  config.pro, else your home folder, or pass `--trail-dir`.
- The mode comes from the active window. A part opened from an assembly gets part keys.
- For up to about half a second after a mode change the old keys are still loaded.
- If Creo.js can't find `creojs.js` in a standard install folder, set the `CREOKEYS_CREOJS` environment variable to its
  full path.

## Files

- `creokeys/build.py`: makes `%LOCALAPPDATA%\CreoKeys\modes\<mode>.pro` and `cheatsheet.html` from `keys.json`, and checks the layout.
- `creokeys/server.py`: the helper. `creokeys/web/creo.html`: the page that runs inside Creo. `creokeys/creoinfo.py`: config.pro reader and trail watcher.
- Tests (off-Creo): `python -m pytest tests` and `node tests/e2e.js` (needs Python 3 and `npm i playwright`; drives the real page against a fake Creo.js and a fake trail file).

## License

MIT. Not affiliated with or endorsed by PTC. Creo and Creo Parametric are trademarks of PTC Inc.
