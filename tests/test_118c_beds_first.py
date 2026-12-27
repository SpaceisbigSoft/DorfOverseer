"""(0.118c) The beds of dwarves without a room go before the chests and cabinets placed with them.

The eighth game's Merchant city (0.116, 26 Dec 2026): a bedrooms level furnished on day 84 with 24 pieces for seven dwarves
without a bed; nobody was free to build them. 0.117 gives one piece in three days a place before the orders, in the order
of their ids: three chests and a cabinet first, the first bed on day 110. Six beds stood on day 130, after the migrants of
day 122 and 123, so the year's bar (four beds for five dwarves by day 265) was not met until day 282.

    python tests/test_118c_beds_first.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner  # noqa: E402,F401
from features import f_finished as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG)
# as they were placed: their ids in the save, 21 to 44
KINDS = ["Box"] * 3 + ["Cabinet"] + ["Bed"] * 3 + ["Cabinet"] * 2 + ["Door"] * 3 + ["Bed"] + ["Cabinet"] * 3 + ["Bed"] * 2 \
    + ["Box"] * 3 + ["Door"] * 3
PIECES = {21 + i: k for i, k in enumerate(KINDS)}


def play(homes, days=45, level="bedrooms", built=True, errors=None):
    """Every piece's parts are there; only one that has a turn gets a builder, two days later. [(day, kind, id)] of the turns, and the asks."""
    m, gone, turns, asks = Memory(), {}, [], []
    m.ext.setdefault("finished", {})
    for day in range(days):
        now = 101_000_000 + day * TICKS_PER_DAY
        live = [i for i in PIECES if gone.get(i, 999) > day]
        s = {"built_watch": {"n": len(live), "done": 9, "list": [
                {"id": i, "kind": PIECES[i], "days": day, "e": 41, "x": i, "y": 217, "z": 170, "reach": True, "own": True} for i in live]},
             "finished": {"mode": True, "closed": 0, "levels": [], "pieces": {str(i): {"level": 3, "kind": level} for i in live}},
             "homes": homes, "_errors": errors or {}}
        ps = []
        F.finished_rule(s, NS(cfg=CFG, memory=m, now=now), ps, [])
        for a in (p.action for p in ps if p.action["type"] == "pieces_first"):
            on = a["ids"] if a.get("turn") else []
            F.record(a, {"ok": True, "ids": a["ids"], "on": on}, m, now)
            asks.append(a["ids"])
            for i in on:
                turns.append((day, PIECES[i], i))
                if built:
                    gone[i] = day + 2
    return turns, asks


@test("seven without a room: the six beds have the first six turns, all by day 28; then the chests")
def _():
    turns, asks = play({"rooms_wanted": 7})
    assert [k for _d, k, _i in turns[:7]] == ["Bed"] * 6 + ["Box"], turns
    assert turns[4][0] < 28 and turns[5][0] <= 28, turns              # (from 28 days on a piece is placed again and its clock starts anew)
    assert [PIECES[i] for i in asks[0][:6]] == ["Bed"] * 6, asks[0]      # (and the first free place of the weekly asking is a bed's)


@test("a bed nobody builds takes its turn with the other beds, and leaves the turns after its three tries")
def _():
    turns, _asks = play({"rooms_wanted": 7}, days=90, built=False)
    beds = [i for _d, k, i in turns if k == "Bed"]
    assert sorted(beds[:6]) == [25, 26, 27, 33, 37, 38] and max(beds.count(i) for i in beds) <= 3, turns
    assert any(k != "Bed" for _d, k, _i in turns), turns


@test("everybody has a room, homes not read, or a hospital's beds: the order is as before")
def _():
    old = play({"rooms_wanted": 0})
    assert [k for _d, k, _i in old[0][:5]] == ["Box", "Box", "Box", "Cabinet", "Bed"], old[0]
    assert play({}) == old and play({"error": "x", "rooms_wanted": 7}) == old and play({"rooms_wanted": 7}, errors={"homes": "x"}) == old
    assert play({"rooms_wanted": 7}, level="hospital") == old


if __name__ == "__main__":
    sys.exit(finish())
