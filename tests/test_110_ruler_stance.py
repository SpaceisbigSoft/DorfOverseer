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

CFG = BASE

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


def season(name, cfg=CFG, days=84, making=6, tell=True):
    """A season through his slot's own checks: each order is made `making` days after it was given, and the game says so
    (tell); one taken back is gone. `most`: so many lay open at once."""
    s, m, now = calm(), Memory(), abs_tick(calm())
    m.ext["ruler"] = {}
    nxt, orders, sent, events, forts, filled = 5000, {}, [], [], list(s["orders"]), []
    season.most = 0
    for day in range(days):
        t = now + day * D
        filled += [{"id": i, "n": x[2], "what": "Make " + x[1].replace("_", " "), "at": t} for i, x in orders.items() if t - x[0] >= making * D]
        orders = {i: x for i, x in orders.items() if t - x[0] < making * D}
        season.most = max(season.most, len(orders))
        if tell:
            s["ruler_stance"] = {"filled": filled[-24:]}
        s["orders"] = forts + [{"id": i, "recipe": r, "amount_left": 1, "amount_total": 3, "by_ai": True} for i, (_, r, _n) in orders.items()]
        events += S.look(s, m, t)
        ps = S.steps(s, m, name, cfg, [], t)
        held = []
        for p in ps[:1]:
            assert place._refused(p, s, cfg, "") == "" and place.full(p, [], held) == "", (p, held)
            if p.action["type"] == "work_order":
                nxt += 1
                orders[nxt] = (t, p.action["recipe"], p.action["amount"])
                sent.append(p.action)
                S.sent(p.action, {"ok": True, "order_id": nxt}, m, t)
            else:
                if p.action["type"] == "cancel_work_order":
                    del orders[p.action["order_id"]]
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


@test("orders that are never made: two lie open at most, each taken back after a month, none counted")
def _():
    sent, events, m = season("craft", making=300, days=150)
    assert 6 <= len(sent) <= 12 and season.most == 2 and not events and S.counts(m) == {}, (len(sent), season.most, events)


@test("an order gone without the game's word is not counted as made, but told; one found filled counts, once")
def _():
    _sent, events, m = season("craft", tell=False)
    assert len(events) >= 5 and all(e["unsure"] for e in events) and S.counts(m) == {}, events
    s, m, now = calm(), Memory(), abs_tick(calm())
    for i in (70, 71):
        S.sent({"type": "work_order", "recipe": "stone_ring", "amount": 3, "stance": "craft", "ruler": True}, {"ok": True, "order_id": i}, m, now)
    s["ruler_stance"] = {"filled": [{"id": 5, "n": 3, "what": "Make stone ring", "at": now + D}, {"id": 4, "n": 2, "what": "Make stone ring", "at": now},
                                    {"id": 3, "n": 3, "what": "Make stone amulet", "at": now}]}
    s["orders"] = []
    got = S.look(s, m, now + 5 * D)                     # made between two reports, never seen on the list
    assert [bool(e.get("unsure")) for e in got] == [False, True], got
    done = __import__("effects.ruler_stances", fromlist=["x"])._done
    act, res = {"stance": "craft", "recipe": "stone_ring", "amount": 3}, {"order_id": 70}
    assert done(calm(), s, act, res) is True and done(calm(), dict(s, ruler_stance={"filled": []}), act, res) is None
    assert done(calm(), dict(s, orders=[{"id": 70}]), act, res) is False


@test("the bench: asked for again every few days; after an error or a no it rests and the orders go on")
def _():
    s, m, now = calm(), Memory(), abs_tick(calm())
    S.sent({"type": "work_order", "recipe": "stone_ring", "amount": 3, "stance": "craft", "ruler": True}, {"ok": True, "order_id": 70}, m, now)

    def first(day):
        p = next(iter(S.steps(s, m, "craft", CFG, [], now + day * D)), None)
        return p and p.action
    bench = first(0)
    assert bench["type"] == "stance_bench"
    S.sent(bench, {"ok": False, "error": "not kept"}, m, now)
    assert first(1) is None and first(4)["type"] == "stance_bench"
    S.sent(bench, {"ok": True}, m, now + 4 * D)
    assert first(6)["type"] == "work_order" and first(7)["type"] == "stance_bench"
    S.sent(bench, {"rejected": True}, m, now + 7 * D)
    assert first(12)["type"] == "work_order" and first(36)["type"] == "cancel_work_order"


@test("what the report does not tell is no soldier clad, no archer without bolts, no fort without blocks")
def _():
    s = calm()
    s["military"]["gear"]["bars"] = {"STEEL": 40}
    assert [r for r in S._arm(s, 105) if r[0] == "metal_helm"]
    for cut in (("weapon_gaps",), ("kit",), ("kit", "helms"), ("kit", "body", "given")):
        t = copy.deepcopy(s)
        g = t["military"]["gear"]
        for k in cut[:-1]:
            g = g[k]
        g.pop(cut[-1], None)
        assert not [r for r in S._arm(t, 105) if r[0].startswith("metal")], cut
    for k in ("bolts",):
        s["military"]["gear"].pop(k)
    s["stocks"].pop("blocks_free"), s["stocks"].pop("blocks"), s["supplies"].pop("statues")
    assert not [r for r in S._arm(s, 105) if "bolts" in r[0]] and not [r for r in S._build(s, 105) if r[0] in ("stone_blocks", "stone_statue")]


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
    s["supplies"]["statues"] = 0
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


@test("a statue that lies ready goes into a hall before the next order; an order the fort's checks would hold has another behind it")
def _():
    s, m = calm(), Memory()
    s["supplies"]["statues"] = 1
    got = [p.action for p in P.push(s, m, None, CFG, [], "build")]
    assert [a["type"] for a in got[:3]] == ["place_in_zone", "work_order", "work_order"] and got[1]["recipe"] != got[2]["recipe"], got
    assert not [a for a in got if a.get("recipe") == "stone_statue" and "stance" not in a], got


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
          asked[#asked + 1] = {c, table.concat(ids, ','), o.whole} return {first = #js, waiting = 0} end,
          ruler_danger = function() return danger end}
      end
      danger = nil
      local env = setmetatable({}, {__index = _G}); assert(load(src, 'stance', 't', env))()
      local r = env.stance_bench({orders = {70, 71, 99}})
      local bad = env.stance_bench({orders = {'x'}})
      df.global.world.manager_orders.all = {{id = 71}}
      tick = 2000; env.ensure(); tick = 2100; env.ensure()
      local n1 = #asked
      df.global.world.manager_orders.all = {}
      tick = 3000; env.ensure(); tick = 4000; env.ensure()
      -- (0.110) a loan: nobody asks again, or a danger comes
      df.global.world.manager_orders.all = {{id = 70}}
      env.stance_bench({orders = {70}})
      danger = 'a siege'; tick = 5000; env.ensure(); foe = asked[#asked][2]
      danger = nil; tick = 6000; env.ensure(); calm = asked[#asked][2]
      tick = 4000 + 8 * 1200; env.ensure(); over = asked[#asked][2] .. '/' .. #saved[env.KEY].orders
      return {r.orders, r.first, bad.rejected, asked[1][1], asked[1][2], asked[1][3], asked[2][2], n1, foe, calm, over}""", src)
    assert list(out.values()) == [2, 2, True, "stance", "4,9", True, "9", 2, "", "4", "/0"], list(out.values())
    out = lua.execute("""local src = ...
      reqscript = function() return {abs_tick = function(y, t) return y and y * 403200 + t or 250 * 403200 + 50000 end} end
      dfhack = {df2utf = function(s) return s end}
      local function rep(id, kind, text, t, cont) return {id = id, type = kind, text = text, year = 250, time = t, flags = {continuation = cont or false}} end
      local rows = {rep(1, 7, 'Make old ring (2) has been completed.', 100), rep(2, 7, 'Make twenty-five wooden bolts (3) has been completed.', 40000),
                    rep(3, 8, 'A dwarf (4) has been completed.', 41000), rep(4, 7, 'Make a very long name of a', 42000), rep(5, 7, 'thing (5) has been completed.', 42000, true)}
      local list = setmetatable({}, {__len = function() return #rows end, __index = function(_, i) return rows[i + 1] end})
      df = {global = {world = {status = {reports = list}}}, announcement_type = {[7] = 'QUOTA_FILLED', [8] = 'X'}}
      local env = setmetatable({}, {__index = _G}); assert(load(src, 'stance', 't', env))()
      local got, out = env.filled(), {}
      for _, r in ipairs(got) do out[#out + 1] = r.id .. ':' .. r.n .. ':' .. r.what end
      return table.concat(out, '|')""", src)
    assert out == "4:5:Make a very long name of a thing|2:3:Make twenty-five wooden bolts", out
    ranks = (ROOT / "lua" / "ai-feat-donow.lua").read_text(encoding="utf-8")
    assert "stance  = {rank = 9, days = 3, spare = true}" in ranks


if __name__ == "__main__":
    sys.exit(finish())
