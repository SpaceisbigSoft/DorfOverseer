"""(0.110) 1.12 and 2.2: nobody spent on a werebeast; the rock vaults the one were system.

    python tests/test_110_beasts_weres.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import test_106_weres as W  # noqa: E402
import planner_moon as PM  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import Proposal  # noqa: E402

CURSED = W.CURSED
OLD = {"weres_one_system_on": False, "weres_spared_on": False}


def levels(props):
    return [p for p in props if p.rule == "were_cells"]


@test("run200, 24 Dec 21:20: just loaded, the watcher's first beat still to come, free vaults: no level, no stand-in; before: 3 cells dug")
def _():
    ww = {"beat_age": None, "loaded_age": 40, "vaults": 3, "ready": 3, "free": 3}
    s = W.fort([CURSED], 305339, ww)
    props, _n = plan(s, Memory())
    assert not levels(props) and not W.moon(props), [p.action for p in props]
    PLANNER_CONFIG["weres_one_system_on"] = False
    try:
        got = levels(plan(s, Memory())[0])
        assert got and got[0].action["kind"] == "were_cells", got
    finally:
        PLANNER_CONFIG["weres_one_system_on"] = True
    # armed, but silent for more than a day: it does not answer
    assert not PM.watch_alive(W.fort([CURSED], 305339, dict(ww, loaded_age=5000)))
    assert not PM.watch_alive(W.fort([CURSED], 305339, dict(ww, fails=1)))


@test("lua: loaded: the report says since when, until the first beat")
def _():
    need_lua()
    w = W.World()
    w.start(2, 500)
    r = w.F.report()
    assert r.beat_age is None and r.loaded_age == 0 and r.armed, dict(r)
    w.run(700)
    r = w.F.report()
    assert r.beat_age is not None and r.loaded_age is None, dict(r)


@test("no rock or a silent watcher: the old cells only after 14 days of it without a break")
def _():
    import planner_one_were as O
    m, cfg = Memory(), dict(PLANNER_CONFIG)
    t0 = 100000

    def at(t, ww):
        s = W.fort([CURSED], t, ww)
        O.note(s, m, cfg)
        return s, O.one_system(s, cfg, m)
    bad = {"no_site": True, "free": 0}
    assert at(t0, bad)[1] and at(t0 + 13 * 1200, bad)[1]
    assert at(t0 + 13 * 1200 + 100, {"free": 1})[1]                  # one good look: from the start again
    assert at(t0 + 14 * 1200, bad)[1] and at(t0 + 27 * 1200, bad)[1]
    s, one = at(t0 + 28 * 1200, bad)
    assert not one
    assert levels(plan(s, m)[0]), "the old system must stand in"
    assert O.one_system(W.fort([CURSED], t0, None), cfg, m) is False  # no watcher in the game at all


@test("(r2) the watcher alive and the cursed without a finished vault for 14 days: the old cells and their mechanisms again")
def _():
    import planner_one_were as O
    from planner_mechanisms import mechanism_demand
    m, cfg, t0 = Memory(), dict(PLANNER_CONFIG), 100000
    two = [CURSED, dict(CURSED, id=5)]
    stuck = {"free": 0, "vaults": 2, "rows": [{"phase": "wall", "days": 90}] * 2}

    def at(t, ww):
        s = W.fort(two, t, ww)
        O.note(s, m, cfg)
        return s, O.one_system(s, cfg, m)
    assert at(t0, dict(stuck, rows=[{"phase": "wall", "days": 3}] * 2))[1] and not m.ext["weres"].get("trouble")     # under way: no trouble
    assert at(t0, stuck)[1] and at(t0 + 13 * 1200, stuck)[1]
    s, one = at(t0 + 14 * 1200, stuck)
    assert not one
    assert levels(plan(s, m)[0]), "the old system must stand in"
    s["threats"]["were"]["were_cells"] = {"n": 3, "built": 1, "unlinked": 1}
    assert [w for w, _n, _x in mechanism_demand(s, cfg, m)][:1] == ["were cells"]
    assert "were cells" not in [w for w, _n, _x in mechanism_demand(s, cfg, Memory())]


@test("the rooms the retired systems kept are given back once each cursed one has a vault, not at the full moon")
def _():
    cell = [{"unit_id": 4, "reserved": True, "kind": "jail"}]
    row = dict(CURSED, cell=True, cell_kind="door_fallback")
    back = W.moon(plan(W.fort([row], 320000, {"free": 1, "vaults": 1, "ready": 1}, cells=cell), Memory())[0])
    assert [a.get("all") for a in back] == [True] and back[0]["release"], back
    assert not W.moon(plan(W.fort([row], 320000, {"free": 0}, cells=cell), Memory())[0])
    assert not W.moon(plan(W.fort([row], 308200, {"free": 1, "vaults": 1}, cells=cell), Memory())[0])
    # (r2) a vault still being dug is no place yet: the room is kept
    assert not W.moon(plan(W.fort([row], 320000, {"free": 0, "vaults": 1, "rows": [{"phase": "dig", "days": 1}]}, cells=cell), Memory())[0])


@test("no mechanisms are kept for the retired cells")
def _():
    from planner_mechanisms import _were_need
    s = W.fort([CURSED], 320000, {"free": 1})
    s["threats"]["were"]["were_cells"] = {"n": 3, "built": 1, "unlinked": 1}
    assert _were_need(s) == (0, "")
    PLANNER_CONFIG["weres_one_system_on"] = False
    try:
        assert _were_need(s)[0] > 0
    finally:
        PLANNER_CONFIG["weres_one_system_on"] = True


@test("F, 24 Dec 05:40: a were on the map, whether it can walk in or not: nobody is drafted")
def _():
    from planner_draft_fight import danger_here
    s = W.f_fort(True)
    s["others_on_map"]["threats"][0]["can_reach_dwarves"] = False
    assert danger_here(s, dict(PLANNER_CONFIG)) == "a werebeast is loose"
    assert danger_here(s, dict(PLANNER_CONFIG, **OLD)) != "a werebeast is loose"


@test("a squad sent at a were leaves its recruits inside: the order says so")
def _():
    from planner_military_weres import were_fight_filter
    import planner_muster
    was = planner_muster._spot
    planner_muster._spot = lambda *a, **k: {"x": 133, "y": 127, "z": 165}
    try:
        def go(cfg, act):
            s = W.f_fort(False)
            p = [Proposal("squad_attack", dict({"type": "squad_orders", "squad_id": 181}, **act), "x", 0)]
            were_fight_filter(s, dict(PLANNER_CONFIG, **cfg), p, [], Memory())
            return p[0].action.get("stay_at")
        assert go({}, {"kill": [7686]}) == {"x": 133, "y": 127, "z": 165, "green": True}
        assert go({}, {"kill": [7686], "stay_at": {"x": 1, "y": 2, "z": 3}}) == {"x": 1, "y": 2, "z": 3, "green": True}
        assert go(OLD, {"kill": [7686]}) is None
        assert go({}, {"kill": [99]}) is None                     # another enemy: as ever
    finally:
        planner_muster._spot = was


@test("(r2) the least equipped squad indoors leaves its recruits too; two fighters are sent at one beast, not at two")
def _():
    from planner_military_weres import were_fight_filter, were_fit
    import planner_muster
    was = planner_muster._spot
    planner_muster._spot = lambda *a, **k: {"x": 133, "y": 127, "z": 165}
    try:
        s = W.f_fort(False)
        q = next(x for x in s["military"]["squads"] if x["id"] == 181)
        q.update(members=5, ai_orders=0, kill_ids=[], power={"armed": 5, "armored": 2, "skill": 2, "ranged": 0})
        s["military"]["squads"] = [q]
        s["werewatch"]["squads"] = [{"id": 181, "n": 5, "unarmed": 0, "bare": 3, "green": 3, "shooters": 0}]
        assert were_fit(s, q) == "no"

        def go(kill, cfg=None):
            p = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 181, "kill": kill}, "x", 0)]
            were_fight_filter(s, dict(PLANNER_CONFIG, **(cfg or {})), p, [], Memory())
            return p[0].action
        assert go([7686])["stay_at"].get("green") is True
        t = s["others_on_map"]["threats"][0]
        s["others_on_map"]["threats"].append(dict(t, id=7687))
        q["power"]["armored"] = 3
        s["werewatch"]["squads"][0].update(n=4, bare=2, green=2)
        q["members"] = 4
        assert len(go([7686, 7687])["kill"]) == 1
        assert len(go([7686, 7687], OLD)["kill"]) == 2
    finally:
        planner_muster._spot = was


@test("lua: the armed without skill or body armour stay; never when under two others would go")
def _():
    need_lua()
    import test_106_muster as M
    lua, env, f, sq7, count, members = M.lua_side()
    arm = lua.eval("""function(env, n, green)
        local W = env.df.item_type.WEAPON
        for i, id in env.ipairs(env.IDS) do
            env.UNITS[id].inventory = i <= n and {{item = {getType = function() return W end,
                subtype = {id = 'ITEM_WEAPON_AXE_BATTLE', ranged_ammo = ''}}, mode = 1}} or {}
        end
        env.reqscript('ai-military').squad_power = function(sq)
            local id = sq.positions[1].occupant
            return {skill = id == env.IDS[green] and 0 or 3, armored = 1, armed = 1}
        end end""")
    lua.execute("""local env = ...; local sq = env.df.squad.find(7); local at = #env.IDS
        for i, p in env.ipairs(sq.positions) do if p.occupant == -1 and #env.IDS < 4 then
            local id = 700 + #env.IDS; p.occupant = id; table.insert(env.IDS, id)
            env.UNITS[id] = {id = id, inventory = {}, counters2 = {thirst_timer = 0, hunger_timer = 0}, x = 10, y = 20, z = 100} end end""", env)
    n = len(list(env.IDS.values()))
    assert n >= 3, n

    def stays(green):
        r, why = f.stays_for(sq7, 7, lua.table_from({"x": 10, "y": 20, "z": 100, "green": green})), None
        r = r[0] if isinstance(r, tuple) else r
        return r.n if r else why
    arm(env, 3, 1)
    assert stays(None) == n - 3 and stays(True) == n - 2, (stays(None), stays(True), n)
    arm(env, 2, 1)
    assert stays(True) == n - 2                                  # one alone would go: both do


PEN = "F.GAME.insane = function() return {G.cit[8], G.cit[9]} end; F.GAME.outside = function(u) return u.id == 9 end"


def wolf(w, on=True):
    if on:
        w.x("local u = G.cit[66] or G.unit(66, 'Beast', 55); u.enemy.normal_race = 1; u.race = 2; u.pos = {x = 55, y = 50, z = 10}; u.dead = nil")
    else:
        w.x("G.cit[66].dead = true")


@test("lua: B, winter of 254: a raving dwarf outside when a were comes is walled in at the next beat, the one indoors in what is left; out when it is gone")
def _():
    need_lua()
    w = W.World()
    w.x(PEN + "; G.unit(8, 'Melancholy', 22); G.unit(9, 'Raving', 40)")
    w.start(1, 280400)
    w.run(309500)                                       # phase 27, no beast yet: nobody in
    assert w.ready() >= 1 and not w.held(9) and not w.held(8), w.log()
    n = w.ready()
    wolf(w)
    w.run(309700)
    assert w.held(9), w.log()
    assert w.held(8) is (n > 1), (n, w.log())
    rows = {r.id: r for r in w.F.report().inside.values()}
    assert rows[9].pen is True and not rows[9].mad
    w.run(310600)
    assert w.held(9)                                   # it is still about
    wolf(w, False)
    w.run(310900)
    assert w.held(9)
    w.run(311700)
    assert not w.held(9) and not w.held(8) and PM.phase_of_tick(311700) in (27, 0, 1), w.log()
    assert not dict(w.state().inside)


@test("lua: a cursed dwarf's vault is not given to the insane; told off, nobody is walled in; six days are the most")
def _():
    need_lua()
    w = W.World()
    w.x(PEN + "; G.unit(8, 'Melancholy', 22); G.unit(9, 'Raving', 40); F.PEN_MAX = 0")
    w.start(1, 280400)
    w.run(309000)
    assert w.ready() == 1
    w.x("G.unit(4, 'Cursed', 30, {cursed = true, opponent = {unit_id = 66}})")     # fighting: he waits
    wolf(w)
    w.run(309300)
    assert not w.held(9), w.log()
    w.x("G.cit[4].opponent.unit_id = -1")
    w.run(309500)
    assert w.held(4) and not w.held(9), w.log()
    w = W.World()
    w.x(PEN + "; G.unit(8, 'Melancholy', 22); G.unit(9, 'Raving', 40)")
    w.start(2, 280400)
    w.F.act_watch(w.lua.table_from({"on": True, "pen": False}))
    wolf(w)
    w.run(309700)
    assert not w.held(9) and w.F.report().pen is False
    w.F.act_watch(w.lua.table_from({"on": True, "pen": True}))
    w.run(310000)
    assert w.held(9)
    w.F.act_watch(w.lua.table_from({"on": True, "pen": False}))          # (r2) told off with the beast still about: out
    w.run(310900)
    assert not w.held(9), w.log()
    w.F.act_watch(w.lua.table_from({"on": True, "pen": True}))
    w.run(311100)
    assert w.held(9), w.log()
    w.run(311100 + 7300)
    assert not w.held(9), w.log()
    w.run(311100 + 9000)
    assert not w.held(9), "not in again at once"


@test("the watcher is told the switch once; the effects read these reports")
def _():
    from features.f_weres import watch_rule

    def ask(ww, cfg=None):
        out = []
        watch_rule(W.fort(ww=ww), W.Ctx(cfg), out, [])
        return [p.action.get("pen") for p in out]
    assert not ask({"pen": True}) and ask({"pen": True}, OLD) == [False] and not ask({"pen": False}, OLD) and not ask({})
    from effects import beasts_one_were as A, beasts_weres_spared as B
    r = {"werewatch": {"loose": [{"id": 1}], "inside": [{"id": 9}], "pen": True, "vaults": 2}, "insane": {"list": [
        {"id": 9, "kind": "raving"}, {"id": 8, "kind": "melancholy"}, {"id": 7, "kind": "berserk"}]}, "projects": {"open": []}}
    assert B.insane_out(r) == 1 and B.beasts_loose(r) == 1 and A.levels(r) == 0
    for m in (A, B):
        for x in m.MEASURES:
            assert x["read"]({}) is None, x["name"]
        for e in m.EFFECTS:
            assert e["check"]({}, {}, {}, {}) is None
    assert A.EFFECTS[0]["check"]({}, r, {"want": 2}, {}) is True


if __name__ == "__main__":
    finish()
