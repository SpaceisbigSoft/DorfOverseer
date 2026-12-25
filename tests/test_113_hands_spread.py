"""(0.113 hands) One kind's work spread over its benches: brain/planner_bench_spread.py, `order_slots` with spread.

    python tests/test_113_hands_spread.py
The fixture is fort B's long game of 25 Dec: its four states and every order for stone work of the 279 days.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from statistics import median
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_bridge_memory as BM  # noqa: E402
import planner_bench_spread as S  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, abs_tick  # noqa: E402
from planner_orders import _order_slots_rule  # noqa: E402

DATA = json.loads((ROOT / "tests/fixtures/f113/benches.json").read_text(encoding="utf-8"))


def ask(s, m=None, cfg=CFG):
    out = []
    S.spread_rule(s, NS(memory=m or Memory(), cfg=cfg), out, [])
    return out[0].action if out else None


@test("brain: fort B's own states: three mason's shops, six jobs at the first: two each; nothing where nothing waits")
def _():
    got = {k: ask(s) for k, s in DATA["states"].items()}
    assert got["257-summer"] is None, got
    for k in ("257-autumn", "257-winter", "258-spring"):
        assert got[k] == {"type": "order_slots", "spread": True, "kind": "Masons", "shops": [11, 619, 941], "max": 2}, (k, got[k])
    assert ask(DATA["states"]["257-autumn"], cfg={**CFG, "orders_spread_on": False}) is None


@test("brain: set, it asks no more; when all are full and orders wait, one more each, only of its own")
def _():
    s, m = copy.deepcopy(DATA["states"]["257-autumn"]), Memory()
    S.record(ask(s, m), {"ok": True, "set": [11, 619, 941], "max": 2}, m, 0)
    ws = [w for w in s["order_desk"]["workshops"] if w["type"] == "Masons"]
    for w in ws:
        w["max_orders"] = 2
    assert ask(s, m) is None, "six jobs on the first still, but no more come"
    for w in ws:
        w.update(jobs=2, job_list=[{"type": "ConstructDoor", "order": 1}] * 2)
    assert ask(s, m) is None
    s["orders"].append({"id": 9, "recipe": "stone_door", "by_ai": True, "active": True, "amount_left": 1, "jobs": None})
    assert ask(s, m) == {"type": "order_slots", "spread": True, "kind": "Masons", "shops": [11, 619, 941], "max": 3}
    assert ask(s, Memory()) is None, "a number nobody here set is the player's"
    s, m = DATA["states"]["257-autumn"], Memory()
    S.record(ask(s, m), {"ok": False, "rejected": True}, m, abs_tick(s))
    assert ask(s, m) is None and ask({**s, "date": {**s["date"], "tick": s["date"]["tick"] + 15 * 1200}}, m), "refused: a fortnight's rest"


@test("brain: a bench with named workers, a least skill, cut off or in a mood is not counted; nor is one bench alone")
def _():
    for k, v in (("workers", 1), ("min_level", 7), ("unreachable", True), ("blocked", True), ("built", False),
                 ("job_list", [{"type": "StrangeMoodMason"}])):
        s = copy.deepcopy(DATA["states"]["257-autumn"])
        for w in s["order_desk"]["workshops"]:
            if w["id"] in (619, 941):
                w[k] = v
        assert ask(s) is None, k


@test("brain: the old rule gives a jammed bench no five more places while another has room")
def _():
    s = {"bridge_version": "0.113.0", "orders": [{"id": 1, "recipe": "stone_slab", "by_ai": True, "active": True, "amount_left": 1, "jobs": None},
                    {"id": 2, "recipe": "stone_door", "by_ai": True, "active": True, "amount_left": 1, "jobs": {"n": 1}}],
         "order_desk": {"workshops": [{"id": 1, "type": "Masons", "built": True, "max_orders": 2, "jobs": 2,
                                       "job_list": [{"type": "X", "order": 5}, {"type": "X", "order": 6}]},
                                      {"id": 2, "type": "Masons", "built": True, "max_orders": 2, "jobs": 0, "job_list": []}]}}
    out = []
    _order_slots_rule(s, out, CFG)
    assert not out
    _order_slots_rule(s, out, {**CFG, "orders_spread_on": False})
    assert len(out) == 1


def play(rows, spread, masons=2, work=4, benches=3):
    """DF's manager as the states show it: one job an order and bench, the first bench with a place first; the first
    job of a bench is the only one offered; a mason takes `work` days over a job (4: with it one bench plays as the game went). Days from asked to made, an order."""
    slots = 2 if spread else 10
    line, shops, made, day = [], [[] for _ in range(benches)], {}, rows[0][0]
    todo = [(at, i, n) for i, (at, _t, n, _r, _v) in enumerate(rows)]
    left = {i: n for _a, i, n in todo}
    asked = {i: at for at, i, _n in todo}
    while left and day < rows[-1][0] + 400:
        line += [i for at, i, _n in todo if day <= at < day + 0.25]
        for i in line:
            for b in shops:
                if i in left and len(b) < slots and sum(j[0] == i for x in shops for j in x) < left[i] and all(j[0] != i for j in b):
                    b.append([i, None])
        busy = sum(b[0][1] is not None for b in shops if b)
        for b in shops:
            if b and b[0][1] is None and busy < masons:
                b[0][1], busy = day + work, busy + 1
        day += 0.25
        for b in shops:
            if b and b[0][1] is not None and b[0][1] <= day:
                i = b.pop(0)[0]
                left[i] -= 1
                if not left[i]:
                    del left[i]
                    made[i] = day - asked[i]
        line = [i for i in line if i in left]
    return [made[i] for i in sorted(made)]


@test("replay: the game's stone orders through one bench wait as they did, over three benches under half as long")
def _():
    rows = [r for r in DATA["mason_orders"] if r[4] != "never"]
    was = median(r[1] for r in rows)
    one, three = play(rows, False), play(rows, True)
    print(f"      in the game: median {was} days, worst {max(r[1] for r in rows)}; played: one bench {median(one):.0f} / {max(one):.0f}, "
          f"spread {median(three):.0f} / {max(three):.0f}")
    assert median(three) * 2 <= median(one), (median(one), median(three))


LUA_WORLD = r"""
local env, H, orders = ...
local df, dfhack = H.df, H.dfhack
df.building_workshopst = {is_instance = function() return true end}
df.building = df.building or {}
df.workshop_type = {[1] = 'Masons', [2] = 'Kitchen'}
local function vec(t) return t end
local B = {}
local function shop(id, max, jobs) B[id] = {id = id, type = 1, profile = {max_general_orders = max}, jobs = jobs or {}} end
local function job(id, order, o) o = o or {}; o.id, o.order_id = id, order; o.flags = o.flags or {}; o.items = o.items or {}; return o end
shop(11, 10, {job(1, 5, {worker = 7}), job(2, 6), job(3, 7), job(4, 99), job(5, 8, {flags = {do_now = true}}), job(6, 9, {items = {1}}),
              job(7, 10), job(8, 12)})
shop(619, 5); shop(941, 5); shop(700, 3)
df.building.find = function(id) return B[id] end
df.global.world.manager_orders = {all = {{id = 5, workshop_id = -1}, {id = 12, workshop_id = 11}}}
env.ai_orders = function() return {ids = {['5'] = true, ['6'] = true, ['7'] = true, ['8'] = true, ['9'] = true, ['10'] = true, ['12'] = true}, by = {}} end
dfhack.job = {getWorker = function(j) return j.worker end,
              removeJob = function(j) for i, x in ipairs(B[11].jobs) do if x == j then table.remove(B[11].jobs, i) return true end end end}
STORE = {}
local U = {site_get = function(k, d) return STORE[k] or d end, site_put = function(k, v) STORE[k] = v return not NOSAVE end}
local was = env.reqscript
env.reqscript = function(n) if n == 'ai-util' then return U elseif n == 'ai-feat-donow' then return {held = function() return {} end} end return was(n) end
local function max(id) return B[id].profile.max_general_orders end
local out = {}
local function go(a) a.spread, a.kind = true, 'Masons'; return env.act_order_slots(a) end
local dry = go({shops = {11, 619}, max = 2, dry_run = true})
out.dry = dry.ok and dry.lifted == 2 and max(11) == 10 and #B[11].jobs == 8
NOSAVE = true
out.nosave = go({shops = {11}, max = 2}).ok == false and max(11) == 10
NOSAVE, STORE = false, {}
local r = go({shops = {11, 619, 941, 700}, max = 2})
out.ok, out.lifted, out.set = r.ok, r.lifted, table.concat(r.set, ',')
local left = {}
for _, j in ipairs(B[11].jobs) do table.insert(left, j.id) end
out.left, out.max = table.concat(left, ','), max(11) .. ',' .. max(619) .. ',' .. max(700)
out.again = go({shops = {11}, max = 2}).rejected == true
out.more = go({shops = {11, 619}, max = 3}).ok and max(11) == 3
B[11].profile.max_general_orders = 1                       -- the player's now
out.yours = go({shops = {11}, max = 3}).rejected == true and max(11) == 1
out.kind = env.act_order_slots({spread = true, kind = 'Kitchen', shops = {619}, max = 2}).rejected == true
out.old = env.act_order_slots({workshop_id = 941, max = 7}).ok and max(941) == 7
return out
"""


@test("lua: DF's number and the AI's own are lowered, the player's never; untouched jobs of the AI's orders come off, no other")
def _():
    BM.H.module()
    r = dict(BM.LUA.execute(LUA_WORLD, BM.H.module(), BM.H, None))
    assert r["dry"] and r["nosave"] and r["ok"] and r["again"] and r["more"] and r["yours"] and r["kind"] and r["old"], r
    assert r["set"] == "11,619,941" and r["max"] == "2,2,3", r
    assert r["lifted"] == 2 and r["left"] == "1,2,4,5,6,8", ("a worked, a player's, a do-now, a begun and a tied job stay", r)


@test("effect: seen when the benches take so many; the measure counts the lopsided kinds of the real states")
def _():
    from effects import hands_spread as E
    s = copy.deepcopy(DATA["states"]["257-winter"])
    a = ask(s)
    assert E._spread(s, s, a, {"set": [11, 619, 941]}) is False and E._lopsided(s) == 1
    assert E._lopsided({}) is None and E._spread(s, {}, a, {}) is None and E._spread(s, s, {"workshop_id": 1, "max": 10}, {}) is None
    for w in s["order_desk"]["workshops"]:
        if w["id"] in a["shops"]:
            w["max_orders"] = 2
    assert E._spread(s, s, a, {"set": [11, 619, 941]}) is True


if __name__ == "__main__":
    finish()
