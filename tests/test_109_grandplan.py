"""(0.109 u1) A fort composed whole (lua/ai-grandplan.lua, lua/ai-builder-grandplan.lua, brain/planner_grandplan.py).

The real builder over a drawn map: the plan is looked for, a growing fort's levels are asked for as the brain
asks, each is dug as the game would and looked at: reach, corners, floors that hang on the rock, the voids cut
from the top down a ring at a time. Twelve seeds on two sites: unlike each other, and unlike the floor plans of
ai-grandplan-marks. Needs lupa.

    python tests/test_109_grandplan.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, need_lua, test  # noqa: E402

import features  # noqa: E402
import planner_grandplan as PG  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

features.load()


def _harness() -> str:
    tree = ast.parse((ROOT / "tests" / "test_builder.py").read_text(encoding="utf-8"))
    return next(n.value.value for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "HARNESS")


SIM = r"""
local B, W, src, marks, shrine = ...
local G = setmetatable({}, {__index = _G})
assert(load(src, 'ai-grandplan', 't', G))()
local M = setmetatable({}, {__index = _G})
assert(load(marks, 'ai-grandplan-marks', 't', M))()
local base = reqscript
reqscript = function(n)
  if n == 'ai-grandplan' then return G elseif n == 'ai-grandplan-marks' then return M end
  if n == 'ai-shrine' and shrine then
    SHRINE = SHRINE or setmetatable({}, {__index = _G})
    if not SHRINE.layout then assert(load(shrine, n, 't', SHRINE))() end
    return SHRINE
  end
  return base(n)
end
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for a, b in pairs(v) do o[a] = copy(b) end return o end
dfhack.persistent.getSiteData = function(k, default) if W.persist[k] == nil then return default end return copy(W.persist[k]) end
dfhack.persistent.saveSiteData = function(k, v) W.persist[k] = copy(v) end
W.size = {192, 192, 100}
B.walk_group = function(x, y, z) local t = W.peek(x, y, z) return t and t.shape ~= 'WALL' and t.shape ~= 'EMPTY' and not t.liquid and 1 or 0 end
B.ruler_danger = function() return S and S.danger end
S = {G = G, M = M, B = B, W = W, tick = 1000}
B.now_tick = function() return S.tick end

-- a fort of its own: the staircase at (60, 60) moved to the middle of the map
function S.begin(site)
  W.reset()
  S.danger = nil
  local function at(x, y, z, f) W.set(x, y, z, f) end
  for z = 40, 90 do for x = 40, 80 do for y = 55, 65 do
    local t = W.peek(x, y, z)
    if t.shape ~= 'WALL' and not (x == 60 and y == 60) then at(x, y, z, {shape = 'WALL'}) end
  end end end
  for z = 78, 80 do for x = 55, 65 do for y = 57, 63 do if not (x == 60 and y == 60) then at(x, y, z, {shape = 'FLOOR'}) end end end end
  W.citizens = {}
  for i = 1, 30 do table.insert(W.citizens, {x = 56 + i % 8, y = 58, z = 79}) end
  if site == 'edge' then
    -- a cavern to the east, water over the south, an old gallery to the north-west
    for z = 50, 77 do
      for x = 84, 110 do for y = 30, 100 do
        if x + (y % 7) // 3 >= 84 + math.abs(z - 64) // 3 then at(x, y, z, {feature = true, shape = 'FLOOR'}) end
      end end
      for x = 50, 70 do for y = 88, 100 do at(x, y, z, {liquid = true, shape = 'FLOOR'}) end end
    end
    for x = 26, 40 do at(x, 44, 74, {shape = 'FLOOR'}) end
  end
end
function S.compose(ask)
  for i = 1, 200 do
    local r = B.grand_compose(ask, nil, false)
    if r.step ~= 'composing' then return r end
  end
  return {ok = false, error = 'never done'}
end
function S.start(p) p.grand = true return B.start_project(p, {year = 250, tick = 0}, false) end
-- the miners at work: the staircase's cells and the levels, dug as designated
function S.dig()
  local n = 0
  for _, t in pairs(W.tiles) do
    if t.designated then
      local k = (t.dig_text or 'd'):sub(1, 1)
      t.designated = false
      t.shape = (k == 'h') and 'EMPTY' or (k == 'j') and 'STAIR_DOWN' or (k == 'i') and 'STAIR_UPDOWN' or (k == 'u') and 'STAIR_UP' or 'FLOOR'
      n = n + 1
    end
  end
  local d = B.load_projects()
  for _, p in ipairs(d.list) do if p.phase == 'dig' then p.phase = 'done' end end
  B.save_projects(d)
  return n
end
-- the dug level z about the staircase: nothing cut off, no corner gap, every floor held by rock or by a held one
function S.sound(z)
  local open, hub = {}, nil
  local function get(x, y) return W.peek(x, y, z) end
  local function is(x, y) local t = get(x, y) return t.shape ~= 'WALL' and not t.liquid and not t.feature end
  local seen, q, h, n = {}, {{60, 60}}, 1, 0
  seen[60 * 1000 + 60] = true
  while h <= #q do
    local x, y = q[h][1], q[h][2] h = h + 1
    for _, s in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
      local a, b = x + s[1], y + s[2]
      if is(a, b) and get(a, b).shape ~= 'EMPTY' and not seen[a * 1000 + b] then seen[a * 1000 + b] = true; table.insert(q, {a, b}) end
    end
  end
  for x = 18, 102 do for y = 18, 102 do
    if is(x, y) then
      if get(x, y).shape ~= 'EMPTY' and not seen[x * 1000 + y] and not (z == 74 and y == 44) then return ('cut off: %d,%d,%d'):format(x, y, z) end
      for _, s in ipairs({{1, 1}, {-1, 1}}) do
        if is(x + s[1], y + s[2]) and not is(x + s[1], y) and not is(x, y + s[2]) then return ('corner: %d,%d,%d'):format(x, y, z) end
      end
      if get(x, y).shape == 'EMPTY' and W.peek(x, y, z - 1).shape == 'WALL' then return 'a void over rock' end
    end
  end end
  return 'ok'
end
return S
"""


def raw(name: str) -> str:
    return (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8")


def boot():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().LUA_DIR = (ROOT / "lua").as_posix()
    B, W = lua.execute(_harness(), raw("ai-layouts"), raw("ai-builder"))
    S = lua.execute(SIM, B, W, raw("ai-grandplan"), raw("ai-grandplan-marks"), raw("ai-shrine"))
    return SimpleNamespace(lua=lua, B=B, W=W, S=S, t=lambda d: lua.table_from(d, recursive=True))


def py(v):
    if hasattr(v, "keys"):
        ks = list(v.keys())
        if ks and all(isinstance(k, int) for k in ks) and sorted(ks) == list(range(1, len(ks) + 1)):
            return [py(v[k]) for k in range(1, len(ks) + 1)]
        return {k: py(x) for k, x in v.items()}
    return v


# what a growing fort asks for, as the brain does (its own sizes: runs of 5 and 22 Dec)
GROWTH = [
    [dict(kind="workshops", shops=["Still", "Kitchen", "Carpenters", "Masons"]), dict(kind="storage", piles=["food", "wood"], room_size=5),
     dict(kind="dining", tables=8), dict(kind="bedrooms", rooms=12, room_size=3)],
    [dict(kind="bedrooms", rooms=12, room_size=3), dict(kind="workshops", shops=["Craftsdwarfs", "Mechanics"]),
     dict(kind="temple", size="shrine"), dict(kind="tavern", tables=4), dict(kind="storage", piles=["stone", "furniture"], room_size=5)],
    [dict(kind="bedrooms", rooms=20, room_size=3), dict(kind="library", bookcases=6), dict(kind="barracks", beds=4),
     dict(kind="workshops", shops=["Loom", "Clothiers"])],
    [dict(kind="bedrooms", rooms=16, room_size=3), dict(kind="tombs", coffins=6), dict(kind="memorial", name="Ast the Grey"),
     dict(kind="storage", piles=["cloth"], room_size=5)],
]


def rows(v) -> list:
    """A list out of Lua (an empty table comes over as a dict)."""
    return v if isinstance(v, list) else []


def p_tiles(g, p):
    return {x: list(col.keys()) for x, col in g.B.layouts.tiles_from_dig(g.t(p["cells"]["dig"])).items()}


def case(fn):
    return test(fn.__name__.replace("_", " "))(fn)


def grow(g, phases=4, each=None):
    """The fort grown through GROWTH: {in_plan, elsewhere, whys}, every level of the plan sound at each phase."""
    out = {"in": 0, "out": 0, "whys": []}
    for n, asks in enumerate(GROWTH[:phases], 1):
        for a in asks:
            r = py(g.S.start(g.t(a)))
            assert r.get("ok"), (a, r)
            out["in" if r.get("grand") else "out"] += 1
            if not r.get("grand"):
                out["whys"].append((a["kind"], r.get("not_in_plan")))
            g.S.dig()
        cut = cut_voids(g) if n >= 2 else 0
        out["cut"] = out.get("cut", 0) + cut
        d = py(g.W.persist["ai-overseer/grandplan"])
        for k in range(len(d["plan"]["levels"])):
            assert g.S.sound(d["z"] - k) == "ok", (n, k, g.S.sound(d["z"] - k))
        for p in rows(py(g.B.load_projects()["list"])):
            for c in rows(p["cells"].get("build")) if p.get("grand") else []:
                x, y = p["anchor"]["x"] + c["x"], p["anchor"]["y"] + c["y"]
                assert g.W.peek(x, y, p["z"]).shape == "FLOOR", ("nothing under it", p["kind"], c, g.W.peek(x, y, p["z"]).shape)
        if each:
            each(n)
    return out


def cut_voids(g):
    rings = 0
    for _ in range(80):
        r = py(g.B.grand_step(False))
        if not r.get("ok") or r["step"] == "done":
            break
        rings += 1
        # the level the ring is on is still whole where the later rings lie, and hangs on rock
        g.S.dig()
        z = r["elevation"]
        assert g.S.sound(z) == "ok", (r, g.S.sound(z))
        rings -= r["step"] == "hollow"
    return rings


def composed(g, site, seed, n=60, lean=None):
    g.S.begin(site)
    r = py(g.S.compose(g.t({"seed": seed, "n": n, "room": 3, "lean": lean or {}})))
    assert r["ok"], r
    return py(g.W.persist["ai-overseer/grandplan"])


if __name__ != "__main__":
    pass                    # (tools/draw_grandplans.py uses the drawn map)
elif not have_lua():
    test("the whole fort's plan, in a Lua engine")(need_lua)
else:
    g = boot()
    WELLS = {"heart": {"well": 9, "terraces": 9, "street": 0, "grove": 0, "nave": 0, "cloister": 0}}

    @case
    def twelve_seeds_on_two_sites_come_out_apart_and_unlike_the_marks():
        G = g.S.G
        plans = [(s, i, composed(g, s, 100 + i)) for s in ("open", "edge") for i in range(12)]
        marks = []
        for _s, _i, d in plans:
            p = g.t(d["plan"])
            assert G.verify(p) is True, G.verify(p)
            v = G.likeness(p)[0]
            assert v < G.ALIKE, v
            marks.append([G.mark_of(G.level_tiles(lv)) for lv in p.levels.values()])
        near = []
        for a in range(len(marks)):
            for b in range(a):
                # two forts: the mean, over one's levels, of the likest level of the other
                m = [max(G.alike(x, y) for y in marks[b]) for x in marks[a]]
                near.append(sum(m) / len(m))
        near.sort()
        assert near[-1] < 0.9 and near[len(near) // 2] < 0.6, (near[-1], near[len(near) // 2])
        assert len({tuple(sorted((k, str(v)) for k, v in d["plan"]["genes"].items())) for _s, _i, d in plans}) == 24
        hearts = {d["plan"]["genes"]["heart"] for _s, _i, d in plans}
        ways = {d["plan"]["genes"]["ways"] for _s, _i, d in plans}
        assert len(hearts) >= 4 and len(ways) >= 6, (hearts, ways)

    @case
    def the_likeness_check_throws_out_what_is_too_near():
        G = g.S.G
        d = composed(g, "open", 5)
        p = g.t(d["plan"])
        before = G.likeness(p)[0]
        lv = G.mark_of(G.level_tiles(p.levels[1]))
        g.lua.globals().LV = lv
        g.lua.execute("S.G.LIKENESS = {x = LV}")
        try:
            assert G.likeness(p)[0] > 0.99 and before < G.ALIKE
            assert G.compose(g.t({"seed": d["seed"], "n": 60, "room": 3, "first": d["plan"]["draw"],
                                  "dirs": {}}), g.lua.eval("function() return true end"), None) is not None
        finally:
            g.lua.execute("S.G.LIKENESS = S.M.MARKS")
        # a mark a little worn is still known
        for m in py(g.S.M.MARKS).values():
            worn = "".join("0" if i % 11 == 0 else c for i, c in enumerate(m))
            assert G.alike(G.unpack_mark(worn), G.unpack_mark(m)) > G.ALIKE

    @case
    def a_growing_fort_digs_its_plan_level_by_level_and_nothing_hangs():
        got, cut = 0, 0
        for site, seed in (("open", 1), ("open", 2), ("open", 3), ("edge", 4), ("edge", 5), ("open", 6), ("edge", 7)):
            composed(g, site, seed, lean=WELLS if seed % 2 == 0 else None)
            r = grow(g)
            got += r["in"]
            cut += r["cut"]
            assert r["in"] >= 11, r
        assert got >= 85 and cut >= 6, (got, cut)

    @case
    def a_level_of_the_plan_holds_what_was_asked():
        composed(g, "open", 1)
        for a in GROWTH[0]:
            r = py(g.S.start(g.t(a)))
            assert r.get("grand"), r
            g.S.dig()
        ps = py(g.B.load_projects()["list"])
        by = {p["kind"]: p for p in ps}
        beds = [c for c in by["bedrooms"]["cells"]["build"] if c["text"] == "b"]
        assert len(beds) == 12 and by["bedrooms"]["furniture"]["Bed"] == 12 and len(by["bedrooms"]["cells"]["zone"]) == 12
        assert sum(c["text"] == "t" for c in by["dining"]["cells"]["build"]) == 8
        assert sum(c["text"] == "c" for c in by["dining"]["cells"]["build"]) == 8
        assert len(by["storage"]["cells"]["place"]) == 2
        assert sorted(c["text"] for c in by["workshops"]["cells"]["build"]) == ["wc", "wl", "wm", "wz"]
        # everything stands on a tile its level digs, two things never on one
        for p in ps:
            dug = {(x, y) for x, col in p_tiles(g, p).items() for y in col}
            at = [(c["x"], c["y"]) for c in p["cells"]["build"]]
            assert len(set(at)) == len(at) and set(at) <= dug, p["kind"]
        # another level (not of the plan) is refused its ground
        boxes = py(g.B.grand_boxes())
        r = py(g.B.start_project(g.t(dict(kind="bedrooms", rooms=8, room_size=3)), g.t({"year": 250, "tick": 0}), False))
        assert not r.get("grand") and (not r.get("ok") or all(b["z"] != r["z"] for b in boxes)), r

    @case
    def the_void_waits_for_both_floors_goes_from_the_top_and_stops_in_danger():
        d = composed(g, "open", 9, lean={"heart": {"well": 9, "terraces": 9, "street": 0, "grove": 0, "nave": 0, "cloister": 0}})
        assert any(lv.get("void") for lv in d["plan"]["levels"])
        assert py(g.B.grand_step(False)).get("waiting")
        for a in GROWTH[0] + GROWTH[1] + [dict(kind="bedrooms", rooms=20, room_size=3)] * 2:
            g.S.start(g.t(a))
            g.S.dig()
        g.S.danger = "a danger is about"
        assert "waits" in py(g.B.grand_step(False)).get("error", "")
        g.S.danger = None
        seen = []
        for _ in range(60):
            r = py(g.B.grand_step(False))
            if r.get("step") not in ("void", "hollow"):
                break
            assert py(g.B.grand_step(False)).get("waiting"), "one ring at a time"
            if r["step"] == "void":
                seen.append((r["elevation"], r["wave"]))
            g.S.dig()
        assert seen and seen == sorted(seen, key=lambda t: (-t[0], t[1])), seen
        assert py(g.B.grand_step(False))["step"] == "done"

    @case
    def a_hole_dug_since_loses_one_room_and_a_level_given_up_frees_its_own():
        d = composed(g, "open", 1)
        k = next(i for i, lv in enumerate(d["plan"]["levels"]) if lv["family"] == "homes")
        u = d["plan"]["levels"][k]["units"][0]
        g.W.set(60 + u["x"], 60 + u["y"], d["z"] - k, g.t({"shape": "FLOOR"}))
        r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3))))
        assert r["grand"], r
        d2 = py(g.W.persist["ai-overseer/grandplan"])
        us = d2["plan"]["levels"][k]["units"]
        assert us[0].get("lost") and not us[0].get("p") and sum(1 for x in us if x.get("p")) == 8
        r2 = py(g.S.start(g.t(dict(kind="bedrooms", rooms=6, room_size=3))))
        assert r2["grand"], r2
        assert py(g.B.cancel_project(r["project_id"]))["ok"]
        # the second level's ways are still to be dug, and lead to the staircase
        g.S.dig()
        assert g.S.sound(d["z"] - k) == "ok" or "%d,%d" % (60 + u["x"], 60 + u["y"]) in g.S.sound(d["z"] - k), g.S.sound(d["z"] - k)
        us = py(g.W.persist["ai-overseer/grandplan"])["plan"]["levels"][k]["units"]
        assert sum(1 for x in us if x.get("p") == r["project_id"]) == 0

    @case
    def no_sound_rock_no_plan_and_the_levels_go_where_they_went():
        g.S.begin("open")
        g.lua.execute("for z = 40, 77 do for x = 62, 70 do for y = 40, 80, 3 do S.W.set(x, y, z, {feature = true, shape = 'FLOOR'}) end end end "
                      "for z = 40, 77 do for x = 50, 58 do for y = 40, 80, 3 do S.W.set(x, y, z, {aquifer = true}) end end end")
        r = py(g.S.compose(g.t({"seed": 1, "n": 60})))
        assert not r["ok"] and "no place" in r["error"]
        assert py(g.B.grand_report())["step"] == "none"
        assert "no place" in py(g.B.grand_compose(g.t({}), None, False))["error"]
        g.S.begin("open")
        a = py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3))))
        g.S.begin("open")
        b = py(g.B.start_project(g.t(dict(kind="bedrooms", rooms=8, room_size=3)), g.t({"year": 250, "tick": 0}), False))
        assert a["ok"] and b["ok"] and a["z"] == b["z"] and a["anchor"] == b["anchor"], (a, b)



    def core_tiles(d, k):
        return {(x, y) for s in d["plan"]["levels"][k]["segs"] if s.get("core") for y, a, b in s["runs"] for x in range(a, b + 1)}

    def first(d, family):
        return next(i for i, lv in enumerate(d["plan"]["levels"]) if lv["family"] == family)

    def plan_now():
        return py(g.W.persist["ai-overseer/grandplan"])

    def standing(seed=9):
        """A plan with a void, every level begun and dug, nothing of the void yet."""
        d = composed(g, "open", seed, lean=WELLS)
        for a in GROWTH[0] + GROWTH[1] + [dict(kind="bedrooms", rooms=20, room_size=3)] * 2:
            g.S.start(g.t(a))
            g.S.dig()
        return d

    def until_void():
        for _ in range(9):
            r = py(g.B.grand_step(False))
            assert g.S.sound(plan_now()["z"]) == "ok"
            if r["step"] != "hollow":
                return r
            g.S.dig()
        raise AssertionError(r)

    @case
    def beds_come_before_the_void_and_only_the_way_to_them_is_dug():
        for seed in (9, 3, 11, 14):
            d = composed(g, "open", seed, lean=WELLS)
            k = first(d, "homes")
            r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=4, room_size=3))))
            assert r["grand"], r
            p = py(g.B.load_projects()["list"])[0]
            dug = {(x, y) for x, col in p_tiles(g, p).items() for y in col}
            assert not dug & core_tiles(d, k) and any(core_tiles(d, j) for j in range(len(d["plan"]["levels"]))), (seed, r["tiles"])
            assert r["tiles"] <= 190, (seed, r["tiles"])
        d = composed(g, "open", 9, lean=WELLS)
        assert d["plan"]["count"]["room"] == sum(u["kind"] == "room" for lv in d["plan"]["levels"] for u in lv["units"])

    @case
    def the_void_waits_for_the_rooms_and_never_opens_over_a_shaft_or_under_water():
        d = standing()
        k = next(i for i, lv in enumerate(d["plan"]["levels"]) if lv.get("void"))
        y, x, _b, _w = d["plan"]["levels"][k]["void"][-1]
        r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=2, room_size=3))))
        if r.get("grand") and r["grand"]["level"] in (k + 1, k + 2):
            w = py(g.B.grand_step(False))
            assert w.get("waiting") and "project" in w["error"], w
        g.S.dig()
        assert until_void()["step"] == "void"
        z = d["z"] - k
        for at, what in ((z - 1, {"shape": "EMPTY"}), (z, {"liquid": True}), (z - 1, {"feature": True})):
            old = {f: g.W.peek(60 + x, 60 + y, at)[f] for f in what}
            g.W.set(60 + x, 60 + y, at, g.t(what))
            assert py(g.B.grand_step(False))["step"] == "wait", what
            g.W.set(60 + x, 60 + y, at, g.t(old))

    @case
    def a_ring_nobody_cuts_is_taken_back_and_nothing_under_it_is_cut():
        standing()
        assert until_void()["step"] == "void"
        steps = []
        for _ in range(6):
            g.S.tick = g.S.tick + 11 * 1200
            steps.append(py(g.B.grand_step(False))["step"])
        assert "given_up" in steps and steps[-1] == "blocked", steps
        left = g.lua.eval("function() local n = 0 for _, t in pairs(S.W.tiles) do if t.designated then n = n + 1 end end return n end")()
        assert left == 0, left

    @case
    def a_refused_ring_is_not_asked_for_ever_and_a_job_a_miner_holds_is_no_lost_order():
        standing()
        assert until_void()["step"] == "void"
        g.lua.execute("for n, t in pairs(S.W.tiles) do if t.designated then t.designated = false; S.W.jobs[n] = {} end end")
        for _ in range(8):
            assert py(g.B.grand_step(False)).get("waiting")
        standing()
        while py(g.B.grand_step(True))["step"] == "hollow":
            g.B.grand_step(False)
            g.S.dig()
        real = g.B.qf_try
        g.B.qf_try = g.lua.eval("function() return false, 'dry' end")
        try:
            steps = [py(g.B.grand_step(False))["step"] for _ in range(7)]
        finally:
            g.B.qf_try = real
        assert "given_up" in steps and steps[-1] == "blocked", steps

    @case
    def a_dining_hall_in_a_heart_dug_before_it_still_gets_its_floor():
        n = 0
        for seed in range(1, 9):
            d = composed(g, "open", seed, lean={"heart": {"grove": 9, "nave": 9, "well": 0, "terraces": 0, "street": 0, "cloister": 0}})
            for a in (dict(kind="temple", size="shrine"), dict(kind="library", bookcases=6), dict(kind="tombs", coffins=6)):
                g.S.start(g.t(a))
                g.S.dig()
            r = py(g.S.start(g.t(dict(kind="dining", tables=8))))
            p = py(g.B.load_projects()["list"])[-1]
            if r.get("grand") and plan_now()["plan"]["levels"][first(d, "commons")].get("heart_used"):
                n += 1
                own = {(x, y) for x, col in p_tiles(g, p).items() for y in col}
                assert {(c["x"], c["y"]) for c in p["cells"]["build"]} <= own and len(own) > 40, (seed, len(own))
        assert n >= 4, n

    @case
    def given_up_twice_leaves_no_way_marked_and_a_level_dug_in_part_is_used_again():
        d = composed(g, "open", 1)
        a = py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3))))
        b = py(g.S.start(g.t(dict(kind="bedrooms", rooms=6, room_size=3))))
        assert a["grand"] and b["grand"]
        g.B.cancel_project(a["project_id"])
        g.B.cancel_project(b["project_id"])
        marked = g.lua.eval("function() local n = 0 for _, t in pairs(S.W.tiles) do if t.designated then n = n + 1 end end return n end")
        assert marked() == 0, marked()
        k = first(d, "homes")
        r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3))))
        g.lua.execute("local n = 0 for x = 1, 191 do for y = 1, 191 do local t = S.W.peek(x, y, ...) "
                      "if t.designated and n < 60 then n = n + 1; t.designated = false; t.shape = 'FLOOR' end end end", d["z"] - k)
        g.B.cancel_project(r["project_id"])
        r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3))))
        assert r.get("grand") and r["z"] == d["z"] - k, r

    @case
    def many_damaged_rooms_are_passed_over_in_one_go():
        d = composed(g, "open", 1)
        k = first(d, "homes")
        us = d["plan"]["levels"][k]["units"]
        spoiled = us[:len(us) - 3]
        for u in spoiled:
            g.W.set(60 + u["x"] + u["w"] // 2, 60 + u["y"] + u["h"] // 2, d["z"] - k, g.t({"shape": "FLOOR"}))
        r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=2, room_size=3))))
        assert r.get("grand") and r["z"] == d["z"] - k, r

    @case
    def a_plan_that_cannot_be_saved_starts_nothing_and_an_older_save_searches_anew():
        composed(g, "open", 1)
        real = g.B.grand_commit
        g.B.grand_commit = g.lua.eval("function() return false end")
        try:
            r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3))))
        finally:
            g.B.grand_commit = real
        assert not r["ok"] and not rows(py(g.B.load_projects()["list"])), r
        assert not any(t.designated for t in g.W.tiles.values())
        g.S.begin("open")
        g.lua.execute("S.B.GRAND_JOB = nil; S.B.GRAND_SECONDS = 0")
        try:
            assert py(g.B.grand_compose(g.t({"seed": 3}), None, False))["step"] == "composing"
            job = g.B.GRAND_JOB
            g.S.tick = g.S.tick - 500
            g.B.grand_compose(g.t({"seed": 3}), None, False)
            assert not g.lua.eval("rawequal")(g.B.GRAND_JOB, job)
        finally:
            g.lua.execute("S.B.GRAND_JOB = nil; S.B.GRAND_SECONDS = 0.25")
        g.W.persist["ai-overseer/grandplan"] = g.t({"none": {"at": g.S.tick + 9000, "why": "x"}})
        assert py(g.B.grand_report())["step"] == "compose"

    @case
    def what_a_level_says_it_holds_is_what_it_holds():
        for seed in (1, 2, 4, 6):
            for size in (2, 3):
                g.S.begin("open")
                assert py(g.S.compose(g.t({"seed": seed, "n": 60, "room": size})))["ok"]
                r = py(g.S.start(g.t(dict(kind="bedrooms", rooms=4, room_size=size))))
                assert r.get("grand"), r
                p = py(g.B.load_projects()["list"])[-1]
                texts = [c["text"] for c in p["cells"]["build"]]
                f = p["furniture"]
                assert (texts.count("b"), texts.count("f"), texts.count("h"), texts.count("d")) == (
                    f["Bed"], f.get("Cabinet", 0), f.get("Box", 0), f["Door"]), (seed, size, f)


def _ctx(citizens=50, **cfg):
    m = Memory()
    m.ext = {}
    return SimpleNamespace(memory=m, cfg=dict(PLANNER_CONFIG, grandplan_on=True, **cfg), traits={}, citizens=citizens, rules={}, now=100000)


def _state(**d):
    return {"grand_plan": d, "civ_alert": False, "others_on_map": {"threats": []}, "dwarves": {"total": 50, "adults": 45}, "entrances": {}}


@case
def it_ships_off_and_the_brain_asks_only_for_what_may_wait():
    assert PLANNER_CONFIG["grandplan_on"] is False
    P = PG
    real, P.young_fort = P.young_fort, lambda s, cfg: False
    try:
        ps, notes = [], []
        P.plan_rule(_state(step="compose"), _ctx(), ps, notes)
        assert [p.action["step"] for p in ps] == ["compose"] and ps[0].action["n"] == 80
        seeds = []
        for own in ("W~A.5000~1#7", "W~B.5001~1#7"):
            c, one = _ctx(), []
            c.memory.culture = {"seed": own}
            P.plan_rule(_state(step="compose"), c, one, notes)
            seeds.append(one[0].action["seed"])
        assert seeds[0] != seeds[1]
        ps = []
        P.plan_rule(_state(step="compose"), _ctx(citizens=20), ps, notes)
        assert not ps
        P.plan_rule(dict(_state(step="void"), civ_alert=True), _ctx(), ps, notes)
        assert not ps
    finally:
        P.young_fort = real
    beds = Proposal("housing", {"type": "start_project", "kind": "bedrooms", "rooms": 8}, "beds", 5)
    mood = Proposal("moods", {"type": "start_project", "kind": "workshops", "shops": ["Loom"], "urgent": True}, "a mood", 9)
    ward = Proposal("health", {"type": "start_project", "kind": "hospital", "beds": 4}, "beds", 5)
    P.offer(_state(step="build"), _ctx(), [beds, mood, ward], [])
    assert beds.action["grand"] is True and "grand" not in mood.action and "grand" not in ward.action
    beds.action.pop("grand")
    P.offer(_state(step="compose"), _ctx(), [beds], [])
    assert "grand" not in beds.action


@case
def the_charter_leans_the_choices_and_rules_none_out():
    a = PG.lean({}, {"danger": "duels", "grammar": {"shape": "round", "motif": "spiral", "spacing": "wide"}})
    b = PG.lean({"deference": 100, "grandeur": -100}, {"danger": "holds", "grammar": {"shape": "cruciform", "motif": "cross"}})
    assert a["ways"]["spiral"] > 1 and a["heart"]["terraces"] > 1 and b["symmetry"]["both"] > 2 and a != b
    for row in list(a.values()) + list(b.values()):
        assert all(0.1 <= w <= 9 for w in row.values())
    assert PG.lean({}, None) == {} and all(set(r) <= set(PG.GENES[k]) for k, r in {**a, **b}.items())
    src = (ROOT / "lua" / "ai-grandplan.lua").read_text(encoding="utf-8")
    for k, vs in PG.GENES.items():            # both files name the same choices
        line = next(x for x in src.splitlines() if x.strip().startswith(f"{k} = {{"))
        assert all(v in line for v in vs), k


if __name__ == "__main__":
    sys.exit(finish())
