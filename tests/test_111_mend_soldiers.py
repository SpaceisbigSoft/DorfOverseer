"""(0.111) Faults an outside reader found in the soldiers' files, each checked in the code first (plan/review/soldiers.md).

    python tests/test_111_mend_soldiers.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

_keep, harness.finish = list(harness.RESULTS), lambda: None
import test_111_oldforts_years as OY  # noqa: E402
import test_111_soldiers_life as SL  # noqa: E402
import test_111_world_heirs as WH  # noqa: E402
import test_military as TM  # noqa: E402
harness.finish = finish
harness.RESULTS[:] = _keep
import planner_bench_crew as BC  # noqa: E402
import planner_farms as PF  # noqa: E402
import planner_heirs as HE  # noqa: E402
import planner_infection as PI  # noqa: E402
import planner_squad_life as L  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402
from planner_core import TICKS_PER_DAY, abs_tick  # noqa: E402


@test("a squad nobody is in gets no captain once the others are full either; one that has lost its own among its men does")
def _():
    full = SL.fort(0, {i: 10 for i in SL.MEN})
    assert L.captain_due(full, PLANNER_CONFIG, {"vacant_squad": 1, "vacant_empty": 1}) == 0
    assert L.captain_due(full, PLANNER_CONFIG, {"vacant_squad": 2, "vacant_empty": 1}) == 1


@test("the share: a squad with the player's own number, or no order to train now, does not keep the others waiting")
def _():
    s = SL.fort()
    rows = s["soldiers"]["squads"]
    rows[0]["train"] = 4                              # the player's
    rows[1].pop("train")                              # off duty
    rows[2].update(train=6, share=6)                  # done
    p = SL.run(L.share_rule, s, gear_life_share_on=True)[0]
    assert [x.action["squad_id"] for x in p] == [rows[3]["id"]], p
    rows[0].update(share=6)                           # changed by the player after the AI: his, with the switch off too
    p = SL.run(L.share_rule, s)[0]
    assert [x.action for x in p] == [{"type": "squad_share", "squad_id": rows[2]["id"], "full": True}], p


@test("alone in the world: a third at the bench, as many as `missing` asks for; else two; back to two after it")
def _():
    s = WH.fort(trades={"smith": [(12, None), (5, None)]})
    s["bench_crew"] = {"want": {t: 0 for t in BC.TRADES}, "members": []}
    s["orders"] = [{"jobs": {"labor": "FORGE_ARMOR", "n": 2, "working": 1}}]
    s["labor"]["waiting"] = []
    s["dwarves"].update(total=99, adults=95, in_squads=30)
    m = Memory()
    m.ext["homeland"] = {"state": "silent"}
    HE.note_cycle(s, m, WH.CFG)
    assert BC.crew_wanted(s, m, WH.CFG)["smith"] == 3
    s["bench_crew"]["want"]["smith"] = 3
    m.ext["homeland"] = {}
    assert BC.crew_wanted(s, m, WH.CFG)["smith"] == 2
    m.ext["heirs"]["want"] = {}
    assert BC.crew_wanted(s, m, WH.CFG)["smith"] == 2


@test("old infections taken out of the counts they were in: one DF treats was never among the untreated")
def _():
    m = OY.mem()

    def two(d):
        s = OY.infected(d)
        inf = s["infection"]
        inf["worst"][0]["asked"] = True                   # Rith: DF asks his treatment
        inf["worst"][1].update(diagnosed=True)
        inf["worst"][2].update(patient=True)
        inf["bed"]["who"] = []
        inf.update(infected=5, untreated=4, not_patients=3, chronic=2)
        return s
    for d in range(1, 60, 4):
        PI.note(two(d), m, OY.CFG, abs_tick(two(d)))
    notes = OY.care(two(57), m)[1]
    text = next(n for n in notes if "citizens have infected" in n)
    assert text.startswith("2 citizens") and ", 2 with no treatment asked" in text, text
    assert "; 2 of them DF doesn't count as patients (1 with every" in text, text


@test("leisure by the worst need: a squad of one whose turn is older does not go before a full one")
def _():
    import planner_off_duty as OD
    s = SL.fort()
    s["society"]["recreation"]["squads"] = {}
    s["needs"]["needs"] = {"MakeMerry": {"badly_soldiers": 30}}
    m = SL.mem()
    now = abs_tick(s)
    m.war_leisure = {str(i): now - 100 * TICKS_PER_DAY for i in SL.MEN if i != 201}
    need = OD.worst_need(s)
    assert need[1] > 0, need
    got = SL.leisure(s, m)
    assert got and got[0] not in (201, 216), got


@test("kitchen: with guests the ban lifts by the same mouths as the drink's target")
def _():
    s = {"dwarves": {"total": 100}, "stocks": {"drink": 450, "prepared_meals": 100}, "supplies": {}, "petitions": {"residents_n": 25}}
    m = Memory()

    def asked(cfg):
        m.kitchen_ban, p = True, []
        PF._kitchen_rule(copy.deepcopy(s), m, cfg, p)
        return [x.action["ban"] for x in p if x.action["type"] == "kitchen_brewables"]
    cfg = dict(PLANNER_CONFIG, taverns_on=True, taverns_guests_on=True)
    assert asked(dict(cfg, taverns_guests_on=False)) == [False] and asked(cfg) == []
    s["stocks"]["drink"] = 500
    assert asked(cfg) == [False]


CLOTHES = r"""
env.df.item_type[2] = 'BIN'
local where = {}
env.dfhack.items.getContainer = function(it) return where[it.id] end
local function bin(t) t.on_ground = t.on_ground ~= false; return {flags = t, getType = function() return 2 end} end
local function binned(id, sub, b) shoe(id, {flags = {in_inventory = true}}); items[#items].getSubtype = function() return sub end; where[id] = b end
binned(1, 4, bin({trader = true})); binned(2, 4, bin({on_ground = false})); binned(3, 4, nil)      -- a trader's, one carried, a pack's
assert(env.clothes({units = {1}}).rejected)
binned(4, 4, bin({})); binned(5, 7, bin({})); binned(6, 4, bin({})); binned(7, 4, bin({}))
local g = env.clothes({units = {1}})
assert(#g.given == 2 and owner[4] == 1 and owner[6] == 1 and not owner[5], 'a pair of a kind out of the bins')
units[1].owned_items = zl(4, 6); units[2].owned_items = zl(5); items[5].flags.owned = true
assert(env.clothes({units = {1}}).rejected, 'he has both')
assert(env.clothes({units = {2}}).rejected, 'no fellow for his one shoe')
binned(8, 7, bin({}))
g = env.clothes({units = {2}})
assert(#g.given == 1 and owner[8] == 2)
return 'ok'
"""


@test("lua: clothes out of the bins too, both shoes and of one kind; none out of a trader's bin or one being carried")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    cut = SL.LUA.index("shoe(1, {lvl = 1})")
    src = (ROOT / "lua" / "ai-soldiers.lua").read_text(encoding="utf-8")
    assert LuaRuntime(unpack_returned_tuples=True).execute(SL.LUA[:cut] + CLOTHES, src) == "ok"


@test("lua: a squad set to carry no water is given no flask; one that carries any drink is")
def _():
    need_lua()
    lua, _n, env, eq, sq7, sq8 = TM.army()
    lua.execute("""local env, eq, sq7, sq8 = ...
        local function vec(t) return setmetatable(t, getmetatable(eq.items_assigned.WEAPON)) end
        local list, ids = {}, {}
        for i = 0, 11 do list[i], ids[i] = {id = 80 + i, flags = {}}, 80 + i end
        env.df.global.world.items.other.FLASK = vec(list)
        eq.items_unassigned.FLASK, eq.items_assigned.FLASK = vec(ids), vec({})
        local old = env.dfhack.items.getPosition
        env.dfhack.items.getPosition = function(it) if it.id >= 80 and it.id < 92 then return 1, 0, 0 end return old(it) end
        sq7.supplies, sq8.supplies = {carry_water = 2}, {carry_water = 0}""", env, eq, sq7, sq8)
    r = env.assign_flasks(False, 50)
    assert r.ok and sq7.positions[0].equipment.flask != -1 and sq8.positions[0].equipment.flask == -1, dict(r)
    sq8.supplies.carry_water = 1
    r = env.assign_flasks(False, 50)
    assert r.ok and sq8.positions[0].equipment.flask != -1, dict(r)


if __name__ == "__main__":
    raise SystemExit(finish())
