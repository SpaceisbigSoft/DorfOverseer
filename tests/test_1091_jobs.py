"""0.109.1, a review of the job code of 0.109: holds that caught vital orders, traps taken up for nothing or for good,
jobs cancelled that were no digs.

    python tests/test_1091_jobs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import planner_attempts as A  # noqa: E402
import planner_refusal_streak as RS  # noqa: E402
import test_109_inbox1 as T  # noqa: E402
import test_109_partsfirst as PF  # noqa: E402
from planner import Memory, abs_tick, note_cycle, record  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402

CFG = T.CFG


def order(recipe="mechanisms", rule="mechanisms"):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 2}, "", 4, True)


def have(day, n, live=(), key="mechanisms"):
    s = T.fort(day)
    s["stocks"] = dict(s["stocks"], **{key: n})
    s["orders"] = [{"id": i, "recipe": "mechanisms", "by_ai": True, "amount_left": 1, "amount_total": 2, "jobs": {"n": 1}} for i in live]
    return s


def go(m, p, day, oid, counts, **kw):
    """Placed with counts[0] in store, on the list at each count but the last, gone at the last."""
    record([(p, {"ok": True, "order_id": oid})], have(day, counts[0], **kw), m, CFG)
    for i, n in enumerate(counts[1:]):
        note_cycle(have(day + 1 + i, n, () if i == len(counts) - 2 else (oid,), **kw), m, CFG)


@test("mechanisms made and taken by the link, or others taken meanwhile: the order is no order that made nothing")
def _():
    for counts in ((0, 2, 0), (5, 3)):
        m, p = Memory(), order()
        for i in range(3):
            go(m, p, i * 5, 50 + i, counts)
        assert A.ledger_book(m)[A.attempt_key(p)]["o"] == "ok", (counts, A.ledger_book(m))
    m, p = Memory(), order()
    go(m, p, 0, 60, (1, 1))
    assert A.ledger_book(m)[A.attempt_key(p)]["o"] == "none"


@test("three in a row: an order that made something between two that did not begins the count again")
def _():
    m, p = Memory(), order()
    for i, after in enumerate((1, 3, 1, 3, 1)):
        go(m, p, i * 5, 70 + i, (1, after))
    rec = A.ledger_book(m)[A.attempt_key(p)]
    assert rec["o"] == "none" and rec["s"] == 1 and "u" not in rec, rec


@test("a vital order is held a week at most, others 28 days and more; drink and meals that are short not at all")
def _():
    def days(p, s, **cfg):
        m, now = Memory(), abs_tick(s)
        for _ in range(3):
            A.record_no_effect(m, p, now, s, CFG)
        cfg = dict(CFG, **cfg)
        return next((d for d in range(0, 60) if RS._ledger_wait(m, p, s, now + d * TICKS_PER_DAY, cfg) is None), 60)
    s = T.fort()
    s["stocks"] = dict(s["stocks"], drink=100000, prepared_meals=100000)
    for r in ("mechanisms", "wooden_bed", "stone_coffin", "metal_battle_axe", "metal_spear", "brew_drink"):
        assert days(order(r, "x"), s) == 7, (r, days(order(r, "x"), s))
        assert days(order(r, "x"), s, orders_vital_on=False) == 28, r
    assert days(order("stone_weapon_rack", "furniture"), s) == 28
    s["stocks"]["drink"] = 0
    assert days(order("brew_drink", "x"), s) == 0


@test("lua: a trap the game would not place again is asked for once a day, until it stands or something else does")
def _():
    need_lua()
    lua, env, W = PF.game(2)
    lua.execute("local env, W = ... ; local r0 = env.reqscript; REFUSE = true; local B = r0('ai-builder'); local q = B.qf_try\n"
                "B.qf_try = function(...) if REFUSE then return false end return q(...) end\n"
                "env.reqscript = function(n) if n == 'ai-status' then return {is_halted = function() return false end} end return r0(n) end",
                env, W)
    env.watch()
    act, ensure = env.FEATURE.actions.built_replan, env.FEATURE.ensure
    r = act(lua.table_from({"ids": lua.table_from([1]), "as": "again"}))
    assert not r.ok and r.lost == 1 and env.watch().n == 1
    lua.globals().REFUSE = False
    ensure()
    assert env.watch().n == 1, "not before a day has passed"
    env.df["global"].cur_year_tick += PF.DAY
    ensure()
    assert env.watch().n == 2 and [x.x for x in env.watch().list.values()].count(10) == 1
    env.df["global"].cur_year_tick += PF.DAY
    ensure()
    assert env.watch().n == 2, "once"


@test("lua: a link short of two takes no single trap's mechanism; nor any that lies where its mechanic can't walk")
def _():
    need_lua()
    lua, env, W = PF.game(4)
    W.cycle(1)
    n = W.next
    assert env.spare_mechanisms(2) == 0 and W.next == n
    W.cycle(2)
    lua.execute("""local env, W = ...
        env.df.item_type = {TRAPPARTS = 1}
        env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        env.dfhack.maps = env.dfhack.maps or {}
        env.dfhack.maps.getWalkableGroup = function(p) return p.x == 99 and 2 or 1 end
        env.dfhack.items = {getPosition = function(i) return i.x, 1, 1 end}
        for _, b in ipairs(W.all) do b.jobs[1].items = {{item = {x = 5, getType = function() return 1 end}}} end""", env, W)
    n = W.next
    assert env.spare_mechanisms(2, lua.table_from({"x": 99, "y": 1, "z": 1})) == 0 and W.next == n
    assert env.spare_mechanisms(2, lua.table_from({"x": 7, "y": 1, "z": 1})) == 2


@test("lua link_lever: traps let their mechanisms go only when that is all the link lacks")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    i = src.index("function act_link_lever(a)")
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    lua.execute("""SPARED = {}
        whole_number = tonumber; reject = function(e) return {ok = false, error = e} end
        df = {building_type = {Bridge = 1, Hatch = 2}, building = {find = function(i)
            return i == 1 and {name = 'AI gate', jobs = {}, centerx = 3, centery = 4, z = 5} or {getType = function() return 1 end} end}}
        reqscript = function(n)
            if n == 'ai-gates' then return {link_lever = function() return ANSWER end, free_mechanisms = function() return {} end} end
            return {spare_mechanisms = function(k, near) table.insert(SPARED, k) end} end""")
    lua.execute(src[i:src.index("\nend\n", i) + 5])
    for answer, want in (("{ok = false, error = 'not built yet'}", []), ("{ok = true}", []),
                         ("{ok = false, mechanisms_needed = 2, free_mechanisms = 1}", [1])):
        lua.execute("SPARED = {}; ANSWER = " + answer)
        g.act_link_lever(lua.table_from({"lever_id": 1, "target_id": 2, "spare": True}))
        assert list(g.SPARED.values()) == want, answer


@test("lua free_dig_jobs: one asleep on a tile dug out, or carrying a patient over it, keeps his job")
def _():
    need_lua()
    import test_r37_dig_jobs as R
    R.reset()
    g = R.lua_setup()
    R.level(pri="")
    for kind, freed in (("Sleep", 0), ("RecoverWounded", 0), ("Dig", 1)):
        g.set_jobs(R.LUA.table_from({}))
        j = R.job(50, 50, 20, worker=11)
        j.job_type = 7
        g.set_jobs(R.LUA.table_from({1: j}))
        g.df.job_type[7] = kind
        assert R.B.free_dig_jobs(1).freed == freed, kind


ARM = """
local src = ...
ARM_TRIES, DRAFT_RETRY, DROPPED = 3, 300, {}
JT = {}
for i, k in ipairs({'PickupEquipment', 'Rest', 'Drink', 'DrinkItem', 'Eat', 'Sleep', 'Haul'}) do JT[i] = k; JT[k] = i end
df = {job_type = JT}
U = {drop_job = function(u, keep) table.insert(DROPPED, tostring(keep)) return true end}
M = function() return {assign_weapons = function() return {ok = false} end} end
say = function() end
assert(load(src .. '\\nARM_UP = arm_up'))()
"""


@test("lua berserk: an unarmed soldier is taken off his work three times, not every 300 ticks while no weapon comes")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = ((ROOT / "lua" / "ai-berserk.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-berserk-party.lua").read_text(encoding="utf-8"))
    i = src.index("local function arm_up(S, t)")
    for kind, keep in (("Haul", "true"), ("Sleep", "false")):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(ARM, src[i:src.index("\nend\n", i) + 5])
        g = lua.globals()
        S = lua.eval("{empty = {{id = 4, job = {current_job = {job_type = JT.%s}}}}}" % kind)
        for t in range(0, 3000, 300):
            g.ARM_UP(S, t)
        assert list(g.DROPPED.values()) == [keep] * 3, list(g.DROPPED.values())


if __name__ == "__main__":
    finish()
