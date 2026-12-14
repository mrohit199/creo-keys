import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from creokeys import build, server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = """mapkey q @MAPKEY_LABELDIMENSION IN DRAFTING;\\
mapkey(continued) ~ Command `ProCmdDwgCrStdNewRefDim` ;\\
mapkey(continued) ~ Activate `dtl_attref_ui` `psh_ent_att`;
mapkey wr @MAPKEY_LABELVERIFY FAMILYTABLE;~ Command `ProCmdRegenPart` ;
mapkey xv @MAPKEY_LABELNEW VIEW;\\
mapkey(continued) ~ Command `ProCmdDwgViewGen` ;@PAUSE_FOR_SCREEN_PICK;
"""


def run(layout=None):
    d = tempfile.mkdtemp()
    cfg = os.path.join(d, "config.pro")
    open(cfg, "w").write(CFG)
    return build.build(layout or os.path.join(ROOT, "keys.json"), [cfg], os.path.join(d, "out")), d


def test_drawing_uses_keys_json_by_default():
    r, _ = run()
    txt = open(r["files"]["drawing"], encoding="latin-1").read()
    assert "~ Command `ProCmdDwgViewGen` ;" in txt                   # xv from keys.json
    assert "DIMENSION IN DRAFTING" not in txt                      # config.pro mapkeys are not copied


def test_keep_config_pro_copies_your_own_mapkeys():
    lay = json.load(open(os.path.join(ROOT, "keys.json")))
    lay["modes"]["drawing"] = {"title": "Drawing", "keep_config_pro": True}
    d = tempfile.mkdtemp()
    p = os.path.join(d, "keys.json")
    json.dump(lay, open(p, "w"))
    r, _ = run(p)
    txt = open(r["files"]["drawing"], encoding="latin-1").read()
    assert "mapkey q @MAPKEY_LABELDIMENSION IN DRAFTING;\\\nmapkey(continued) ~ Command `ProCmdDwgCrStdNewRefDim` ;" in txt
    assert "PAUSE_FOR_SCREEN_PICK" in txt                            # xv copied line for line
    one = dict(server.one_line_mapkeys(r["files"]["drawing"]))
    assert one["q"] == "@MAPKEY_LABELDIMENSION IN DRAFTING;~ Command `ProCmdDwgCrStdNewRefDim` ;~ Activate `dtl_attref_ui` `psh_ent_att`;"


def test_other_modes_override_and_silence():
    r, _ = run()
    part = open(r["files"]["part"], encoding="latin-1").read()
    sk = open(r["files"]["sketch"], encoding="latin-1").read()
    asm = open(r["files"]["assembly"], encoding="latin-1").read()
    assert "~ Command `ProCmdRedefine` ;" in part
    assert "~ Command `ProCmdSketDimension` ;" in sk
    assert "PAUSE_FOR_SCREEN_PICK" not in part + sk + asm        # drawing picks never leak into other modes
    assert "ProCmdCompAssem" in asm and "ProCmdCompAssem" not in part
    assert "ProCmdRedefine" in asm                              # assembly inherits part keys
    assert "mapkey wr" not in part                              # keys not in the layout stay global


def test_every_mode_defines_every_shared_key():
    r, _ = run()
    for m, path in r["files"].items():
        names = set(build.raw_mapkeys([path]))
        missing = set(r["keys"]) - names
        assert not missing, (m, missing)


def test_left_hand_only_and_warnings():
    r, _ = run()
    assert all(set(k) <= build.LEFT for k in r["keys"])
    w = r["warnings"]
    assert "new key qw starts with existing mapkey q" in w            # tiny test config.pro has q but no qw
    assert any(x.startswith("your config.pro mapkey q is replaced") for x in w)
    assert any(x.startswith("your config.pro mapkey xv is replaced") for x in w)
    assert not any("mapkey wr" in x for x in w)                       # keys not in the layout are left alone


def test_sketch_inside_a_feature_is_seen():
    from creokeys.creoinfo import TrailWatcher
    t = TrailWatcher(".", lambda: None)
    t.feed("!ODUI session starting: Okit widgets are on, Dashboard style on. Feature title : Extr")
    assert not t.sketch
    t.feed("!ODUI session starting: Okit widgets are on, Tab style on. Feature title : Sket")
    assert t.sketch
    t.feed("!ODUI session finished.")
    assert not t.sketch and t.stack == ["Extr"]
