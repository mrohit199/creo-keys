// Off-Creo test: real helper, the real Creo Keys page, a fake Creo.js, a fake trail file.
// Usage: node tests/e2e.js [configPro] [outDir]
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");

const ROOT = path.resolve(__dirname, "..");
const PORT = 8897;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ckeys-"));
const OUT = process.argv[3] || tmp;
const trail = path.join(tmp, "trail.txt.1");
fs.writeFileSync(trail, "!trail file version No. 2123\n");
let cfgPro = process.argv[2];
if (!cfgPro) {
  cfgPro = path.join(tmp, "config.pro");
  fs.writeFileSync(cfgPro, "mapkey zr @MAPKEY_LABELREGENERATE;~ Command `ProCmdRegenPart` ;\n");
}

const fake = (canLoad) => `
  window.__fake = { mode: "drawing", loads: [], sets: [] };
  window.CreoJS = {
    ping: async () => ({ ok: true, hasSession: true, canLoad: ${canLoad}, canSet: true }),
    getMode: async () => ({ mode: window.__fake.mode }),
    loadFile: async (p) => { window.__fake.loads.push(p); return { ok: true }; },
    setKeys: async (l) => { window.__fake.sets.push(l); return { ok: true, n: l.length }; },
  };`;

let fails = 0;
const check = (name, cond, extra) => { console.log((cond ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!cond) fails++; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(fn, ms = 5000) { const t0 = Date.now(); while (Date.now() - t0 < ms) { try { if (await fn()) return true; } catch (e) {} await sleep(100); } return false; }

(async () => {
  const srv = spawn("python3", ["-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); from creokeys.server import main; main(sys.argv[2:])",
    ROOT, "--port", String(PORT), "--trail-dir", tmp, "--mapkeys", cfgPro],
    { env: Object.assign({}, process.env, { LOCALAPPDATA: tmp, PYTHONDONTWRITEBYTECODE: "1", PYTHONUNBUFFERED: "1" }) });
  let out = "";
  srv.stdout.on("data", (d) => (out += d)); srv.stderr.on("data", (d) => (out += d));
  check("helper starts", await until(() => /Creo Keys/.test(out)), out.split("\n")[0]);

  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 340, height: 720 } });
  await ctx.addInitScript(fake(true));
  const page = await ctx.newPage();
  await page.goto(`http://127.0.0.1:${PORT}/creo`);
  const loads = () => page.evaluate(() => window.__fake.loads.slice());
  check("loads drawing keys at start", await until(async () => (await loads()).some((p) => p.endsWith("drawing.pro"))));
  check("page shows DRAWING", await until(async () => (await page.textContent("#set")) === "DRAWING"));

  await page.evaluate(() => (window.__fake.mode = "part"));
  check("part window -> part keys", await until(async () => (await loads()).slice(-1)[0].endsWith("part.pro")));
  check("page lists Edit Definition on Q", await until(async () => /QEdit Definition/.test(await page.textContent("#keys"))));
  await page.screenshot({ path: path.join(OUT, "creo-keys-part.png") });

  fs.appendFileSync(trail, "!ODUI session starting: Okit widgets are on, Dashboard style on. Feature title : Extr\n!ODUI session started.\n~ Activate `extrev_1_placement.3.0` `PH.Sketch`\n!ODUI session starting: Okit widgets are on, Tab style on. Feature title : Sket\n!ODUI session started.\n");
  check("Sketcher opens -> sketch keys", await until(async () => (await loads()).slice(-1)[0].endsWith("sketch.pro")));
  check("page lists Dimension on Q", await until(async () => /QDimension/.test(await page.textContent("#keys"))));
  await page.screenshot({ path: path.join(OUT, "creo-keys-sketch.png") });

  fs.appendFileSync(trail, "~ Command `ProCmdSketDone` \n!ODUI session finished.\n");
  check("Sketcher closes -> part keys", await until(async () => (await loads()).slice(-1)[0].endsWith("part.pro")));
  await page.evaluate(() => (window.__fake.mode = "assembly"));
  check("assembly window -> assembly keys", await until(async () => (await loads()).slice(-1)[0].endsWith("assembly.pro")));
  const n = (await loads()).length;
  await sleep(1500);
  check("no reload while nothing changes", (await loads()).length === n, String((await loads()).length - n));

  const files = fs.readdirSync(path.join(tmp, "CreoKeys", "modes"));
  check("four mode files written", ["assembly.pro", "drawing.pro", "part.pro", "sketch.pro"].every((f) => files.includes(f)), files.join(","));

  // Creo.js without LoadConfigFile: falls back to one SetConfigOption per mapkey
  const ctx2 = await browser.newContext();
  await ctx2.addInitScript(fake(false));
  const p2 = await ctx2.newPage();
  await p2.goto(`http://127.0.0.1:${PORT}/creo`);
  check("fallback sets mapkeys one by one", await until(async () => (await p2.evaluate(() => window.__fake.sets.length)) > 0));
  const first = await p2.evaluate(() => window.__fake.sets[0]);
  check("fallback sends name + one-line body", Array.isArray(first[0]) && first.every((x) => !/\n/.test(x[1])), JSON.stringify(first[0]));

  const log = fs.readFileSync(path.join(tmp, "CreoKeys", "switch.log"), "utf8");
  check("switches are logged", /"set": "sketch"/.test(log));

  await browser.close();
  srv.kill();
  console.log(fails ? fails + " FAILED" : "ALL PASSED", "  screenshots in", OUT);
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
