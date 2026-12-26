"""(0.118, 4.4) DF's petition orders: 1 is "ask"; which number accepts is found out (brain/planner_petition_code.py).

    python tests/test_118_openfort_petition_code.py

The Monastery of game 7: every order read 1 before the AI touched it, performer stood at 1 for a year, and seven petitions
waited 28 days each and were declined. The stand-in for DF below does what its three answers may mean.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
import planner_visitors as V  # noqa: E402
from digest import normalize  # noqa: E402
from overseer_words import short as describe  # noqa: E402
from planner import PLANNER_CONFIG as CFG, note_cycle  # noqa: E402
from planner_record import record  # noqa: E402
from test_110_taverns_doors import OPEN, Fort  # noqa: E402

BARD = {"type": "Residency", "reason": "entertain_people", "name": "Melbil Dastotlelum, Poet"}
KINDS = V.PETITION_KINDS


class Game(Fort):
    """DF: `yes` is the number that accepts, `no` the one that refuses (None: such a number does nothing)."""

    def __init__(self, line="open", outsiders=60, yes=2, no=0, tells=True, every=10, pop=None):
        super().__init__(line, outsiders=outsiders, flags=OPEN if line == "open" else ())
        self.s["settings"]["traits"]["militarism"] = -60        # the Monastery's: no soldiers taken in
        self.yes, self.no, self.tells, self.every, self.day, self.next = yes, no, tells, every, 0, 100
        self.s["petitions"] = {"orders": dict.fromkeys(KINDS, 1), "orders_via": "symbols", "pending": [], "answered": [],
                               "residents": [], "residents_n": 0}
        self.said, self.declined = [], 0

    def step(self, cfg=CFG):
        self.pass_days(1)
        self.day += 1
        p = self.s["petitions"]
        for e in p["pending"]:
            e["days"] += 1
        if self.every and self.day % self.every == 0:
            self.next += 1
            e = dict(BARD, id=self.next, days=0, applicant={"unit": self.next, "hf": self.next, "on_map": True})
            v = p["orders"]["performer"]
            if v in (self.yes, self.no):
                if v == self.yes:
                    p["residents"].append(self.next)
                    p["residents_n"] += 1
                if self.tells:
                    p["answered"].insert(0, {"id": self.next, "type": "Residency", "reason": e["reason"], "ok": v == self.yes,
                                             "tick": self.now() - 100, "unit": self.next})
            else:
                p["pending"].append(e)
        s = normalize(copy.deepcopy(self.s))
        note_cycle(s, self.m)
        self.said += [e["text"] for e in features.journal(s, self.m, cfg) if e.get("kind") == "petition_code"]
        props = []
        V._petition_rules(s, cfg, props, [], self.m)
        V._residency_rule(s, self.m, cfg, props, [])
        for q in props:
            a = q.action
            if a["type"] == "petition_orders":
                p["orders"].update(a["orders"])
            else:
                self.declined += len(a["ids"])
                p["pending"] = [e for e in p["pending"] if e["id"] not in a["ids"]]
            record([(q, {"ok": True})], s, self.m, cfg)
        return props

    def run(self, days, cfg=CFG):
        for _ in range(days):
            self.step(cfg)
        return self.s["petitions"]


def code(g):
    return g.m.petition_orders["code"]


@test("the fault as it was: 1 taken for accept, no resident in a year and every petition declined")
def _():
    g = Game()
    CFG["taverns_petitions_on"] = False
    try:
        p = g.run(150)
    finally:
        CFG["taverns_petitions_on"] = True
    assert p["orders"]["performer"] == 1 and p["residents_n"] == 0 and g.declined >= 8, (p["orders"], g.declined)


@test("2 accepts: set on the first day, the first bard is a resident, said once, and the number stays")
def _():
    g = Game()
    first = g.step()[0].action
    assert first["orders"]["performer"] == 2 and "performer" in first["accept"] and "mercenary" not in first["orders"], first
    assert "accept" in describe(first) and "performer" in describe(first), describe(first)
    p = g.run(40)
    assert p["residents_n"] >= 2 and code(g)["proof"] == "taken" and code(g)["yes"] == 2 and g.declined == 0, code(g)
    assert len(g.said) == 1 and "2 accepts" in g.said[0], g.said


@test("0 accepts and 2 refuses: DF's own agreement tells it, 0 is set and residents come")
def _():
    g = Game(yes=0, no=2)
    p = g.run(40)
    assert p["orders"]["performer"] == 0 and p["residents_n"] >= 1 and code(g)["proof"] == "taken", (p["orders"], code(g))
    assert p["orders"]["mercenary"] == 1, "a kind not wanted is asked about, never left at the number that takes"


@test("a refusal that leaves no trace: after taverns_petitions_days the other number; a number that leaves them waiting: at once")
def _():
    g = Game(yes=0, no=2, tells=False)
    g.run(100)
    assert g.s["petitions"]["orders"]["performer"] == 2 and g.s["petitions"]["residents_n"] == 0
    assert g.run(40)["residents_n"] >= 1 and code(g)["yes"] == 0
    g = Game(yes=0, no=None)
    assert g.run(40)["orders"]["performer"] == 0 and code(g)["bad"] == {"2": "leaves them waiting"}, code(g)


@test("neither number accepts: every kind asked about, the petitions declined in time as before, tried again after a year")
def _():
    g = Game(yes=None, no=None)
    p = g.run(80)
    assert set(p["orders"].values()) == {1} and code(g)["yes"] is None and g.declined >= 1, (p["orders"], code(g))
    g.run(345)
    assert g.s["petitions"]["orders"]["performer"] in (0, 2) or code(g)["bad"], code(g)


@test("closed and private forts ask, they accept nobody unseen; a welcoming one accepts; a vampire among the guests stops it")
def _():
    for line, out, want in (("private", -80, 1), ("private", 0, 1), ("private", 60, 2), ("open", 0, 2)):
        g = Game(line, outsiders=out)
        g.step()
        assert g.s["petitions"]["orders"]["performer"] == want, (line, out, g.s["petitions"]["orders"])
    g = Game("private", outsiders=-80)
    g.s["petitions"]["orders"] = dict.fromkeys(KINDS, 0)      # a War-hold as 0.117 left it
    g.step()
    assert set(g.s["petitions"]["orders"].values()) == {1}
    g = Game()
    g.run(12)
    for kind, want in (("vampire", 1), ("disguised", 2), ("thief", 1)):
        g.s["guests"] = {"marked": [{"id": 5, "name": "Rusna", "kinds": [kind]}], "marked_n": 1, "residents": {}}
        g.run(8)
        assert g.s["petitions"]["orders"]["performer"] == want, (kind, g.s["petitions"]["orders"])


@test("nothing in a report hurts: no agreements listed, odd rows, an empty book given back as a list")
def _():
    g = Game()
    g.run(12)
    for bad in (None, "x", [None, 3, {"id": 7}], {}):
        g.s["petitions"]["answered"] = bad
        g.m.petition_orders["code"] = dict(code(g), proof=None)
        g.step()
    g.m.petition_orders["code"] = []
    g.step()
    json.dumps(g.m.petition_orders)


LUA_WORLD = """
local M = {}
local vec = function(t) local v = {n = #t}; for i, x in ipairs(t) do v[i - 1] = x end
  return setmetatable(v, {__len = function(s) return s.n end,
    __ipairs = function(s) return function(q, i) i = i + 1; if i < q.n then return i, q[i] end end, s, -1 end}) end
M.vec = vec
local function ag(id, kind, reason, waits, site, year)
  return {id = id, flags = {petition_not_accepted = waits}, parties = vec{{id = 0, histfig_ids = vec{id + 1000}, entity_ids = vec{}}},
          details = vec{{type = kind, year = year or 251, year_tick = 500, data = {Residency = {applicant = 0, site = site or 9, reason = reason},
                         Citizenship = {applicant = 0, site = site or 9}, Location = {site = 9}}}}}
end
M.df = {agreement_details_type = {[2] = 'Residency', [3] = 'Citizenship', [12] = 'Location'}, history_event_reason = {[7] = 'entertain_people'},
  historical_figure = {find = function(i) return {unit_id = i + 1, died_year = -1} end}, unit = {find = function(i) return {id = i} end},
  global = {plotinfo = {site_id = 9, petitions = vec{14}},
            world = {agreements = {all = vec{ag(10, 2, 7, false), ag(11, 2, 7, true), ag(12, 12, 0, false), ag(13, 2, 7, false, 8), ag(14, 2, 7, true), ag(15, 3, 0, false)}}}}}
return M
"""


@test("the game's side: the agreements that wait no more, newest first, this site's only, with whether DF approved them")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    w = lua.execute(LUA_WORLD)
    src = (ROOT / "lua" / "ai-guests.lua").read_text(encoding="utf-8")
    run = lua.eval("""function(src, w) local env = setmetatable({df = w.df, reqscript = function() return {} end,
        dfhack = {units = {isActive = function() return true end, isDead = function() return false end}}}, {__index = _G})
        env.ipairs = function(t) local m = getmetatable(t); if m and m.__ipairs then return m.__ipairs(t) end return ipairs(t) end
        assert(load(src, 'ai-guests', 't', env))(); return env.answered() end""")
    got = [dict(r) for r in run(src, w).values()]
    assert [(r["id"], r["ok"]) for r in got] == [(15, True), (11, False), (10, True)], got
    assert got[2] == {"id": 10, "type": "Residency", "reason": "entertain_people", "ok": True, "tick": 251 * 403200 + 500, "unit": 1011}, got[2]


if __name__ == "__main__":
    finish()
