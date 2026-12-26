"""(0.114 round 2) A look that fails behind a squad, the guard of 3 and a thief, trees whose rescue waits, bolts not in sight.

    python3 tests/test_114_round2_fightB.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def part(name, until):
    g = {"__file__": str(ROOT / "tests" / name), "__name__": "rig"}
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec(compile(src[:src.index(until)], name, "exec"), g)
    return g


R = part("test_111_gatekeep_race.py", "\nif __name__")
T = part("test_111_lurkers_thief.py", "\n@test(")
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_fort_type import LOW, workers_share  # noqa: E402
from features import f_gates  # noqa: E402

DAY = 1200


@test("a look that fails, a squad fighting outside: the gate stays open and is looked at again; an enemy within 12 tiles, or no squad: shut")
def _():
    for foe, out, stays in ((30, True, True), (30, False, False), (12, True, False)):
        E, G, F, Race = R["rig"](foe=30, closed=False, comes=False, foe_pace=1000)
        R["gone"](G)
        e = E.GATES.entrances[1]
        u = R["squad"](E, x=115)
        assert Race.hold(E, e, R["seen"](E))
        G.units[1].pos = R["t"]({"x": R["HATCH"] + foe, "y": 149, "z": 171})
        if not out:
            u.pos = R["t"]({"x": 100, "y": 100, "z": 170})
            u.path = None
        F.SWITCH.race, F.SWITCH.fails = False, 3         # (the look's own reading of the dangers fails three times)
        R["LUA"].execute("""local F, Race = ...
            local old, first = F.read_dangers, true
            F.read_dangers = function()
                local bad = first and F.SWITCH.fails > 0
                first = not first
                if bad then F.SWITCH.fails = F.SWITCH.fails - 1 error('a look that broke') end
                first = true
                return old()
            end""", F, Race)
        G.advance(12)
        assert "broke" in str(Race.DONE.error)
        assert R["shut"](G) is not stays, (foe, out)
        assert (len(Race.RACES) == 1) is stays
        if stays:
            G.advance(20)
            assert not R["shut"](G)
            G.units[1].pos = R["t"]({"x": R["HATCH"] + 11, "y": 149, "z": 171})
            G.advance(60)
            assert R["shut"](G), "the race looked after it to its end"


def only(ids, **kw):
    s = T["fort"](**kw)
    s["military"]["squads"] = [q for q in s["military"]["squads"] if q["id"] in ids]
    return s


@test("a guard of 3 stays home: the only squad fit to fight doesn't go out after a thief; within the walls it goes at him")
def _():
    sent = T["sent"]
    for ids in ((206,), (206, 201, 203)):                # (201: one soldier; 203: ten without a weapon)
        s = only(ids)
        assert sent(s) == [], ids
        assert any("left at home" in n for n in plan(s, Memory())[1])
        assert sent(only(ids, inside=True, civ=12)) == [206], ids
    assert sent(only((206, 192))) == [206], "the three recruits are the guard"
    assert sent(only((206, 214))) == [206]
    s = only((206, 192))
    q = next(q for q in s["military"]["squads"] if q["id"] == 192)
    q.update(ai_orders=1, orders=1, kill_ids=[999])      # out at somebody else
    assert sent(s) == []
    s = only((206, 192))
    s["missions"] = {"squads": [{"id": 192, "away": 3, "controller": 5}]}
    assert sent(s) == []


@test("out at him already when he is known to be outside, nobody at home: called back; with a guard at home he is chased on")
def _():
    from planner import note_cycle

    def back(ids, **kw):
        m = Memory()
        for d in (0, 1.2):                               # (an order just given is held a day: planner_muster)
            s = only(ids, on=(206,), days=d, **kw)
            note_cycle(s, m)
            ps = plan(s, m)[0]
        return [p.action["squad_id"] for p in ps if p.action.get("clear")]
    assert back((206,)) == [206] and back((206, 192)) == [] and back((206,), inside=True, civ=12) == []


@test("one thief within the walls, one outside, one squad: sent at the one within alone")
def _():
    s = only((206,), inside=True, civ=12)
    row = copy.deepcopy(s["threats"]["thieves"]["list"][0])
    s["threats"]["thieves"]["list"].append(dict(row, id=77, inside=False, name="another"))
    s["others_on_map"]["threats"].append(dict(copy.deepcopy(s["others_on_map"]["threats"][0]), id=77))
    acts = [p.action for p in plan(s, Memory())[0] if p.action.get("kill")]
    assert [(a["squad_id"], a["kill"]) for a in acts] == [(206, [T["HIM"]])], acts


@test("a danger remembered never leaves under 30% at work, whatever the settings say")
def _():
    from planner_army_size import danger_cap
    s = {"dwarves": {"adults": 100}, "settings": {"traits": {"agriculture": 100, "militarism": -60}}}
    assert danger_cap(s, dict(PLANNER_CONFIG, gear_afford_workers=0.1), 95) <= 70
    assert workers_share(s, dict(PLANNER_CONFIG, gear_floor_by_type_on=False, gear_afford_workers=0.1)) == LOW


def up(uid, ticks, levels=1):
    return {"id": uid, "name": f"n{uid}", "cause": "no_path", "out_ticks": ticks, "out_days": ticks // DAY, "x": uid, "y": 1, "z": 170,
            "perch": {"kind": "tree", "up": levels}}


def asked(m, now, rows, stair=False):
    s = {"others_on_map": {"threats_that_can_reach_dwarves": 0}, "entrances": {"stranded": rows}}
    props, notes = [], []
    f_gates.tree_rule(s, SimpleNamespace(memory=m, cfg=dict(f_gates.CONFIG, gates_tree_stair_on=stair), now=now), props, notes)
    return [p.action for p in props], notes


@test("a tree rescue that has to wait lets the others have their turn, then is asked again")
def _():
    for stair in (False, True):
        m, rows, got = Memory(), [up(1, 9000, 5), up(2, 5000, 5), up(3, 4000, 5)], []
        for i in range(6):
            a = asked(m, 100000 + i * 50, rows, stair)[0]
            got.append(a[0]["unit_id"])
            f_gates.record(a[0], {"ok": False, "rejected": True, "waiting": True}, m, 100000 + i * 50)
        assert got == [1, 2, 3, 1, 2, 3], (stair, got)


@test("a tree that can't be marked is no try of the woodcutters'; marked and never cut: said, and still asked for")
def _():
    m, rows, now = Memory(), [up(1, 9000)], 100000
    for _i in range(4):
        a, _n = asked(m, now, rows)
        assert a and a[0]["type"] == "gates_fell_tree"
        f_gates.record(a[0], {"ok": False, "rejected": True, "error": "that tree cannot be marked"}, m, now)
        assert asked(m, now + DAY // 2, rows)[0] == []
        now += DAY
    assert m.ext["gates"]["trees"]["1"]["n"] == 0
    assert any("cannot be marked" in n for n in asked(m, now, rows)[1])
    for _i in range(5):
        a, notes = asked(m, now, rows)
        assert a, _i
        f_gates.record(a[0], {"ok": True, "already": _i > 0}, m, now)
        now += 3 * DAY
    assert any("marked it for felling 4 time(s)" in n for n in notes), notes


@test("lua: a stack of bolts not in sight keeps its place on its list; a count that broke off is not told as one")
def _():
    from test_r2_h4 import ammo_env
    lua, n, env, eq, sq7, sq8 = ammo_env()
    env.set_bolts(sq8, 500)
    assert env.assign_bolts(False, 20).ok and env.split_bolts(8, 100, False).ok
    v = sq8.ammo.ammunition

    def lst(e):
        return [e.assigned[i] for i in range(n(e.assigned))]
    v[0].assigned.insert(v[0].assigned, "#", 9001)
    v[1].assigned.insert(v[1].assigned, "#", 9002)
    assert env.sort_bolts(8, 50, False).ok
    assert 9001 in lst(v[0]) and 9002 in lst(v[1]) and lst(v[0]) == sorted(lst(v[0])), (lst(v[0]), lst(v[1]))
    assert env.squad_ammo(sq8).train_metal is not None
    lua.execute("""local env, v = ... local old = env.df.item.find
        env.df.item.find = function(id) if id == 9002 then error('gone wrong') end return old(id) end""", env, v)
    a = env.squad_ammo(sq8)
    assert a.train_metal is None and a.reserve_metal is None, dict(a)


if __name__ == "__main__":
    finish()
