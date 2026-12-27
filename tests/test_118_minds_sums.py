"""(0.118 minds) DF's own account of the stress, the very unhappy in the digging crew, the friends' places ended.

    python tests/test_118_minds_sums.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402

_run, harness.finish = harness.finish, lambda *a, **k: None
import test_110_dig_crew as DC  # noqa: E402
import test_113_friends_table as FR  # noqa: E402
harness.RESULTS.clear()
harness.finish = _run
import planner_friends as F  # noqa: E402
import planner_minds_moves as MM  # noqa: E402
import planner_minds_pick as MP  # noqa: E402
import planner_people_effect as PE  # noqa: E402
from effects import dig_crew as ED  # noqa: E402
from features import f_health as FH  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)
DAY = 1200


# --- the account --------------------------------------------------------------------------

@test("lua: the week's movers with what DF says each thought did, from memory apart; the group by head; one just come has no account")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    g.LEDGER, g.MOVES, g.WHY = ((ROOT / "lua" / n).read_text(encoding="utf-8") for n in ("ai-minds-ledger.lua", "ai-minds-moves.lua", "ai-minds-why.lua"))
    out = lua.execute(r"""
    local now = 1200 * 1000
    local df = {emotion_type = {attrs = {}}, unit_thought_type = {[0] = 'Conflict', [1] = 'Trauma', [2] = 'SatisfiedAtWork'}}
    local all, L = {}, setmetatable({}, {__index = _G})
    L.df = df
    -- (as the game's arrays: read from 0)
    L.ipairs = function(t) if t.n then local i = -1 return function() i = i + 1 if i < t.n then return i, t[i] end end end return ipairs(t) end
    assert(load(LEDGER, 'ledger', 't', L))()
    local function arr(a, b, c) return {[0] = a, [1] = b, [2] = c, n = 3} end
    local function dwarf(id, stress, now_, again)
        local u = {id = id, cat = 1, military = {squad_id = -1}, status = {current_soul = {personality = {stress = stress, longterm_stress = 9, emotions = {},
                   debug = {flags = {on = true}, total_circ_stress = now_, total_circ_memory_stress = again}}}}}
        table.insert(all, u)
        return u.status.current_soul.personality
    end
    local function env()
        local e = setmetatable({}, {__index = _G})
        e.df = df
        e.reqscript = function(n)
            if n == 'ai-util' then return {citizens = function() return all end, abs_tick = function(y) return y and 0 or now end} end
            if n == 'ai-minds-ledger' then return L end
            error(n)
        end
        e.dfhack = {df2utf = tostring, units = {getStressCategory = function(u) return u.cat end, getReadableName = function(u) return 'd' .. u.id end,
                    isAdult = function() return true end, getNoblePositions = function() return {} end}}
        return e
    end
    local M, Y = env(), env()
    assert(load(MOVES, 'moves', 't', M))()
    assert(load(WHY, 'why', 't', Y))()
    local a = dwarf(1, 30000, arr(0, 9000, -100), arr(0, 0, 0))
    local b = dwarf(2, 30000, arr(5, 0, 0), arr(0, 0, 0))
    M.report()
    a.stress = 34375
    a.debug.total_circ_stress, a.debug.total_circ_memory_stress = arr(0, 9000, -725), arr(0, 5000, 0)
    b.stress, b.debug.total_circ_stress = 27500, arr(5, 0, -2500)
    dwarf(3, 40000, arr(1, 1, 1), arr(0, 0, 0))
    now = now + 7 * 1200
    local r = M.report()
    local function say(rows) local o = {} for _, x in ipairs(rows) do table.insert(o, x.t .. ' ' .. x.v .. ' ' .. tostring(x.again)) end return table.concat(o, ', ') end
    local by = r.groups.worker.by
    local life
    for _, x in ipairs(Y.report().list) do if x.id == 1 then life = say(x.life) end end
    b.debug = nil
    now = now + 7 * 1200
    b.stress = 20000
    local unread = M.report()
    return {up = say(r.up[1].sums), down = say(r.down[1].sums), gup = say(by.up), gdown = say(by.down), ms = r.ledger_ms ~= nil, life = life,
            still = unread.down[1].id, none = unread.down[1].sums == nil}
    """)
    out = dict(out)
    want = {"up": "Trauma 5000 5000, SatisfiedAtWork -625 nil", "down": "SatisfiedAtWork -2500 nil", "gup": "Trauma 2500 2500",
            "gdown": "SatisfiedAtWork -1562 nil", "ms": True, "life": "Trauma 14000 5000, SatisfiedAtWork -725 nil", "still": 2, "none": True}
    assert out == want, {k: (out.get(k), v) for k, v in want.items() if out.get(k) != v}


@test("the cause is the thought that weighed most by that account, not the oftenest of those at strength 0")
def _():
    bad = [{"t": "NeedsUnfulfilled", "n": 5, "v": 0}, {"t": "Trauma", "n": 1, "v": 0}]
    r = {"bad": bad, "sums": [{"t": "SatisfiedAtWork", "v": -9000}, {"t": "Trauma", "v": 5000, "again": 5000}, {"t": "NeedsUnfulfilled", "v": 20}]}
    assert MM.cause(r) == "again: Trauma" and MM._account(r, -1) == "SatisfiedAtWork"
    assert MM.cause({"bad": bad}) == "Trauma" and MM.cause({"bad": bad, "sums": []}) == "Trauma"


# --- digging ------------------------------------------------------------------------------

def world():
    lua, G, act = DC.world()
    lua.execute(r"""
    G.quiet, G.walled, G.held = {}, {}, {}
    local old = E.reqscript
    E.reqscript = function(n)
        if n == 'ai-feat-homes' then return {is_quiet = function(id) return G.quiet[id] == true end,
            quiet_free = function(id) local was = G.quiet[id] G.quiet[id] = nil if was then G.u[id].flags4.only_do_assigned_jobs = false G.recompute(G.u[id]) end return was == true end} end
        if n == 'ai-lurkers' then return {walled_ids = function() return G.walled end} end
        if n == 'ai-killers' then return {held_ids = function() return G.held end} end
        return old(n)
    end
    E.dfhack.units.getStressCategory = function(u) return u.cat or 4 end
    for i = 1, 6 do G.u[i].status.current_soul = {personality = {stress = 0}} end
    function G.sad(i, s, c) G.u[i].status.current_soul.personality.stress = s G.u[i].cat = c end
    """)
    ids = lambda: sorted(lua.eval("E.record().ids").values())  # noqa: E731
    return lua, G, act, ids


@test("lua: a very unhappy one takes the place of the crew's last, off his lighter days, digs alone; better, he goes home and a miner comes back")
def _():
    need_lua()
    lua, G, act, ids = world()
    act(2)
    assert ids() == [1, 2]
    before = G.labs(5)
    G.sad(5, 40000, 1)
    lua.execute("G.quiet[5] = true; G.u[5].flags4.only_do_assigned_jobs = true; G.recompute(G.u[5])")
    assert lua.eval("E.act({mend = 5, dry_run = true})").ok and ids() == [1, 2]
    r = lua.eval("E.act({mend = 5})")
    assert r.ok and r.stress == 40000 and 5 in ids() and len(ids()) == 2 and G.labs(5) == "MINE" and G.quiet[5] is None, dict(r)
    assert lua.eval("E.is_mender(5)") and not lua.eval("E.is_mender(1)")
    G.sad(5, 21000, 2)
    lua.execute("G.tick = G.tick + 10 * 1200; E.ensure()")
    m = lua.eval("E.section().mend[1]")
    assert (m.id, m.days, m.was, m.stress) == (5, 10, 40000, 21000), dict(m)
    act(1)
    assert ids() == [5], "a smaller crew keeps who mends in it"
    act(2)
    G.sad(5, 9000, 3)
    lua.execute("G.tick = G.tick + 1200; E.ensure()")
    e = lua.eval("E.section().mended[1]")
    assert 1 in ids() and 5 not in ids() and len(ids()) == 2 and G.labs(5) == before and e.why == "better" and e.days == 11 and e.stress == 9000, (ids(), G.labs(5), dict(e))
    assert lua.eval("E.section().mend") is None and lua.eval("E.section().mends")


@test("lua: refused: a soldier, the merely unhappy, one walled in, held or somebody else's; all places mending; no crew. No help: home, not taken again at once")
def _():
    need_lua()
    lua, G, act, ids = world()
    ask = lambda i: lua.eval(f"E.act({{mend = {i}}})")  # noqa: E731
    G.sad(5, 40000, 1)
    assert ask(5).rejected, "no crew"
    act(1)
    G.sad(4, 12000, 2)
    assert ask(4).rejected
    for change, back in (("G.walled[5] = true", "G.walled[5] = nil"), ("G.held[5] = true", "G.held[5] = nil"),
                         ("G.u[5].military.squad_id = 3", "G.u[5].military.squad_id = -1"),
                         ("G.u[5].flags4.only_do_assigned_jobs = true", "G.u[5].flags4.only_do_assigned_jobs = false")):
        lua.execute(change)
        assert ask(5).rejected and ids() == [1], change
        lua.execute(back)
    assert ask(5).ok and ids() == [5]
    G.sad(6, 50000, 0)
    assert ask(6).rejected and ids() == [5]
    r = lua.eval("E.act({mend_end = 5})")
    assert r.ok and ids() == [1] and not lua.eval("E.is_mender(5)"), (dict(r), ids())
    lua.execute("for i = 1, 4 do G.u[i].dead = true end; G.u[6].dead = true; E.ensure()")
    assert 5 not in ids(), "a season's rest from it"
    assert lua.eval("E.act({mend_end = 5})").rejected


@test("lua: drafted while he mends: out of the crew, told; a save that fails marks nobody")
def _():
    need_lua()
    lua, G, act, ids = world()
    act(2)
    G.sad(5, 40000, 1)
    assert lua.eval("E.act({mend = 5})").ok
    lua.execute("G.u[5].military.squad_id = 3; E.ensure()")
    assert 5 not in ids() and lua.eval("E.section().mended[1].why") == "out of the crew" and not lua.eval("E.is_mender(5)")
    lua.execute("G.u[5].military.squad_id = -1; G.full = true")
    assert not lua.eval("E.act({mend = 5})").ok and 5 not in ids()


def state(day=0, crew=4, mend=(), low=((5, 40000, "very_unhappy"), (6, 60000, "miserable"), (7, 12000, "unhappy")), **kw):
    s = {"date": {"year": 257, "tick": 1200 + day * DAY}, "civ_alert": False, "dwarves": {"total": 99, "stress": {}},
         "needs": {"needs": {}, "stressed": [{"id": i, "name": f"d{i}", "stress": k, "stress_now": n, "longterm": 9000} for i, n, k in low]},
         "minds": {"list": []}, "dig_crew": {"size": crew, "n": crew, "members": [], "waiting": 28, "mends": True, "mend": list(mend)}}
    return dict(s, **kw)


def ask(s, m=None, cfg=CFG, now=1200, ps=()):
    ps = list(ps)
    MP.pick(s, m or Memory(), cfg, now, ps)
    return [p.action for p in ps if p.rule == "minds_pick"]


@test("brain: the worst first, half of the crew and two at most; none without digging, in an alarm, in a crew of one, with an older bridge")
def _():
    row = {"id": 6, "was": 60000, "stress": 55000, "days": 5}
    assert ask(state()) == [{"type": "dig_crew", "mend": 6}]
    assert ask(state(mend=[row])) == [{"type": "dig_crew", "mend": 5}]
    assert ask(state(crew=3, mend=[row])) == [] and ask(state(crew=1)) == []
    assert ask(state(crew=6, mend=[row, dict(row, id=9)])) == []
    assert ask(state(civ_alert=True)) == [] and ask(state(dig_crew={"size": 4, "waiting": 9})) == []
    assert ask(dict(state(), dig_crew={"size": 4, "mends": True, "waiting": 0})) == []
    assert ask(state(low=((7, 12000, "unhappy"),))) == []
    from planner_core import Proposal
    assert ask(state(), ps=[Proposal("dig_crew", {"type": "dig_crew", "size": 3}, "r", 3)]) == []


@test("brain: 28 days without 2,000 less: home and a season's rest from it; the switch off sends him home; how a stay ended is told once")
def _():
    row = {"id": 6, "was": 60000, "stress": 59000, "days": 28}
    end = {"type": "dig_crew", "mend_end": 6}
    assert ask(state(mend=[row])) == [end] and ask(state(mend=[dict(row, days=27)])) != [end]
    assert end not in ask(state(mend=[dict(row, stress=57000)])) and ask(state(mend=[dict(row, stress=57000, days=56)])) == [end]
    off = dict(CFG, health_pick_on=False)
    assert ask(state(mend=[dict(row, days=1)]), cfg=off) == [end] and ask(state(), cfg=off) == []
    m, now = Memory(), 1200
    m.ext["health"] = {}
    FH.record(end, {"ok": True}, m, now)
    assert ask(state(), m, now=now + 80 * DAY) == [{"type": "dig_crew", "mend": 5}]
    assert ask(state(), m, now=now + 85 * DAY) == [{"type": "dig_crew", "mend": 6}]
    s = state()
    s["dig_crew"]["mended"] = [{"id": 6, "name": "d6", "at": 500, "days": 40, "was": 60000, "stress": 9000, "why": "better"}]
    told = MP.journal(s, m)
    assert [(r["what"], r["before"], r["after"], r["verdict"]) for r in told] == [("person: digging with the crew", 60000, 9000, "better")]
    assert MP.journal(s, m) == []


@test("brain: who mends there gets no lighter days besides and is not counted as left at his work; the effect is read by his place")
def _():
    from planner_minds import quiet_rows
    row = {"id": 6, "was": 60000, "stress": 55000, "days": 5}
    s = state(mend=[row])
    assert [r["id"] for r in quiet_rows(s, CFG)] == [5]
    m = Memory()
    m.ext["health"] = {"people": {"open": {"6": {"kind": "alone", "at": 1, "was": 60000}}}}
    PE.note(s, m, CFG, 1200)
    assert "6" not in m.ext["health"]["people"]["open"] and "5" in m.ext["health"]["people"]["open"]
    assert ED.crew_stands({}, s, {"mend": 6}, {}) is True and ED.crew_stands({}, s, {"mend": 5}, {}) is False
    assert ED.crew_stands({}, s, {"mend_end": 6}, {}) is False and ED.crew_stands({}, s, {"size": 3}, {}) is True


# --- friends ------------------------------------------------------------------------------

@test("the friends' and the soldiers' places are ended in a War-hold; the miserable keep theirs; the switch brings them back; a Monastery's own stays decide")
def _():
    from design_rules import PRESET_SLIDERS

    def fort(kind="War-hold", **kw):
        return dict(FR.report(**kw), settings={"traits": PRESET_SLIDERS[kind]})
    assert PLANNER_CONFIG["friends_places_on"] is False
    assert [k for k in PRESET_SLIDERS if F.ended(fort(k), CFG)] == ["War-hold", "Hermit hold", "Deep mine"]
    p, notes = [FR.rec(friends=4, friend_days=7, soldiers=5, soldier_days=5, circle=True)], []
    F.table(fort(), CFG, p, notes)
    assert p == [] and notes == []
    p = [FR.rec(friends=4, friend_days=7, soldiers=5, soldier_days=5)]
    F.table(fort(miserable=1), CFG, p, notes)
    assert p[0].action == FR.rec().action
    p = [FR.rec(friends=4, friend_days=7)]
    F.table(fort(), dict(FR.CFG, friends_places_on=True), p, notes)
    assert p[0].action["friends"] == 10
    p = [FR.rec(friends=4, friend_days=7)]
    F.table(fort("Monastery"), CFG, p, notes)
    assert p[0].action["near"] is True and p[0].action["friends"] > 4
    p = [FR.rec(friends=4, friend_days=7)]
    F.table(fort("Monastery", stays={"hall": {"n": 24, "met": 1, "need": 1}}), CFG, p, notes)
    assert p == [] and "24 stays" in notes[-1]


@test("the health feature carries it all")
def _():
    f = FH.FEATURE
    assert "minds_pick" in f["classes"] and "minds_pick" in f["themes"] and "minds_pick" not in f["words"] and CFG["health_pick_on"] is True
    ps, ctx = [], SimpleNamespace(memory=Memory(), cfg=CFG, now=1200)
    FH.minds_turn_rule(state(), ctx, ps, [])
    assert any(p.action == {"type": "dig_crew", "mend": 6} for p in ps)


if __name__ == "__main__":
    finish()
