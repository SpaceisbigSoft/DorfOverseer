"""(0.119 night, lane asks) What the four long games of 28 Dec asked for in vain, by their own numbers.

    python tests/test_119_nasks_vain.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402,F401
import planner_carry as PC  # noqa: E402
import planner_freetime as F  # noqa: E402
import planner_prospect as PP  # noqa: E402
import planner_squad_life as SL  # noqa: E402
from features import f_moods as FM, f_orders as FO  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY  # noqa: E402

NEED = {"MakeMerry": {"met": 1, "n": 23}, "PrayOrMeditate": {"met": 15, "n": 42}, "Socialize": {"met": 0, "n": 2}, "TakeItEasy": {"met": 1, "n": 26}}


def soldiers(can=None, away=0, word=0, need=NEED, tally=(57, 16), **bad):
    """The War-hold, winter of 253: 16 of 57 leaves met a need, rest 1 of 26."""
    v = {"out": [{"id": i} for i in range(away)], "tally": {"n": tally[0], "met": tally[1], "need": need}, "word": word}
    if can is not None:
        v["can"] = {"n": sum(can.values()), "need": can}
    bad = bad or {"PrayOrMeditate": 10, "MakeMerry": 11, "TakeItEasy": 13}
    return {"date": {"year": 253, "tick": 1000}, "civ_alert": False, "freetime": v, "others_on_map": {"threats_that_can_reach_dwarves": 0},
            "dwarves": {"total": 110, "adults": 105, "in_squads": 40}, "needs": {"needs": {k: {"badly_soldiers": n} for k, n in bad.items()}},
            "stocks": {"drink": 9000, "meals": 9000, "food": 9000, "prepared_meals": 9000}, "military": {"squads": [{"id": 1, "members": 10, "routine": "Ready"}]}}


def leaves(s):
    import dig_keepers
    old, p = dig_keepers.fed, []
    dig_keepers.fed = lambda *a, **k: True
    try:
        F.rule(s, NS(cfg=CFG, memory=None), p, [])
    finally:
        dig_keepers.fed = old
    return [q.action for q in p]


@test("free days: rest met 1 in 26 is given up, prayer (15 in 42) and what is not judged yet go on")
def _():
    a, = leaves(soldiers({"PrayOrMeditate": 3, "TakeItEasy": 5}))
    assert a["needs"] == ["PrayOrMeditate", "MakeMerry", "Socialize"] and "hold" not in a, a
    a, = leaves(soldiers({"PrayOrMeditate": 3}, need={"PrayOrMeditate": {"met": 3, "n": 9}}, tally=(9, 3)))
    assert "needs" not in a, a
    # armies, summer of 259: 1 of 26 in all ended everybody's days, those of the believers (16 judged) too
    s = soldiers({"PrayOrMeditate": 2}, tally=(26, 1), need={"MakeMerry": {"met": 0, "n": 24}, "PrayOrMeditate": {"met": 1, "n": 16}, "TakeItEasy": {"met": 0, "n": 24}})
    assert leaves(s)[0]["needs"] == ["PrayOrMeditate", "Socialize"]


@test("free days: nobody off duty who could have them, or all places taken: not asked, only the word every five days")
def _():
    only_rest = {"TakeItEasy": 5}
    assert leaves(soldiers({}, word=2)) == [] and leaves(soldiers(only_rest, word=2)) == []
    assert leaves(soldiers({}, word=5))[0]["hold"] is True
    assert leaves(soldiers({"PrayOrMeditate": 4}, away=10, word=3)) == []
    assert leaves(soldiers({"PrayOrMeditate": 4}, away=10, word=5))[0]["hold"] is True
    assert "hold" not in leaves(soldiers({"PrayOrMeditate": 4}, away=9, word=3))[0]
    assert "hold" not in leaves(soldiers(None))[0], "an older bridge: as before"


@test("lua free days: only for the needs asked; the report says who could; the word alone is no refusal")
def _():
    from test_113_freetime_days import world
    out = world().execute(r"""
      MAN(1, 7, {[2] = -90000}) MAN(2, 7, {[1] = -12000}) MAN(3, 8, {[1] = -90000})
      local c = ENV.section().can
      local r = ENV.free_days({most = 5, days = 7, needs = {'PrayOrMeditate'}})
      local c2 = ENV.section()
      UNITS = {}
      SITE = {}
      local h, n = ENV.free_days({most = 5, days = 7, hold = true}), ENV.free_days({most = 5, days = 7})
      return c.n, c.need.MakeMerry, c.need.PrayOrMeditate, r.members, r.added[1], c2.can.n, c2.word, h.ok, n.ok
    """)
    assert out == (2, 1, 1, 1, "d2", 1, 0, True, False), out


def clothes(who, lie=33):
    s = {"date": {"year": 253, "tick": 1000}, "civ_alert": False,
         "needs": {"clothing": {"bare": who, "wearable": {k: {"stockpile": lie} for k in ("shoes", "legs", "body")}}}}
    p, n = [], []
    SL.clothes_rule(s, NS(memory=NS(ext={}, trimmed={}), cfg=CFG), p, n)
    return p, n


@test("clothes: who was told lately or has nothing in reach is not asked for (97 of 257 refused); he is named")
def _():
    one = {"shoes": 1, "legs": 1, "body": 1}
    p, n = clothes({"civil": one, "own": 0, "ask": 0, "none": 1, "who": [{"id": 9, "name": "Oddom", "why": "a human: no clothes of that make lie free"}]})
    assert not p and any("Oddom" in x and "human" in x for x in n), (p, n)
    assert not clothes({"civil": one, "own": 1, "ask": 0, "told": 1})[0]
    assert clothes({"civil": one, "own": 1, "ask": 1})[0] and clothes({"civil": one, "own": 0})[0]


@test("lua clothes: the census says whom the deed could serve, by the deed's own test")
def _():
    from test_118_clothes_count import world as cw
    lua, env, S, _p, _w = cw()
    lua.globals().E = env
    lua.execute("""E.df.global.plotinfo = {race_id = 5}
        E.item(1, 'PANTS'); E.item(5, 'PANTS', {flags = {owned = true}})
        E.man(10, -1, {}); E.man(12, -1, {}, {5}); E.man(13, -1, {}); E.man(14, -1, {})
        E.units[13].race = 7; E.df.creature_raw = {find = function() return {name = {[0] = 'human'}} end}
        E.units[14].flags1 = {caged = true}; E.units[14].race = 9
        for _, i in ipairs({10, 12, 13}) do E.units[i].flags1 = {} end""")

    def row():
        r = lua.eval("{civil = {}, squad = {}, own = 0, ask = 0}")
        for i in (10, 12, 13, 14):
            S.bare_row(r, env.units[i], lua.table_from({"SHOES": True, "ARMOR": True}))
        return r
    r = row()
    assert (r.civil.legs, r.ask, r.told, r.none) == (4, 2, None, 2), dict(r)
    assert ["human" in r.who[1].why, "cage" in r.who[2].why] == [True, True], (r.who[1].why, r.who[2].why)
    assert S.clothes(lua.table_from({})).told == 1
    env.units[10].owned_items = lua.table_from([1])
    r = row()
    assert (r.ask, r.told) == (0, 2) and S.clothes(lua.table_from({})).rejected, dict(r)


@test("exploratory tunnels: as many still open as would be dug (180 of 567 calls): not asked; one slot free: asked")
def _():
    from test_r34a_miners import explore, fort, refused_gems
    from planner import Memory
    for still, want in ((5, 0), (4, 1), (None, 1)):
        s, m = fort(), Memory()
        s["labor"].update({} if still is None else {"explore_open": still})
        refused_gems(s, m)
        got = [p for p in explore(s, m)[0] if p.action["type"] == "explore_dig"]
        assert len(got) == want, (still, got)


@test("lua explore: the report's count of open tunnels is the call's own, and nought once they are dug")
def _():
    need_lua()
    from test_r34a_miners import ROOM, run_lua
    run_lua(ROOM, """function(env, dig, dug)
        local X = env.reqscript('ai-industry-explore')
        assert(X.still_open() == 0, 'none yet')
        local r = env.explore(16, 2, false)
        assert(r.tunnels == 2 and X.still_open() == 2, 'two open ' .. tostring(X.still_open()))
        assert(env.explore(16, 2, false).pending == X.still_open(), 'the call says the same')
    end""")


@test("the glassmaker's pick: a soldier or a bench hand is nobody to give it to (44 of 48 refused); the danger is told")
def _():
    was, FM.glass_short = FM.glass_short, lambda s, c: True
    try:
        def ask(**g):
            p, n = [], []
            FM.glass_mine_rule({"civ_alert": False, "mood_stock": {"glassers": {"n": 1, "digging": 0, **g}},
                                "labor": {"picks": 4, "miners": 3, "dig": 90}}, NS(cfg=CFG), p, n)
            return len(p), len(n)
        assert ask(free=0) == (0, 1) and ask(free=1) == (1, 0) and ask() == (1, 0)
    finally:
        FM.glass_short = was


@test("lua glass: free counts by the deed's own test")
def _():
    from test_117_deaths_glass import world as gw
    lua, w = gw()
    lua.globals().W = w
    lua.execute("""local g = W.GD; local u = W.units[2]
        W.env.df.unit_labor.MINE = 1
        g.reqscript = function(n) if n == 'ai-labor' then return {rec_member_ids = function() return {} end, bench_ids = function() return BENCH or {} end} end
            return {citizens = function() return {u} end, name_of_raw = function() return 'x' end} end
        package.loaded.x = nil""")
    src = (ROOT / "lua" / "ai-glass-draft.lua").read_text(encoding="utf-8")
    lua.globals().SRC = src
    lua.execute("local e = setmetatable({}, {__index = W.GD}); assert(load(SRC, 'g', 't', e))(); G2 = e")
    G2 = lua.globals().G2
    r = G2.report()
    assert (r.n, r.free) == (1, 1) and G2.to_mine(lua.table_from({"dry_run": True})).ok
    lua.execute("BENCH = {[2] = true}")
    r = G2.report()
    assert (r.n, r.free) == (1, 0) and G2.to_mine(lua.table_from({"dry_run": True})).rejected


@test("unforbid: armies, 6 Timber to 5 Granite: after 129 stayed (111 in the caverns) not again until a battle left more")
def _():
    import planner_unforbid as U
    m, asks = NS(ext={}), []
    skipped = {"artifact": 9, "busy": 1, "cavern": 111, "reason": 11, "unknown": 282}
    # (day, counted, let go, more, skipped for a danger): the night's own rows
    for day, n, freed, more, danger in ((6, 769, 300, True, 0), (12, 469, 300, True, 0), (18, 203, 74, None, 0), (24, 129, 0, None, 0), (29, 129, 0, None, 0),
                                        (35, 129, 0, None, 21), (56, 129, 0, None, 0), (58, 823, 300, True, 205), (63, 818, 300, True, 0)):
        if U.worth(m, n, day * DAY, 25):
            asks.append(day)
            U.asked(m, n)
            U.record({"type": "unforbid_items"}, {"ok": freed > 0, "n": freed, "more": more, "skipped": {**skipped, **({"danger": danger} if danger else {})}}, m, day * DAY)
    assert asks == [6, 12, 18, 58, 63], asks
    m = NS(ext={})
    U.asked(m, 218)
    U.record({"type": "unforbid_items"}, {"ok": True, "n": 84, "skipped": {"danger": 4}}, m, DAY)
    assert U.worth(m, 134, 2 * DAY, 25), "what a danger held back is asked for again"


@test("carry: the workshops' goods wait while every `do now` place is taken (214 of 348 asks got none); what is promised still goes")
def _():
    def ask(on, waiting=0, **c):
        p = []
        PC.carry_rule({"civ_alert": False, "do_now": {"on": on, "cap_rest": 3},
                       "carry": {"waiting": waiting, "shop": {"waiting": 40, "held": 0, "came": 5, "gone": 9}, **c}}, NS(cfg=CFG), p, [])
        return [x.action for x in p]
    assert ask(3) == [] and ask(2) == [{"type": "carry_first", "shops": True}]
    assert ask(3, 2, by={"powder": 2}) == [{"type": "carry_first"}]


@test("orders: milk, wool and what lacked its material is no word on the hands; a statue nobody made is")
def _():
    from effects.report_base import _worked
    from effects.report_second import _first
    assert {"shear_creature", "milk_creature"} <= FO.NEVER

    def now(recipe, working=0, left=5):
        return {"orders": [{"id": 7, "recipe": recipe, "amount_left": left, "amount_total": 5, "jobs": {"n": 1, "working": working}}]}
    r = {"order_id": 7}
    assert _worked({}, now("milk_creature"), {}, r) is None and _worked({}, now("milk_creature", 1), {}, r) is True
    assert _worked({}, now("stone_statue"), {}, r) is False
    gone = {"orders": [], "_since": {"cancelled": {7}, "wanting": {7}}}
    assert _worked({}, gone, {}, r) is None and _worked({}, {**gone, "_since": {"cancelled": {7}}}, {}, r) is False
    a = {"orders": [7]}
    assert _first(now("make_quicklime"), gone, a, {}) is None and _first(now("bone_bolts"), now("bone_bolts"), a, {}) is False


@test("the ledger: an order taken off for want of material is marked so, one for want of hands is not")
def _():
    import effect_ledger as L
    f = {}
    for i, why in ((1, "hasn't moved in 28 days: cancel it; for want of material: no job came of it"), (2, "for want of hands: its job waited"),
                   (3, "the milk_creature order waits for animals to milk the dwarves turned down: taken off"), (4, "has made no job (no jet the dwarves can reach): take it off")):
        L._note_did(f, [(NS(action={"type": "cancel_work_order", "order_id": i}, reason=why), {"ok": True})], 100)
    got = L._since(f, 0, 200)
    assert got["cancelled"] == {1, 2, 3, 4} and got["wanting"] == {1, 3, 4}, got


@test("placed again: 21 of 22 `never` waited for a piece not made; a wall nobody can reach is not owed any day")
def _():
    from effects.beasts_seal_proof import _owes
    from effects.bridge_more import _replaced
    r = {"placed": [492]}
    row = {"id": 492, "kind": "Armorstand", "days": 89, "planned": True}
    w = lambda *q: {"built_watch": {"n": len(q), "list": list(q)}}  # noqa: E731
    assert _replaced({}, w({**row, "wants": ["1 Armorstand"]}), {}, r) is None
    assert _replaced({}, w(row), {}, r) is False and _replaced({}, w(), {}, r) is True
    d = {"door": 848, "state": "walling", "need": 3, "built": 2}
    assert _owes({"on": True}, {"doors": [d]}) and not _owes({"on": True}, {"doors": [{**d, "no_way": {"x": 132, "y": 127, "z": 161}}]})


@test("lua seal: armies' door 848: the last wall's tile out of the fort's reach for a week is told")
def _():
    need_lua()
    from test_118p2_seal_pocket import Hatch, K
    w = Hatch()
    assert w.row()["state"] == "walling"
    w.G.t = w.G.t + 8 * DAY
    assert w.row().get("no_way") is None, "a mason can walk there"
    real, near = w.F.GAME.group, {(x, y) for x in (15, 16, 17) for y in (21, 22, 23)}
    tile = w.lua.eval("function(t, k) return t[k] end")(w.G.by, K(16, 22))
    assert tile is not None
    w.F.GAME.group = lambda x, y, z: 77 if (x, y) in near and z == 5 else real(x, y, z)
    r = w.row()
    assert r["state"] == "walling" and dict(r["no_way"]) == {"x": 16, "y": 22, "z": 5}, dict(r)


@test("the page of a night leaves out what is drawn anew by design")
def _():
    import read_game as R
    assert {"arrivals_leash", "scan_entrances", "dismiss_alerts"} == R.BY_DESIGN
    assert 'q["action"] not in BY_DESIGN' in Path(R.__file__).read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
