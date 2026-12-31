"""(0.112 4.8) The brain and the bridge speak of the same things: read from the source of both (tools/both_sides.py).

Every action the brain sends is one the bridge has, with arguments its Lua reads; every report field the brain reads is
written by the section's Lua and is the kind of value it is read as (the shape of today's six real reports,
tests/fixtures/f112/report_shape.json.gz: paths and kinds only). It would have caught `supplies.bones` (needs has them),
`military.siege` (disposal has it), a list read as a number and the squads' `member_ids` that never were.

A finding here is one of: a wrong name (mend it), the brain's own mark on an action (MARKS), a field whose writer the
tool can't follow (ELSEWHERE: say in which Lua file it is written; that is checked too).

    python tests/test_112_bridge_both_sides.py
"""

from __future__ import annotations

import gzip
import json
import re
import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "tools"))
import both_sides as B  # noqa: E402

LUA, PY = B.Lua(ROOT / "lua"), B.Py(B.brain_files())
SENT, OWN, USED = B.actions_sent(PY), B.made(PY), PY.run()
SHAPE = {tuple(k.split("\t")): set(v) for k, v in
         json.loads(gzip.decompress((ROOT / "tests/fixtures/f112/report_shape.json.gz").read_bytes())).items()}

# arguments the brain puts on an action for itself (its own record, its words): the bridge may ignore them
MARKS = {
    "petition_orders": "accept",
    "answer_petition": "citizenship residency wish",
    "appoint": "unit_id",
    "build_gate_doors": "layer",
    "cancel_project": "cavern_well give_up leave_planned material memorial size style tables",
    "cancel_work_order": "sale stance stuck",
    "cavern_way": "shut",
    "civ_alert": "why",
    "clear_gate": "spot",
    "cut_entrance": "second_way",
    "dig_stairwell": "blocked district",
    "dig_way_in": "cave_in",
    "farm_thresholds": "steer",
    "fortify_entrance": "second_way",
    "free_gate_jobs": "link_retry",
    "give_room": "name",
    "lake_cistern": "shut",
    "location_access": "door ours visitor_shut",
    "orders_first": "left",
    "place_well": "extra",
    "quarry": "for_dead",
    "renewal_begin": "wood_ok",
    "retarget_hall": "size urgent",
    "set_uniform_weapon": "kind",
    "squad_station": "what",
    "start_project": "asked by_need for_shops growth mood_unit own set_piece",
    "stores_fields": "sig",
    "train_cook": "stuck",
    "wagon_way": "id",                    # retry identity from the reported bridge check
    "wood_focus": "fruitless",
    "work_order": "bolt_store early practice stance whole_lots why",
    "zoo_training": "tidy",
}
# written, but on a way the tool can't follow (a row kept in the save, a fact laid on another's row): the Lua file
FACTS = ("armor_kind blood_lost body_mat breath_fx flame_body facts_v "
         "regenerates syndrome syndrome_attack undead_raiser venom venom_latch wounds edge")
ELSEWHERE = {
    ("field_watch", FACTS): "ai-threat-facts", ("others_on_map", FACTS): "ai-threat-facts", ("field_watch", "abilities"): "ai-bridge-report-world",
    ("dwarves", "off_work"): "ai-bridge-report",
    ("buildings", "Construction"): "",      # (the game's own name of a building)
    ("stone_use", "OBSIDIAN"): "",        # (a stone's name)
    ("settings", "activity"): "",          # (an older panel's)
    ("links", "beds_lost food_lost"): "ai-builder-halllinks",      # (a level's row: WEAK[i])
    ("arrivals", "alarm_why gates_why recall_why surface_tick"): "ai-feat-arrivals",
    ("shelter_plan", "civ_exposed civ_reached civ_unreached d_inside walkable"): "ai-shelter-plan",
    ("water", "considered"): "ai-builder-cistern",
    ("water", "frozen_river near_tick top_nearest waters_pending"): "ai-water",
    ("bodies", "outside_tomb tomb_no_job"): "ai-bodies-own",
    ("health", "crutch"): "ai-health",
    ("moods", "enough"): "ai-moods",
    ("well_safety", "hatch_lost"): "ai-cavern-feet",
    ("entrances", "intruders_at_walls"): "ai-bridge-sections",
    ("entrances", "pending_ids"): "ai-gates-scan",
    ("floors", "no_hall"): "ai-floorplace",
    ("muster", "standing came_in"): "ai-muster-call",
    ("stages", "conflict_n"): "ai-builder-stages-reload",
}
# read as one kind on purpose though the report holds another
KINDS = {("settings", "open_caverns"): "an old save's true", ("trade", "terms", "*"): "one of several keys in a loop",
         ("constructions", "surface"): "asked first whether it is a dict",
         ("entrances", "entrances", "*", "equipment", "*", "levers", "*"): "ids now, rows in old reports",
         ("missions", "send", "last_by_goal", "*", "*"): "rows by goal, or by goal and stop", ("thirst", "deaths"): "asked first whether it is a list"}


@test("every action the brain sends is one the bridge has")
def _():
    assert len(LUA.actions) > 380 and len(SENT) > 1200, (len(LUA.actions), len(SENT))      # (read at all)
    assert B.check_actions(LUA, SENT) == []


@test("every argument the brain sends is read by the action's Lua, or is a mark of the brain's own")
def _():
    bad = sorted({(k, a, at) for k, a, at, _ in B.check_args(LUA, SENT) if a not in MARKS.get(k, "").split()})
    assert not bad, bad


@test("no mark is listed that is none any more")
def _():
    now = {(k, a) for k, a, _, _ in B.check_args(LUA, SENT)}
    old = sorted((k, a) for k, v in MARKS.items() for a in v.split() if (k, a) not in now)
    assert not old, old


@test("every report field the brain reads is written by the bridge, under that name and as that kind")
def _():
    assert len(LUA.sections) > 165 and len(USED) > 4000, (len(LUA.sections), len(USED))
    told, bad = {(sec, n) for sec, names in ELSEWHERE for n in names.split()}, []
    for why, path, uses in B.check_fields(LUA, USED, SHAPE, OWN):
        if why.startswith("read as") and path in KINDS:
            continue
        if (path[0], path[-1]) in told and why != "no such section":
            continue
        bad.append(f"{why}: {'.'.join(path)} ({', '.join(sorted({f'{f}.py:{ln}' for f, ln, _ in uses})[:3])})")
    assert not bad, "\n".join(bad)


@test("what is said to be written elsewhere is written there")
def _():
    for (_, names), file in ELSEWHERE.items():
        src = file and re.sub(r"--[^\n]*", "", (ROOT / "lua" / f"{file}.lua").read_text(encoding="utf-8"))
        for name in names.split() if file else ():
            assert re.search(rf"\b{name}\b|_{name}'", src), (name, file)


@test("no section is built that no line of the brain reads, and the fields nobody reads grow no further")
def _():
    assert [k for k in LUA.sections if k not in PY.strings] == []
    n = len(B.unread(PY, SHAPE))
    assert n <= 365, f"{n} fields of the report are read by nobody (python tools/both_sides.py unread <a report>): each costs the game time"


@test("the check finds what it is for: a wrong action, a wrong argument, a wrong field, a wrong kind")
def _():
    import ast
    src = '''
def rule(s, ctx, proposals, notes):
    proposals.append(Proposal("x", {"type": "squad_trimm", "count": 2}, "", 5))
    act = {"type": "squad_trim", "count": 2}
    act["veterans"] = True
    proposals.append(Proposal("x", act, "", 5))
    sup = _d(s.get("supplies"))
    if (sup.get("bones") or 0) > 3 or _int(_d(s.get("military")).get("squads")):
        return
'''
    p = B.Py([])
    p.trees["x"] = ast.parse(src)
    p.fns["x"]["rule"] = p.trees["x"].body[0]
    sent = B.actions_sent(p)
    assert [k for k, _ in B.check_actions(LUA, sent)] == ["squad_trimm"]
    assert [(k, a) for k, a, _, _ in B.check_args(LUA, sent)] == [("squad_trim", "veterans")]
    got = {(why, ".".join(path)) for why, path, _ in B.check_fields(LUA, p.run(), SHAPE)}
    assert got == {("never written", "supplies.bones"), ("read as number, is list", "military.squads")}, got


finish()
