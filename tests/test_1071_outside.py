"""(0.107) First contact with a real fort: the messenger written on his mission in
DF's own lists (the box in his row second), a run's screens kept, a mission looked
at again once the World screen is shut; the caravan's deal made when the goods
are there, nothing hauled after it, something to sell in the first autumn; and the
0.106 rules that could run on for ever (felling marks, trap parts, temples).

    python tests/test_1071_outside.py
"""

from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_106_built as TB  # noqa: E402
import test_106_homes as TH  # noqa: E402
import test_106_missions as TM  # noqa: E402  (its fake World screen: no "Done assigning" before a tick)
import test_106_trade as TT  # noqa: E402
import test_106_wood as TW  # noqa: E402
import memstore  # noqa: E402
import planner_built as pb  # noqa: E402
import planner_messenger as ME  # noqa: E402
import planner_trade_terms as T  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG, note_cycle  # noqa: E402
from planner_trade import _trade_rules  # noqa: E402
from strict_fakes import known  # noqa: E402

lst, clicks, send, LOG = TM.lst, TM.clicks, TM.send, TM.LOG
DAY = 1200

# DF's second list of each pair (the entity), and the vectors' insert and erase as DFHack gives them
DATA = r"""
local function methods(v)
  rawset(v, 'insert', function(self, at, x) assert(at == '#'); if G.no_insert then error('read only') end; G.push(self, x) end)
  rawset(v, 'erase', function(self, i)
    for k = i, self._n - 2 do self[k] = self[k + 1] end
    self[self._n - 1] = nil; self._n = self._n - 1
  end)
  return v
end
local ow, na = G.open_world, G.new_ac
G.open_world = function()
  ow()
  G.screen.messenger_ent = G.vec()
  for i = 1, #G.messengers do G.push(G.screen.messenger_ent, {id = G.ent or 200}) end
  if G.locked then G.screen.messenger_flag[0].LOCKED_IN = true end
end
G.new_ac = function(goal)
  na(goal)
  local ac = G.controllers[#G.controllers - 1]
  methods(ac.assigned_epp_epp_id)
  ac.assigned_epp_entity_id = methods(G.vec())
end
"""


def world(setup=""):
    env, G = TM.world(DATA + setup)
    env.DATA_TICK = True                       # (0.107.4) off by itself: missions_data
    return env, G


def ids(v):
    return [v[i] for i in range(v._n)]


# --- the messenger --------------------------------------------------------------------------

@test("Make contact with nothing of the left panel readable (all 29 runs of 5 Dec): his pair of ids written on the "
      "controller DF made, read back, then Done assigning; no click in the panel")
def _():
    env, G = world("G.people = {'???'}; G.dead = true")
    r, last = send(env, G)
    ac = G.controllers[0]
    assert last.result == "sent", dict(last)
    assert ids(ac.assigned_epp_epp_id) == [77] and ids(ac.assigned_epp_entity_id) == [200]
    assert lst(last.tick_by)[0].by == "data" and last.data_why is None and last.confirm_by is None
    assert not [c for c in clicks(G) if c[1] < 5], clicks(G)
    # the old way on that screen: stopped
    env, G = world("G.people = {'???'}; G.dead = true")
    env.DATA_TICK = False
    assert send(env, G)[1].step == "messenger"


@test("Done assigning never shows: the mission stands in the data, the screen is left and the controller seen once more; "
      "gone by then: stopped, 'lost', counted for the next wait")
def _():
    env, G = world("G.no_done = true")
    r, last = send(env, G)
    assert last.result == "sent" and last.confirm_by == "left" and G.screen is None, dict(last)
    assert ids(G.controllers[0].assigned_epp_epp_id) == [77] and last.sent_ac == G.controllers[0].id
    env, G = world("G.no_done = true; local g = G.env.require; G.env.require = function(n) local m = g(n); "
                   "if n ~= 'gui' then return m end; local f = m.simulateInput; m.simulateInput = function(s, k) f(s, k); "
                   "if k == 'LEAVESCREEN' then G.controllers._n = 0; G.controllers[0] = nil end end; return m end")
    r, last = send(env, G)
    assert last.result == "stopped" and last.reason == "lost" and last.stops == 1 and last.sent_ac is None, dict(last)
    assert G.screen is None


@test("nothing is written where DF's lists aren't as expected (locked in, another entity's, a list that takes nothing): "
      "his box is clicked as before, and why is said")
def _():
    for setup, why in (("G.locked = true", "locked"), ("G.ent = 999", "not the fort's own"), ("G.no_insert = true", "error")):
        env, G = world(setup)
        r, last = send(env, G)
        assert last.result == "sent" and why in last.data_why and lst(last.tick_by)[0].by == "Led Glidedgorges", (setup, dict(last))
        assert G.controllers[0].assigned_epp_epp_id._n == 1
        assert G.controllers[0].assigned_epp_entity_id._n == 0, setup


@test("DF takes him off again: the box is clicked in the same run; a run stopped later takes the pair off, and the empty "
      "mission away")
def _():
    env, G = world("local g = G.env.dfhack.gui; local foc = g.getCurFocus; g.getCurFocus = function() "
                   "local ac = G.screen and G.screen.selected_ac >= 0 and G.ac(); if ac and not G.took and ac.assigned_epp_epp_id._n == 1 then G.took = true; ac.assigned_epp_epp_id = G.vec(); "
                   "ac.assigned_epp_entity_id = G.vec() end return foc() end")
    r, last = send(env, G)
    assert last.result == "sent" and "off the mission again" in last.data_why and last.data_lost is True, dict(last)
    assert lst(last.tick_by)[0].by == "Led Glidedgorges"
    env, G = world(TM.REMOVE + "G.no_done = true")
    env.STEP_DEFS.confirm.check = TM.MS.LUA.eval("function() return 'bad', 'a surprise' end")
    r, last = send(env, G)
    assert last.result == "stopped" and last.removed is True and G.controllers._n == 0 and G.screen is None, dict(last)


@test("one run's log tells everything: each screen's rows and the lists' values, sent or stopped")
def _():
    env, G = world()
    send(env, G)
    run = G.files[LOG].runs[1]
    shots = {s.step: s for s in lst(run.shots)}
    assert {"new_mission", "messenger_before", "messenger_on", "confirm_before", "confirm"} <= set(shots), list(shots)
    assert any("Diplomacy" in r for r in lst(shots["new_mission"].rows)), lst(shots["new_mission"].rows)
    v = shots["messenger_before"].held
    assert lst(v.messenger_epp) == [77] and lst(v.messenger_ent) == [200] and lst(v.locked) == [False] and lst(v.ac.epp) == []
    assert lst(shots["messenger_on"].held.ac.epp) == [77] and lst(run.held.ac.ent) == [200]
    env, G = world("G.dead = true; G.locked = true")
    send(env, G)
    run = G.files[LOG].runs[1]
    assert run.result == "stopped" and "locked" in run.data_why and lst(run.shots) and lst(run.screen.rows)


@test("the brain: the switch is sent only to a bridge that has it; a mission written and never sent by DF in a season: "
      "the boxes next time; the log copied to the fort's own folder")
def _():
    s = TM.fort([])
    s["missions"]["send"].update(row_ticks=True, other_goals=True)       # (0.110 4.3: the errands are on)
    p: list = []
    ME.opts_rule(s, CFG, p, Memory())
    assert p == []
    on = {**CFG, "missions_data": True}            # (0.107.4: off in the config)
    s["missions"]["send"]["data_tick"] = True
    ME.opts_rule(s, on, p, Memory())
    assert p == []
    m = Memory()
    m.missions_seen = {}
    s["missions"]["send"]["last_by_goal"] = {"make_contact": {"result": "sent", "sent_ac": 90, "tick_by": [{"by": "data"}]}}
    s["missions"]["controllers"] = [{"id": 90, "goal": "DIPLOMACY", "departed": False, "epp": 1,
                                     "since": {"year": s["date"]["year"] - 1, "tick": 0}}]
    note_cycle(s, m)
    ME.opts_rule(s, on, p, m)
    assert p[0].action["data_tick"] is False, p
    m = Memory()
    m.missions_seen = {}
    s["missions"]["send"]["last_by_goal"] = {"make_contact": {"result": "stopped", "data_lost": True, "tick": 1}}
    note_cycle(s, m)
    assert m.missions_seen["data_failed"] is True
    with tempfile.TemporaryDirectory() as d:
        old, memstore.FORTS_DIR = memstore.FORTS_DIR, Path(d) / "forts"
        try:
            src = Path(d) / "df" / "dfhack-config" / "ai-overseer"
            src.mkdir(parents=True)
            (src / "mission-send.json").write_text("{}")
            key = "x#1"
            assert memstore.keep_bridge_file(Path(d) / "df", "mission-send.json", key) is True
            assert memstore.keep_bridge_file(Path(d) / "df", "mission-send.json", key) is False
            assert (memstore.fort_dir(key) / "mission-send.json").read_text() == "{}"
            assert memstore.keep_bridge_file(None, "mission-send.json", key) is False
        finally:
            memstore.FORTS_DIR = old


@test("the DF fields written are DF 53.17's")
def _():
    for t, f in (("army_controller", "assigned_epp_epp_id"), ("army_controller", "assigned_epp_entity_id"),
                 ("army_controller", "site_id"), ("army_controller", "goal")):
        assert known(t, f), (t, f)


# --- the caravan ------------------------------------------------------------------------------

def visit(**kw):
    """D, autumn 252: a caravan at the depot, the trader there."""
    s = copy.deepcopy(TT.DATA["states"]["D252"])
    s["trade"] = {"depot": True, "caravans": [{"civ": "The Moral Wire", "state": "AtDepot"}], "goods": 30, "at_depot": 40,
                  "goods_coming": 0, "trader": {"at_depot": True, "can_open": True, "fresh": True}}
    trader = kw.pop("trader", {})
    s["trade"].update(kw)
    s["trade"]["trader"].update(trader)
    return s


def types(s, m=None, cfg=CFG):
    p, notes = [], []
    _trade_rules(copy.deepcopy(s), cfg, 49, p, notes, None, m or TT.mem())
    return [x.action["type"] for x in p], notes


@test("after the deal nothing more is hauled out (380 hauls in the six forts of 5 Dec), unless another caravan is about; "
      "off: as before")
def _():
    s = visit(trader={"fresh": False})
    assert "bring_goods" not in types(s)[0]
    assert "bring_goods" in types(s, cfg={**CFG, "trade_stop_after_deal": False})[0]
    assert "bring_goods" in types(visit())[0], "before the deal: as before"
    s["trade"]["caravans"].append({"civ": "The Destined Snarl", "state": "Approaching"})
    assert "bring_goods" in types(s)[0]


@test("B, Malachite 253: the trader first there and the goods still on their way: the screen waits for them, three days at "
      "most; none there and none coming: it stays shut; an older bridge: as before")
def _():
    m = TT.mem()
    s = visit(at_depot=0, goods_coming=66)
    t, notes = types(s, m)
    assert "open_trade" not in t and any("66 of the fort's goods are still on their way" in n for n in notes), notes
    s["date"]["tick"] += 4 * DAY
    assert "open_trade" not in types(s, m)[0], "(0.118) nothing there to pay with: opened, the visit would be used up"
    s["trade"]["at_depot"] = 5
    assert "open_trade" in types(s, m)[0], "three days: opened with what there is"
    s["trade"]["trader"]["at_depot"] = False
    T.note_trade(s, m, CFG)
    assert "wait_since" not in T.ext(m), "the next wait is its own"
    assert "open_trade" in types(visit(at_depot=40, goods_coming=4))[0], "(0.118t) nine in ten of them there"
    t, notes = types(visit(at_depot=0, goods_coming=0, goods=0))
    assert "open_trade" not in t and any("none on the way" in n for n in notes)
    s = visit(at_depot=0)
    del s["trade"]["goods_coming"]
    assert "open_trade" in types(s)[0]
    assert "open_trade" in types(visit(at_depot=0, goods_coming=9), cfg={**CFG, "trade_goods_wait_days": 0})[0]


def first(day, m=None, cfg=CFG, **kw):
    """A fort of twelve in its first year."""
    s = {"date": {"year": 250, "tick": day * DAY, "season": "summer"}, "settings": {}, "orders": [],
         "dwarves": {"total": 12}, "stocks": {"drink": 100, "prepared_meals": 80}, "trade": {},
         "buildings": {"workshops": {"Craftsdwarfs": 1}}, "stone_use": {"usable": 60}}
    s.update(kw)
    p: list = []
    T.first_goods_rule(s, SimpleNamespace(memory=m or TT.mem(), cfg=cfg), p, [])
    return s, p


@test("the first autumn: rock mugs ordered in summer for a fort with nothing to sell, twice a year at most; not for a "
      "hungry fort, without stone, a shop or the season, nor with goods enough or crafts on order")
def _():
    m = TT.mem()
    s, p = first(110, m)
    assert [x.action for x in p] == [{"type": "work_order", "recipe": "stone_mugs", "amount": 12}]
    T.record_first_goods(p[0].action, {"ok": True}, m, 250 * 403200 + 110 * DAY)
    assert first(115, m)[1] == [] and len(first(135, m)[1]) == 1
    T.record_first_goods(p[0].action, {"ok": True}, m, 250 * 403200 + 135 * DAY)
    assert first(160, m)[1] == []
    assert first(60)[1] == [] and first(190)[1] == []
    for kw in ({"stocks": {"drink": 100, "prepared_meals": 10}}, {"stone_use": {"usable": 5}},
               {"buildings": {"workshops": {}}}, {"trade": {"depot": True, "goods": 31}},
               {"stocks": {"prepared_meals": 80}}, {"orders": None},
               {"orders": [{"recipe": "stone_mugs", "job": "MakeGoblet", "amount_left": 4, "by_ai": True}]}):
        assert first(110, **kw)[1] == [], kw
    assert first(110, cfg={**CFG, "trade_first_goods": 0})[1] == []
    assert first(110, cfg={**CFG, "trade_on": False})[1] == []


@test("three soldiers with bare hands: weapons before metal and cloth; three armed, or none on duty: at their old place")
def _():
    s = copy.deepcopy(TT.DATA["states"]["D252"])
    gear = s["military"]["gear"]
    gear.update(on_duty=4, armed=1, spare={**(gear.get("spare") or {}), "weapons": 0})

    def keys():
        return [(w["key"], w["count"]) for w in T.lacks(s, CFG, 49, {}, TT.mem())]
    k = [x[0] for x in keys()]
    assert k.index("WEAPON:METAL") < k.index("CLOTH") and ("WEAPON:METAL", 2) in keys() and ("WEAPON:METAL", 1) in keys(), keys()
    gear["armed"] = 3
    k = [x[0] for x in keys()]
    assert k.index("WEAPON:METAL") > k.index("CLOTH")


@test("lua: the report counts the goods on their way by the depot's own jobs")
def _():
    src = (ROOT / "lua" / "ai-trade.lua").read_text(encoding="utf-8")
    assert "BringItemToDepot" in src and "out.goods_coming = n" in src


# --- the rules that could run on for ever -------------------------------------------------------

@test("felling marks near the fort never pile up: those near a danger or cut off count to the cap (none is ever lifted)")
def _():
    assert TW.acts(TW.props(TW.state(near_all=5))[0], "fell_near") == [{"type": "fell_near", "count": 3}]
    assert TW.acts(TW.props(TW.state(near_all=11))[0], "fell_near") == [{"type": "fell_near", "count": 1}]
    assert not TW.acts(TW.props(TW.state(near_all=12))[0], "fell_near")
    lua, env, w, feat, labor, _f = TW.fort()
    w.dwarf(1, lua.table_from(["CUTWOOD"]))
    TW.tree(lua, w, 20)
    TW.tree(lua, w, 30)
    w.job(30, 5, None)
    w.job(200, 5, None)
    r = feat.report()
    assert (r.open, r.near_all) == (2, 1), dict(r)


@test("trap parts when the report doesn't say how many are in store: ordered once in 28 days, not each time the order ends")
def _():
    s = TB.state(planned=TB.waiting(3), killzones={"entrances": [], "scanned": False})
    c = TB.ctx()
    act, short, _w = pb.trap_parts(s, c.memory, c.cfg)
    assert act["recipe"] == "wooden_trap_balls" and short == 3
    pb.record(act, {"ok": True}, c.memory, 250 * 403200)
    assert pb.trap_parts(s, c.memory, c.cfg)[0] is None
    assert pb.trap_parts(TB.state(day=30, planned=TB.waiting(3), killzones={}), c.memory, c.cfg)[0] is not None
    s["killzones"] = {"trap_weapons": 0}
    assert pb.trap_parts(s, c.memory, c.cfg)[0] is not None, "read: none in store: ordered again"


@test("two temples in a row given up unbuilt: a rest, not a third dig the next week")
def _():
    m = Memory()
    s = TH.b("254-summer")
    note_cycle(s, m, CFG)
    book = m.ext["homes"]
    day = 0
    for n in (1, 2):
        s2 = TH.days(s, day)
        act = TH.temple(s2, m)[0]
        assert len(act) == 1, n
        book["temple"] = {"at": TH.abs_tick(s2), "id": 70 + n, "n": 2, "badly": 19, "tries": 0}
        note_cycle(TH.days(s, day + 1), m, CFG)
        note_cycle(TH.days(s, day + 9), m, CFG)
        day += 10
    assert TH.temple(TH.days(s, day + 30), m)[0] == [] and book["temple"]["judged"]


if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    finish()
