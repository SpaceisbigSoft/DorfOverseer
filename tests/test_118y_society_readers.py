"""(0.118y society) What the fourth reading found true in the society files.

    python tests/test_118y_society_readers.py

A full list of building slots answered no petition; a guildhall under way kept the quick temple off; the first shelter was drawn
dry; a forbidden body waited for a free tomb though it had its own; another's slab kept a ghost's blank from being ordered; the
thirteenth tantrum-thrower kept a hospital post, and the most frequent ones never counted as chronic for 28 days.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_locations as PL  # noqa: E402
import planner_society as PS  # noqa: E402
import test_k52_dry_shelter as K52  # noqa: E402
import test_r1_g8 as G8  # noqa: E402
import test_r47_tantrums as TT  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import player_rules  # noqa: E402


@test("petitions: every slot taken: the promised hall waits, and a petition for one already promised is still answered")
def _():
    s = TT.fort()
    s["projects"] = {"open": [{"kind": "well", "id": 7}, {"kind": "dining", "id": 8}], "max_open": 2}
    wish = {"loc": "TEMPLE", "tier": 1, "deity_hf": 55, "deity": "Rimtar"}
    s["petitions"] = {"agreed": [dict(wish, id=174, days=30)], "pending": [dict(wish, id=175, type="Location", days=60)]}
    s["locations"] = {"list": []}
    s["settings"] = {"traits": {"piety": 60}}
    s["dwarves"]["total"] = 80
    props, notes = [], []
    PL._location_petition_rules(s, CFG, props, notes, player_rules(s), Memory())
    assert any("waits for a building slot" in n for n in notes) and not [p for p in props if p.rule == "petition_build"], notes
    a = [p.action for p in props if p.rule == "petition_answer"]
    assert a and a[0]["id"] == 175 and a[0]["accept"] is True, (props, notes)


@test("quick temple: a guildhall being dug (kind temple, for a trade) is no temple; one for a god is")
def _():
    def ask(ded):
        s = {"locations": {"count": {}}, "buildings": {"zones": {"DiningHall": 1}}, "needs": {"needs": {"PrayOrMeditate": {"distracted": 40, "badly": 40}}},
             "projects": {"open": [dict({"kind": "temple", "id": 9}, **({"dedication": ded} if ded else {}))]}, "_errors": {}}
        props = []
        PL._quick_location_rule(s, CFG, props, {})
        return [p.rule for p in props]
    assert ask({"profession": "MINER"}) == ["quick_temple"]
    assert ask({"deity_hf": 55}) == [] and ask(None) == []


@test("shelter: the first drawing too gives a level with no water up for the whole fort")
def _():
    lua, env = K52.world()
    lua.execute("WHOLE_DRINK = 40")
    env.alert_has_burrow = lambda: False
    lua.execute("local env = ...; package.loaded.utils = nil; require = function() return {insert_sorted = function() end} end", env)
    env.require = lua.eval("require")
    r = env.setup_shelter()
    assert list(lua.eval("CALLS").values()) == ["picked", "whole"] and r.ok and r.tiles == 500, dict(r)


def dead(free, given):
    s = {"date": {"year": 251, "tick": 1000}, "orders": [], "_errors": {}, "tools": {}, "supplies": {}, "projects": {"open": []},
         "dead": {"ghosts": 0, "unburied": 1, "free_tombs": free, "why": {"forbidden": 1, "forbidden_reach": 1}},
         "bodies": {"own": {"tomb_no_job": given}}}
    props = []
    PS._dead_notes(s, [], props, {}, Memory())
    return [p for p in props if p.action.get("type") == "unforbid_dead"]


@test("burial: a forbidden body whose own tomb stands empty is unforbidden though no other tomb is free; with neither: not")
def _():
    p = dead(0, 1)
    assert p and "1 tomb(s) stand given and empty" in p[0].reason, p
    assert not dead(0, 0) and "1 tomb(s) stand free" in dead(1, 0)[0].reason


@test("ghosts: one with no slab gets a blank ordered though another's engraved slab lies unbuilt; an order under way: no second")
def _():
    def ask(**sup):
        s = G8.ghost_fort(**sup)
        props = []
        PS._dead_notes(s, [], props, {"engrave_slabs": True}, Memory())
        return props
    props = ask(ghosts_no_slab=1, ghost_slabs=0, ghosts_unslabbed=1)
    b = [p for p in props if p.rule == "slabs_ahead_blanks"]
    assert b and b[0].action == {"type": "work_order", "recipe": "stone_slab", "amount": 1} and b[0].is_order, props
    assert [p for p in props if p.action["type"] == "place_slabs"]
    for sup in ({"ghosts_unslabbed": 0}, {"ghosts_unslabbed": 1, "slabs": 1}):
        assert not [p for p in ask(ghost_slabs=0, **sup) if p.rule == "slabs_ahead_blanks"], sup


@test("tantrums: past the 12 rows those with a post or hospital work are still told; one a day for 40 days keeps a start 28 days old")
def _():
    lua, env, w = TT.world()
    units, now = {}, 300 * TT.YEAR + 1000
    for i in range(1, 16):
        w.unit(TT.T(lua, dict({"id": i, "name": f"d{i}"}, **({"posts": [{"location_id": 3, "type": 8}]} if i == 15 else {}))))
        units[str(i)] = {"t": [now - 5 * TT.DAY] * (1 if i == 15 else 3)}
    w.site["ai-overseer/tantrums"] = TT.T(lua, {"units": units})
    rows = TT.py(env.report())["dwarves"]
    assert len(rows) == 13 and rows[-1]["id"] == 15 and rows[-1]["posts"], [r["id"] for r in rows]
    lua, env, w = TT.world()
    u = w.unit(TT.T(lua, {"id": 1, "name": "Muterazor"}))
    env.df["global"].cur_year_tick = 1000
    for _ in range(40):
        TT.tantrum(u), env.report()
        TT.advance(env, 400)
        TT.tantrum(u, False), env.report()
        TT.advance(env, 800)
    t = TT.py(env.report())["dwarves"][0]["ticks"]
    assert (t[-1] - t[2]) / TT.DAY >= 28, len(t)


if __name__ == "__main__":
    finish()
