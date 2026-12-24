"""(0.109.1) A real berserk dwarf is no member of the fort any more (24 Dec, read in a live fort): his
link to the fort is FORMER_MEMBER, isOwnGroup and isCitizen say no, his civ is still ours. ai-berserk
did not see him and ai-military-duty refused the order at him: A 05:24, C 08:32, F 03:51. The bench
passed, for it wrote the mood itself and he stayed a member; it lets a real mood run out now.

    python tests/test_1091_berserk_own.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402

import test_1071_bench as BN  # noqa: E402
import test_1071_deaths as TD  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_i119_fights_cursed as TF  # noqa: E402
import scenario_defs as SD  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

MAD, MIL, POT = TB.MAD, TB.MIL, TB.POT
lua_test = make_test(before=need_lua)

# the links of hist figure id: {{entity, type}}; 0 MEMBER, 1 FORMER_MEMBER; the fort's group is 50
LINKS = r"""
local df, links = ...
df.histfig_entity_link_type = {MEMBER = 0, FORMER_MEMBER = 1}
df.global.plotinfo.group_id = 50
df.historical_figure = {find = function(id)
    local l = {}
    for _, r in ipairs(links[id] or {}) do table.insert(l, {entity_id = r[1], getType = function() return r[2] end}) end
    return {unit_id = id, entity_links = l}
end}
"""


def former(w, uid=MAD, links=((50, 1),), **kw):
    """uid as DF leaves a berserk dwarf: out of the fort's group, of its civ."""
    t = w.lua.table_from
    w.lua.execute(LINKS, w.W.env.df, t({uid: t([t(list(r)) for r in links])}))
    un = w.W.env.dfhack.units
    un.isVisiting = w.lua.eval("function(u) return u.visitor == true or u.merchant == true or u.diplomat == true end")
    un.isForest = w.lua.eval("function(u) return u.forest == true end")
    u = w.W.units[uid]
    u.own, u.hist_figure_id = False, uid
    for k, v in kw.items():
        u[k] = v
    return u


@lua_test("lua: a real berserk dwarf, a FORMER_MEMBER of the fort: the alarm at the first look, the squad's order at the second")
def _():
    w = TB.World()
    w.squad(MIL, POT)
    w.mad()
    u = former(w)
    w.W.look()
    assert w.W.alarm_at and w.targets() == [] and w.B.left_alone(u)
    w.W.look()
    assert w.targets() == [[MAD]] and w.row().state == "hunted", dict(w.row())
    assert w.W.M.kill_target_ok(u) and not w.W.M.spared(u)
    u.dead = True
    w.W.look(2)
    assert w.B.report().last.dead is True and len(w.B.report().rows) == 0


@lua_test("lua: a visitor, a merchant, a stranger of our civ without the link, another civ's, the melancholy, the raving: never; "
          "switched off he is spared")
def _():
    for links, kw in (((), {}), (((51, 1),), {}), (((50, 0),), {"civ_id": 9}), (((50, 1),), {"civ_id": 9}), (((50, 1),), {"visitor": True}),
                      (((50, 1),), {"merchant": True}), (((50, 1),), {"diplomat": True}), (((50, 1),), {"forest": True}),
                      (((50, 1),), {"mood": 5}), (((50, 1),), {"mood": 6}), (((50, 1),), {"mood": 9}), (((50, 1),), {"mood": -1}),
                      (((50, 1),), {"hist_figure_id": -1})):
        w = TB.World()
        w.squad(MIL, POT)
        w.mad()
        u = former(w, links=links, **kw)
        w.W.look(6)
        assert w.targets() == [] and not w.W.alarm_at and not w.B.killable(u), (links, kw)
    w = TB.World()
    w.squad(MIL, POT)
    w.mad()
    u = former(w)
    w.B.set(False)
    w.W.look(5)
    assert w.targets() == [] and not w.W.M.kill_target_ok(u) and w.W.M.spared(u)


@test("lua: (safety_berserk_kill off) the vault takes him in, though no member; not one of our civ who never was")
def _():
    need_lua()
    w = TD.world()
    w.x("""local rq = E.reqscript
           E.reqscript = function(n)
               if n == 'ai-berserk' then return {was_own = function(u) return u.former == true end} end
               return rq(n) end""")
    TD.go_mad(w, 9, own=False, former=True), TD.go_mad(w, 10, own=False)
    w.x("E.dfhack.units.isCitizen = function(u) return u.own ~= false end")
    got = w.F.mad_look()
    assert got[9] is True and w.held(9) and got[10] is None, w.log()


FIGHT = r"""
local on, rq = true, E.reqscript
E.reqscript = function(n)
    if n ~= 'ai-berserk' then return rq(n) end
    return {was_own = function(u) return u.former == true end, left_alone = function(u) return on and u.former == true end}
end
E.df.mood_type[7] = 'Berserk'
W.unit{id = 1}
W.unit{id = 2, citizen = false, mood = 7, former = true}
W.unit{id = 3, citizen = false, mood = 7}
W.unit{id = 4, citizen = false, former = true}
assert(E.unit_kind(W.units[2]) == 'citizen', 'one of the fort')
assert(E.unit_kind(W.units[3]) == nil and E.unit_kind(W.units[4]) == nil, 'a stranger, and one who left sane')
local _, ev = W.conflict(900, {{units = {1}, level = 6}, {units = {2}, level = 6}})
local j = E.judge(ev)
assert(not j.ours and j.why:find('left to the soldiers'), tostring(j.why))
on = false
assert(E.judge(ev).ours, 'spared: his fights broken up as before')
"""


@test("lua: the fight watcher knows him for the fort's own: left to the soldiers, or (kill off) parted as before")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    r = LuaRuntime(unpack_returned_tuples=True).execute(TF.FAKE, module_src("ai-fights.lua"), TF.PRELUDE + FIGHT)
    assert r == "ok", r


@test("lua: the pace's count and the ruler's look see him too")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    import test_1072_pace as TP
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(TP.WORLD, (ROOT / "lua" / "ai-pace-watch.lua").read_text(encoding="utf-8"))
    lua.execute("""reqscript = function() return {was_own = function(u) return u.former == true end} end
                   unit{mood = 5, former = true}
                   dfhack.units.isInvader = function() return false end
                   unit{mood = 5}""")
    assert env.counts().mad == 1, dict(env.counts())
    src = (ROOT / "lua" / "ai-builder-ruler.lua").read_text(encoding="utf-8")
    a = src.index("local function unit_danger(")
    danger = lua.execute("local walk_group = function() return 1 end\n" + src[a:src.index("\nend\n", a) + 5] + "return unit_danger")
    assert danger(lua.eval("unit{mood = 5, former = true}"), lua.table_from({})) is True
    assert danger(lua.eval("unit{mood = 5}"), lua.table_from({})) is False


def mood_world():
    ask, w, to = BN.lua_world()
    for i in range(1, 6):
        w.units[i].job.mood_timeout = 50000
        w.units[i].flags1.had_mood = False
    return ask, w


@test("Lua, the bench: berserk lets a real strange mood run out; the mood itself is written only when asked (way=set), or for raving")
def _():
    need_lua()
    ask, w = mood_world()
    r = ask("berserk", dry=True)
    assert r["ok"] and r["way"] == "mood" and len(w.calls) == 0 and w.units[2].mood == -1, r
    r = ask("berserk")
    u = w.units[r["units"][0]]
    assert r["ok"] and r["kind"] == "Berserk" and r["way"] == "mood" and r["left"] == 10 and u.job.mood_timeout == 10, r
    assert u.mood == 0 and u.flags1.has_mood is True and "--type fell" in list(w.calls.values())[-1], "no madness of our own making"
    assert "in a mood already" in ask("berserk")["error"]
    ask, w = mood_world()
    w.unmoodable = 2                                            # (one who can't have it: the next)
    w.units[3].flags1.had_mood = True
    r = ask("berserk", args={"left": 900, "mood": "fey"})
    assert r["units"] == [4] and w.units[4].job.mood_timeout == 900 and "--type fey" in list(w.calls.values())[-1], r
    ask, w = mood_world()
    w.no_mood = True
    r = ask("berserk")
    assert r["rejected"] and "no mood began" in r["error"] and len(w.calls) == 1, r
    ask, w = mood_world()
    r = ask("berserk", args={"way": "set"})
    assert r["way"] == "set" and w.units[r["units"][0]].mood == 7 and len(w.calls) == 0, r
    ask, w = mood_world()
    assert ask("berserk", args={"kind": "raving"})["way"] == "set"
    for bad in ({"way": "x"}, {"kind": "raving", "way": "mood"}, {"mood": "sad"}, {"left": 0}):
        assert ask("berserk", args=bad)["rejected"], bad


@test("the bench's verdict: a failed mood that ended in another madness is void, not a pass; its clock is waited for")
def _():
    reply = {"units": [1], "kind": "Berserk", "way": "mood", "left": 10}
    row = {"id": 1, "found": True, "dead": False, "citizen": True}
    tr, b = BN.track("berserk", reply)
    BN.go(tr, b, 0.2, staged=[{**row, "mood": "Melancholy"}])
    assert SD.judge(tr, BN.GOOD)[0] == "void" and "another madness" in SD.judge(tr, BN.GOOD)[1][0]
    tr, b = BN.track("berserk", reply)
    BN.go(tr, b, 0.2, staged=[{**row, "mood": "Berserk", "citizen": False}])
    assert SD.judge(tr, BN.GOOD) is None
    tr, b = BN.track("berserk", {**reply, "left": 2400})
    BN.go(tr, b, 1.5, staged=[{**row, "mood": "Fell"}])
    assert SD.judge(tr, BN.GOOD) is None
    BN.go(tr, b, 3.2, staged=[{**row, "mood": "Fell"}])
    assert SD.judge(tr, BN.GOOD)[0] == "void"


if __name__ == "__main__":
    finish()
