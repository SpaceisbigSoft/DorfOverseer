"""(0.118y skill, 1.7) Archers in play lost what they had learned: a man who carries the fight's bolts alone never goes to the target.

B's copy, 27 Dec (run 173250): the first gear_bolts_sort took the practice stacks out of 8 of 10 quivers; 83 days on Constant training
with 270 bolts on the range's list, no point learned, skill 4.6 to 4.2. Scene `archers` (171605): 1.5 points a man a day so, 20.4 with
the stacks they carried counted as the range's.

    python tests/test_118y_skill_quiver.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_114_bolts_supply as B  # noqa: E402
harness.test = _test
from harness import finish, have_lua, skip, test  # noqa: E402

import planner_bow_dose as D  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import abs_tick  # noqa: E402


def winter(stocked=0, lent=0, **kw):
    """B, 4 Moonstone 257, run 173250: 520 bolts listed, 250 of them the reserve in ten quivers."""
    s, g = B.fort_b(**{**dict(units=520, kept=250, kept_metal=250, train_metal=50), **kw})
    q = s["military"]["squads"][1]
    q["ammo"]["lent"], q["range"] = lent, {"men": 10, "stocked": stocked, "shooting": 0, "drilling": 0, "xp": 3985.8}
    return s, g


def sorts(s, g, m=None, **cfg):
    return [a for a in B.ask(s, g, m, **cfg) if a["type"] == "gear_bolts_sort"]


@test("270 bolts for the range and none of the ten carries one: a stack of each is lent, once in 28 days; most provided: not")
def _():
    from features.f_gear import record
    (s, g), m = winter(), Memory()
    act = {"type": "gear_bolts_sort", "squad_id": 202, "reserve": 250, "keep": True, "lend": True}
    assert sorts(s, g, m) == [act]
    record(act, {"ok": False}, m, abs_tick(s))
    assert sorts(s, g, m) == [act], "refused: asked again"
    record(act, {"ok": True}, m, abs_tick(s))
    assert sorts(s, g, m) == []
    s["date"]["tick"] += 29 * 1200
    assert sorts(s, g, m) == [act] and sorts(*winter(7), Memory()) == []


@test("not on its month of rest, in an alarm, with nothing on the range's list, by an older bridge or switched off")
def _():
    s, g = winter()
    s["military"]["squads"][1]["routine"] = "Ready"
    assert sorts(s, g) == []
    s, g = winter()
    s["civ_alert"] = True
    assert sorts(s, g) == [] and sorts(*winter(units=310)) == [] and sorts(*winter(), gear_bow_quiver_on=False) == []
    s, g = winter()
    s["military"]["squads"][1]["ammo"].pop("lent")
    assert sorts(s, g) == []


@test("metal lent is the fight's: no iron ordered for it, no sort to fetch it back")
def _():
    lent = dict(stocked=9, lent=225, reserve=25, kept=25, kept_metal=25, train_metal=225)
    s, g = winter(**lent)
    assert sorts(s, g) == [] and all(r != "metal_bolts" for r, *_ in B.orders(s, g)), B.ask(s, g)
    assert sorts(s, g, gear_bow_quiver_on=False) == [{"type": "gear_bolts_sort", "squad_id": 202, "reserve": 250}], "off: all of it back"
    s, g = winter(**{**lent, "lent": 100, "train_metal": 100, "units": 395})
    assert B.orders(s, g)[0][:1] == ("metal_bolts",) and sorts(s, g)[0]["reserve"] == 250, "shot away: made anew, asked for on the reserve"
    f = B.E.EFFECTS[0]["check"]
    assert f(None, winter(**lent)[0], {"squad_id": 202, "reserve": 250, "keep": True}, {}) is True


@test("the season's line names the quiver as the short link")
def _():
    assert D.link(3.2, 82, 0, 19.2, 0, 0) == "quiver" and D.link(3.2, 82, 0, 19.2, 0, 80) == "shooting" and D.link(3.2, 82, 60, 19.2, 0, 0) == "supply"
    m = SimpleNamespace(ext={})
    for day in (85, 120, 165, 170):
        s, _ = winter()
        s["date"] = dict(s["date"], year=257, tick=day * 1200)
        B.S.note_shot(s, m, CFG)
    r = B.S.journal_line(m)
    assert r["link"] == "quiver" and r["with_practice"] == 0, r


def squad8(quivers):
    """The bridge's squad 8 (two men) with the bolts 91-94, 98 (92 and 94 iron); quivers: {place: [stack ids]}"""
    from test_r2_h4 import ammo_env
    lua, n, env, eq, sq7, sq8 = ammo_env()
    lua.execute("""local env, sq, q = ...
        env.dfhack.matinfo = {decode = function(it) return (it.id == 92 or it.id == 94)
            and {inorganic = {id = 'IRON'}, material = {flags = {IS_METAL = true}}} or nil end}
        local T = env.df.item_type
        T.QUIVER = T.QUIVER or 7777
        local hold = {}
        env.dfhack.items.getContainedItems = function(b) return hold[b] or {} end
        env.df.historical_figure = {find = function(id) return id >= 9000 and {unit_id = id} or nil end}
        local units = {}
        env.df.unit = env.df.unit or {}
        env.df.unit.find = function(id) return units[id] end
        for p, pos in env.ipairs(sq.positions) do
            local box, items = {getType = function() return T.QUIVER end}, {}
            for _, id in ipairs(q[p] or {}) do items[#items + 1] = env.df.item.find(id) end
            hold[box], pos.occupant = items, 9000 + p
            units[9000 + p] = {inventory = {{item = box}}}
        end""", env, sq8, lua.table_from({k: lua.table_from(v) for k, v in quivers.items()}))
    env.set_bolts(sq8, 500)
    assert env.assign_bolts(False, 20).ok and env.split_bolts(8, 100, False).ok
    v = sq8.ammo.ammunition
    return env, sq8, lambda i: [v[i].assigned[k] for k in range(n(v[i].assigned))], v


@test("lua: the practice stack a man carries stays his; without `keep` the sort takes it, as before")
def _():
    if not have_lua():
        skip("no lupa")
    env, sq, lst, v = squad8({0: [92], 1: [91]})
    assert env.sort_bolts(8, 50, False).ok and lst(0) == [92, 94]
    env.sort_bolts(8, 50, False, False, True)                       # both lent: the iron 92 and the wooden 91
    assert 92 in lst(1) and 91 in lst(1) and lst(0) == [94], (lst(0), lst(1))
    a = env.squad_ammo(sq)
    assert (a.lent, a.reserve_metal, a.train_metal, a.wanted) == (25, 25, 25, 500) and v[0].amount == 25, dict(a)
    assert env.sort_bolts(8, 50, False, True).moved_bolts == 0 and 92 in lst(1)
    assert env.sort_bolts(8, 50, False).ok and lst(0) == [92, 94] and v[0].amount == 50


@test("lua: soft before metal out of a full quiver, one stack a man, and none of a man who has one")
def _():
    if not have_lua():
        skip("no lupa")
    env, sq, lst, v = squad8({0: [92, 91], 1: [94]})
    env.sort_bolts(8, 120, False)
    r = env.sort_bolts(8, 120, False, True, True)
    assert 92 in lst(0) and 91 in lst(1) and 94 in lst(1), (lst(0), lst(1), dict(r))
    assert lst(0) == sorted(lst(0)) and lst(1) == sorted(lst(1))
    assert env.sort_bolts(8, 120, False, True, True).men_given == 0


if __name__ == "__main__":
    raise SystemExit(finish())
