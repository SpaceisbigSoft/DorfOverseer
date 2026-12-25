"""0.110 7.4: three stances, each with small orders of its own and the bench they lie on manned first.

    python tests/test_110_ruler_stance.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import planner  # noqa: E402
import ruler_place as place  # noqa: E402
import ruler_push as P  # noqa: E402
import ruler_stance as S  # noqa: E402
import ruler_turn as T  # noqa: E402
from planner_core import Memory, Proposal, abs_tick  # noqa: E402
from test_110_ruler_honest import CFG as BASE, report  # noqa: E402

CFG = dict(BASE, ruler_stances_on=True)            # (off as shipped until a game has shown it)

D, SEASON = 1200, 84 * 1200
OFF = dict(CFG, ruler_stances_on=False)


def calm():
    s = report()
    s["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    s["civ_alert"], s["projects"]["ruler_danger"] = False, None
    s["hazards"], s["alarm_foes"] = {}, {}
    s["threats"]["were"] = {"list": [], "count": 0}
    s["stone_use"]["usable"] = 120
    s["orders"] = [o for o in s["orders"] if o["recipe"] != "wooden_bolts"]        # (the fort's own of that day)
    return s


def season(name, cfg=CFG, days=84, making=6):
    """A season through the real select(): each order is made `making` days after it was given."""
    s, m, now = calm(), Memory(), abs_tick(calm())
    m.ext["ruler"] = {}
    nxt, orders, sent, events, forts = 5000, {}, [], [], list(s["orders"])
    for day in range(days):
        t = now + day * D
        orders = {i: x for i, x in orders.items() if t - x[0] < making * D}
        s["orders"] = forts + [{"id": i, "recipe": r, "amount_left": 1, "amount_total": 3, "by_ai": True} for i, (_, r) in orders.items()]
        events += S.look(s, m, t)
        ps = S.steps(s, m, name, cfg, [], t)
        held = []
        for p in ps:
            assert place._refused(p, s, cfg, "") == "" and place.full(p, [], held) == "", (p, held)
            if p.action["type"] == "work_order":
                nxt += 1
                orders[nxt] = (t, p.action["recipe"])
                sent.append(p.action)
                S.sent(p.action, {"ok": True, "order_id": nxt}, m, t)
            else:
                S.sent(p.action, {"ok": True}, m, t)
    return sent, events, m


@test("a season on the run's own report: each stance has 5 orders and more made, of more than one kind, each its own")
def _():
    kinds = {}
    for name in S.NAMES:
        sent, events, m = season(name)
        assert len(events) >= 5, (name, len(events))
        total = sum(x.get(name, 0) for x in S.counts(m).values())
        assert total == len(events)
        kinds[name] = {a["recipe"] for a in sent}
        assert len(kinds[name]) >= 2 and all(a["ruler"] and a["amount"] <= 4 for a in sent), kinds
    assert not kinds["build"] & kinds["craft"] and not kinds["craft"] & kinds["arm"]
    assert season("build", OFF)[0] == []


@test("an order that takes a month: two under way at most, the next one only then")
def _():
    sent, events, _m = season("craft", making=300)
    assert 2 <= len(sent) <= 6 and not events, len(sent)


@test("nothing the fort has open or plans itself, no stone or logs below what is kept, no metal while a soldier is bare")
def _():
    s, now = calm(), abs_tick(calm())
    kinds = [r[0] for r in S._craft(s, 105)]
    fort = [Proposal("needs_finery", {"type": "work_order", "recipe": k}, "x", 5) for k in kinds]
    assert S.steps(s, Memory(), "craft", CFG, fort, now) == []
    s["orders"] = [{"id": 1, "recipe": k, "amount_left": 2} for k in kinds]
    assert S.steps(s, Memory(), "craft", CFG, [], now) == []
    s["orders"], s["stone_use"]["usable"], s["stocks"]["wood"] = [], 16, 50
    assert not [r for r in S._craft(s, 105) if r[0].startswith(("stone", "wood"))] and S._build(s, 105) == []
    bare = copy.deepcopy(calm())
    bare["military"]["gear"]["bars"] = {"STEEL": 40}
    assert [r for r in S._arm(bare, 105) if r[0] == "metal_helm"]
    bare["military"]["gear"]["kit"]["body"]["given"] -= 1
    assert not [r for r in S._arm(bare, 105) if r[0].startswith("metal")]


@test("the older choices go on under the new names; the pages offer three; switched off: the five and the old words")
def _():
    assert S.names(CFG) == ("build", "craft", "arm") and S.names(OFF) == T.STANCES
    assert [S.of(x, CFG) for x in T.STANCES] == ["build", "arm", "craft", "build", "craft"] and S.of("grow", OFF) == "grow"
    for text in (T.front(S.names(CFG)), T.founding_front(S.names(CFG))):
        assert "comfort" not in text.split("An example")[0] and "grow" not in text.split("An example")[0], text
        assert "jewellery" in text
    assert T.front(S.names(OFF)) == T.FRONT and T.founding_front(S.names(OFF)) == T.FOUNDING_FRONT


@test("through push(): the stance's own order beside a lease that digs, none in danger; the bench is told once")
def _():
    s, m = calm(), Memory()
    now = abs_tick(s)
    got = P.push(s, m, None, CFG, [], {"name": "comfort", "until": now + SEASON})
    assert got and got[0].action["type"] == "work_order" and got[0].action["stance"] == "build" and got[0].stance is True, got
    S.sent(got[0].action, {"ok": True, "order_id": 77}, m, now)
    nxt = P.push(s, m, None, CFG, [], {"name": "build", "until": now + SEASON})
    assert nxt[0].action == {"type": "stance_bench", "orders": [77], "ruler": True}, nxt
    S.sent(nxt[0].action, {"ok": True}, m, now)
    assert not [p for p in P.push(s, m, None, CFG, [], "build") if p.action["type"] == "stance_bench"]
    S.sent({"type": "cancel_work_order", "order_id": 77}, {"ok": True}, m, now)
    assert S.look(s, m, now + 5 * D) == [] and S.counts(m) == {}                 # taken off is not done
    s["civ_alert"] = True
    assert P.push(s, m, None, CFG, [], "build") == []


@test("every recipe is one the bridge knows")
def _():
    text = (ROOT / "lua" / "ai-bridge-orders.lua").read_text(encoding="utf-8")
    s = calm()
    s["military"]["gear"]["bars"] = {"STEEL": 40}
    s["supplies"].update(bones=90, statues=0, cabinets=0, doors=0, tables=0, chairs=0, chests=0)
    s["stocks"].update(cut_gems=9, leather_free=20, blocks_free=0)
    rows = [r for f in S.MAKERS.values() for r in f(s, 105)]
    assert len(rows) >= 20
    for r in rows:
        assert f"\n    {r[0]} = " in text, r[0]


@test("lua: the bench jobs of his orders are asked for as the last class of all, kept with the save, forgotten when done")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-feat-ruler-stance.lua").read_text(encoding="utf-8")
    out = lua.execute("""local src = ...
      local saved, asked, halted, tick = {}, {}, false, 1000
      local jobs = {{id = 9, order_id = 71, flags = {}}, {id = 4, order_id = 70, flags = {}}, {id = 5, order_id = 3, flags = {}},
                    {id = 6, order_id = 70, flags = {suspend = true}}}
      local head = {}; local at = head
      for _, j in ipairs(jobs) do at.next = {item = j}; at = at.next end
      df = {global = {world = {jobs = {list = head}, manager_orders = {all = {{id = 70}, {id = 71}, {id = 3}}}}}}
      reqscript = function(n)
        if n == 'ai-util' then return {site_get = function(k, v) return saved[k] or v end, site_put = function(k, v) saved[k] = v return true end,
          abs_tick = function() return tick end} end
        if n == 'ai-status' then return {is_halted = function() return halted end} end
        return {want = function(c, js, o) local ids = {} for _, j in ipairs(js) do ids[#ids + 1] = j.id end
          asked[#asked + 1] = {c, table.concat(ids, ','), o.whole} return {first = #js, waiting = 0} end}
      end
      local env = setmetatable({}, {__index = _G}); assert(load(src, 'stance', 't', env))()
      local r = env.stance_bench({orders = {70, 71, 99}})
      local bad = env.stance_bench({orders = {'x'}})
      df.global.world.manager_orders.all = {{id = 71}}
      tick = 2000; env.ensure(); tick = 2100; env.ensure()
      local n1 = #asked
      df.global.world.manager_orders.all = {}
      tick = 3000; env.ensure(); tick = 4000; env.ensure()
      return {r.orders, r.first, bad.rejected, asked[1][1], asked[1][2], asked[1][3], asked[2][2], n1, #asked, #saved[env.KEY].orders}""", src)
    assert list(out.values()) == [2, 2, True, "stance", "4,9", True, "9", 2, 3, 0], list(out.values())
    ranks = (ROOT / "lua" / "ai-feat-donow.lua").read_text(encoding="utf-8")
    assert "stance  = {rank = 9, days = 3, spare = true}" in ranks


if __name__ == "__main__":
    sys.exit(finish())
