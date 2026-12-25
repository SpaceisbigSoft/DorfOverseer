"""(0.110 4.8) The same count on both sides: the refuse beside a dump, the shop placed and not built, the spot of a
way in, the doctors a recompute left without their labour.

    python tests/test_110_idle_counts.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_core  # noqa: E402
import planner_mood_help as MH  # noqa: E402
import planner_moods as MO  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_gates_open import middle_of  # noqa: E402

DAY = 1200


def off(fn):
    CFG["safety_honest_bridge_on"] = False
    try:
        return fn()
    finally:
        CFG["safety_honest_bridge_on"] = True


@test("lua: the report's near_refuse is what mark_dump near takes: bars, the fort's own dead and the marked are not in it")
def _():
    need_lua()
    from test_disposal_actions import mk, opts
    from test_item8_dump_near import fort
    lua, env, w = fort(ramps=())
    for _ in range(12):
        mk(lua, w, kind="BAR", flags={"forbid": True}, pos=(12, 8, 150))
    mk(lua, w, kind="ARMOR", flags={"forbid": True}, pos=(9, 9, 149))
    mk(lua, w, kind="ARMOR", flags={"dump": True}, pos=(9, 9, 149))
    zn = env.report().dump_zones[1]
    assert (zn.near_unmarked, zn.near_refuse) == (13, 1), (zn.near_unmarked, zn.near_refuse)
    assert env.mark_dump(opts(lua, near=True), False).n == zn.near_refuse
    assert env.report().dump_zones[1].near_refuse == 0


@test("fort C: 19 items beside the dump, none of them refuse: nothing asked (12 of 15 were refused); refuse there: asked; off: as before")
def _():
    from test_item8_dump_near import disposal, st
    assert "disposal_dump_near" not in disposal(st({"ramp_edge": 0, "near_unmarked": 19, "near_refuse": 0}))[0]
    p = disposal(st({"ramp_edge": 0, "near_unmarked": 40, "near_refuse": 25}))[0].get("disposal_dump_near")
    assert p and "25 items" in p.reason, p
    assert "disposal_dump_near" in off(lambda: disposal(st({"ramp_edge": 0, "near_unmarked": 19, "near_refuse": 0}))[0])


def refused(m, rule, now, kind="Leatherworks"):
    s = {"date": {"year": now // 403200, "tick": now % 403200}, "moods": {"list": []}}
    p = Proposal(rule, {"type": "place_mood_shop", "kind": kind}, "", 0)
    MH.note_mood_help(p, {"ok": False, "rejected": True, "error": f"a {kind} is placed already and waits to be built"}, s, m, now)
    return MO.shop_placed(s, m, kind)


@test("a shop that stands unbuilt is not asked for again: the mark is renewed by the refusal; a mood's own for 40 days; off: as before")
def _():
    t0 = 100 * 403200
    for rule in ("gear_leather_shop", "mood_reserve"):
        m = Memory()
        assert all(refused(m, rule, t0 + d * DAY) for d in (0, 21, 42, 63)), rule
    m = Memory()
    assert [refused(m, "mood", t0 + d * DAY) for d in (0, 21, 42)] == [True, True, False], m.mood_help
    assert off(lambda: refused(Memory(), "mood_reserve", t0)) is False
    m = Memory()
    MH.note_mood_help(Proposal("mood_reserve", {"type": "place_mood_shop", "kind": "Loom"}, "", 0),
                      {"ok": False, "error": "no free 3x3 of roofed floor"}, {"moods": {}}, m, t0)
    assert "Loom" not in (m.mood_help.get("shop_placed") or {})


@test("the stair starts where one of them stands: the medians taken apart gave a tile between them")
def _():
    rows = [{"x": 10, "y": 90, "z": 150}, {"x": 50, "y": 10, "z": 151}, {"x": 90, "y": 50, "z": 152}]
    spots = {(r["x"], r["y"], r["z"]) for r in rows}
    assert off(lambda: middle_of(rows)) == (50, 50, 151) not in spots
    assert middle_of(rows) in spots
    assert middle_of(rows[:1]) == (10, 90, 150)
    crowd = [{"x": 20 + i, "y": 30, "z": 140} for i in range(5)] + [{"x": 200, "y": 5, "z": 160}]
    assert middle_of(crowd) == (22, 30, 140)


@test("a siege shop's unbuilt job is put first when it is asked for again (the source)")
def _():
    src = (ROOT / "lua" / "ai-siege.lua").read_text(encoding="utf-8")
    body = src[src.index("function place_mood_shop"):]
    assert "local n, old = shop_unfinished(kind)" in body and "shop_first(old)" in body[:900]


@test("lua: a doctor by his post counts though a recompute took his labour: nobody without the skill is given it; one resting from work doesn't count")
def _():
    need_lua()
    import test_i5_bedrest as I5
    rows = [{"id": 1, "x": 50, "rq": ["rq_surgery"]}, {"id": 20, "x": 50, "staff": True}, {"id": 5, "x": 50}]
    for post, away, healthy in ((3, False, 1), (4, False, 1), (9, False, 0), (3, True, 0)):    # doctor, diagnostician, another post
        env, units, _, _, _ = I5.health(rows, posts=[{"id": 1, "type": post, "unit_id": 20}])
        env.LABOR_FAKE.rec_member_ids = env.load(f"return function() return {{[{20 if away else 21}] = true}} end")()
        b = env.survey().bed
        assert b.healthy_diagnosers == healthy, (post, away, dict(b))
        assert (b.healer_candidate is None) == bool(healthy), (post, away)


if __name__ == "__main__":
    finish()
