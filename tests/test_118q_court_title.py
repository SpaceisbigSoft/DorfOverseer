"""(0.118 court, 4.1 and 6.5) From the title to the suite: the barony's holder picked where the name stands in a long list,
and a titled noble whose tomb can never be worthy given a suite.

Fort B: twice in the night of 26 Dec the holder chosen stood off the screen among 77 and 91 names; written past the screen,
"Elevate" did nothing, the second try picked nobody, and the diplomat left unhappy. By day the name was on it, was clicked, and
the barony given. The baroness's tomb (one tile, under its coffin: every tomb of a tombs level) stood at 14 of the 500 asked
for 200 days, a statue refused four times, beside three worthy rooms.

    python tests/test_118q_court_title.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from features import f_court as F  # noqa: E402
from test_110_world_mandates import meeting  # noqa: E402
from test_118_halls_court import ask, fort  # noqa: E402
from test_110_world_court import mem  # noqa: E402


def choosing(drawn, takes=True):
    """The choosing screen: `drawn(scroll)` gives the names on it; a name clicked is DF's pick, a written one isn't."""
    W, env, G, B = meeting()
    T = W.LUA.table_from
    d = getattr(env.df, "global").game.main_interface.diplomacy
    d.selecting_land_holder_position, d.scroll_position_land_holder_hf = True, 0
    seen = {"clicked": None, "asked": None}
    spot = lambda: T([T([10, 10])])  # noqa: E731

    def find(w):
        seen["asked"] = w
        if w == "Elevate" or w.startswith("Urist") and int(w[5:]) in drawn(d.scroll_position_land_holder_hf):
            return spot()
        return T([])

    def click():
        w = seen["asked"]
        if w.startswith("Urist"):
            seen["clicked"] = int(w[5:])
            d.land_holder_assigned_hfid[0] = seen["clicked"]
        elif w == "Elevate" and seen["clicked"] and d.land_holder_assigned_hfid[0] == seen["clicked"] and takes:
            d.selecting_land_holder_position = False
    G.words = W.LUA.eval("function(f) return setmetatable({}, {__index = function(_, w) return f(w) end}) end")(find)
    G.on_click = click
    return env, d, seen, lambda: env.answer_meeting(T({"barony": True}))


@test("the holder's name below the list's window: the list scrolled to it first, then clicked and confirmed")
def _():
    env, d, seen, go = choosing(lambda top: {901 + top} if top else {901})
    r = go()
    assert r.ok and r.step == "scrolled" and d.scroll_position_land_holder_hf == 2, dict(r)
    assert d.land_holder_assigned_hfid[0] == -1 and d.selecting_land_holder_position, "nothing written, nothing pressed"
    r = go()
    assert r.ok and r.unit_id == 3 and r.via == "name" and r.pressed == "Elevate" and seen["clicked"] == 903, dict(r)


@test("a list that does not scroll: the best of the names one can see, never the one written past the screen")
def _():
    env, d, seen, go = choosing(lambda top: {901, 902})
    assert go().step == "scrolled"
    r = go()
    assert r.ok and r.unit_id == 2 and r.via == "seen" and not d.selecting_land_holder_position, dict(r)


@test("no name to be seen: written as before, and the second try picks anew instead of nobody")
def _():
    env, d, seen, go = choosing(lambda top: set())
    assert go().step == "scrolled"
    r = go()
    assert not r.ok and r.via == "written" and "stayed open" in r.error, dict(r)
    r = go()
    assert r.unit_id == 3, dict(r)


def baroness(day, tomb=14, need=500, **kw):
    s = fort(day, open_=1)
    n = s["noble_demands"]["nobles"][0]
    n.update(name="Oddom", title="baron", positions=["BARON"])
    for r, v in zip(n["rooms"], (653, 740, 726, tomb)):
        r.update(need=need, value=v, statues=0 if r["kind"] == "tomb" else 2, ai_built=True, **{"smooth_left": 0, "engrave_left": 0,
            **(kw if r["kind"] == "tomb" else {})})
    return s


def full(m, n):
    m.place_full = {"13": {"n": n, "until": 0, "at": 0, "what": "statue"}}
    return m


@test("a baroness's one-tile tomb: twice no floor for a statue, and she is given a suite; three worthy rooms don't say otherwise")
def _():
    p = ask(baroness(60), full(mem(), 2)).get("court_suite_dig")
    assert p and p.action["royal"] is True and "tomb" in p.reason and "500" in p.reason, p
    assert "court_suite_dig" not in ask(baroness(60), mem()), "not tried yet"
    assert "court_suite_dig" not in ask(baroness(60), full(mem(), 1)), "refused once: something may have lain there"
    assert "court_suite_dig" not in ask(baroness(60, tomb=300), full(mem(), 2)), "near enough"
    assert "court_suite_dig" not in ask(baroness(60, smooth_left=4), full(mem(), 2)), "still to be smoothed"
    assert "court_suite_dig" not in ask(baroness(60), full(mem(), 2), court_suite_stuck_on=False)
    m = full(mem(), 2)
    ask(baroness(60), m)
    F.record(p.action, {"ok": True, "project_id": 9}, m, F.abs_tick(baroness(60)))
    assert "court_suite_dig" not in ask(baroness(61), m), "one a noble"


@test("a queen with one fine old room and a tomb of one tile: a suite too")
def _():
    s = baroness(60, need=10000)
    s["noble_demands"]["nobles"][0]["rooms"][0]["value"] = 5200
    assert "court_suite_dig" not in ask(s, mem())
    assert "court_suite_dig" in ask(s, full(mem(), 2))


if __name__ == "__main__":
    finish()
