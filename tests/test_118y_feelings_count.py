"""(0.118y, 4.2) The peoples' feelings: DF's own count of each visit read and told, sums of an older form counted anew, and a fresh run on
an old fort sends its envoy to the people that came longest.

    python tests/test_118y_feelings_count.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_peoples as P  # noqa: E402
import planner_trade_feel as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from test_110_world_trade import HOME, HUMANS, fort  # noqa: E402
from test_118p2_trade_feel import LUA  # noqa: E402

CFG = dict(PLANNER_CONFIG)
ELVES = 278


def bridge(save=None):
    """The part over a made-up history whose events answer getHappinessModifier as `count` says (nil: DFHack can't)."""
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = LUA.replace("goods_value_end = to,", "goods_value_end = to, destination = 77, getHappinessModifier = COUNT,")
    src = src.replace("function H.site(", "function H.saved(v) SAVE['ai-overseer/trade-record'] = v end\nfunction H.site(")
    src = "COUNT = function(e, civ, to) assert(civ == e.source and to == 77) if e.goods_value_end >= 2 * e.goods_value_initial then return 10 end return -5 end\n" + src
    env, h = lua.execute(src, (ROOT / "lua/ai-trade-feel.lua").read_text(encoding="utf-8"), None)
    return lua, env, h


@test("DF's own count of each caravan: summed, the last one's, and the visits in their order though the walk goes back")
def _():
    lua, env, h = bridge()
    env.STEP = 2
    for i, to in enumerate((100, 110, 250), 1):
        h.visit(i, 251 + i, 300, 100, to, -1)
    for _ in range(4):
        r = h.report()
    c = r.civs["300"]
    assert (c.n, c.desire, c.last.desire) == (3, 0, 10), dict(c)
    assert [c.visits[i].t for i in (1, 2, 3)] == ["252: 100 to 100 = -5", "253: 100 to 110 = -5", "254: 100 to 250 = 10"]


@test("a count DFHack can't give costs nothing else of the record")
def _():
    lua, env, h = bridge()
    lua.execute("COUNT = nil")
    h.visit(1, 252, 300, 100, 90, -1)
    c = h.report().civs["300"]
    assert (c.n, c.less, c.desire) == (1, 1, None) and c.visits[1].t == "252: 100 to 90 = ?"


@test("no more than eight visits kept, the newest; sums a save has from before are counted anew")
def _():
    lua, env, h = bridge()
    h.saved(lua.eval("{hi = 11, lo = 0, back = 11, done = true, site = 7, since = 249, civs = {['300'] = {n = 11}}}"))
    for i in range(1, 12):
        h.visit(i, 250 + i // 2, 300, 100, 100 + i, -1)
    c = h.report().civs["300"]
    assert c.n == 11 and len(list(c.visits)) == 8 and c.visits[8].t == "255: 100 to 111 = -5" and c.desire == -55, dict(c)


@test("the count is told in words")
def _():
    t = F.words({"n": 3, "desire": -10, "last": {"year": 257, "from": 10000, "to": 11500, "desire": -5}}, 249)
    assert t.endswith("the last (257) went home with 15% more than it brought; DF counts these visits as -10, the last as -5"), t


def old_fort(**civs):
    """A fresh run on an old fort: DF's record alone knows who came."""
    s, m = fort(), Memory()
    s["world"]["caravans"] = []
    y = s["date"]["year"]
    s["trade"]["feel"] = {"done": True, "since": 249, "civs": {k[1:]: {"n": n, "last": {"year": y - ago}} for k, (n, ago) in civs.items()}}
    rows = [{"id": 1, "dist": 5, "owner_civ": ELVES, "relation": "Peace", "type": "ForestRetreat"},
            {"id": 2, "dist": 21, "owner_civ": HUMANS, "relation": "Peace", "type": "Town"}]
    return P.errand(s, m, CFG, rows, lambda g: set(), False, {})


@test("a fresh run knows by DF's record who trades (never asked to open it), and asks first of the one that came longest")
def _():
    e = old_fort(**{f"c{ELVES}": (1, 0), f"c{HUMANS}": (6, 0)})
    assert (e["goal"], e["site"]["id"]) == ("improve_trade", 2), e
    e = old_fort(**{f"c{ELVES}": (6, 0), f"c{HUMANS}": (6, 4)})          # the humans' last caravan was years ago: open it again
    assert (e["goal"], e["site"]["id"]) == ("open_trade", 2), e


@test("a word heard goes before the guess by visits")
def _():
    s, m = fort(), Memory()
    s["trade"]["feel"] = {"civs": {str(HOME): {"n": 6}}}
    assert P._rank(m, HOME, s) == 0 and P._rank(m, HUMANS, s) == 2
    m.ext = {"tradewide": {"feel": {str(HOME): ["great", 258]}}}
    assert P._rank(m, HOME, s) == 4


if __name__ == "__main__":
    finish()
