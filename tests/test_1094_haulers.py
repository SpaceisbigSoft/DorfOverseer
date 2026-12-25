"""(0.109.4) The key workers' relief from hauling, which never ran in any fort:
DF ships six more work details at "everybody" beside the Haulers, and each was
read as the player's (`via` yours, blocked by "Stonecutters"). Fort A's report
of 3 Moonstone 257 (0.109.3) and the work details of its save of 24 Dec 2026,
in the fake fort of test_r41_hauling.

    python tests/test_1094_haulers.py
"""

from __future__ import annotations

import copy

from harness import test, finish, need_lua
import test_r41_hauling as R
from test_r41_hauling import T, py, labors, HAULS, CFG, BASE, PH

# fort A's save, as the game keeps them: (name, mode, icon); every one with DF's own "default" mark
DETAILS = [("Miners", "OnlySelectedDoesThis", "MINERS", ["MINE"]),
           ("Planters", "OnlySelectedDoesThis", "PLANTERS", ["PLANT"]),       # (narrowed by the AI)
           ("Stonecutters", "EverybodyDoesThis", "STONECUTTERS", ["MASON"]),
           ("Engravers", "EverybodyDoesThis", "ENGRAVERS", ["ENGRAVE"]),
           ("Haulers", "EverybodyDoesThis", "HAULERS", HAULS),
           ("Orderlies", "EverybodyDoesThis", "ORDERLIES", ["SUTURING"]),
           ("Siege operators", "EverybodyDoesThis", "SIEGE_OPERATORS", ["SIEGEOPERATE"])]
# the 12 key workers the report lists, all "yours", blocked by Stonecutters
KEY = {16784: "CHIEF_MEDICAL_DWARF", 17416: 5, 17417: 6, 17419: 4, 17660: 0, 17616: "MANAGER", 17655: "BROKER",
       17549: 1, 17689: 1, 17059: None, 17598: None, 17618: None}


def fort_a(details=DETAILS, others=13, idle=6):
    """31 civilians, 25 of them hauling (12 key), 6 idle, 6 specialists, 145 haul jobs waiting."""
    need_lua()
    lua, env, w = R.world()
    lua.execute("""local env, W = ...
        local function add(t, names, at) for i, n in ipairs(names) do t[n] = at + i; t[at + i] = n end end
        add(env.df.work_detail_icon_type, {'PLANTERS', 'STONECUTTERS', 'ENGRAVERS', 'PLANT_GATHERERS', 'ORDERLIES',
                                           'SIEGE_OPERATORS', 'WOODCUTTERS'}, 30)
        add(env.df.unit_labor, {'ENGRAVE', 'SUTURING', 'SIEGEOPERATE'}, 40)
        for _, n in ipairs{'ENGRAVE', 'SUTURING', 'SIEGEOPERATE'} do W.LAB[n] = env.df.unit_labor[n] end
        add(env.df.occupation_type, {'DIAGNOSTICIAN', 'SURGEON', 'BONE_DOCTOR'}, 3)""", env, w)
    det = {}
    for name, mode, icon, labs, *mine in details:
        det[name] = w.detail(T(lua, {"name": name, "mode": mode, "icon": icon, "labors": labs, "game": not mine}))
    for i, post in KEY.items():
        d = {"id": i, "busy": True, "direct": ["DIAGNOSE"] if isinstance(post, int) else []}
        if isinstance(post, int):
            d["posts"] = [post]
        elif post:
            d["offices"] = [post]
        else:
            d["skills"] = [["MASONRY", 16]]
        w.unit(T(lua, d))
    for i in range(others):
        w.unit(T(lua, {"id": 20000 + i, "busy": i >= idle}))
    for i in range(6):
        w.unit(T(lua, {"id": 21000 + i, "busy": True, "specialist": True}))
    for i in range(145):
        w.job(T(lua, {"item": {"id": 500 + i, "kind": "BAR"}}))
    return lua, env, w, det


def rule(env, cfg=CFG, memory=None):
    s = copy.deepcopy(BASE)
    s["hauling"] = py(env.report())
    props, notes = [], []
    PH._hauling_labor_rule(s, cfg, 105, props, notes, memory)
    return props, notes


@test("fort A's real case: DF's own 'everybody' details are not the player's: key workers relieved by the rule, "
      "their hauling labours alone off, no mark, no detail changed")
def _():
    lua, env, w, det = fort_a()
    h = py(env.report())["haulers"]
    assert (h["civilians"], h["any"], h["idle_any"], h["player_specialists"]) == (31, 25, 6, 6), h
    assert h["relievable"] == 12 and not h.get("blocked"), h
    assert {x["via"] for x in h["specialists"]} == {"light"}, h
    props, notes = rule(env)
    assert [p.rule for p in props] == ["hauling_relieve"] and notes == [], (props, notes)
    r = py(env.relieve_haulers(props[0].action["count"], False, False))
    assert r["ok"] and len(r["relieved"]) == 2 and "chief medical dwarf" in r["relieved"][0], r
    u = env.df.unit.find(16784)
    assert labors(env, u) == [] and u.flags4.only_do_assigned_jobs is False
    surgeon = env.df.unit.find(17416)
    lab = env.df.unit_labor
    assert labors(env, surgeon) == [] and surgeon.status.labors[lab.DIAGNOSE] and surgeon.status.labors[lab.SUTURING]
    assert all(R.n(lua, d.assigned_units) == 0 for d in det.values())


@test("the fort keeps its haulers: the rule stops at the most a backlog can want (18 of 31) and the margin, and "
      "then nothing is given back however long the backlog")
def _():
    lua, env, w, det = fort_a()
    for _i in range(12):
        props, _n = rule(env)
        if not props:
            break
        assert [p.rule for p in props] == ["hauling_relieve"], props
        env.relieve_haulers(props[0].action["count"], False, False)
    h = py(env.report())["haulers"]
    assert h["any"] == 20 and h["relieved"] == 5 and h["light"] == 5, h
    # the four doctors and the chief medical dwarf went first
    assert all(labors(env, env.df.unit.find(i)) == [] for i in (16784, 17416, 17417, 17419, 17660))
    for u in range(6):                                     # nobody idle, the jobs days old: stalled
        env.df.unit.find(20000 + u).job.current_job = T(lua, {})
    env.df["global"].cur_year_tick = 5 * 1200
    assert rule(env)[0] == [], rule(env)
    # seven dwarves: one relieved at most
    s = copy.deepcopy(BASE)
    s["hauling"] = R.section(civilians=7, any_=7, waiting=9, relievable=4)
    props = []
    PH._hauling_labor_rule(s, CFG, 7, props, [])
    assert [p.action["count"] for p in props] == [1], props


@test("DF gives the labours back when it works them out anew: off again at the next report; a soldier, one you "
      "mark or put on a hauling detail, or a Haulers detail no longer at everybody ends it")
def _():
    lua, env, w, det = fort_a()
    env.relieve_haulers(5, False, False)
    ids = (16784, 17416, 17417, 17419, 17660)
    w.recompute_all()
    assert labors(env, env.df.unit.find(17416)) == sorted(HAULS)
    h = py(env.report())["haulers"]
    assert h["light"] == 5 and all(labors(env, env.df.unit.find(i)) == [] for i in ids), h
    env.df.unit.find(17417).military.squad_id = 3
    env.df.unit.find(17419).flags4.only_do_assigned_jobs = True
    w.detail(T(lua, {"name": "Stone crew", "icon": "CUSTOM_1", "labors": ["HAUL_STONE"], "members": [17660]}))
    h = py(env.report())["haulers"]
    assert h["light"] == 2, h
    assert labors(env, env.df.unit.find(17417)) == sorted(HAULS)
    assert sorted(labors(env, env.df.unit.find(17660))) == sorted(HAULS)
    assert {x["id"]: x["via"] for x in h["specialists"]}[17660] == "yours", h
    det["Haulers"].flags.mode = env.df.work_detail_mode.OnlySelectedDoesThis
    env.report()
    assert list(w.site["ai-overseer/hauling"].off.keys()) == []


@test("what the player really changed stays his: his own detail at everybody, or one DF ships 'only selected' "
      "(Woodcutters) at everybody, still stands in the way; so does an unknown one")
def _():
    for extra in (("Everyone cuts", "EverybodyDoesThis", "STONECUTTERS", ["MASON"], "mine"),
                  ("Woodcutters", "EverybodyDoesThis", "WOODCUTTERS", ["MINE"]),
                  ("Something new", "EverybodyDoesThis", "NONE", ["MINE"])):
        lua, env, w, det = fort_a(DETAILS + [extra])
        h = py(env.report())["haulers"]
        assert h["relievable"] == 0 and h["blocked"] == 12 and h["blocked_by"] == extra[0], (extra, h)
        assert not py(env.relieve_haulers(5, False, False))["ok"]


@test("given back: no longer key first, by the rule; switched off (hauling_relieve_on): none relieved, the lightly "
      "relieved given it back; a dry run changes nothing")
def _():
    lua, env, w, det = fort_a()
    r = py(env.relieve_haulers(2, False, True))
    assert r["ok"] and labors(env, env.df.unit.find(16784)) == sorted(HAULS) and env.report().haulers.light is None
    env.relieve_haulers(2, False, False)
    env.df.unit.find(16784).nobles = T(lua, [])            # the office went to another
    props, _n = rule(env)
    assert props[0].rule == "hauling_back" and props[0].action["count"] == 1, props
    r = py(env.relieve_haulers(1, True, False))
    assert r["back"] == ["Urist 16784"] and labors(env, env.df.unit.find(16784)) == sorted(HAULS), r
    off = {**CFG, "hauling_relieve_on": False}
    props, _n = rule(env, off)
    assert [p.action for p in props] == [{"type": "relieve_haulers", "count": 1, "back": True, "light": True}], props
    assert py(env.relieve_haulers(1, True, False, None, False, True))["ok"]
    assert rule(env, off)[0] == [] and py(env.report())["haulers"].get("light") is None


@test("the AI halted: a report writes no labour (the game is the player's), nor forgets whom it relieved; resumed, "
      "it goes on")
def _():
    lua, env, w, det = fort_a()
    env.relieve_haulers(2, False, False)
    lua.execute("""local env = ...
        local was = env.reqscript
        env.HALT = true
        env.reqscript = function(n)
            if n == 'ai-status' then return {is_halted = function() return env.HALT end} end
            return was(n)
        end""", env)
    u = env.df.unit.find(16784)
    w.recompute_all()
    assert labors(env, u) == sorted(HAULS)
    h = py(env.report())["haulers"]
    assert labors(env, u) == sorted(HAULS) and h["light"] == 2, h
    env.HALT = False
    env.report()
    assert labors(env, u) == []


if __name__ == "__main__":
    finish()
