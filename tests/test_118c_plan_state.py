"""(0.118c) The plan's packages held against the code: a built cure nobody could switch on, a check that waited for an action
nobody sends, the masterpieces nobody counted (6.6), and the working state read from logs (tools/working_state.py).

    python tests/test_118c_plan_state.py
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import overseer  # noqa: E402,F401
import features  # noqa: E402
import effects  # noqa: E402
import planner_waits as W  # noqa: E402
import switches_off as so  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

features.load()


@test("every package on trial is there, off as shipped, and docs/unseen.md says what shows it; a squad trained in part is one of them")
def _():
    unseen = (ROOT / "docs" / "unseen.md").read_text(encoding="utf-8")
    assert "gear_life_share_on" in so.TRIAL
    for n in so.TRIAL:
        assert PLANNER_CONFIG.get(n) is False and f"`{n}`" in unseen, n


@test("a rule said to wait for its switch waits for one that is off")
def _():
    for rule, (why, wait, _t) in W.WAITS.items():
        if why == "off":
            for name in re.findall(r"\b(\w+_on) (?:False|on trial)", wait):
                assert PLANNER_CONFIG.get(name) is False, (rule, name)
    assert W.WAITS["clothes_home"][0] == "occasion"


@test("autochop switched off by the birds' rule is looked at afterwards: the action is `tool`, asked by tree_autochop")
def _():
    e = next(e for q in effects.load() for e in q["effects"] if e["what"] == "autochop is off")
    act = {"type": "tool", "name": "autochop", "enabled": False}
    assert e["action"] == act["type"] and effects.applies(e, act, {"ok": True}, "tree_autochop")
    assert not effects.applies(e, {"type": "tool", "name": "seedwatch", "enabled": True}, {"ok": True}, "tools")
    assert e["check"]({}, {"tools": {"autochop": False}}, act, {}) is True


LUA = r"""
local function find(t) return {find = function(id) return t[id] end} end
local names = {[1] = 'MASTERPIECE_CREATED_ITEM', [2] = 'MASTERPIECE_CREATED_ENGRAVING', [3] = 'MASTERPIECE_CREATED_ITEM_IMPROVEMENT'}
local function vec(l) local t = setmetatable({}, {__len = function() return #l end}); for i, v in ipairs(l) do t[i - 1] = v end return t end
EV, HF, ORDER = {}, {}, {}
function event(id, kind, site) EV[id] = {site = site, getType = function() return kind end} end
function maker(id, ids) HF[id] = {id = id, info = {masterpieces = ids and {events = vec(ids)} or nil}} end
function citizen(hf) ORDER[#ORDER + 1] = {u = {hist_figure_id = hf}} end
df = {global = {plotinfo = {site_id = 9}}, historical_figure = find(HF), history_event = find(EV), history_event_type = names}
"""


@test("masterpieces: made here by those who live here, by kind; read on from the last look; an older save or a lost event does no harm")
def _():
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        print("SKIPPED: no lupa")
        return
    text = (ROOT / "lua" / "ai-homes-furnish.lua").read_text(encoding="utf-8")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(LUA + text[text.index("MASTER_LOOKS = "):text.index("-- The citizens' taste, summed")])
    g = lua.globals()
    for i, (kind, site) in enumerate([(1, 9), (2, 9), (2, 9), (3, 9), (1, 4)]):
        g.event(i, kind, site)
    lua.execute("maker(50, {0, 1, 4}) maker(51, {2, 77}) maker(52, nil) for _, h in ipairs({50, 51, 52, 53}) do citizen(h) end")
    r = g.masterpieces(g.ORDER)
    assert (r.n, r.makers, r.by["item"], r.by["engraving"], r.partial) == (3, 2, 1, 2, None), dict(r.by)
    assert g.masterpieces(g.ORDER).n == 3                              # not counted again
    lua.execute("maker(50, {0, 1, 4, 3})")
    assert g.masterpieces(g.ORDER).by["improvement"] == 1
    lua.execute("maker(50, {0})")                                      # an older save loaded
    r = g.masterpieces(g.ORDER)
    assert (r.n, r.by["item"], r.by["engraving"]) == (2, 1, 1)
    lua.execute("MASTER, MASTER_LOOKS = {}, 1")
    assert g.masterpieces(g.ORDER).partial is True and g.masterpieces(g.ORDER).n == 2       # over two calls
    whole = text[text.index("function citizens_taste("):]
    assert "out.masterpieces = master" in whole[:whole.index("\nend")]


@test("gems set are counted in goods and in furniture (3.1): games 7 and 8 set eight, booked as furniture, and the page read 0")
def _():
    from types import SimpleNamespace as NS
    import planner_order_life as L
    m = NS(ext={L.TALLY: {"recent": "", "by": {"encrust_goods": [1, 2, 0, 5, "done"], "encrust_furniture": [2, 4, 0, 6, "done"]}}})
    assert L.summary(m, 0, 0, dict(PLANNER_CONFIG))["gems_set"] == 6


@test("6.6 is on the morning page: the need to craft, copies, own works, masterpieces")
def _():
    q = next(q for q in effects.load() if q["package"] == "6.6")
    r = {"dwarves": {"total": 50}, "needs": {"needs": {"CraftObject": {"badly": 10}}}, "paper": {"writing": {"copies": 3, "own": 0}},
         "citizens_taste": {"masterpieces": {"n": 12}}}
    assert [m["read"](r) for m in q["measures"]] == [20.0, 3, 0, 12]
    assert [m["read"]({}) for m in q["measures"]] == [None] * 4


def fort(label="A", years=1.0, deaths=(), rules=(), kinds=None, **measures):
    names = {"wells": "wells that give water", "drink": "percent of the drink of one kind", "meals": "percent of the meals that are good",
             "sad": "unhappy or worse, % of the citizens"}
    return {"label": label, "years": years, "deaths": list(deaths), "rules": {r: {"types": {r: 1}} for r in rules}, "kinds": kinds or {},
            "ledger": True, "errors": {}, "measures": [{"file": "x", "name": names[k], "days": v} for k, v in measures.items()]}


def state(forts, more=None):
    import working_state as S
    blank = {"dug": 0, "dug_days": 0, "met": 0, "hours": 1.0}
    return {r["area"]: r["state"] for r in S.state(forts, {f["label"]: {**blank, **(more or {})} for f in forts})}


@test("the working state: holds only where every fort does and enough was read; what the logs can't say is said")
def _():
    import working_state as S
    dead = {"class": "neglect", "why": "died of thirst", "cause": "THIRST"}
    x = state([fort(years=2.0)])
    assert len(x) == len(S.LINES) == 14 and x["Deaths"] == S.LITTLE and x["Food and drink"] == S.ELSEWHERE and x["Defence"] == S.ELSEWHERE
    assert state([fort(years=30.0)])["Deaths"] == S.HOLDS and state([fort(years=2.0, deaths=[dead])])["Deaths"] == S.MISSED
    good = fort("A", wells=[[2, 400, 80]], drink=[[50, 9, 9]], meals=[[60, 9, 9]], sad=[[4, 300, 84]])
    x = state([good], {"dug": 900, "dug_days": 200, "met": 0, "hours": 80.0})
    assert [x[k] for k in ("Water", "Food and drink", "Mood", "Digging", "Running")] == [S.HOLDS] * 5, x
    assert x["World"] == S.ELSEWHERE and x["Ruler"] == S.ELSEWHERE
    x = state([good, fort("B", wells=[[0, 100, 40], [1, 300, 44]], drink=[[70, 9, 9]], meals=[[60, 9, 9]], sad=[[4, 300, 84], [40, 2, 0]])],
              {"dug": 100, "dug_days": 200})
    assert [x[k] for k in ("Water", "Food and drink", "Mood", "Digging", "Running")] == [S.MISSED, S.MISSED, S.LITTLE, S.MISSED, S.LITTLE], x
    assert state([fort(wells=[[0, 300, 80]], rules=["found_fort"])])["Water"] == S.ELSEWHERE       # its first year
    assert state([fort(deaths=[dead])])["Water"] == S.MISSED
    assert state([fort(kinds={"ruler": 3})], {"met": 2})["Ruler"] == S.HOLDS and state([fort(kinds={"ruler": 3})])["Ruler"] == S.MISSED


@test("the journal's own: tiles by dig_month, works a ruler's steps ended, the longest run without a gap")
def _():
    import working_state as S
    with tempfile.TemporaryDirectory() as d:
        rows = [{"time": "2026-12-26T01:00:00", "kind": "dig_month", "tiles": 90, "days": 28}, {"time": "2026-12-26T01:15:00", "kind": "event"},
                {"time": "2026-12-26T01:30:00", "kind": "ruler", "what": "closed", "result": "met", "did": 2},
                {"time": "2026-12-26T03:00:00", "kind": "ruler", "what": "closed", "result": "met", "did": 0},
                {"time": "2026-12-26T03:10:00", "kind": "dig_month", "tiles": 60, "days": 28}]
        (Path(d) / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        assert S.journal({"folder": d}) == {"dug": 150, "dug_days": 56, "met": 1, "hours": 0.5}


if __name__ == "__main__":
    finish()
