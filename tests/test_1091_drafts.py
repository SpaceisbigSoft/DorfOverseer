"""(0.109.1 drafts) Nobody drafted into a fight, the raid's soldiers counted, a
changed were no berserk citizen (brain/planner_draft_fight.py; the night of 24 Dec).

    python tests/test_1091_drafts.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_draft_fight as DF  # noqa: E402
import planner_tantrums as PT  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from planner_military import soldiers_wanted  # noqa: E402

PLANNER_CONFIG["gear_afford_on"] = False       # (0.110 1.8) the pace and the cap of before; the new ones: test_110_army_size
CFG = dict(PLANNER_CONFIG)
DAY = 1200
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))


def squad(sid, n, held=None, **kw):
    return dict({"id": sid, "name": f"Squad {sid}", "members": n, "size": 10, "leader": True, "uniform": True,
                 "routine": "Staggered training", "orders": 0, "ai_orders": 0,
                 "power": {"power": 20.0 * n, "armed": n, "in_hand": n if held is None else held,
                           "weapons": {"axe": n if held is None else held}}}, **kw)


def fort(squads, total=105, adults=101, away=0, threats=()):
    """The War-hold: Militarism 150 (Extreme) asks 65% of the citizens."""
    s = copy.deepcopy(BASE)
    s["settings"]["traits"] = {"militarism": 150}
    s["dwarves"].update(total=total, adults=adults, idle_adults=0)
    s["needs"] = {"needs": {}, "stressed": []}
    s["others_on_map"]["threats"] = list(threats)
    s["others_on_map"]["threats_that_can_reach_dwarves"] = sum(1 for t in threats if t.get("can_reach_dwarves"))
    s["military"]["squads"] = copy.deepcopy(squads)
    s["military"]["soldiers"] = sum(q["members"] for q in squads)
    s["military"]["gear"] = {}
    s["missions"] = {"squads": [{"id": q["id"], "members": q["members"], "away": q["members"] if i < away else 0}
                                for i, q in enumerate(squads)]}
    return normalize(s)


GOBLIN = {"id": 77, "name": "Ngokang, Goblin", "invader": True, "can_reach_dwarves": True, "size": 60000,
          "distance_to_nearest_dwarf": 12, "layer": "surface"}
SPARROW = {"id": 78, "name": "Agitated Giant Sparrow", "animal": True, "agitated": True, "flier": True,
           "can_reach_dwarves": None, "distance_to_nearest_dwarf": 9, "size": 9000, "layer": "surface"}


def by(p, rule):
    return [x for x in p if x.rule == rule]


def seven(last=5):
    return [squad(200 + i, 10) for i in range(6)] + [squad(206, last)]


@test("A: 20 of 66 away on a raid: no trim (it was '66 soldiers, the fort wants 52'); the same number wanted home or away")
def _():
    sq = seven(6)
    home, out = fort(sq), fort(sq, total=85, adults=81, away=2)
    assert soldiers_wanted(out, 85, CFG) == soldiers_wanted(home, 105, CFG) >= 66, soldiers_wanted(out, 85, CFG)
    assert not by(plan(out, Memory())[0], "squad_trim")
    # 105 citizens, none away, truly over the wanted number: still trimmed
    many = [squad(200 + i, 10) for i in range(9)]
    assert by(plan(fort(many), Memory())[0], "squad_trim")
    # the missions unread: who is away isn't known: no trim
    s = fort(many)
    s.setdefault("_errors", {})["missions"] = "x"
    assert not by(plan(s, Memory())[0], "squad_trim")


@test("F 05:40: enemy in reach: no fill, no new squad, said; quiet: the fill as before")
def _():
    s = fort(seven())
    assert by(plan(s, Memory())[0], "squad_fill")
    p, notes = plan(fort(seven(), threats=[GOBLIN]), Memory())[:2]
    assert not by(p, "squad_fill") and not by(p, "squad_make"), [x.reason for x in p]
    assert any("nobody is drafted while 1 enemy(s) can reach" in n for n in notes), notes
    full = [squad(200 + i, 10) for i in range(6)]
    assert by(plan(fort(full), Memory())[0], "squad_make")
    assert not by(plan(fort(full, threats=[GOBLIN]), Memory())[0], "squad_make")


@test("off by its switch; an agitated flier near holds it, one far off does not")
def _():
    off = dict(CFG, gear_draft_hold_on=False)
    assert DF.draft_hold(fort(seven(), threats=[GOBLIN]), None, off, 65) == ""
    assert DF.draft_hold(fort(seven(), threats=[SPARROW]), None, CFG, 65)
    assert not DF.draft_hold(fort(seven(), threats=[dict(SPARROW, distance_to_nearest_dwarf=80)]), None, CFG, 65)


@test("below the guard of 3 the draft goes on, but never into the squad sent to kill")
def _():
    s = fort([squad(200, 2)], threats=[GOBLIN])
    assert DF.draft_hold(s, None, CFG, 2) == ""
    assert by(plan(fort([squad(200, 2)], threats=[SPARROW]), Memory())[0], "squad_fill")
    out = squad(200, 2, ai_orders=1, orders=1, kill_ids=[77])
    p, notes = plan(fort([out], threats=[GOBLIN]), Memory())[:2]
    assert not by(p, "squad_fill") and not by(p, "squad_make"), [x.reason for x in p]
    assert any("out to kill" in n for n in notes), notes


@test("out_ids: a kill order standing or given this cycle, a hunt; not a station")
def _():
    sq = [squad(1, 5, kill_ids=[9], ai_orders=1), squad(2, 5), squad(3, 5), squad(4, 5), squad(5, 5)]
    ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 2, "kill": [9]}, "", 0),
          Proposal("hunt", {"type": "hunt_send", "squad_ids": [3], "target_id": 9}, "", 3),
          Proposal("squad_attack", {"type": "squad_station", "squad_id": 4}, "", 0),
          Proposal("squad_recall", {"type": "squad_orders", "squad_id": 5, "clear": True}, "", 0)]
    assert DF.out_ids(CFG, sq, ps) == {1, 2, 3}
    assert DF.out_ids(dict(CFG, gear_draft_hold_on=False), sq, ps) == set()


@test("the hold lasts a day after the danger, and a danger camped for a month no longer holds it")
def _():
    m = Memory()
    s, quiet = fort(seven(), threats=[GOBLIN]), fort(seven())
    DF.note_hold(s, m, CFG)
    quiet["date"]["tick"] = s["date"]["tick"] + 600
    DF.note_hold(quiet, m, CFG)
    assert "a moment ago" in DF.draft_hold(quiet, m, CFG, 65)
    quiet["date"]["tick"] += DAY
    DF.note_hold(quiet, m, CFG)
    assert DF.draft_hold(quiet, m, CFG, 65) == ""
    m = Memory()
    t0 = s["date"]["tick"]
    for d in range(29):
        s["date"]["tick"] = t0 + d * DAY
        DF.note_hold(s, m, CFG)
        held = DF.draft_hold(s, m, CFG, 65)
        assert bool(held) == (d < 28), (d, held)


@test("the drafted without a weapon stay inside when their squad is sent; no draft lately: the order as it was")
def _():
    import planner_muster
    real, planner_muster._spot = planner_muster._spot, lambda *a: {"x": 1, "y": 2, "z": 3}
    try:
        s, m = fort([squad(205, 9, held=6)]), Memory()

        def run(mem, cfg=CFG):
            p = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 205, "kill": [77]}, "", 0)]
            DF.fresh_stay(s, mem, cfg, s["military"]["squads"], p)
            return p[0].action.get("stay_at")
        assert run(m) is None
        m.drafted = {"17306": abs_tick(s) - 100}
        assert run(m) == {"x": 1, "y": 2, "z": 3}
        assert run(m, dict(CFG, gear_draft_unarmed_stay_on=False)) is None
        m.drafted = {"17306": abs_tick(s) - 40 * DAY}
        assert run(m) is None
    finally:
        planner_muster._spot = real


@test("a changed were of the fort's own is no berserk citizen: one run once it is over, not one a cycle; a berserk one counts")
def _():
    s, m = fort(seven()), Memory()
    s["hazards"] = {"berserk": [{"id": 5, "name": "Led, Weregiraffe Planter", "changed": True}]}
    t0 = s["date"]["tick"]
    for i in range(4):
        s["date"]["tick"] = t0 + i * DAY
        PT.note_tantrum_book(s, m, [])
        assert PT.mind_break_why(s, m, CFG) is None
    s["hazards"] = {"berserk": []}
    s["date"]["tick"] += DAY
    PT.note_tantrum_book(s, m, [])
    assert "own form" in PT.mind_break_why(s, m, CFG)
    s["date"]["tick"] += DAY
    PT.note_tantrum_book(s, m, [])
    assert PT.mind_break_why(s, m, CFG) is None
    s["hazards"] = {"berserk": [{"id": 5, "changed": True}, {"id": 6, "name": "Sakzul"}]}
    assert PT.mind_break_why(s, m, CFG) == "a citizen gone berserk"


# --- War-hold at 124 (the owner, 24 Dec) -------------------------------------------------------

def goblin_haunted():
    m = Memory()
    m.culture = {"quirks": {"goblin_haunted": {"why": "at war with 1 goblin civilisation(s)", "year": 251}}, "sieges": 0}
    return m


def at(militarism, squads, **kw):
    s = fort(squads, **kw)
    s["settings"]["traits"] = {"militarism": militarism}
    return s


@test("124: 52 in 100 at a Goblin-haunted War-hold (its quarter made it 66); a fort at 0 keeps the quarter")
def _():
    sq = seven(6)
    t = by(plan(at(124, sq, total=100, adults=96), goblin_haunted())[0], "squad_trim")
    assert t and "66 soldiers, the fort wants 52" in t[0].reason, [x.reason for x in t]
    few = [squad(1, 10), squad(2, 1)]
    p, notes = plan(at(0, few, total=100, adults=96), goblin_haunted())[:2]
    assert not by(p, "squad_trim") and any("the fort wants 12" in x.reason for x in by(p, "squad_fill")), notes


@test("the trim takes the least skilled, no veteran, no crossbow squad in a warlike fort; a peaceful one as before")
def _():
    t = by(plan(at(124, seven(6), total=100, adults=96), Memory())[0], "squad_trim")
    assert t[0].action.get("veterans_stay") is True and "veterans" in t[0].reason, t
    t = by(plan(at(0, seven(6), total=100, adults=96), Memory())[0], "squad_trim")
    assert t and "veterans_stay" not in t[0].action, t


@test("70 to 52: never more than 4 in 84 days, no draft meanwhile, over the season's pause down to 3 over")
def _():
    from planner_record import record
    from planner_squad_trim import note_slider
    n, m, gone, day = 70, Memory(), [], 0
    base = at(124, seven(), total=100, adults=96)
    t0 = base["date"]["year"] * 336 * DAY + base["date"]["tick"]
    while day < 700:
        sq = [squad(200 + i, 10) for i in range(n // 10)] + ([squad(209, n % 10)] if n % 10 else [])
        s = at(124, sq, total=100, adults=96)
        s["date"]["year"], s["date"]["tick"] = divmod(t0 + day * DAY, 336 * DAY)
        note_slider(s, m)
        p = plan(s, m)[0]
        assert not by(p, "squad_fill") and not by(p, "squad_make"), (day, n)
        for x in by(p, "squad_trim"):
            c = x.action["count"]
            record([(x, {"ok": True, "removed": [{"unit_id": 9000 + len(gone) + i} for i in range(c)]})], s, m)
            gone += [day] * c
            n -= c
        day += 2
    print("   trim days", gone)
    assert n in (52, 53, 54, 55), (n, gone)
    assert all(sum(1 for d in gone if a <= d < a + 84) <= 4 for a in gone), gone
    assert 250 <= gone[-1] <= 420, gone


@test("the slider lowered begins the trim under the usual margin (C: 69 for 56); not lowered: the margin stands")
def _():
    from planner_gear_state import gear_mem
    from planner_squad_trim import note_slider
    s, m = at(124, seven(9), total=106, adults=104), Memory()
    gear_mem(m)["slider"] = {"mil": 124, "lowered": None}
    assert not by(plan(s, m)[0], "squad_trim")
    gear_mem(m)["slider"] = {"mil": 150, "lowered": None}
    note_slider(s, m)
    assert by(plan(s, m)[0], "squad_trim")
    assert not by(plan(at(124, seven(9), total=106, adults=104, threats=[GOBLIN]), m)[0], "squad_trim")


@test("preset_upgrade: asked once a process of a War-hold, said and journaled; another preset never; an error: asked again")
def _():
    import preset_upgrade as PU
    PU.ASKED.clear(), PU.MOVED.clear()
    said, wrote, acts = [], [], []

    class B:
        answer = {"ok": True, "upgrade": {"done": True, "was": 150, "now": 124},
                  "settings": {"preset": "War-hold", "traits": {"militarism": 124}}}

        def act(self, a):
            acts.append(a)
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer
    b = B()

    def go(s, key="w#1"):
        PU.run(b, s, key, True, said.append, wrote.append)
        return s
    go({"settings": {"preset": "Monastery", "traits": {"militarism": 150}}})
    assert not acts
    b.answer = RuntimeError("x")
    old = {"settings": {"preset": "War-hold", "traits": {"militarism": 150}}}
    go(copy.deepcopy(old))
    b.answer = B.answer
    s = go(copy.deepcopy(old))
    assert s["settings"]["traits"]["militarism"] == 124 and len(acts) == 2 and wrote[0]["was"] == 150, (acts, wrote)
    assert "150 -> 124" in said[-1]
    go(s)
    assert len(acts) == 2
    b.answer = {"ok": True, "upgrade": {"done": False}}
    go(copy.deepcopy(old)), go(copy.deepcopy(old))          # an older save loaded: once more, then left
    assert len(acts) == 3


@test("Lua trim(veterans): no crossbow squad, no veteran, the least skilled before the unhappiest")
def _():
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        from harness import skip
        return skip("needs lupa")
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    ids = lua.execute(r"""
    local src = ...
    local env = setmetatable({}, {__index = _G})
    assert(load(src, 'ai-military', 't', env))()
    local function zl(...) local t = {}; for i, v in ipairs({...}) do t[i - 1] = v end
        return setmetatable(t, {__len = function(v) local n = 0
            while rawget(v, n) ~= nil do n = n + 1 end return n end}) end
    env.ipairs = function(t)
        if getmetatable(t) then return function(v, i) i = i + 1; if rawget(v, i) ~= nil then return i, v[i] end end, t, -1 end
        return ipairs(t)
    end
    local units = {}
    local function man(id, axe, stress)
        units[id] = {id = id, stress = stress, axe = axe, status = {current_soul = {personality = {needs = zl()},
            skills = axe > 0 and zl({id = 1, rating = axe}) or zl()}}}
        return {occupant = id}
    end
    -- squad 1: leader 10; 11 a veteran and miserable; 12 some skill, miserable; 13 none, content; squad 2: crossbows
    local sq = {[1] = {id = 1, orders = zl(), positions = zl(man(10, 9, 5), man(11, 12, 0), man(12, 3, 0), man(13, 0, 5))},
                [2] = {id = 2, orders = zl(), positions = zl(man(20, 0, 5), man(21, 0, 0))}}
    env.df = {squad = {find = function(i) return sq[i] end}, unit = {find = function(i) return units[i] end},
        historical_figure = {find = function(i) return units[i] and {unit_id = i} end},
        job_skill = {[1] = 'AXE', AXE = 1}, need_type = {},
        global = {plotinfo = {group_id = 1}}, historical_entity = {find = function() return {squads = zl(1, 2)} end}}
    env.dfhack = {units = {isCitizen = function() return true end, isDead = function() return false end,
            getNominalSkill = function(u) return u.axe end,
            getStressCategory = function(u) return u.stress end, getReadableName = function(u) return 'd' .. u.id end},
        military = {removeFromSquad = function() return true end}}
    env.skilled_soldiers = function() return {10, 11} end
    env.squad_is_ranged = function(s) return s.id == 2 end
    env.ai_uniforms = function() return {} end
    local r = env.trim(5, true, tostring, true)
    local out = {}
    for _, x in ipairs(r.removed or {r.error}) do table.insert(out, tostring(x.unit_id or x)) end
    r = env.trim(5, true, tostring)
    for _, x in ipairs(r.removed or {r.error}) do table.insert(out, 'old ' .. tostring(x.unit_id or x)) end
    return table.concat(out, ',')
    """, module_src("ai-military.lua"))
    new = [x for x in ids.split(",") if not x.startswith("old")]
    assert new == ["13", "12"], ids
    assert "old 21" in ids and "old 11" in ids, ids


if __name__ == "__main__":
    raise SystemExit(finish())
