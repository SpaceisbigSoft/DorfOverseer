"""(0.119) A year without a newcomer: one word from home, one answer (brain/planner_migrant_calls.py verdict; lua/ai-recovery.lua word_home).

    python tests/test_119_n4_migrants.py

Three Deep mines of 28 Dec 2026 stood at 17 to 22 dwarves for a year. After the first autumn's caravan the AI called two waves and DF
looked three times itself: nobody came, and the notes said "a migrant wave is on its way" and "no cause the AI can see". The Monastery got
somebody each time. MINES and MONASTERY are their journals: DF's own messages and the AI's calls, by year and tick.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import make_test, finish, skip  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
from lua_modules_util import module_src  # noqa: E402

import planner_migrant_calls as MC  # noqa: E402
import planner_outside as O  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
    print("SKIPPED in part: the Lua tests need the lupa package (pip install lupa)")

test = make_test()
DAY, YEAR = 1200, 403200
# the day the own caravan was gone in 250 and in 251, the first tick of the two waves of 250, DF's own looks that found nobody in 251
MINES = {"with-1": (217, 223, (134878, 234500), (27055, 124111, 261690)),
         "without-1": (219, 224, (146986, 244521), (36497, 137097, 259365)),
         "without-2": (224, 221, (162193, 239220), (59237, 147635, 232307))}


def fort(year, day, pop, here=False, answer=None, queued=0, word=None):
    mig = {"civ": True, "force": "force", "hermit_tool": False, "queued": queued}
    if queued:
        mig["events"] = [{"season": day // 84, "tick": 27050}]
    if answer:
        mig["answer"] = {"said": answer[0], "year": answer[1], "tick": answer[2]}
    if word:
        mig["word"] = word
    return {"settings": {"traits": {}, "set_pop_cap": True, "fort_goal": "expand"}, "society": {"pop_cap": 100},
            "dwarves": {"total": pop}, "stocks": {"drink": 400, "prepared_meals": 400}, "migration": mig,
            "trade": {"home_caravan": "here" if here else "gone"}, "others_on_map": {}, "date": {"year": year, "tick": day * DAY}}


def play(mine, cfg, heard=True):
    """The mine's two years by the day through the drought rule: the days a wave is called, the notes, the journal."""
    gone, gone2, waves, none = MINES[mine]
    m, asked, notes, journal = Memory(), [], {}, []
    for t in range(250 * 336 + 15, 251 * 336 + 280):
        y, d = divmod(t, 336)
        now = y * YEAR + d * DAY
        pop = 7 + 7 * (now >= 250 * YEAR + waves[0]) + 6 * (now >= 250 * YEAR + waves[1])
        said = [("came", 250, w) for w in waves] + [("nobody", 251, n) for n in none]
        said = [a for a in said if a[1] * YEAR + a[2] <= now]
        s = fort(y, d, pop, here=(176 <= d < (gone if y == 250 else gone2)), answer=said[-1] if said and heard else None)
        O.note_outside(s, m, cfg)
        props, n = [], []
        O._drought_rule(s, m, cfg, props, n)
        notes[(y, d)] = n
        journal += MC.calls_journal(m)
        if any(p.action["type"] == "call_migrants" for p in props):
            asked.append((y, d))
            m.last_fired["migrant_call"] = now
    return asked, notes, journal


@test("the mines' two years: one wave called on the first caravan's word, not two; the next 14 days after the second caravan has gone")
def _():
    for mine, (gone, gone2, _w, _n) in MINES.items():
        asked, _notes, _j = play(mine, CFG)
        first = [d for y, d in asked if y == 250]
        assert len(first) == 1 and gone + 14 <= first[0], (mine, asked)
        assert [d for y, d in asked if y == 251][0] == gone2 + 14, (mine, asked)
        old, _notes, _j = play(mine, dict(CFG, trade_call_verdict_on=False))
        assert len([1 for y, d in old if y == 250]) == 2, (mine, old)


@test("the drought names what DF answered, not \"no cause the AI can see\"; with the caravan here again it waits for that one")
def _():
    _a, notes, _j = play("with-1", CFG)
    said = " ".join(notes[(251, 120)])
    assert "MIGRANT DROUGHT" in said and "found nobody" in said and "no cause the AI" not in said, said
    assert any("still here" in x for x in notes[(251, 200)]), notes[(251, 200)]


@test("DF's own look alone is an answer: no wave is called after it; one within 14 days of the caravan, or in a full fort, is none")
def _():
    o = {"own_left": 100 * DAY, "own_read": True, "last_wave": 90 * DAY, "first": 0}
    assert not MC.verdict(o, CFG)
    for tick, under, want in ((120, True, True), (105, True, False), (99, True, False), (120, False, False), (120, None, False)):
        o["answer"] = {"tick": tick * DAY, "said": "nobody", "open": under}
        assert MC.verdict(o, CFG) is want, (tick, under)
        assert MC.call_window(o, 130 * DAY, CFG)[0] is not want, (tick, under)
    o["answer"] = {"tick": 120 * DAY, "said": "nobody", "open": True}
    assert MC.call_window(o, 130 * DAY, dict(CFG, trade_call_verdict_on=False))[0]
    assert not MC.verdict(dict(o, last_wave=110 * DAY), CFG), "a wave has come on this word"
    assert not MC.verdict(dict(o, own_left=125 * DAY), CFG), "a newer caravan has gone since"


@test("DF's queued event is a look, not a wave on its way: the note says so, with its day")
def _():
    m = Memory()
    O.note_outside(fort(250, 20, 14), m, CFG)
    s, notes = fort(251, 10, 14, queued=1), []
    O.note_outside(s, m, CFG)
    O._drought_rule(s, m, CFG, [], notes)
    said = [n for n in notes if "look for migrants" in n]
    assert said and "day 23 of spring" in said[0] and not any("on its way" in n for n in notes), notes
    assert "still to come:" in MC.looks({}) and "still to come:" in MC.looks({"events": [{"season": None}]})


@test("the journal keeps what home was told, once, and each answer of DF's with it")
def _():
    m = Memory()
    word = {"people": 20, "waves": 2, "wealth": 19550, "year": 250, "season": 2}
    O.note_outside(fort(250, 217, 20, word=word), m, CFG)
    O.note_outside(fort(250, 218, 20, word=word), m, CFG)
    j = MC.calls_journal(m)
    assert len(j) == 1 and j[0]["kind"] == "migrant_word" and j[0]["what"] == "home was told" and j[0]["word"] == word, j
    for day in (23, 24):
        O.note_outside(fort(251, day, 20, answer=("nobody", 251, 27055), word=word), m, CFG)
    j = MC.calls_journal(m)
    assert [(e["what"], e["tick"], e["word"]["people"]) for e in j] == [("nobody", 251 * YEAR + 27055, 20)], j
    assert not MC.calls_journal(m)


FAKE = r"""
local src = ...
local W = {}
local env = setmetatable({}, {__index = _G})
local function vec(l) local v = {} for i, x in ipairs(l) do v[i - 1] = x end return setmetatable(v, {__len = function() return #l end}) end
W.set = function(...) env.df.global.world.status.announcements = vec({...}) end
local function stats(p, w) return {population = p, migrant_wave_idx = 2, total_deaths = 0, wealth = {total = w, imported = 626, exported = 939}} end
W.civ = {activity_stats = stats(20, 19550), last_report_year = 250, last_report_season = 2}
env.df = {global = {cur_year = 250, cur_year_tick = 300000, timed_events = {{type = 2, season = 0, season_ticks = 2705}, {type = 1, season = 0, season_ticks = 5}},
                    plotinfo = {civ_id = 300, site_id = 5, caravans = {}, tasks = stats(21, 42330)},
                    world = {status = {announcements = vec({})}, units = {active = {}}}},
          timed_event_type = {Migrants = 2},
          announcement_type = {[1] = 'D_NO_MIGRANT_ARRIVAL', [2] = 'D_MIGRANTS_ARRIVAL', [3] = 'COMBAT'},
          historical_entity = {find = function() return W.civ end}}
env.dfhack = {findScript = function(n) return n == 'force' and 'x' or nil end}
env.reqscript = function(name) error('no module ' .. name) end
assert(load(src, 'ai-recovery', 't', env))()
return env, W
"""


@test("lua: the report says what home was told, what the fort would tell now, DF's events and its last answer")
def _():
    if LuaRuntime is None:
        skip("lupa is not installed")
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(FAKE, module_src("ai-recovery.lua"))
    rep = lua.eval("function(i, t, y, n) return {id = i, type = t, year = y, time = n} end")
    r = env.report()
    assert dict(r.word) == {"people": 20, "waves": 2, "deaths": 0, "wealth": 19550, "imported": 626, "exported": 939, "year": 250, "season": 2}
    assert r.fort.wealth == 42330 and r.answer is None and len(r.events) == 1 and r.events[1].tick == 27050
    w.set(rep(1, 2, 250, 234500), rep(2, 3, 250, 234600))
    assert dict(env.report().answer) == {"said": "came", "year": 250, "tick": 234500}
    w.set(rep(1, 2, 250, 234500), rep(2, 3, 250, 234600), rep(3, 1, 251, 27055), rep(4, 3, 251, 27060))
    assert env.report().answer.said == "nobody" and env.report().answer.tick == 27055, "kept when nothing is new"
    lua.globals().g = env.df["global"]
    lua.execute("g.cur_year_tick = 299000")
    w.set(rep(1, 2, 250, 234500), rep(5, 3, 250, 299000))
    assert env.report().answer.said == "came", "an older save, played past the last message looked at"
    w.set(rep(1, 3, 250, 5))
    assert env.report().answer is None, "an older save"
    w.civ = None
    assert env.report().word is None and env.report().queued == 1


# ---- the outside readers' round ----

def called(pops, answer=None, at=100, **kw):
    """The caravan gone on day 80 of 251, a wave called on day `at`; `pops` by day from then on (the last one stays); the memory."""
    m = Memory()
    for d in range(70, at + 1):
        O.note_outside(fort(251, d, pops[0], here=d < 80), m, CFG)
    m.last_fired["migrant_call"] = 251 * YEAR + at * DAY
    for i in range(1, 17):
        s = fort(251, at + i, pops[min(i, len(pops) - 1)], answer=answer if i > 1 else None)
        for k, v in kw.items():
            s["dwarves"][k] = v
        O.note_outside(s, m, CFG)
    return m


@test("a call that did bring somebody forbids nothing: DF's word for one dwarf alone; one come, one dead or one unread is doubt")
def _():
    o = called([14, 15], answer=("came", 251, 100 * DAY + 300)).outside
    assert o["call_log"][-1]["out"] == "came" and not MC.verdict(o, CFG), o["call_log"]
    o = called([14, 14], answer=("came", 251, 100 * DAY + 300)).outside
    assert o["call_log"][-1]["out"] == "came" and not MC.verdict(o, CFG), "one came, one died"
    for pops in ([14, 15], [14, 14, 13], [14, 14, None, 14], [14, 14, 15, 14]):
        o = called(pops).outside
        assert o["call_log"][-1]["out"] == "nobody" and not MC.verdict(o, CFG), (pops, o["call_log"])
        assert MC.call_window(o, 251 * YEAR + 129 * DAY, CFG)[0], (pops, "a second try, 28 days after the first")
    o = called([14]).outside
    assert MC.verdict(o, CFG) and not MC.call_window(o, 251 * YEAR + 129 * DAY, CFG)[0], "nobody came, nobody died: DF's answer"


@test("a memory kept before this (no word on how sure): the two tries, as it was")
def _():
    o = {"own_left": 80 * DAY, "own_read": True, "last_wave": 50 * DAY, "first": 0, "call_log": [{"tick": 100 * DAY, "out": "nobody"}],
         "answer": {"tick": 110 * DAY, "said": "nobody"}}
    assert not MC.verdict(o, CFG) and MC.call_window(o, 129 * DAY, CFG)[0]


@test("a save loaded from before the answer: the call waits for it again, and forbids nothing")
def _():
    for old in (False, True):
        m = called([14], answer=("nobody", 251, 114 * DAY + 5))
        assert MC.verdict(m.outside, CFG)
        if old:
            for e in m.outside["call_log"]:
                e.pop("at")
        O.note_outside(fort(251, 105, 14), m, CFG)
        e = m.outside["call_log"][-1]
        assert e["tick"] == 251 * YEAR + 100 * DAY and e.get("out") is None and not MC.verdict(m.outside, CFG), (old, e)
        assert "answer" not in m.outside
        O.note_outside(fort(251, 106, 15, answer=("came", 251, 105 * DAY + 600)), m, CFG)
        assert m.outside["call_log"][-1]["out"] == "came", old
        O.note_outside(fort(251, 104, 14), m, CFG)
        assert "came" not in m.outside and m.outside["call_log"][-1].get("out") is None, "and back once more"


@test("DF's look at a fort that may be full is no answer: soldiers away, a death since, the cap or the people unread, read long after")
def _():
    def look(pop, before=None, cap=50, late=1, **dw):
        m = Memory()
        for d in (30, 31):
            s = fort(251, d, before or pop)
            s["dwarves"].update(dw)
            O.note_outside(s, m, CFG)
        s = fort(251, 31 + late, pop, answer=("nobody", 251, 31 * DAY + 5))
        s["dwarves"].update(dw)
        s["society"]["pop_cap"] = cap
        O.note_outside(s, m, CFG)
        return m.outside["answer"]["open"]
    assert look(40) is True
    assert look(40, away=10) is False
    assert look(49, before=50) is False
    assert look(40, cap=None) is False
    assert look(None, before=40) is False
    assert look(40, late=60) is False


@test("the journal gives a failed call the word it was made on, not that of a caravan gone since")
def _():
    a, b = {"people": 20, "wealth": 19550, "year": 250}, {"people": 22, "wealth": 72000, "year": 251}
    m = Memory()
    for d in (200, 201):
        O.note_outside(fort(251, d, 14, word=a), m, CFG)
    m.last_fired["recovery_migrants"] = 251 * YEAR + 201 * DAY
    for d in range(202, 218):
        O.note_outside(fort(251, d, 14, word=a if d < 208 else b), m, CFG)
    j = [e for e in MC.calls_journal(m) if e["kind"] == "migrant_call"]
    assert len(j) == 1 and j[0]["outcome"] == "nobody" and j[0]["word"] == a, j


if __name__ == "__main__":
    finish()
