"""(0.116, second round, lane forts) What the five new forts of 26 Dec showed.

The Garden fort "sent one of 9 dwarves away on day 95": it had ten, the messenger's own rule lets him go from ten on, and the
scene counted those on the map while he was off it. The Deep mine's wagon road lay marked from day 85 to day 247.

    python tests/test_116b_forts_found.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
import scenario_found as FO  # noqa: E402
import planner_industry as PI  # noqa: E402
from planner_core import Memory, Proposal, TICKS_PER_DAY  # noqa: E402

FIRST = ROOT / "tests/fixtures/f106/states/e-y250-spring.json.gz"


def report() -> dict:
    return json.loads(gzip.decompress(FIRST.read_bytes()))


def away(on_map: int) -> dict:
    s = report()
    s["dwarves"].update(total=on_map, away=0)       # (dwarves.away counts soldiers: 0 with the messenger out)
    s["missions"] = {**(s.get("missions") or {}), "controllers": [{"goal": "DIPLOMACY", "site": "Pantswordy", "departed": True}]}
    return s


def rows(s: dict) -> list:
    done = dict.fromkeys(("stairs", "shops", "beds", "depot", "goods"), True)
    fine = {**FO.read(report()), **done, "drink": 6.0, "food": 9.0, "away": []}
    sent = {**FO.read(s), **done, "drink": 6.0, "food": 9.0}
    pop = s["dwarves"]["total"]
    return [{"tick": d * FO.DAY, "pop": pop if d == 90 else 10, "f": {**(sent if d == 90 else fine), "stairs": d > 0}} for d in range(0, 341, 10)]


@test("the messenger of a fort of ten is no breach though nine are left on the map; one of nine still is")
def _():
    out, words = FO.verdict(rows(away(9)), True)
    assert out == "pass", words
    out, words = FO.verdict(rows(away(8)), True)
    assert out == "fail" and "one of 9 dwarves sent away on day 90" in words, words


def ask(s, m, day, **dd):
    s = copy.deepcopy(s)
    s["date"]["tick"] += day * TICKS_PER_DAY
    s["buildings"]["deep_depot"] = {"stage": "digging", "tiles_left": 93, "stalled": 0, **dd}
    notes: list = []
    return PI._deep_depot_choice(s, Proposal("depot", {"type": "place_surface", "kind": "depot"}, "no trade depot", 6), notes, m), notes


@test("the Deep mine's road: sooner than unhurried digging at once, level with the hurried after two weeks, before all after four; asked once each")
def _():
    s, m = report(), Memory()
    got = []
    pri = 4
    for day in range(0, 60):
        p, notes = ask(s, m, day, pri=pri)
        assert any("93 tile(s)" in n for n in notes), notes
        if p is not None:
            assert p.rule == "depot" and p.action["type"] == "deep_depot", p
            pri = p.action["pri"]
            got.append((day, pri))
    assert got == [(0, 3), (14, 2), (28, 1)], got


@test("no level asked of an older game script or without a memory; a lost mark goes first; a new road begins its days anew")
def _():
    s, m = report(), Memory()
    assert ask(s, m, 40)[0] is None and ask(s, None, 40, pri=4)[0] is None
    assert ask(s, m, 0, pri=4)[0].action["pri"] == 3
    assert ask(s, m, 40, pri=3, stalled=2)[0].action == {"type": "deep_depot"}
    assert ask(s, m, 40, pri=3)[0].action["pri"] == 1
    assert ask(s, m, 41, stage=None)[0].action == {"type": "deep_depot"}
    assert ask(s, m, 42, pri=4)[0].action["pri"] == 3


@test("the game's side: the road's marks raised and its free jobs made anew, never twice at one level; a lost mark comes back at the road's level")
def _():
    try:
        import test_deep_depot_wagons as T
    except SystemExit:
        return
    T.reset()
    T.LUA.execute("""LEVELS = {}
      local old = reqscript
      reqscript = function(n)
        if n == 'ai-dig-stale' then return {GAME = {set_level = function(x, y, z, n) LEVELS[x .. ',' .. y .. ',' .. z] = n end}} end
        return old(n)
      end""")
    T.B.renew_dig_at = T.LUA.eval("function(at, n) RENEWED = {at = at, n = n}; return 3 end")
    r = T.B.place_deep_depot(False)
    assert r.ok and T.B.deep_depot_status().pri == 4, dict(r)
    pri = T.LUA.eval("function(n) return {pri = n} end")
    assert T.B.place_deep_depot(True, pri(3)).dry_run and len(T.G.LEVELS) == 0
    got = T.B.place_deep_depot(False, pri(3))
    marks = {f"{x},{y},{z}": k for x, y, z, k in T.plan_tiles() if k != "ramp"}
    assert got.ok and got.renewed == 3 and got.tiles == len(marks), dict(got)
    assert dict(T.G.LEVELS) == dict.fromkeys(marks, 3) and dict(T.G.RENEWED["at"]) == marks and "h" in marks.values()
    assert T.B.deep_depot_status().pri == 3 and T.B.place_deep_depot(False, pri(3)).rejected
    x, y, z = next((x, y, z) for x, y, z, k in T.plan_tiles() if k == "d")
    T.W.set(x, y, z, T.LUA.table_from({"designated": False}))
    assert T.B.place_deep_depot(False).redig == 1 and T.W.get(x, y, z).dig_text == "d3"


@test("two tiles \"do now\": the answer says how many were marked before and how many wait their turn")
def _():
    import re
    src = (ROOT / "lua/ai-dig-stale.lua").read_text(encoding="utf-8")
    want = (ROOT / "lua/ai-feat-donow.lua").read_text(encoding="utf-8")
    assert re.search(r"out\.first, out\.already, out\.waiting = w\.first, w\.already, w\.waiting", src)
    assert "local out, fresh, extra, named = {first = 0, waiting = 0, already = 0}" in want


if __name__ == "__main__":
    sys.exit(finish())
