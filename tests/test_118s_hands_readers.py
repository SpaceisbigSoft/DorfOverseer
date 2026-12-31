"""(0.118s) What two outside readers found in labours, crews and work orders, and the logs bear out: a carpenter of the
crew, a measure that sees who works at a furnace, a remade order not held by the one it replaces, a spare copy that books no
rest, pieces made and used at once.

    python tests/test_118s_hands_readers.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import planner  # noqa: E402,F401
import order_effect as OE  # noqa: E402
import planner_bench_crew as BC  # noqa: E402
import planner_order_hands as OH  # noqa: E402
import planner_order_life as L  # noqa: E402
import planner_orders as PO  # noqa: E402
from planner import Memory, select  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick  # noqa: E402
import test_110_orders_crew as OC  # noqa: E402
import test_113_food_orders as FO  # noqa: E402
import test_item8_burial as B8  # noqa: E402
import test_order_loop as LOOP  # noqa: E402

CFG = dict(PLANNER_CONFIG)
SEEN = {"carpenter": 0, "crafter": 0, "farmhand": 0}


@test("crew: beds and barrels untaken two days get a carpenter; an older bridge is not asked for one, nor with the switch off")
def _():
    def after(cfg=CFG, seen=SEEN):
        m, jobs = Memory(), {"CARPENTER": (3, 0)}
        OC.crew(OC.fort(100, jobs, seen, civ=20), m, cfg)
        return OC.crew(OC.fort(103, jobs, seen, civ=20), m, cfg)
    assert after() == {"carpenter": 1}, after()
    assert after(seen={}) is None and after(dict(CFG, orders_crew_more_on=False)) is None


@test("lua: the crew's carpenter does carpentry and nothing else, and has all his work back after")
def _():
    src = (ROOT / "lua" / "ai-feat-bench_crew.lua").read_text(encoding="utf-8")
    old = OC.WORLD
    OC.WORLD = old.replace("'STONECUTTER'}", "'STONECUTTER', 'CARPENTER'}").replace("WEAVING = 4}", "WEAVING = 4, CARPENTRY = 5}")
    try:
        G, E, act, _lua = OC.world()
    finally:
        OC.WORLD = old
    G.u[2].skill[5] = 7
    r = act(carpenter=1)
    assert r.ok and G.who() == "2carpenter" and G.labs(2) in ("CARPENTER", "CARPENTER DIAGNOSE"), (G.who(), G.labs(2))
    act(carpenter=0)
    assert "HAUL_ITEM" in G.labs(2)
    for t in BC.TRADES:                                  # the two files name the same trades and labours
        row = src.split(f"    {t} = {{labors = {{", 1)[1].split("}", 1)[0]
        assert tuple(x.strip().strip("'") for x in row.split(",")) == BC.TRADES[t], t


def measure(**jobs):
    s = OC.fort(100, {}, civ=20)
    s["orders"] = [{"id": 1, "by_ai": True, "recipe": "smelt_ore", "amount_left": 3,
                    "jobs": dict({"n": 2, "working": 0, "suspended": 0, "at_id": 95}, **jobs)}]
    s["order_desk"] = {"workshops": [{"id": 95, "jobs": 3, "type": "Craftsdwarfs"}]}
    m = Memory()
    m.order_watch = {"1": {"since": abs_tick(s) - 6 * TICKS_PER_DAY}}
    OH.note(s, {}, m, CFG)
    return s["order_hands"]


@test("measure: a furnace or a bench without a job list, somebody at work there: not left alone, its line told apart")
def _():
    d = measure(at_busy=True)
    assert (d["left"], d["untaken_pct"], d.get("behind_pct")) == (0, 100.0, 100.0), d
    d = measure()
    assert (d["left"], d["untaken_pct"], d.get("behind_pct")) == (1, 100.0, 0.0), d


@test("lua: an untaken job says whether another at its bench has a dwarf")
def _():
    t = LOOP.LUA.table_from
    link, bench = None, t({"id": 5, "getType": LOOP.LUA.eval("function() return 1 end"), "type": 1})
    jobs = [t({"id": i, "order_id": o, "flags": t({"suspend": False}), "w": w, "b": bench, "job_type": 1}) for i, o, w in ((1, 7, None), (2, 8, True))]
    bench["jobs"] = t(jobs)
    for j in reversed(jobs):
        link = t({"item": j, "next": link})
    env = LOOP.ENV
    keep = env.df, env.dfhack
    env.df = LOOP.LUA.eval("""function(l) return {building_type = {'Furnace'}, workshop_type = {'Farmers'}, unit_labor = {}, job_skill = {},
        global = {world = {jobs = {list = {next = l}}}}} end""")(link)
    env.dfhack = LOOP.LUA.eval("{job = {getWorker = function(j) return j.w end, getHolder = function(j) return j.b end}, units = {getCitizens = function() return {} end}}")
    try:
        by = env.order_jobs(t({"7": True, "8": True}))
        assert by[7].at_id == 5 and by[7].at_busy is True and by[8].at_busy is None
        jobs[1]["w"] = None
        assert env.order_jobs(t({"7": True}))[7].at_busy is None
    finally:
        env.df, env.dfhack = keep


@test("a stone order taken off for want of its stone is made again at once: its own claim no longer holds the stone")
def _():
    s = B8.b_orders(recipe="stone_table", amount_left=20, amount_total=20, usable=20)
    m, props = B8.watched(s, 30), []
    m.order_watch["2498"].update(left=20, what="stone_table")
    PO._order_remake_rule(s, m, CFG, props)
    assert [p.action["type"] for p in props] == ["cancel_work_order", "work_order"], props
    go, held = select(props, s, m, CFG)
    assert [p.action["type"] for p in go] == ["cancel_work_order", "work_order"], (go, held)


@test("a spare copy taken off books no rest while its like stands; the last one taken off does")
def _():
    m = Memory()
    row = lambda i: {"id": i, "by_ai": True, "recipe": "weave_plant_cloth", "amount_left": 5, "amount_total": 5}  # noqa: E731
    def look(day, *ids):  # noqa: E306
        s = FO.fort(day)
        s["orders"] = [row(i) for i in ids]
        L.note(s, {}, m, CFG)
        return abs_tick(s)
    def off(i, now):  # noqa: E306
        L.record({"type": "cancel_work_order", "order_id": i}, {"ok": True, "cancelled": True}, m, now)
    off(1, look(100, 1, 2))
    now = look(101, 2)
    assert not m.ext["order_tally"].get("rest"), m.ext["order_tally"]
    off(2, now)
    look(102)
    assert m.ext["order_tally"].get("rest")


def cloth_order(i, material, **changes):
    return {"id": i, "by_ai": True, "recipe": "weave_plant_cloth", "material": material,
            "amount_left": 5, "amount_total": 5, **changes}


@test("order life converts live replacement materials once across many removed orders")
def _():
    memory = Memory()
    s = FO.fort(100)
    removed = [cloth_order(i, f"gone-{i}") for i in range(20)]
    live = [cloth_order(i, f"live-{i}") for i in range(20, 56)]
    s["orders"] = removed + live
    L.note(s, {}, memory, CFG)
    for row in removed:
        L.record({"type": "cancel_work_order", "order_id": row["id"]}, {"ok": True}, memory, abs_tick(s))
    s = FO.fort(101)
    s["orders"] = live
    calls = 0

    def called(code, _offset, fn, value):
        nonlocal calls
        if code.co_filename == L.__file__ and fn is str and type(value) is str and value.startswith("live-"):
            calls += 1

    monitoring = sys.monitoring
    tool = monitoring.PROFILER_ID
    monitoring.use_tool_id(tool, "round2 order material counts")
    try:
        monitoring.register_callback(tool, monitoring.events.CALL, called)
        monitoring.set_events(tool, monitoring.events.CALL)
        L.note(s, {}, memory, CFG)
    finally:
        monitoring.set_events(tool, 0)
        monitoring.register_callback(tool, monitoring.events.CALL, None)
        monitoring.free_tool_id(tool)
    assert calls == len(live), calls
    assert len(memory.ext[L.TALLY]["rest"]) == len(removed)


@test("order life preserves first 40 characters, manual and repeating filters, and malformed saved keys")
def _():
    memory, state = Memory(), {}
    s = FO.fort(100)
    prefix = "P" * 40
    s["orders"] = [cloth_order(1, prefix + " old"), cloth_order(2, "other"), cloth_order(3, "manual"),
                   cloth_order(4, "repeat"), cloth_order(5, ""), cloth_order(6, "future")]
    L.note(s, state, memory, CFG)
    for row in s["orders"]:
        L.record({"type": "cancel_work_order", "order_id": row["id"]}, {"ok": True}, memory, abs_tick(s))
    memory.ext[L.BOOK]["open"]["6"]["at"] += 3 * TICKS_PER_DAY
    s = FO.fort(101)
    now = abs_tick(s)
    s["orders"] = [cloth_order(7, prefix + " new"), cloth_order(8, prefix + " duplicate"), cloth_order(9, "manual", by_ai=False),
                   cloth_order(10, "repeat", repeats=True), cloth_order(11, None)]
    assert L.note(s, state, memory, CFG) == []
    assert L.note(s, state, memory, CFG) == []          # repeated report does not book a second rest
    assert json.dumps(state[L.BOOK], sort_keys=True) == json.dumps(s[L.BOOK], sort_keys=True)
    book = memory.to_dict()["ext"]
    assert list(book[L.BOOK]["open"]) == ["7", "8", "11"]
    assert book[L.TALLY]["recent"] == "ttttt"
    assert book[L.TALLY]["rest"] == {
        f"weave_plant_cloth|{mat}": [1, now, 4] for mat in ("other", "manual", "repeat")
    }

    # An older entry may omit m. Its raw None never matches the live empty key.
    s = FO.fort(102)
    s["orders"] = [cloth_order(7, prefix), cloth_order(8, prefix), cloth_order(12, "")]
    old = memory.ext[L.BOOK]["open"]["11"]
    old.pop("m")
    old["end"] = "taken off"
    L.note(s, state, memory, CFG)
    assert memory.ext[L.TALLY]["rest"]["weave_plant_cloth|"] == [1, abs_tick(s), 4]

    # A non-string legacy recipe can still match the same raw live recipe.
    memory.ext[L.BOOK]["open"]["13"] = {"r": 90, "m": "", "n": 5, "left": 5, "at": abs_tick(s), "end": "taken off"}
    s["orders"].append(cloth_order(14, None, recipe=90))
    L.note(s, state, memory, CFG)
    assert "90|" not in memory.ext[L.TALLY]["rest"]


@test("steel made and forged away before the order was judged: it made something, whatever the count says")
def _():
    e = {"r": "steel", "p": 0, "at": 1}
    OE._look({"military": {"gear": {"bars": {"STEEL": 0}}}}, e, {"amount_left": 5, "amount_total": 5})
    assert not e.get("up")
    OE._look({"military": {"gear": {"bars": {"STEEL": 0}}}}, e, {"amount_left": 4, "amount_total": 5})
    assert e.get("up") == 1


if __name__ == "__main__":
    finish()
