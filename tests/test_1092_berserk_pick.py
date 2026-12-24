"""(0.109.1) The bench of 24 Dec 16:0x (three runs of `berserk`): five of six drafted with their picks had empty
hands within 100 ticks of the kill order, though the pick was on their place in the squad (probe-squads.json
of scn-20261224160203-fb81: assigned, in his hand); two were at the weapon store then. Now: DF is not
asked to look for a better weapon, the pick is put back on his place when it was taken off, and
whoever's hands are empty just now is waited for, 200 ticks at most.

    python tests/test_1092_berserk_pick.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from test_1074_review_army import AXE_BACK, lua, src  # noqa: E402

MAD, MIL = TB.MAD, TB.MIL
MINERS = (T.CAP, T.BROKER, T.KEEPER)
lua_test = make_test(before=TB.need)


class Drops(T.Game):
    """The pick laid down as the kill order comes; in his hands again `back` ticks after (None: never)."""

    def __init__(self, back=120, **kw):
        super().__init__(axe=False, squad=(MIL,), **kw)
        self.back, self.gone, self.asked, self.bare_at_him = back, {}, set(), 0
        TB.give(self, MIL, T.AXE)
        self.W.units[MIL].kept = True
        self.W.M.hold_weapon = lambda u, item: self.asked.add(u.id) or ("hand" if self.armed(u.id) else "down")
        self.W.M.keep_weapon = self.lua.eval("function(u) u.kept = true return true, u.id + 1, 'work' end")
        self.W.M.return_weapon = lambda *_a: True

    def tick(self):
        super().tick()
        for uid in MINERS:
            u = self.W.units[uid]
            if u.dead or u.military.squad_id == -1:
                continue
            o = self.order(uid)
            if uid not in self.gone and o and o[1] == 1:
                self.gone[uid] = self.t
                TB.give(self, uid)
            if self.back and uid in self.gone and self.t == self.gone[uid] + self.back:
                TB.give(self, uid, T.PICK)
            here, his = self.at(uid), self.at(MAD)
            if not self.armed(uid) and not self.W.units[MAD].dead and here[2] == his[2] and max(abs(here[0] - his[0]), abs(here[1] - his[1])) <= 1:
                self.bare_at_him += 1


@lua_test("the pick laid down at the order: he fetches it first and comes after; nobody meets the berserk with empty hands")
def _():
    for own_first in (True, False):
        g = Drops(own_first=own_first).play(3000)
        assert g.gone and g.killed_at and len(g.dead) <= 1, (own_first, g.killed_at, g.dead, g.log())
        assert g.bare_at_him == 0, (own_first, g.bare_at_him, g.log())
        assert set(g.gone) <= g.asked, "what became of the pick is looked at"
        assert any("his own is down" in r[1] for r in g.log("weapon")) and len(g.log("weapon")) <= 6 * len(MINERS), g.log("weapon")


@lua_test("he never gets it back: waited for 200 ticks and no more, he is killed all the same")
def _():
    g = Drops(back=None).play(4000)
    assert g.killed_at and g.killed_at < 2500, (g.killed_at, g.dead, g.log())


@lua_test("DF's look for a better weapon is not asked for when each drafted brought his own; one with none: it stands")
def _():
    for picks, want in ((MINERS, True), ((), False)):
        g = T.Game(axe=False, picks=picks, squad=(MIL,))
        got = []
        g.W.M.keep_weapon = g.lua.eval("function(u) if #u.inventory == 0 then return false end return true, u.id + 1, 'work' end")
        g.W.M.weapon_check = lambda sid, was=None: got.append((sid, was is not None)) or g.lua.table_from({"fort": False, "squad": False})
        g.play(12)
        assert g.log("drafted") and ((192, True) in got) is want and (192, False) in got, (picks, got)


HOLD = """
env.df.inv_item_role_type = {[1] = 'Weapon', [5] = 'Strapped', [0] = 'Hauled'}
local pick = {id = 40, flags = {}, subtype = {id = 'ITEM_WEAPON_PICK'}, getType = function() return 24 end, getSubtype = function() return 5 end}
items[40] = pick
units[2].military = {squad_id = 7, squad_position = 1}
units[2].uniform = {pickup_flags = {}}
local u = units[2]
u.inventory = zl({mode = 1, item = pick})
pick.holder = 2
eq.work_weapons = zl(40)
squads[7].ammo = {update = {weapon = false}}
eq.update.weapon = false
local was = env.weapon_check(7)
eq.update.weapon, squads[7].ammo.update.weapon = true, true          -- (addToSquad)
assert(env.weapon_check(7, was) and eq.update.weapon == false and squads[7].ammo.update.weapon == false)
assert(env.keep_weapon(u))
local p = squads[7].positions[1].equipment
local function his(id) return #p.uniform[6][0].assigned == 1 and p.uniform[6][0].assigned[0] == id and has(p.assigned_items, id) end
local now, again = env.hold_weapon(u, 40)
assert(now == 'hand' and not again and his(40))
-- DF gives him the store's mace instead, the pick laid down
p.uniform[6][0].assigned, p.assigned_items = zl(12), zl(12)
eq.items_assigned.WEAPON, eq.items_unassigned.WEAPON = zl(11, 12, 13), zl(5, 20, 40)
u.inventory, pick.holder = zl(), nil
now, again = env.hold_weapon(u, 40)
assert(now == 'down' and again == true and his(40) and u.uniform.pickup_flags.update == true, tostring(now))
assert(has(eq.items_unassigned.WEAPON, 12) and has(eq.items_assigned.WEAPON, 40) and not has(eq.items_unassigned.WEAPON, 40))
now, again = env.hold_weapon(u, 40)
assert(now == 'down' and not again, 'once')
assert(env.return_weapon(7, 40, 'work') and has(eq.work_weapons, 40) and #p.assigned_items == 0)
-- another weapon in his hands already: left with it; another holds the pick, or claims it: left; gone
u.inventory = zl({mode = 1, item = {id = 12, getType = function() return 24 end}})
assert(env.hold_weapon(u, 40) == 'swapped' and #p.assigned_items == 0)
u.inventory = zl()
pick.holder = 3
assert(env.hold_weapon(u, 40) == 'taken')
pick.holder = nil
squads[7].positions[0].equipment.uniform[6][0].assigned = zl(40)
assert(env.hold_weapon(u, 40) == 'taken' and #p.assigned_items == 0)
items[40] = nil
assert(env.hold_weapon(u, 40) == 'gone')
return 'ok'
"""


@lua_test("the real gear file: a pick DF took off his place is put on again, once; a better weapon in his hands is left him")
def _():
    code = AXE_BACK.split("-- all in hand:")[0] + HOLD
    assert lua(code, module_src("ai-military-gear.lua"), src("ai-feat-wood.lua")) == "ok"


if __name__ == "__main__":
    finish()
