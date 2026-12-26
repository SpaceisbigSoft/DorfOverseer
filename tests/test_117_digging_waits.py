"""(0.117) Digging and pieces that waited for no good reason in the seventh game (0.115, 26 Dec 2026).

  crew    the Merchant city's seventh hand joined a squad on day 77: no digger for 41 days, 198 tiles in reach stood for
          61; the War-hold: seven migrants halved the meals a head on day 90, none for 35 days with 336 tiles marked
  depot   the War-hold's wagon road, 111 tiles, lay from day 197 to 319 at the game's own level 4
  pieces  of 630 askings for a piece "done first" 310 only waited for a place, and three of those read "nobody came: not
          asked again"

    python tests/test_117_digging_waits.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, make_test, test  # noqa: E402

import planner  # noqa: E402,F401
import planner_depot as PD  # noqa: E402
from features import f_dig_crew as C, f_finished as F, f_works_finish as W  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, Proposal  # noqa: E402

CFG = dict(PLANNER_CONFIG)
lua_test = make_test(before=need_lua)
SHOPS = {"workshops": {"Still": 1, "Kitchen": 1}}


def fort(adults, tiles, pop=7, crew=0, drink=80, meals=40, plants=60, shops=SHOPS):
    """tiles: marked, a level's; the store in pieces, not a head."""
    return {"date": {"year": 250, "tick": 94000}, "_errors": {}, "dwarves": {"total": pop}, "civ_alert": False,
            "stocks": {"drink": drink, "prepared_meals": meals, "plants": plants}, "buildings": shops, "founding": {"stairs": True},
            "labor": {"adults": adults, "picks": 3, "miners": 3, "dig": tiles}, "projects": {"open": [], "max_open": 2},
            "dig_crew": {"size": crew, "n": crew, "members": []}}


def rule(s, m=None, day=0, extra=()):
    m = m or Memory()
    m.ext.setdefault("dig_crew", {})
    ps, notes = list(extra), []
    C.crew_rule(s, NS(memory=m, cfg=CFG, now=101_000_000 + day * TICKS_PER_DAY), ps, notes)
    return ps


@test("crew: four to six grown hands spare one from 20 tiles on, till the last is dug; three hands none; seven as before")
def _():
    assert [C.size(fort(6, n), CFG, 0) for n in (0, 19, 20, 220)] == [0, 0, 1, 1]
    assert [C.size(fort(6, n), CFG, 1) for n in (0, 1, 220)] == [0, 1, 1]
    assert [C.size(fort(a, 220), CFG, 0) for a in (3, 4, 7, 12)] == [0, 1, 1, 2]
    assert C.size(fort(3, 220), CFG, 1) == 0


@test("crew: the Merchant city on day 77, six grown hands and 220 tiles: he digs on; three hands: he goes, and the words are true")
def _():
    m = Memory()
    assert not [p for d in range(12) for p in rule(fort(6, 220, crew=1), m, d) if p.rule == "dig_crew"]
    m, got = Memory(), []
    for d in range(12):
        got += [p for p in rule(fort(3, 220, crew=1), m, d) if p.rule == "dig_crew"]
    assert got and got[0].action["size"] == 0 and "3 grown hands" in got[0].reason and "nothing is left" not in got[0].reason, got


def warhold(crew, food=8.5, drink=7.9):
    """Day 90: 14 dwarves, 1.2 meals a head."""
    return fort(11, 336, pop=14, crew=crew, drink=int(drink * 14), meals=17, plants=int(food * 14) - 17)


@test("crew: meals few, food of every kind there: of two one goes at once, one digs on and no rule sends him home; food or drink short too: nobody")
def _():
    home = Proposal("free_miners", {"type": "free_miners"}, "drink or meals are short", 1)
    ps = rule(warhold(2), extra=[home])
    assert [p.action for p in ps] == [{"type": "dig_crew", "size": 1}] and ps[0].priority == 1 and "but for one" in ps[0].reason, ps
    assert rule(warhold(1), extra=[home]) == []
    for low in ({"food": 5.5}, {"drink": 1.9}):
        ps = rule(warhold(1, **low), extra=[home])
        assert [p.action for p in ps] == [{"type": "dig_crew", "size": 0}], (low, ps)


@test("crew: two thresholds: one is taken anew only with half as much again in store, and more than one only when meals are half as much again too")
def _():
    assert C.size(warhold(0), CFG, 0) == 0 and C.size(warhold(0, food=9.1), CFG, 0) == 1 and C.size(warhold(1, food=6.1), CFG, 1) == 1
    s = fort(12, 336, pop=14, crew=1, drink=110, meals=30, plants=90)            # (2.1 meals a head: over the line, under half as much again)
    assert C.size(s, CFG, 1) == 1
    s["stocks"]["prepared_meals"] = 43
    assert C.size(s, CFG, 1) == 2


@test("crew: while one digs on, short meals are no cause for a level or a work that stands still")
def _():
    s = warhold(1)
    assert "meals" not in W.why_no_digging(s, CFG)
    s["dig_crew"]["n"] = 0
    assert "meals are short" in W.why_no_digging(s, CFG)


def road(m, day, step="dig", waiting=True, **dd):
    s = {"inner_depot": {"step": step, "waiting": waiting, "why": "111 tile(s) to dig", "inside": True, "old": 1}, "civ_alert": False,
         "others_on_map": {"threats": []}, "date": {"year": 250, "tick": 236000 + day * TICKS_PER_DAY}, "dwarves": {"total": 40},
         "buildings": {"deep_depot": {"stage": "digging", "tiles_left": 111, "stalled": 0, **dd}}, "entrances": {}}
    ps: list = []
    PD.depot_rule(s, NS(memory=m, cfg=CFG, traits={}, citizens=40, rules={}, now=101_000_000), ps, [])
    return [p.action for p in ps]


@test("depot: a fort's wagon road is dug sooner by its days: 3 at once, 2 after a fortnight, 1 after four weeks; asked once each")
def _():
    m, pri, got = Memory(), 4, []
    for day in range(60):
        for a in road(m, day, pri=pri):
            pri = a["pri"]
            got.append((day, a))
    assert got == [(d, {"type": "deep_depot", "pri": n}) for d, n in ((0, 3), (14, 2), (28, 1))], got


@test("depot: nothing asked of an older game script, with nothing left, or at another step")
def _():
    m = Memory()
    assert road(m, 40) == [] and road(m, 40, pri=4, tiles_left=0) == [] and road(m, 40, step="passage", pri=4) == []


ROW = {"e": 41, "kind": "Chair", "reach": True, "x": 25, "y": 238, "z": 170}


def pieces(m, day, ids=(1, 2, 3)):
    s = {"built_watch": {"n": len(ids), "done": 9, "list": [dict(ROW, id=i, days=20 + day) for i in ids]},
         "finished": {"mode": True, "pieces": {str(i): {"level": 14, "kind": "dining"} for i in ids}, "closed": 0, "levels": []}}
    ps, notes = [], []
    m.ext.setdefault("finished", {})
    now = 101_000_000 + day * TICKS_PER_DAY
    F.finished_rule(s, NS(cfg=CFG, memory=m, now=now), ps, notes)
    return [p.action for p in ps if p.action["type"] == "pieces_first"], notes, now


def play(days, answer):
    m, asked, all_notes = Memory(), [], []
    for d in range(days):
        acts, notes, now = pieces(m, d)
        all_notes += notes
        for a in acts:
            F.record(a, {"ok": True, "ids": a["ids"], **answer(a)}, m, now)
            asked.append((d, a))
    return asked, all_notes


@test("pieces: one that found no place is not \"tried\": asked for on, and one of them in three days takes a place before the orders")
def _():
    asked, notes = play(40, lambda a: {"on": a["ids"] if a.get("turn") else []})
    turns = [(d, a["ids"]) for d, a in asked if a.get("turn")]
    assert turns[0][0] == 1 and all(len(i) == 1 for _d, i in turns), turns
    days = [d for d, _i in turns]
    assert all(b - a >= 3 for a, b in zip(days, days[1:])), days
    assert {i for _d, ids in turns for i in ids} == {1, 2, 3}, turns
    first = [d for d, a in asked if not a.get("turn")]
    assert first[:3] == [0, 7, 14], first                    # (a turn does not put the weekly asking off)


@test("pieces: one done first three times and still unbuilt is not asked again, as before; an older game script's answer counts as before")
def _():
    for answer in (lambda a: {"on": a["ids"]}, lambda a: {}):
        asked, notes = play(40, answer)
        assert [d for d, _a in asked] == [0, 7, 14] and any("was put first 3 times" in n for n in notes), asked


@lua_test("pieces, the game's side: who has a place is named; with turn one piece, in a class before the orders' own")
def _():
    from lupa import LuaRuntime
    import test_110_dig_finished as T
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(T.WORLD, (ROOT / "lua" / "ai-feat-finished.lua").read_text(encoding="utf-8"))
    g = lua.globals()
    lua.execute("""local want = reqscript
      E.is_on = function() return true end
      G[2].jobs[1].flags.suspend = false
      local r = E.reqscript
      E.reqscript = function(n)
        if n ~= 'ai-feat-donow' then return r(n) end
        return {is_on = function() return true end, want = function(c, jobs) ASKED = {c, #jobs} jobs[1].flags.do_now = true return {first = 1, waiting = #jobs - 1, already = 0} end}
      end""")
    r = g.E.pieces_first(lua.eval("{ids = {1, 2}}"))
    assert r.ok and list(r.ids.values()) == [1, 2] and list(r.on.values()) == [1] and g.ASKED[1] == "pieces", dict(r)
    r = g.E.pieces_first(lua.eval("{ids = {2, 1}, turn = true}"))
    assert list(r.ids.values()) == [2] and list(r.on.values()) == [2] and (g.ASKED[1], g.ASKED[2]) == ("pieceturn", 1), dict(r)
    import re
    src = (ROOT / "lua" / "ai-feat-donow.lua").read_text(encoding="utf-8")
    rank = {k: float(v) for k, v in re.findall(r"^    (\w+)\s*= \{rank = ([\d.]+)", src, re.M)}
    assert rank["dead"] < rank["pieceturn"] < rank["orders"], rank


@lua_test("count: a tile marked at one day's look and open at the next is dug; a mark taken off is not; what was marked before a load neither")
def _():
    import test_114_refdig_stale as T
    lua, G, E = T.world()
    lua.execute(T.HALL)
    E.rows()
    assert E.count() == (0, 4)
    lua.execute("dig(10, 5, 3) dig(11, 5, 3) G.marks['13,5,3'] = nil")
    T.days(lua, G, E, 1)
    assert E.count() == (2, 1)
    T.days(lua, G, E, 3)
    assert E.count() == (2, 1)


@test("count: every four weeks one line in the journal: the tiles, over a load of the scripts too, the crew, the levels that stood")
def _():
    m, out = Memory(), []
    m.ext["works_finish"] = {}
    for d in range(60):
        s = {"date": {"year": 250, "tick": 100 + d * TICKS_PER_DAY}, "works_finish": {"mode": True, "dug": d * 3 if d < 20 else (d - 20) * 3, "marks": 40},
             "dig_crew": {"n": 2, "looks": {"all": 80, "dig": 48}}, "_dig_causes": [{"id": 6, "days": 12, "cause": "elsewhere"}]}
        out += [(d, r) for r in W.journal(s, m) if r["kind"] == "dig_month"]
    assert [(d, r["days"], r["tiles"]) for d, r in out] == [(28, 28, 81), (56, 28, 84)], out
    r = out[0][1]
    assert (r["marks"], r["crew"], r["digs_pct"], r["stands"]) == (40, 2, 60, [{"id": 6, "days": 12, "cause": "elsewhere"}]) and "81 tiles" in r["text"], r
    assert W.journal({"date": {"year": 250, "tick": 9}, "works_finish": {"mode": True}}, m) == []            # (an older game script)


@lua_test("count: what the crew does besides digging is told by name, the commonest first")
def _():
    import test_110_dig_crew as T
    lua, G, act = T.world()
    act(2)
    lua.execute("""E.df.job_type[77], E.df.job_type[78] = 'HarvestPlants', 'StoreItemInBarrel'
      G.jobs = {{id = 5, x = 1, y = 1}}
      G.u[1].job.current_job, G.u[2].job.current_job = {job_type = 77}, {job_type = 77}
      E.look()
      G.u[2].job.current_job = {job_type = 78}
      E.look()""")
    rows = [(r.job, r.n) for r in lua.eval("E.section().others").values()]
    assert rows == [("HarvestPlants", 3), ("StoreItemInBarrel", 1)], rows


if __name__ == "__main__":
    sys.exit(finish())
