"""(0.118) What two outside readers found in the joined 0.118, the people's part: each finding that held, as a test.

    python tests/test_118m_people_findings.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_health as H  # noqa: E402
import planner_moods as PM  # noqa: E402
import planner_society as S  # noqa: E402
import planner_trade_more as M  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import planner_visitors as V  # noqa: E402
import test_109_moodguard as TG  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from test_118_moods_round2 import fort as mood_fort, helpers  # noqa: E402
from test_118_openfort_petition_code import Game  # noqa: E402

DAY = 1200


# --- the brain ----------------------------------------------------------------------------------

@test("4: one hauling job left of an alarm: after three days with nothing come, more is hauled; a new load has its own three days")
def _():
    TT = helpers("test_118_openfort_trade")
    m = Memory()
    M._ext(m)["now"]["The Moral Wire"] = {"came": 1, "hauled": 100, "hauled_value": 10 ** 5}

    def hauls(day, here, coming):
        return bool(TT.asked(TT.fort(day=day, caravans=TT.HERE, at_depot=here, goods_coming=coming), m, kind="bring_goods"))
    assert [hauls(d, 0, 1) for d in (0, 2, 3, 4)] == [False, False, True, True]
    assert not hauls(4, 0, 41) and not hauls(6, 0, 41) and hauls(8, 0, 41)
    assert not hauls(9, 5, 30) and not hauls(9, 0, 30), "something came: the days begin anew"


@test("10: 30 free mugs in a fort of 90 all stay home: they are no goods for the first caravan, so it makes some")
def _():
    F = helpers("test_1071_outside")
    kw = {"dwarves": {"total": 90}, "stocks": {"drink": 900, "prepared_meals": 900}, "trade": {"depot": True, "goods": 30, "at_depot": 0}}
    assert F.first(110, **kw)[1] == []
    s, p = F.first(110, needs={"clothing": {"free_cups": 30}}, **kw)
    assert T.kept_cups(s, CFG) == 30 and [x.action["recipe"] for x in p] == ["stone_mugs"]


@test("Gemini 4: a barren fort's goods in spring, and goods of wood, are not crowded out by trinkets; a wooden order taken off is asked again")
def _():
    import planner_barren
    F = helpers("test_1073_clash_work")
    old = planner_barren.barren
    s = {"date": {"year": 250, "tick": 30 * DAY}, "buildings": {"workshops": {"Craftsdwarfs": 1}},
         "orders": [{"id": 1, "by_ai": True, "recipe": "wood_crafts", "amount_left": 5}]}
    m = Memory()
    act = {"type": "work_order", "recipe": "wood_crafts", "amount": T.FIRST_WOOD}
    now = T.abs_tick(s)
    T.record_first_goods(act, {"ok": True}, m, now)

    def left():
        ps = [F.order("trinket_orders", "stone_crafts", 5, 5)]
        T.first_goods_filter(s, SimpleNamespace(cfg=CFG, memory=m), ps, [])
        return len(ps)
    try:
        planner_barren.barren = lambda *a, **k: True
        assert left() == 0
        planner_barren.barren = lambda *a, **k: False
        assert left() == 1, "elsewhere spring is the trinkets' as before"
    finally:
        planner_barren.barren = old
    T.record_first_goods({"type": "cancel_work_order", "sale": "stone_mugs"}, {"cancelled": True}, m, now)
    assert T.ext(m)["first_goods"] == [now]
    T.record_first_goods({"type": "cancel_work_order", "sale": "wood_crafts"}, {"cancelled": True}, m, now)
    assert T.ext(m)["first_goods"] == []


@test("5: the new reading of the petition orders switched off: the AI's own 2 goes back to ask; a 2 of the player's is left alone")
def _():
    for welcome in (True, False):
        g = Game()
        g.run(12)
        assert g.s["petitions"]["orders"]["performer"] == 2
        rules = V.player_rules
        CFG["taverns_petitions_on"] = False
        V.player_rules = lambda s: {**rules(s), "accept_visitors": welcome}
        try:
            g.step()
            assert 2 not in g.s["petitions"]["orders"].values(), g.s["petitions"]["orders"]
            assert g.s["petitions"]["orders"]["performer"] == 1
            g.run(3)
            g.s["petitions"]["orders"]["performer"] = 2
            g.run(3)
            assert g.s["petitions"]["orders"]["performer"] == 2
        finally:
            CFG["taverns_petitions_on"] = True
            V.player_rules = rules


@test("11: the traction bench's rope is ordered of the cloth there is; with none of any kind it waits; one on order is waited for")
def _():
    TP = helpers("test_planner")

    def parts(kinds, orders=()):
        s = TP.fort()
        s["orders"] = [{"id": i, "recipe": r, "amount_left": 1, "by_ai": True} for i, r in enumerate(orders)]
        s["buildings"].setdefault("workshops", {})["Mechanics"] = 1
        s["health"] = {"hospital": [{"id": 1, "staff": [], "zones": [{"id": 355, "beds": 4, "traction": 0, "traction_planned": 0}]}]}
        s["supplies"].update(traction_benches=0, tables=2, ropes=0)
        s["supplies"].pop("cloth_kinds", None)
        if kinds is not None:
            s["supplies"]["cloth_kinds"] = kinds
        s["stocks"].update(mechanisms=3, chains=0, cloth=9)
        ps = TP.by_rule(TP.plan(s, Memory())[0], "traction_parts")
        return [p.action["recipe"] for p in ps]
    assert parts({"plant": 0, "yarn": 0, "silk": 9}) == ["silk_rope"]
    assert parts({"plant": 0, "yarn": 4, "silk": 5}) == ["yarn_rope"]
    assert parts({"plant": 1, "yarn": 4, "silk": 4}) == ["cloth_rope"]
    assert parts({"plant": 0, "yarn": 0, "silk": 0}) == []
    assert parts(None) == ["cloth_rope"]
    assert parts({"plant": 0, "yarn": 0, "silk": 9}, ["silk_rope"]) == []


@test("12: two requests for silk cloth, one and two pieces: three threads are asked for beside three cloths")
def _():
    s = mood_fort()
    s["buildings"].setdefault("workshops", {})["Loom"] = 1
    silk = {"item": "CLOTH", "quantity": 1, "flags": ["silk"], "avail": {}}
    thread = {"item": "THREAD", "quantity": 1, "flags": ["silk"], "avail": {}}

    def want(*xs):
        s["moods"]["list"] = [{"unit_id": 7, "craft": True, "missing": list(xs), "workshop": "Clothiers"}]
        ws = PM.mood_trade_wants(s)
        assert len({w["key"] for w in ws}) == len(ws), ws
        return {w["key"]: w["count"] for w in ws}
    assert want(silk, dict(silk, quantity=2)) == {"CLOTH:SILK": 3, "THREAD:SILK": 3}
    assert want(thread, silk) == want(silk, thread) == {"CLOTH:SILK": 1, "THREAD:SILK": 2}


@test("Gemini 5: idle crafting switched off with its workshops on record: a stressed dwarf who misses crafting gets it on again")
def _():
    x = {"id": 5, "name": "Urist", "stress": "miserable", "unmet": ["CraftObject"]}

    def care(ic):
        p = S._need_care({"needs": {"idle_crafting": ic}, "buildings": {"workshops": {"Craftsdwarfs": 2}}}, CFG, x, False, [])
        return p and p.action["type"]
    assert care({"workshops": 2, "enabled": False}) == "idle_crafting" and care({"workshops": 2, "enabled": True}) is None


# --- the bridge ---------------------------------------------------------------------------------

@test("1, Gemini 2: everyone in one part, the shelter's drink in another: a way to theirs; a barrel a step outside the shelter is no drink")
def _():
    need_lua()
    K = helpers("test_k52_dry_shelter")
    for shelter, near, added in (("p.z == 152 and p.x < 3", False, True), ("p.z == 151", False, False),
                                 ("p.z == 167 and p.x == 79 or p.z == 152 and p.x < 3", True, True),
                                 ("p.z == 167 and p.x == 80 and p.y == 50 or p.z == 152 and p.x < 3", True, False)):
        lua, env = K._cut_world(drink=(80, 50, 167))[:2]
        lua.execute("""local env, cond = ...
            local a, b = {map_pos = {x = 0, y = 0, z = 152}}, {map_pos = {x = 48, y = 48, z = 167}}
            env.dfhack.burrows.listBlocks = function() return {a, b} end
            env.dfhack.burrows.isAssignedBlockTile = function(_, k, x, y) return x <= 2 and y <= 2 end
            env.dfhack.burrows.isAssignedTile = load('local _, p = ... return ' .. cond)
            local far = {flags = {}, stack_size = 5, far = true}
            table.insert(env.df.global.world.items.other.DRINK, far)
            env.dfhack.items.getPosition = function(it) if it.far then return 1, 1, 152 end return 80, 50, 167 end
            env.dfhack.units.getCitizens = function() return {{id = 1, pos = {x = 50, y = 50, z = 167}}} end""", env, shelter)
        how = dict(env.cover_cut_off({})[2])
        assert (how.get("drink") == 1) is added and "unread" not in how, (shelter, how)


def locked(lacks):
    TG.TB.need()
    w = TG.world(room=True)

    def lack(*rows):
        w.W.missing = w.lua.table_from([{"item": k, "quantity": q, "avail": dict(zip(("free", "reach", "enough"), a))} for k, q, *a in rows],
                                       recursive=True)
    lack(*lacks)
    TG.look(w, 2)
    TG.later(w, 290)
    assert TG.guard(w).shut
    return w, lack


@test("2: one glass of the three he lacks opens no doors, nor does what he had enough of; all three do; out of his reach: shut again")
def _():
    w, lack = locked([("ROUGH", 3, 0, 0, False), ("WOOD", 1, 1, 1, True)])
    for free in (0, 1, 2):
        lack(("ROUGH", 3, free, 0, False), ("WOOD", 1, 9, 0, False))        # behind the doors he walks to no log either
        w.W.t = w.W.t + 100
        TG.look(w, 1)
        assert TG.guard(w).shut, free
    lack(("ROUGH", 3, 3, 0, False), ("WOOD", 1, 9, 0, False))
    w.W.t = w.W.t + 100
    TG.look(w, 1)
    assert not TG.guard(w).shut
    TG.look(w, 1)
    assert not TG.guard(w).shut
    w.W.t = w.W.t + 100
    TG.look(w, 1)
    assert TG.guard(w).shut
    w.W.t = w.W.t + 100
    TG.look(w, 1)
    assert TG.guard(w).shut, "not to and fro"


@test("2: two requests for one glass each: one glass come free is not enough for both")
def _():
    w, lack = locked([("ROUGH", 1, 0, 0, False)] * 2)
    for free, shut in ((1, True), (2, False)):
        lack(*[("ROUGH", 1, free, 0, False)] * 2)
        w.W.t = w.W.t + 100
        TG.look(w, 1)
        assert bool(TG.guard(w).shut) is shut, free


@test("3: an intent read before and not at Done assigning: not confirmed")
def _():
    need_lua()
    import test_r47_mission_send as R
    env, G = R.world("G.intent0 = G.INTENT.RAID")
    R.LUA.execute("""local E = ...
        local c, read = E.STEP_DEFS.confirm, E.read_state
        local act = c.act
        c.act = function(run)
            E.read_state = function(r) local st = read(r); st.intent = nil return st end
            local a, b, d = act(run)
            E.read_state = read
            return a, b, d
        end""", env)
    r, last = R.send(env, G, goal="raid", site_id=73, squad_ids=[4])
    assert last.result == "stopped" and last.reason == "unreadable_data", dict(last)
    assert (61, 39) not in R.clicks(G), R.clicks(G)


@test("6: two moods' requests and one piece in a job: the second counts it not again")
def _():
    need_lua()
    TM = helpers("test_moods")

    def report(*items):
        TM.W.reset()
        for f in items:
            TM.W.item(TM.ROUGH, "gem", 2, TM.t(f))
        TM.M.AVAIL_CACHE = TM.t({})
        j = TM.job([{"t": TM.ROUGH, "kind": "gem", "q": 1}, {"t": TM.ROUGH, "kind": "gem", "q": 1}])
        r = TM.M.mood_report(j, TM.W.unit(5, j))
        return [(r[i].avail.reach, r[i].avail.job) for i in (1, 2)]
    assert report({"in_job": True}) == [(0, 1), (0, 0)]
    assert report({"in_job": True}, {"in_job": True}) == [(0, 2), (0, 1)]
    got = report({"in_job": True}, {})
    assert sum(min(1, a + b) for a, b in got) == 2, got


@test("7: a glassmaker's mood lets the glass go and keeps the silk; an order to let all go does both")
def _():
    need_lua()
    TK = helpers("test_118_moods_kinds")
    lua, w, t = TK.world()
    K = w["ai-mood-keep"]
    silk, glass = w.item("silk", None, t({})), w.item(None, "GLASS_GREEN", t({}))
    assert K.keep(t({"silk": 1, "glass": 1})).kept == 2
    w.unit(t({"id": 1, "mood": 0, "reqs": [{"item_type": 2, "mat_type": 4, "flags2": {}}]}))
    K.ensure()
    assert silk.flags.forbid is True and glass.flags.forbid is False and K.report().moody is True
    assert K.keep(t({"silk": 1, "glass": 1})).released == 0 and silk.flags.forbid is True
    assert K.keep(t({"release": True})).released == 1 and silk.flags.forbid is False


@test("9: a doctor in a cell, a cage or a mood is no doctor for the recreation burrow either")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-society-burrows.lua").read_text(encoding="utf-8")
    start = src.find("local function rec_no_doctor(")
    start = start if start >= 0 else src.index("local function rec_doctor_short(")
    end = src.index("\nend\n", src.index("local function rec_doctor_short(")) + 5
    short = LuaRuntime().execute("""local body = ...
        return function(what)
            local doc = {id = 1, mood = -1, flags1 = {}, military = {squad_id = -1}, status = {labors = {[2] = true}}}
            local sick = {id = 2, mood = -1, sick = true, flags1 = {}, military = {squad_id = -1}, status = {labors = {}}}
            if what == 'mood' then doc.mood = 1 elseif what == 'cursed' then doc.cursed = true elseif what then doc.flags1[what] = true end
            local env = setmetatable({df = {unit_labor = {DIAGNOSE = 2}}, report_citizens = function() return {doc, sick} end,
                rec_sick = function(u) return u.sick == true end, in_mood = function(u) return u.mood >= 0 end,
                reqscript = function() return {were_patient = function(u) return u.cursed == true end} end}, {__index = _G})
            return assert(load(body .. ' return rec_doctor_short', 'x', 't', env))()({members = {}})
        end""", src[start:end])
    assert [short(x) for x in (None, "cursed", "caged", "chained", "mood")] == [False, True, True, True, True]


@test("13: a dead messenger's place on one mission says nothing of another mission's messenger or squads")
def _():
    need_lua()
    import test_118_nobles_whole as TN
    N = TN.N
    dead = "W.unit(18, 6); W.hold(18, 7); W.unit(19, 4); W.gone(18); W.HFS[908].died_year = 255"
    for more, ok in (("W.CTLS[25862].assigned_epp_epp_id = V({7})", True), ("W.CTLS[25862].assigned_epp_epp_id = V({7, 8})", False),
                     ("W.CTLS[25862].assigned_epp_epp_id = V({8})", False), ("W.CTLS[25862].assigned_squads = V({3})", False)):
        r = N.free_stale(N.world(dead + TN.LEFTOVER + more))
        assert bool(r.ok) is ok, (more, dict(r))


@test("14: the World key's miss with no time on it: the wait runs from the first time that is read, not for ever")
def _():
    need_lua()
    import test_r12_world_key as K
    env, G = K.world("G.key_opens = false")
    K.M.LUA.execute("local G = ...; G.env.dfhack.getTickCount = function() return G.ms end", G)
    env.world_key_failed()
    assert env.WORLD_KEY_AT is None and not env.world_by_key()
    G.ms = 5000
    assert not env.world_by_key()
    G.ms += 16 * 60000
    assert env.world_by_key()
    env.world_key_failed()
    G.ms = 100                          # a clock begun anew
    assert not env.world_by_key()
    G.ms += 31 * 60000
    assert env.world_by_key()


if __name__ == "__main__":
    finish()
