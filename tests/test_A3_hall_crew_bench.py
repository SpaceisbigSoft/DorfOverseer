"""The drawing bench keeps the native hall report and crew orders together."""

from __future__ import annotations

import gzip
import json
import sys

from harness import ROOT, finish, need_lua, test

sys.path.insert(0, str(ROOT / "tools"))
import ground_years as G  # noqa: E402
import plan_years as P  # noqa: E402
from replay_answers import WRITERS, answer  # noqa: E402

SHOW = "ai-overseer/show-halls"


def hall_fort(make=G.Fort):
    need_lua()
    with gzip.open(G.FIRST, "rt", encoding="utf-8") as source:
        fort = make(json.load(source), "rock")
    return fort


def act(fort, action):
    """Apply the same reply and writer sequence as first_years.play."""
    native = fort.answer(action, None)
    if native is not None and not native.get("ok"):
        return native
    result = {**answer(action, "works", {}, [90000]), **(native or {})}
    WRITERS[action["type"]](fort.w, action, result)
    fort.did(action, result)
    return result


@test("a completed crew release immediately clears the native hall in hand on the drawing")
def release_hall():
    fort = hall_fort(P.Fort)
    fort.E.call(fort.E.mod("ai-util").site_put, SHOW, {"at": 933})
    fort.sections()
    assert fort.w["show_halls"]["at"] == 933

    release = act(fort, {"type": "hall_crew", "want": 0, "done": True})
    assert release["ok"], release
    assert "at" not in fort.w["show_halls"], fort.w["show_halls"]


@test("the drawing's hall work and crew use the same native post, labour flags and release rules")
def crew_at_native_hall():
    fort = hall_fort(P.Fort)
    e = fort.E
    z = 53
    for x in range(69, 75):
        for y in range(70, 74):
            e.W.set(x, y, z, "FLOOR", e.table({"mat": "STONE", "hidden": False, "outside": False, "sub": True}))
    e.W.people(69, 70, z)
    e.mod("ai-util").site_put("ai-overseer/founded", e.table({"x": 72, "y": 72, "z": z}), True)
    hall = e.W.building("Civzone", 70, 70, 74, 73, z, e.table({
        "type": e.g.df.civzone_type.DiningHall, "assigned_unit_id": -1,
    }))
    b = e.mod("ai-builder")
    projects = b.load_projects()
    projects.old_areas = e.table([{"x1": 70, "y1": 70, "x2": 74, "y2": 73, "z": z}])
    b.save_projects(projects, True)
    work = fort.answer({"type": "hall_work", "zone_id": hall.id, "step": "smooth"}, None)
    assert work and work["ok"] and work["designated"] >= 20, work
    fort.sections()
    assert fort.w["show_halls"]["at"] == hall.id
    assert fort.w["show_halls"]["halls"][0]["occupants"] == 4

    # Crew actions must leave this reachable dig queued and the other sections alone.
    wall = e.W.set(75, 70, z, "WALL", e.table({"mat": "STONE", "dig": e.g.df.tile_dig_designation.Default, "digkey": "d"}))
    reads = {name: part["reads"] for name, part in fort.part_marks.items() if name != "show_halls"}
    ask = {"type": "hall_crew", "want": 2, "days": 7, "zone_id": hall.id}
    now = e.W.now
    preview = fort.answer({**ask, "dry_run": True}, None)
    assert preview["dry_run"] and preview["crew"] == 2 and not fort.w["show_halls"]["crew"], preview
    joined = act(fort, ask)
    assert joined["ok"] and joined["joined"] == 2 and e.W.now == now, joined
    ids = [u["id"] for u in fort.w["show_halls"]["crew"]]
    assert ids == [4, 5], fort.w["show_halls"]
    assert fort.w["show_halls"]["halls"][0]["occupants"] == 4
    labs = e.g.df.unit_labor
    for uid in ids:
        u = e.W.units[uid]
        assert u.flags4.only_do_assigned_jobs and u.status.labors[labs.STONECUTTER]
        assert not u.status.labors[labs.MINE] and not u.status.labors[labs.HAUL_STONE]
    assert e.W.units[1].status.labors[labs.MINE]

    pause = act(fort, {"type": "hall_crew", "want": 0, "done": False})
    assert pause["ok"] and pause["let_go"] == 2 and fort.w["show_halls"]["at"] == hall.id, pause
    assert not fort.w["show_halls"]["crew"]
    for uid in ids:
        u = e.W.units[uid]
        assert not u.flags4.only_do_assigned_jobs and u.status.labors[labs.HAUL_STONE]
        assert not u.status.labors[labs.MINE]
    finished = act(fort, {"type": "hall_crew", "want": 0, "done": True})
    assert finished["ok"] and "at" not in fort.w["show_halls"], finished
    put = e.W.put_n[SHOW]
    repeated = act(fort, {"type": "hall_crew", "want": 0, "done": True})
    assert repeated["rejected"] and repeated["error"] == "nobody is kept to finishing halls", repeated
    assert e.W.put_n[SHOW] == put and e.W.now == now
    assert "at" not in fort.w["show_halls"] and not fort.w["show_halls"]["crew"]
    assert fort.w["show_halls"]["halls"][0]["occupants"] == 4
    assert all((u.pos.x, u.pos.y, u.pos.z) == (69, 70, z) for u in e.W.units.values())
    assert wall.shape == "WALL" and wall.digkey == "d"
    assert all(fort.part_marks[name]["reads"] == n for name, n in reads.items())


@test("the drawing bench falls back to replay on a bridge without the native crew action")
def crew_fallback():
    fort = hall_fort()
    fort.E.mod("ai-bridge").ACTIONS.hall_crew = None
    result = act(fort, {"type": "hall_crew", "want": 1})
    assert result["ok"] and fort.w["show_halls"]["crew"][0]["id"] == 900000
    assert "hall_crew" in fort.unsupported_actions and not fort.E.W.hall_labors_ready


finish()
