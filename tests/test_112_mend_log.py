"""0.112, the longest game of 0.111 read whole (fort B alone, 21 Malachite 257 to 20 Felsite 258): what it showed, mended.

    python tests/test_112_mend_log.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))

import planner_army as PA  # noqa: E402
import planner_shelter as PS  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

TESTS = []


def test(name):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


# --- 28 Slate 258: Smoxspu (dust that kills) could reach the dwarves; five squads sent into the stair it came by ---

BEAST = {"id": 16696, "name": "Smoxspu, Forgotten Beast", "race": "FORGOTTEN_BEAST_29", "great_danger": True, "destroyer": True,
         "flier": True, "layer": "Cavern1", "kinds": ["ForgottenBeast"], "size": 1149985, "strength": 1280,
         "can_reach_dwarves": True, "distance_to_nearest_dwarf": 45, "breath": ["dust", "deadly"], "breath_fx": "kill",
         "facts": 1, "facts_v": 2, "pos": {"x": 150, "y": 110, "z": 133}}
CHOKE = {"x": 134, "y": 131, "z": 139, "from_src": 2, "to_shelter": 11, "width": 1}


def squad(i, power, ranged=0.0, **kw):
    return dict({"id": i, "name": f"squad {i}", "members": 9, "orders": 0, "ai_orders": 0,
                 "power": {"power": power, "melee_power": power - ranged, "ranged_power": ranged, "ranged": 10 if ranged else 0,
                           "armed": 9, "armor": 9, "members": 9}}, **kw)


def fort(beast=None, barracks=True, bows=52.0, **kw):
    plan = {"danger": True, "ready": True, "current": {"levels": [150]},
            "candidates": [{"z": 150, "tiles": 200, "d_threat": 13, "civ_p90": 5, "drink": 900, "food": 900, "wells": 1,
                            "way_in": {"x": 134, "y": 131, "z": 137, "kind": "cavern"}, "chokes": [CHOKE]}],
            "barracks": [{"x": 124, "y": 164, "z": 168, "walkable": True, "squads": [192, 203]}] if barracks else []}
    return {"date": {"year": 258, "tick": 66335}, "map": {"elevation_offset": -129}, "shelter_plan": plan, "civ_alert": True,
            "civ_alert_ready": True, "civ_alert_shelter": "ai", "dwarves": {"total": 99, "adults": 90},
            "settings": {"traits": {"militarism": 124}}, "others_on_map": {"threats": [beast or BEAST]},
            "military": {"squads": [squad(192, 20.4), squad(200, bows, bows), squad(203, 129.3), squad(214, 101.6), squad(215, 87.4)]}, **kw}


def shelter(s, **cfg):
    props, notes = [], []
    PA._shelter_squads_rule(s, Memory(), {**PLANNER_CONFIG, **cfg}, props, notes)
    return props, notes


@test("a beast whose dust kills: nobody is sent to the choke two steps from its cavern; the barracks, all five squads")
def _():
    p, _n = shelter(fort())
    posts = [(x.action["station"], x.action["squads"]) for x in p if x.action["type"] == "shelter_squads"]
    assert posts == [({"x": 124, "y": 164, "z": 168}, [192, 200, 203, 214, 215])], posts
    assert "so nobody waits for it at a choke" in p[0].reason and "stand back" in p[0].reason, p[0].reason
    old = [x.action["station"] for x in shelter(fort(), post_off_breath_on=False)[0]]
    assert old == [{"x": 134, "y": 131, "z": 139}], old


@test("those already at the choke leave it, with no barracks too; a beast with none of it is still held at the choke")
def _():
    s = fort(barracks=False)
    for q in s["military"]["squads"]:
        q.update(sheltering=True, stationed={"x": 134, "y": 131, "z": 139}, ai_orders=1, orders=1)
    p, _n = shelter(s)
    assert sorted(x.action["squad_id"] for x in p if x.action["type"] == "squad_orders") == [192, 200, 203, 214, 215], [x.action for x in p]
    assert not [x for x in p if x.action["type"] == "shelter_squads"], [x.action for x in p]
    plain = {k: v for k, v in BEAST.items() if k not in ("breath", "breath_fx")}
    s = fort(plain)
    s["military"]["squads"] = [squad(i, 9.0) for i in (192, 203)]           # (too few to go at it: they hide)
    p, _n = shelter(s)
    assert [x.action["station"] for x in p] == [{"x": 134, "y": 131, "z": 139}], [x.action for x in p]


@test("crossbows that match it alone keep the choke; called back from a lost fight, a squad goes to the barracks as well")
def _():
    webs = dict({k: v for k, v in BEAST.items() if k != "breath_fx"}, breath=["web"])     # (0.112 apart: a breath that kills, none)
    p, _n = shelter(fort(webs, bows=5000.0))
    assert [x.action["squads"] for x in p if x.action["type"] == "shelter_squads"] == [[192, 203, 214, 215]], [x.action for x in p]
    s = fort()
    assert PS.squad_station_spot(s, PLANNER_CONFIG, archers=True)["kind"] == "choke"
    back = PA.fall_back(s, PLANNER_CONFIG, [203], "a lost fight")
    assert [x.action["station"] for x in back] == [{"x": 124, "y": 164, "z": 168}], back


@test("the danger gone or out of reach: the choke rule is as it was")
def _():
    s = fort(dict(BEAST, can_reach_dwarves=False))
    assert PS.squad_station_spot(s, PLANNER_CONFIG)["kind"] == "choke"


# --- 12 Timber 257 to 28 Slate 258: the rescue stair's hatch ---

def seal_state(**row):
    return {"date": {"year": 257, "tick": 302400}, "map": {"elevation_offset": -129}, "threats": {"sealed": {"all caverns": {"days": 1}}, **row},
            "seal_walls": {"on": True, "sealed": True, "kept": True, "walls": 0, "built": 0, "rows": [
                {"door": 1458, "kind": "Hatch", "locked": False, "state": "open", "unbuilt": True, "x": 134, "y": 131, "z": 143}]},
            "deep": {"caverns": [{"name": "Cavern1", "open": False, "z_top": 146, "z_bottom": 123}],
                     "unseen": [{"id": 16628, "name": "Alu", "kind": "forgotten beast", "layer": "Cavern2", "flier": True}]}}


@test("a seal's hatch not built yet ('found open' 68 times): no call to lock it, no word that somebody opens it; its builder goes first")
def _():
    from types import SimpleNamespace as N
    import planner_seal_doors as D
    import planner_seal_proof as P
    from features import f_finished as FF
    door = {"id": 1458, "why": "found open", "tick": 104000000, "n": 4, "shut": False, "built": False, "x": 134, "y": 131, "z": 143}
    s = seal_state(seal_doors={"list": [door]})
    ctx = N(cfg=PLANNER_CONFIG, memory=Memory(), now=104000000)
    notes = []
    D.not_shut(s, ctx, [], notes)
    assert len(notes) == 1 and "not built yet" in notes[0] and "again and again" not in notes[0], notes
    door["built"] = True
    D.not_shut(s, ctx, [], notes)
    assert "stays unlocked though the AI locks it again and again" in str(notes[1]), notes
    p, notes = [], []
    P.keep_rule(s, ctx, p, notes)
    first = len(p)                                       # (its facts are new: told once)
    P.record({"type": "seal_keep", "on": True}, {"ok": True}, ctx.memory, 0)
    P.keep_rule(s, ctx, p, notes)
    assert (first, len(p)) == (1, 1) and "holds nothing till then" in notes[0], (p, notes)
    s["seal_walls"]["rows"][0]["unbuilt"] = None         # built and open: asked for each time, as before
    P.keep_rule(s, ctx, p, notes)
    assert len(p) == 2, p
    s["seal_walls"]["rows"][0]["unbuilt"] = True
    s["finished"] = {"mode": True, "pieces": {}, "levels": []}
    s["built_watch"] = {"tick": 1, "n": 2, "list": [{"days": 3, "id": 1427, "kind": "Statue", "reach": True, "x": 1, "y": 1, "z": 166, "e": 37},
                                                    {"days": 1, "id": 1458, "kind": "Hatch", "reach": True, "x": 134, "y": 131, "z": 143, "e": 14}]}
    ctx.memory.ext["finished"] = {"first_at": ctx.now - 2 * 1200}
    p = []
    FF.finished_rule(s, ctx, p, [])
    assert [x.action for x in p] == [{"type": "pieces_first", "ids": [1458], "any": True}], [x.action for x in p]
    s["seal_walls"]["rows"] = []
    p = []
    FF.finished_rule(s, ctx, p, [])                      # (0.114) no seal's any more, a hatch still: a guarding piece, after one day
    assert [x.action for x in p] == [{"type": "pieces_first", "ids": [1458], "any": True, "guard": True}], [x.action for x in p]
    p, ctx.cfg = [], dict(PLANNER_CONFIG, finished_guard_on=False)
    FF.finished_rule(s, ctx, p, [])
    assert p == [], "ten days for the rest, as before"


APART = r"""
local src, W = ...
local env = setmetatable({}, {__index = _G})
env.dfhack, env.df = {}, {building = {find = function(id) return {id = id} end}}
local mods = {
  ['ai-util'] = {abs_tick = function() return 5000 end, site_get = function(_, d) return d end, site_put = function(_, v) W.saved = v end,
                 lock_door = function(b, on) W.lock = {b.id, on} return b, true end},
  ['ai-cavern-ways'] = {switch = function() return W.on end}, ['ai-cavern-way'] = {SITE_KEY = 'way'},
  ['ai-threats'] = {STATE_KEY = 't', load_state = function() return W.td end, hold_seal_doors = function() W.held = true end},
  ['ai-cavern-feet'] = {holding_open = function() return W.builders == true end},
  ['ai-well-safety'] = {builder = function() return {load_projects = function() return {list = {{id = 101}}} end} end,
                        geom = function() return {x = 137, y = 129, hz = 143} end, door_blocked = function() return W.who end,
                        fort_doors = function() return {{x = 138, y = 129, z = 163, project_id = 101, rescue = W.rescue}} end}}
env.reqscript = function(n) return mods[n] or error('no module ' .. n) end
env.GAME = {layers = function() return {list = {{name = 'Cavern1', z_top = 146, z_bottom = 123}, {name = 'Cavern2', z_top = 118, z_bottom = 114}}} end,
            layer_at = function(p) return p.z >= 123 and p.z <= 146 and 'Cavern1' or p.z >= 114 and p.z <= 118 and 'Cavern2' or 'between_layers' end,
            beasts = function() return W.beasts end, size = function() return 1, 1 end, block = function() return nil end}
assert(load(src, 'apart', 't', env))()
env.WORK = {pairs = {['Cavern1,146,123|Cavern2,118,114'] = {at = 5000, apart = true, why = 'rock'}}}
return env
"""


@test("(lua) caverns_apart_on: a sealed well hatch opens to our own beyond it while the only beast is in another cavern; not without the switch, "
      "with nobody there, or with a beast in that cavern")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    t = L.table_from
    alu = t({"id": 16628, "kind": "forgotten beast", "cavern": True, "x": 278, "y": 262, "z": 117})
    W = t({"on": True, "who": "Likot, Dwarven Child", "beasts": t([alu]), "td": t({"sealed": t({"all caverns": t({"ids": t([848, 1436])})})})})
    A = L.execute(APART, (ROOT / "lua" / "ai-cavern-apart.lua").read_text(encoding="utf-8"), W)
    assert A.lets(138, 129, 163) is True and A.spares(138, 129, 163) is True and A.lets(131, 128, 161) is False
    assert A.release(1436) is True and list(W.td.sealed["all caverns"].ids.values()) == [848] and list(W.lock.values()) == [1436, False] and W.held
    assert A.release(7) is False
    W.who = None
    assert A.lets(138, 129, 163) is False
    W.rescue, W.builders = True, True                    # (the builders of the walls at a rescue stair's foot)
    assert A.lets(138, 129, 163) is True
    W.beasts = t([alu, t({"id": 16696, "kind": "forgotten beast", "cavern": True, "x": 150, "y": 110, "z": 133})])
    assert A.lets(138, 129, 163) is False and A.frees(t({"x": 1, "y": 1, "z": 137})) is False
    W.beasts, W.on = t([alu]), False
    assert A.lets(138, 129, 163) is False and A.frees(t({"x": 1, "y": 1, "z": 137})) is False


@test("(lua) the rescue stair's foot is walled with a beast in another cavern alone, the seal on or not; as shipped it waits")
def _():
    import test_106_caverns as C6
    L, w = C6.e_world()
    w.beasts = C6.T(L, [{"name": "Alu", "cavern": True}])
    w.sealed = C6.T(L, {"all caverns": {"ids": [782]}})
    d, why = C6.both(w.F.due())
    assert d is None and "sealed against a great beast" in why, why
    L.execute("""local W = ... W.stub['ai-cavern-apart'] = {frees = function() return true end, release = function(id) W.released = id return true end}""", w)
    d, why = C6.both(w.F.due())
    assert d is not None and d.what == "walls", why
    r = w.F.step(None, False)
    assert r.placed == 5 and r.unlocked is True and w.released == 782, dict(r)
    w.dangers = C6.T(L, [{"name": "a crundle", "x": 140, "y": 131, "z": 137}])
    L2, w2 = C6.e_world()
    L2.execute("""local W = ... W.stub['ai-cavern-apart'] = {frees = function() return true end}""", w2)
    w2.dangers = C6.T(L2, [{"name": "a crundle", "x": 140, "y": 131, "z": 137}])
    assert "crundle" in C6.both(w2.F.due())[1]


# --- 24 Timber 257 to 27 Slate 258: cavern well 101, 40 of 42 levels dug, its top refused 1,108 times ---

@test("(lua) a shaft's level the game refuses: five times, then once a day; one that stands open already is dug")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    G = L.table_from({"now": 100000, "asked": 0, "ok": False, "top": "FLOOR"})
    fn = L.execute(r"""
      local src, G = ...
      local env = setmetatable({}, {__index = _G})
      env.anchor_of = function() return {x = 137, y = 129} end
      env.tile_info = function(x, y, z) return {shape = z == 163 and G.top or 'EMPTY'} end
      env.quickfort_apply = function() G.asked = G.asked + 1 return {dig_designated = G.ok and 1 or 0} end
      env.stat = function(st, k) return st[k] or 0 end
      env.reqscript = function() return {abs_tick = function() return G.now end} end
      env.OPEN_SHAPE = function(t) return t ~= nil and t.shape ~= 'WALL' and t.shape ~= 'FLOOR' and t.shape ~= 'RAMP' end
      local body = src:match('(function well_up_advance.-\nend\n)')
      assert(load(body, 'up', 't', env))()
      return env.well_up_advance""", (ROOT / "lua" / "ai-builder-wells-place.lua").read_text(encoding="utf-8"), G)
    p = L.eval("{z = 163, up = {zs = {163, 162}, top_first = true}}")
    for i in range(2160):                                 # (the watcher looks each 100 ticks: 180 days)
        G.now += 100
        fn(p, False, None)
    assert G.asked < 190, G.asked                          # (as it was: 2,160)
    assert fn(p, True, None)[0] == "below", "no step is told for the report's list meanwhile"
    G.now += 1200
    G.ok = True
    assert fn(p, False, None) == ("designated", 163) and list(p.up.zs.values()) == [162] and p.up.refused is None
    q = L.eval("{z = 163, up = {zs = {163, 162}, top_first = true, refused = 1108}}")
    G.top, G.ok = "RAMP_TOP", False
    assert fn(q, False, None) == ("designated", 163) and list(q.up.zs.values()) == [162]


@test("the stair to a stranded dwarf being dug: not asked again for two days; then looked at again")
def _():
    import planner_wellsafe as WS
    import planner_water_facts as WF
    from planner_core import Proposal
    from planner_core_base import abs_tick
    m = Memory()
    s = {"date": {"year": 257, "tick": 280000}, "map": {"elevation_offset": -129},
         "entrances": {"stranded": [{"unit_id": 1, "name": "Fikod", "x": 131, "y": 135, "z": 137, "ticks": 5000}]},
         "well_safety": {"watching": True, "wells": [{"project_id": 18, "x": 135, "y": 131, "z": 166, "hz": 143, "phase": "done"}]}}
    keep, WS.well_rescue_rows = WS.well_rescue_rows, lambda st, cfg=None: [(st["entrances"]["stranded"][0], st["well_safety"]["wells"][0])]
    try:
        def asks():
            p, notes = [], []
            WS._well_safety_rule(s, PLANNER_CONFIG, p, notes, m)
            return [x for x in p if x.rule == "well_rescue"], notes
        p, _n = asks()
        assert len(p) == 1
        WF._note_rescue(Proposal("well_rescue", p[0].action, "", 0), {"ok": False, "digging": True, "error": "a stair out is already being dug"}, s, m, abs_tick(s))
        s["entrances"]["stranded"][0]["x"] = 133           # (they walk about below)
        p, notes = asks()
        assert not p and "is being dug" in str(notes), (p, notes)
        s["date"]["tick"] += 2 * 1200
        assert len(asks()[0]) == 1
    finally:
        WS.well_rescue_rows = keep


@test("(lua) a stranger's bone that ai-bodies keeps for the moods is not marked for the dump; his body and a rotting part are")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    f = L.execute(r"""
      local src = ...
      local env = setmetatable({}, {__index = _G})
      env.corpse_side = function() return 'other' end
      env.fort_remains = function() return false end
      env.reqscript = function(n) return {keep_part = function(it) return it.bone == true end} end
      assert(load(src:match('(function dumpable_other_body.-\nend\n)'), 'u', 't', env))()
      return env.dumpable_other_body""", (ROOT / "lua" / "ai-util.lua").read_text(encoding="utf-8"))
    it = L.eval("function(b) return {race = 5, hist_figure_id = 7, flags = {dead_dwarf = true}, bone = b} end")
    ctx = L.eval("{race = 5}")
    assert f(it(True), "CORPSEPIECE", ctx) is False and f(it(False), "CORPSEPIECE", ctx) is True and f(it(True), "CORPSE", ctx) is True


# --- Galena 257 to Felsite 258: 34 pieces for three places in the nobles' rooms, two ever free ---

@test("a rack made twice and never free: no third one for half a year; one set, or DF's own demand: as before")
def _():
    from types import SimpleNamespace as N
    from features import f_court as FC
    m = Memory()
    m.ext["court"] = {}
    s = {"date": {"year": 257, "tick": 1000}, "orders": [], "supplies": {"stone": 200}, "stocks": {"blocks": 100},
         "court": {"suite_read": True, "best": 0, "pieces": {"free": {}, "art": [], "asks": [], "have": [
             {"unit_id": 5, "boxes": 1, "cabinets": 1, "racks": 0, "stands": 1}]}},
         "noble_demands": {"nobles": [{"unit_id": 5, "name": "Udil", "storage": {"racks": 1}, "rooms": []}]}}
    made, keep, notes = 0, FC._order, []
    FC._order = lambda *a, **k: {"type": "work_order", "recipe": "stone_weapon_rack", "amount": 1}
    try:
        for day in range(0, 190, 10):                    # (every tenth day the last one is done, and none is free)
            s["date"]["tick"] = 1000 + day * 1200
            now, p = FC.abs_tick(s), []
            FC.furnish(s, N(cfg=PLANNER_CONFIG, memory=m, traits={}), p, notes)
            for x in p:
                made += 1
                FC.record(x.action, {"ok": True}, m, now)
        assert made == 3, made                           # (the third after the half year)
        assert "none was ever free to be set" in str(notes), notes
        FC.record({"type": "court_furnish", "unit_id": 5, "what": "Weaponrack"}, {"ok": True}, m, now)
        assert FC._made(m.ext["court"], "5|Weaponrack") == (0, 0)
    finally:
        FC._order = keep


if __name__ == "__main__":
    bad = 0
    for name, fn in TESTS:
        try:
            fn()
            print("ok  ", name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", name, "->", type(e).__name__, str(e)[:600])
    print(f"{len(TESTS) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)
