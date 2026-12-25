"""(0.110) The second tavern, for visitors: when the brain asks for it, and what the bridge digs, keeps and refuses.

    python tests/test_110_taverns_public.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
from lupa.lua53 import LuaRuntime  # noqa: E402

import gui_behaviour as GB  # noqa: E402
import planner_taverns as T  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG, note_cycle, plan  # noqa: E402
from planner_social_places import social_places_plan  # noqa: E402
from test_110_taverns_doors import STATES, Fort  # noqa: E402


# --- the brain ------------------------------------------------------------------------------------

def asked(f, cfg=CFG, whole=False, **mem):
    """What the rule says on this report: (the public_tavern action or None, its waiting note)."""
    s = normalize(copy.deepcopy(f.s))
    note_cycle(s, f.m)
    for k, v in mem.items():
        setattr(f.m, k, v)
    if whole:
        props, notes = plan(s, f.m, cfg)[:2]
    else:
        props, notes = [], []
        T.public_rule(s, SimpleNamespace(memory=f.m, cfg=cfg), props, notes)
    return (next((p.action for p in props if p.action.get("type") == "public_tavern"), None),
            next((n for n in notes if "tavern for visitors waits" in n), None))


def ready(f):
    asked(f)                          # (the loader makes the feature's memory)
    return f.m


def grown(name="a-y256-autumn", line="public", slots=True):
    f = Fort(line, name)
    if slots:
        f.s["projects"]["open"] = []
    return f


@test("every fort of the night, asked: one tavern by the way in, on the topmost levels under the lowest entrance; not asked: nothing")
def _():
    n = 0
    for p in sorted(STATES.glob("*.gz")):
        name = p.name.split(".")[0]
        assert asked(grown(name, "private")) == (None, None) == asked(grown(name, "open"))
        f = grown(name)
        a, why = asked(f)
        people = f.s["dwarves"]["total"]
        if people < 60:
            assert a is None and f"{people} citizens, it begins at 60" in why, (name, why)
            continue
        if not any(e.get("kind") == "surface" for e in f.s["entrances"]["entrances"]):
            continue                      # (a report that keeps no list of its ways in)
        n += 1
        off = f.s["map"]["elevation_offset"]
        low = min(e["z"] for e in f.s["entrances"]["entrances"] if e["kind"] == "surface") + off
        assert a and a["hi"] == low - 3 and a["hi"] - a["lo"] == 4 and 4 <= a["tables"] <= 12, (name, a, why)
    assert n >= 4, n


@test("the whole planner asks too, once a cycle; the welcoming fort's tavern is bigger than the hermit's")
def _():
    f = grown()
    assert asked(f, whole=True)[0], asked(f, whole=True)
    sizes = []
    for o in (-150, 0, 100):
        f.s["settings"]["traits"]["outsiders"] = o
        sizes.append(asked(f)[0]["tables"])
    assert sizes[0] < sizes[-1], sizes


@test("it waits, and says why: small, no tavern of its own, one being built, a crisis, a danger, the level off, no free room")
def _():
    def why(change, **mem):
        f = grown()
        change(f.s)
        a, w = asked(f, **mem)
        assert a is None and w, (a, w)
        return w
    assert "it begins at 60" in why(lambda s: s["dwarves"].update(total=59, away=0))
    assert "own tavern comes first" in why(lambda s: s["locations"].update(
        list=[e for e in s["locations"]["list"] if e["type"] != "INN_TAVERN"], count={"TEMPLE": 1}))
    assert "another tavern" in why(lambda s: s["projects"].update(open=[{"id": 3, "kind": "tavern", "phase": "dig"}]))
    assert "crisis" in why(lambda s: None, crisis={"since": 5})
    assert "danger" in why(lambda s: s.update(civ_alert=True))
    assert "off on the Rules tab" in why(lambda s: s["settings"]["levels"].update(tavern=False))
    assert "height isn't known" in why(lambda s: s["entrances"].update(entrances=[]))
    f = grown()
    T.record({"type": "public_tavern"}, {"ok": False, "room": False, "error": "no free room by the way in: the nearest is at elevation 9"},
             ready(f), f.now())
    assert "no free room by the way in" in asked(f)[1] and "28 day" in asked(f)[1]
    f.pass_days(29)
    assert asked(f)[0]


@test("the building places full: it waits its turn, and after eight weeks takes one of the two past them")
def _():
    f = grown(slots=False)
    f.s["projects"]["open"] = [{"id": i, "kind": "workshops", "phase": "dig"} for i in range(int(f.s["projects"]["max_open"]))]
    a, w = asked(f)
    assert a is None and "takes the next place" in w, w
    f.pass_days(57)
    assert asked(f)[0]["urgent"] is True
    f.s["projects"]["open"] = []
    assert "urgent" not in asked(f)[0]


@test("it stands: no second one; its own drink and goblets asked for once it is furnished; the taverns drawn together leave it out")
def _():
    f = Fort("public", public=(40,))
    f.s["projects"]["open"] = []
    pub = f.s["locations"]["list"][-1]
    pub["have"], pub["want"] = dict(pub["have"], goblets=2), dict(pub["want"], goblets=10)
    lv = f.s["taverns"]["levels"][0]

    def says():
        s = normalize(copy.deepcopy(f.s))
        note_cycle(s, f.m)
        s["orders"] = []
        props = []
        T.public_rule(s, SimpleNamespace(memory=f.m, cfg=CFG), props, [])
        return {p.rule: p.action for p in props}
    lv.update(phase="furnish", drink="none")
    assert says() == {}
    lv["phase"] = "decorate"
    got = says()
    assert got["taverns_drink"] == {"type": "tavern_drink", "id": 40} and got["taverns_goblets"]["amount"] == 8, got
    lv["drink"], pub["have"]["goblets"] = "drink", 10
    assert says() == {}
    s = normalize(f.s)
    with_, s["taverns"] = social_places_plan(s, CFG), {}
    assert social_places_plan(s, CFG) != with_, "the visitors' tavern would be counted"


@test("a trading fort's own tavern goes among its halls, not by the gate, once visitors have one there; else as ever")
def _():
    import masterplan
    from culture import profile_from
    traits, mem, out = {"trade": 120, "outsiders": 100}, Memory(), {}
    mem.culture = {"seed": "Test#1", "eras": [{"year": 150, "title": "Plain era"}]}
    mem.atlas = {"survey": {"elevation_offset": -100, "tick": 1, "layers": [
        {"name": "Cavern1", "z_top": 120, "z_bottom": 115, "discovered": True}]}, "entrances": {}}
    site = {"stairs": [{"x": 100, "y": 100, "z_top": 160, "z_bottom": 130, "elev_top": 60, "elev_bottom": 30, "count": 8}],
            "citizen_elevation": 50, "soil": [58, 59], "elevation_offset": -100}
    st = {"date": {"year": 150, "tick": 0, "day": 1, "month": "Granite", "season": "spring"}, "dwarves": {"total": 90}}
    assert masterplan.ensure(st, mem, site, traits, profile_from(traits, mem.culture))
    plan_ = masterplan.hint(mem, "tavern", traits=traits, profile=profile_from(traits, mem.culture), action={}, citizens=90)
    act = {"type": "start_project", "kind": "tavern", "tables": 8, "customs": plan_["customs"], "plan": plan_}
    # the visitors' own takes the band by the gate, with the plan's stair and the way toward the way in
    f = grown()
    f.m.atlas, f.m.culture = mem.atlas, mem.culture
    b, _w = asked(f)
    assert b["hi"] == plan_["elev_hi"] and b["plan"]["spine"] == {"x": 100, "y": 100}, b
    for line in ("private", "public"):
        s = {"settings": {"traits": {"trade": 120, "outsiders": 100}, "taverns": line}, "dwarves": {"total": 90}}
        p = SimpleNamespace(action=copy.deepcopy(act))
        T.private_deep(s, SimpleNamespace(memory=mem, cfg=CFG), [p], [])
        out[line] = p.action
    assert out["private"] == act and "market_gate" in act["customs"]
    a = out["public"]
    assert "market_gate" not in a["customs"] and a["plan"]["elev_target"] < act["plan"]["elev_lo"], (a["plan"], act["plan"])


# --- the bridge --------------------------------------------------------------------------------------

WORLD = r"""
local src = ...
local W = {site = {}, how = 'public', projects = {}, zones = {}, piles = {}, locs = {}, bds = {}, starts = 0, flags = {}, dry_elev = 33, no_floor = {}}
local env = setmetatable({}, {__index = _G})
local function list(t) return setmetatable({}, {__index = function(_, k) return t[k + 1] end, __len = function() return #t end}) end
local function vec(n, v) local t = {}; for i = 0, n - 1 do t[i] = v end; return setmetatable(t, {__len = function() return n end}) end
W.vec = vec
env.df = {
  global = {cur_year = 256, cur_year_tick = 33600 * 7 + 1200 * 3, world = {buildings = {all = W.bds, other = {ANY_ZONE = W.zones, STOCKPILE = W.piles}}}},
  abstract_building_type = {[1] = 'INN_TAVERN', [2] = 'TEMPLE'},
  civzone_type = {Bedroom = 1, Dormitory = 2, Tomb = 3, Office = 4, Barracks = 5, Dungeon = 6},
  building_type = {DisplayFurniture = 77},
  building = {find = function(id) for _, z in ipairs(W.zones) do if z.id == id then return z end end end},
}
env.dfhack = {world = {getCurrentSite = function() return {buildings = W.locs} end},
  maps = {getTileFlags = function(x, y, z) return {pile = W.pile_at and W.pile_at(x, y) or false} end}}
local U = {site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v; return true end}
local B = {
  load_projects = function() return {list = W.projects} end,
  project_areas = function(p) return {p.area} end,
  tile_info = function(x, y, z) return {shape = 'FLOOR', building = W.no_floor[x .. ',' .. y]} end,
  qf_try = function(mode, cells, z, x, y, dry)
    W.placed = mode .. ' ' .. cells[1].text
    if not dry then
      local food = {meat = vec(5, 1), drink_plant = vec(4, 1), drink_animal = vec(2, 1), prepared_meals = true}
      table.insert(W.piles, {id = 500, name = 'AI tavern drink', x1 = x, y1 = y, x2 = x + 2, y2 = y + 1, z = z,
        settings = {food = food, flags = {food = true, stone = false, refuse = true}}, storage = {max_bins = 5, max_barrels = 0}})
    end
    return true
  end,
  start_project = function(p, now, dry)
    W.asked, W.now = p, now
    if W.refuse then return {ok = false, rejected = true, error = W.refuse} end
    local area = {x1 = 50, y1 = 50, x2 = 62, y2 = 58, z = 160}
    if dry then return {ok = true, dry_run = true, elevation = W.dry_elev, z = 160, area = area, tiles = 90} end
    W.starts = W.starts + 1
    table.insert(W.projects, {id = 95, kind = 'tavern', phase = 'dig', area = area})
    return {ok = true, project_id = 95, elevation = W.dry_elev, z = 160}
  end}
env.reqscript = function(n)
  return ({['ai-util'] = U, ['ai-builder'] = B, ['ai-overseer-settings'] = {load_settings = function() return {taverns = W.how} end}})[n]
end
W.M = setmetatable({}, {__index = env})
assert(load(src, 'ai-feat-taverns', 't', W.M))()
function W.loc(id, t, zones)
  table.insert(W.locs, {id = id, flags = {}, getType = function() return t end, getContents = function() return {building_ids = zones} end})
end
function W.zone(id, t, x1, y1, x2, y2, z)
  local b = {id = id, type = t, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = z}
  table.insert(W.zones, b); return b
end
return W
"""
ASK = "{lo = 29, hi = 33, tables = 8, plan = {spine = {x = 60, y = 60}, avenue = 9, dirs = {'north', 'up'}, corridors = 'dog-leg'}"


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-feat-taverns.lua").read_text(encoding="utf-8")
    return lua, lua.execute("return function(...) " + WORLD + " end")(src)


def act(lua, w, name, code):
    return w.M.FEATURE.actions[name](lua.eval(code))


@test("dug by the way in, off the floors' halls, once; dry first; a room deeper than asked for is refused and nothing is dug")
def _():
    lua, w = world()
    r = act(lua, w, "public_tavern", ASK + ", dry_run = true}")
    assert r.ok and r.dry_run and w.starts == 0 and not w.site["ai-overseer/taverns"]
    w.dry_elev = 20
    r = act(lua, w, "public_tavern", ASK + "}")
    assert r.ok is False and r.room is False and "nearest is at elevation 20, not 29 to 33" in r.error and w.starts == 0, r.error
    w.dry_elev = 33
    r = act(lua, w, "public_tavern", ASK + ", urgent = true}")
    p = w.asked
    assert r.ok and r.public and w.starts == 1 and p.kind == "tavern" and p.floor is False and p.max_elev == 33 and p.urgent is True
    assert (p.plan.elev_lo, p.plan.elev_hi, p.plan.elev_target, p.plan.avenue, p.plan.corridors) == (29, 33, 33, 3, "dog-leg")
    assert list(p.plan.dirs.values()) == ["north"] and (p.plan.spine.x, p.plan.spine.y) == (60, 60)
    assert (w.now.year, w.now.month, w.now.day, w.now.season) == (256, "Sandstone", 4, "autumn"), dict(w.now)
    assert "has its public tavern" in act(lua, w, "public_tavern", ASK + "}").error and w.starts == 1
    for bad in ("{}", "{lo = 9, hi = 3, tables = 6}", "{lo = 1, hi = 40, tables = 6}", "{lo = 1, hi = 3, tables = 90}"):
        assert act(lua, w, "public_tavern", bad).rejected, bad


@test("never beside a bedroom, a dormitory, the tombs or an artifact on show, on its level; three tiles off or a level down is far enough")
def _():
    def beside(put):
        lua, w = world()
        put(lua, w)
        r = act(lua, w, "public_tavern", ASK + "}")
        assert w.starts == (1 if r.ok else 0)
        return None if r.ok else r.error
    lua, w = world()
    act(lua, w, "public_tavern", ASK + "}")
    b = w.M.boxes()[1]
    assert (b.x1, b.y1, b.x2, b.y2, b.z) == (47, 47, 65, 61, 160), "the builder keeps later rooms out of these"
    assert "beside bedrooms" in beside(lambda lua, w: lua.eval(
        "function(p) p[1] = {id = 4, kind = 'bedrooms', phase = 'done', area = {x1 = 64, y1 = 40, x2 = 80, y2 = 70, z = 160}} end")(w.projects))
    assert "beside Dormitory" in beside(lambda lua, w: w.zone(7, 2, 40, 50, 47, 55, 160))
    assert "beside a display" in beside(lambda lua, w: lua.eval(
        "function(b) b[1] = {x1 = 55, x2 = 55, y1 = 61, y2 = 61, z = 160, getType = function() return 77 end} end")(w.bds))
    assert beside(lambda lua, w: w.zone(7, 2, 40, 50, 46, 55, 160)) is None
    assert beside(lambda lua, w: w.zone(7, 2, 40, 50, 60, 55, 159)) is None


def standing(lua, w):
    act(lua, w, "public_tavern", ASK + "}")
    w.projects[1].phase = "done"
    w.zone(300, 9, 50, 50, 62, 58, 160)
    w.zone(83, 9, 111, 158, 119, 166, 169)
    w.loc(1, 1, lua.eval("{83}"))
    w.loc(6, 1, lua.eval("{300}"))
    w.loc(3, 2, lua.eval("{}"))


@test("the location is known by its place, also once the level has left the list of projects; the old tavern is never it")
def _():
    lua, w = world()
    assert len(list(w.M.report().public.values())) == 0
    act(lua, w, "public_tavern", ASK + "}")
    r = w.M.report()
    assert r.levels[1].phase == "dig" and r.levels[1].id is None and len(list(r.public.values())) == 0
    lua, w = world()
    standing(lua, w)
    assert list(w.M.report().public.values()) == [6] and w.M.report().levels[1].drink == "none"
    lua.eval("function(p) p[1] = nil end")(w.projects)
    assert list(w.M.report().public.values()) == [6] and w.M.report().levels[1].phase == "done"
    assert w.M.public_ids()[6] is True and w.M.public_ids()[1] is None
    # nothing is shown in it, open or shut for a while; in an open fort in no room visitors come to
    for how, shut in (("private", {6}), ("public", {6}), ("open", {1, 3, 6})):
        w.how = how
        assert {i for i, k in ((1, "INN_TAVERN"), (6, "INN_TAVERN"), (3, "TEMPLE")) if w.M.no_artifacts(i, k)} == shut, how
    assert not w.M.no_artifacts(9, "GUILDHALL")
    # given up while it was dug: another may come
    lua, w = world()
    act(lua, w, "public_tavern", ASK + "}")
    w.projects[1].phase = "cancelled"
    assert len(list(w.M.report().levels.values())) == 0 and act(lua, w, "public_tavern", ASK + "}").ok


@test("its drink: a small pile off the dancing floor that takes drink and nothing else, put right when it doesn't")
def _():
    lua, w = world()
    standing(lua, w)
    assert act(lua, w, "tavern_drink", "{id = 1}").rejected, "the citizens' own is no public one"
    r = act(lua, w, "tavern_drink", "{id = 6, dry_run = true}")
    assert r.ok and r.dry_run and len(list(w.piles.values())) == 0
    r = act(lua, w, "tavern_drink", "{id = 6}")
    assert r.ok and r.placed and r.drink_only and w.placed == 'place f{name="AI tavern drink"}(3x2)'
    sp = w.piles[1]
    assert sp.y1 != 54 and sp.y2 != 54, "in the middle row"
    st = sp.settings
    assert [st.food.meat[i] for i in range(5)] == [0] * 5 and [st.food.drink_plant[i] for i in range(4)] == [1] * 4
    assert st.food.prepared_meals is False and st.flags.food is True and st.flags.refuse is False
    assert (sp.storage.max_bins, sp.storage.max_barrels) == (0, 6) and w.M.report().levels[1].drink == "drink"
    assert act(lua, w, "tavern_drink", "{id = 6}").rejected
    st.food.meat[0] = 1
    assert w.M.report().levels[1].drink == "wrong"
    r = act(lua, w, "tavern_drink", "{id = 6}")
    assert r.ok and r.placed is None and r.drink_only and len(list(w.piles.values())) == 1


# --- the line on the Rules tab -------------------------------------------------------------------------

@test("the Rules line: private by default and for an older save, three choices, saved, sent, set from outside, shown and refreshed")
def _():
    S = GB.settings_module()
    L, G, TP = GB._boot()
    assert S.defaults().taverns == "private" and S.sanitize(TP.t({})).taverns == "private"
    assert S.sanitize(TP.t({"taverns": "x"})).taverns == "private" and S.sanitize(None).taverns == "private"
    for v in ("private", "public", "open"):
        assert S.for_ai(S.sanitize(TP.t({"taverns": v}))).taverns == v
    w = GB.control("RulesPage", "taverns", values=["public", "open", "private"], default="private", kind="CycleHotkeyLabel")
    assert w.label == "Taverns:" and [n for n, _v in w.options] == ["private", "private and one public", "open to all visitors"], w
    assert S.load_preset("Monastery", S.load_settings()).taverns == "open"
    for p in ("War-hold", "Merchant city", "Hermit hold", "Deep mine", "Garden fort"):
        for v in ("private", "public"):
            assert S.load_preset(p, S.sanitize(TP.t({"taverns": v}))).taverns == v, (p, v)


@test("docs: the line is in controls.md with its three words")
def _():
    text = " ".join((ROOT / "docs" / "controls.md").read_text(encoding="utf-8").split())
    at = text[text.index("- **Taverns:** (`taverns`"):][:2200]
    for w in ("private and one public", "open to all visitors", "60 citizens", '{"rules": {"taverns": "public"}}', "Monastery"):
        assert w in at, w


if __name__ == "__main__":
    finish()
