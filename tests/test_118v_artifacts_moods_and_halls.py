"""(0.118v) The fifth reading of the artifacts, the moods and the landmarks, against 92 bench games of 26 and 27 Dec 2026.

    python tests/test_118v_artifacts_moods_and_halls.py
"""

from __future__ import annotations

import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import planner_design as PD  # noqa: E402
import planner_moods as PM  # noqa: E402
from features import f_artifacts as FA  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import abs_tick  # noqa: E402

DAY = 1200


def helpers(name):
    """A test file's helpers, from its text: some call finish() when imported."""
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8")
    src = re.sub(r"(?m)^finish\(.*\)$|^if __name__ == .*$", "if False:\n    pass", src)
    mod = types.ModuleType(name)
    mod.__file__ = str(ROOT / "tests" / f"{name}.py")
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)              # noqa: S102
    return mod


PD._landmark_waits = lambda *_: False                                     # (the hands and the times are other tests')
TK, TI, TA, H8 = (helpers(n) for n in ("test_118_moods_kinds", "test_item2_hospital_release", "test_106_artifacts", "test_r2_h8"))


@test("lua: a mood at its work lacks nothing, though DF took one bar where it asked three (4 of the 7 moods told as failed had made "
      "their artifact); still fetching, or a kind of which he has nothing: missing as before")
def _():
    lua, w, t = TK.world()
    M = w["ai-moods"]
    job = lua.execute("""
        local function ref(i) return {job_item_idx = i, item = {getStackSize = function() return 1 end}} end
        local function ask(n) return {item_type = 4, mat_type = -1, mat_index = -1, quantity = n, flags1 = {}, flags2 = {}, flags3 = {}} end
        return {flags = {working = false}, job_items = {elements = {ask(3), ask(1)}}, items = {ref(1), ref(2)}, ref = ref}""")
    left = lambda: [x.quantity for x in M.requests_missing(job).values()]                          # noqa: E731
    assert left() == [2], left()
    job.flags.working = True
    assert left() == [], left()
    job["items"] = t([job.ref(1)])                    # (two asked for, one kind not there at all)
    assert left() == [2, 1], left()


@test("a hall put off (\"not now: 3 invader(s) on the map\") keeps its sites and is asked for again a day later; a site refused for itself is tried no more")
@H8.chronicle_offer_fixture()
def _():
    s = H8.design_fort()
    now = abs_tick(s)
    env = {"w": 7, "h": 3, "levels": 3, "ground": "rock"}
    traits = {"grandeur": 60, "wonder": 80, "verticality": 20}
    sites = {"for": 1, "asked": now, "env": [7, 3, 3, "rock"],
             "list": [dict(env, id=site) for site in ("S1", "S2")]}
    m = H8.lm_memory("sites", landmark_id=None, project_ids=[], site=None, env=sites["env"])
    lm = m.atlas["landmarks"]
    lm["sites"], e = sites, lm["list"][0]

    def reply(proposal, code, at):
        PD.note_design(proposal, {"ok": False, "rejected": True, "reasons": [{"code": code, "words": "x"}]}, s, m, at)

    def proposals(at):
        ps = []
        PD.run_landmarks(s, traits, CFG, ps, [], m, "guided", at)
        return ps

    first, = proposals(now)
    assert (first.action["type"], first.action["drawing"], first.action["site"]) == ("build_blueprint", "chronicle_hall_2", "S1")
    reply(first, "TIMES", now)
    assert not e["tried"] and not e.get("tried_drawings") and e["status"] == "sites"
    assert lm["sites"] is sites and proposals(now + 100) == []
    retry, = proposals(now + DAY)
    assert retry.action == first.action
    reply(retry, "ROCK", now + DAY)
    assert e["tried_drawings"] == {"chronicle_hall_2": ["S1"]}
    second, = proposals(now + DAY)
    assert second.action == dict(first.action, site="S2")
    reply(second, "SITE_GONE", now + DAY)              # the whole list is old: looked for anew
    search, = proposals(now + DAY)
    assert search.action["type"] == "blueprint_sites" and search.action["env"] == env


@test("the AI's drawing for a site no longer offered is let go: a new one is asked for, and without one the library piece comes")
def _():
    s = H8.design_fort()
    now = abs_tick(s)
    m = H8.lm_memory("drawing", by="ai", landmark_id=None, project_ids=[], site=None, asked_at=now - 9 * DAY)
    m.design = dict(getattr(m, "design", None) or {}, mode="architect")
    lm = m.atlas["landmarks"]
    lm["sites"] = {"for": 1, "asked": now, "env": [21, 15, 2, "rock"], "list": [{"id": "S7"}]}
    lm["drawn"] = {"for": 1, "site": "S1", "bp": {"w": 3}}
    was, PD.ai_draws = PD.ai_draws, lambda *_: True
    try:
        PD.run_landmarks(s, {"grandeur": 60}, CFG, [], [], m, "architect", now)
    finally:
        PD.ai_draws = was
    assert not lm["drawn"] and lm["list"][0]["status"] == "drawing" and lm["list"][0]["by"] == "ai", lm


@test("a room with no floor left for a pedestal waits a week, the next room gets it (21 of 30 refusals, in two forts, were full rooms asked for again)")
def _():
    a = {"artifacts": [], "displays": [], "free": {"pedestal": 1}}
    m = types.SimpleNamespace(ext={})
    s = {"civ_alert": False, "date": {"year": 250, "tick": 50000}, "wall_time": 1e9, "artifacts": a}
    a["artifacts"] = [{"mine": True, "item_id": 5, "id": 5, "state": "loose", "why_not": [], "name": "Star"}]
    a["rooms"] = [dict(zone_id=z, type="TEMPLE", visitors=False, outside=False, secure=True, doors=1, openings=0, displays=0) for z in (10, 20)]
    ctx = types.SimpleNamespace(memory=m, cfg=CFG, traits={}, rules={})

    def asked():
        out = []
        FA.show_rule(s, ctx, out, [])
        return [p.action.get("zone_id") for p in out]
    assert asked() == [10], asked()
    act = {"type": "place_display", "zone_id": 10, "kind": "pedestal"}
    FA.record(act, {"ok": False, "error": "no free pedestal in store"}, m, abs_tick(s))
    assert asked() == [10]                            # (not the room's fault)
    FA.record(act, {"ok": False, "error": "no free floor beside a wall in zone 10"}, m, abs_tick(s))
    assert asked() == [20], asked()
    FA.record(dict(act, zone_id=20), {"ok": False, "error": "no free floor beside a wall in zone 20"}, m, abs_tick(s))
    assert asked() == []
    FA.note_cycle(s, m, CFG)                          # the wall clock noted
    s["date"]["tick"], s["wall_time"] = 50000 + 8 * DAY, 1e9 + 7200
    assert asked() == [10]


@test("lua: the hospital's first cloth can't be set out: the second one is; thread for the loom puts the cloth's quota at 0 too")
def _():
    need_lua()
    L, W = TI.world()
    shut = L.table_from({"flags": L.table_from({}), "bld": L.table_from({"id": 50}), "x": 900, "y": 900, "z": 9})
    W.item("CLOTH", 1, "silk", TI.T(L, {"cont": shut}))
    good, third = W.item("CLOTH", 2, "silk"), W.item("CLOTH", 3, "silk")
    W.env.outside_tile = L.eval("function(x, y, z) if x < 900 then return {x = 8, y = 8, z = 1} end end")
    r = W.env.act_hospital_release(TI.T(L, {"cloth": 1, "kind": "silk"}))
    assert r.ok and r.cloth == 1 and good.moved is not None and third.moved is None, dict(r)
    L, W = TI.world()
    W.item("THREAD", 1, "plant")
    assert W.env.act_hospital_release(TI.T(L, {"thread": 1, "kind": "plant", "weave": True})).ok
    assert W.hosp.c.desired_thread == 0 and W.hosp.c.desired_cloth == 0
    s = TI.fort()
    s["moods"] = {"list": [TI.mood([dict(TI.CLOTH)])]}
    out = []
    PM.mood_hospital_rule(s, TI.fresh_memory(s), CFG, out, [])
    assert out[0].action.get("weave") is True, out[0].action


@test("lua: a tavern kept free of artifacts does not come back as a meeting hall closed to visitors; a hall of its own stays")
def _():
    need_lua()
    g = TA.Game(room="INN_TAVERN")
    hall = g.w.zone(g.T(g.lua, {"x1": 40, "y1": 10, "x2": 44, "y2": 14}))
    g.lua.execute("local W, a, b = ...; table.insert(W.meeting, a); table.insert(W.meeting, b)", g.w, g.zone, hall)
    rooms = lambda: sorted(r["zone_id"] for r in g.py(g.env.room_candidates()))                    # noqa: E731
    assert rooms() == sorted([g.zone.id, hall.id])
    g.env.reqscript = g.lua.eval("function() return {no_artifacts = function(_, t) return t == 'INN_TAVERN' end} end")
    assert rooms() == [hall.id], rooms()


if __name__ == "__main__":
    finish("test_118v_artifacts_moods_and_halls")
