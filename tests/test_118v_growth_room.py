"""(0.118v growth) What kept the two-year bench forts of 27 Dec small, and what the outside readers found beside it.

    python tests/test_118v_growth_room.py

The Deep mine (scn-20261227163719-99de) had no migrant wave from autumn 250 to autumn 251, came to 25 dwarves, and then shut its own cap at 25
for 5 unhappy ones, with 10 beds free, 18 drinks and 10 meals a dwarf. Its 28 beds "for 25 dwarves" had left 7 without a room.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import learning  # noqa: E402
import planner_growth as G  # noqa: E402
import planner_season_place as P  # noqa: E402
import planner_table as T  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
import test_112_table_barrels as TB  # noqa: E402
import test_learning as TL  # noqa: E402
import test_paper as TP  # noqa: E402
import test_r2_h9 as H  # noqa: E402


def mine(day, unhappy=5, pop=25, drink=18, **kw):
    return H.f_fort(day * H.DAY, drink, pop=pop, unhappy=unhappy, **kw)


@test("cap: 5 unhappy of 25 with a bed for everyone shut nobody out; 10 do, 5 without beds do, and drink short always does")
def _():
    def caps(**kw):
        return H.run_cap([mine(d, **kw) for d in range(5)], Memory())
    assert caps() == [], caps()
    assert caps(unhappy=10) == [25]
    assert caps(beds=20) == [25]
    assert caps(drink=1) == [25]
    assert caps(pop=60, unhappy=12, beds=70) == [60]              # a grown fort as before


@test("cap: a hold that stands is let go as before, not at once")
def _():
    m = Memory()
    assert H.run_cap([mine(d, unhappy=10) for d in range(3)] + [mine(3 + d) for d in range(20)], m) == [25]


HOMELESS = {"rooms_wanted": 7, "rooms_reachable": 0, "free_bedrooms": 0, "adults_roomless": 7}


@test("rooms: with 28 beds for 25 dwarves and 7 without a room, bedrooms are no level ahead of need; nobody roomless: they are")
def _():
    s = mine(0, beds=28)
    level = {"type": "start_project", "kind": "bedrooms"}
    assert P.ahead_only(level, s)                                  # (an older bridge: by the beds, as before)
    s["homes"] = dict(HOMELESS)
    assert not P.ahead_only(level, s)
    s["homes"] = {**HOMELESS, "rooms_reachable": 7, "free_bedrooms": 9}
    assert P.ahead_only(level, s)                                  # free rooms for them all
    s["homes"] = {**HOMELESS, "free_waiting": 7}
    assert P.ahead_only(level, s)                                  # their beds are on the way


@test("rooms: the last building slot isn't the fort's own while dwarves have no room")
def _():
    s = mine(0, beds=28)
    s["buildings"].update(zones={"DiningHall": 1}, workshops={w: 1 for w in G.BASIC_WORKSHOPS})
    s["projects"] = {"max_open": 2, "open": [{"id": 1, "kind": "storage"}]}
    ask = lambda: G.character_slot_reserved(s, {}, CFG, Memory(), s["projects"]["open"])      # noqa: E731
    assert ask()
    s["homes"] = dict(HOMELESS)
    assert ask() is None


@test("barrels: drink short and too few barrels for the double: the plain number is kept for the stills, not none")
def _():
    s = TB.claimed()
    s["stocks"].update(drink=300, barrels=40)
    assert T.keep_wanted(s, CFG) == 9
    s["stocks"]["barrels"] = 80
    assert T.keep_wanted(s, CFG) == 18
    s["stocks"]["barrels"] = 20
    assert T.keep_wanted(s, CFG) == 0


@test("learning: one slider move after two of the same step is one sign, not a lesson for good; a squad's rest on Ready is no training")
def _():
    m, s = Memory(), TL.fort(piety=60)
    learning.observe(s, m)
    learning.note_actions([TL.ok(TL.TEMPLE), TL.ok(TL.TEMPLE)], s, m)
    learning.observe(TL.at(TL.fort(piety=30), 1), m)
    assert learning.weight(m, "level:temple") == 1, learning.weight(m, "level:temple")
    assert learning.observe(TL.at(TL.fort(piety=0), 2), m) == []   # both are used up
    act = {"type": "squad_routine", "squad_id": 1}
    assert learning.subject_of({**act, "routine": "Ready"}) is None
    assert learning.subject_of({**act, "routine": "Constant training"}) == "squad:train"


@test("ai-paper (lua): an open quire order keeps the paper report fresh")
def _():
    need_lua()
    lua, env, g = TP.game()
    lua.execute("""
        local env, G = ...
        G.orders = {{reaction_name = 'BREW_DRINK', item_subtype = -1, job_type = 1}}
        env.df.global.world.manager_orders = {all = G.orders}
        env.df.job_type = {[1] = 'CustomReaction', CustomReaction = 1}
    """, env, g)
    assert env.orders_open() is False
    lua.execute("local env, G = ...; G.orders[2] = {reaction_name = 'MAKE_QUIRE', item_subtype = -1, job_type = 1}", env, g)
    assert env.orders_open() is True


if __name__ == "__main__":
    finish()
