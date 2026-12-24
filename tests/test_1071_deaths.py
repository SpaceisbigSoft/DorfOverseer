"""(0.107.1) The 32 deaths of the 5 Dec run, those the older tests don't hold yet.

Weres (14): test_106_weres; shut out (6): test_106_gates, _arrivals; the nine failed
moods: test_106_moods. Here, each from the state recorded just before (the danger put
in as the journal has it; fixtures/f106/deaths_5dec.json, cut down to what the
planner read):
  - F, 17 Granite y252: one weapon in 14 hands, two dead by a giant chipmunk;
  - C, 25 Opal y253: seven squads one by one at a giantess;
  - C, 14 Limestone y253: a forgotten beast unseen below, three workers down there;
  - B, 26 Obsidian y253: a woodcutter through the ice 75 tiles out;
  - D, 14 Granite y253 and F, 10 Slate y254: berserk after a failed mood, struck down
    by their neighbours within 66 ticks: shut away unhurt at once (Lua);
  - D, 26 Timber y253: catatonic, dead of thirst.

    python tests/test_1071_deaths.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain" / "features"))
from harness import test, finish, need_lua  # noqa: E402

import f_safety as FS  # noqa: E402
import f_weres as FW  # noqa: E402
import planner_insane as PI  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_military_weres import loose_berserk  # noqa: E402

# both off until the owner says yes (23 Dec); on in these tests
assert PLANNER_CONFIG["safety_hold_on"] is False and PLANNER_CONFIG["safety_catatonic_on"] is False
# (0.109: a berserk dwarf is killed now, test_109_berserk; the hold here is what a fort with that switched off has)
PLANNER_CONFIG["safety_berserk_kill"] = False
CFG = dict(PLANNER_CONFIG, safety_hold_on=True, safety_catatonic_on=True)

DATA = json.loads((ROOT / "tests" / "fixtures" / "f106" / "deaths_5dec.json").read_text(encoding="utf-8"))
MAD = 17580


def run(name, change=None, **cfg):
    s = copy.deepcopy(DATA[name])
    s["wall_time"] = 1e6
    if change:
        change(s)
    return plan(s, Memory(), dict(CFG, **cfg))


def kills(props):
    return [p.action["squad_id"] for p in props if p.action.get("type") == "squad_orders" and p.action.get("kill")]


@test("F, 17 Granite: one weapon in ten hands: the squad stays in; with weapons it runs to the worker at once")
def _():
    p, n = run("f_chipmunk")
    assert not kills(p) and any("squad 181 stay in" in x for x in n), n
    p, _n = run("f_chipmunk", lambda s: s["military"]["squads"][0]["power"].update(weapons={"iron": 8}))
    assert kills(p) == [181], [x.action for x in p]


@test("C, 25 Opal: the seven squads gather inside before they go at the giantess, none alone")
def _():
    p, _n = run("c_giantess")
    assert not kills(p) and len([x for x in p if x.action.get("what") == "the muster"]) == 7, [x.action for x in p]


@test("C, 14 Limestone: the forgotten beast arrives unseen, unable to walk to them: the three below called up the same cycle")
def _():
    p, _n = run("c_knotechoes")
    act = [x.action for x in p if x.action.get("type") == "seal_cavern"]
    assert act and act[0]["recall_only"] is True, act


@test("B, winter y253: the ponds 63-118 tiles out get the restricted traffic too (none ever had); off: as before")
def _():
    p, _n = run("b_ice")
    act = next(x.action for x in p if x.rule == "ice_traffic")
    assert act["radius"] == 120 and 172 in act["levels"], act          # he lay at z172
    p, _n = run("b_ice", safety_ice_far_on=False)
    assert not [x for x in p if x.rule == "ice_traffic"], [x.action for x in p]


# --- berserk: the brain --------------------------------------------------------------------------

def shut_away(where):
    def change(s):
        s["insane_spared"]["mad"] = [{"id": MAD, "name": "Mebzuth", "held": where}]
        FS.note_cycle(s, None, CFG)
    return change


@test("D, 14 Granite: loose: the alarm, no squad; shut away by the game's look: no alarm, no cell asked, said")
def _():
    p, n = run("d_berserk")
    assert any(x.rule == "threat_alert" for x in p) and not kills(p), [x.action for x in p]
    for where, words in (("vault", "walled in, fed and watered"), ("cell", "locked in a room, fed and watered")):
        p, n = run("d_berserk", shut_away(where))
        assert not kills(p) and not [x for x in p if x.rule in ("threat_alert", "killer")], [x.action for x in p]
        s = copy.deepcopy(DATA["d_berserk"])
        shut_away(where)(s)
        assert s["hazards"]["berserk"] == [] and s["hazards"]["berserk_held"], s["hazards"]
        assert any("never a target" in x and words in x for x in n), n
    # not held (no cell to be had): as loose; a section that failed proves nothing
    s = copy.deepcopy(DATA["d_berserk"])
    s["insane_spared"]["mad"] = [{"id": MAD, "why": "no vault ready; no jail zone or free bedroom for a cell"}]
    assert loose_berserk(s)
    s["insane_spared"]["mad"] = [{"id": MAD, "held": "vault"}]
    assert not loose_berserk(s)
    s["_errors"] = {"insane_spared": "x"}
    assert loose_berserk(s)


@test("the game's look follows safety_hold_on; one berserk in a vault is no werebeast past their days")
def _():
    p, _n = run("d_berserk")
    assert not [x for x in p if x.rule == "berserk_hold"]
    p, _n = run("d_berserk", safety_hold_on=False)
    assert [x.action for x in p if x.rule == "berserk_hold"] == [{"type": "berserk_hold", "on": False}]
    from types import SimpleNamespace
    s = {"date": {"year": 253, "tick": 100000}, "werewatch": {"armed": True, "on": True, "fails": 0, "phase": 6, "danger": False,
                                                              "inside": [{"id": MAD, "ticks": 90000, "mad": True}]}}
    out = []
    FW.watch_rule(s, SimpleNamespace(cfg=dict(CFG), memory=Memory()), out, [])
    assert not [x for x in out if x.rule == "vault_open"], out
    s["werewatch"]["inside"].append({"id": 5, "ticks": 90000})
    FW.watch_rule(s, SimpleNamespace(cfg=dict(CFG), memory=Memory()), out, [])
    assert [x for x in out if x.rule == "vault_open"], out


@test("D, 7 Sandstone: onul, catatonic: watered from 40000 as the others; the switch off: as before")
def _():
    s = {"date": {"year": 253, "tick": 280000}, "insane": {"locks": 0, "water_thirst": 40000, "water_hunger": 65000, "list": [
        {"id": 16971, "name": "onul Gethsazir", "kind": "catatonic", "thirst": 41000, "hunger": 20000}]}}
    props, notes = [], []
    PI._insane_rule(s, CFG, props, notes)
    assert [p.action for p in props] == [{"type": "insane_water", "units": [16971], "catatonic": True}], props
    assert "sets their thirst back to 0" in notes[0], notes
    props, notes = [], []
    PI._insane_rule(s, dict(CFG, safety_catatonic_on=False), props, notes)
    assert not props and "nothing the AI can do" in notes[0], (props, notes)


# --- berserk: the game's side ----------------------------------------------------------------------------

def world():
    from test_106_weres import World
    w = World()
    w.x("""E.df.mood_type = {Berserk = 7}
           E.df.global.plotinfo.civ_id = 1
           E.dfhack.units.isOwnGroup = function(u) return u.own ~= false end
           F.GAME.calm = function(u) G.calmed = (G.calmed or 0) + 1; u.opponent.unit_id = -1 end""")
    w.start(2)
    w.run(12000)
    assert w.ready() == 2, w.log()
    return w


def go_mad(w, uid, x=30, **kw):
    w.x("G.unit(a, 'Mebzuth', b, {civ_id = 1, mood = 7})", uid, x)
    for k, v in kw.items():
        w.G.cit[uid][k] = v
    return w.G.cit[uid]


def look(w, uid):
    return w.F.mad_look()[uid]


@test("lua: gone berserk, in a fight already: out of it and into a ready vault in one look, on record; the brain sees him sealed")
def _():
    need_lua()
    w = world()
    u = go_mad(w, 9)
    u.opponent.unit_id = 1
    assert look(w, 9) is True and w.held(9) and w.G.calmed == 1, w.log()
    assert w.state().inside["9"].mad is True
    r = w.F.report()
    assert r.inside[1].mad is True and r.inside[1].shut is True
    assert look(w, 9) is True and w.G.calmed == 1                       # held: nothing more
    # a sane dwarf, a dead one, somebody else's: never
    go_mad(w, 10, mood=-1), go_mad(w, 11, dead=True), go_mad(w, 12, civ_id=99)
    got = w.F.mad_look()
    assert got[10] is None and got[11] is None and got[12] is None


@test("lua: he stays: past the full moon and the six days, over a reload, a failing watcher and vault_open; fed; another vault is dug")
def _():
    need_lua()
    w = world()
    u = go_mad(w, 9)
    assert look(w, 9) is True

    def each(t):
        u.counters2.thirst_timer += 100
        u.counters2.hunger_timer += 100
        top.append(int(u.counters2.thirst_timer))
    top = []
    w.run(12000 + 90000, each)
    assert w.held(9) and max(top) < 40000 and u.counters2.hunger_timer < 50000, (max(top), w.log())
    assert w.ready() == 3, "his is taken for good: two more kept for the moon"
    w.F.on_load()
    w.run(110000, each)
    assert w.held(9), w.log()
    r = w.F.act_open(w.lua.table_from({}))
    assert r.rejected and w.held(9)
    r = w.E.W.vault_rescue()                                                # (the watcher gone: ai-werecells' own)
    assert w.held(9), r
    ids = w.F.kept_ids()
    assert ids[9] is True                                                   # not 'stranded'


@test("lua: dead in there: the wall comes down for the burial; no longer berserk: let out")
def _():
    need_lua()
    w = world()
    u = go_mad(w, 9)
    look(w, 9)
    u.dead = True
    w.run(16000)
    assert w.state().inside["9"] is None and w.log("wall_down"), w.log()
    u2 = go_mad(w, 10)
    look(w, 10)
    u2.mood = -1
    w.run(17000)
    assert w.state().inside["10"] is None and not w.held(10) and u2.pos.y == 50, w.log()


@test("lua: halted, or the cells off: nobody moved; no vault: said, the room is next; caged: left")
def _():
    need_lua()
    w = world()
    go_mad(w, 9)
    w.G.halted = True
    assert "halted" in look(w, 9) and not w.held(9)
    w.G.halted = False
    w.G.moon_cells = False
    assert "off" in look(w, 9)
    w.G.moon_cells = None
    w.G.cit[9].flags1.caged = True
    assert look(w, 9) == "caged or chained"
    w.G.cit[9].flags1.caged = False
    go_mad(w, 10), go_mad(w, 11)
    got = w.F.mad_look()
    assert sorted(str(got[i]) for i in (9, 10, 11)) == ["True", "True", "no vault ready"], dict(got)


@test("lua: a berserk mother's baby is not shut in with her")
def _():
    need_lua()
    w = world()
    go_mad(w, 9)
    w.x("G.unit(5, 'Baby', 30, {baby = true, carried = 9, relationship_ids = {Mother = 9}})")
    assert look(w, 9) is True
    b = w.G.cit[5]
    assert b.pos.y == 50 and not list(w.state().inside["9"].babies.values()), w.log()


@test("lua: ai-killers: no vault: a room with a door and nobody in it, moved in, locked, never let out for thirst; doorless rooms passed by")
def _():
    need_lua()
    import test_i114_killer_cell as K
    lua, env, w = K.world()
    T = K.T
    lua.execute("""local env, T = ...
        env.df.mood_type = env.df.mood_type or {}
        local old = env.reqscript
        env.reqscript = function(n)
            if n == 'makeown' then return {remove_from_conflict = function(u) u.calmed = true end} end
            if n == 'ai-threats' then
                local ok, m = pcall(old, n)
                m = ok and m or {load_state = function() return {cells = {}} end}
                m.cell_spot = function(z) return {x = z.x1 + 1, y = z.y1 + 1, z = z.z} end
                m.drop_path = function() end
                return m
            end
            return old(n)
        end
        env.dfhack.units.teleport = function(u, p) u.pos.x, u.pos.y, u.pos.z = p.x, p.y, p.z return true end""", env)
    u = w.unit(T(lua, {"id": 3, "name": "Mebzuth", "citizen": True, "pos": {"x": 10, "y": 10, "z": 100},
                       "flags1": {"caged": False, "chained": False}, "job": {}}))
    mt = env.df.mood_type
    code = next((k for k, v in mt.items() if v == "Berserk"), None)
    if code is None:
        mt[7], mt["Berserk"], code = "Berserk", 7, 7
    u.mood = code
    w.bedrooms[1] = T(lua, {"id": 499, "x1": 12, "y1": 10, "x2": 14, "y2": 12, "z": 100, "assigned_unit_id": -1})   # no door
    w.bedrooms[2] = T(lua, {"id": 500, "x1": 20, "y1": 20, "x2": 22, "y2": 22, "z": 100, "assigned_unit_id": -1})
    d = w.door(T(lua, {"id": 600, "x": 23, "y": 21, "z": 100}))
    w.bed(20, 20, 100)
    r = env.hold_mad(u)
    assert (r[0] if isinstance(r, tuple) else r) is True, r
    assert (u.pos.x, u.pos.y) == (21, 21) and d.door_flags.forbidden is True and u.calmed is True
    u.counters2.thirst_timer, u.counters2.hunger_timer = 60000, 70000
    env.report()
    assert d.door_flags.forbidden is True and u.counters2.thirst_timer == 0 and u.counters2.hunger_timer == 0
    assert env.hold_mad(u) is True or env.hold_mad(u)[0] is True
    u.mood = -1
    r = env.hold_mad(u)
    assert r[0] is None and "not berserk" in r[1], r


@test("lua: ai-feat-safety's look: the vault first, else the room (asked once in 100 ticks); the row says where; off: nothing")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    F = lua.execute(r"""
        local src = ...
        G = {vault = true, asked = 0, t = 1000}
        local e = setmetatable({}, {__index = _G})
        e.df = {global = {cur_year = 0, cur_year_tick = 1000}, unit = {find = function(id) return {id = id} end}}
        e.dfhack = {isMapLoaded = function() return true end, df2utf = function(s) return s end,
                    units = {getReadableName = function(u) return 'Mebzuth' end}}
        e.reqscript = function(n)
            if n == 'ai-feat-weres' then return {mad_look = function() if G.none then return {} end return {[9] = G.vault or 'no vault ready'} end} end
            if n == 'ai-status' then return {is_halted = function() return G.halted == true end} end
            if n == 'ai-killers' then return {hold_mad = function(u) G.asked = G.asked + 1 if G.room then return true end return nil, 'no room' end} end
            error(n)
        end
        assert(load(src, 'safety', 't', e))()
        e.G = G
        return e""", (ROOT / "lua" / "ai-feat-safety.lua").read_text(encoding="utf-8"))
    G = F.G

    def row():
        F.mad_look()
        m = F.report().mad
        return dict(m[1]) if m else None
    assert row() is None and F.report().mad_on is False                 # off until the brain says on
    F.act_hold(lua.table_from({"on": True}))
    assert row()["held"] == "vault" and G.asked == 0
    G.vault = False
    r = row()
    assert r.get("held") is None and "no room" in r["why"] and G.asked == 1, r
    G.room = True
    assert row().get("held") is None and G.asked == 1                    # not again within 100 ticks
    F.df["global"].cur_year_tick = 1100
    assert row()["held"] == "cell" and G.asked == 2
    G.none = True
    assert row() is None
    G.none = False
    F.act_hold(lua.table_from({"on": False}))
    assert row() is None and F.report().mad_on is False


@test("the Lua files compile, hold no CR and stay under 60,000 bytes")
def _():
    for f in ("ai-feat-weres", "ai-werecells", "ai-feat-safety", "ai-killers", "ai-killers-cell", "ai-threats-actions", "ai-insane",
              "ai-bridge-catalog"):
        b = (ROOT / "lua" / f"{f}.lua").read_bytes()
        assert len(b) < 60000 and b"\r" not in b, (f, len(b))


if __name__ == "__main__":
    finish()
