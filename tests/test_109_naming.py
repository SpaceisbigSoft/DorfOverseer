"""(dev109) name_hall and name_squad (lua/ai-feat-naming.lua) in Lua 5.3, on strict fakes of DF's own
structures (tests/strict_fakes.py: a field 53.17 does not have raises).

    python tests/test_109_naming.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402
from strict_fakes import install  # noqa: E402

LUA_DIR = ROOT / "lua"
SRC = (LUA_DIR / "ai-feat-naming.lua").read_text(encoding="utf-8")

GAME = r"""
local src, H = ...
local W = {store = {}, bld = {}, squads = {}, areas = {{x1 = 0, y1 = 0, x2 = 50, y2 = 50, z = 5}}, put_fails = false, puts = 0}
local TYPES = {MeetingHall = 1, DiningHall = 2, Pen = 3, Barracks = 4, Bedroom = 5}
local civ = {}
for k, v in pairs(TYPES) do civ[k] = v; civ[v] = k end
function W.zone(id, kind, name, z, x)
    x = x or 10
    local b = H.strict('building_civzonest', {id = id, type = TYPES[kind], name = name, x1 = x, y1 = 10, x2 = x + 4, y2 = 14, z = z or 5})
    W.bld[id] = setmetatable({}, {__index = function(_, k) if k == 'getType' then return function() return 9 end end return b[k] end,
                                  __newindex = function(_, k, v) b[k] = v end})
end
function W.squad(id, alias) W.squads[id] = H.strict('squad', {id = id, alias = alias}); W.fort.squads[#W.fort.squads + 1] = id end
W.fort = {squads = {}}
-- the game's font: é is one byte there; a letter it lacks comes out as '?'
local function utf2df(s) return (s:gsub('é', '\130'):gsub('ö', '\148')) end
local function df2utf(s) return (s:gsub('\130', 'é'):gsub('\148', 'ö')) end
local env = setmetatable({}, {__index = _G})
env.df = {building = {find = function(id) return W.bld[id] end}, building_type = {Civzone = 9}, civzone_type = civ,
          squad = {find = function(id) return W.squads[id] end}}
env.dfhack = {utf2df = utf2df, df2utf = df2utf,
              military = {getSquadName = function(id) return W.squads[id].alias end},
              world = {getCurrentSite = function()
                  return {buildings = {{id = 3, getContents = function() return {building_ids = {1, 2}} end},
                                       {id = 8, getContents = function() return nil end}}} end}}
env.reqscript = function(n)
    if n == 'ai-util' then
        return {fort_entity = function() return W.fort end,
                site_get = function(k, d) return W.store[k] or d end,
                site_put = function(k, v) if W.put_fails then return false, 'full' end W.puts = W.puts + 1; W.store[k] = v; return true end}
    end
    assert(n == 'ai-noble-demands', n)
    return {ai_areas = function() return W.areas end, inside_areas = function(b, as)
        for _, a in ipairs(as) do if a.z == b.z and b.x1 >= a.x1 and b.x2 <= a.x2 then return true end end return false end}
end
assert(load(src, 'ai-feat-naming', 't', env))()
W.M = env
return W
"""


class Game:
    def __init__(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        H = self.lua.table()
        install(self.lua, H)
        self.W = self.lua.execute(GAME, SRC, H)

    def act(self, what, **a):
        r = self.W.M[what](self.lua.table_from(a))
        return dict(r.items())


@test("a name: letters (the game's own accents too), digits, spaces, apostrophes, hyphens, 40 at most")
def _():
    g = Game()
    clean = g.W.M.clean_name
    assert clean("  The  Hall of Té-7  ") == "The Hall of Té-7" and clean("Urist's Rest") == "Urist's Rest"
    assert clean("é" * 40) == "é" * 40 and clean("Aid of the Deep") == "Aid of the Deep"
    for bad in ("", "   ", "12 3", "é" * 41, "a" * 500, "Hall}", 'say "x"', "a\nb", "Зал", "a_b", "½ hall", "AI dump", "ai",
                "AI-gate", None, 5, True):
        got = clean(bad)
        assert isinstance(got, tuple) and got[0] is None and got[1], bad
    assert g.lua.eval(r"function(f) return f('ab\255') end")(clean)[0] is None, "broken text"


@test("name_hall: a hall in a level the AI dug, written in the game's own letters and kept with the save")
def _():
    g = Game()
    g.W.zone(1, "MeetingHall", "")
    r = g.act("name_hall", zone_id=1, name="Té Hall", dry_run=True)
    assert r["ok"] and r["dry_run"] and g.W.bld[1].name == "" and g.W.puts == 0, r
    r = g.act("name_hall", zone_id=1, name="Tö Hall")
    assert r["ok"] and r["was"] == "" and g.W.puts == 1, r
    assert g.lua.eval(r"function(W) return W.bld[1].name == 'T\148 Hall' end")(g.W)
    r = g.act("name_hall", zone_id="1", name="Another Hall")            # its own name may change
    assert r["ok"] and r["was"] == "Tö Hall", r


@test("name_hall leaves alone: the player's names and rooms, zones the AI finds by name, what is no hall")
def _():
    g = Game()
    g.W.zone(1, "MeetingHall", "Bob's Bar")
    g.W.zone(2, "Barracks", "AI drill")
    g.W.zone(3, "Pen", "")
    g.W.zone(4, "MeetingHall", "", 6)                                    # another level
    g.W.zone(5, "MeetingHall", "Hall of Shulmik the Jackalowls")         # the builder's own words
    g.W.zone(6, "MeetingHall", "The Copper Garden")
    for zid in (1, 2, 3, 4, 99, None, True, 1.5):
        before = g.W.bld[zid].name if isinstance(zid, int) and zid is not True and zid < 9 else None
        r = g.act("name_hall", zone_id=zid, name="New Hall")
        assert r["ok"] is False and r["rejected"] and r["error"], (zid, r)
        if before is not None:
            assert g.W.bld[zid].name == before
    assert g.act("name_hall", zone_id=5, name="New Hall")["ok"] and g.act("name_hall", zone_id=6, name="Old Garden")["ok"]
    assert g.act("name_hall", zone_id=5, location_id=3, name="x")["rejected"] and g.act("name_hall", zone_id=5, name="a{b}")["rejected"]


@test("a location: all its zones, or none when one of them can't be named")
def _():
    g = Game()
    g.W.zone(1, "MeetingHall", "")
    g.W.zone(2, "DiningHall", "Mine")
    assert g.act("name_hall", location_id=3, name="Feast Hall")["rejected"] and g.W.bld[1].name == ""
    g.W.bld[2].name = ""
    r = g.act("name_hall", location_id=3, name="Feast Hall")
    assert r["ok"] and (g.W.bld[1].name, g.W.bld[2].name) == ("Feast Hall", "Feast Hall"), r
    assert g.act("name_hall", location_id=4, name="Feast Hall")["rejected"]
    # a building of the site that is no location holds no contents: refused, no Lua error
    assert g.act("name_hall", location_id=8, name="Feast Hall")["rejected"]


@test("name_squad: the alias of a squad of this fort; the player's stays; dry run writes nothing")
def _():
    g = Game()
    g.W.squad(181, "")
    g.W.squad(182, "The Red Axes")
    assert g.act("name_squad", squad_id=181, name="Iron Wards", dry_run=True)["ok"] and g.W.squads[181].alias == ""
    assert g.act("name_squad", squad_id=181, name="Iron Wards")["ok"] and g.W.squads[181].alias == "Iron Wards"
    assert g.act("name_squad", squad_id=181, name="Grim Wards")["was"] == "Iron Wards"
    r = g.act("name_squad", squad_id=182, name="Other Axes")
    assert r["rejected"] and g.W.squads[182].alias == "The Red Axes", r
    assert g.act("name_squad", squad_id=7, name="Nobody Here")["rejected"] and g.act("name_squad", name="Nobody")["rejected"]


@test("a squad's name can't confuse the mission screen's reader: no word of that screen, unlike the other squads'")
def _():
    g = Game()
    g.W.squad(1, "")
    g.W.squad(2, "Red Axes")
    for bad in ("Raiders", "The Removed", "No specific orders", "red axes", "Red Axes Two", "Axes", "é7 é"):
        r = g.act("name_squad", squad_id=1, name=bad)
        assert r["ok"] is False and r["rejected"], (bad, r)
    words = re.search(r"RIGHT_WORDS = \{(.*?)\}", (LUA_DIR / "ai-mission-send-steps.lua").read_text(encoding="utf-8"), re.S).group(1)
    ours = SRC[SRC.index("SCREEN_WORDS = {"):].split("}")[0]
    for w in re.findall(r"'([^']+)'", words):
        assert f"'{w.lower()}'" in ours, f"the mission screen's {w} is not kept out of squad names"


@test("a name the game or the save won't take is taken back")
def _():
    g = Game()
    g.W.squad(1, "")
    g.W.put_fails = True
    r = g.act("name_squad", squad_id=1, name="Iron Wards")
    assert r["ok"] is False and "kept" in r["error"] and g.W.squads[1].alias == "", r
    g.W.put_fails = False
    g.W.M.dfhack.utf2df = g.lua.eval("function(s) return s:sub(1, 3) end")
    r = g.act("name_squad", squad_id=1, name="Iron Wards")
    assert r["ok"] is False and g.W.squads[1].alias == "", r


@test("no code finds a squad by its name, and a zone only by an 'AI ...' name of the AI's own")
def _():
    # a zone's or squad's name compared with a fixed text or a constant: each constant must begin with 'AI '
    texts = {f.name: f.read_text(encoding="utf-8") for f in LUA_DIR.glob("*.lua")}
    consts = {}
    for t in texts.values():
        consts.update(re.findall(r"^(?:local )?([A-Z_]*(?:NAME|ZONE|BURROW)[A-Z_]*) *= *'([^']+)'", t, re.M))
    for name in ("FILLED_WELL_ZONE", "PASTURE_NAME", "AI_PASTURE_NAME", "PIT_NAME", "DUMP_NAME"):
        assert consts[name].startswith("AI "), (name, consts.get(name))
    for fname, t in texts.items():
        assert not re.search(r"(alias|getSquadName\([^)]*\)) *(==|~=) *['\"]\w", t), f"{fname} compares a squad's name"
    for f in (ROOT / "brain").glob("*.py"):
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"\bq(\.get\(|\[)[\"']name[\"'][\])] *(==|!=|in )", t), f"{f.name} compares a squad's name"


if __name__ == "__main__":
    finish()
