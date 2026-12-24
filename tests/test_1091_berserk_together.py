"""(0.109.1) The soldiers go at a berserk dwarf together. The bench's run of 24 Dec 01:40
(scn-20261224014039-3780): the bookkeeper, a miner with his pick, berserk in a room with one door;
two soldiers with empty hands, their weapons on the floor far off; an axe and a pick drafted, who
laid them down for the squad's gear; whoever had a weapon first went alone. Two died, 600 ticks
apart. Here a fake fight plays that on: walking, arming and blows by the tick.

    python tests/test_1091_berserk_together.py
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import test_109_berserk as TB  # noqa: E402
import test_109_moodguard as TM  # noqa: E402
import test_109_r3_orders as TR  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from test_1074_review_army import AXE_BACK, lua, src  # noqa: E402
from features import f_safety as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402

MAD, MIL, POT = TB.MAD, TB.MIL, TB.POT
DOC, CAP, BROKER, KEEPER = 16784, 16787, 16785, 16965
PICK, AXE = "ITEM_WEAPON_PICK", "ITEM_WEAPON_AXE_BATTLE"
LuaRuntime = TB.LuaRuntime
lua_test = make_test(before=TB.need)

GAME = r"""
local W = ...
local env, M = W.env, W.M
env.df.squad_order_movest.new = function() return {title = 'AI overseer', pos = {}, delete = function() end} end
env.df.tiletype_shape = setmetatable({f = 'FLOOR', s = 'STAIR'}, {__index = env.df.tiletype_shape})
env.dfhack.units.getNominalSkill = function(u, s) return s == 'AXE' and u.axe or s == 'MINING' and u.mining or 0 end
env.dfhack.maps.getTileFlags = function() return {outside = false} end
for k, v in pairs(W.mods['ai-util']) do M.MILITARY_PART_LOCALS.U[k] = v end
M.SHELTER_THIRST, M.SHELTER_HUNGER = 25000, 50000
local slow, memo, was = env.dfhack.maps.getWalkableGroup, {}, nil      -- (the floor never changes, the doors do)
env.dfhack.maps.getWalkableGroup = function(p)
  local now = ''
  for id, d in pairs(W.doors) do now = now .. id .. tostring(d.door_flags.forbidden) end
  if now ~= was then memo, was = {}, now end
  local key = W.k(p.x, p.y, p.z)
  if memo[key] == nil then memo[key] = slow(p) end
  return memo[key]
end
M.members_state = function() return {parched = 0} end
M.keep_weapon = function(u) if W.keeps then u.kept = true end return true end
"""


class Game(TB.World):
    """The world played by the tick: STEP ticks a tile, a blow every BLOW ticks in reach."""
    STEP, BLOW, HP = 10, 10, 30.0

    def __init__(self, own_first=True, keeps=True, skill=5, picks=(CAP, BROKER, KEEPER), axe=True, squad=(MIL, POT), room=True):
        super().__init__(soldiers=None, room=room)
        W = self.W
        for uid in (DOC, CAP, BROKER, KEEPER):
            TB.give(self, uid, AXE if uid == DOC and axe else PICK if uid in picks else None)
        TB.give(self, MAD, PICK)
        W.units[MAD].mining = skill
        for uid, x in ((MIL, 100), (POT, 98), (DOC, 96), (CAP, 80), (BROKER, 70), (KEEPER, 66), (16783, 62), (16788, 62), (16964, 61), (16989, 61)):
            self.move(uid, x, 149, 167)
        if squad:
            self.squad(*squad)
        self.lua.execute(TM.SETUP, W, (ROOT / "lua" / "ai-mood-guard.lua").read_text(encoding="utf-8"))
        TR.muster(self)
        self.lua.execute(GAME, W)
        W.keeps = keeps
        for sid in (192,) if squad else ():
            W.places(sid)
        self.own_first, self.hp, self.dead, self.killed_at, self.t = own_first, {}, [], None, 0
        self.fetch = {}
        self.floor = {tuple(map(int, k.split(","))) for k in W.floor.keys()}
        self.stairs = {tuple(map(int, k.split(","))) for k in W.stairs.keys()}
        self.met = []

    def at(self, uid):
        p = self.W.units[uid].pos
        return (p.x, p.y, p.z)

    def armed(self, uid):
        return len(self.W.units[uid].inventory) > 0

    def way(self, a, goal, reach=0):
        """The next step from a to within `reach` of goal, or None."""
        shut = {(d.x, d.y, d.z) for d in self.W.doors.values() if d.door_flags.forbidden}
        back, q = {a: None}, deque([a])
        while q:
            c = q.popleft()
            if c[2] == goal[2] and max(abs(c[0] - goal[0]), abs(c[1] - goal[1])) <= reach:
                while back[c] not in (None, a):
                    c = back[c]
                return c
            steps = [(c[0] + x, c[1] + y, c[2]) for x in (-1, 0, 1) for y in (-1, 0, 1)]
            if c in self.stairs:
                steps += [(c[0], c[1], c[2] - 1), (c[0], c[1], c[2] + 1)]
            for n in steps:
                if n in self.floor and n not in back and n not in shut:
                    back[n] = c
                    q.append(n)
        return None

    def order(self, uid):
        """(where to, how near) by the soldier's own order or his squad's, as own_first has it."""
        u, sid = self.W.units[uid], self.W.units[uid].military.squad_id
        if sid == -1 or self.W.squads[sid] is None:
            return None
        pos = self.W.squads[sid].positions[u.military.squad_position]
        n = self.lua.eval("function(p) return p.orders and #p.orders or 0 end")(pos)
        own = pos.orders[n - 1] if n else None
        rows = squad_orders(self, sid)
        for o in ([own] + rows if self.own_first else rows + [own]):
            if o is None:
                continue
            if o.units:
                return self.at(MAD), 1
            return (o.pos.x, o.pos.y, o.pos.z), 2
        return None

    def tick(self):
        W = self.W
        self.t += 1
        W.t = W.t + 1
        if self.t % 25 == 0 or self.t < 30 and self.t % 3 == 0:
            W.B.look(False)
        live = [i for i in W.units.keys() if not W.units[i].dead and i != MAD]
        for uid in live:                               # drafted: the tool laid down, the squad's weapon fetched later
            u = W.units[uid]
            if u.military.squad_id != -1 and not u.kept and uid not in self.fetch:
                self.fetch[uid] = self.t + {MIL: 300, POT: 1500, DOC: 1000, CAP: 1500, BROKER: 260, KEEPER: 1500}.get(uid, 2000)
                TB.give(self, uid)
            if self.fetch.get(uid) == self.t:
                TB.give(self, uid, AXE)
        if W.units[MAD].dead:
            return
        here = self.at(MAD)
        reach = [i for i in live if self.at(i)[2] == here[2] and max(abs(self.at(i)[0] - here[0]), abs(self.at(i)[1] - here[1])) <= 1
                 and (self.at(i) == here or self.way(self.at(i), here, 0))]
        if self.t % self.STEP == 0:
            for uid in live:
                to = uid not in reach and self.order(uid)
                step = to and self.way(self.at(uid), *to)
                if step and step != self.at(uid):
                    self.move(uid, *step)
        if self.t % self.BLOW == 0 and reach:
            self.met.append(len(reach))
            power = lambda i: float(TB_power(self, i))  # noqa: E731
            hit = min(reach, key=lambda i: (self.hp.get(i, self.HP), i))
            self.hp[hit] = self.hp.get(hit, self.HP) - 2 * power(MAD)
            self.hp[MAD] = self.hp.get(MAD, self.HP) - sum(2 * power(i) for i in reach)
            if self.hp[hit] <= 0:
                W.units[hit].dead = True
                self.dead.append((self.t, hit))
                sid = W.units[hit].military.squad_id
                if sid != -1:
                    W.squads[sid].positions[W.units[hit].military.squad_position].occupant = -1
            if self.hp[MAD] <= 0:
                W.units[MAD].dead = True
                self.killed_at = self.t

    def play(self, ticks):
        self.mad()
        while self.t < ticks and self.killed_at is None:
            self.tick()
        return self

    def log(self, what=None):
        rows = [(x.what, x.text) for x in self.B.report().log.values()]
        return [r for r in rows if what in (None, r[0])]


def squad_orders(g, sid=192):
    o = g.W.squads[sid].orders
    return [o[i] for i in range(1, len(o) + 1)]


def TB_power(g, uid):
    """The fake's own strength of a blow, not the code's."""
    u = g.W.units[uid]
    s = max(u.axe or 0, u.mining or 0)
    return (1 + s / 3) * (1 if g.armed(uid) else 0.4)


@lua_test("the run of 01:40 played on: whichever order wins, and whether or not the drafted keep their tools: he is killed, one dead at most, never met by one alone")
def _():
    for own_first in (True, False):
        for keeps in (True, False):
            g = Game(own_first, keeps).play(4000)
            say = (own_first, keeps, g.dead, g.killed_at, g.log())
            assert g.killed_at and len(g.dead) <= 1, say
            assert all(n >= 2 for n in g.met[3:]), (g.met, say)      # (blows, 10 ticks apart: the others are right behind the first)
            if keeps:
                assert g.killed_at < 1200, say


@lua_test("drafted: every one with a weapon until they are enough, not two; the office holder after his equal")
def _():
    g = Game()
    g.play(12)
    got = {u for u in g.W.units.keys() if g.W.units[u].military.squad_id == 192} - {MIL, POT}
    assert got == {DOC, CAP, BROKER, KEEPER} or len(got) >= 3, got
    g = Game(squad=(), room=False, skill=0)
    g.lua.execute("local W = ... W.env.dfhack.units.getNoblePositions = function(u) return u.id == 16787 and {1} or {} end", g.W)
    TB.give(g, MAD)
    TB.give(g, DOC)
    g.play(12)
    got = {u for u in g.W.units.keys() if g.W.units[u].military.squad_id == 192}
    assert got == {BROKER, KEEPER}, got


@lua_test("gathering: at one spot out of his reach, the door shut on him until they go; he comes near: another spot")
def _():
    g = Game(keeps=False)
    g.play(200)
    r, S = g.row(), g.B.state()
    assert r.state == "gathering" and r.shut is True and list(r.squads.values()) == [192] and g.W.doors[59].door_flags.forbidden is True, dict(r)
    p = S.spot
    assert max(abs(p.x - 116), abs(p.y - 145)) + 3 * abs(p.z - 169) >= 12
    assert len([1 for _ in g.log("gather")]) == 1 and p.x > 96, "a short walk from him, on their side, not where they stood"
    assert not any(o.units for o in squad_orders(g)), "no kill order yet"
    g.W.doors[59].door_flags.forbidden = False
    g.move(MAD, p.x, p.y, p.z)
    g.W.look()
    q = S.spot
    assert q and (q.x, q.y, q.z) != (p.x, p.y, p.z), g.log("gather")


@lua_test("he shut in, the brain calls the squad to another enemy: not taken back each look; no order of ours: asked again")
def _():
    g = Game(keeps=False)
    g.play(100)
    q = g.W.squads[192]
    other = g.lua.table_from({"title": "AI overseer"})
    q.orders[1] = other
    g.W.look(4)
    assert len(squad_orders(g)) == 1 and squad_orders(g)[0].title == "AI overseer" and not squad_orders(g)[0].pos, "left at it"
    assert g.row().shut is True and g.row().state == "shut", dict(g.row())


@lua_test("the weapons lost on the way: called back before they reach him; at him: not")
def _():
    g = Game()
    g.play(9)
    for _ in range(80):
        if g.row() and g.row().state == "hunted":
            break
        g.play(g.t + 25)
    assert g.row().state == "hunted", g.log()
    for uid in (MIL, POT, DOC, CAP, BROKER, KEEPER):
        TB.give(g, uid)
        g.move(uid, 70, 149, 167)
        g.W.units[uid].kept = True
    g.W.look()
    assert g.log("back") and g.row().state == "gathering", g.log()
    assert not any(o.units for o in squad_orders(g))


@lua_test("bare hands only, no weapon in the fort: no two die; loose at somebody or shut in, never sent by ones")
def _():
    for room in (True, False):
        g = Game(picks=(), axe=False, room=room, skill=0)
        g.fetch = {u: -1 for u in g.W.units.keys()}
        g.play(6000)
        assert len(g.dead) <= 1, (room, g.dead, g.log())
        assert g.killed_at or g.row().shut, (room, dict(g.row()), g.log())


@lua_test("over: the gathering order off, the drafted home; so after a save loaded again; halted the same; a player's order never touched")
def _():
    for how in ("dead", "loaded", "halted"):
        g = Game(keeps=False)
        g.play(200)
        n = lambda: len([o for o in squad_orders(g)])  # noqa: E731
        assert n() == 1, g.log()
        if how == "loaded":
            g.B.reset()
        if how != "halted":
            g.W.units[MAD].dead = True
        g.W.look(1, how == "halted")
        assert n() == 0 and [u for u in (DOC, CAP, BROKER, KEEPER) if g.W.units[u].military.squad_id != -1] == [], how


@lua_test("the switch: off, each squad is sent at once as before")
def _():
    g = Game()
    g.B.set_together(False)
    g.play(12)
    assert g.log("sent") and g.B.report().together is False and not g.log("gather")


@lua_test("strength: a master miner is not met by two novices; a wounded one's power is the project's own number")
def _():
    g = Game()
    t = g.lua.table_from
    men = lambda n, w="weapon", p=1.0: t([t({"w": w, "p": p}) for _ in range(n)])  # noqa: E731
    yes = lambda *a: g.B.enough(*a)[0]  # noqa: E731
    assert not yes(men(2), 2.7, True, True) and yes(men(3), 2.7, True, False) and yes(men(2), 1.0, True, False)
    assert not yes(men(1), 0.4, False, False) and yes(men(1), 0.4, False, True) and not yes(men(1), 2.7, True, True)
    assert not yes(men(4, None, 0.4), 1.0, True, True) and yes(men(5, None, 0.4), 1.0, True, False)
    g.W.M.fighter_power = g.lua.eval("function(u, w) return w and 7.5 or 0.1 end")
    assert g.B.power(g.W.units[MAD]) == 7.5 and g.B.power(g.W.units[16989]) == 0.1


def _hold(s, cfg):
    out = []
    F.hold_rule(s, NS(cfg=dict(PLANNER_CONFIG, **cfg), memory=NS(ext={})), out, [])
    return out


@test("brain: a squad gathering is left to it; an enemy's kill order goes through without him; said; the switch told")
def _():
    row = {"state": "gathering", "squads": [192], "going": 2, "why": "2 armed, strength 2.0 against his 2.7"}
    P = lambda a: Proposal("x", a, "x", 0)  # noqa: E731
    props = [P({"type": "shelter_squads", "squads": [192]}), P({"type": "squad_orders", "squad_id": 192, "kill": [900]}),
             P({"type": "squad_orders", "squad_id": 192, "clear": True})]
    props, notes = TB.rules(TB.fort(row), props)
    assert [p.action for p in props if p.action["type"] in ("shelter_squads", "squad_orders")] == [{"type": "squad_orders", "squad_id": 192, "kill": [900]}]
    assert any("gather" in n and "2.7" in n for n in notes), notes
    shut = TB.fort(dict(row, shut=True))
    ask = lambda: [p.action["type"] for p in TB.rules(shut, [P({"type": "guard_gate", "squad_id": 192})])[0]]  # noqa: E731
    assert "guard_gate" not in ask()
    shut["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    assert "guard_gate" not in ask()
    shut["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 2}
    assert "guard_gate" in ask(), "he is shut in, goblins are not"
    s = TB.fort(row)
    s["insane_spared"]["berserk"]["together"] = True
    ask = lambda cfg: [p.action for p in _hold(s, cfg) if p.action["type"] == "berserk_kill"]  # noqa: E731
    assert ask({}) == [] and ask({"safety_berserk_together_on": False}) == [{"type": "berserk_kill", "on": True, "together": False}]


KEEP = """
env.df.inv_item_role_type = {[1] = 'Weapon', [5] = 'Strapped', [0] = 'Hauled'}
local pick = {id = 40, subtype = {id = 'ITEM_WEAPON_PICK'}, getType = function() return 24 end, getSubtype = function() return 5 end}
local u = {military = {squad_id = 7, squad_position = 1}, inventory = zl({mode = 5, item = pick})}
eq.work_weapons = zl(40)
local p = squads[7].positions[1].equipment
assert(env.keep_weapon(u) == true)
assert(#p.uniform[6][0].assigned == 1 and p.uniform[6][0].assigned[0] == 40 and has(p.assigned_items, 40) and not has(p.assigned_items, 12))
assert(has(eq.items_assigned.WEAPON, 40) and not has(eq.items_assigned.WEAPON, 12) and has(eq.items_unassigned.WEAPON, 12) and #eq.work_weapons == 0)
assert(env.keep_weapon(u) == true and #p.assigned_items == 1, 'twice is once')
u.military.squad_position = 2
assert(env.keep_weapon(u) == false and has(squads[7].positions[2].equipment.assigned_items, 13), 'its uniform asks for axes')
u.inventory[0].mode = 0
u.military.squad_position = 0
assert(env.keep_weapon(u) == false, 'hauled, not his weapon')
return 'ok'
"""


@lua_test("the real gear file: the drafted one's own pick is put on his place, what stood there is free again")
def _():
    code = AXE_BACK.split("-- all in hand:")[0] + KEEP
    assert lua(code, module_src("ai-military-gear.lua"), src("ai-feat-wood.lua")) == "ok"


POWER = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.df = {global = {plotinfo = {group_id = 1}}, need_type = {}, job_skill = setmetatable({}, {__index = function(_, n) return n end}),
    item_type = {WEAPON = 1, QUIVER = 2}}
env.dfhack = {units = {getNominalSkill = function(_, k) return k == 'MINING' and 9 or 0 end}}
env.require = function() return {} end
assert(load(src, 'm', 't', env))()
env.of = function(w)       -- a sword only given lies on his place; nothing is on him but the pick, if any
    return env.fighter_power({inventory = w and {{item = {getType = function() return 1 end}}} or {}}, w)
end
return env
"""


@lua_test("the real ai-military: a pick counts with the mining, a weapon only given does not")
def _():
    env = LuaRuntime(unpack_returned_tuples=True).execute(POWER, module_src("ai-military.lua"))
    assert abs(env.of("pick") - (1 + 9 / 3)) < 1e-6 and abs(env.of(None) - 0.4) < 1e-6, (env.of("pick"), env.of(None))


if __name__ == "__main__":
    finish()
