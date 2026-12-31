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
    load = link.get("load", "map-1")
    s["entrances"] = {"scanned": True, "free_mechanisms": 4, "entrances": [], "link_load": load,
                      "unlinked_levers": [{"id": 223, "x": 111, "y": 148, "z": 167, "built": True, "jobs": 1,
                                           "serves": list(serves), "link": {**link, "load": load}}]}
    return s


def links(s, m):
    props, notes = [], []
    GW.link_jobs_rule(s, m, props, notes)
    return props, notes


@test("N1.1: selector holds a hatch cancellation without recording that it happened")
def _():
    from planner_core import cooldown_key

    s = lever_fort({"job_id": 7, "target": 500, "target_kind": "hatch", "reach": False, "load": "map-1"})
    m = peace()
    props, notes = links(s, m)
    m.last_fired[cooldown_key(props[0])] = abs_tick(s)
    picked, held = planner.select(props, s, m)
    assert not picked and any("waiting for its cooldown" in line for line in held), (picked, held)
    assert not m.gate_failures and not m.gate_failure_ticks
    assert not any(n.startswith(NEEDS_YOU) for n in notes), notes


@test("lever link: a link job to the cavern way's own drawbridge (fort A: 223 -> 419) is cancelled, the cause named")
def _():
    s, m = lever_fort({"job_id": 7, "target": 419, "target_kind": "bridge", "way": True, "reach": True}), peace()
    props, notes = links(s, m)
    assert len(props) == 1, props
    a = props[0].action
    assert a == {"type": "free_gate_jobs", "link_lever": 223, "entrance_id": 1, "cancel_link": True,
                 "link_target": 419, "link_job": 7, "link_load": "map-1"}, a
    assert "cavern way's own bridge 419" in props[0].reason, props[0].reason
    assert not m.gate_failures      # the way's own: no gates' link to wait for
    planner.record([(props[0], {"ok": True, "cancelled_link": 1, "lever_id": 223, "job_id": 7,
                               "target_id": 419, "link_load": "map-1"})], s, m)
    assert not m.gate_failures and not m.gate_failure_ticks


@test("N1.1: only a fresh exact live removal starts the relink delay")
def _():
    s, m = lever_fort({"job_id": 7, "target": 500, "target_kind": "bridge", "reach": False}), peace()
    props, notes = links(s, m)
    assert props and props[0].action.get("cancel_link") is True
    assert "can't get there" in props[0].reason
    key = GW.link_cancel_key(223, 500, "map-1")
    assert not m.gate_failures and not m.gate_failure_ticks
    assert not any(n.startswith(NEEDS_YOU) for n in notes), notes
    live = {"ok": True, "cancelled_link": 1, "lever_id": 223, "job_id": 7, "target_id": 500, "link_load": "map-1"}
    p = props[0]
    for r in ({"ok": False, "rejected": True}, {"ok": None}, {"ok": True, "would_cancel_link": 1},
              dict(live, lever_id=224), dict(live, job_id=8), dict(live, target_id=501), dict(live, link_load="map-2"),
              dict(live, dry_run=True), dict(live, again=True), dict(live, rejected=True)):
        planner.record([(p, r)], s, m)
        assert not m.gate_failures and not m.gate_failure_ticks, r
        assert not any(n.startswith(NEEDS_YOU) for n in links(s, m)[1]), r
    dry = Proposal(p.rule, dict(p.action, dry_run=True), p.reason, p.priority)
    planner.record([(dry, live)], s, m)
    assert not m.gate_failure_ticks
    receipt_state = at(s, 70)
    cfg = dict(CFG, gate_retry_ticks=3 * D)
    planner.record([(p, live)], receipt_state, m, cfg)
    assert m.gate_failures[key].startswith("the link job 7 was cancelled")
    assert m.gate_failure_ticks[key] == abs_tick(receipt_state)
    notices = [n for n in links(receipt_state, m)[1] if n.startswith(NEEDS_YOU)]
    assert len(notices) == 1 and "can't get there" in notices[0] and "retry after 3 day" in notices[0], notices
    assert "can't get there" in m.gate_failures[key]
    planner.record([(p, dict(live, again=True))], at(s, 120), m)
    assert m.gate_failure_ticks[key] == abs_tick(receipt_state)
    assert not any(n.startswith(NEEDS_YOU) for n in links(at(s, 120), m)[1])
    e = {"id": 1, "kind": "surface", "x": 70, "y": 120, "z": 167, "bridges_unworked": [500]}
    s["entrances"]["unlinked_levers"] = []
    s["entrances"]["free_levers"] = [{"id": 223, "x": 111, "y": 148, "z": 167}]
    from planner_killzone import _link_rule

    killzones = {"entrances": [dict(e, drawbridge={"id": 500, "built": True, "linked": False})]}
    assert not _link_rule(at(s, 70 + 3 * D - 1), killzones, [], m, cfg)
    zone_retry = []
    assert _link_rule(at(s, 70 + 3 * D), killzones, zone_retry, m, cfg)
    assert zone_retry[0].action["target_id"] == 500
    assert _link_rule(s, killzones, [], None, cfg)
    retry = []
    PG._lever_rule(s, m, cfg, [e], abs_tick(receipt_state) + 3 * D - 1, retry)
    assert not retry
    PG._lever_rule(s, m, cfg, [e], abs_tick(receipt_state) + 3 * D, retry)
    assert len(retry) == 1 and retry[0].action.get("target_id") == 500, retry
    old_key = GW.link_cancel_key(223, 500, "previous-load")
    m.gate_failures[old_key], m.gate_failure_ticks[old_key] = "previous cancellation", abs_tick(s)
    planner.record([(retry[0], {"ok": True})], at(receipt_state, 3 * D), m)
    assert key not in m.gate_failures and key not in m.gate_failure_ticks
    assert old_key not in m.gate_failures and old_key not in m.gate_failure_ticks


@test("N1.1: gate lever rule off and old reports offer no link repair")
def _():
    s, m = lever_fort({"job_id": 7, "target": 500, "reach": False}), peace()
    s["entrances"]["scanned_tick"] = abs_tick(s)
    rules = planner.player_rules(s)
    for enabled in (False, True):
        props, notes = [], []
        PG._gate_rules(s, m, CFG, dict(rules, gate_lever=enabled), False, props, notes)
        assert any(p.action.get("cancel_link") is True for p in props) == enabled, props
    del s["entrances"]["unlinked_levers"][0]["link"]["load"]
    assert links(s, m)[0] == []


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
    reloaded = lever_fort({"job_id": 8, "target": 500, "reach": True, "load": "map-2"})
    assert links(at(reloaded, 16 * D), m)[0] == []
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


def link_lua():
    L = lua_rt()
    if L is None:
        return None
    L.execute("""
        removed = {}
        function make_job(id, target)
            return {id = id, job_type = 5, flags = {suspend = true},
                    general_refs = {{building_id = target, getType = function() return 11 end}}}
        end
        lever = {id = 223, name = 'AI gate lever', jobs = {make_job(7, 500)}}
        df = {job_type = {LinkBuildingToTrigger = 5}, general_ref_type = {BUILDING_TRIGGERTARGET = 11},
              building = {find = function(id) if id == 223 then return lever end end}}
        dfhack = {job = {removeJob = function(j)
            if fail_remove == 'throw' then error('game refusal') end
            if fail_remove == 'false' then return false end
            table.insert(removed, j.id)
            table.remove(lever.jobs, 1)
            return true
        end}}
        site = {}
        U = {site_get = function(key, default) return site[key] or default end,
             site_put = function(key, value) site[key] = value; return true end,
             abs_tick = function() return game_tick end}
        GATES = {}
        function reqscript(name) return {free_gate_jobs = free_gate_jobs} end
    """)
    L.execute((LUA / "ai-gates-links.lua").read_text(encoding="utf-8"))
    L.execute(chunk("ai-gates-works.lua", "local link_load_seed", '-- (fix148 B7) The "AI gate'))
    L.execute(chunk("ai-gates-stuck.lua", "function free_gate_jobs", "function arm()"))
    source = (LUA / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    start = source.index("function act_free_gate_jobs(a)")
    L.execute(source[start:source.index("\nend", start) + len("\nend")])
    return L


@test("Lua (lupa): free_gate_jobs preserves legacy resume and requires identity for cancellation")
def _():
    L = link_lua()
    if L is None:
        return
    call = L.eval("act_free_gate_jobs")
    legacy = L.table(link_lever=223)
    r = call(legacy)
    assert r.ok and r.unsuspended_link == 1 and L.eval("lever.jobs[1].flags.suspend") is False
    r = call(legacy)
    assert not r.ok and "not suspended" in r.error
    legacy.cancel_link = True
    assert not call(legacy).ok and L.eval("#removed") == 0
    assert not call(L.table(link_lever=9)).ok, "no such lever"


@test("Lua (lupa): N1.1 checks job, target and load at the bridge and leaves replacement jobs alone")
def _():
    L = link_lua()
    if L is None:
        return
    report = L.eval("link_job_report(lever)")
    call = L.eval("act_free_gate_jobs")
    args = L.table(link_lever=223, link_job=report.job_id, link_target=report.target, link_load=report.load)
    for job_id, target in ((8, 500), (7, 501), (8, 501)):
        L.execute(f"lever.jobs = {{make_job({job_id}, {target})}}")
        for cancel in (False, True):
            args.cancel_link = cancel
            r = call(args)
            assert r.rejected and r.stale[1] == "entrances"
            assert L.eval("#removed == 0 and #lever.jobs == 1 and lever.jobs[1].flags.suspend")
    L.execute("lever.jobs = {make_job(7, 500)}; invalidate_gate_link_load()")
    assert call(args).rejected and L.eval("#removed == 0 and #lever.jobs == 1")


@test("Lua (lupa): N1.1 dry, false and throwing removals leave the exact job available for one real removal")
def _():
    L = link_lua()
    if L is None:
        return
    report = L.eval("link_job_report(lever)")
    call = L.eval("act_free_gate_jobs")
    args = L.table(link_lever=223, link_job=report.job_id, link_target=report.target, link_load=report.load,
                   cancel_link=True, dry_run=True)
    r = call(args)
    assert r.ok and r.dry_run and r.would_cancel_link == 1 and r.cancelled_link is None
    assert L.eval("#removed == 0 and #lever.jobs == 1 and not GATES.rescan")
    args.dry_run = False
    for value in ("false", "throw"):
        L.globals().fail_remove = value
        r = call(args)
        assert not r.ok and r.cancelled_link is None
        assert L.eval("#removed == 0 and #lever.jobs == 1 and not GATES.rescan")
    L.globals().fail_remove = None
    r = call(args)
    assert r.ok and r.cancelled_link == 1 and (r.lever_id, r.job_id, r.target_id, r.link_load) == (223, 7, 500, report.load)
    assert L.eval("#removed == 1 and removed[1] == 7 and #lever.jobs == 0 and GATES.rescan")
    assert call(args).rejected and L.eval("#removed") == 1


@test("N1.1: a verified targetless job can be cancelled, unlike an unread or replaced target")
def _():
    L = link_lua()
    if L is None:
        return
    call = L.eval("act_free_gate_jobs")
    L.execute("lever.jobs[1].general_refs = {}")
    report = L.eval("link_job_report(lever)")
    assert report.target is None and report.target_missing is True
    state = lever_fort({"job_id": report.job_id, "target_missing": True, "load": report.load})
    memory = peace()
    proposals, notes = links(state, memory)
    proposal, = proposals
    assert proposal.action["link_target_missing"] is True and proposal.action["cancel_link"] is True
    assert "link_retry" not in proposal.action and not notes
    args = L.table_from(proposal.action)
    L.execute("lever.jobs[1].general_refs = {{getType = function() error('unread target') end}}")
    unread = L.eval("link_job_report(lever)")
    assert not unread.target_missing and unread.target is None
    assert call(args).rejected and L.eval("#removed") == 0
    assert not links(lever_fort({"job_id": 7, "load": report.load}), peace())[0]
    L.execute("lever.jobs = {make_job(7, 501)}")
    assert call(args).rejected and L.eval("#removed") == 0
    L.execute("lever.jobs[1].general_refs = {}")
    args.dry_run = True
    assert call(args).would_cancel_link == 1 and L.eval("#removed") == 0
    args.dry_run = False
    result = call(args)
    assert result.ok and result.target_missing is True and L.eval("#removed") == 1
    planner.record([(proposal, dict(result))], state, memory)
    assert not memory.gate_failure_ticks


@test("N1.1: the old load's delayed cancellation reply cannot hold a relink after reload")
def _():
    L = link_lua()
    if L is None:
        return
    L.execute((LUA / "ai-action-book.lua").read_text(encoding="utf-8"))
    L.execute("dfhack.onStateChange = {}; SC_MAP_UNLOADED = 1; SC_MAP_LOADED = 2")
    lifecycle = (LUA / "ai-gates-stuck.lua").read_text(encoding="utf-8")
    L.execute(lifecycle[lifecycle.rindex("if dfhack and dfhack.onStateChange then"):])
    old = L.eval("link_job_report(lever)")
    s = lever_fort({"job_id": old.job_id, "target": old.target, "load": old.load, "reach": False})
    L.globals().game_tick = abs_tick(s)
    m = peace()
    props, _ = links(s, m)
    p = props[0]
    call = L.eval("function(a) return once(a, act_free_gate_jobs, '0.110.0') end")
    request = dict(p.action, _n="old", _v="0.110.0")
    r = call(L.table_from(request))
    assert r.ok and L.eval("#removed == 1 and #lever.jobs == 0")
    receipt = {key: r[key] for key in ("ok", "cancelled_link", "lever_id", "target_id", "job_id", "link_load")}

    L.execute("dfhack.onStateChange['ai-gates-save'](SC_MAP_UNLOADED); lever.jobs = {make_job(7, 500)}; site = {}")
    new = L.eval("link_job_report(lever)")
    assert (new.job_id, new.target) == (old.job_id, old.target) and new.load != old.load
    assert call(L.table_from(dict(request, _n="queued"))).rejected
    replay = call(L.table_from(request))
    assert replay.ok and replay.again
    planner.record([(p, dict(receipt, again=replay.again))], s, m)
    assert not m.gate_failure_ticks
    assert L.eval("#removed == 1 and #lever.jobs == 1")

    planner.record([(p, receipt)], s, m)  # The recorder still has the report from the old load.
    e = {"id": 1, "kind": "surface", "x": 70, "y": 120, "z": 167, "bridges_unworked": [500]}
    after = copy.deepcopy(s)
    after["entrances"].update(unlinked_levers=[], free_levers=[{"id": 223}], link_load=new.load)
    current = peace()
    planner.record([(p, receipt)], after, current)
    assert not current.gate_failure_ticks
    assert not any(n.startswith(NEEDS_YOU) for n in links(after, m)[1])
    retry = []
    PG._lever_rule(after, m, CFG, [e], abs_tick(after), retry)
    assert any(p.action.get("target_id") == 500 for p in retry), retry


@test("N1.1: a cancellation in the saved game holds after reload until the original deadline")
def _():
    L = link_lua()
    if L is None:
        return
    call = L.eval("act_free_gate_jobs")
    old = L.eval("link_job_report(lever)")
    state = lever_fort({"job_id": old.job_id, "target": old.target, "load": old.load, "reach": False})
    L.globals().game_tick = abs_tick(state)
    proposals, _ = links(state, peace())
    args = L.table_from(proposals[0].action)
    args.dry_run = True
    assert call(args).would_cancel_link == 1 and len(L.eval("gate_link_cancellations()")) == 0
    args.dry_run = False
    L.globals().fail_remove = "false"
    assert not call(args).ok and len(L.eval("gate_link_cancellations()")) == 0
    L.globals().fail_remove = None
    assert call(args).ok
    L.execute("invalidate_gate_link_load()")
    saved = L.eval("gate_link_cancellations and gate_link_cancellations()")
    assert saved is not None and len(saved) == 1
    state["entrances"].update(link_load=L.eval("gate_link_load()"), free_levers=[{"id": 223}],
                              unlinked_levers=[], link_cancelled=[dict(saved[1])])
    gate = {"id": 1, "kind": "surface", "x": 70, "y": 120, "z": 167, "bridges_unworked": [500]}
    cfg = dict(CFG, gate_retry_ticks=3 * D)
    fresh = peace()  # The current game proves removal even if the original reply was lost.
    retry = []
    PG._lever_rule(state, fresh, cfg, [gate], abs_tick(state) + 3 * D - 1, retry)
    assert retry == []
    from planner_killzone import _link_rule

    killzones = {"entrances": [dict(gate, drawbridge={"id": 500, "built": True, "linked": False})]}
    assert not _link_rule(at(state, 3 * D - 1), killzones, [], fresh, cfg)
    PG._lever_rule(state, fresh, cfg, [gate], abs_tick(state) + 3 * D, retry)
    assert len(retry) == 1 and retry[0].action["target_id"] == 500
    assert call(args).rejected and L.eval("#removed") == 1
    assert L.eval("gate_link_cancellations()[1].tick") == abs_tick(state)
    L.execute("site = {}")  # Earlier save without the removal, with reused IDs.
    state["entrances"].pop("link_cancelled")
    retry.clear()
    PG._lever_rule(state, fresh, cfg, [gate], abs_tick(state), retry)
    assert len(retry) == 1 and retry[0].action["target_id"] == 500


if __name__ == "__main__":
    finish()
