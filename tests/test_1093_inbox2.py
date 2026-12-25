"""(0.109.3) Four entries of the suggestion inbox nobody had looked into, from the night of
24 Dec 2026 on 0.109.0 (forts A, B, C, F). The lines below are the journals' own.

    python tests/test_1093_inbox2.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import planner_core  # noqa: E402
import planner_mood_help as MH  # noqa: E402
import planner_moods  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG, plan, select  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))

# A 05:55:07, 26 Malachite 253: the two in the same second
A_ASSIGN = {"rule": "assign_weapons", "action": {"type": "assign_weapons", "limit": 10},
            "result": {"ok": True, "assigned": 1, "left": 10}}
A_FIX = {"rule": "gear_fix", "action": {"type": "fix_gear_gaps", "shields": False},
         "reason": "5 soldier place(s) without a weapon (5 fillable): mend the uniforms and hand the gear out",
         "result": {"ok": False, "rejected": True, "error": "nothing to fix (see the report's weapon_gaps_why)"}}


def by_rule(props, rule):
    return [p for p in props if p.rule == rule]


def bare(gaps, exact, **why):
    s = copy.deepcopy(BASE)
    s["military"]["gear"] = {
        "soldiers": 63, "on_duty": 63, "armed": 58, "armored": 63, "helmed": 63, "melee_given": 48,
        "weapon_gaps": gaps, "weapon_gaps_fillable": exact, "weapon_gaps_why": dict({"fillable": gaps}, **why),
        "squads": 4, "squads_with_uniform": 4, "spare_weapons": {"ITEM_WEAPON_AXE_BATTLE": 1}, "spare_crossbows": 0,
        "ranged_armed": 10, "bolts": 500, "spare": {"weapons": 1, "shields": 0}, "bars": {"IRON": 40}, "forges": 1}
    return s


def allowed_of(s, m, cfg=CFG):
    # the free weapon has lain there for days: assign_weapons' own wait is over
    m.gear_spare_since["weapon_gaps"] = planner_core.abs_tick(s) - 10 * 1200
    props, _ = plan(s, m, cfg)
    both = [p for p in props if p.rule in ("assign_weapons", "gear_fix")]
    return both, *select(both, s, m, cfg)


@test("gear_fix: beside assign_weapons in one cycle it waits, its cooldown unspent (A 05:55:07)")
def _():
    n = int(re.match(r"\d+", A_FIX["reason"]).group())
    s, m = bare(n, A_ASSIGN["result"]["assigned"]), Memory()
    both, ok, held = allowed_of(s, m)
    assert {p.rule for p in both} == {"assign_weapons", "gear_fix"}, both
    assert [p.rule for p in ok] == ["assign_weapons"], ok
    assert any(h.startswith("gear_fix:") and "next report" in h for h in held), held
    assert "gear_fix" not in m.last_fired
    # switched off: both, as in the journal
    _, ok, _ = allowed_of(s, Memory(), dict(CFG, gear_one_handout_on=False))
    assert {p.rule for p in ok} == {A_ASSIGN["rule"], A_FIX["rule"]}, ok


@test("gear_fix: with more to mend than the hand-out it goes beside assign_weapons; alone it goes too")
def _():
    s = bare(5, 1, **{"stale on a soldier's list": 2})
    _, ok, _ = allowed_of(s, Memory())
    assert {p.rule for p in ok} == {"assign_weapons", "gear_fix"}, ok
    s, m = bare(5, 1), Memory()
    m.last_fired["assign_weapons"] = planner_core.abs_tick(s) - 1200         # on its cooldown
    _, ok, _ = allowed_of(s, m)
    assert [p.rule for p in ok] == ["gear_fix"], ok


@test("gear_fix: asks for what the hand-out can fill, and the soldiers left bare are said, never hushed (F 03:51:57)")
def _():
    # "11 soldier place(s) without a weapon (11 fillable)", refused: no weapon could be given
    props, notes = plan(bare(11, 0), Memory())
    assert not by_rule(props, "gear_fix"), by_rule(props, "gear_fix")
    assert any(n.startswith("11 soldier(s) without a weapon") for n in notes), notes
    props, notes = plan(bare(11, 2), Memory())
    p = by_rule(props, "gear_fix")
    assert p and p[0].reason.startswith("11 soldier place(s) without a weapon (2 fillable)"), p
    assert any(n.startswith("9 soldier(s) without a weapon") for n in notes), notes


# B 05:30:48-05:54:48, 253: "1 leather, a reserve of 5: one spare tame animal of the 24 to the butcher" -> refused
# "no spare tame animal (three or more of a kind ...)", again at 24, 23 and 28 animals. The kinds are made up
# (the journal has the totals only): four cats, all kept by the AI, which the counts show as nobody's.
def herd(n, spare):
    s = copy.deepcopy(BASE)
    s["orders"] = []
    s["buildings"]["workshops"].update({"Butchers": 1, "Tanners": 1})
    s["others_on_map"]["tame_animals"] = n
    s["herd"] = {"kinds": [{"name": "CAT", "n": n, "f": 3, "m": 1, "kids": n - 4, "protected": 0, "caged": 0}],
                 "marked": 0, "marked_waiting": 0}
    if spare is not None:
        s["herd"]["butcher_spare"] = spare
    return s


def asks(s, m):
    acts: list = []
    return planner_moods._mood_slaughter(s, m, CFG, acts, "its hide") is True and bool(acts)


@test("mood_reserve: no animal asked for while the bridge's own dry run finds none, however the herd's number moves")
def _():
    m = Memory()
    assert [asks(herd(n, False), m) for n in (24, 23, 28)] == [False] * 3
    assert asks(herd(24, True), m) and asks(herd(24, None), m)              # one to spare; an older bridge
    acts: list = []                                                         # a mood's own animal is asked for as before
    assert planner_moods._mood_slaughter(herd(24, False), m, CFG, acts, "its hide",
                                         mood={"name": "Zasit", "unit_id": 16783}) is True and acts


@test("mood_reserve: a refusal for this very herd ends when the dry run finds one (a way to the butcher opened)")
def _():
    m, s = Memory(), herd(24, None)
    p = planner_core.Proposal("mood_reserve", {"type": "slaughter_one", "oldest": True}, "", 1)
    MH.note_mood_help(p, {"ok": False, "rejected": True, "error": "no spare tame animal (three or more of a kind, "
                          "adult, no pet or war animal)"}, s, m, planner_core.abs_tick(s))
    assert not asks(s, m) and asks(herd(24, True), m)


# --- the bridge's side

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

# n citizens fit for the squad, the first the keenest and the only farmer
FILL = r"""
local src, n = ...
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-military', 't', env))()
local added = {}
local function vec(t) return setmetatable(t, {__len = function(v) local k = 0
    while rawget(v, k) ~= nil do k = k + 1 end return k end}) end
local function zl(...) local t = {}; for i, v in ipairs({...}) do t[i - 1] = v end return vec(t) end
local citizens = {}
for i = 1, n do
    citizens[i] = {id = i, military = {squad_id = -1}, relationship_ids = {Mother = -1}, occupations = zl(),
        status = {labors = {[1] = i == 1}, current_soul = {skills = zl(),
                  personality = {needs = zl({id = 5, focus_level = i == 1 and -20000 or 0})}}}}
end
local free = {occupant = -1}
local sq = {id = 202, orders = zl(), positions = zl({occupant = 99}, free, {occupant = -1}, {occupant = -1})}
env.ipairs = function(t)
    if getmetatable(t) then return function(v, i) i = i + 1; if rawget(v, i) ~= nil then return i, v[i] end end, t, -1 end
    return ipairs(t)
end
env.df = {squad = {find = function(id) return id == 202 and sq or nil end}, job_skill = {}, unit_labor = {PLANT = 1},
    need_type = {[5] = 'MartialTraining'},
    global = {plotinfo = {group_id = 1}}, historical_entity = {find = function() return {squads = zl(202)} end}}
env.dfhack = {units = {getCitizens = function() return citizens end, isAdult = function() return true end,
        isBaby = function() return false end, getNoblePositions = function() return {} end,
        getStressCategory = function() return 4 end, getReadableName = function(u) return 'd' .. u.id end},
    military = {addToSquad = function(id) table.insert(added, id); return true end}}
return env, added
"""


def fill_env(n):
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, added = lua.execute(FILL, module_src("ai-military.lua"), n)
    return lua, env, added


if LuaRuntime is None:
    print("SKIPPED: the bridge's half needs the lupa package (pip install lupa)")
else:
    @test("squad_fill: the last farmer first in line gives his turn to the next (C 07:33:00, 14 candidates, 8 to avoid)")
    def _():
        lua, env, added = fill_env(14)
        r = env.fill(202, 1, env.tostring, lua.table_from({i: True for i in range(2, 10)}))
        assert r.ok and list(added.values()) == [10], (dict(r), list(added.values()))
        assert r.kept_last_hands == 1
        r = env.fill(202, 3, env.tostring, lua.table_from({}))
        assert len(list(added.values())) == 4, list(added.values())          # never more than asked for

    @test("squad_fill: one left and he the last farmer: not in the report's pool, so the brain doesn't ask (C 04:28:03)")
    def _():
        _, env, added = fill_env(1)
        r = env.fill(202, 1, env.tostring)
        assert not r.ok and "1 candidate(s), 1 tried" in r.error and "1 kept as the last farmer" in r.error, dict(r)
        assert len(env.draft_pool_ids()) == 0
        assert list(fill_env(3)[1].draft_pool_ids().values()) == [2, 3]


@test("the herd section: butcher_spare is slaughter_one's own dry run, unknown while an animal waits for the butcher")
def _():
    src = (ROOT / "lua" / "ai-bridge-sections.lua").read_text(encoding="utf-8")
    body = re.search(r"\n    herd = (function\(\).*?\n    end\) end),\n", src, re.S).group(1)
    if LuaRuntime is None:
        assert "act_slaughter_one({type = 'slaughter_one', oldest = true, dry_run = true})" in body
        return
    lua = LuaRuntime(unpack_returned_tuples=True)
    run = lua.execute("""
        ASKED = 0
        function safe(f) return f() end
        function reqscript() return {upkeep = function() end, report = function() return {tame = 24} end} end
        function act_slaughter_one(a) assert(a.dry_run == true and not a.mood); ASKED = ASKED + 1; return ANSWER end
        local herd = """ + body + """
        return function(ok, waiting) ANSWER = {ok = ok, waiting = waiting}; return herd() end""")
    assert run(True).butcher_spare is True and run(False).butcher_spare is False
    assert run(False, True).butcher_spare is None and lua.globals().ASKED == 3
    lua.execute("act_slaughter_one = nil")
    assert run(True).tame == 24                      # the section stands without it


if __name__ == "__main__":
    finish()
