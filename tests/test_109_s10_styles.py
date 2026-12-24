"""(dev109, s10) A charter's own arrangements of bedrooms and workshops, and its motif in the floors
(lua/ai-layouts-rooms.lua, ruler_charter.language, the floors that place them).

    python tests/test_109_s10_styles.py
"""

from __future__ import annotations

import copy
import itertools
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "brain" / "tools"), str(ROOT / "tools")]
from harness import finish, make_test, need_lua  # noqa: E402

need_lua()
import culture  # noqa: E402
import customs  # noqa: E402
import design  # noqa: E402
import planner_guided  # noqa: E402
import ruler_charter as C  # noqa: E402
import test_109_ruler_charter as R  # noqa: E402
import test_b16_floors_end_to_end as F  # noqa: E402
import test_layouts as T  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

PLANS = tuple(C.SHAPE_ROOMS.values())
SHOPS = ["Still", "Kitchen", "Masons", "Carpenters", "Craftsdwarfs", "Loom", "Tanners", "Mechanics", "Jewelers",
         "Ashery", "Bowyers", "Smelter"]


def reset():
    customs.set_taboo(None)
    F._reset()


test = make_test(before=reset)


def near4(x, y):
    return ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))


def near8(x, y):
    return [(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]


def walk(open_, start):
    seen, todo = set(), [start]
    while todo:
        p = todo.pop()
        if p in open_ and p not in seen:
            seen.add(p)
            todo += near8(*p)
    return seen


def sound(L, tiles, cells, what):
    """Every free tile reached on foot (dwarves step diagonally) with statues and workshops solid; every dug
    tile reached 4 ways (common_checks)."""
    T.common_checks(L, tiles, cells)
    build = {(x, y): t for ph, x, y, t in cells if ph == "build"}
    shops = {p for p, t in build.items() if t[0] in "we"}
    solid = {p for p, t in build.items() if t == "s"} | \
        {(x + i, y + j) for x, y in shops for i in (-1, 0, 1) for j in (-1, 0, 1)}
    pic = lambda: what + "\n" + T.draw(tiles, cells)        # noqa: E731
    assert not {p for p, t in build.items() if t == "s"} & {(x + i, y + j) for x, y in shops for i in (-1, 0, 1)
                                                            for j in (-1, 0, 1)}, pic()
    assert all((x + i, y + j) in tiles for x, y in shops for i in (-1, 0, 1) for j in (-1, 0, 1)), pic()
    free = tiles - solid
    assert walk(free, (1, 0)) == free, "a corner cut off: " + pic()
    for x, y in shops:
        assert any((x + i, y + j) in free for i in (-2, 0, 2) for j in (-2, 0, 2) if not (i and j)), pic()
    return build


@test("bedrooms: every plan, 2-32 rooms of 2-4, walls of 1 and 2: each room its own size, furniture, zone and "
      "one door between two walls, reached on foot (the usual rows' furniture and floor, so their value)")
def _():
    for plan, n, size, spacing in itertools.product(PLANS, (2, 3, 4, 5, 6, 7, 8, 9, 13, 16, 32), (2, 3, 4), (0, 60)):
        what = f"{plan} {n} x {size}, spacing {spacing}"
        L, tiles, cells = T.layout("bedrooms", rooms=n, room_size=size,
                                   style={"rooms": plan, "statues": 1 + n % 2, "spacing": spacing})
        assert L.summary.rooms_plan == plan and L.summary.rooms == n == L.summary.beds, what
        build = sound(L, tiles, cells, what)
        L0, _t, _c = T.layout("bedrooms", rooms=n, room_size=size)
        assert {k: v for k, v in L.furniture.items() if k != "Statue"} == dict(L0.furniture), what
        pic = lambda: what + "\n" + T.draw(tiles, cells)        # noqa: E731
        doors = {p for p, t in build.items() if t == "d"}
        for ph, x, y, t in cells:
            if ph != "zone":
                continue
            assert t == f"b({size}x{size})", what
            room = {(x + i, y + j) for i in range(size) for j in range(size)}
            assert room <= tiles, "a room short of floor: " + pic()
            ways = {q for p in room for q in near4(*p)} & tiles - room
            assert len(ways) == 1 and ways <= doors, "a room open to its neighbour: " + pic()
            # not even a corner: a diagonal step past the door
            ring = {(p[0] + i, p[1] + j) for p in room for i in (-1, 0, 1) for j in (-1, 0, 1)} & tiles - room
            assert ring == ways, "a room touched at a corner: " + pic()
            assert Counter(build[p] for p in room if p in build) == Counter("b" if size == 2 else "bfh"), pic()
            dx, dy = next(iter(ways))
            assert any((dx + a, dy + b) not in tiles and (dx - a, dy - b) not in tiles for a, b in ((1, 0), (0, 1))), pic()


@test("workshops: every plan, 1-12 shops: each whole, its rooms_at at its middle, nothing beside it cut off")
def _():
    for plan, n in itertools.product(PLANS, range(1, 13)):
        for style in ({}, {"customs": ["ore_piles"]}):
            kw = dict(shops=SHOPS[:n], style=dict(rooms=plan, statues=n % 3))
            kw["style"].update({k: T.LUA.table_from(v) for k, v in style.items()})
            L, tiles, cells = T.layout("workshops", **kw)
            build = sound(L, tiles, cells, f"{plan} {n} shops")
            at = {str(c.text): (c.x, c.y) for c in L.rooms_at.values()}
            assert {f"shop:{s}" for s in SHOPS[:n]} <= set(at), at
            assert all(build[at[f"shop:{s}"]] == T.M.WORKSHOPS[s] for s in SHOPS[:n])
            assert ("pile" in at) == bool(style and n < 12)


@test("the six arrangements are six: no two share most of their tiles, nor any the usual rows' (two open work halls: at most 85 %)")
def _():
    for kind, kw, most in (("bedrooms", dict(rooms=8, room_size=3), 0.67), ("workshops", dict(shops=SHOPS[:4]), 0.85)):
        drawn = {p: T.layout(kind, style={"rooms": p} if p else {}, **kw)[1] for p in (None, *PLANS)}
        for a, b in itertools.combinations(drawn, 2):
            same = len(drawn[a] & drawn[b]) / len(drawn[a] | drawn[b])
            assert same < most, (kind, a, b, same)


@test("without the two keys nothing changes; an unknown plan is the usual rows; a plan touches no other kind")
def _():
    def cells(kind, **kw):
        return sorted(map(str, T.layout(kind, **kw)[2]))
    for st in ({"rooms": "maze"}, {"rooms": 3}, {"inlay": "yes"}):
        assert cells("bedrooms", rooms=8, room_size=3, style=st) == cells("bedrooms", rooms=8, room_size=3)
    for kind in ("storage", "jail", "dining", "temple", "barracks", "suites"):
        kw = {"piles": ["food", "stone"]} if kind == "storage" else {}
        assert cells(kind, style={"rooms": "court", "smooth": 1}, **kw) == cells(kind, style={"smooth": 1}, **kw), kind


@test("the motif in the floor: engraved in a smoothed hall, smoothed in a rough one, each motif its own figure; "
      "a hall whose value counts is still engraved whole")
def _():
    def decor(kind, **st):
        L, tiles, cells = T.layout(kind, style=st)
        T.common_checks(L, tiles, cells)
        return L, tiles, *({(x, y) for ph, x, y, _t in cells if ph == p} for p in ("smooth", "engrave"))
    figures = set()
    for m in ("ring", "cross", "star", "spiral", "wave"):
        L, tiles, sm, en = decor("tavern", hall="round", motif=m, inlay=True, smooth=1)
        assert sm == tiles and en and en < tiles and L.summary.inlay == len(en), m
        assert 0.1 < len(en) / len(tiles) < 0.6, (m, len(en), len(tiles))
        figures.add(frozenset(en))
        _l, _t, rough, none = decor("tavern", hall="round", motif=m, inlay=True, smooth=0)
        assert rough == en and not none, m
    assert len(figures) == 5
    _l, _t, _s, en = decor("tavern", hall="round", motif="rows", inlay=True, smooth=1)
    assert not en
    for kind in ("dining", "temple"):
        assert decor(kind, motif="star", inlay=True, smooth=3)[3] == decor(kind, motif="star", smooth=3)[3], kind
    whole, cut = decor("tavern", motif="star", smooth=3)[3], decor("tavern", motif="star", inlay=True, smooth=3)[3]
    assert cut < whole


@test("on the hallway floors: every plan is placed by the real builder, apart from every other level, its workshops "
      "with their pile rooms")
def _():
    for plan in PLANS:
        F._reset()
        st = {"rooms": plan, "statues": 1, "smooth": 1, "motif": "ring", "inlay": True}
        fl = {"elevs": [F.ROCK_Z], "run_max": 30, "arms_max": 2}
        for kw in (dict(kind="bedrooms", rooms=8, room_size=3), dict(kind="workshops", shops=SHOPS[:4]),
                   dict(kind="bedrooms", rooms=6, room_size=3)):
            r = F.start(style=copy.deepcopy(st), floor=dict(fl), **kw)
            assert r.ok and r.floor is not None, (plan, r.error, r.not_on_floor)
            assert r.summary.rooms_plan == plan and r.summary.inlay > 0, plan
            if kw["kind"] == "workshops":
                assert r.floor.piles is not None, (plan, "no pile room beside the workshops")
            p = F.project(r.project_id)
            beds = [c for c in F.lua_list(p.cells.build) if c.text == "b"]
            assert len(beds) == kw.get("rooms", 0)
        F.check_floor(F.ROCK_Z, what=plan)


@test("no place for the clusters (a hall of 12): the usual rows, on the floor, and the level is saved as dug")
def _():
    r = F.start(kind="bedrooms", rooms=8, room_size=4, style={"rooms": "court", "statues": 1},
                floor={"elevs": [F.ROCK_Z], "run_max": 12, "run_min": 4, "arms_max": 4})
    assert r.ok and r.floor is not None and r.summary.rooms_plan is None, (r.error, r.not_on_floor)
    p = F.project(r.project_id)
    assert p.params.style.rooms is None and p.params.style.statues == 1
    assert len([c for c in F.lua_list(p.cells.build) if c.text == "b"]) == 8
    F.check_floor(F.ROCK_Z, what="fallback")


@test("the classic way: the clusters off a corridor; a standing level grows without moving a room")
def _():
    F.E.mode = "classic"
    for plan in PLANS:
        F._reset("classic")
        r = F.start(kind="bedrooms", rooms=8, room_size=3, style={"rooms": plan})
        assert r.ok and r.floor is None and r.summary.rooms_plan == plan, (plan, r.error)
        def at(spare):
            L = T.layout("workshops", shops=SHOPS[:3], spare=spare, style={"rooms": plan})[0]
            return {(c.x, c.y): str(c.text) for c in L.rooms_at.values()}
        assert at(1).items() <= at(3).items() and len(at(3)) == 6, plan


@test("the brain: a charter sends its plan for bedrooms and workshops and its motif for every level; a young or "
      "urgent level, the switch off, or no charter: neither")
def _():
    s = R.state("c-y253-summer")
    traits = s["settings"]["traits"]

    def style(c, kind, cfg=R.ON, young=False, urgent=False):
        m = R.ruled(c)
        R.planned(s, m, cfg)
        return planner_guided.level_style(culture.profile_from(traits, m.culture), m, kind, young, urgent)
    for name, c in C.EXAMPLES.items():
        want = C.SHAPE_ROOMS.get(c["grammar"]["shape"])
        for kind in ("bedrooms", "workshops", "temple"):
            st = style(c, kind)
            assert st.get("rooms") == (want if kind != "temple" else None), (name, kind, st)
            assert st.get("inlay") == (True if c["grammar"]["motif"] != "none" else None), (name, kind, st)
    warden = C.EXAMPLES["The Warden"]
    for st in (style(None, "bedrooms"), style(warden, "bedrooms", dict(R.ON, charter_rooms_on=False)),
               style(warden, "bedrooms", dict(PLANNER_CONFIG)), style(warden, "bedrooms", young=True),
               style(warden, "bedrooms", urgent=True)):
        assert "rooms" not in st and "inlay" not in st, st
    assert set(C.SHAPES) == set(C.SHAPE_ROOMS) | {"plain"} and set(PLANS) == set(T.M.ROOM_PLANS)
    assert set(design.MOTIF_FORM.values()) >= {"ring", "cross", "star", "spiral", "wave"}


@test("the bridge takes the two keys, drops an unknown plan, and sends none of its own")
def _():
    import test_d1_guided as G1
    lua, parse = G1.parse_style_env()

    def got(st):
        out = parse(G1.lua_value(lua, st))
        return out.rooms, out.inlay
    assert got({"hall": "round", "rooms": "rotunda", "inlay": True}) == ("rotunda", True)
    assert got({"rooms": "maze", "inlay": 1}) == got({"rooms": 4}) == got({"hall": "round"}) == (None, None)


@test("no two example charters share 45 % of a homes floor (without the clusters: up to 55 %)")
def _():
    import draw_charters as D
    s = R.state()
    homes = {}
    for name, c in C.EXAMPLES.items():
        assert D.build(D.plan_for(c, copy.deepcopy(s))) == [], name
        homes[name] = {(x, y) for x, y, _z in F.designated(D.Z["homes"])}
    for a, b in itertools.combinations(homes, 2):
        assert len(homes[a] & homes[b]) / len(homes[a] | homes[b]) < 0.45, (a, b)


if __name__ == "__main__":
    finish()
