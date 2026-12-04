"""(G2) Fort A, 2 Dec (0.105.149): entrance 1, a cavern entrance on the
cavern way's door tile (x111 y156 z137), read closing on a "waiting" door for
600+ game days; gate_jobs asked every ~10 real minutes to "resume its
suspended building job" and was refused each time ("no suspended job at the
1 piece(s) planned there"); its drawbridge 419 (the way's own) waited on an
AI gate lever (223) whose link job never finished. A forgotten beast came in
that way.

  1. the scan keeps the cavern way's own pieces out of the gates' books
     (pending_ids, waiting, bridges_unworked): they close the entrance as the
     way's (cavern_way, way_pending, way_waiting, way_unworked);
  2. gate_jobs by the planned piece's jobs (entrances[].pending_jobs): a dead
     plan (no job) replanned, a standing job not "resumed", past 30 days a
     loud line and a replan; a refusal held by the attempt ledger;
  3. a lever's stalled link job: cancelled (the way's piece, a target out of
     reach, two weeks standing) or resumed (suspended), with the cause named.

    python tests/test_g2_gate_jobs.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

import planner  # noqa: E402
from planner import Memory, PLANNER_CONFIG, TICKS_PER_DAY, Proposal, abs_tick  # noqa: E402
from planner_core import NEEDS_YOU, note_refusal  # noqa: E402
import planner_gates as PG  # noqa: E402
import planner_gate_jobs as GJ  # noqa: E402
import planner_gate_waits as GW  # noqa: E402
import planner_gates_why as WHY  # noqa: E402
from planner_core_outcomes import _record_any_outcome  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)
D = TICKS_PER_DAY
LUA = ROOT / "lua"


def fort(tick=100000, fps=None) -> dict:
    s = copy.deepcopy(BASE)
    s["date"] = dict(s["date"], year=271, tick=tick, season="summer")
    s = planner.normalize(s)
    if fps is not None:
        s["perf"] = {"fps": fps}
    return s


def at(s, dt):
    s2 = copy.deepcopy(s)
    s2["date"]["tick"] = s["date"]["tick"] + dt
    return s2


def entrance(days=9, jobs=None, ids=(410,), **kw) -> dict:
    e = {"id": 1, "kind": "cavern", "x": 111, "y": 156, "z": 137, "closing": True, "closing_days": days,
         "waiting": {"door": 1}, "pending_ids": list(ids)}
    if jobs is not None:
        e["pending_jobs"] = dict(zip(("suspended", "active", "none"), jobs))
    e.update(kw)
    return e


def parts_rule(s, es, m, parts=None):
    props, notes = [], []
    PG._gate_parts_rule(s, {"parts": parts or {"doors": 1}}, es, 0, props, notes, m)
    return [p for p in props if p.rule == "gate_jobs"], notes


def peace() -> Memory:
    m = Memory()
    m.quiet_cycles = 999
    return m


# --- 2. gate_jobs by the planned piece's jobs ------------------------------------------------------

@test("gate_jobs: a planned door with no building job at all is replanned, never 'resumed'")
def _():
    s, m = fort(), peace()
    props, notes = parts_rule(s, [entrance(9, jobs=(0, 0, 1))], m)
    assert len(props) == 1, props
    a = props[0].action
    assert a["type"] == "free_gate_jobs" and a.get("replan") is True, a
    assert a["entrance_id"] == 1 and "entrance_spot" not in a, a     # (select() stamps the spot)
    assert "resume" not in props[0].reason and "dead plan" in props[0].reason, props[0].reason
    assert any("no building job at all" in n for n in notes), notes


@test("gate_jobs: a job that stands unsuspended is not 'resumed'; said, nothing proposed (under 30 days)")
def _():
    s, m = fort(), peace()
    props, notes = parts_rule(s, [entrance(12, jobs=(0, 1, 0))], m)
    assert props == [], [p.action for p in props]
    assert any("stands unsuspended" in n and "nothing to resume" in n for n in notes), notes


@test("gate_jobs: a suspended job is resumed as before; an older bridge (no pending_jobs) too")
def _():
    for jobs in ((1, 0, 0), None):
        props, _ = parts_rule(fort(), [entrance(9, jobs=jobs)], peace())
        assert len(props) == 1 and not props[0].action.get("replan"), (jobs, props)
        assert "resume its suspended building job" in props[0].reason


@test("gate_jobs: past 30 days (fort A: 442-588) a LONG WAIT line under Needs you and a replan, not the resume")
def _():
    s, m = fort(), peace()
    for jobs in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        props, notes = parts_rule(s, [entrance(442, jobs=jobs)], peace())
        assert len(props) == 1 and props[0].action.get("replan") is True, (jobs, props)
        assert props[0].reason.startswith("LONG WAIT") and "resume its suspended" not in props[0].reason
        assert any(n.startswith(NEEDS_YOU) and "LONG WAIT" in n for n in notes), notes
    # an older report (the jobs unknown): the resume and the kept Needs you, as before
    props, notes = parts_rule(s, [entrance(442, jobs=None)], peace())
    assert len(props) == 1 and not props[0].action.get("replan"), props
    assert not any("LONG WAIT" in n for n in notes), notes
    # the same pieces replanned lately: not asked again until the pace is over
    props, _ = parts_rule(s, [entrance(442, jobs=(0, 0, 1))], m)
    assert props
    props, _ = parts_rule(at(s, 2 * D), [entrance(444, jobs=(0, 0, 1))], m)
    assert props == [], "replanned two days ago: the next scan shows the new plan"
    props, _ = parts_rule(at(s, 8 * D), [entrance(450, jobs=(0, 0, 1))], m)
    assert props, "a week on, the same pieces still there: asked again"


@test("gate_jobs: a refusal is held by the attempt ledger (fort A: refused every ~10 real minutes for hours)")
def _():
    s, m = fort(fps=60), peace()
    sent = 0
    for i in range(36):                         # 6 h, a cycle each 10 real minutes (36000 ticks at 60 fps)
        si = at(s, i * 36000)
        props, notes = parts_rule(si, [entrance(442 + i, jobs=(0, 1, 0))], m)
        for p in props:
            sent += 1
            p.action["entrance_spot"] = "111,156,137"      # as select() stamps it
            note_refusal(m, p, {"ok": False, "rejected": True,
                                "error": "no suspended job at the 1 piece(s) planned there: 1 whose job stands "
                                         "unsuspended (no builder has come)"}, abs_tick(si), state=si)
    assert 1 <= sent <= 8, sent                  # was 36
    # what is held is said
    props, notes = parts_rule(at(s, 35 * 36000 + 10), [entrance(480, jobs=(0, 1, 0))], m)
    assert props or any("was refused" in n for n in notes), notes


@test("gate_jobs: the replan done (cancelled) forgets what the AI built there, so the gate is planned again")
def _():
    s = fort()
    s["entrances"] = {"scanned": True, "entrances": [entrance(442, jobs=(0, 0, 1))]}
    m = Memory()
    m.gates_fortified = {"112,156,137": "plain", "40,50,170": "plain"}
    m.gates_fortified_ticks = {"112,156,137": 1, "40,50,170": 1}
    m.gate_doors_requested = ["111,157,137", "40,50,170"]
    m.gate_part_extra = {"111,156,137|door": 5}
    a = {"type": "free_gate_jobs", "entrance_id": 1, "entrance_spot": "111,156,137", "replan": True}
    _record_any_outcome(a, {"ok": True, "cancelled": 1}, s, m, abs_tick(s))
    assert list(m.gates_fortified) == ["40,50,170"], m.gates_fortified
    assert m.gate_doors_requested == ["40,50,170"] and m.gate_part_extra == {}
    assert m.rescan_entrances is True
    # a refusal or a dry run forgets nothing
    m.gates_fortified["112,156,137"] = "plain"
    _record_any_outcome(a, {"ok": False, "error": "x"}, s, m, abs_tick(s))
    _record_any_outcome(dict(a, dry_run=True), {"ok": True, "cancelled": 1}, s, m, abs_tick(s))
    assert "112,156,137" in m.gates_fortified


# --- 1. the cavern way's own pieces ----------------------------------------------------------------

@test("cavern way: an entrance closing on the way's own pieces gets no gate_jobs; its why names the way")
def _():
    s, m = fort(), peace()
    # the scan now: the way's door and drawbridge kept out of waiting / pending_ids / bridges_unworked
    e = {"id": 1, "kind": "cavern", "x": 111, "y": 156, "z": 137, "closing": True, "closing_days": 600,
         "cavern_way": True, "way_pending": [410], "way_waiting": {"door": 1}, "way_unworked": [419],
         "bridges_unworked": [], "door_spots": 0}
    s["cavern_way"] = {"state": "door_building"}
    props, notes = parts_rule(s, [e], m)
    assert props == [], props
    loud = [n for n in notes if n.startswith(NEEDS_YOU) and "cavern way's" in n]
    assert loud and "door_building" in loud[0] and "600 days" in loud[0], notes
    why = WHY._entrance_why(s, m, CFG, e)
    assert "cavern way's own gate" in why and "1 door" in why and "lever link" in why, why
    # under 30 days: no Needs you line
    _, notes = parts_rule(s, [dict(e, closing_days=5)], m)
    assert not any("cavern way's" in n for n in notes), notes


# --- 3. a lever's stalled link job -----------------------------------------------------------------

def lever_fort(link, serves=(1, 2)):
    s = fort()
    s["entrances"] = {"scanned": True, "free_mechanisms": 4, "entrances": [],
                      "unlinked_levers": [{"id": 223, "x": 111, "y": 148, "z": 167, "built": True, "jobs": 1,
                                           "serves": list(serves), "link": dict(link)}]}
    return s


def links(s, m):
    props, notes = [], []
    GW.link_jobs_rule(s, m, props, notes)
    return props, notes


@test("lever link: a link job to the cavern way's own drawbridge (fort A: 223 -> 419) is cancelled, the cause named")
def _():
    s, m = lever_fort({"job_id": 7, "target": 419, "target_kind": "bridge", "way": True, "reach": True}), peace()
    props, notes = links(s, m)
    assert len(props) == 1, props
    a = props[0].action
    assert a == {"type": "free_gate_jobs", "link_lever": 223, "entrance_id": 1, "cancel_link": True,
                 "link_target": 419}, a
    assert "cavern way's own bridge 419" in props[0].reason, props[0].reason
    assert "lever:223>419" not in m.gate_failures      # the way's own: no gates' link to wait for


@test("lever link: a target out of the lever's walk group: cancelled, and the next link to it waits, said")
def _():
    s, m = lever_fort({"job_id": 7, "target": 500, "target_kind": "bridge", "reach": False}), peace()
    props, notes = links(s, m)
    assert props and props[0].action.get("cancel_link") is True
    assert "can't get there" in props[0].reason
    assert "lever:223>500" in m.gate_failures and m.gate_failure_ticks["lever:223>500"] == abs_tick(s)
    assert any(n.startswith(NEEDS_YOU) for n in notes), notes
    # the gate lever rule then links nothing to it for gate_retry_ticks (its own key)
    assert "walk" in m.gate_failures["lever:223>500"]


@test("lever link: suspended: resumed; standing: waits, then cancelled after two weeks with its cause")
def _():
    s, m = lever_fort({"job_id": 7, "target": 500, "target_kind": "bridge", "suspended": True,
                       "reach": True}), peace()
    props, _ = links(s, m)
    assert props and "cancel_link" not in props[0].action and "suspended" in props[0].reason
    s, m = lever_fort({"job_id": 8, "target": 500, "target_kind": "bridge", "reach": True}), peace()
    assert links(s, m)[0] == []
    assert links(at(s, 5 * D), m)[0] == []
    props, notes = links(at(s, 15 * D), m)
    assert props and props[0].action.get("cancel_link") is True, props
    assert "has stood 15 days" in props[0].reason and "no mechanic has taken it" in props[0].reason
    # a new job (another id) counts from now
    s2 = lever_fort({"job_id": 9, "target": 500, "target_kind": "bridge", "reach": True})
    assert links(at(s2, 16 * D), m)[0] == []


@test("lever link: the entrance's why names the stalled link's cause (not 'the AI places and links one')")
def _():
    s, m = lever_fort({"job_id": 7, "target": 500, "target_kind": "bridge", "reach": False}), peace()
    e = {"id": 1, "kind": "cavern", "x": 111, "y": 156, "z": 137, "closing": False, "bridges_unworked": [500],
         "lever_wait_days": 54}
    why = WHY._entrance_why(s, m, CFG, e)
    assert "waits on a lever's link" in why and "can't get there" in why, why
    s["entrances"]["unlinked_levers"] = []
    assert "the AI places and links one" in WHY._entrance_why(s, m, CFG, e)


@test("lever link: a refused fix is held by the ledger, not asked each cycle")
def _():
    s, m = lever_fort({"job_id": 7, "target": 419, "target_kind": "bridge", "way": True}), peace()
    props, _ = links(s, m)
    note_refusal(m, props[0], {"ok": False, "rejected": True, "error": "no AI gate lever 223"}, abs_tick(s), state=s)
    props, notes = links(at(s, 100), m)
    assert props == [] and any("refused" in n for n in notes), (props, notes)


# --- the Lua side (texts always; lupa where installed) ---------------------------------------------

@test("Lua: the scan keeps the way's pieces out of the gates' books, reports them and the pieces' jobs")
def _():
    scan = (LUA / "ai-gates-scan.lua").read_text(encoding="utf-8")
    i = scan.index("function find_entrances")
    body = scan[i:i + 9000]
    assert "way_pieces()" in body and "way_piece(b, way)" in body
    j = body.index("if nb and wp then")
    way_branch = body[j:body.index("elseif nb then", j)]
    assert "pending_ids" not in way_branch and "bridges_unworked" not in way_branch
    assert "way_pending" in way_branch and "way_unworked" in way_branch
    assert "pending_jobs" in body
    hub = (LUA / "ai-gates.lua").read_text(encoding="utf-8")
    assert "jobs = nj, suspended = ns" in hub
    wings = (LUA / "ai-gates-wings.lua").read_text(encoding="utf-8")
    for f in ("pending_jobs = e.pending_jobs", "way_pending = e.way_pending", "way_unworked = e.way_unworked"):
        assert f in wings, f
    works = (LUA / "ai-gates-works.lua").read_text(encoding="utf-8")
    assert "link = okl and link or nil" in works and "function link_job_report" in works
    act = (LUA / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    assert "replan = a.replan == true" in act and "link_lever = tonumber(a.link_lever)" in act


def lua_rt():
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        return None
    return LuaRuntime(unpack_returned_tuples=True)


def chunk(path: str, start: str, end: str) -> str:
    src = (LUA / path).read_text(encoding="utf-8")
    i = src.index(start)
    return src[i:src.index(end, i)]


@test("Lua (lupa): way_piece matches a piece by its tile and kind, a pending one by what")
def _():
    L = lua_rt()
    if L is None:
        return
    L.execute("function key(x, y, z) return x .. ',' .. y .. ',' .. z end")
    L.execute(chunk("ai-gates-scan.lua", "function way_piece(b, way)", "-- (G2) Does this opening"))
    way = L.eval("{['111,156,137'] = 'door', ['111,149,137'] = 'bridge'}")
    wp = L.eval("way_piece")
    mk = L.eval("function(kind, what, x, y, z) return {kind = kind, what = what, x1 = x, y1 = y, z = z} end")
    assert wp(mk("pending", "door", 111, 156, 137), way) == "door"
    assert wp(mk("door", None, 111, 156, 137), way) == "door"
    assert wp(mk("bridge", None, 111, 149, 137), way) == "bridge"
    assert wp(mk("pending", "wall", 111, 156, 137), way) is None
    assert wp(mk("door", None, 112, 156, 137), way) is None


@test("Lua (lupa): free_gate_jobs' link fix cancels or resumes the lever's link job")
def _():
    L = lua_rt()
    if L is None:
        return
    L.execute("""
        removed = {}
        local job = {id = 7, job_type = 5, flags = {suspend = true}}
        lever = {id = 223, name = 'AI gate lever', jobs = {job}}
        df = {job_type = {LinkBuildingToTrigger = 5},
              building = {find = function(id) if id == 223 then return lever end end}}
        dfhack = {job = {removeJob = function(j) table.insert(removed, j.id) end}}
        GATES = {}
    """)
    L.execute(chunk("ai-gates-stuck.lua", "function fix_link_job", "function free_gate_jobs"))
    fix = L.eval("fix_link_job")
    r = fix(223, False, False)
    assert r.ok and r.unsuspended_link == 1 and L.eval("lever.jobs[1].flags.suspend") is False
    r = fix(223, False, False)
    assert not r.ok and "not suspended" in r.error
    r = fix(223, True, True)
    assert r.ok and r.dry_run and L.eval("#removed") == 0
    r = fix(223, True, False)
    assert r.ok and r.cancelled_link == 1 and L.eval("removed[1]") == 7 and L.eval("GATES.rescan") is True
    assert not fix(9, True, False).ok


if __name__ == "__main__":
    finish()
