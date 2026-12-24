"""(0.109.1) A real berserk dwarf is no member of the fort any more (24 Dec, read in a live fort): his
link to the fort is FORMER_MEMBER, isOwnGroup and isCitizen say no, his civ is still ours. ai-berserk
did not see him and ai-military-duty refused the order at him: A 05:24, C 08:32, F 03:51. The bench
passed, for it wrote the mood itself and he stayed a member; it lets a real mood run out now.

    python tests/test_1091_berserk_own.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402

import test_1071_bench as BN  # noqa: E402
import test_1071_deaths as TD  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_i119_fights_cursed as TF  # noqa: E402
import scenario_defs as SD  # noqa: E402
from features import f_safety as FS  # noqa: E402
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


HF = """
local W, rows = ...
local df, l = W.df, {}
W.deleted = 0
local function link(e, k)
    return {entity_id = e, kind = k, link_strength = 100, getType = function() return k end, delete = function() W.deleted = W.deleted + 1 end}
end
for i, r in ipairs(rows) do l[i - 1] = link(r[1], r[2]); l[i - 1].assignment_id, l[i - 1].start_year = r[3], 240 end
W.hf = {entity_links = setmetatable(l, {__len = function() return #rows end})}
df.global.plotinfo.group_id = 50
W.hf.id = 8
W.seat = {id = 3, histfig = 8, histfig2 = 8}
W.other = {id = 4, histfig = 9, histfig2 = 9}
df.historical_entity = {find = function() return {positions = {assignments = {W.seat, W.other}}} end}
df.histfig_entity_link_type = {MEMBER = 0, FORMER_MEMBER = 1, POSITION = 2}
df.histfig_entity_link_former_positionst = {new = function() return link(-1, 3) end}
df.histfig_entity_link_former_memberst = {new = function() return link(-1, 1) end}
df.historical_figure = {find = function() return W.hf end}
W.env.dfhack.units.isOwnGroup = function() for i = 0, #rows - 1 do if l[i].entity_id == 50 and l[i].kind == 0 then return true end end return false end
"""


def hist_links(w, to, rows):
    w.run(HF, w, to(rows))
    for i in range(1, 6):
        w.units[i].hist_figure_id = i


def mood_world(full=False):
    ask, w, to = BN.lua_world()
    for i in range(1, 6):
        w.units[i].job.mood_timeout = 50000
        w.units[i].flags1.had_mood = False
    return (ask, w, to) if full else (ask, w)


@test("Lua, the bench: way=mood lets a real strange mood run out; by itself the mood is written (4 of 5 real ones ended in another madness)")
def _():
    need_lua()
    ask, w = mood_world()
    r = ask("berserk", args={"way": "mood"}, dry=True)
    assert r["ok"] and r["way"] == "mood" and len(w.calls) == 0 and w.units[2].mood == -1, r
    r = ask("berserk", args={"way": "mood"})
    u = w.units[r["units"][0]]
    assert r["ok"] and r["kind"] == "Berserk" and r["way"] == "mood" and r["left"] == 10 and u.job.mood_timeout == 10, r
    assert u.mood == 0 and u.flags1.has_mood is True and "--type fell" in list(w.calls.values())[-1], "no madness of our own making"
    assert "in a mood already" in ask("berserk", args={"way": "mood"})["error"]
    ask, w = mood_world()
    w.unmoodable = 2                                            # (one who can't have it: the next)
    w.units[3].flags1.had_mood = True
    r = ask("berserk", args={"way": "mood", "left": 900, "mood": "fey"})
    assert r["units"] == [4] and w.units[4].job.mood_timeout == 900 and "--type fey" in list(w.calls.values())[-1], r
    ask, w = mood_world()
    w.no_mood = True
    r = ask("berserk", args={"way": "mood"})
    assert r["rejected"] and "no mood began" in r["error"] and len(w.calls) == 1, r
    ask, w = mood_world()
    r = ask("berserk", args={})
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


# --- the reviewer's findings (0.109.1 round 4) -------------------------------------------------------

@test("brain: the game's log of 60 lines goes into the journal once, not again each cycle")
def _():
    log = [{"tick": 1000 + i, "what": "at", "text": f"squad {i}"} for i in range(60)]
    s, m = {"insane_spared": {"berserk": {"on": True, "rows": [], "log": log}}}, NS(ext={})
    assert len(FS.journal(s, m)) == 60 and FS.journal(s, m) == [] and FS.journal(s, m) == []
    log[:] = log[1:] + [{"tick": 2000, "what": "dead", "text": "x"}]
    assert [r["what"] for r in FS.journal(s, m)] == ["dead"] and FS.journal(s, m) == []


@lua_test("lua: the drafted go home though they long to fight, the pick given back with them; so after a save loaded again, or his death")
def _():
    for how in ("home", "loaded", "fell"):
        w = TB.World(soldiers=None)
        TB.give(w, 16787, "ITEM_WEAPON_PICK"), TB.give(w, 16784, "ITEM_WEAPON_PICK")
        w.lua.execute("""local W = ...
            W.back = {}
            W.M.keep_weapon = function(u) return true, u.id + 1, u.id == 16787 and 'work' or 'free' end
            W.M.return_weapon = function(sid, item, from) W.back[item] = sid .. from return true end""", w.W)
        w.mad()
        w.W.look(2)
        got = [i for i, u in w.W.units.items() if u.military.squad_id != -1]
        assert {16787, 16784} <= set(got), got
        for i in got:
            w.W.units[i].longs = True
        if how == "loaded":
            w.B.reset()
        if how == "fell":
            w.W.units[16784].dead = True
        w.W.units[MAD].dead = True
        w.W.look(3)
        left = [i for i in got if w.W.units[i].military.squad_id != -1 and w.W.units[i].military.squad_position != 0 and not w.W.units[i].dead]
        assert left == [], (how, left)
        lead = [i for i in got if w.W.units[i].military.squad_position == 0 and not w.W.units[i].dead]
        want = {16788: "192work", 16785: "192free"}             # (a leader stays: the miners' pick is given back all the same)
        assert dict(w.W.back) == {k: v for k, v in want.items() if k - 1 not in lead or "work" in v}, (how, dict(w.W.back), lead)


@lua_test("lua: the real release: the longing stay, but for `force`; a squad on orders keeps him all the same")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    text = (ROOT / "lua" / "ai-military-draft.lua").read_text(encoding="utf-8")
    a = text.index("function release(")
    rel, u, sq = lua.execute("""
        local u = {id = 5, military = {squad_id = 7, squad_position = 2}}
        local sq = {id = 7, orders = {}}
        dfhack = {military = {removeFromSquad = function() return true end},
                  units = {isCitizen = function() return true end, getReadableName = function() return 'Urist' end}}
        df = {unit = {find = function() return u end}, squad = {find = function() return sq end}}
        wants_fight = function() return true end
        """ + text[a:text.index("\nend\n", a) + 5] + "return release, u, sq")
    assert "longs" in rel(5, False).error and rel(5, False, None, None, None, True).ok
    sq.orders[1] = lua.table()
    assert "on orders" in rel(5, False, None, None, None, True).error
    u.military.squad_position = 0
    assert "leader" in rel(5, False, None, None, None, True).error


GIVE = """
env.df.inv_item_role_type = {[1] = 'Weapon', [5] = 'Strapped', [0] = 'Hauled'}
local pick = {id = 40, subtype = {id = 'ITEM_WEAPON_PICK'}, getType = function() return 24 end, getSubtype = function() return 5 end}
items[40] = pick
local u = {military = {squad_id = 7, squad_position = 1}, inventory = zl({mode = 5, item = pick})}
eq.work_weapons = zl(40)
local p = squads[7].positions[1].equipment
local ok, id, from = env.keep_weapon(u)
assert(ok and id == 40 and from == 'work' and #eq.work_weapons == 0)
assert(env.return_weapon(7, 40, from) == true)
assert(#p.uniform[6][0].assigned == 0 and not has(p.assigned_items, 40) and not has(eq.items_assigned.WEAPON, 40))
assert(eq.work_weapons[0] == 40 and #eq.work_weapons == 1 and not has(eq.items_unassigned.WEAPON, 40), 'with the miners again')
assert(env.return_weapon(7, 40, from) == false and #eq.work_weapons == 1, 'once')
eq.work_weapons = zl()
eq.items_unassigned.WEAPON = zl(5, 20, 40)
ok, id, from = env.keep_weapon(u)
assert(from == 'free' and not has(eq.items_unassigned.WEAPON, 40))
assert(env.return_weapon(7, 40, from) and has(eq.items_unassigned.WEAPON, 40) and #eq.work_weapons == 0)
ok, id, from = env.keep_weapon(u)
items[40] = nil
assert(env.return_weapon(7, 40, from) and not has(eq.items_unassigned.WEAPON, 40) and not has(eq.items_assigned.WEAPON, 40), 'gone')
return 'ok'
"""


@lua_test("the real gear file: a miner's only pick, kept as his weapon, is on the miners' list again after; one from the free list there")
def _():
    from test_1074_review_army import AXE_BACK, lua, src
    code = AXE_BACK.split("-- all in hand:")[0] + GIVE
    assert lua(code, module_src("ai-military-gear.lua"), src("ai-feat-wood.lua")) == "ok"
    assert "'keep_weapon', 'return_weapon'" in src("ai-military.lua")


@lua_test("lua: with `together` off at most four are drafted, as before; on, six")
def _():
    for on, most in ((False, 4), (True, 6)):
        w = TB.World(soldiers=None)
        w.B.set_together(on)
        w.W.units[16787].inventory = w.lua.table_from({})
        w.mad()
        w.lua.execute("local W = ... W.M.make_squad = nil W.squad(192, {16786})", w.W)
        w.W.look(200)
        n = len([1 for i, u in w.W.units.items() if u.military.squad_id != -1 and i != MIL])
        assert n == most, (on, n)


@test("brain: work outside is held behind shut gates only with alarm_held_on, as before when it is off")
def _():
    import test_1091_alarm_worth as TA
    s = TA.held_state()
    s["civ_alert"] = False
    assert "shut on the enemies" in TA.outdoor_danger(s, TA.Memory(), {}, TA.CFG)
    assert TA.outdoor_danger(s, TA.Memory(), {}, TA.OFF) == ""


@test("Lua, the bench: way=set ends his membership as DF does; the raving stay members; what can't be ended is told")
def _():
    need_lua()
    for kind, links, former in (("berserk", [[50, 0], [7, 0], [50, 2, 3]], True), ("raving", [[50, 0]], None), ("berserk", [], None)):
        ask, w, to = mood_world(full=True)
        hist_links(w, to, links)
        r = ask("berserk", args={"kind": kind, "way": "set"})
        assert r["ok"] and r.get("former") is former, (kind, r)
        got = [(x.entity_id, x.kind) for x in w.hf.entity_links.values()]
        got.sort(key=lambda x: x[0] != 50)
        assert sorted(got) == ([(7, 0), (50, 1), (50, 3)] if former else [tuple(x) for x in links]), got
        assert w.deleted == (2 if former else 0)
        assert (w.seat.histfig == -1) is (kind == "berserk") and w.other.histfig == 9, "his offices only"


if __name__ == "__main__":
    finish()
