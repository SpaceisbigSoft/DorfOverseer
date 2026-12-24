"""(0.109 clash) Rules that passed their own tests and cancelled each other, driven together: the plan of
several cycles on a real fort of eleven (the bench's), each order answered as the game would.

    python tests/test_109_clash.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
import harness  # noqa: E402
from harness import finish, make_test, test  # noqa: E402

harness.finish = lambda *a: None
import test_106_weres as W6  # noqa: E402
import test_1073_clash_war as TW  # noqa: E402
from features import f_safety  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan, record, select  # noqa: E402
from replay_states import later  # noqa: E402
from test_109_berserk import need  # noqa: E402

harness.finish = finish
lua_test = make_test(before=need)
COG = {"id": 17424, "name": "Cog"}


def squad(i, armed, n=2):
    q = TW.small([], held=armed, id=i, name=f"S{i}", ai_orders=0, orders=0, members=n)
    q["power"].update(in_hand=armed, soldiers=n)
    return q


def play(squads, threats=(), inside=(), berserk=(), hunted=False, days=8, plan_spot=None):
    """{squad id: its order each day}; how often the game's own look had to send a squad at the berserk one."""
    s = TW.fort("bench", threats, inside, True, berserk)
    s["military"].update(squads=copy.deepcopy(squads), soldiers=sum(q["members"] for q in squads))
    s["civ_alert_ready"], s["civ_alert_shelter"] = True, "ai"
    if hunted:
        s["insane_spared"] = {"watching": True, "mad": [], "berserk": {
            "on": True, "log": [], "rows": [{"id": COG["id"], "state": "hunted", "squads": [q["id"] for q in squads]}]}}
    m, cfg, seen, sent = Memory(), dict(PLANNER_CONFIG), {q["id"]: [] for q in squads}, 0
    m.ai_alert_raised = True
    by = {q["id"]: q for q in s["military"]["squads"]}

    def off(q):
        for k in ("kill_ids", "stationed", "sheltering", "guarding"):
            q.pop(k, None)
        q.update(ai_orders=0, orders=0)
    for day in range(days):
        s = later(s, 1 if day else 0)
        s["wall_time"] = 1_000_000.0 + 15 * day
        for q in by.values():
            if hunted and COG["id"] not in (q.get("kill_ids") or []):       # (lua/ai-berserk.lua, every 25 ticks)
                sent += 1
                kill = q.get("kill_ids") or []
                off(q)
                q.update(kill_ids=[COG["id"], *kill], ai_orders=1, orders=1)
        n = TW.normalize(copy.deepcopy(s))
        ok, _held = select(plan(n, m, cfg)[0], n, m, cfg)
        record([(p, {"ok": True}) for p in ok], n, m)
        for a in (p.action for p in ok):
            for i in [a.get("squad_id"), *(a.get("squads") or [])]:
                if i not in by or a["type"] not in ("squad_orders", "shelter_squads", "guard_gate"):
                    continue
                off(by[i])
                if not a.get("clear"):
                    by[i].update(ai_orders=1, orders=1, **({"kill_ids": a["kill"]} if a.get("kill") else {"guarding": True}
                                 if a["type"] == "guard_gate" else {"stationed": a["station"]} if a.get("station") else {"sheltering": True}))
        for i, q in by.items():
            seen[i].append("K" if q.get("kill_ids") else "S" if q.get("sheltering") else "P" if q.get("stationed")
                           else "G" if q.get("guarding") else "-")
    return {i: "".join(v) for i, v in seen.items()}, sent


GOBLINS = [TW.foe(i) for i in range(3)]
CYCLOPS = [TW.foe(0, name="Cyclops", race="CYCLOPS", size=865285, invader=False, great_danger=True)]


@test("let out of the shelter to eat, a squad has its two days: the few's rule and the unarmed's called it in the next cycle")
def _():
    for armed in (0, 2):
        got = play([squad(300, armed)], GOBLINS)[0][300]
        assert "S--S" in got and "S-S" not in got, (armed, got)          # (old code: SSSS-SSS)


@test("the soldiers the game has at a berserk dwarf stay at him with goblins or a Cyclops in reach (sent home and out again each cycle)")
def _():
    for threats, inside in ((GOBLINS, ()), (GOBLINS[:1], [17900]), (CYCLOPS, ())):
        for armed in (2, 3):
            got, sent = play([squad(300, armed, armed)], threats, inside, [COG], hunted=True)
            assert got[300] == "K" * 8 and sent == 1, (armed, got, sent)            # (old code: sent 8 times)
    got = play([squad(300, 2)], GOBLINS, (), [COG])[0][300]                         # the game's look not running
    assert "KKKKKK" in got, got                                                     # (old code: KSKSKSKS)


@test("only while the game's look is at him: shut in, no soldier reaching him or switched off, the other rules have the squad")
def _():
    p = lambda **a: [TW.Proposal("shelter_squads", a, "x", 0)]  # noqa: E731
    s = {"hazards": {"berserk": [COG]}, "military": {"squads": [{"id": 300}, {"id": 301, "parched": 2}]},
         "insane_spared": {"watching": True, "berserk": {"on": True, "rows": [{"id": COG["id"], "state": "hunted", "squads": [300, 301]}]}}}
    row = s["insane_spared"]["berserk"]["rows"][0]

    def left(props):
        f_safety.keep_hunters(s, props, [])
        return [q.action for q in props]
    assert left(p(type="shelter_squads", squads=[300, 302])) == [{"type": "shelter_squads", "squads": [302]}]
    assert left(p(type="squad_orders", squad_id=300, clear=True)) == []
    assert left(p(type="squad_orders", squad_id=301, clear=True)), "thirsty: out to drink"
    assert left(p(type="squad_orders", squad_id=300, kill=[5]))[0]["kill"] == [COG["id"], 5]
    for state in ("shut", "loose", "seen"):
        row["state"] = state
        assert left(p(type="shelter_squads", squads=[300])) == [{"type": "shelter_squads", "squads": [300]}], state


@test("an unarmed squad shelters under any alarm: beside an armed one, with the enemy held off, with a beast among the dwarves")
def _():
    beast = [dict(COG, changed=True)]
    held = [dict(CYCLOPS[0], can_reach_dwarves=False)]
    for squads, kw in (([squad(300, 3, 3), squad(301, 0)], {"threats": GOBLINS}), ([squad(301, 0)], {"threats": held}),
                       ([squad(301, 0)], {"berserk": beast}), ([squad(300, 3, 3), squad(301, 0)], {"berserk": beast})):
        got = play(squads, days=4, **kw)[0]
        assert "SS" in got[301], (kw, got)                                          # (old code: ----)


@test("the shelter plan with no choke, or one to hold: the unarmed are neither sent out of the shelter nor posted before the beast")
def _():
    import planner_army
    old = planner_army.plan_ready, planner_army.squad_station_spot
    try:
        planner_army.plan_ready = lambda s: True
        for spot in (None, {"x": 1, "y": 2, "z": 3, "why": "a choke"}):
            planner_army.squad_station_spot = lambda *a, _s=spot, **k: _s
            got = play([squad(301, 0)], CYCLOPS, days=4)[0][301]
            assert "SSS" in got and "P" not in got, (spot, got)
    finally:
        planner_army.plan_ready, planner_army.squad_station_spot = old


@lua_test("lua: a miner kept to digging has his labours worked out anew, on and off; one drafted or no miner any more is let go")
def _():
    w = W6.World()
    w.x("""
        G.again = {}
        for i = 2, 5 do G.unit(i, 'Miner', 20 + i) end
        for i, u in pairs(G.cit) do
            u.mood = -1; u.flags4 = {only_do_assigned_jobs = false}; u.status = {labors = {[1] = i >= 2}} end
        E.df.unit_labor = {MINE = 1}
        E.dfhack.units.isAdult = function() return true end
        E.dfhack.units.setAutomaticProfessions = function(u) table.insert(G.again, u.id .. (u.flags4.only_do_assigned_jobs and '+' or '-')) end
        E.reqscript0 = E.reqscript
        E.reqscript = function(n) if n == 'ai-builder' then return {load_projects = function() return {list = {{phase = 'dig'}}} end}
            end return E.reqscript0(n) end""")
    again = lambda: list(w.G.again.values())  # noqa: E731
    keep = lambda: w.x("G.n = E.W.miners_on(2, E.W.VAULT_DO.tick() + 5000)")  # noqa: E731
    keep()
    assert again() == ["2+", "3+"], again()                                         # (old code: none)
    w.G.cit[2].military.squad_id = 7
    w.x("G.cit[3].status.labors[1] = false")                                        # the labour rules took his mining
    keep()
    assert again()[2:] == ["2-", "3-", "4+", "5+"] and w.G.n == 2, again()
    w.G.cit[4].military.squad_id = 7
    w.x("E.W.miners_back(false)")                                                   # not due yet: only the drafted one
    assert again()[6:] == ["4-"], again()
    w.x("E.W.miners_back(true)")
    assert again()[7:] == ["5-"], again()


if __name__ == "__main__":
    finish()
