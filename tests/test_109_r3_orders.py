"""(0.109.1) One soldier, one order of his own: ai-berserk's drafted, ai-mood-guard's posts,
ai-past-beast's and ai-feat-muster's stays driven together, with the real order-maker.

    python tests/test_109_r3_orders.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import test_109_berserk as TB  # noqa: E402
import test_109_canfight as TC  # noqa: E402
import test_109_moodguard as TM  # noqa: E402

MAD, MIL, POT = TB.MAD, TB.MIL, TB.POT
lua_test = make_test(before=TB.need)

# the real ai-feat-muster beside them, and the few things of ai-military it reads
MUSTER = r"""
local W, src = ...
local env, M = W.env, W.M
env.df.item_type.QUIVER, env.df.item_type.AMMO = 2, 3
env.df.squad = {find = function(id) return W.squads[id] end}
env.df.squad_order_defend_burrowsst = {is_instance = function() return false end}
env.dfhack.units.getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end
env.dfhack.timeout = function() return 1 end
env.dfhack.timeout_active = function() return true end
M.weapon_def = function(it) return it.subtype end
M.weapon_is_ranged = function() return false end
M.berserk_at = function() return false end
M.order_sig = function(o) return o.pos and ('move:' .. o.pos.x .. ',' .. o.pos.y .. ',' .. o.pos.z) or 'kill' end
local Mu = setmetatable({}, {__index = env})
assert(load(src, 'ai-feat-muster', 't', Mu))()
W.mods['ai-feat-muster'], W.Mu = Mu, Mu
"""


def muster(w):
    w.lua.execute(MUSTER, w.W, (ROOT / "lua" / "ai-feat-muster.lua").read_text(encoding="utf-8"))
    return w


def own(w, uid, sid=192):
    """How many orders of his own stand on this soldier's place."""
    n = w.lua.eval("function(p) return #p.orders end")
    pos = w.W.squads[sid].positions
    return next(n(pos[i]) for i in range(10) if pos[i].occupant == uid)


def drafting():
    """An older squad of two bare-handed; the berserk is killed after two more were drafted into it."""
    w = TB.World(soldiers=None)
    w.squad(MIL, POT)
    w.mad()
    w.W.look(2)
    got = [i for i, u in w.W.units.items() if u.military.squad_id == 192 and i not in (MIL, POT)]
    assert len(got) == 2, got
    return w, got


def in_squad(w, ids):
    return [i for i in ids if w.W.units[i].military.squad_id == 192]


@lua_test("the save loaded again while two are drafted: they still go home")
def _():
    w, got = drafting()
    w.B.reset()
    w.W.units[MAD].dead = True
    w.W.look(2)
    assert in_squad(w, got) == [], list(w.W.log.values())
    w.B.reset()
    w.W.squads[193] = None
    w.W.units[got[0]].military.squad_id = 192          # (drafted by somebody else later: not ours to send home)
    w.W.look(2)
    assert in_squad(w, got) == [got[0]]


@lua_test("the drafted's squad is on another order: it stands, and they go home when it is over")
def _():
    for title in ("AI overseer", "the player's"):
        w, got = drafting()
        w.W.M.release = w.lua.execute(
            "local W = ... return function(id) local s = W.squads[W.units[id].military.squad_id]"
            " if #s.orders > 0 then return {ok = false, rejected = true} end"
            " W.units[id].military.squad_id = -1 return {ok = true} end", w.W)
        orders = w.W.squads[192].orders
        orders[len(orders) + 1] = w.lua.table_from({"title": title, "guard": True})
        w.W.units[MAD].dead = True
        w.W.look(3)
        assert len(orders) == 1 and orders[1].guard, (title, len(orders))
        assert in_squad(w, got) == got
        orders[1] = None
        w.W.look()
        assert in_squad(w, got) == [], title


@lua_test("nobody is drafted into a squad on the player's orders")
def _():
    w = TB.World(soldiers=None)
    w.squad(MIL, POT, id=191)
    w.W.squads[191].orders[1] = w.lua.table_from({"title": "the player's"})
    w.mad()
    w.W.look(2)
    assert all(u.military.squad_id != 191 for i, u in w.W.units.items() if i not in (MIL, POT))


@lua_test("a guard of a failing mood whose squad is sent out: his post off at once, the miner with a pick kept in by one order")
def _():
    w = muster(TM.world())
    TB.give(w, POT, "ITEM_WEAPON_PICK")
    TM.look(w, 2)
    assert set(TM.posted(w)) == {MIL, POT}
    w.W.units[16989].own, w.W.units[16989].danger = False, True
    at = w.lua.table_from({"x": 110, "y": 149, "z": 167})
    r = w.W.M.orders(192, w.lua.table_from([16989]), False, at)
    assert r.ok and r.stay == 1, dict(r)
    assert own(w, MIL) == 0 and own(w, POT) == 1 and TM.posted(w)[POT] == (110, 149, 167)
    TM.look(w, 2)
    assert own(w, POT) == 1 and list(TM.guard(w).posts.values()) == []


@lua_test("sent with empty hands: the stay of an earlier order holds them no more, and no order is given over and over")
def _():
    w = muster(TB.World(soldiers=None))
    w.lua.execute(TM.SETUP, w.W, (ROOT / "lua" / "ai-mood-guard.lua").read_text(encoding="utf-8"))
    w.squad(MIL, POT, 16785, 16783, 16788)
    w.W.places(192)
    for i in (MIL, POT):
        TB.give(w, i, "ITEM_WEAPON_AXE_BATTLE")
    w.mad()
    w.move(MAD, 112, 149, 169)
    w.W.look(2)
    assert own(w, 16785) == 1, "the unarmed kept back while two armed go"
    w.W.units[MIL].dead = w.W.units[POT].dead = True
    w.W.look(3)
    assert w.row().state == "hunted" and w.row().bare, dict(w.row())
    assert own(w, 16785) == 0
    sent = w.B.report().sent
    w.W.look(4)
    assert w.B.report().sent == sent


@lua_test("kept off a beast, then put in another squad: the order on his old place goes with him")
def _():
    g, look = TC.stage((124, 100))
    assert look() == 1
    rec = g.MARKS["7"]
    rec.sid = 191                      # his order was given in squad 191: another record, another place
    g.OLD = g.POS
    g.renew()
    look(300)
    assert g.old_n() == 0 and g.MARKS["7"].sid == 192


@lua_test("his squad is sent out: the order that kept him off the beast is off at once")
def _():
    g, look = TC.stage((124, 100))
    assert look() == 1
    assert g.ENV.let_go(192) == 1 and g.STAND() == 0 and g.MARKS["7"] is None
    assert g.ENV.let_go(192) == 0


@lua_test("ai-feat-safety's file taken away with the map still there: posts let go")
def _():
    src = (ROOT / "lua" / "ai-feat-safety.lua").read_text(encoding="utf-8")
    w = TM.world()
    TM.look(w, 2)
    w.W.env.dfhack.timeout_active = lambda *a: None
    F = w.lua.execute("local W, src = ... local E = setmetatable({}, {__index = W.env}) assert(load(src, 's', 't', E))() return E", w.W, src)
    assert len(TM.posted(w)) == 2
    F.FEATURE.on_unload("removed")
    assert TM.posted(w) == {}


if __name__ == "__main__":
    sys.exit(finish())
