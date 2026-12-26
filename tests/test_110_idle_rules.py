"""(0.110 3.10) Rules that undo each other wait out a gap; a rule silent while its occasion is there is named; the two
suspicions left open (a fire at distance 0, a cave-in at coordinate 0) settled.

    python tests/test_110_idle_rules.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
import planner_flips as FL  # noqa: E402
import planner_waits as WA  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402

features.load()
DAY, NOW = 1200, 100 * 403200


def ctx(memory=None, now=NOW, **cfg):
    return SimpleNamespace(cfg=dict(CFG, **cfg), memory=memory or Memory(), now=now)


def book():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute("local src = ... local env = setmetatable({}, {__index = _G}) env.reqscript = function() return {now_tick = function() return env.now end} end "
                      "assert(load(src, 'book', 't', env))() return env", (ROOT / "lua" / "ai-action-book.lua").read_text(encoding="utf-8"))

    def go(day, ok=True, **a):
        env.now = NOW + day * DAY
        a = {k: lua.table_from(v) if isinstance(v, list) else v for k, v in a.items()}
        env.once(lua.table_from(dict(a, _n=f"r-{day}-{a}")), lambda x: lua.table_from({"ok": ok}), "2")
        return {r.key: (r.n, r.on) for r in env.report().flips.values()}
    return go


@test("Lua: set to and fro within 28 days is a return; asked again, refused, or a season later is none; a year on they are forgotten")
def _():
    go = book()
    for d in (0, 10, 20, 30):
        out = go(d, type="tool", name="autochop", enabled=d % 20 == 0)
    assert out == {"tool:autochop": (3, False)}, out
    assert go(31, type="tool", name="autochop", enabled=False)["tool:autochop"][0] == 3
    assert go(32, ok=False, type="tool", name="autochop", enabled=True)["tool:autochop"] == (3, False)
    assert go(100, type="tool", name="autochop", enabled=True)["tool:autochop"][0] == 3       # 70 days on: a new decision
    assert go(100 + 336, type="tool", name="autochop", enabled=True) == {}


@test("Lua: gates armed and opened, a squad sent out and called back, are one object each")
def _():
    go = book()
    for d, a in enumerate(({"type": "arm_gates"}, {"type": "open_gates"}, {"type": "arm_gates"}, {"type": "squad_orders", "squad_id": 7, "kill": [1]},
                           {"type": "hunt_recall", "squad_ids": [7, 8]}, {"type": "squad_orders", "squad_id": 7, "kill": [1]}, {"type": "civ_alert", "on": True})):
        out = go(d, **a)
    assert out == {"gates": (2, True), "squad out:7": (2, True)}, out


def row(key="tool:autochop", n=5, on=False, days=3):
    return {"action_book": {"flips": [{"key": key, "type": key.split(":")[0], "n": n, "on": on, "at": NOW - days * DAY}]}}


def hold(s, *props, **cfg):
    props, notes = list(props), []
    FL.hold_rule(s, ctx(**cfg), props, notes)
    return [p.action["type"] for p in props], notes


@test("one set to and fro 5 times in a year waits 28 days for the next change; the same state again, a calm object, the gap over, the switch off: free")
def _():
    p = Proposal("autochop", {"type": "tool", "name": "autochop", "enabled": True}, "", 5)
    left, notes = hold(row(), p)
    assert left == [] and "25 more" in notes[0], (left, notes)
    assert hold(row(on=True), p)[0] and hold(row(n=3), p)[0] and hold(row(days=28), p)[0] and hold(row(key="tool:seedwatch"), p)[0]
    assert hold(row(), p, idle_flips_on=False)[0] and hold({}, p)[0]


@test("nothing that keeps the fort alive waits: the alarm, a defence rule, an emergency, priority 0 and 1")
def _():
    for rule, a, prio in (("threat_alert", {"type": "civ_alert", "on": True}, 5), ("weres_watch", {"type": "weres_watch", "on": True}, 5),
                          ("patient_water", {"type": "tool", "name": "autochop", "enabled": True}, 5),
                          ("autochop", {"type": "tool", "name": "autochop", "enabled": True}, 1)):
        key = FL.object_of(a)[0]
        assert hold(row(key=key), Proposal(rule, a, "", prio))[0], rule


@test("the brain and the bridge name an object alike")
def _():
    import re
    src = (ROOT / "lua" / "ai-action-book.lua").read_text(encoding="utf-8")
    assert tuple(re.findall(r"'(\w+)'", re.search(r"^OBJECT = \{(.*?)\}", src, re.M).group(1))) == FL.OBJECT


FIRE = {"threats": {"fire": {"fires": 1, "spots": [{"x": 1, "y": 2, "z": 3, "near": 0}]}}}


@test("(open since the review) a fire at distance 0 is guarded")
def _():
    import planner_threats as TH
    props = []
    TH._fire(FIRE, CFG, FIRE["threats"], props, [])
    assert [p.rule for p in props] == ["fire_guard"] and props[0].priority == 0


@test("(open since the review) a dwarf cut off by a cave-in at x 0, y 0 or z 0 is dug out")
def _():
    import planner_hazards as HZ
    for at in ({"x": 0, "y": 5, "z": 7}, {"x": 5, "y": 0, "z": 7}, {"x": 5, "y": 6, "z": 0}):
        s = {"env_hazards": {"cave_ins": {"list": [{"ago": 3 * DAY, "x": 0, "y": 0, "z": 0, "trapped": [{"name": "Urist", **at}]}]}}}
        props = []
        HZ._cave_ins(s, CFG, s["env_hazards"], Memory(), props, [])
        assert WA.OCCASION["cave_in_dig_out"](s, CFG)
        assert [p.action for p in props] == [{"type": "dig_way_in", "cave_in": True, **at}], (at, props)


@test("a rule silent while what it waits for is there: named after 3 days; asked meanwhile, gone, or the switch off: not")
def _():
    m, said = Memory(), []

    def look(day, s=FIRE, props=(), **cfg):
        notes = []
        WA.watch_rule(copy.deepcopy(s), ctx(m, NOW + day * DAY, **cfg), list(props), notes)
        return notes
    assert not look(0) and not look(2)
    said = look(3)
    assert len(said) == 1 and "rule fire_guard is silent" in said[0], said
    assert not look(4, props=[Proposal("fire_guard", {"type": "fire_guard"}, "", 0)]) and not look(5)
    assert look(8) and not look(9, {}) and not look(10)
    assert not look(20, idle_waits_on=False)


@test("the occasions read what their rules read: each one there makes the rule ask")
def _():
    import planner_threats as TH
    undead = {"undead": {"reanimating": True, "undead": 0, "surface_corpses": 9}}
    s = {"threats": undead, "others_on_map": {}, "settings": {}}
    props = []
    TH._undead(s, CFG, undead, props, [])
    assert WA.OCCASION["reanimation"](s, CFG) and [p.rule for p in props] == ["reanimation"]
    caught = {"prisoners": {"caged": 2, "cage_rooms": 0}}
    props = []
    TH._prisoners({"threats": caught}, CFG, caught, {"prisoners": "keep"}, props, [])
    assert WA.OCCASION["prisoners"]({"threats": caught}, CFG) and "prisoners" in [p.rule for p in props]
    from planner_society import _dead_notes
    s = {"dead": {"unburied": 3, "free_tombs_no_citizens": 2}}
    props = []
    try:
        _dead_notes(s, [], props)
    except KeyError:              # (what it reads after the burial's step)
        pass
    assert WA.OCCASION["burial"](s, CFG) and "burial" in [p.rule for p in props]


@test("the measures: refusals under 200 writes unread; the worst object; a report without the section: unread")
def _():
    from effects import idle_3_10 as A, idle_4_8 as B
    assert A.worst({}) is None and A.worst(row(n=5)) == 5 and A.chattering(row(n=5)) == 1 and A.chattering(row(n=4)) == 0
    assert A.worst({"action_book": {"flips": {}}}) == 0
    assert B.refused_share({"action_book": {"asked": 100, "refused": 9}}) is None
    assert B.refused_share({"action_book": {"asked": 1000, "refused": 12}}) == 1.2
    import effects
    assert not [k for k in effects.BROKEN if "idle" in k], effects.BROKEN


@test("woken: a level that lost its dig marks is marked again (redig)")
def _():
    from planner_building_rooms import _redig_rule
    props = []
    _redig_rule([{"id": 4, "kind": "wells", "phase": "dig", "dig": {"redig_due": 3}}, {"id": 5, "phase": "dig", "dig": {}}], props)
    assert [(p.rule, p.action) for p in props] == [("redig", {"type": "redig_projects"})]


@test("woken: the cleanup of dead and of stranded units is tried dry first (cleanup_dead_dry, cleanup_units_dry)")
def _():
    from planner_cleanup import _world_cleanup_rule
    s = {"date": {"year": 100, "tick": 0}, "settings": {}, "cleanup": {"units": {"dead_removable": 9999, "unreachable_old": 9999}, "items": {}, "spatter": {}}}
    props = []
    _world_cleanup_rule(s, dict(CFG), props, [], Memory(), {"world_cleanup": "full"})
    got = {p.rule: p.action for p in props}
    assert {"cleanup_dead_dry", "cleanup_units_dry"} <= set(got) and all(a["dry_run"] is True for a in got.values()), got


@test("woken: a second way in that no gate fits is shut for good, the fort keeping its other way out (second_way_shut)")
def _():
    from features.f_gates import second_way_rule
    m = Memory()
    m.ext["gates"] = {"second_way": {"7": {"since": NOW - 400 * DAY}}}
    s = {"map": {}, "settings": {}, "entrances": {"scanned": True, "gates_watch": {"second_way_on": True}, "entrances": [
        {"id": 1, "kind": "surface", "x": 5, "y": 5, "z": 9}, {"id": 2, "kind": "surface", "second_way": 7, "x": 9, "y": 9, "z": 9}]}}
    props = []
    second_way_rule(s, ctx(m), props, [])
    assert [(p.rule, p.action["style"], p.action["entrance_id"]) for p in props] == [("second_way_shut", "sealed", 2)], props
    s["entrances"]["entrances"].pop(0)          # the only way out: never shut for good
    m.ext["gates"]["second_way"]["7"].pop("asked", None)
    props = []
    second_way_rule(s, ctx(m), props, [])
    assert "second_way_shut" not in [p.rule for p in props], props


@test("every rule that never acted says what it waits for, in one table; the test named is there; the list of the untested only shrinks")
def _():
    kinds = {"occasion", "settled", "gated", "character", "map", "off", "shadowed", "held", "dead"}
    # 207 on 24 Dec; those made since come on the list too (tools/idle_rules.py, 0.118)
    assert len(WA.WAITS) + len(WA.ACTED) + len(WA.GONE) >= 207 and not (WA.GONE | set(WA.ACTED)) & set(WA.WAITS) and not [r for r, w in WA.WAITS.items() if len(w) != 3 or w[0] not in kinds or not w[1]]
    lost = [(r, w[2]) for r, w in [*WA.WAITS.items(), *((r, (None, a[0], a[1])) for r, a in WA.ACTED.items())] if w[2] and not (ROOT / "tests" / f"test_{w[2]}.py").is_file()]
    assert not lost, lost
    assert {r for r, w in WA.WAITS.items() if not w[2]} == WA.UNTESTED == set()
    from hold_classes import RULE_CLASS
    assert not [r for r in WA.UNTESTED if RULE_CLASS.get(r) in ("survival", "defence")]
    assert set(WA.OCCASION) <= set(WA.WAITS) | set(WA.ACTED)


if __name__ == "__main__":
    finish()
