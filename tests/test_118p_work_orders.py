"""(0.118) The order to gather refuse from outside goes off when nothing can be brought in; a magma shop's orders are let go
once a day, for a shop that is gone too, and stay while nothing is known; goods counts.

    python tests/test_118p_work_orders.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
sys.argv = sys.argv[:1]
import test_118_goods_jobs as GJ  # noqa: E402
import test_118e_wjob_magma_orders as MO  # noqa: E402
import test_r99_bodies_dump as TD  # noqa: E402
from planner_core import abs_tick  # noqa: E402
from planner import Memory  # noqa: E402


def off(marked, zones=(), own=None, ai=True):
    d = dict(TD.B_DISPOSAL, dump_zones=list(zones), marked_dump_outside=marked)
    if marked is None:
        del d["marked_dump_outside"]
    s = TD.st(disposal=d)
    s["dead"]["standing"]["gather_refuse_outside"] = 1
    if own is not None:
        s["bodies"] = {"own": {"outside": own, "outside_tomb": own}}
    m = Memory()
    if ai:
        m.last_fired["disposal_outside"] = abs_tick(s) - 100
    return "disposal_outside_off" in TD.disposal(s, m)[0]


@test("brain: the last of our dead is in and what is marked has no dump zone (or was not counted): the order goes off")
def _():
    zone = TD.B_DISPOSAL["dump_zones"]
    assert off(1, own=0) and off(1) and off(None, own=0)
    assert not off(1, own=1) and not off(None, own=1) and not off(1, zone, own=0)
    assert not off(None), "nothing was counted at all: as it was"
    assert not off(1, own=0, ai=False), "the player's own stays"


def shops():
    w = MO.world()
    w.add(77, 10)
    o = w.order(77)
    o.id = 5
    w.env.GAME.mine = lambda: w.mine
    w.mine = w.env.table.pack()
    w.mine["5"] = True
    w.now = 1000
    w.env.GAME.tick = lambda: w.now
    return w, o


@test("lua: where the citizens walk can't be read: a shop's orders stay its own, and it gets no new one")
def _():
    w, o = shops()
    w.groups = None
    assert w.env.loosen(w.mine) == 0 and o.workshop_id == 77
    r = w.env.give(w.order(), "MagmaForge", False)
    assert r.shop is None and "not known" in r.why
    w.groups = w.env.table.pack()
    assert w.env.loosen(w.mine) == 1 and o.workshop_id == -1


@test("lua: the order of a shop that is gone is let go; that of another shop still standing, or not the AI's, is not")
def _():
    w, o = shops()
    w.shops = w.env.table.pack()
    assert w.env.loosen(w.mine) == 0 and o.workshop_id == 77
    w.b[77] = None
    theirs = w.order(77)
    theirs.id = 6
    assert w.env.loosen(w.mine) == 1 and o.workshop_id == -1 and theirs.workshop_id == 77


@test("lua: looked at once a day with no new order, from the farms' look that never ends; an older save's clock is no bar")
def _():
    w, o = shops()
    assert w.env.daily() == 0
    w.depth[9] = 2
    w.now = 2100
    assert w.env.daily() == 0 and o.workshop_id == 77
    w.now = 2200
    assert w.env.daily() == 1 and o.workshop_id == -1
    o.workshop_id, w.now = 77, 50
    assert w.env.daily() == 1
    src = (ROOT / "lua/ai-feat-farms.lua").read_text(encoding="utf-8")
    body = src[src.index("local function look(gen)"):src.index("function start()")]
    assert "if not halted() then" in body and "reqscript('ai-magma-orders').daily()" in body


@test("lua: goods in a shop with no pile open to them are counted apart, not as fitting")
def _():
    for piles in ("", "W.pile(7, {}); W.piles[1].stockpile_flag.use_links_only = true"):
        lua = GJ.world()
        lua.execute(piles + " W.item('AMULET', 30, {shop = true})")
        s = lua.eval("W.P.report().shops")
        assert (s.n, s.fit, s.unfit, s.no_pile) == (1, None, None, 1), dict(s)


@test("lua: a piece of armour on its way into a bin is no clothing")
def _():
    lua = GJ.world()
    lua.execute("""
        B = W.item('BIN', 1); W.pile(7, {B})
        local mail = W.item('PANTS', 60); mail.subtype.armorlevel = 2
        W.job(B, mail); W.job(B, W.item('PANTS', 60))
    """)
    assert dict(lua.eval("W.P.report().filling.kinds")) == {"other": 1, "clothes": 1}


if __name__ == "__main__":
    finish()
