"""(0.109.2) What DF counts as a location's and nobody carried there: lua/ai-carry.lua, brain/planner_carry.py.

The night of 24 Dec, four forts: 45-84 StoreItemInLocation jobs untaken for years while DF read every hospital and
tavern full (A: 750 of 750 plaster from 255 to 257, 0 of its 5 bags in the hospital).

    python tests/test_1092_carry.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402,F401
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY  # noqa: E402
import planner_carry as PC  # noqa: E402
import scenario_firsts as F  # noqa: E402

GAME = r"""
local src, dsrc = ...
local env = setmetatable({}, {__index = _G})
local W, head = {t = 1000, asked = {}, items = {}}, {}
env.W = W
local function enum(t) local e = {}; for i, k in ipairs(t) do e[k], e[i] = i, k end; return e end
env.df = {global = {world = {jobs = {list = head}}}, job_type = enum{'StoreItemInLocation', 'PutItemOnDisplay', 'StoreItemInStockpile'},
  item_type = enum{'SPLINT', 'BAG', 'GOBLET', 'TOY', 'TOOL', 'BAR'}, item = {find = function(id) return W.items[id] end}}
function W.add(id, kind, x, job, worker, tool)
  local it = {id = 100 + id, x = x, subtype = tool and {id = tool} or nil}
  function it:getType() return env.df.item_type[kind] end
  W.items[it.id] = it
  local p = head
  while p.next do p = p.next end
  p.next = {item = {id = id, job_type = env.df.job_type[job or 'StoreItemInLocation'], items = {[0] = {item = it}}, worker = worker,
            flags = {do_now = false, suspend = false}}}
  return p.next.item
end
function W.done(id, x)                       -- the job over; its thing at x, or where it was
  local p = head
  while p.next do
    if p.next.item.id == id then
      local it = p.next.item.items[0].item
      it.x = x or it.x
      p.next = p.next.next
      return
    end
    p = p.next
  end
end
env.xyz2pos = function(x, y, z) return {x = x} end
env.dfhack = {job = {getWorker = function(j) return j.worker end},
  items = {getPosition = function(it) return it.x, 1, 1 end}, maps = {getWalkableGroup = function(p) return p.x > 50 and 9 or 1 end}}
env.reqscript = function(n) return ({['ai-util'] = {abs_tick = function() return W.t end},
  ['ai-builder'] = {citizen_groups = function() return {[1] = true} end},
  ['ai-feat-donow'] = {want = function(class, jobs, o)
    W.class, W.whole = class, o.whole
    if o.dry then return {first = #jobs, waiting = 0} end
    for _, id in ipairs(W.asked) do local p = head while p.next do if p.next.item.id == id then p.next.item.flags.do_now = false end p = p.next end end
    W.asked = {}
    for i, j in ipairs(jobs) do W.asked[i] = j.id; j.flags.do_now = true end
    return {first = #jobs, waiting = 0} end}})[n] or {} end
assert(load(src, 'ai-carry', 't', env))()
return env
"""


def game():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(GAME, (ROOT / "lua" / "ai-carry.lua").read_text(encoding="utf-8"))
    return env, env.W, lambda **k: env.carry_first(lua.table_from(k))


@test("lua: a display's new job first, then the hospital's, three at a time; not a book, a taken job or what is out of reach")
def _():
    env, W, first = game()
    W.add(1, "GOBLET", 5), W.add(2, "SPLINT", 5), W.add(3, "BAG", 5), W.add(4, "BAG", 99)
    W.add(5, "TOY", 5, "PutItemOnDisplay"), W.add(6, "BAG", 5, None, True)
    W.add(7, "TOOL", 5, None, None, "ITEM_TOOL_QUIRE"), W.add(8, "GOBLET", 5, "StoreItemInStockpile")
    r = env.report()
    assert (r.waiting, r.show, r.fresh_show, r.held) == (6, 1, 1, 0), dict(r)
    assert dict(r.by) == {"goblets": 1, "splints": 1, "powder": 2, "library": 1}, dict(r.by)
    d = first(dry_run=True)
    assert d.asked == 3 and len(W.asked) == 0 and env.report().held == 0
    r = first()
    assert r.ok and list(W.asked.values()) == [5, 3, 2] and (W["class"], W.whole) == ("stores", True), list(W.asked.values())
    # those asked for keep their places for a week, then the others have their turn
    assert env.report().held == 3
    W.t = W.t + 2 * 1200
    first()
    assert list(W.asked.values()) == [3, 2, 5]
    W.t = W.t + 6 * 1200
    first()
    assert list(W.asked.values())[0] == 1, list(W.asked.values())


def ask(carry, **cfg):
    p, n = [], []
    PC.carry_rule({"carry": carry, "civ_alert": cfg.pop("alert", False)}, NS(cfg={**PLANNER_CONFIG, **cfg}), p, n)
    return [x.action["type"] for x in p], [x.reason for x in p], n


@test("one artifact and one bag nobody can reach: not called for twice a day for ever, but looked at again in a week")
def _():
    env, W, first = game()
    W.add(1, "TOY", 99, "PutItemOnDisplay"), W.add(2, "BAG", 99), W.add(3, "BAG", 5)

    def asks():
        r = env.report()
        return ask({k: (dict(v) if k == "by" else v) for k, v in dict(r).items()})[0]
    assert asks() == ["carry_first"] and first().asked == 1
    r = env.report()
    assert (r.fresh_show, r.held, r.away) == (0, 1, 2) and asks() == [], dict(r)
    W.done(3, 20)
    assert asks() == [], "nothing else can be asked for"
    W.add(4, "BAG", 5)
    assert asks() == ["carry_first"]
    W.done(4, 20)
    W.t = W.t + 8 * 1200
    assert asks() == ["carry_first"]


@test("lua: what became of the marked jobs and of the others is told apart, also for one done between two reports")
def _():
    env, W, first = game()
    for i in range(1, 6):
        W.add(i, "BAG", 5)
    first()                                     # 1, 2, 3 marked; no report has seen them
    W.done(1, 20), W.done(2)
    r = env.report()
    assert (r.tried, r.came, r.gone, r.plain) == (3, 1, 1, 0), dict(r)
    W.done(4, 20), W.done(5)
    r = env.report()
    assert (r.plain, r.plain_came, r.came) == (2, 1, 1), dict(r)
    W.done(3)
    assert env.report().by is None              # (never an empty table: Python would read a list)
    assert first().rejected


@test("the class takes only spare places and is wired: action, dry run, section, words, the self-test")
def _():
    donow = (ROOT / "lua/ai-feat-donow.lua").read_text(encoding="utf-8")
    assert "stores  = {rank = 8, days = 14, spare = true}" in donow
    built = (ROOT / "lua/ai-feat-built.lua").read_text(encoding="utf-8")
    assert built.count("carry_first") == 3 and "carry = function()" in built
    import selftest_dry
    from features import f_built
    assert "carry_first" in Path(selftest_dry.__file__).read_text(encoding="utf-8")
    assert "carry_first" in f_built.FEATURE["words"] and "carry" in f_built.FEATURE["sections"]


@test("the rule: asks while places are free, not in an alarm, not switched off, not once the mark proved useless")
def _():
    c = {"waiting": 70, "by": {"powder": 5, "goblets": 30, "library": 4}, "show": 1, "held": 0, "fresh_show": 0}
    got, why, _n = ask(c)
    assert got == ["carry_first"] and "5 powder" in why[0] and "30 cups" in why[0] and "1 artifact" in why[0], why
    assert ask({**c, "held": 3})[0] == [] and ask({**c, "held": 3, "fresh_show": 1})[0] == ["carry_first"]
    for off in ({"carry_first_on": False}, {"orders_donow_on": False}, {"alert": True}, {"alert": None}):
        assert ask(c, **off)[0] == [], off
    assert ask({})[0] == [] and ask({"waiting": 4, "by": {"library": 4}, "show": 0})[0] == []
    got, _w, notes = ask({**c, "tried": 9, "came": 0, "gone": 9})
    assert got == [] and "moved none of 9" in notes[0]
    assert ask({**c, "tried": 20, "came": 1, "gone": 19})[0] == ["carry_first"]


@test("the kiln's level takes a place of the small needs' pool, as the paper shop's does (C: 10 of 12 refused, 254-257)")
def _():
    import planner_slots
    p = Proposal("kiln", {"type": "start_project", "kind": "workshops", "shops": ["Kiln"]}, "", 6)
    planner_slots.needs_pass({}, PLANNER_CONFIG, [p])
    assert p.action["need"] == "paper"


@test("an artifact whose put-on-display job waits for a hauler is not taken back after three days (C, 256), but after 28")
def _():
    import features.f_artifacts as FA
    year = 256 * 403200

    def do(days, why):
        st = {"job": {"item": 7, "b": 9, "at": year, "wu": 0.0, "name": "X", "held": "in_job"}}
        s = {"date": {"year": 256, "tick": int(days * TICKS_PER_DAY)}, "civ_alert": False,
             "artifacts": {"read_at": year + int(days * TICKS_PER_DAY),
                           "artifacts": [{"mine": True, "item_id": 7, "state": "in_job", "assigned": 9, "why_not": why}]}}
        FA.note_cycle(s, NS(ext={"artifacts": st}), {**PLANNER_CONFIG, "artifacts_wait_minutes": 0})
        return st["job"].get("do")
    assert do(10, ["assigned", "job_pending"]) is None
    assert do(29, ["assigned", "job_pending"]) == "unshow"
    assert do(10, ["in_job"]) == "unshow"


@test("firsts: a hospital full by DF's count with its goods still to be carried is no pass, and the fail says if the mark helped")
def _():
    lack, full = {"3": {"powder": [0, 5]}}, {"3": {}}
    row = {"hospitals": 1, "store": {}, "kiln": 1}
    a = {**row, "short": lack, "carry": {"waiting": 0, "by": None}}
    paper = {**row, "short": full, "carry": {"waiting": 6, "by": {"powder": 5, "goblets": 1}, "tried": 4, "came": 2, "gone": 1, "plain": 8, "plain_came": 1}}
    assert F.shown("hospital", a, paper, None) is None
    words = F.short_of("hospital", a, paper, None)
    assert "5 powder" in words and "4 were marked first: 2 came" in words and "1 of 8" in words, words
    there = {**paper, "carry": {"waiting": 1, "by": {"goblets": 1}}}
    assert "short of nothing" in F.shown("hospital", a, there, None)
    assert F.shown("hospital", a, {**row, "short": full}, None)            # (an older bridge: DF's count alone)


@test("no two groups of the bench share a scenario's name (0.109.2: orders' `first_place` hid the ruler's)")
def _():
    import scenario_defs as SD
    import scenario_orders as SO
    assert not set(F.SCENARIOS) & set(SO.SCENARIOS)
    assert SD.SCENARIOS["first_place"]["rule"]["kind"] == "first" and SD.SCENARIOS["shop_front"]["rule"]["kind"] == "shop_front"


@test("lua (review): another save loaded: the marks and the tally of the last one are gone, and the feature asks for it")
def _():
    env, w, first = game()
    w.add(1, "BAG", 5)
    first()
    env.report()
    assert env.TALLY.tried == 1 and env.ASKED[1]
    env.forget()
    assert env.TALLY.tried == 0 and env.ASKED[1] is None and env.report().gone == 0
    src = (ROOT / "lua" / "ai-feat-built.lua").read_text(encoding="utf-8")
    assert src.count("reqscript('ai-carry').forget()") == 2


if __name__ == "__main__":
    finish()
