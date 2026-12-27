"""(0.118) What the outside readers found in the mended 0.118, the work's part: each finding that held, as a test.

    python tests/test_118n_work_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import test_118m_work_readers as T8  # noqa: E402
import planner_bolt_supply as BS  # noqa: E402
import planner_farms_supply as F  # noqa: E402
from planner import Memory  # noqa: E402

lua_test = make_test(before=T8.DC.need)
CS, DA, ST = T8.CS, T8.DA, T8.ST


@lua_test("Codex 2: what the moods are short of can't be told: no bone or hair is removed from the dump for good; the rest is")
def _():
    lua, env, w = DA.world()
    w.dump(50, 10, 10, 150)
    lua.execute("""local env = ... local was = env.reqscript
        env.reqscript = function(n) if n == 'ai-bodies' then error('unread') end return was(n) end""", env)
    bone, rag = (DA.mk(lua, w, kind=k, race=2, flags={"forbid": True}, pos=(10, 10, 150)) for k in ("CORPSEPIECE", "REMAINS"))
    r = env.empty_dump(DA.opts(lua), False)
    assert r.ok and r.removed == 1 and rag.flags.removed and not bone.flags.removed, dict(r)


@lua_test("Codex 4: a shrub in a fruit zone with a suspended job isn't marked again: its jobs there are never taken off")
def _():
    g = T8.HW.gather_game([{"x": 3, "y": 3}, {"x": 4, "y": 4}])
    g["lua"].execute("""G.jobs[1].flags.suspend = true G.jobs[2].flags.suspend = true
        G.env.df.general_ref_building_civzone_assignedst = {is_instance = function(_, r) return r.zone == true end}
        G.jobs[1].general_refs = {{zone = true}}""")
    at = g["env"].gather_standing().at
    assert at["3,3,10"] and not at["4,4,10"]


@lua_test("Codex 5: with one to three places left for the orders one of them still goes by turns")
def _():
    lua, env, _w = ST.world()
    for levers in (37, 38, 39):
        seen = set()
        for turn in range(1, 60):
            rows = [{"kind": "order", "key": f"o{i:02}", "since": i} for i in range(20)] \
                + [{"kind": "lever", "key": f"l{i}", "since": 900} for i in range(levers)]
            out, _n = env.rank(ST.T(lua, rows), 40, turn)
            keys = {r["key"] for r in ST.py(out)}
            assert len(keys) == 40 and sum(k[0] == "l" for k in keys) == levers, (turn, len(keys))
            seen |= keys
        assert len(seen) == levers + 20, (levers, len(seen))


@test("Codex 10: the dwarf freed last is told first, whichever of the two watches freed him")
def _():
    m = Memory()
    s = {"farms_watch": {"freed": 0, "last": [], "full_hands": {"freed": 3, "last": [{"id": i, "tick": 100 - i} for i in (1, 2, 3)]}}}
    assert [x["id"] for x in F.journal(s, m)[0]["last"]] == [1, 2, 3]
    s["farms_watch"].update(freed=1, last=[{"id": 9, "tick": 500}])
    assert [x["id"] for x in F.journal(s, m)[0]["last"]] == [9, 1, 2]


@test("Codex 11: the men at the targets are counted when every bow squad's range is read, not by half of them")
def _():
    def squad(i, **r):
        return {"id": i, "members": 5, "weapon": "CROSSBOW", "ranged": True, "ammo": {"units": 100, "reserve_units": 0}, "range": r}

    def at(*squads):
        return BS._state({"military": {"squads": list(squads), "gear": {"bolts": 100}}})["at"]
    was, BS.is_ranged = BS.is_ranged, lambda q: True
    try:
        assert at(squad(1, xp=10, shooting=3), squad(2, xp=10, shooting=1)) == 4
        assert at(squad(1, xp=10, shooting=3), dict(squad(2), range=[])) is None
        assert at(squad(1, xp=10, shooting=3), squad(2, xp=10)) is None
    finally:
        BS.is_ranged = was


@lua_test("Gemini 1: a field still full of last season's potash as the new one begins is not fed until DF has tried in it")
def _():
    lua, w = CS.T.world()
    f = w.field(4, 3, 2)
    w.item("BAR", "POTASH:NONE", None, 2)
    w.tick = (257 * 336 + 60) * T8.DAY
    f.max_fertilization, f.current_fertilization, f.last_season = 2, 2, 0
    assert CS.T.act(lua, w, "potash", "potash_feed", "{plot = 4}").ok
    w.tick = (257 * 336 + 85) * T8.DAY
    lua.execute("local env = ... env.df.global.cur_season = 1", w.potash)
    assert w.potash.report().done is None
    f.last_season = 1
    assert w.potash.report().done is True


if __name__ == "__main__":
    finish()
