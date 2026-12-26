"""(0.113, the review of the merged code, second round) Barrels, late pieces, benches, orders and caravans.

    python tests/test_113_mend_stores2.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import harness  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_106_built as TB  # noqa: E402
import test_112_table_barrels as TT  # noqa: E402
import test_113_barrels_links as TBL  # noqa: E402
import test_113_food_orders as TF  # noqa: E402
import test_113_hands_spread as TH  # noqa: E402
import test_110_stores_lua as TS  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import order_effect as OE  # noqa: E402
import planner_bench_spread as S  # noqa: E402
import planner_farms_supply as FS  # noqa: E402
import planner_order_life as L  # noqa: E402
import planner_trade_more as M  # noqa: E402
from features import f_finished as F  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, TICKS_PER_DAY, abs_tick  # noqa: E402


@test("barrels: ten brews ordered that cover the drink wanted, and every empty barrel a pile's own: barrels are made for them")
def _():
    def asked(brews, drink, held=26):
        s = TT.claimed(held=held)
        s["stocks"]["drink"], s["farms_watch"]["brew_holding"] = drink, {}
        s["buildings"].setdefault("workshops", {})["Still"] = 2
        s["orders"] = [{"id": 5, "recipe": "brew_drink", "by_ai": True, "active": True, "amount_left": brews, "amount_total": brews}]
        out = []
        FS.containers_rule(s, NS(cfg=CFG, memory=Memory(), citizens=99), out, [])
        return sum(p.action["amount"] for p in out)
    from planner_farms import drink_target_per_dwarf
    want = 99 * drink_target_per_dwarf(TT.claimed(), Memory(), CFG)
    nearly = int(want - 10 * CFG["drinks_per_job"] + 1)
    assert asked(10, nearly) == 10, asked(10, nearly)
    assert asked(10, nearly, held=0) == 0, "barrels free for all ten"
    assert asked(10, int(want) + 200) == 0, "drink enough: no hurry for them"


def late(m, day, ids):
    s = {"built_watch": {"n": len(ids), "list": [{"days": 40, "e": 32, "id": i, "kind": "Table", "reach": True, "x": i, "y": 9, "z": 161} for i in ids]},
         "finished": {"mode": True, "pieces": {str(i): {"level": 9, "kind": "dining", "closed": True, "sure": True} for i in ids}}}
    out = []
    F.finished_rule(s, NS(cfg=dict(CFG, finished_on=True), memory=m, now=day * TICKS_PER_DAY), out, [])
    return next((p.action for p in out if p.action["type"] == "pieces_first"), None)


@test("late pieces: twelve asked for three times each make room for the thirteenth; only those the bridge took are counted")
def _():
    m = Memory()
    m.ext["finished"] = {}
    for n in range(3):
        a = late(m, 500 + 10 * n, range(1, 14))
        assert a["ids"] == list(range(1, 13)), a
        F.record(a, {"ok": True, "ids": a["ids"]}, m, (500 + 10 * n) * TICKS_PER_DAY)
    assert late(m, 540, range(1, 14))["ids"] == [13]
    m = Memory()
    F.record({"type": "pieces_first", "ids": [1, 2]}, {"ok": True, "ids": [2]}, m, 0)
    assert m.ext["finished"]["tries"] == {"2": 1}


@test("benches: refused for some, the same number is asked for others at once; for the same ones after a fortnight")
def _():
    def bench(i, jobs, most=5):
        return {"id": i, "type": "Masons", "built": True, "max_orders": most, "jobs": jobs,
                "job_list": [{"type": "ConstructDoor", "order": n} for n in range(jobs)]}

    def ask(m, *ws):
        out = []
        S.spread_rule({"bridge_version": "0.113.0", "date": {"year": 257, "tick": 1000}, "order_desk": {"workshops": list(ws)}, "orders": []},
                      NS(memory=m, cfg=CFG), out, [])
        return out[0].action if out else None
    m, two = Memory(), (bench(1, 4), bench(2, 0))
    a = ask(m, *two)
    assert a["shops"] == [1, 2] and a["max"] == 2, a
    S.record(a, {"ok": False, "rejected": True}, m, 257 * 403200 + 1000)
    assert ask(m, *two) is None
    b = ask(m, *two, bench(3, 0))
    assert b and b["shops"] == [1, 2, 3] and b["max"] == 2, b


@test("an older save: an order placed after it is no order that ended, and nothing rests for it")
def _():
    def book(at):
        m = Memory()
        L._book(m)["open"]["7"] = {"r": "weave_plant_cloth", "m": "", "n": 3, "left": 3, "at": at, "moved": at, "end": "hands"}
        s = TF.fort()
        L.note(s, s, m, CFG)
        t = L._tally(m)
        return L._book(m)["open"], t["by"], t.get("rest") or {}
    now = abs_tick(TF.fort())
    assert book(now + 1200) == ({}, {}, {})
    gone, by, rest = book(now - 1200)
    assert not gone and by and rest, (by, rest)


@test("effect: more material came and one piece went elsewhere: the order that made nothing is still told so")
def _():
    recipe = next(r for r in OE.INPUT if r in OE.PRODUCT)

    def put(s, path, n):
        for k in path[:-1]:
            s = s.setdefault(k, {})
        s[path[-1]] = n

    def none_booked(looks):
        """looks: (stuff, amount_left) of 3; then the order is gone"""
        m, kept = Memory(), []
        p = TF.order(recipe)
        import planner_attempts as A
        was, A.record_no_effect = A.record_no_effect, lambda *a, **k: kept.append(1)
        try:
            for i, (n, left) in enumerate(looks):
                s = {"date": {"year": 257, "tick": 1000 + i * 1200}, "orders": [] if left is None else
                     [{"id": 7, "recipe": recipe, "by_ai": True, "amount_left": left, "amount_total": 3}]}
                put(s, OE.INPUT[recipe], n)
                put(s, OE.PRODUCT[recipe][0], 4)
                if i == 0:
                    OE.note_placed(p, {"ok": True, "order_id": 7}, m, s, abs_tick(s), CFG)
                OE.note_orders(s, m, abs_tick(s), CFG)
        finally:
            A.record_no_effect = was
        return len(kept)
    assert none_booked([(10, 3), (30, 3), (29, 3), (29, None)]) == 1
    assert none_booked([(10, 3), (9, 3), (30, 3), (30, None)]) == 0, "under what there was: taken"
    assert none_booked([(10, 3), (30, 2), (30, None)]) == 0, "its own count went down"


@test("two caravans at once: hauling stops when both have enough; one alone as before")
def _():
    def enough(*worth):
        m = Memory()
        M._ext(m)["now"] = {str(i): {"came": 1, "hauled_value": w} for i, w in enumerate(worth)}
        return M.hauled_enough(m, CFG)
    top = M.CONFIG["trademore_hauled"]
    assert enough(top) == top and not enough(top - 1) and not enough()
    assert enough(2 * top, 0) == 2 * top and enough(top, top) and not enough(top, 0)


@test("lua: the do-now list can't be read: the benches take fewer, but no job comes off")
def _():
    good = "return {held = function() return {} end}"
    assert TH.LUA_WORLD.count(good) == 1
    TH.BM.H.module()
    r = dict(TH.BM.LUA.execute(TH.LUA_WORLD.replace(good, "error('it did not load')"), TH.BM.H.module(), TH.BM.H, None))
    assert r["ok"] and r["max"] == "2,2,3" and r["lifted"] == 0 and r["left"] == "1,2,3,4,5,6,7,8", r


@test("lua: a builder turned back is counted at the piece on his level, by its edge; one a level off only when none is near")
def _():
    need_lua()

    def counted(*pieces):
        lua, env, W = TB.lua_watch()
        for i, (x, z, half) in enumerate(pieces, 1):
            W.add(i, "Bridge", x)
            b = [b for b in env.df["global"].world.buildings.all.values() if b.id == i][0]
            b.z, b.x1, b.x2 = z, x - half, x + half
        lua.execute("""local env = ...
          local was = env.reqscript
          env.reqscript = function(n) if n ~= 'ai-hazards' then return was(n) end
            return {announcements = function(since) if since <= 250 * 403200 + 600 then
              return {{tick = 250 * 403200 + 600, text = 'Urist cancels Construct building: Dangerous terrain.', x = 11, y = 5, z = 3}} end return {} end} end""", env)
        env.watch()
        env.df["global"].cur_year_tick = 1200
        return [x.id for x in env.watch().list.values() if x.back]
    assert counted((11, 4, 0), (13, 3, 0)) == [2]
    assert counted((11, 4, 0)) == [1]
    assert counted((16, 3, 4), (13, 3, 0)) == [1], "a wide bridge's end beside him, its middle five off"


@test("lua: bin piles of an older version take from the full piles by link no more: once, and another kind's link stays")
def _():
    lua = TBL.links_world()
    PL = lua.eval("ENV")
    lua2, w = TS.world()
    # both files on one made-up fort: ai-feat-stores' own text in the pile-links world
    src = (ROOT / "lua" / "ai-feat-stores.lua").read_text(encoding="utf-8")
    r = lua.execute("""local src = ...
        local put = {['ai-overseer/bin-piles'] = {6}}
        local halted, U = true, {site_get = function(k, d) return put[k] or d end, site_put = function(k, v) put[k] = v return true end}
        local e = setmetatable({}, {__index = ENV})
        e.reqscript = function(n) return ({['ai-util'] = U, ['ai-pile-links'] = ENV, ['ai-status'] = {is_halted = function() return halted end}})[n] end
        assert(load(src, 'stores', 't', e))()
        local full, boxes, new = food(5, 1, 0), food(7, 5, 0, true), food(6, 10, 0)
        full.settings.flags = {finished_goods = true}
        ENV.df.building = {find = function(id) return id == 6 and new or nil end}
        new.getType = function() return ENV.df.building_type.Stockpile end
        tie(full, new.links, new); tie(boxes, new.links, new)
        local go = e.FEATURE.ensure
        go(); assert(#new.links.take_from_pile == 2, 'halted')
        halted = false
        go(); assert(#new.links.take_from_pile == 1 and new.links.take_from_pile[0] == boxes and #full.links.give_to_pile == 0 and #boxes.links.give_to_pile == 1)
        tie(full, new.links, new)
        go(); assert(#new.links.take_from_pile == 2, 'the player\\'s, made after it')
        return true""", src)
    assert r is True and PL is not None and w is not None


if __name__ == "__main__":
    finish()
