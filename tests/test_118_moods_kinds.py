"""(0.118) Strange moods that want silk or raw glass: the last open cause of death.

What was bought keeps DF's `foreign` flag and was counted as a trader's, so no mood, reserve or put-by ever saw it, while DF's
dwarves took it all the same. Every mood of the night of 24 Dec (four forts, 62) and of the games of 26 Dec (one, on the
same save each time) is a case: tests/fixtures/f118/moods_night.json {fort, who, skill, year, tick, days, end, requests
[what, first count, fetched]}.

    python tests/test_118_moods_kinds.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_mood_kit as MK  # noqa: E402
import planner_moods as PM  # noqa: E402
from features import f_moods as FM  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import mood_kind, mood_on_hand  # noqa: E402
from deaths117_util import report  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

MOODS = json.loads((ROOT / "tests" / "fixtures" / "f118" / "moods_night.json").read_text(encoding="utf-8"))
ITEMS = {"log": "WOOD", "leather": "SKIN_TANNED", "stone": "BOULDER", "block": "BLOCKS", "cut gem": "SMALLGEM", "bar": "BAR",
         "rough gem": "ROUGH", "cloth": "CLOTH", "bone": "NONE", "remains": "REMAINS"}


def request(what, avail, imports=True):
    """The journal's words back to a request; imports: what was counted a trader's (no caravan was there) as our own."""
    n, name = what.split(" ", 1)
    base = re.sub(r"s$", "", re.sub(r" \(.*| of .*", "", name)).replace("remain", "remains")
    hint = (re.search(r"\((.*)\)", name) or [None, ""])[1]
    a = dict(avail)
    if imports and a.get("trader"):
        t = a.pop("trader")
        a["free"], a["reach"] = a.get("free", 0) + t, a.get("reach", 0) + t
    return {"item": ITEMS[base], "quantity": int(n), "avail": a, "material": "green glass" if "green glass" in name else None,
            "flags": ["bone"] if base == "bone" else [hint] if hint in ("silk", "plant", "yarn") else []}


def fort(citizens=60, **stock):
    s = report("c-y253-spring")
    s["dwarves"]["total"] = citizens
    s["moods"] = {"list": []}
    s["mood_stock"] = {"careful": True, "imports": True, "glass": 0, **{k: 0 for k in MK.STOCK_KEYS.values()}, **stock}
    return s


@test("the log's proof: no caravan there, 14 requests for which only imported goods lay in the fort were fetched; two were never come to, one still ran")
def _():
    rows = [(m["end"], *r) for m in MOODS for r in m["requests"] if r[1].get("trader") and not r[1].get("free")]
    assert len(rows) == 17 and sum(r[3] for r in rows) == 14, rows
    assert {(r[0], r[1]) for r in rows if not r[3]} == {("open", "1 cloth (silk)"), ("mad", "1 leather")}


@test("every past mood: what lay there bought reads on hand and is not asked again; all else has a caravan's key or a way of the fort's own")
def _():
    made_here = {"stone", "block", "bone", "bar", "other"}          # quarry, mason, butcher, smelter; remains: vermin
    bought, asked = 0, set()
    assert len(MOODS) == 63
    for m in MOODS:
        s = fort()
        xs = [request(w, a) for w, a, _got in m["requests"]]
        s["moods"]["list"] = [{"unit_id": 1, "craft": True, "missing": xs, "skill": m["skill"], "workshop": "Masons"}]
        keys = {w["key"].split(":")[0] for w in PM.mood_trade_wants(s)}
        for x, (w, a, _g) in zip(xs, m["requests"]):
            if a.get("trader", 0) >= x["quantity"]:
                bought += 1
                assert mood_on_hand(x) is True, (m["who"], w, a)
                assert a.get("reach") or mood_on_hand(request(w, a, False)) is False
            elif not mood_on_hand(x) and not a.get("forbidden") and mood_kind(x) not in made_here:
                assert PM.MOOD_TRADE_KEYS[mood_kind(x)].split(":")[0] in keys, (m["who"], w, a, keys)
                asked.add(mood_kind(x))
    assert bought >= 17 and {"cloth", "glass_rough"} <= asked, (bought, asked)


@test("the eight who went mad: five for silk, three for raw green glass, and nothing else was ever short at the end")
def _():
    mad = [m for m in MOODS if m["end"] == "mad"]
    why = ["glass" if m["skill"] == "GLASSMAKER" else "silk" for m in mad]
    assert (why.count("silk"), why.count("glass")) == (5, 3)
    for m, w in zip(mad, why):
        assert any(w in r[0] and not r[2] for r in m["requests"]), m


@test("the first caravan (nine dwarves): five silk cloths and four raw glasses asked, no other kit; it was two silk, or as before when switched off")
def _():
    s = fort(9)
    want = {w["key"]: w["count"] for w in PM.reserve_trade_wants(s, CFG)}
    assert want.get("CLOTH:SILK") == 5 and want.get("ROUGH:GLASS:GREEN") == 4 and "SMALLGEM" not in want and "WOOD" not in want, want
    off = {w["key"]: w["count"] for w in PM.reserve_trade_wants(s, dict(CFG, moods_first_caravan_on=False))}
    assert off.get("CLOTH:SILK") == 2 and "ROUGH:GLASS:GREEN" not in off, off
    s["mood_stock"].update(silk=5, glass=4)
    s["supplies"]["cloth_kinds"] = {"plant": 5, "silk": 5, "yarn": 0}
    assert not {"CLOTH:SILK", "ROUGH:GLASS:GREEN"} & {w["key"] for w in PM.reserve_trade_wants(s, CFG)}
    assert "CLOTH:SILK" not in {w["key"] for w in MK.stock_wants(fort(9), dict(CFG, reserve_silk_cloth=0))}


def ruled(fn, s, **cfg):
    out = []
    fn(s, SimpleNamespace(cfg=dict(CFG, **cfg), memory=Memory(), now=0), out, [])
    return [p.action for p in out]


@test("a glassmaker is given a pick: raw glass short, no sand, a pick free, digging to do, no alarm; not when he digs or it is off")
def _():
    s = fort(glassers={"n": 1, "digging": 0, "list": []})
    s["labor"].update(picks=11, miners=7, dig=68)
    assert ruled(FM.glass_mine_rule, s) == [{"type": "glass_mine"}]
    assert ruled(FM.glass_mine_rule, s, moods_glass_mine_on=False) == [] and ruled(FM.glass_mine_rule, s, moods_on=False) == []
    for sec, k, v in (("mood_stock", "glassers", {"n": 1, "digging": 1}), ("mood_stock", "glassers", None), ("mood_stock", "glass", 3),
                      ("supplies", "sand_layers", ["SAND_RED"]), ("labor", "miners", 11), ("labor", "dig", 3)):
        t = copy.deepcopy(s)
        t[sec][k] = v
        assert ruled(FM.glass_mine_rule, t) == [], (sec, k, v)
    assert ruled(FM.glass_mine_rule, dict(s, civ_alert=True)) == []


@test("the bridge follows the switch moods_imports_on; an older bridge that says nothing is left alone")
def _():
    s = fort()
    assert ruled(FM.mood_opts_rule, s) == []
    assert ruled(FM.mood_opts_rule, s, moods_imports_on=False) == [{"type": "mood_opts", "imports": False}]
    del s["mood_stock"]["imports"]
    assert ruled(FM.mood_opts_rule, s, moods_imports_on=False) == []


# --- the bridge -------------------------------------------------------------------------------------------------

WORLD = r"""
local moods, keep, glass, stock = ...
local W = {site = {}, units = {}, cloth = {}, rough = {}, gave = {}}
local env = setmetatable({}, {__index = _G})
env.SC_MAP_UNLOADED, env.SC_WORLD_UNLOADED = 1, 2
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {item_type = {CLOTH = 1, ROUGH = 2, BOULDER = 3, WOOD = 4, [1] = 'CLOTH', [2] = 'ROUGH', [3] = 'BOULDER', [4] = 'WOOD', [-1] = 'NONE'},
  mood_type = {Fell = 4}, unit_labor = {MINE = 1}, job_skill = {[1] = 'GLASSMAKER', [2] = 'MINING', [3] = 'MASONRY'},
  building_type = {}, abstract_building_type = {}, items_other_id = {CLOTH = 1, ROUGH = 2},
  item = {find = function(id) for _, l in ipairs({W.cloth, W.rough}) do for _, it in ipairs(l) do if it.id == id then return it end end end end},
  global = {world = {items = {other = {CLOTH = W.cloth, ROUGH = W.rough}}}}}
env.dfhack = {items = {getContainer = function(it) return it.bin end, getPosition = function(it) return 1, 1, 1 end, getHolderBuilding = function() end},
  maps = {getWalkableGroup = function() return 1 end}, world = {getCurrentSite = function() end},
  matinfo = {decode = function(it) return {getToken = function() return it.tok or '' end, material = {flags = {SILK = it.kind == 'silk', YARN = it.kind == 'yarn', THREAD_PLANT = it.kind == 'plant'}}} end},
  units = {isAdult = function(u) return not u.child end, getNoblePositions = function(u) return u.noble and {1} or {} end}}
local mods = {}
mods['ai-util'] = {abs_tick = function() return 1 end, now_tick = function() return 1 end, citizens = function() return W.units end,
  item_unfree = function(it) for _, k in ipairs({'forbid', 'in_job', 'dump', 'owned'}) do if it.flags[k] then return k end end end,
  site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v return true end, name_of_raw = function(u) return 'd' .. u.id end}
mods['ai-labor'] = {rec_member_ids = function() return {} end, bench_ids = function() return W.bench or {} end,
  give_labor = function(u, l) table.insert(W.gave, u.id); u.status.labors[1] = true return true end}
mods['ai-feat-moods'] = {fort_group = function() return 1 end}
env.reqscript = function(n) return mods[n] or error('no ' .. n) end
for n, src in pairs({['ai-moods'] = moods, ['ai-mood-keep'] = keep, ['ai-glass-draft'] = glass}) do
  local e = setmetatable({}, {__index = env})
  assert(load(src, n, 't', e))()
  mods[n], W[n] = e, e
end
assert(load(stock, 'stock', 't', env))()
W.traders_goods = env.traders_goods
local id = 0
function W.item(kind, tok, flags, bin)
  id = id + 1
  local it = {id = id, kind = kind, tok = tok, flags = flags, bin = bin and {flags = bin}, getTotalDimension = function() return 10000 end}
  table.insert(kind and W.cloth or W.rough, it) return it
end
function W.unit(o)
  local u = {id = o.id, mood = o.mood or -1, flags1 = {had_mood = false}, military = {squad_id = o.squad or -1}, noble = o.noble,
             status = {labors = {}, current_soul = {skills = o.skills or {}}}, job = {current_job = o.reqs and {job_items = {elements = o.reqs}} or nil}}
  table.insert(W.units, u) return u
end
return W
"""


def world():
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-moods", "ai-mood-keep", "ai-glass-draft", "ai-bridge-report")]
    at = src[3].index("function traders_goods(item)")
    return lua, lua.execute(WORLD, *src[:3], src[3][at:src[3].index("\nend\n", at) + 5]), lambda x: lua.table_from(x, recursive=True)


@test("lua: bought silk is the fort's, a trader's or one in his bin is not, and it is put by; switched off, as before, over a reload too")
def _():
    lua, w, t = world()
    M, K = w["ai-moods"], w["ai-mood-keep"]
    own, bought = w.item("silk", None, t({})), w.item("silk", None, t({"foreign": True}))
    inbin, his = w.item("silk", None, t({"foreign": True}), t({"foreign": True})), w.item("silk", None, t({"foreign": True, "trader": True}))
    hisbin = w.item("silk", None, t({"foreign": True}), t({"trader": True, "foreign": True}))
    every = (own, bought, inbin, his, hisbin)
    look = lambda: [M.item_standing(x) for x in every]                                  # noqa: E731
    assert look() == ["free", "free", "free", "trader", "trader"], look()
    assert [bool(w.traders_goods(x)) for x in every] == [False, False, False, True, True]
    M.set_careful(False)
    M.set_imports(False)
    M.IMPORTS = M.CAREFUL = None                                                       # read again from the save
    assert look() == ["free", "trader", "trader", "trader", "trader"] and M.careful() is False
    assert [bool(w.traders_goods(x)) for x in every] == [False, True, True, True, True]
    assert K.keep(t({"silk": 3})).kept == 1
    M.set_imports(True)
    assert K.keep(t({"silk": 3})).kept == 2 and [bool(x.flags.forbid) for x in every] == [True, True, True, False, False]


@test("lua: a mood that asks for neither lets nothing go; silk, any cloth, raw glass, or a job that can't be read does")
def _():
    stone, yarn = {"item_type": 3, "mat_type": 0, "flags2": {}}, {"item_type": 1, "mat_type": -1, "flags2": {"yarn": True}}
    gem, bone = {"item_type": 2, "mat_type": 0, "flags2": {}}, {"item_type": -1, "mat_type": -1, "flags2": {"bone": True}}
    for reqs, out in (([stone, yarn, gem, bone], False), ([stone, {"item_type": 1, "mat_type": -1, "flags2": {"silk": True}}], True),
                      ([{"item_type": 1, "mat_type": -1, "flags2": {}}], True), ([{"item_type": 2, "mat_type": 4, "flags2": {}}], True),
                      ([{"item_type": 2, "mat_type": -1, "flags2": {}}], True), (None, True), ([], True)):
        lua, w, t = world()
        K = w["ai-mood-keep"]
        cloth = w.item("silk", None, t({"foreign": True}))
        assert K.keep(t({"silk": 3})).kept == 1
        w.unit(t({"id": 1, "mood": 0, **({} if reqs is None else {"reqs": reqs})}))
        K.ensure()
        glass = bool(reqs) and len(reqs) == 1 and reqs[0]["item_type"] == 2      # (118m: a glass mood wants no silk)
        assert (not cloth.flags.forbid) is (out and not glass) and K.report().moody is out, reqs


@test("lua glass_mine: whose best craft is glass gets the miners' labour, one a call; no soldier, noble, bench hand or better mason; the report's levels")
def _():
    lua, w, t = world()
    G = w["ai-glass-draft"]
    glass, better = [{"id": 1, "rating": 4}, {"id": 2, "rating": 1}], [{"id": 1, "rating": 4}, {"id": 3, "rating": 5}]
    for i, kw in enumerate(({"squad": 3}, {"noble": True}, {}, {"skills": better}, {}, {"mood": 0}), 1):
        w.unit(t({"id": i, "skills": glass, **kw}))
    w.bench = t({3: True})
    r = G.report()
    assert (r.n, r.digging) == (4, 0) and dict(r.list[1]) == {"id": 1, "glass": 4, "mining": 1}, dict(r)
    assert G.to_mine(t({"dry_run": True})).unit_id == 5 and not list(w.gave.values())
    assert G.to_mine(t({})).ok and list(w.gave.values()) == [5] and G.report().digging == 1
    assert G.to_mine(t({})).rejected is True and list(w.gave.values()) == [5]


if __name__ == "__main__":
    sys.exit(finish())
