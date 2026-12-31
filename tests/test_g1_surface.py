"""G1 surface seams through the deck, yard, roof and wagon actions."""

from pathlib import Path
import sys
from types import SimpleNamespace

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))
MODULES = ("ai-fire-deck", "ai-walled-yards", "ai-flush-roof", "ai-wagon-way", "ai-builder-deepdepot")


def fort():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "tests/g1_surface.lua").read_text(encoding="utf-8"))
    sources = lua.table_from({name: (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8") for name in MODULES})
    return lua.globals().surface_fixture(sources)


def clear_wagon_footprint(f):
    assert f.wagon().led
    path = f.wagon_path()
    assert path[1].x == 30 and path[1].y == 26 and path[len(path)].y <= 1
    for p in path.values():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                assert f.claimed(p.x + dx, p.y + dy, p.z)


def yard_reservation(f):
    return f.site["ai-overseer/walled-yards"]


def roof_reservation(f):
    return f.site["ai-overseer/flush-roofs"]


def complete_deck(f):
    for stage in ("foot", "stair", "post", "smooth", "slit", "ready"):
        result = f.deck()
        assert result.ok and result.stage == stage, (stage, result.error, result.stage)
        f.finish_jobs()
        assert f.egress(1)


def same_refusal(action, f):
    before = f.marks
    first = action(True)
    second = action(True)
    assert not first.ok and not second.ok and first.error == second.error, (first.error, second.error)
    assert f.marks == before


@test("G1 wagon first refuses the overlapping deck, pen and cap without touching its road")
def wagon_first():
    for feature in ("deck", "yard", "roof"):
        f = fort()
        f.lane()
        if feature == "deck":
            f.deck_site()
        elif feature == "yard":
            f.yard_site(12, 10)
        else:
            f.ramp_roof_site()
        assert f[feature](True).ok, feature
        clear_wagon_footprint(f)
        f.reload()
        same_refusal(f[feature], f)
        assert f.claimed(31, 12, 10)
        if feature != "yard":
            assert f.egress(1 if feature == "deck" else 2)


@test("G1 a pending or completed pen or roof keeps the wagon out of its footprint")
def yard_and_roof_first():
    for feature, slot in (("yard", yard_reservation), ("roof", roof_reservation)):
        f = fort()
        f.lane()
        if feature == "yard":
            f.yard_site(12, 10)
        else:
            f.ramp_roof_site()
        f.refuse_live = True
        first = f[feature]()
        assert not first.ok and slot(f) and not f.marks, (feature, first.error)
        f.reload()
        same_refusal(f.wagon, f)
        if feature == "yard":
            assert f.pedestrian_lane()
        f.refuse_live = False
        result = f[feature]()
        assert result.ok, result.error
        f.finish_jobs()
        if feature == "yard":
            assert f.pedestrian_lane()
            assert f.yard().stage == "gate"
            f.finish_jobs()
            assert f.pedestrian_lane()
            assert f.yard().stage == "use"
            f.finish_jobs()
            assert len(f.zones) == 1 and not f.yard().ok
        else:
            assert f.roof().stage == "roofed" and f.egress(2)
        same_refusal(f.wagon, f)
        assert not f.claimed(31, 12, 10) and slot(f)


@test("G1 the wagon can choose a stable three-wide detour beside a reserved yard")
def wagon_detour():
    f = fort()
    f.lane()
    f.yard_site(12, 10)
    for y in range(5, 20):
        xs = range(29, 38) if y <= 7 or y >= 17 else range(35, 38)
        for x in xs:
            f.tile(x, y, 10, "FLOOR", "GRASS_LIGHT", True)
    f.refuse_live = True
    assert not f.yard().ok and yard_reservation(f) and not f.marks
    route = f.wagon()
    assert route.led and route.cleared == 0
    def route_points():
        path = f.wagon_path()
        return [(path[i].x, path[i].y, path[i].z) for i in range(1, len(path) + 1)]

    path = route_points()
    assert (36, 12, 10) in path and all(f.claimed(x, 12, 10) for x in (35, 36, 37))
    assert not any(f.claimed(x, 12, 10) for x in range(26, 35))
    f.reload()
    assert f.wagon().clear
    assert path == route_points()


@test("G1 door-side preference chooses alternate flats when the wagon has the first choice")
def yard_detour():
    for wagon_first, expected_gate in ((False, 26), (True, 14)):
        f = fort()
        f.lane()
        f.yard_site(12, 10)
        for x in range(5, 16):
            for y in range(7, 18):
                f.tile(x, y, 10, "FLOOR", "GRASS_LIGHT", True)
        if wagon_first:
            clear_wagon_footprint(f)
        assert f.yard().stage == "walls"
        assert yard_reservation(f).yards[1].gate.x == expected_gate
        f.finish_jobs()
        f.reload()
        if wagon_first:
            assert f.wagon_on(False).changed
        assert f.yard().stage == "gate"
        assert yard_reservation(f).yards[1].gate.x == expected_gate
        assert f.pedestrian_lane()


@test("F1 a marked deck tile waits with increasing delays while its stage stays busy")
def busy_deck_wait():
    from planner import Memory, PLANNER_CONFIG
    from planner_core import TICKS_PER_DAY, note_refusal, refusal_key
    from planner_fire_deck import offer

    f = fort()
    f.deck_site()
    assert f.deck().stage == "foot"
    f.finish_jobs()
    f.inspect(30, 12, 11).designated = True
    marks = f.marks
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), citizens=40, traits={"militarism": 40, "fortification": 40},
                          memory=Memory(), rules={}, now=100)
    state = {"civ_alert": False, "others_on_map": {"threats": []},
             "entrances": {"entrances": [{"id": 1, "kind": "surface", "sealed": True, "x": 32, "y": 12, "z": 10}]},
             "fire_deck": {"enabled": True, "stage": "stair", "entrance": {"x": 32, "y": 12, "z": 10}}}
    for days in (2, 4, 8, 8):
        picked = []
        offer(state, ctx, picked, [])
        assert len(picked) == 1
        result = dict(f.deck())
        assert result.get("waiting") and result.get("ok") is False and f.marks == marks, result
        note_refusal(ctx.memory, picked[0], result, ctx.now)
        until = ctx.memory.refusals[refusal_key(picked[0])]["until"]
        assert until - ctx.now == days * TICKS_PER_DAY
        ctx.now = until - 1
        picked = []
        offer(state, ctx, picked, [])
        assert not picked
        ctx.now = until
    f.inspect(30, 12, 11).designated = None
    assert f.deck().ok and f.marks == marks + 1


@test("F1 a reserved defence roof does not get claimed by the deck")
def deck_defence_overlap():
    f = fort()
    f.deck_site()
    f.level_claim(31, 13, 12)
    for dry in (True, False):
        result = f.deck(dry)
        assert not result.ok and not f.marks and not f.site["ai-overseer/fire-deck"], dict(result)
    f.level_boxes = None
    assert f.deck().stage == "foot" and f.marks == 1


@test("F1 the saved second-line bridge is kept clear without advancing the defence report")
def deck_bridge_read():
    f = fort()
    f.deck_site()
    f.line_claim(30, 12, 10)
    assert not f.deck(True).ok
    assert not f.defence_reads, f.defence_reads
    f.line_bridges = None
    assert f.deck(True).stage == "foot" and not f.defence_reads


@test("F1 a flush-roof claim is checked on work tiles and can share the rim")
def deck_flush_roof_claim():
    f = fort()
    f.deck_site()
    f.roof_claim(31, 12, 11)
    assert not f.deck().ok and not f.site["ai-overseer/fire-deck"] and not f.marks
    f.roof_claim(31, 13, 11)
    assert f.deck().stage == "foot" and f.marks == 1
    f.finish_jobs()
    f.roof_claim(31, 12, 11)
    blocked = f.deck()
    assert not blocked.ok and "flush roof" in blocked.error and f.marks == 1


@test("G1 a finished deck stair leaves its gate usable and refuses a wagon in the same throat")
def deck_built_first():
    f = fort()
    f.lane()
    f.deck_site()
    complete_deck(f)
    f.reload()
    same_refusal(f.wagon, f)
    assert not f.claimed(30, 12, 10)


@test("G1 a pending deck stair keeps the wagon out across reload")
def deck_reserved_first():
    f = fort()
    f.lane()
    f.deck_site()
    f.refuse_live = True
    reply = f.deck()
    assert not reply.ok and f.site["ai-overseer/fire-deck"].deck.foot.x == 30 and not f.marks
    f.reload()
    result = f.wagon()
    assert not result.led or not f.claimed(30, 12, 10), "the new route claimed the deck's pending stair foot at (30,12,10)"
    assert f.deck_on(False).changed
    f.reload()
    same_refusal(f.wagon, f)

    # An older save can already hold conflicting records.
    f.seed_old_road()
    f.reload()
    assert f.deck_on(True).changed
    f.refuse_live = False
    before = f.marks
    assert f.deck().error == "the wagon road claims the deck stair foot"
    assert f.marks == before and f.claimed(30, 12, 10)


@test("a saved deck switch blocks a stale job and lets the same deck resume when enabled")
def deck_switch_enforced():
    f = fort()
    f.lane()
    f.deck_site()
    first = f.deck()
    assert first.ok and first.stage == "foot"
    f.finish_jobs()
    assert f.deck_on(False).changed
    f.reload()
    marks = f.marks
    for dry in (False, True):
        result = f.deck(dry)
        assert not result.ok and result.error == "the firing deck is switched off"
        assert f.marks == marks
    same_refusal(f.wagon, f)
    assert f.deck_on(True).changed
    resumed = f.deck()
    assert resumed.ok and resumed.stage == "stair" and f.marks == marks + 1
    assert (resumed.stair.x, resumed.stair.y, resumed.stair.z) == (first.stair.x, first.stair.y, first.stair.z)
    assert f.egress(1)


@test("G1 the yard cannot take the deck roof, with either claim first")
def deck_and_yard():
    faults = []
    for owner, contender in (("deck", "yard"), ("yard", "deck")):
        f = fort()
        f.yard_site(16, 12)
        f.deck_site()
        assert f[owner](True).ok and f[contender](True).ok
        f.refuse_live = True
        assert not f[owner]().ok and not f.marks
        f.reload()
        first, again = f[contender](True), f[contender](True)
        assert first.ok == again.ok and first.error == again.error and f.egress(1)
        if first.ok:
            faults.append(f"{owner} reserved first, then {contender} accepted the shared roof tiles (x=30..32,y=12,z=12)")
        f.refuse_live = False
        if not first.ok:
            assert not f[contender]().ok and not f.marks
            if owner == "deck":
                assert f.site["ai-overseer/fire-deck"].deck and not yard_reservation(f)
            else:
                assert yard_reservation(f) and not f.site["ai-overseer/fire-deck"]
        if owner == "deck":
            complete_deck(f)
            yard = f.yard()
            if yard.ok:
                f.finish_jobs()
                assert f.report("ai-fire-deck").stage == "blocked"
                faults.append("after a completed deck, the yard built walls on its roof")
        else:
            if first.ok:
                assert f.deck().stage == "foot"
                f.finish_jobs()
            assert f.yard().stage == "walls"
            f.finish_jobs()
            blocked = f.deck(True)
            assert not blocked.ok
    assert not faults, faults


@test("G1 a cap and deck can share an untouched natural support in both orders")
def deck_and_roof():
    for first in ("deck", "roof"):
        f = fort()
        f.deck_site()
        f.roof_site(31, 14, 12, 31, 13)
        if first == "roof":
            assert f.roof().ok
            f.finish_jobs()
        complete_deck(f)
        f.reload()
        if first == "deck":
            assert f.roof().ok
            f.finish_jobs()
        cap = roof_reservation(f).roofs["31,16,11"][1]
        assert (cap.support.x, cap.support.y) == (31, 13)
        assert f.inspect(31, 13, 11).shape == "WALL" and f.inspect(31, 13, 11).material == "STONE"
        assert f.roof().stage == "roofed" and f.deck().stage == "ready"
        assert f.egress(1) and f.egress(2)


@test("G1 the roof and yard preserve an existing approach or supported cap in both orders")
def yard_and_roof():
    f = fort()
    f.yard_site(16, 12)
    f.roof_site(25, 16, 12, 26, 16)
    assert f.roof().ok
    f.finish_jobs()
    f.reload()
    same_refusal(f.yard, f)
    assert f.roof().stage == "roofed" and f.egress(2)

    f = fort()
    f.yard_site(16, 12)
    f.refuse_live = True
    assert not f.yard().ok and yard_reservation(f).yards[1].approach.x == 25
    f.reload()
    # A newly exposed recess reaches the saved yard approach tile.
    f.roof_site(25, 16, 12, 26, 16)
    same_refusal(f.roof, f)
    assert not roof_reservation(f) and not f.marks and f.egress(2)


def section(v):
    from lupa.lua53 import lua_type

    return {k: section(child) for k, child in v.items()} if lua_type(v) == "table" else v


@test("G1 missing ground inputs and an unreachable barracks refuse without creating any claims")
def missing_inputs():
    f = fort()
    f.deck_site()
    f.barracks = None
    for action in (f.deck, f.yard, f.roof, f.wagon):
        same_refusal(action, f)
    assert not list(f.site.keys()) and not f.marks and f.egress(1)


@test("G1 eight seasons at 16/24 surface keep one yard site and its yearly allowance")
def yard_seasons():
    from planner import Memory, PLANNER_CONFIG
    from planner_core import TICKS_PER_YEAR
    from planner_walled_yards import offer

    f = fort()
    f.yard_site(16, 12)
    state = {"civ_alert": False, "others_on_map": {"threats": []}, "entrances": {"entrances": []}}
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory(), rules={}, citizens=48)
    stages, marks_on_low = [], []
    for season in range(8):
        year = 250 + season // 4
        ctx.now = 250 * TICKS_PER_YEAR + season * (TICKS_PER_YEAR // 4)
        f.set_year(year)
        ctx.traits = {"surface": 16 if season % 2 == 0 else 24, "husbandry": 40}
        state["walled_yards"] = section(f.report("ai-walled-yards"))
        picked = []
        offer(state, ctx, picked, [])
        if picked:
            assert len(picked) == 1 and picked[0].action["kind"] == "pen"
            result = f.yard()
            assert result.ok, result.error
            stages.append((season, result.stage))
            f.finish_jobs()
        elif season % 2 == 0:
            marks_on_low.append(f.marks)
        if season == 3:
            ctx.memory = Memory.from_dict(ctx.memory.to_dict())
            f.reload()
    assert stages == [(1, "walls"), (3, "gate"), (5, "use")]
    assert marks_on_low[0] == 0 and marks_on_low[-1] == f.marks
    saved = yard_reservation(f)
    assert saved.year == 250 and len(saved.yards) == len(f.zones) == 1


@test("G1 eight seasons at 32/48 keep the same deck and cap when their sliders swing past 40")
def deck_and_cap_seasons():
    from planner import Memory, PLANNER_CONFIG
    from planner_core import TICKS_PER_YEAR
    from planner_fire_deck import offer as deck
    from planner_flush_roof import offer as roof

    for feature, entry, name, offer, trait in (
        ("fire_deck", (1, 32, 12, 10), "ai-fire-deck", deck, "militarism"),
        ("flush_roof", (2, 10, 12, 9), "ai-flush-roof", roof, "caution"),
    ):
        f = fort()
        if feature == "fire_deck":
            f.deck_site()
            act = f.deck
        else:
            f.roof_site(10, 10, 10, 11, 10)
            act = f.roof
        e = dict(zip(("id", "x", "y", "z"), entry), kind="surface", sealed=True)
        state = {"civ_alert": False, "others_on_map": {"threats": []}, "entrances": {"entrances": [e]}}
        ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory(), rules={}, citizens=48)
        stages = []
        for season in range(8):
            ctx.now = 250 * TICKS_PER_YEAR + season * (TICKS_PER_YEAR // 4)
            ctx.traits = {trait: 32 if season % 2 == 0 else 48, "fortification": 40}
            state[feature] = section(f.report(name))
            picked = []
            offer(state, ctx, picked, [])
            if picked:
                result = act()
                assert len(picked) == 1 and picked[0].action["entrance_id"] == e["id"] and result.ok, result.error
                stages.append((season, result.stage))
                f.finish_jobs()
            assert f.egress(e["id"])
            if season == 3:
                ctx.memory = Memory.from_dict(ctx.memory.to_dict())
                f.reload()
        if feature == "fire_deck":
            assert stages == [(1, "foot"), (3, "stair"), (5, "post"), (7, "smooth")]
            assert f.site["ai-overseer/fire-deck"].deck.foot.x == 30
        else:
            assert stages == [(1, "roof")] and act().stage == "roofed"


@test("G1 old or missing surface reports do not offer work, and off offers none")
def old_reports_and_off():
    from digest import normalize
    from planner import Memory, PLANNER_CONFIG
    from planner_fire_deck import offer as deck
    from planner_flush_roof import offer as roof
    from planner_walled_yards import offer as yard

    state = {"civ_alert": False, "others_on_map": {"threats": []},
             "entrances": {"entrances": [{"id": 1, "kind": "surface", "sealed": True, "x": 30, "y": 12, "z": 10}]}}
    normalize(state)
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory(), rules={}, citizens=48, now=100,
                          traits={"surface": 24, "husbandry": 40, "militarism": 40, "fortification": 40, "caution": 40})
    picked = []
    for offer in (deck, yard, roof):
        offer(state, ctx, picked, [])
    old_actions = [p.action for p in picked]
    state.update(fire_deck={"enabled": True}, walled_yards={"court": True}, flush_roof={"supported": True, "done": {}})
    ctx.cfg.update(fire_deck_on=False, walled_yards_on=False, flush_roof_on=False)
    picked = []
    for offer in (deck, yard, roof):
        offer(state, ctx, picked, [])
    assert not picked
    assert not old_actions, ("the normalized old report took an action slot", old_actions)


if __name__ == "__main__":
    finish()
