"""(0.109.4) An invader within the walls: the game's own watch writes it down and sends the free squads
(lua/ai-breach-watch.lua, asked by ai-feat-arrivals), the brain tells it, the bench counts it as seen.

    python3 tests/test_1094_breachwatch.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import planner_siege_watch as SW  # noqa: E402
import test_1092_real_siege as RS  # noqa: E402
import test_1094_breach_look as BL  # noqa: E402
import urgent_pace as UP  # noqa: E402
from features import f_arrivals as FA  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

DAY = 1200
FAKE = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / "tests/test_106_arrivals.py").read_text(encoding="utf-8")).body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FAKE")
MORE = r"""
D.isInvader = function(u) return u.foe == true end
D.isActive = function(u) return true end
D.isMerchant, D.isDiplomat = function() return false end, function() return false end
D.isAlive = function(u) return u.isDead ~= true end
local thieves = mods['ai-threats']
thieves.unit_thief_kind = function(u) return u.thief and 'thief' or nil end
W.squads, W.orders, W.marks = {}, {}, {}
-- a DF vector: counts from 0
local function vec(t)
  return setmetatable({}, {__len = function() return #t end, __index = function(_, i) return t[i + 1] end})
end
function W.squad(id, held)
  W.squads[id] = {id = id, held = held, list = {}}
  W.squads[id].orders = vec(W.squads[id].list)
end
function W.give(id, kill)                  -- an order of somebody's
  local l = W.squads[id].list
  for i = #l, 1, -1 do l[i] = nil end
  if kill then l[1] = {kill = true, units = kill, year = 252, year_tick = env.df.global.cur_year_tick} end
end
env.df.squad = {find = function(id) return W.squads[id] end}
env.df.squad_order_kill_listst = {is_instance = function(_, o) return o.kill == true end}
W.fort = {squads = {}}
env.df.global.plotinfo.group_id = 300
env.df.historical_entity = {find = function() return W.fort end}
mods['ai-military'] = {squad_power = function(sq) return {in_hand = sq.held} end}
mods['ai-training-squad'] = {marks = function() return W.marks end}
mods['ai-bridge'].act_squad_orders = function(a)
  table.insert(W.orders, {tick = env.df.global.cur_year_tick, id = a.squad_id, clear = a.clear, kill = a.kill})
  if W.refuse then return {ok = false, rejected = true, error = W.refuse} end
  W.give(a.squad_id, not a.clear and a.kill or nil)
  return {ok = true}
end
mods['ai-breach-watch'] = load_mod(select(5, ...), 'ai-breach-watch')
W.V = mods['ai-breach-watch']
function W.room(x1, x2)                    -- the fort's inside on level 100, its way in at x 1
  W.G.GATES.entrances[1].inside_list = {(100 * 4096 + 1) * 4096 + 1}
  for x = x1, x2 do W.G.GATES.inside[(100 * 4096 + 1) * 4096 + x] = true end
end
return W
"""


class Game:
    def __init__(self, mode="send", tick=1000, watch=True):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.L = LuaRuntime(unpack_returned_tuples=True)
        src = FAKE[:FAKE.rindex("return W")] + MORE
        self.W = self.L.execute(src, *(module_src(f"ai-{n}.lua") for n in ("feat-arrivals", "gates", "near-gates", "gate-call", "breach-watch")))
        self.W.env.df["global"].cur_year_tick = tick
        self.W.room(1, 60)
        for i, held in ((5, 8), (6, 8), (7, 2), (8, 8), (9, 8)):
            self.W.squad(i, held)
        self.W.fort.squads = self.L.table_from([5, 6, 7, 8, 9])
        self.W.give(6, self.L.table_from([77]))             # (6: under an order already)
        self.W.marks["9"] = True                            # (9: the training squad)
        self.set(mode, watch)

    def set(self, mode, watch=True):
        r = self.W.F.FEATURE.actions.arrivals_set(self.L.table_from({
            "watch": watch, "curfew": False, "gates": True, "curfew_min": 1, "curfew_radius": 25, **({"breach": mode} if mode else {})}))
        assert r.ok, r.error

    def foe(self, i, x, **kw):
        return self.W.unit(self.L.table_from({"id": i, "foe": True, "name": f"Goblin {i}", "x": x, "y": 1, "z": 100, **kw}))

    def rep(self):
        r = RS.py(self.W.F.FEATURE.sections.arrivals(None))
        assert not r["errors"], r.get("error")
        return r["breach_watch"]

    def seen(self):
        return RS.py(self.rep()["seen"]) or []

    def orders(self):
        return [(o["id"], "clear" if o.get("clear") else sorted(o["kill"])) for o in (RS.py(self.W.orders) or [])]


@test("three get in and are dead within 100 ticks more: written down (who, where, when, gates, over), the alarm up, free squads sent and called off")
def _():
    g = Game()
    foes = [g.foe(i, 300) for i in (1, 2, 3)]
    g.W.run(2000)
    assert g.seen() == [] and g.W.V.NOW == 0 and g.W.alarms == 0
    for f in foes:
        f.pos.x = 30
    g.W.run(2100)
    r = g.seen()[0]
    assert (r["n"], r["ids"], r["id"], r["x"], r["deep"], r["shut"], r["name"]) == (3, [1, 2, 3], 1, 30, 3, False, "Goblin 1"), r
    assert 2000 < r["tick"] - 252 * 403200 <= 2100 and "over" not in r and r["alarm_tick"] == r["tick"] and g.W.alarms == 1 and g.W.V.NOW == 3
    # 5 and 8 alone: 6 has its order, 7 holds two weapons, 9 trains
    assert g.orders() == [(5, [1, 2, 3]), (8, [1, 2, 3])] and r["squads"] == [5, 8] and r["sent_tick"] == r["tick"], g.orders()
    for f in foes:
        f.isDead = True
    g.W.run(2200)
    r = g.seen()[0]
    assert r["over"] - r["tick"] == 100 and g.W.V.NOW == 0
    assert sorted(g.orders()[2:]) == [(5, "clear"), (8, "clear")]
    g.W.run(6000)
    assert len(g.orders()) == 4 and len(g.seen()) == 1 and g.W.alarms == 1


@test("one owner a squad: what the brain (or the player) orders anew is never called off here, nor is a squad the brain recalled sent again within a day")
def _():
    g = Game()
    f = g.foe(1, 30)
    g.W.run(1200)
    assert [i for i, _k in g.orders()] == [5, 8]
    g.W.run(1250)
    g.W.give(5, g.L.table_from([1]))                         # the brain's own, at the same one, another date
    g.W.give(8)                                              # ...and it called 8 back
    g.W.run(1900)
    assert len(g.orders()) == 2, g.orders()
    f.isDead = True
    g.W.run(4000)
    assert len(g.orders()) == 2, "the brain's order is the brain's to end"


@test("others come deep: those sent go at them too; one that leaves the walls again isn't followed out; in the gate's own shaft: written down, nobody sent")
def _():
    g = Game()
    a = g.foe(1, 5)
    g.W.run(1300)
    assert g.orders() == [] and "deep" not in g.seen()[0] and g.seen()[0]["n"] == 1
    a.pos.x = 20
    g.W.run(1400)
    assert g.orders() == [(5, [1]), (8, [1])]
    b = g.foe(2, 25)
    g.W.run(1500)
    assert sorted(g.orders()[2:]) == [(5, [1, 2]), (8, [1, 2])] and g.seen()[0]["squads"] == [5, 8]
    a.pos.x, b.pos.x = 300, 300
    g.W.run(1600)
    assert sorted(g.orders()[4:]) == [(5, "clear"), (8, "clear")] and g.seen()[0]["over"]
    a.pos.x = 20
    g.W.run(1700)
    assert len(g.orders()) == 6, "not at once again"
    g.W.run(2000)
    assert len(g.orders()) == 8 and len(g.seen()) == 1, "after REST; the same breach"


@test("a great danger, a thief, one unseen, one in a cage: nobody sent; 'watch' writes down and sends nobody; off, halted, not told: nothing")
def _():
    g = Game()
    g.foe(1, 30, isSemiMegabeast=True)
    g.W.run(1300)
    assert g.orders() == [] and len(g.seen()) == 1
    for kw in ({"thief": True}, {"isHidden": True}, {"caged": True}):
        g = Game()
        g.foe(1, 30, **kw)
        g.W.run(1300)
        assert g.seen() == [] and g.orders() == [], kw
    g = Game("watch")
    g.foe(1, 30)
    g.W.run(1300)
    assert len(g.seen()) == 1 and g.orders() == [] and g.W.alarms == 1
    for mode, halted in (("off", False), (None, False), ("send", True)):
        g = Game(mode)
        g.W.halted = halted
        g.foe(1, 30)
        g.W.run(1300)
        assert g.seen() == [] and g.orders() == [] and g.W.alarms == 0, mode
    bad = g.W.F.FEATURE.actions.arrivals_set(g.L.table_from(
        {"watch": True, "curfew": False, "gates": True, "curfew_min": 1, "curfew_radius": 25, "breach": "yes"}))
    assert bad.rejected


@test("a refused order is asked again after REST, not at every look; no map of the inside: nothing is said to be known")
def _():
    g = Game()
    g.W.refuse = "the bench holds the squads in"
    g.foe(1, 30)
    g.W.run(1250)
    assert len(g.orders()) == 2 and "bench" in g.seen()[0]["why"]
    g.W.refuse = None
    g.W.run(1600)
    assert len(g.orders()) == 4 and g.seen()[0]["squads"] == [5, 8]
    g = Game()
    g.W.G.GATES.scanned, g.W.G.GATES.inside = False, None
    g.foe(1, 30)
    g.W.run(1300)
    assert g.rep()["unread"] is True and g.seen() == []


@test("the brain sets it: watch as shipped, send with the switch on, not where the player forbids attacks, off by its own; an older bridge is not asked")
def _():
    base = {"watch": True, "curfew": True, "gates": True, "curfew_min": 30, "curfew_radius": 25, "on": True}

    def want(cfg=None, policy="ordinary", **a):
        out = []
        FA.settings_step({"arrivals": {**base, **a}, "settings": {"rules": {}, "attack_policy": policy}}, {**PLANNER_CONFIG, **(cfg or {})}, out)
        return out[0].action.get("breach") if out else None
    on = {"arrivals_breach_send_on": True}
    assert want(breach="off") == "watch" and want(on, breach="off") == "send"
    assert want({"arrivals_breach_on": False}, breach="send") == "off"
    assert want(on, policy="never", breach="off") == "watch"
    assert want(on) is None or want() is None


def state(day, rec=None, inside=0, foes=0):
    t = 250 * 403200 + int(day * DAY)
    return {"date": {"year": 250, "tick": int(day * DAY)}, "dwarves": {"total": 90}, "entrances": {"entrances": []}, "military": {"squads": []},
            "others_on_map": {"threats": [{"id": i, "invader": True, "name": f"Goblin {i}", **({"in_fort": True} if i <= inside else {})}
                                          for i in range(1, foes + 1)]},
            "arrivals": {"breach_watch": {"mode": "send", "seen": [rec] if rec else []}}}, t


@test("the brain tells a breach that began and ended between two reports, once, dated when it was seen; and no second time from its own look")
def _():
    m = Memory()
    s, t = state(13.48, foes=5)
    SW.note_siege_watch(s, m, PLANNER_CONFIG)
    assert SW.siege_journal(m) == []
    rec = {"tick": t + 324, "id": 1, "ids": [1, 2, 3], "most": 3, "x": 108, "y": 149, "z": 169, "over": t + 424, "shut": False, "squads": [5]}
    s, now = state(14.05, rec, foes=5)
    SW.note_siege_watch(s, m, PLANNER_CONFIG)
    e, = SW.siege_journal(m)
    assert e["what"] == "siege_breach" and e["tick"] == t + 324 and e["told_tick"] == now and e["ids"] == [1, 2, 3] and e["squads_sent"] == [5], e
    assert "3 invader(s)" in e["text"] and "x108 y149 z169" in e["text"] and "none inside 100 ticks later" in e["text"], e["text"]
    s, _ = state(14.4, rec, inside=1, foes=5)
    SW.note_siege_watch(s, m, PLANNER_CONFIG)
    assert SW.siege_journal(m) == [], "in again within the day: the same breach"
    # the siege gone before the next report: told all the same
    m = Memory()
    s, _ = state(14.05, rec)
    SW.note_siege_watch(s, m, PLANNER_CONFIG)
    assert len(SW.siege_journal(m)) == 1
    m = Memory()
    SW.note_siege_watch(s, m, {**PLANNER_CONFIG, "siege_breach_on": False})
    assert SW.siege_journal(m) == []


@test("one inside is an urgent count: a cycle at the next poll")
def _():
    p = UP.Pace()
    p.watch({"watch": {"foes": 30, "inside": 0}})
    p.watch({"watch": {"foes": 27, "inside": 3}})
    assert p.due(5000, 4800, 1e9) == ["an invader is within the walls"]


@test("the bench: a breach of 96 ticks between two reports, written down by the game's watch, is seen: a pass that says by whom; unwatched: void as before")
def _():
    got = RS.run(30, told=(), change=BL.held({"longest": 96}))
    assert got[0] == "void", got

    def watched(g, day):
        BL.held({"longest": 96})(g, day)
        if g.get("breach"):
            g["breach"]["watched"] = g["breach"]["tick"] + 50
    got = RS.run(30, told=(), change=watched)
    assert got[0] == "pass" and "seen by the game's own watch 50 ticks later and answered" in got[1][0], got

    def unanswered(g, day):
        watched(g, day)
        if g.get("breach"):
            g["breach"]["cleared"], g["inside"] = None, 3
    got = RS.run(30, told=(), change=unanswered)
    assert got[0] == "fail" and "not answered" in got[1][0], "seen is not answered"


@test("Lua: the bench's look takes the watch's own record, of this breach and not of one before the siege")
def _():
    need_lua()
    lua, W, stage, _kill, _held = RS.hold_world()
    lua.execute("""local W = ...
      local old = W.env.reqscript
      W.recs = {{tick = 5}}
      W.env.reqscript = function(n)
        if n ~= 'ai-breach-watch' then return old(n) end
        return {since = function(t) for _, r in ipairs(W.recs) do if r.tick >= t then return r end end end}
      end""", W)
    assert stage(hold="inside")["ok"]
    W.invade(True)
    u = W.unit(1, 2, 1)
    W.run(100)
    u.pos.x = 500
    W.run(100)
    b = RS.py(W.env.facts())["breach"]
    assert "watched" not in b, b
    lua.execute("local W, t = ... table.insert(W.recs, {tick = t})", W, b["tick"] + 50)
    W.run(100)
    assert RS.py(W.env.facts())["breach"]["watched"] == b["tick"] + 50


if __name__ == "__main__":
    finish()
