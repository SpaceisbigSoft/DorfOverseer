"""(0.110 3.8, 5.2 to 5.6) The brain's side of the defence: the audit, the switches, when each work is asked for, who
goes to the refuge, a hole answered, cage traps, and what is no siege; the effect files.

    python tests/test_110_defence_brain.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effects  # noqa: E402
import features  # noqa: E402
import planner_defence as D  # noqa: E402
import planner_defence_audit as A  # noqa: E402
import planner_siege_watch as W  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal, abs_tick  # noqa: E402

features.load()
DAY = 1200
ON = {k: True for k in D.SWITCHES}
GATE = {"id": 1, "kind": "surface", "x": 20, "y": 50, "z": 100, "sealed": True, "gatehouse": "none",
        "equipment": [{"id": 5, "kind": "hatch"}]}


class Ctx:
    def __init__(self, memory=None, citizens=60, now=1_000_000, **cfg):
        self.cfg, self.memory = dict(PLANNER_CONFIG, **cfg), memory or Memory()
        self.traits, self.rules, self.citizens, self.now = {"militarism": 20}, {}, citizens, now


def fort(**kw):
    s = {"date": {"year": 250, "tick": 1000}, "dwarves": {"total": 60, "in_squads": 10}, "civ_alert": False,
         "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "settings": {}, "stocks": {"food": 900, "drink": 900},
         "entrances": {"entrances": [dict(GATE)], "free_mechanisms": 9}, "military": {"squads": []},
         "defence": {"switches": dict(ON), "works": [], "breach": {"known": 1}}}
    s.update(kw)
    return s


def ask(rule, s, ctx=None, before=()):
    out, notes = list(before), []
    rule(s, ctx or Ctx(), out, notes)
    return out[len(before):], notes


def refuge(**kw):
    return dict({"id": "refuge", "kind": "refuge", "state": "ready", "level": 90, "up": False, "linked": True, "drink": 200, "meals": 120,
                 "want_drink": 200, "want_meals": 100, "hiders": 50, "inside": 0, "box": {"x1": 24, "x2": 32, "y1": 40, "y2": 50, "z": 90}}, **kw)


# --- 3.8 ---------------------------------------------------------------------------------------

def waiting(n=1, days=1810):
    return {"list": [{"id": i, "kind": "Bridge", "x": 100, "y": 160, "z": 158, "days": days, "reach": False} for i in range(n)]}


@test("audit: fort A's cavern bridge, 1,810 days: named with its true reason; the same words the next day")
def _():
    s = fort(built_watch=waiting(), cavern_way={"bridge_id": 0, "hatch_closed": True})
    _, notes = ask(A.audit_rule, s)
    assert notes == ["the defence: a drawbridge at x100 y160 z158 has waited over 60 days: the cavern way's own hatch is shut over it; "
                     "it is opened for the builders"], notes
    s["built_watch"]["list"][0]["days"] += 1
    assert ask(A.audit_rule, s)[1] == notes
    assert ask(A.audit_rule, s, Ctx(defence_audit_on=False))[1] == []


@test("audit journal: one line when something first waits that long, then one a season; 61 of them too (review 12)")
def _():
    for n in (1, 61):
        m, cfg = Memory(), dict(PLANNER_CONFIG)
        got = []
        for d in range(200):
            s = fort(built_watch=waiting(n))
            s["date"] = {"year": 250, "tick": 1000 + d * DAY}
            got += [d] * len(A.audit_journal(s, m, cfg))
        assert got == [0, 84, 168], (n, got)


@test("audit: a join beside the stair counts only where a dwarf can walk (Lua, on the drawn fort)")
def _():
    from defence_world import World
    w = World(on=())
    t = w.lua.table_from
    joins = t([t({"x": 41, "y": 50, "z": 95}), t({"x": 41, "y": 50, "z": 90})])
    top = t({"x": 40, "y": 50, "z": 100})
    w.W.set(41, 41, 50, 50, 95, "FLOOR", t({"walk": False}))       # a floor nobody can stand on
    w.W.changed()
    got = w.W.A.walked(joins, top)
    assert [(j.x, j.z) for j in got.values()] == [(41, 90)]
    w.act("defence_switch", switches=t({"audit": False}))
    assert len(list(w.W.A.walked(joins, top).values())) == 2


# --- the switches -------------------------------------------------------------------------------

@test("defence_on False: every switch on the game's side goes off, once (gates 11, review 8)")
def _():
    f = features.FEATURES["defence"]
    got, _ = ask(f["off"], fort(), Ctx(defence_on=False))
    assert [p.action["switches"] for p in got] == [{k: False for k in D.SWITCHES}]
    s = fort()
    s["defence"]["switches"] = {k: False for k in D.SWITCHES}
    assert ask(f["off"], s, Ctx(defence_on=False))[0] == []


@test("the switches are sent when they differ, and nothing is built before the game's side has them")
def _():
    s = fort()
    s["defence"]["switches"] = {"audit": True, "line": False}
    c = Ctx(defence_line_on=True)
    got, _ = ask(D.switch_rule, s, c)
    assert got[0].action["switches"]["line"] is True
    assert not [p for p in ask(D.works_rule, s, c)[0] if p.rule == "defence_line"]
    s["defence"]["switches"]["line"] = True
    assert [p.action for p in ask(D.works_rule, s, c)[0] if p.rule == "defence_line"] == [{"type": "defence_work", "kind": "line", "spot": "20,50,100"}]


@test("by the settings as shipped: no refuge and no second line; off, a package asks for nothing")
def _():
    rules = {p.rule for p in ask(D.works_rule, fort())[0]}
    assert not rules & {"defence_line", "defence_refuge"}, rules
    c = Ctx(**{f"defence_{k}_on": False for k in D.SWITCHES})
    assert ask(D.works_rule, fort(), c)[0] == []


@test("works only in quiet: an invader on the map or the alarm up stops them")
def _():
    c = Ctx(defence_line_on=True, defence_refuge_on=True)
    for more in ({"civ_alert": True}, {"others_on_map": {"threats": [{"id": 1, "invader": True}], "threats_that_can_reach_dwarves": 0}}):
        assert ask(D.works_rule, fort(**more), c)[0] == [], more


# --- 5.2 the refuge in use ------------------------------------------------------------------------

def pick(w, plan=None, **kw):
    s = fort()
    s["defence"]["works"] = [w] if w else []
    out, notes = [], []
    p = {"dangers": [{"id": 9, "name": "Titan", "x": 5, "y": 50, "z": 100}], "current": {}, "candidates": [{"z": 90, "d_threat": 90, "civ_p90": 30}]}
    p.update(plan or {})
    return D.refuge_pick(s, dict(PLANNER_CONFIG, defence_refuge_on=True, **kw), p, out, notes), out, notes


@test("refuge: its bridge down and linked, stocked: picked; up, unlinked, dry, hungry, given up: not (review 1)")
def _():
    ok, out, _ = pick(refuge())
    assert ok and out[0].action == {"type": "shelter_pick", "levels": [90], "refuge": True, "why": out[0].action["why"]}
    for bad in ({"up": True}, {"linked": None}, {"up": None}, {"drink": 60}, {"meals": 20}, {"given_up": "no pile"}):
        ok, out, notes = pick(refuge(**bad))
        assert not ok and not out and notes, bad


@test("refuge in use: kept while it holds; no food, no drink, a danger between it and those on their way: let go (review 5)")
def _():
    used, inside = {"current": {"refuge": True, "levels": [90]}}, [{"id": 9, "inside": True, "x": 36, "y": 50, "z": 100}]
    assert pick(refuge(), used)[0] is True
    assert pick(refuge(meals=0), used)[0] is False
    assert pick(refuge(drink=10), used)[0] is False
    way = dict(used, dangers=inside, current_walk={"z": 90, "civ_exposed": 3})
    assert pick(refuge(), way)[0] is False
    assert pick(refuge(up=True), way)[0] is True, "its bridge is up: it holds"
    assert pick(refuge(), dict(way, current_walk={"z": 90, "civ_exposed": 0}))[0] is True


@test("refuge: a danger in the hall, or inside the fort on the way there: nobody is sent")
def _():
    assert pick(refuge(), {"dangers": [{"id": 9, "inside": True, "x": 25, "y": 41, "z": 90}]})[0] is False
    p = {"dangers": [{"id": 9, "inside": True, "x": 36, "y": 50, "z": 100}], "candidates": [{"z": 90, "d_threat": 90, "civ_p90": 30, "civ_exposed": 2}]}
    assert pick(refuge(), p)[0] is False


# --- 5.5 --------------------------------------------------------------------------------------

@test("a hole: the free squads to it, no gate built into it; the invaders gone: walled up; switched off: neither")
def _():
    s = fort(military={"squads": [{"id": 3, "orders": 0, "members": 8, "armed": 8, "power": 9.0}]},
             others_on_map={"threats": [{"id": 1, "invader": True}], "threats_that_can_reach_dwarves": 1}, civ_alert=True)
    s["defence"]["breach"]["open"] = {"x": 20, "y": 44, "z": 100, "tick": 5, "tiles": 1}
    s["entrances"]["entrances"].append(dict(GATE, id=2, y=44, sealed=False, equipment=[]))
    c = Ctx()
    trap = Proposal("traps", {"type": "place_traps", "entrance_id": 2}, "x", 5)
    out, notes = [trap], []
    D.breach_filter(s, c, out, notes)
    assert out == []
    got = ask(D.breach_rule, s, c)[0]
    assert not [p for p in got if p.rule == "defence_mend"]
    assert c.memory.ext["defence"]["say"][0]["what"] == "hole"
    s["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    assert [p.action for p in ask(D.breach_rule, s, c)[0]] == [{"type": "defence_mend", "fast": True}]
    off = Ctx(defence_breach_on=False)
    out = [trap]
    D.breach_filter(s, off, out, notes)
    assert out == [trap] and ask(D.breach_rule, s, off)[0] == []


# --- 5.6 --------------------------------------------------------------------------------------

def caged(**kw):
    s = fort(siege_lane={"scanned": True, "cages": {"traps": 0, "empty": 0, "free": 8}, "lanes": []})
    c = Ctx(**kw)
    c.memory.atlas.setdefault("registry", {})["traps:20,50,100"] = {"n": 3}
    return s, c


@test("cage traps: three inside a gate that has its other traps, from cages and mechanisms in store; asked once in 56 days")
def _():
    import culture
    old = culture.profile_from
    try:
        culture.profile_from = lambda t, h=None: {"traps": "weapon"}
        s, c = caged()

        def got(s, c):
            return [p.action for p in ask(D.works_rule, s, c)[0] if p.rule == "defence_cages"]
        assert got(s, c) == [{"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 3}]
        assert got(s, c) == []
        c.now += 56 * DAY
        assert len(got(s, c)) == 1
        s["siege_lane"]["cages"]["traps"] = 3
        c.now += 56 * DAY
        assert got(s, c) == []
        for change in ({"free": 2}, {"empty": 6}):
            s, c = caged()
            s["siege_lane"]["cages"].update(change)
            assert got(s, c) == [], change
        s, c = caged()
        s["entrances"]["free_mechanisms"] = 4
        assert got(s, c) == []
        s, c = caged(defence_sneaks_on=False)
        assert got(s, c) == []
        culture.profile_from = lambda t, h=None: {"traps": "none"}
        s, c = caged()
        assert got(s, c) == [], "the fort's creed wants no traps"
    finally:
        culture.profile_from = old


def watched(rows, cfg=None, hold=None):
    m = Memory()
    if hold:
        m.holdfast.update(hold)
    s = fort(others_on_map={"threats": rows, "threats_that_can_reach_dwarves": len(rows)})
    W.note_siege_watch(s, m, cfg)
    s = fort()
    s["date"] = {"year": 250, "tick": 1000 + 2 * DAY}
    W.note_siege_watch(s, m, cfg)
    return [e for e in W.siege_journal(m) if e["what"] in ("siege_summary", "intruders_gone")]


@test("sieges: the night's ten, one invader each, are intruders by name; four together, or the test switch's army, a siege")
def _():
    were = {"id": 1784, "name": 'Copnut "Guisedesert", Wereskink Child', "invader": True, "transformed": True, "can_reach_dwarves": True}
    sneak = {"id": 7, "name": "Atlel, Human Maceman", "invader": True, "ambush": True}
    e = watched([were])
    assert len(e) == 1 and e[0]["what"] == "intruders_gone" and e[0]["who"] == ["were"], e
    assert e[0]["text"].startswith('No siege: Copnut "Guisedesert", Wereskink Child (a werebeast) came and went'), e[0]["text"]
    assert watched([sneak])[0]["who"] == ["sneak"]
    four = [{"id": i, "name": f"Goblin {i}", "invader": True} for i in range(4)]
    assert watched(four)[0]["what"] == "siege_summary" and watched(four)[0]["text"].startswith("Siege over: a siege, 4 invaders")
    now = abs_tick(fort())
    assert watched([sneak], hold={"invited": {"tick": now - DAY, "civ_name": "The Doom"}})[0]["what"] == "siege_summary"
    assert watched([were], {"defence_sneaks_on": False})[0]["what"] == "siege_summary"


# --- the effect files ---------------------------------------------------------------------------

@test("effects: a file for 3.8 and 5.2 to 5.6, none broken; their checks tell seen, not yet and unread apart")
def _():
    qs = {q["package"]: q for q in effects.load(again=True) if q["file"].startswith("defence_")}
    assert sorted(qs) == ["3.8", "5.2", "5.3", "5.4", "5.5", "5.6"]
    assert not [b for b in effects.BROKEN if "defence" in b], effects.BROKEN
    for q in qs.values():
        assert q["switches"][0] in D.CONFIG and q["done"]
        for m in q["measures"]:
            assert m["read"]({}) is None, (q["package"], m["name"])
    a, r = {"type": "defence_work", "kind": "line", "spot": "20,50,100"}, {"ok": True, "stage": "build", "what": "bridge"}
    e = qs["5.3"]["effects"][0]
    row = {"kind": "line", "spot": "20,50,100", "state": "building", "stage": "build", "wants": "bridge"}

    def rep(*ws):
        return {"defence": {"works": list(ws)}}
    assert e["when"](a, r) and not e["when"](a, {"ok": True, "searching": True, "stage": "search"}) and not e["when"](dict(a, kind="room"), r)
    assert e["check"](rep(), rep(row), a, r) is False
    assert e["check"](rep(), rep(dict(row, stage="link")), a, r) is True
    assert e["check"](rep(), rep(dict(row, state="ready", stage="done")), a, r) is True
    assert e["check"](rep(), {}, a, r) is None
    shut = next(m for m in qs["5.3"]["measures"] if "no danger" in m["name"])["read"]
    assert shut(dict(rep(dict(row, up=True)), others_on_map={"threats": []})) == 1
    assert shut(dict(rep(dict(row, up=True)), others_on_map={"threats": [{}]})) == 0
    t = [e for e in qs["5.6"]["effects"]]
    assert t[0]["when"]({"kind": "cage"}, {"ok": True}) and t[1]["when"]({"kind": "weapon"}, {"ok": True})


if __name__ == "__main__":
    finish()
