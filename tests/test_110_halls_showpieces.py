"""(0.110 9.1) A landmark begun in time and built to its end; renewals that complete.

    python tests/test_110_halls_showpieces.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import planner_design as PD  # noqa: E402
import test_d0_sites as D  # noqa: E402
import test_109_s15_renewal as R  # noqa: E402
import test_r2_h8 as H8  # noqa: E402
from features import f_showpieces as F  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

DAY = 1200
B, LUA, lt, W = D.B, D.LUA, D.lt, D.W


def fort(busy=True, **labor):
    s = H8.design_fort()
    s["labor"] = dict({"adults": 40, "miners": 6, "dig": 40}, **labor)
    s["dwarves"].update(idle_free=0 if busy else 20, idle_adults=0 if busy else 20)
    s["projects"] = {"open": [], "max_open": 2, "decorating": []}
    s.setdefault("others_on_map", {})
    s["civ_alert"] = False
    return s


def due(last=0):
    m = H8.lm_memory("due", landmark_id=None, project_ids=[], site=None)
    m.atlas["landmarks"]["last_started"] = last
    return m


def steps(s, m, **cfg):
    ps, notes = [], []
    traits = {"grandeur": 60, "wonder": 80, "verticality": 20}
    PD.run_landmarks(s, traits, dict(PLANNER_CONFIG, **cfg), ps, notes, m, "guided", abs_tick(s))
    return [p.action["type"] for p in ps]


@test("F's 57 searches: none while the landmark can't begin; overdue and with the hands, it begins though nobody is idle")
@H8.chronicle_offer_fixture()
def _():
    s = fort()
    now = abs_tick(s)
    young = due(last=now - 100 * DAY)
    assert steps(s, young, showpieces_on=False) == ["blueprint_sites"] and steps(s, young) == []
    old = due(last=now - 500 * DAY)
    assert steps(s, old) == ["blueprint_sites"]
    assert steps(fort(miners=2), old) == [] and steps(fort(adults=15), old) == [] and steps(fort(dig=900), old) == []
    full = fort()
    full["projects"]["open"] = [{"id": 1, "phase": "dig", "kind": "dining"}, {"id": 2, "phase": "dig", "kind": "dining"}]
    assert steps(full, old) == [], "no slot: no search"


@test("an owed chronicle falls back to the memorial level even with sites saved for the old drawing")
def _():
    s = fort(busy=False)
    now = abs_tick(s)
    for status in ("due", "sites"):
        m = due(last=now - 500 * DAY)
        lm = m.atlas["landmarks"]
        e = lm["list"][0]
        e["status"] = status
        m.culture = {"beasts_slain": [e["for"]]}
        if status == "sites":
            lm["sites"] = {"for": e["id"], "asked": now, "env": e["env"],
                           "list": [{"id": "S1", "ground": "rock", "w": 21, "h": 15, "levels": 2}]}
        ps, notes = [], []
        PD.run_landmarks(s, {"grandeur": 60}, PLANNER_CONFIG, ps, notes, m, "guided", now)
        assert len(ps) == 1, (status, notes)
        a = ps[0].action
        assert (a["type"], a["kind"], a["name"], a["landmark"]) == ("start_project", "memorial", e["for"], e["id"])
        assert e["status"] == "fallback"
        PD.note_design(ps[0], {"ok": True, "project_id": 42}, s, m, now)
        assert e["status"] == "built" and e["project_ids"] == [42]


@test("old sites too shallow for the eligible replacement lead to a new site search")
@H8.chronicle_offer_fixture()
def _():
    s = fort(busy=False)
    now = abs_tick(s)
    m = due(last=now - 500 * DAY)
    lm = m.atlas["landmarks"]
    e = lm["list"][0]
    e["status"] = "sites"
    lm["sites"] = {"for": e["id"], "asked": now, "env": e["env"],
                   "list": [{"id": "S1", "ground": "rock", "w": 21, "h": 15, "levels": 2}]}
    assert steps(s, m) == [] and e["status"] == "due"
    ps = []
    PD.run_landmarks(s, {"wonder": 80, "verticality": 20}, PLANNER_CONFIG, ps, [], m, "guided", now + 1)
    assert [(p.action["type"], p.action["env"]["levels"]) for p in ps] == [("blueprint_sites", 3)]


@test("the landmark overdue lacks only a slot: levels that can wait leave it the next one; a dining hall goes on; off: as before")
def _():
    s = fort()
    s["projects"]["open"] = [{"id": 1, "phase": "dig", "kind": "dining"}]
    m = due(last=abs_tick(s) - 500 * DAY)
    m.ext["showpieces"] = {}
    ctx = lambda **k: NS(memory=m, cfg=dict(PLANNER_CONFIG, **k), traits={"grandeur": 60})  # noqa: E731
    level = lambda kind: Proposal("build", {"type": "start_project", "kind": kind}, "", 5)  # noqa: E731
    ps, notes = [level("garden"), level("dining")], []
    F.hold_filter(s, ctx(), ps, notes)
    assert [p.action["kind"] for p in ps] == ["dining"] and notes
    ps = [level("garden")]
    F.hold_filter(s, ctx(showpieces_on=False), ps, notes)
    assert len(ps) == 1


def half(done=0, status="dropped"):
    m = H8.lm_memory("built", partial=True, part_built=True, done=done)
    m.ext["showpieces"] = {}
    s = fort()
    s["landmarks"] = {"list": [{"id": 4, "status": status, "ground": "rock", "levels": 2, "project_ids": [102, 103]}]}
    return s, m


def asked(s, m):
    ps = []
    F.resume_rule(s, NS(memory=m, cfg=PLANNER_CONFIG, traits={}), ps, [])
    return [p.action for p in ps]


@test("a two-level hall standing in part is taken up again after 56 days, twice at most, and counts as under way")
def _():
    s, m = half()
    now = abs_tick(s)
    act = {"type": "landmark_resume", "landmark_id": 4}
    assert asked(s, half(done=now - 20 * DAY)[1]) == []
    assert asked(s, m) == [act]
    assert asked(half(status="built")[0], m) == []
    F._record(act, {"ok": False, "rejected": True, "waiting": True}, m, now)
    assert asked(s, m) == [act], "no slot: asked again"
    F._record(act, {"ok": True}, m, now)
    e = m.atlas["landmarks"]["list"][0]
    assert e["status"] == "building" and "partial" not in e and asked(s, m) == []
    e.update(status="built", partial=True)
    assert asked(s, m) == []
    m.ext["showpieces"]["again"]["4"] = [1, now - 60 * DAY]
    assert asked(s, m) == [act]
    F._record(act, {"ok": False, "rejected": True, "gone": True}, m, now - 60 * DAY)
    assert asked(s, m) == []


def game():
    """ai-feat-showpieces beside the fake fort."""
    src = (ROOT / "lua" / "ai-feat-showpieces.lua").read_text(encoding="utf-8").replace("--@module = true", "")
    return LUA.eval("""function(src, B)
        local e = setmetatable({reqscript = function(n)
            if n == 'ai-builder' then return B end
            if n == 'ai-util' then return {site_put = B.site_put} end error(n) end}, {__index = _G})
        assert(load(src, 'ai-feat-showpieces', 't', e))() return e end""")(src, B)


def two_levels():
    D._reset()
    D.rock_site()
    r = B.build_landmark(lt(D.descent()), "S1", D.meta(), lt(D.NOW), False)
    ids = D.lua_list(r.project_ids)
    p = {q.id: q for q in D.lua_list(B.load_projects().list)}
    z = p[ids[0]].z
    for k, t in list(W.tiles.items()):
        if t.designated and int(str(k).split(",")[-1]) == z:
            t.shape, t.designated = {"j": "STAIR_DOWN", "i": "STAIR_UPDOWN"}.get((t.dig_text or "d")[0], "FLOOR"), False
    assert B.furnish_project(ids[0], True).ok and B.finish_project(ids[0]).ok
    assert B.cancel_project(ids[1], True).ok
    return ids, z - 1


@test("the game's side: the cancelled level is marked again, its stair as a stair, and the landmark is under way")
def _():
    ids, z = two_levels()
    G = game()
    assert D.lua_list(B.landmarks_report().list)[0].status == "dropped" and D.designated_count() == 0
    dry = G.resume(lt({"landmark_id": 1, "dry_run": True}))
    assert dry.ok and dry.tiles > 10 and D.designated_count() == 0
    r = G.resume(lt({"landmark_id": 1}))
    assert r.ok and r.marked > 10 and not r.warning, dict(r)
    down = [t.dig_text for k, t in W.tiles.items() if t.designated]
    assert len(down) == dry.tiles and any(str(x).startswith("u") for x in down), down
    assert D.lua_list(B.landmarks_report().list)[0].status == "building"
    assert not G.resume(lt({"landmark_id": 1})).ok


@test("not when water stands in it, nor without a free slot, nor a third time")
def _():
    ids, z = two_levels()
    G = game()
    keep = B.slot_cap
    B.slot_cap = LUA.eval("function() return 0 end")
    try:
        assert G.resume(lt({"landmark_id": 1})).waiting
    finally:
        B.slot_cap = keep
    p = next(q for q in D.lua_list(B.load_projects().list) if q.id == ids[1])
    at = B.anchor_of(p)
    cell = next(iter(D.lua_list(B.cells_of(p, "dig"))))
    k = f"{at.x + cell.x},{at.y + cell.y},{p.z}"
    t = W.peek(at.x + cell.x, at.y + cell.y, p.z)
    assert t is not None, k
    t.liquid = True
    assert G.resume(lt({"landmark_id": 1})).gone
    t.liquid = False
    G.RESUME_MOST = 0
    assert G.resume(lt({"landmark_id": 1})).gone


@test("renewal: a shop to go takes no new orders and goes with things lying in it; kept, it is as it was; not pushed: as before")
def _():
    for push in (True, False):
        w = R.world(R.SHOPS)
        R.days(w, 33)
        w.b[1].profile.flags = R.lua.table_from({"block_general_orders": False})
        assert w.env.begin(R.lua.table_from({"kind": "workshop", "push": push})).ok
        R.lua.execute("local W = ...; W.b[1].contained_items = {{use_mode = 0, item = {id = 9, flags = {}}}}", w)   # never carried off
        r = R.days(w, 5, work=False)[-1]
        assert w.b[1].profile.flags.block_general_orders is push
        r = R.days(w, 30, work=False)[-1]
        if push:
            assert "down 1" in R.calls(w), r
            R.lua.execute("local W = ...; W.b[1].jobs = {}", w)           # called off
            r = R.days(w, 2, work=False)[-1]
            assert r["past"][-1]["ok"] is False and w.b[1].profile.flags.block_general_orders is False
        else:
            assert "in use" in r["past"][-1]["became"]


@test("miners with 900 tiles waiting get no landmark's level on top")
def _():
    s, m = half()
    s["labor"]["dig"] = 900
    assert asked(s, m) == []


@test("a level in the way now is no reason for ever; the game taking no mark, or a save failing, leaves all as it was")
def _():
    ids, z = two_levels()
    G = game()
    a = lt({"landmark_id": 1})
    p = lambda: next(q for q in D.lua_list(B.load_projects().list) if q.id == ids[1])  # noqa: E731
    areas = B.project_areas
    other = LUA.eval("function(b, id) local real = b.open_projects; b.open_projects = function(d) "
                     "local l = real(d); for _, q in ipairs(d.list) do if q.id == id then local c = {id = 99}; "
                     "for k, v in pairs(q) do if k ~= 'id' then c[k] = v end end table.insert(l, c) end end return l end return real end")(B, ids[1])
    try:
        r = G.resume(a)
        assert not r.ok and not r.gone and "another level" in r.error, dict(r)
    finally:
        B.open_projects = other
    assert B.project_areas is not None and areas is not None
    keep = B.prioritize_project
    B.prioritize_project = LUA.eval("function() return {ok = false, error = 'took none'} end")
    try:
        r = G.resume(a)
    finally:
        B.prioritize_project = keep
    assert r.ok is False and not r.gone and p().phase == "cancelled", dict(r)
    assert D.lua_list(B.landmarks_report().list)[0].status == "dropped"
    put = B.site_put
    B.site_put = LUA.eval("function(key, put) return function(k, v) if k == key then return false end return put(k, v) end end")(B.LANDMARKS_KEY, put)
    try:
        r = game().resume(a)
    finally:
        B.site_put = put
    assert r.ok is False and p().phase == "cancelled", dict(r)
    r = G.resume(a)
    assert r.ok and D.lua_list(r.dug)[0] == 0


@test("renewal: a shop shut to general orders stands in for none; its own state is saved before it is shut; an error's end opens it")
def _():
    w = R.world(R.SHOPS)
    R.lua.execute("local W = ...; for _, b in pairs(W.b) do if b.id ~= 1 then b.profile.flags = {block_general_orders = true} end end", w)
    assert not (R.days(w, 40)[-1].get("can") or {}).get("workshop")
    w = R.world(R.SHOPS)
    R.days(w, 33)
    w.b[1].profile.flags = R.lua.table_from({"block_general_orders": False})
    assert w.env.begin(R.lua.table_from({"kind": "workshop", "push": True})).ok
    R.lua.execute("local W = ...; W.b[1].contained_items = {{use_mode = 0, item = {id = 9, flags = {}}}}", w)
    R.lua.execute("local W = ...; local U = W.env.reqscript('ai-util'); W.put_ = U.site_put; U.site_put = function() return false end", w)
    R.days(w, 1, work=False)
    assert w.b[1].profile.flags.block_general_orders is False, "nothing saved: not shut"
    R.lua.execute("local W = ...; W.env.reqscript('ai-util').site_put = W.put_", w)
    R.days(w, 1, work=False)
    assert w.b[1].profile.flags.block_general_orders is True
    assert w.env.unpush(True).ok and w.env.report().now.push
    assert w.env.unpush().ok and w.b[1].profile.flags.block_general_orders is False
    r = R.days(w, 40, work=False)[-1]
    assert "in use" in r["past"][-1]["became"] and w.env.unpush().rejected


@test("switched off with a renewal hurried: it is calmed, once")
def _():
    for push, n in ((True, 1), (None, 0)):
        ps = []
        F.FEATURE["off"]({"renewal": {"now": {"kind": "workshop", "push": push}}}, None, ps, [])
        assert [p.action["type"] for p in ps] == ["renewal_calm"] * n


@test("a saved opening: the zones under it sleep and paths go round its edge; all given back when its rails stand, or nobody comes")
def _():
    import test_x_e1 as X
    for how in ("railed", "late", "gone"):
        bp = X.LIB["chronicle_hall"]
        X._reset()
        X.rock_site(21, 15, 2)
        r = X.B.build_landmark(X.lt(bp), "S1", X.meta(name=bp["name"], purpose="chronicle_hall"), X.lt(X.NOW), False)
        assert r.ok, dict(r)
        X.dig_all()
        X.furnish_levels(r)
        for key in (X.B.LANDMARKS_KEY, X.B.PROJECTS_KEY):
            X.W.persist[key] = X.lt(json.loads(json.dumps(X.py(X.W.persist[key]))))
        assert X.report().id == r.landmark_id and X.report().drawing is None
        src = (ROOT / "lua" / "ai-feat-showpieces.lua").read_text(encoding="utf-8").replace("--@module = true", "")
        G = X.LUA.eval("""function(src, B)
            local e = setmetatable({SITES = {}, SHY = {}, TICK = 5000, Z = {id = 3, spec_sub_flag = {active = true}}}, {__index = _G})
            e.reqscript = function(n) if n == 'ai-builder' then return B end
                if n == 'ai-util' then return {site_put = function(k, v) if k == B.LANDMARKS_KEY then return B.site_put(k, v) end e.SITES[k] = v return true end,
                    site_get = function(k, d) return e.SITES[k] or d end} end error(n) end
            assert(load(src, 'ai-feat-showpieces', 't', e))()
            e.GAME.tick = function() return e.TICK end
            e.GAME.zones_at = function() return {e.Z} end
            e.GAME.zone = function() return e.Z end
            e.GAME.shy = function(x, y, z, back) local k = x .. ',' .. y .. ',' .. z
                if (e.SHY[k] or false) ~= (back or false) then return false end e.SHY[k] = not back or nil return true end
            e.shy_n = function() local n = 0 for _ in pairs(e.SHY) do n = n + 1 end return n end
            return e end""")(src, X.B)
        assert G.care(1) and G.Z.spec_sub_flag.active is False and G.shy_n() > 135
        assert not G.care(1)
        step = X.B.landmark_step(r.landmark_id, False)
        assert step.ok and step.cut > 0, dict(step)
        G.FEATURE.ensure()
        assert G.Z.spec_sub_flag.active is False
        if how == "late":
            G.TICK += 113 * DAY
        elif how == "gone":
            G.FEATURE.on_unload("removed")
        else:
            for e in X.lua_list(X.B.landmarks_data().list[1].open):
                e.done = True
        G.FEATURE.ensure()
        assert G.Z.spec_sub_flag.active is True and G.shy_n() == 0, how
        if how == "late":
            assert not G.care(1), "once"


@test("the brain sends the push with a renewal; what the effects read")
def _():
    ps = [Proposal("renewal_begin", {"type": "renewal_begin", "kind": "fields"}, "", 6)]
    F.renewal_filter({}, None, ps, [])
    assert ps[0].action["push"] is True
    ps = [Proposal("landmark_step", {"type": "landmark_step", "landmark_id": 1}, "", 6)]
    F.care_filter({}, None, ps, [])
    assert ps[0].action["careful"] is True
    from effects import halls_showpieces as E
    chk = {e["action"]: e["check"] for e in E.EFFECTS}
    lm = lambda st: {"landmarks": {"list": [{"id": 4, "status": st, "levels": 2}]}, "projects": {"open": [{"id": 9, "dig": {"dug": 3}}]}}  # noqa: E731
    a = {"landmark_id": 4}
    assert chk["landmark_resume"]({}, lm("building"), a, {"project_ids": [9]}) is None, "nothing to compare with"
    assert chk["landmark_resume"]({}, lm("building"), a, {"project_ids": [9], "dug": [3]}) is False, "the old three tiles"
    assert chk["landmark_resume"]({}, lm("building"), a, {"project_ids": [9], "dug": [2]}) is True
    assert chk["landmark_resume"]({}, {"landmarks": lm("building")["landmarks"]}, a, {"project_ids": [9], "dug": [2]}) is None
    assert chk["landmark_resume"](lm("building"), lm("building"), a, {"project_ids": [9]}) is False
    assert chk["landmark_resume"]({}, {}, a, {}) is None and chk["renewal_begin"](None, None, {}, None) is None
    assert E.MEASURES[1]["read"](lm("built")) == 1 and all(x["read"]({}) is None for x in E.MEASURES)
    assert E.SWITCH in PLANNER_CONFIG
    court = lambda st, **k: {"garden_court": dict({"stage": st}, **k)}  # noqa: E731
    f = chk["place_garden_court"]
    assert f({}, court("walls"), {}, {}) is True and f(court("walls"), court("walls"), {}, {}) is False and f({}, {}, {}, {}) is None


@test("all failed levels keep the saved openings")
def _():
    ids, z = two_levels()
    extra = max(ids) + 1
    projects = B.load_projects()
    projects.list[len(projects.list) + 1] = lt({
        "id": extra, "phase": "cancelled", "z": z - 1, "designated": 1,
    })
    assert B.save_projects(projects) is not False

    landmarks = B.landmarks_data()
    rec = landmarks.list[1]
    rec.project_ids[3], rec.levels = extra, 3
    rec.open = lt([
        {"level": 1, "done": True},
        {"level": 2, "stalled": True, "wait_on": "rails:1", "wait_since": 2400},
    ])
    assert B.site_put(B.LANDMARKS_KEY, landmarks) is not False

    G = game()
    G.rock_of = LUA.eval("function() return 1, 1 end")
    calls = LUA.table()
    keep = B.prioritize_project
    B.prioritize_project = LUA.eval("""function(calls)
        return function(id)
            calls[#calls + 1] = id
            return {ok = false, error = 'took none'}
        end
    end""")(calls)
    try:
        result = G.resume(lt({"landmark_id": 1}))
    finally:
        B.prioritize_project = keep

    assert result.ok is False and "marked none" in result.error, dict(result)
    assert D.lua_list(calls) == [ids[1], extra]
    saved = D.lua_list(B.landmarks_data().list[1].open)
    # Fails without restoring the saved opening flags when every mark fails.
    assert [(e.done, e.stalled, e.wait_on, e.wait_since) for e in saved] == [
        (True, None, None, None),
        (None, True, "rails:1", 2400),
    ]


@test("a partial failure cancels the held level")
def _():
    ids, z = two_levels()
    held = ids[1]
    failed, good = max(ids) + 1, max(ids) + 2
    projects = B.load_projects()
    lower = next(p for p in D.lua_list(projects.list) if p.id == held)
    lower.params, lower.designated = lt({"level": 2}), 0
    for level, pid in enumerate((failed, good), start=3):
        projects.list[len(projects.list) + 1] = lt({
            "id": pid, "phase": "cancelled", "z": z - (level - 2),
            "params": {"level": level}, "designated": 1,
        })
    assert B.save_projects(projects) is not False

    landmarks = B.landmarks_data()
    rec = landmarks.list[1]
    rec.project_ids[3], rec.project_ids[4], rec.levels = failed, good, 4
    rec.wall_finish = lt([{"z": z + 1, "smooth": [], "engrave": []}])
    assert B.site_put(B.LANDMARKS_KEY, landmarks) is not False

    G = game()
    G.rock_of = LUA.eval("function() return 1, 1 end")
    calls = LUA.table()
    keep = B.prioritize_project
    B.prioritize_project = LUA.eval("""function(calls, failed)
        return function(id)
            calls[#calls + 1] = id
            if id == failed then return {ok = false, error = 'took none'} end
            return {ok = true, tiles = 1}
        end
    end""")(calls, failed)
    try:
        result = G.resume(lt({"landmark_id": 1}))
    finally:
        B.prioritize_project = keep

    assert result.ok and result.failed == 1 and result.marked == 1, dict(result)
    assert D.lua_list(calls) == [failed, good]
    phases = {p.id: p.phase for p in D.lua_list(B.load_projects().list)}
    # Fails without including held levels in the partial rollback.
    assert [phases[pid] for pid in (held, failed, good)] == ["cancelled", "cancelled", "dig"]


@test("a lower level with no designation count waits")
def _():
    ids, z = two_levels()
    projects = B.load_projects()
    lower = next(p for p in D.lua_list(projects.list) if p.id == ids[1])
    if lower.params is None:
        lower.params = lt({})
    lower.params.level, lower.designated = 2, None
    assert B.save_projects(projects) is not False

    landmarks = B.landmarks_data()
    landmarks.list[1].wall_finish = lt([{"z": z + 1, "smooth": [], "engrave": []}])
    assert B.site_put(B.LANDMARKS_KEY, landmarks) is not False
    lower = next(p for p in D.lua_list(B.load_projects().list) if p.id == ids[1])
    assert lower.designated is None and D.designated_count() == 0

    result = game().resume(lt({"landmark_id": 1}))
    assert result.ok, dict(result)
    saved = next(p for p in D.lua_list(B.load_projects().list) if p.id == ids[1])
    # Fails without treating a missing designation count as zero.
    assert saved.phase == "landmark_wait"
    assert result.marked == 0 and D.designated_count() == 0


finish()
