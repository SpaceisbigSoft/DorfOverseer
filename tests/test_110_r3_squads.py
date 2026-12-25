"""(0.110, third round) The squads: rests that double and end when the facts change, no draft into a squad with a
mission, and the faults of the outside review.

    python tests/test_110_r3_squads.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import effect_ledger as L  # noqa: E402
import planner_attempts as att  # noqa: E402
import planner_refusal_streak as RS  # noqa: E402
import test_1091_drafts as D  # noqa: E402
import test_110_errands_plan as E  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, abs_tick, plan  # noqa: E402
from planner_core import Proposal  # noqa: E402

DAY = 1200


def lua_run(code, *args):
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True).execute(code, *args)


def src(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


# --- the rests ------------------------------------------------------------------------------------------------

def fort(day, soldiers=20, squads=2, slider=0, rooms=1, adults=40):
    each = [soldiers // squads + (i < soldiers % squads) for i in range(squads)]
    return {"date": {"year": 250 + day // 336, "tick": day % 336 * DAY}, "tier": "daily", "dwarves": {"adults": adults, "total": adults},
            "settings": {"traits": {"militarism": slider}}, "others_on_map": {"threats": []},
            "military": {"soldiers": soldiers, "squads": [{"id": i, "members": n} for i, n in enumerate(each)],
                         "barracks": [{"id": 50 + i, "squads": []} for i in range(rooms)]}}


def play(act, reply, world, days=180, m=None, quiet=9):
    """The days a rule that asks every day was let go."""
    m = m or Memory()
    m.quiet_cycles = quiet
    key, went = f"R3#{id(m)}", []
    p = Proposal("r3", act, "", 5)
    for d in range(days):
        s = world(d, went)
        L.cycle(s, key, CFG, m)
        if RS.wait(m, p, s, abs_tick(s), CFG):
            continue
        went.append(d)
        att.record_attempt(m, p, reply, abs_tick(s), s, CFG)
        L.note_actions([(p, reply)], s, key, CFG)
    L._FORTS.pop(key, None)
    return went


TRIM = {"type": "squad_trim", "count": 2}
SENT = {"ok": True, "removed": [{"unit_id": 1}, {"unit_id": 2}]}


@test("a trim whose men are drafted again: a few asks, then rests of a week, two, four...; one ask after each")
def _():
    went = play(TRIM, SENT, lambda d, went: fort(d, 18 if went and d - went[-1] <= 1 else 20))
    gaps = [b - a for a, b in zip(went, went[1:]) if b - a > 1]
    assert len(went) <= 14 and gaps[0] >= 7 and all(b >= 1.5 * a for a, b in zip(gaps, gaps[1:])), (went, gaps)


@test("a trim that works goes on as asked; six sent home and two gone is none")
def _():
    went = play(TRIM, SENT, lambda d, went: fort(d, max(10, 60 - 2 * len(went))), days=25)
    assert len(went) == 25, went
    from effects.army_1_8 import _fewer, _more
    assert _fewer(fort(0, 20), fort(3, 18), {"count": 6}, {}) is False and _fewer(fort(0, 20), fort(3, 17), {"count": 6}, {}) is True
    assert _more(fort(0, 20), fort(3, 18, adults=33), {"count": 2}, {}) is None         # they fell in a fight: no failed draft
    assert _more(fort(0, 20), fort(3, 20), {"count": 2}, {}) is False


@test("such a rest ends when a squad comes or goes, the slider moves or a danger comes; none while there is no guard of 3")
def _():
    act, reply = {"type": "make_squad"}, {"ok": True, "squad_id": 77}
    m = Memory()
    went = play(act, reply, lambda d, w: fort(d), days=9, m=m)
    assert 3 <= len(went) <= 5, went
    p, s = Proposal("squad_make", act, "", 3), fort(9)
    now = abs_tick(s)
    assert RS.wait(m, p, s, now, CFG)
    for other in (fort(9, squads=3), fort(9, slider=80), fort(9, soldiers=2)):
        assert RS.wait(m, p, other, now, CFG) is None
    m.quiet_cycles = 0
    assert RS.wait(m, p, s, now, CFG) is None
    assert len(play(act, reply, lambda d, w: fort(d, soldiers=2), days=12)) == 12
    assert L.NOT_SEEN == att.NOT_SEEN


@test("after a rest, one that is seen done and stays is free again")
def _():
    act, reply = {"type": "fix_gear_gaps", "shields": False}, {"ok": True}

    def world(d, went):
        s = fort(d)
        good = d > 14 and len(went) > 3
        s["military"]["gear"] = {"on_duty": 20, "held": {"armed": 15 + (min(5, len(went) - 3) if good else 0), "shielded": 3}}
        return s
    went = play(act, reply, world, days=40)
    # (good from day 15: the ask of day 10 is still in vain and rests once more; the next is seen done, and none rests after)
    assert went[:5] == [0, 1, 2, 10, 20] and all(b - a == 1 for a, b in zip(went[4:], went[5:])) and len(went) > 20, went


@test("armour DF takes back a day after each hand-out: three times, then rests that double (46 hand-outs in half a year)")
def _():
    from planner_core_outcomes import _record_any_outcome
    from planner_repeat_holds import note_kit_tries

    def go(stays):
        m, act, went = Memory(), {"type": "assign_kit", "limit": 20}, []
        m.quiet_cycles = 9
        p = Proposal("assign_kit", act, "", 3)
        for d in range(180):
            s = fort(d)
            out = went and d - went[-1] <= (1 if not stays else 5)
            s["military"]["gear"] = {"kit": {"fillable": 0 if out else 1}}
            note_kit_tries(s, m)
            if out or RS.wait(m, p, s, abs_tick(s), CFG):
                continue
            went.append(d)
            r = {"ok": True, "assigned": 1}
            _record_any_outcome(act, r, s, m, abs_tick(s))
            att.record_attempt(m, p, r, abs_tick(s), s, CFG)
        return went
    assert len(go(False)) <= 7 and len(go(True)) == 30, (go(False), go(True))


# --- a squad with a mission -----------------------------------------------------------------------------------

@test("nobody is drafted into a squad that assembles for a mission; the fort waits for it, but not without a guard of 3")
def _():
    def ask(members, **row):
        s = D.at(150, D.seven(), total=105, adults=101)
        q = dict(s["military"]["squads"][0], members=members, size=10, orders=0, ai_orders=0)
        s["military"].update(squads=[q], soldiers=members)
        s["missions"] = {"squads": [{"id": q["id"], "members": members, "away": 0, **row}]}
        p, notes = plan(s, Memory())[:2]
        return [x.rule for x in p if x.rule in ("squad_fill", "squad_make")], [n for n in notes if "on a mission" in n]
    assert ask(6) == (["squad_fill"], [])
    got = ask(6, controller=40)
    assert got[0] == [] and got[1], got
    assert ask(2, controller=40)[0] == ["squad_make"]


@test("lua: the bridge refuses to fill a squad with a mission")
def _():
    import test_item4_draft_keep as K
    head = K.FILL_CASE[:K.FILL_CASE.index("-- B: the tavern keeper")]
    said = "if name == 'ai-tantrums' then return T end"
    head = head.replace(said, said + " if name == 'ai-army' then return {on_mission = function(q) return q.gone end} end")
    assert said in head
    assert lua_run(head + """
citizens = {dwarf(4), dwarf(5)}
squad(8); sq.gone = true
local r = env.fill(10, 2, tostring)
assert(r.rejected and r.error:find('mission') and #added == 0, r.error)
sq.gone = false
assert(env.fill(10, 2, tostring).ok and #added == 2)
return 'ok'""", K.module_src("ai-military.lua")) == "ok"


# --- the review -----------------------------------------------------------------------------------------------

@test("review 1, 4: a squad kept from one beast still drops the dwarf changed back; two fit of ten go at one beast")
def _():
    from planner_military_weres import together
    s = {"military": {"squads": [{"id": 1, "ai_orders": 1, "kill_ids": [11, 12], "kill_spared": [12], "power": {"in_hand": 1}}]},
         "threats": {"were": {}}, "others_on_map": {"threats": []}, "werewatch": {"squads": []}}
    import planner_moon
    was = planner_moon.loose_rows
    planner_moon.loose_rows = lambda s: [{"id": 13, "near": 9}, {"id": 11, "near": 0}]
    try:
        # 11 is fought already, so it comes first: 13 alone is let go of; and turned round
        for ids, kill, want in (({11, 13}, [13], {"clear": True}), ({11, 13}, [11], {"kill": [11]})):
            mine = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 1, "kill": kill}, "x", 0)]
            props = list(mine)
            together(s, ids, mine, props, [])
            assert len(props) == 1 and want.items() <= props[0].action.items(), (kill, [p.action for p in props])
        q = {"id": 2, "ai_orders": 0, "kill_ids": [], "power": {"in_hand": 10}}
        s = {**s, "military": {"squads": [q]}, "werewatch": {"armed": True, "squads": [{"id": 2, "n": 10, "unarmed": 3, "bare": 3, "green": 2, "fit": 2}]}}
        mine = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 2, "kill": [11, 13]}, "x", 0)]
        together(s, {11, 13}, mine, mine, [], True)
        assert len(mine[0].action["kill"]) == 1, mine[0].action
    finally:
        planner_moon.loose_rows = was
    assert "r.fit = r.fit + 1" in src("ai-feat-weres.lua")


@test("review 2, 3: a squad the missions report leaves out guards nothing; one that assembles is as good as away")
def _():
    from planner_missions_base import armed_home, sendable_squads
    row = lambda i, n: {"id": i, "members": n, "power": {"armed": n, "power": 10 * n}, "leader": True}  # noqa: E731
    s = E.fort([])
    s["military"].update(squads=[row(1, 5), row(2, 5)], soldiers=10)
    s["missions"]["squads"] = [{"id": 1, "members": 5, "away": 0}]
    assert armed_home(s) == 5
    s["military"].update(squads=[row(i, 10) for i in (1, 2, 3)], soldiers=30)
    s["missions"]["squads"] = [{"id": i, "members": 10, "away": 0} for i in (1, 2, 3)]
    cfg = {**CFG, "missions_away_share": 1 / 3}
    assert sendable_squads(s, cfg)[1] == 10
    s["missions"]["squads"][0]["controller"] = 9
    assert sendable_squads(s, cfg)[1] == 0, sendable_squads(s, cfg)


@test("review 7, 9: a site somebody took over is free of the old book too; a mission that never leaves is forgotten in time")
def _():
    s, m = E.fort([E.A, E.B]), E.mem()
    t = abs_tick(s)
    s = E.after(s, m, raid=dict(E.FIND, reason="not_offered", offers="EXPLORE", tick=t))
    m.missions_seen.update(unavailable={"raid:4": t, "raid:5": t}, absent={"pillage:4": {"n": 2, "at": t}})
    s["missions"]["raid_sites"]["rows"][0]["owner_id"] = 999
    E.PE.note_turns(E.later(s, 1), m, CFG)
    assert m.missions_seen["unavailable"] == {"raid:5": t} and m.missions_seen["absent"] == {}, m.missions_seen
    b = E.book(m)
    b["setup"]["9"] = ["5", "raid", t]
    s["missions"]["controllers"] = [{"id": 9, "site_id": 5, "goal": "RAID", "away": 0}]
    E.PE.note_turns(E.later(s, 10), m, CFG)
    assert "9" in b["setup"]
    E.PE.note_turns(E.later(s, 40), m, CFG)
    assert "9" not in b["setup"]


@test("lua, review 5, 8: of four healers none is the last; a veteran nobody would have back costs another his leave")
def _():
    import test_110_army_size as A
    head = A.LUA[:A.LUA.index("local K = env.kept_trades()")]
    assert lua_run(head + """
labors.DIAGNOSE, labors.BONE_SETTING, labors.SUTURING = 9, 10, 11
for i = 1, 40 do for l = 9, 11 do units[i].status.labors[l] = true end end
units[9].skills = {SURGERY = 6}; units[10].skills = {DIAGNOSE = 4}; units[11].skills = {SET_BONE = 3}; units[12].skills = {SUTURE = 2}
local K, last = env.trades_read()
assert(K[9] and K[10] and K[11] and K[12] and not (last[9] or last[10] or last[11] or last[12]), 'a guard could not be had')
units[10].skills, units[11].skills, units[12].skills = {}, {}, {}
K, last = env.trades_read()
assert(last[9] and last[5], 'the only healer, the only miner')
env.dfhack.military.addToSquad = function() return false end
local half = env.disband({disband = 100, into = {101}, most = 3})
assert(half.ok and #half.removed == 3 and half.kept == 1 and not half.disbanded, #half.removed)
return 'ok'""", src("ai-army.lua")) == "ok"


@test("lua, review 6: a squad of axes in leather keeps its axes in mail")
def _():
    import test_military as T
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, sq = lua.execute(T.UNIFORM_FAKE, T.module_src("ai-military.lua"))
    lua.execute("""local env = ... ; env.df.uniform_category.weapon = 0 ; env.df.item_type = {WEAPON = 24}
        env.df.global.world = {raws = {itemdefs = {weapons = {[0] = {id = 'ITEM_WEAPON_AXE_BATTLE', subtype = 7}}}}}""", env)
    assert env.set_uniform(32, "leather", False).ok and env.set_uniform_weapon(32, "ITEM_WEAPON_AXE_BATTLE", False).ok
    r = env.set_uniform(32, "metal", False)
    name = env.ai_uniform_names()["32"]
    assert r.ok and r.weapon == "ITEM_WEAPON_AXE_BATTLE" and "metal" in name and "|weapon:ITEM_WEAPON_AXE_BATTLE" in name, (dict(r), name)
    assert sq.positions[1].equipment.uniform[0][0].item_subtype == 7


if __name__ == "__main__":
    finish()
