"""(item5) One artifact given a put-on-display job again and again.

Evidence, fort C (30 Nov): "Nationscribed goes on display in the library
(behind doors, no visitors)", action display_artifact item 24186 building 493,
answered ok (kind pedestal) about 44 times an hour, each time with a new job
id (2665325 at 23:52:43, 2667312 at 00:04:57, 2676805 at 00:12:00, 2677362 at
00:13:38): the job made, then gone, and the planner asked again.

  * brain (brain/planner_artifacts.py note_display_tries, called from
    note_cycle): an ok is not an effect; a later report with the artifact
    still loose and no job waiting books "done, nothing changed" in the
    attempt ledger (planner_attempts); 3 in a row hold that item onto that
    display a game day (an hour of real time at least), then a season,
    doubling; said once with the bridge's reasons. A waiting job, a cached
    section read before the try, an artifact on display: nothing booked.
  * Lua (lua/ai-artifacts.lua): no second job while one waits for the item
    (ok, already); each job remembered by item (tries); the report's why_not
    codes / why words / display facts (job waiting or gone, forbidden, held,
    in a container, a book, out of reach).

    python tests/test_item5_artifact_repeat.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import (PLANNER_CONFIG, Memory, plan, record, select, note_cycle, abs_tick,  # noqa: E402
                     TICKS_PER_DAY, TICKS_PER_YEAR)
import planner_artifacts as PA  # noqa: E402
import planner_attempts as A  # noqa: E402
import digest  # noqa: E402

CFG = dict(PLANNER_CONFIG, artifacts_on=False)   # (0.106) the old way, artifacts_on off
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
ITEM, PED, PED2 = 24186, 493, 494
LUA = (ROOT / "lua" / "ai-artifacts.lua").read_text(encoding="utf-8")


def section(state="loose", displays=(PED,), extra=None, read_at=None, more=()):
    a = {"id": 40, "item_id": ITEM, "mine": True, "state": state, "kind": "WEAPON", "name": "Nationscribed"}
    a.update(extra or {})
    sec = {"artifacts": [a] + [dict(x) for x in more],
           "rooms": [{"zone_id": 11, "type": "LIBRARY", "secure": True, "visitors": False, "displays": len(displays),
                      "outside": False, "doors": 1, "openings": 0}],
           "displays": [{"id": d, "zone_id": 11, "kind": "pedestal", "items": 0, "ai": True, "built": True}
                        for d in displays],
           "free": {"pedestal": 0, "case": 0}, "api": {"display_job": True}, "counts": {"total": 1 + len(more)}}
    if read_at is not None:
        sec["read_at"] = read_at
    return sec


def fort(days=0.0, fps=None, **kw):
    s = copy.deepcopy(BASE)
    s["date"] = dict(s["date"], year=250, tick=200000, season="summer")
    t = abs_tick(s) + int(days * TICKS_PER_DAY)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    if fps is not None:
        s["perf"] = {"fps": fps}
    stamped = kw.pop("stamp", True)
    sec = section(read_at=t if stamped else None, **kw)
    s["artifacts"] = sec
    return digest.normalize(s)


def cycle(s, m, job, book=True):
    """One overseer cycle: bookkeeping, plan, select, the bridge's ok. Returns
    (asked, notes, held lines)."""
    notes = note_cycle(s, m, CFG) if book else []
    props, pnotes = plan(s, m, CFG)
    props = [p for p in props if p.rule == "artifact_display"]
    allowed, held = select(props, s, m, CFG)
    for p in allowed:
        record([(p, {"ok": True, "job_id": job, "item_id": p.action["item_id"],
                     "building_id": p.action["building_id"], "kind": "pedestal", "name": "Nationscribed"})], s, m, CFG)
    return allowed, notes + pnotes, held


@test("the repeat reproduced: without the after-report check the same artifact is asked for every cycle (C: 44 "
      "an hour); with it, 3 tries, then held, said once")
def _():
    m = Memory()
    asked = 0
    for i in range(44):
        allowed, _, _ = cycle(fort(i * 1.05), m, 2665325 + i, book=False)
        asked += len(allowed)
    assert asked >= 40, asked               # the bug: an ok taken for an effect (only the loop guard, if any, slows it)
    m = Memory()
    asked, said = [], []
    for i in range(44):
        allowed, notes, held = cycle(fort(i * 1.05), m, 2665325 + i)
        asked += [i for p in allowed]
        said += [n for n in notes if ("put-on-display job" in n or "itself is held" in n) and "held" in n]
    # (item16) one display (as A): the streak's first hold on it holds the item itself (a week and 6 real
    # hours, doubling) rather than the ledger's game day then a season (tests/test_item16_loops.py)
    assert asked == [0, 1, 2], asked
    assert len(said) == 1 and "Nationscribed" in said[0] and "the only display" in said[0], said
    rec = A.ledger_book(m)[A.attempt_key({"type": "display_artifact", "item_id": ITEM, "building_id": PED})]
    assert rec["o"] == "none" and rec["s"] == 3, rec
    assert PA.item_held(m, fort(44 * 1.05), ITEM)["k"] == "streak"


@test("a fast fort (fps 15, a game day in 80 s): the first hold is an hour of real time, a game month at most (0.107.2)")
def _():
    m = Memory()
    asked = 0
    for i in range(44):                      # 44 cycles a day apart: about an hour of real time
        allowed, _, _ = cycle(fort(i * 1.0 + 0.01 * i, fps=15), m, 2665325 + i)
        asked += len(allowed)
    assert asked == 3, asked
    rec = A.ledger_book(m)[A.attempt_key({"type": "display_artifact", "item_id": ITEM, "building_id": PED})]
    assert rec["u"] - rec["at"] == 28 * 1200, rec


@test("the ledger's own held line is not said beside the rule's (said once); the hold's line names the item")
def _():
    m = Memory()
    lines = []
    for i in range(6):
        _, notes, held = cycle(fort(i * 1.05), m, 100 + i)
        lines += notes + held
    import planner_refusal_streak as rs
    lines += rs.notes(m, CFG)
    assert not any(ln.startswith("held: display artifact") for ln in lines), lines
    # (item16) one display: the item's own hold is the line said (once), not the ledger's
    assert sum("was given a put-on-display job" in ln or "the artifact itself is held" in ln for ln in lines) == 1, lines
    assert any("Nationscribed" in ln for ln in lines), lines


@test("no effect only from a later report: a waiting job, the artifact displayed, a cached section read before "
      "the try book nothing; an older bridge (no read_at, no display facts) still counted")
def _():
    key = A.attempt_key({"type": "display_artifact", "item_id": ITEM, "building_id": PED})

    def after(s2):
        m = Memory()
        cycle(fort(0), m, 1)
        assert A.ledger_book(m)[key]["o"] == "ok"
        note_cycle(s2, m, CFG)
        return A.ledger_book(m)[key]["o"]
    assert after(fort(1)) == "none"
    assert after(fort(1, extra={"display": {"pending": True, "job_id": 1}, "why_not": ["job_pending"]})) == "ok"
    assert after(fort(1, state="in_job")) == "ok"
    assert after(fort(1, state="displayed", extra={"building_id": PED})) == "ok"
    s = fort(1)
    s["artifacts"]["read_at"] = abs_tick(fort(0)) - 5      # read before the try (a cached section)
    assert after(s) == "ok"
    assert after(fort(1, stamp=False)) == "none"
    # a waiting job: not proposed at all
    props, _ = plan(fort(1, extra={"display": {"pending": True}, "why_not": ["job_pending"]}), Memory(), CFG)
    assert not [p for p in props if p.rule == "artifact_display"], props


@test("held pairs are skipped: the same artifact onto another free display, else the next artifact; the note "
      "carries the bridge's reasons")
def _():
    m = Memory()
    why = {"why": "its put-on-display job is gone (cancelled, or the item never placed)",
           "why_not": ["job_gone"], "display": {"pending": False, "tries": 3, "building_id": PED}}
    said = []
    for i in range(3):
        _, notes, _ = cycle(fort(i * 1.05, extra=why, displays=(PED, PED2)), m, 10 + i)
        said += notes
    said += note_cycle(fort(3.15, extra=why, displays=(PED, PED2)), m, CFG)
    assert any("job is gone" in n for n in said), said
    props, _ = plan(fort(3.2, extra=why, displays=(PED, PED2)), m, CFG)
    acts = [p.action for p in props if p.rule == "artifact_display"]
    assert acts == [{"type": "display_artifact", "item_id": ITEM, "building_id": PED2}], acts
    other = {"id": 41, "item_id": 555, "mine": True, "state": "loose", "kind": "WEAPON", "name": "Other"}
    props, _ = plan(fort(3.2, extra=why, more=[other]), m, CFG)
    acts = [p.action for p in props if p.rule == "artifact_display"]
    assert acts == [{"type": "display_artifact", "item_id": 555, "building_id": PED}], acts
    # no memory (an old caller): proposes as before
    props, notes = [], []
    PA._artifact_rule(fort(3.2, extra=why), CFG, props, notes, {"display_artifacts": True})
    assert [p.action["item_id"] for p in props] == [ITEM]


# --- Lua ---------------------------------------------------------------------------------

class _NS:
    pass


def _artifacts_fake():
    """tests/test_artifacts.py's fake fort and helpers, without running its tests (its head only)."""
    src = (ROOT / "tests" / "test_artifacts.py").read_text(encoding="utf-8")
    ns = {"__name__": "test_artifacts_fake", "__file__": str(ROOT / "tests" / "test_artifacts.py")}
    exec(compile(src[:src.index("# --- 1. the report")], "test_artifacts_head", "exec"), ns)
    t = _NS()
    t.__dict__.update(ns)
    return t


def lua_world():
    TA = _artifacts_fake()
    lua, env, w = TA.world()
    TA.first(env, w, lua, 0)
    TA.temple(lua, w, kind="LIBRARY")
    d = w.display(TA.T(lua, {"x": 11, "y": 11}))
    w.with_jobs(d)
    reg = env.registry()
    reg.displays[1] = d.id
    w.site["ai-overseer/artifacts"] = reg
    it = w.art(TA.T(lua, {"id": 3, "name": "Nationscribed"}))
    return TA, lua, env, w, d, it


@test("lua: no second put-on-display job while one waits for the item (ok, already); a job gone: a new one, the "
      "tries counted; the report says waiting, then gone")
def _():
    need_lua()
    TA, lua, env, w, d, it = lua_world()
    go = lambda: TA.py(env.display_artifact(TA.T(lua, {"item_id": it.id, "building_id": d.id}), False))  # noqa: E731
    r = go()
    assert r["ok"] and not r.get("already") and r["tries"] == 1, r
    first_job = r["job_id"]
    rep = TA.py(env.report())
    row = [a for a in rep["artifacts"] if a["item_id"] == it.id][0]
    assert row["why_not"][0] == "job_pending" and row["display"]["pending"] is True, row
    assert rep["counts"]["display_pending"] == 1
    r = go()
    assert r["ok"] and r["already"] and r["job_id"] == first_job and len(TA.py(w.jobs)) == 1, r
    # the job cancelled: off the building, the item free again
    d.jobs[1] = None
    it.flags.in_job = False
    rep = TA.py(env.report())
    row = [a for a in rep["artifacts"] if a["item_id"] == it.id][0]
    assert row["state"] == "loose" and row["why_not"][0] == "job_gone", row
    assert "gone" in row["why"] and row["display"]["tries"] == 1 and row["display"]["pending"] is False, row
    assert rep["counts"]["display_gone"] == 1
    r = go()
    assert r["ok"] and not r.get("already") and r["tries"] == 2 and r["job_id"] != first_job, r


@test("lua: the reasons read: forbidden, held by someone, in a container, a book (a bookcase's), out of reach; "
      "the game unable to say: no reason, nothing breaks")
def _():
    need_lua()
    TA, lua, env, w, d, it = lua_world()
    forb = w.art(TA.T(lua, {"id": 6, "flags": {"artifact": True, "forbid": True}}))
    held = w.art(TA.T(lua, {"id": 7, "holder_u": {"id": 1}, "flags": {"artifact": True, "in_inventory": True}}))
    book = w.art(TA.T(lua, {"id": 8, "kind": "BOOK"}))
    rows = {a["item_id"]: a for a in TA.py(env.report())["artifacts"]}
    assert "why_not" not in rows[it.id], rows[it.id]            # nothing to say yet
    assert rows[forb.id]["why_not"] == ["forbidden"]
    assert rows[held.id]["why_not"] == ["held"] and "holds it" in rows[held.id]["why"]
    assert rows[book.id]["why_not"] == ["written"] and "bookcase" in rows[book.id]["why"]
    env.dfhack["items"]["getContainer"] = lua.eval("function(it) if it.id == %d then return {id = 1} end end" % it.id)
    rows = {a["item_id"]: a for a in TA.py(env.report())["artifacts"]}
    assert rows[it.id]["why_not"] == ["in_container"], rows[it.id]
    env.dfhack["items"]["getContainer"] = None
    TA.py(env.display_artifact(TA.T(lua, {"item_id": it.id, "building_id": d.id}), False))
    d.jobs[1] = None
    it.flags.in_job = False
    env.danger_spots = lua.eval("function() return {{x = 2, y = 2, z = 100}} end")
    rows = {a["item_id"]: a for a in TA.py(env.report())["artifacts"]}
    assert rows[it.id]["why_not"] == ["job_gone", "near_danger"], rows[it.id]


@test("lua source: the job list walk, the tries and the reasons guarded (pcall); under 60 KB")
def _():
    assert "function display_jobs_by_item()" in LUA and "df.global.world.jobs.list" in LUA
    assert "pcall(note_try, it.id, b.id, job.id)" in LUA and "pending_job(it, b, display_jobs_by_item(), d)" in LUA
    assert "pcall(why_not, it, st, d, by_item)" in LUA
    assert len(LUA.encode("utf-8")) < 60 * 1024


if __name__ == "__main__":
    finish()
