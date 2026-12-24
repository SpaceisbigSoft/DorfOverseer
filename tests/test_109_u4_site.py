"""(0.109 u4) Real ground: the stair survey on three real maps (slopes and woods judged as they are), the land's
features given a name, a hall and a lead for the charter, and the closed cavern part's dry-run planner.

The maps (tests/fixtures/f109/ground-*.json.gz) are three saves with everything dug or built taken off
(tools/study_ground.py). Where their player dug is NOT the measure here (his own words, 23 Dec): the survey is
asked for several good and different places, and to turn none away for a bad reason.

    python tests/test_109_u4_site.py
"""

from __future__ import annotations

import base64
import gzip
import json
import sys
import zlib
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
from harness import make_test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import design_rules  # noqa: E402
import nature  # noqa: E402
import planner_design as PD  # noqa: E402
import ruler_charter as C  # noqa: E402
import stairsite  # noqa: E402
import ground_world as GW  # noqa: E402

LUA = GW.LUA


def test(name):
    return make_test()(name)


def ask(seed=1, want=None, **over):
    return LUA.table_from({"seed": seed, "want": LUA.table_from(want or stairsite.want()), **over})


def survey(name, wagon=None, seed=1, want=None, **over):
    B, _W = GW.load(name, wagon)
    r = B.found_fort(True, False, ask(seed, want, **over))
    return r, B.SITE_JOB.result


def sites(res):
    return list(res.sites.values())


@test("the fault: on real hills and woods the old checks turned nearly every place away; now twice as many stand")
def _():
    for name, least in (("hill", 30), ("volcano", 18), ("brook", 55)):
        old, new = sites(survey(name, rough=False)[1]), sites(survey(name)[1])
        assert len(new) >= least and len(new) >= len(old), (name, len(old), len(new))
        if name != "brook":                      # (flat and open: nothing was wrong there)
            assert len(new) >= 1.6 * len(old), (name, len(old), len(new))


@test("several good and different places on each real map, from the middle and from other wagons; none in warm or wet rock")
def _():
    for name in GW.NAMES:
        g = GW.ground(name)
        spots = {(r.x, r.y) for r in (survey(name, seed=i)[0] for i in range(1, 13))}
        far = []
        for x, y in sorted(spots):
            if all(max(abs(x - a), abs(y - b)) >= 12 for a, b in far):
                far.append((x, y))
        assert len(far) >= 4, (name, sorted(spots))
        for wagon in ((g.X // 3, g.Y // 3), (g.X * 2 // 3, g.Y // 3), (g.X // 2, g.Y * 3 // 4)):
            r, res = survey(name, wagon)
            assert r.ok and res and r.site and res.good >= 1, (name, wagon, r.error, r.survey_why)
            if (name, wagon) == ("volcano", (160, 80)):      # wet ground and steps: one place, and it was missed before
                assert survey(name, wagon, rough=False)[0].site is None
        for s in sites(survey(name)[1]):
            for r in range(2, 2 + s.gate.len):               # (review) the way out is ground, not a trunk from further down
                for side in (-1, 0, 1):
                    x, y = s.x + s.gate.dx * r + s.gate.dy * side, s.y + s.gate.dy * r + s.gate.dx * side
                    assert g.h[y * g.X + x] == s.z and g.k[y * g.X + x] in (0, 1, 3), (name, s.x, s.y, x, y)
            for dx, dy in ((0, 0), (8, 8), (-8, 8), (8, -8), (-8, -8)):
                i = (s.y + dy) * g.X + s.x + dx
                top = s.z - s.rock - s.fall                       # under it: s.dry levels of whole dry rock everywhere
                assert g.k[i] != 7 and g.h[i] - 1 >= top, (name, s.x, s.y, s.fall, g.h[i], s.z)
                assert g.h[i] - g.dry[i] <= top - s.dry + 1 or g.dry[i] == 60, (name, s.x, s.y, dict(s))


@test("open magma counts for a fort that wants it, and never on its rim; the old answer with the switch off")
def _():
    keen = dict(stairsite.want(), fire=4)
    cold = dict(stairsite.want(), fire=0)
    for name in ("hill", "volcano"):
        def mean(w):
            d = [survey(name, seed=i, want=w)[0].site.fire for i in range(1, 9)]
            return sum(d) / len(d), min(d)
        assert mean(keen)[0] < mean(cold)[0] and mean(keen)[1] >= 12, name
    assert survey("brook")[0].site.fire is None
    r = survey("volcano", rough=False, nature=False)[0].site
    assert r.fire is None and r.nature is None and r.fall == 0


def land(name, seed=1):
    s = survey(name, seed=seed)[0].site
    return {"founding": {"stairs": True, "site": {"seed": s.seed, "nature": [dict(f) for f in s.nature.values()]}},
            "fort": {"name": "Testfort"}, "settings": {"traits": {}}}


@test("the land's features are read off the real maps: the volcano, the cliff, the brook, with the way to them")
def _():
    kinds = {n: {f["kind"] for f in nature.seen(land(n))} for n in GW.NAMES}
    assert "volcano" in kinds["hill"] and {"volcano", "cliff"} <= kinds["volcano"] and "brook" in kinds["brook"], kinds
    assert "cliff" not in kinds["hill"] | kinds["brook"], kinds          # (a long slope is no cliff)
    for n in GW.NAMES:
        g = GW.ground(n)
        for f in nature.seen(land(n)):
            near = {g.k[(f["y"] + b) * g.X + f["x"] + a] for a in range(-3, 4) for b in range(-3, 4)
                    if 0 <= f["x"] + a < g.X and 0 <= f["y"] + b < g.Y}           # (the grid looks at every 4th tile)
            assert {"volcano": 7, "brook": 4, "river": 5, "lake": 6}.get(f["kind"], 0) in near, (n, f, near)
            assert 0 < f["dist"] <= 80 and (f["dir"] or f["dist"] < 6)


@test("a name and a hall: drawn once, kept, different between forts; one hall only; the switch off: nothing")
def _():
    names, picks = set(), set()
    for i in range(1, 13):
        s, m = land("volcano", i), SimpleNamespace(ext={})
        f = nature.chosen(s, m, {})
        assert nature.chosen({}, m, {}) is f and m.ext["stairsite"]["nature"] is f
        json.dumps(m.ext)
        names.add(f["name"])
        picks.add(f["kind"])
        assert PD.NAME_RE.match(f"The Great Hall by {f['name']}"), f
    assert len(names) >= 6 and len(picks) >= 2, (names, picks)
    s, m = land("volcano"), SimpleNamespace(ext={})
    assert nature.claim(s, m, {}, {"kind": "ziggurat"}) is None                      # above ground: not this one
    got = nature.claim(s, m, {}, {"kind": "great_hall"})
    assert got and set(got["toward"]) == {"x", "y"}
    held = {"status": "building", "nature": got}
    assert nature.claim(s, m, {}, {"kind": "god_hall"}, [held]) is None
    assert nature.claim(s, m, {}, {"kind": "god_hall"}, [dict(held, status="dropped")]) == got   # it was never built
    nature.kept(m)
    assert nature.claim(s, m, {}, {"kind": "god_hall"}) is None
    assert nature.chosen(s, SimpleNamespace(ext={}), {"stairsite_nature": False}) is None
    assert nature.chosen({"founding": {"stairs": True}}, SimpleNamespace(ext={}), {}) is None    # an older fort


@test("the hall goes where it faces the feature; on a site that does not, the name is not kept")
def _():
    rows = [{"id": "S1", "ground": "rock", "district": "halls", "near": []},
            {"id": "S2", "ground": "rock", "district": None, "near": [], "facing": True},
            {"id": "S3", "ground": "rock", "district": None, "near": ["magma"]}]
    assert design_rules.pick_site(rows, "god_hall", {}) == "S1"
    assert design_rules.pick_site(rows[:2], "god_hall", {}, "cliff") == "S2"
    # (review) "near magma" or "near river" may be another one: only the side of the stair counts, above every taste
    assert design_rules.pick_site(rows, "god_hall", {}, "volcano") == "S2"
    lake = [{"id": "S1", "ground": "rock", "district": "halls", "near": ["river"]}, rows[1]]
    assert design_rules.pick_site(lake, "god_hall", {"motif": "wave"}, "lake") == "S2"
    assert not design_rules.lies_by(lake[0], "lake") and design_rules.lies_by(rows[1], "volcano")
    e = {"name": "Hall by Embermouth", "nature": {"was": "Hall"}}
    PD._nature_off(e)
    assert e == {"name": "Hall"}
    f = LUA.eval("function(B, dx, dy) local o = {} for i, d in ipairs(B.facing_first({{x=0,y=1},{x=-1,y=0},{x=0,y=-1},{x=1,y=0}},"
                 " dx, dy)) do o[i] = d.x .. ',' .. d.y end return table.concat(o, ' ') end")
    assert f(GW.B, 30, 5) == "1,0 0,1 0,-1 -1,0" and f(GW.B, 0, -9).startswith("0,-1")


@test("through the planner: the sites are asked for towards the feature, the answer's `facing` is kept, the hall carries the name")
def _():
    keep = PD.landmark_times, PD.open_slots
    PD.landmark_times, PD.open_slots = (lambda *a: None), (lambda s: 1)
    try:
        for facing in (True, None):
            s, m = land("volcano"), SimpleNamespace(ext={}, culture={"design": {"mode": "guided", "lang": {"landmarks": [{"kind": "god_hall"}]}}},
                                                    atlas={})
            s["dwarves"] = {"total": 60}
            props, notes = [], []
            PD.run_landmarks(s, {}, {}, props, notes, m, "guided", 1000)
            a = props[0].action
            f = m.ext["stairsite"]["nature"]
            assert a["type"] == "blueprint_sites" and a["toward"] == {"x": f["x"], "y": f["y"]}, a
            PD.note_design(props[0], {"ok": True, "sites": [{"id": "S1", "ground": "rock", "near": [], "facing": facing}]}, s, m, 1000)
            props.clear()
            PD.run_landmarks(s, {}, {}, props, notes, m, "guided", 1001)
            assert props, (notes, m.atlas)
            assert "name" in props[0].action, (props[0].action, notes, m.atlas)
            name = props[0].action["name"]
            assert props[0].action["type"] == "build_blueprint" and (f["name"] in name) == bool(facing), (name, facing)
    finally:
        PD.landmark_times, PD.open_slots = keep


@test("the charter's seeds offer the land; without it they are as before")
def _():
    s = land("volcano")
    lines = C.seeds(C.facts(s), "a")
    assert any("volcano" in x and "carry its name" in x for x in lines), lines
    s["founding"]["site"].pop("nature")
    plain = C.facts(s)
    assert "nature" not in plain["site"] and not any("volcano" in x for x in C.seeds(plain, "a"))


# --- the cavern: tests/fixtures/f109/cavern-edge.json.gz, the first cavern of a real map (its western 100
# columns, 8 levels), as it stands (`now`: built up at the map's edge) and with what was built taken off (`before`)

GLUE = r"""
local text, w, h, z1, levels, G, map_w = ...
local function read(x, y, z)
  if x >= w or z < z1 or z >= z1 + levels then return nil end
  local n = ((z - z1) * h + y) * w + x + 1
  local c = text:sub(n, n)
  if c == 'w' then return {shape = 'FLOOR', feature = true, liquid = true, depth = 3} end
  if c == '?' then return {shape = 'EMPTY', feature = true, hidden = true} end
  local shape = ({['#'] = 'WALL', ['.'] = 'FLOOR', ['/'] = 'RAMP', v = 'RAMP_TOP', [' '] = 'EMPTY', ['~'] = 'EMPTY',
                  ['<'] = 'STAIR_UP', ['>'] = 'STAIR_DOWN', X = 'STAIR_UPDOWN', f = 'FLOOR'})[c]
  local dark = DARK and DARK(x, y, z)
  return {shape = shape, feature = c ~= 'f' and c ~= '#', liquid = c == '~', depth = c == '~' and 7 or 0, hidden = dark}
end
return function(x, y, z, opts) return G.plan({x = x, y = y, z = z}, opts, read, {map_w, h}) end
"""


def cavern(which):
    d = json.loads(gzip.decompress((ROOT / "tests/fixtures/f109/cavern-edge.json.gz").read_bytes()))
    env = LUA.eval("setmetatable({}, {__index = _G})")
    LUA.execute("local s, e = ...; assert(load(s, 'garden', 't', e))()",
                (ROOT / "lua/ai-cavern-garden.lua").read_text(encoding="utf-8"), env)
    text = zlib.decompress(base64.b64decode(d[which])).decode()
    return LUA.execute(GLUE, text, d["w"], d["h"], d["z"], d["levels"], env, 192), text, d


def foot(text, d, x, y):
    for z in range(d["levels"]):
        if text[(z * d["h"] + y) * d["w"] + x] == ".":
            return x, y, d["z"] + z
    raise AssertionError((x, y))


@test("a cavern part closed in: the walls named do close it, and a part already built up at the map's edge needs fewer")
def _():
    plan, text, d = cavern("before")
    start = foot(text, d, 60, 60)
    best = plan(*start, LUA.table_from({"walls": 80})).best
    assert best.inside >= 1000 and best.walls <= 80 and len(best.cells) == best.walls, dict(best)
    # the same walk again with those walls standing: it ends inside, and never at the map's edge
    walled = list(text)
    for c in best.cells.values():
        n = ((c.z - d["z"]) * d["h"] + c.y) * d["w"] + c.x
        assert walled[n] in "./", (c.x, c.y, c.z)                # each on a floor a wall can stand on
        walled[n] = "#"
    env = LUA.eval("setmetatable({}, {__index = _G})")
    LUA.execute("local s, e = ...; assert(load(s, 'garden', 't', e))()",
                (ROOT / "lua/ai-cavern-garden.lua").read_text(encoding="utf-8"), env)
    again = LUA.execute(GLUE, "".join(walled), d["w"], d["h"], d["z"], d["levels"], env, 192)(*start, LUA.table_from({}))
    last = list(again.rings.values())[-1]
    assert again.whole and again.tiles_seen <= best.inside and last.walls == 0, (again.tiles_seen, best.inside, dict(last))
    # the north part: open to the map's edge at first, built up there now
    was = plan(*foot(text, d, 70, 20), LUA.table_from({"walls": 80})).best
    plan2, text2, d2 = cavern("now")
    now = plan2(*foot(text2, d2, 70, 20), LUA.table_from({"walls": 80})).best
    assert was.edge > 0 and now.edge == 0 and now.walls < was.walls, (dict(was), dict(now))


@test("never through what is not known: unseen floor beside a ring rules it out; no cavern floor: refused; nothing is ordered")
def _():
    plan, text, d = cavern("before")
    start = foot(text, d, 60, 60)
    LUA.execute("function DARK(x, y, z) return y > 66 end")
    try:
        r = plan(*start, LUA.table_from({"walls": 80, "least": 100}))
        assert r.best is None or r.best.d < 7, dict(r.best)
        assert any(q.dark > 0 for q in r.rings.values())
    finally:
        LUA.execute("DARK = nil")
    r = plan(1, 100, d["z"] + 40, LUA.table_from({}))
    assert r.ok is False and "no cavern floor" in r.error
    src = (ROOT / "lua/ai-cavern-garden.lua").read_text(encoding="utf-8")
    assert not any(w in src for w in ("quickfort", "constructBuilding", "dig =", "site_put"))


def small(planes, w, h, wagon, levels=60):
    GW.W.ground(w, h, levels, *(bytes(planes[k]) for k in ("h", "k", "soil", "dry", "end", "group")), bytes(w * h), *wagon)


@test("(review) a trunk's foot is known though DF never calls it outside; a short clear lane never hides a longer one with a tree")
def _():
    for name in GW.NAMES:
        g = GW.ground(name)
        GW.load(name)
        i = next(i for i, k in enumerate(g.k) if k == 3)
        t = GW.B.tile_info(i % g.X, i // g.X, g.h[i])
        assert t.material == "TREE" and not t.outside
    w = h = 27                                       # one node of the grid only is far enough from the edge: (14, 14)
    kinds = [2] * (w * h)
    for y in range(9, 20):
        for x in range(9, 20):
            kinds[y * w + x] = 0
    kinds[13 * w + 20], kinds[14 * w + 20], kinds[15 * w + 20] = 0, 3, 0       # one tile more to the east, a tree on it
    n = w * h
    small({"h": [30] * n, "k": kinds, "soil": [0] * n, "dry": [29] * n, "end": [0] * n, "group": [1] * n}, w, h, (14, 14))
    r = GW.B.found_fort(True, False, ask())
    f = r.site
    assert f and (f.x, f.y) == (14, 14) and f.gate.len == 5 and f.gate.trees == 1 and f.gate.dir == "east", (r.error, r.survey_why)


@test("(review) a survey begun with other switches is not taken over; a large lake is walked inside the frame's budget")
def _():
    B, _W = GW.load("volcano")
    a = B.found_fort(True, False, ask()).site
    b = B.found_fort(True, False, ask(rough=False, nature=False)).site
    assert a.nature is not None and b.nature is None and b.fall == 0 and B.SITE_JOB.rough is False
    count = LUA.eval("""function(B)
        local nodes, list, pauses = {}, {}, 0
        for i = 0, 39 do for j = 0, 39 do
            local n = {i = i, j = j, x = i * 4, y = j * 4, z = 9, k = 'water', wet = 'pool'}
            nodes[i * 1000 + j] = n; table.insert(list, n)
        end end
        local r = B.land_features(nodes, list, function() pauses = pauses + 1 end)
        return pauses - #list, #r end""")
    assert tuple(count(B)) == (1600, 1), tuple(count(B))


@test("(review) an AI's drawing on the far side gives the feature back; on the right side the hall bears its name")
def _():
    keep = PD.landmark_times, PD.open_slots, PD.ai_draws
    PD.landmark_times, PD.open_slots, PD.ai_draws = (lambda *a: None), (lambda s: 1), (lambda m: True)
    try:
        for facing in (True, None):
            claim = {"kind": "cliff", "name": "Ravenedge", "toward": {"x": 1, "y": 1}, "was": "The God Hall"}
            e = {"id": 1, "kind": "god_hall", "name": "The God Hall by Ravenedge", "status": "drawing", "by": "ai",
                 "env": [23, 23, 1, "rock"], "nature": claim}
            m = SimpleNamespace(ext={}, culture={}, atlas={"landmarks": {"next": 2, "list": [e], "drawn": {
                "for": 1, "site": "S1", "bp": {}, "name": "The Lantern"}, "sites": {"for": 1, "asked": 1000, "list": [
                    {"id": "S1", "ground": "rock", "near": [], "facing": facing}]}}})
            props = []
            PD.run_landmarks({"dwarves": {"total": 60}}, {}, {}, props, [], m, "architect", 1001)
            assert props[0].action["type"] == "build_blueprint", props[0].action
            assert props[0].action["name"] == ("The Lantern by Ravenedge" if facing else "The Lantern")
            assert bool(e.get("nature")) == bool(facing)
    finally:
        PD.landmark_times, PD.open_slots, PD.ai_draws = keep
    import nature as N
    assert all(hasattr(N, x) for x in N.__all__)


def little(*levels, **opts):
    """A plan on a small cavern drawn in rows, the lowest level first, from the tile marked S."""
    h, w = len(levels[0]), len(levels[0][0])
    text = "".join("".join(rows) for rows in levels)
    s = text.index("S")
    env = LUA.eval("setmetatable({}, {__index = _G})")
    LUA.execute("local s, e = ...; assert(load(s, 'garden', 't', e))()",
                (ROOT / "lua/ai-cavern-garden.lua").read_text(encoding="utf-8"), env)
    plan = LUA.execute(GLUE, text.replace("S", "."), w, h, 5, len(levels), env, w)
    return plan(s % w, s // w % h, 5 + s // (w * h), LUA.table_from(dict({"least": 4}, **opts)))


@test("(review) the garden's plan names every way it leaves open: the fort's diggings, water below, a cliff's edge, unseen air")
def _():
    lid = ["#########"] * 5
    def room(row, below=lid, **o):
        return little(below, ["#########", "#S......#", "#.......#", row, "#########"], lid, **o)
    shut = room("#.......#").best
    assert shut.walls == 0 and shut.inside == shut.usable == 21 and shut.ways == shut.wet == shut.drops == 0
    r = little(lid, ["#########", "#S......#", "#.......#", "#.......#", "####f####"], lid)
    assert r.best.ways == 1 and r.best.open[1].y == 4 and any("not the cavern" in x for x in r.needs.values()), dict(r.best)
    under = ["#########", "#########", "#########", "###~#####", "#########"]
    r = room("#..>....#", under)
    assert r.best.wet == 1 and any("swimmer" in x for x in r.needs.values()), dict(r.best)
    r = room("#...  ..#")
    assert r.best.drops == 2 and any("flies" in x for x in r.needs.values()), dict(r.best)
    r = room("#...?...#")
    rings = {q.d: q.dark for q in r.rings.values()}
    assert max(rings.values()) == 1 and (r.best is None or rings[r.best.d] == 0), rings


@test("(review) no wall is planned in shallow water; the edge's walls take from the room; odd limits are refused in words")
def _():
    lid = ["############"] * 3
    r = little(lid, ["############", "#S....w.....", "############"], lid)
    for c in (r.best.cells.values() if r.best else []):
        assert c.x != 6, dict(r.best)
    last = list(r.rings.values())[-1]
    assert last.edge == 1 and last.usable == last.inside - 1 == 10
    assert little(lid, ["############", "#S..........", "############"], lid, least=11, walls=1).best is None
    for bad in ({"least": 4000.5}, {"walls": 1.5}, {"walls": -1}):
        r = little(lid, ["############", "#S..........", "############"], lid, **bad)
        assert r.ok is False and "whole numbers" in r.error


if __name__ == "__main__":
    finish()
