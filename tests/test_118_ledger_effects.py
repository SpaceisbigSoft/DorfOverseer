"""(0.118, 3.9) The effect ledger's largest gaps: what each new check says of a report where it came, where it did not, and
where nobody could tell. The answers are those of the seventh and eighth game (26 Dec)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

import effects  # noqa: E402
import ledger_share as LS  # noqa: E402

BY = effects.by_action(effects.load())


def said(action, result, before, now, rule=None):
    """What the checks followed for this action say together, as the ledger settles them: one that told goes before one that can't."""
    fit = effects.chosen(BY.get(action["type"], []), action, result, rule)
    told = [e["check"](before, now, action, result) for _, e, spare in fit if not spare]
    told = [v for v in told if v is not None] or [v for _, e, spare in fit if spare for v in [e["check"](before, now, action, result)] if v is not None]
    return None if not told else told[0]


HAVE = {"court": {"pieces": {"have": [{"unit_id": 16787, "stands": 0, "racks": 0}]}}}
HAS = {"court": {"pieces": {"have": [{"unit_id": 16787, "stands": 1, "racks": 0}]}}}
LANE = {"id": 2, "walls": {"built": 10, "planned": 10}, "traps": {"built": 3, "planned": 8}}
WAITS = {"labor": {"jobs": {}, "waiting": [{"labor": "STONE_CARVER", "holders": 24, "jobs": 9}]}}
ZONES = {"env_hazards": {"frost": {"zones": [{"x": 65, "y": 123, "z": 170, "water": "water"}]}}}
ROOM = {"noble_rooms": {"nobles": [{"unit_id": 16783, "needs": ["bedroom", "office"]}]}}
WELLS = {"buildings": {"other": {"Bed": 7}}}
# (action, answer, the report before, one where it came, one where it did not)
CASES = [
    ({"type": "court_furnish", "unit_id": 16787, "what": "Armorstand"}, {"ok": True, "value": 50, "zone_id": 151}, HAVE, HAS, HAVE),
    ({"type": "give_room", "unit_id": 16783, "kind": "bedroom"}, {"ok": True, "zone": 43}, ROOM,
     {"noble_rooms": {"nobles": [{"unit_id": 16783, "needs": ["office"]}]}}, ROOM),
    ({"type": "siege_lane", "entrance_id": 2, "step": "walls"}, {"ok": True}, {}, {"siege_lane": {"lanes": [LANE]}}, {"siege_lane": {"lanes": []}}),
    ({"type": "siege_lane", "entrance_id": 2, "step": "traps"}, {"ok": True}, {}, {"siege_lane": {"lanes": [{**LANE, "traps": {"built": 8, "planned": 8}}]}},
     {"siege_lane": {"lanes": [LANE]}}),
    ({"type": "inner_depot", "mend": True}, {"ok": True, "step": "door"}, {"inner_depot": {"step": "door"}}, {"inner_depot": {"step": "open"}},
     {"inner_depot": {"step": "door"}}),
    ({"type": "works_mode", "on": True, "first": []}, {"ok": True}, {}, {"works_finish": {"mode": True}}, {"works_finish": {"mode": False}}),
    ({"type": "bodies_mode", "on": True}, {"ok": True}, {}, {"bodies": {"on": True}}, {"bodies": {"on": False}}),
    ({"type": "reuse_mode", "on": False}, {"ok": True}, {}, {"reuse": {"mode": False}}, {"reuse": {"mode": True}}),
    ({"type": "speed_tuning", "on": True}, {"ok": True}, {}, {"speed": {"on": True}}, {"speed": {"on": False}}),
    ({"type": "wood_opts", "on": True}, {"ok": True}, {}, {"wood": {"on": True}}, {"wood": {"on": False}}),
    ({"type": "seal_keep", "on": True}, {"ok": True, "doors": []}, {}, {"seal_walls": {"on": True}}, {"seal_walls": {"on": False}}),
    ({"type": "alarm_watch", "ids": []}, {"ok": True, "watching": 0}, {}, {"alarm_foes": {"n": 0}}, {"alarm_foes": {"n": 2}}),
    ({"type": "assign_labor", "job": "STONE_CARVER", "count": 1}, {"ok": True, "assigned": ["x"]}, WAITS, {"labor": {"jobs": {}, "waiting": []}}, WAITS),
    ({"type": "assign_labor", "job": "STONE_CARVER", "count": 1}, {"ok": True, "assigned": ["x"]}, WAITS,
     {"labor": {"jobs": {}, "waiting": [{"labor": "STONE_CARVER", "holders": 25, "jobs": 9}]}}, WAITS),
    ({"type": "water_zone"}, {"ok": True, "x": 65, "y": 123}, {}, ZONES, {"env_hazards": {"frost": {"zones": []}}}),
    ({"type": "retire_water_zones", "outside_only": True}, {"ok": True, "removed": [{"x": 65, "y": 123, "z": 170}]}, ZONES,
     {"env_hazards": {"frost": {"zones": []}}}, ZONES),
    ({"type": "fruit_zone", "min_trees": 3}, {"ok": True}, {"provisions": {"fruit": {"ai_zones": 0}}}, {"provisions": {"fruit": {"ai_zones": 1}}},
     {"provisions": {"fruit": {"ai_zones": 0}}}),
    ({"type": "fruit_zone", "pause": True}, {"ok": True}, {}, {"provisions": {"fruit": {"ai_zones": 1, "paused": 1}}}, {"provisions": {"fruit": {"ai_zones": 1, "paused": 0}}}),
    ({"type": "location_access", "ids": [8], "visitors": False, "non_citizens": False}, {"ok": True, "changed": [8]}, {},
     {"locations": {"list": [{"id": 8, "flags": []}]}}, {"locations": {"list": [{"id": 8, "flags": ["VISITORS_ALLOWED"]}]}}),
    ({"type": "relieve_haulers", "count": 1}, {"ok": True, "relieved": ["x"]}, {"hauling": {"haulers": {"relieved": 0}}},
     {"hauling": {"haulers": {"relieved": 1}}}, {"hauling": {"haulers": {"relieved": 0}}}),
    ({"type": "quick_location", "kind": "tavern"}, {"ok": True}, {"locations": {"count": []}}, {"locations": {"count": {"INN_TAVERN": 1}}}, {"locations": {"count": {"TEMPLE": 1}}}),
    ({"type": "shop_in_hall", "shops": ["Clothiers"]}, {"ok": True, "placed": [{"kind": "Clothiers"}]}, {"buildings": {"workshops": {"Still": 1}}},
     {"buildings": {"workshops": {"Still": 1, "Clothiers": 1}}}, {"buildings": {"workshops": {"Still": 2}}}),
    ({"type": "free_days", "release": True}, {"ok": True, "released": 7}, {}, {"freetime": {"out": []}}, {"freetime": {"out": [{"id": 1}]}}),
    ({"type": "mind_quiet", "unit_id": 5, "max": 4}, {"ok": True}, {}, {"minds": {"list": [{"id": 5}]}}, {"minds": {"list": []}}),
    ({"type": "wounded_first"}, {"ok": True, "first": 1, "bleeding": 0}, {"wounded": {"waiting": 1, "died": 0, "waits": []}},
     {"wounded": {"waiting": 1, "died": 0, "waits": [{"id": 4, "at": 9}]}}, {"wounded": {"waiting": 1, "died": 0, "waits": []}}),
    ({"type": "wounded_first"}, {"ok": True, "first": 1, "bleeding": 0}, {"wounded": {"waiting": 1, "died": 0}}, {"wounded": {"waiting": 0, "died": 0}},
     {"wounded": {"waiting": 0, "died": 1}}),
    ({"type": "built_first", "ids": [4]}, {"ok": True, "moved": [4]}, {}, {"built_watch": {"n": 1, "list": [{"id": 9}]}}, {"built_watch": {"n": 1, "list": [{"id": 4}]}}),
    ({"type": "farms_brew_now"}, {"ok": True, "first": 1}, {"stocks": {"drink": 90}}, {"stocks": {"drink": 95}}, {"stocks": {"drink": 60}}),
    ({"type": "well_safety"}, {"ok": True, "watch_started": True}, {}, {"well_safety": {"watching": True}}, {"well_safety": {"watching": False}}),
    # the first of its kind: the bridge leaves a count of none out
    ({"type": "place_well", "filled": True}, {"ok": True}, WELLS, {"buildings": {"other": {"Bed": 7, "Well": 1}}}, WELLS),
    ({"type": "place_gate_lever", "entrance_id": 1}, {"ok": True}, {"buildings": {"trap_kinds": []}}, {"buildings": {"trap_kinds": {"Lever": 1}}}, {"buildings": {"trap_kinds": []}}),
    ({"type": "place_traps", "kind": "stonefall"}, {"ok": True}, WELLS, {"buildings": {"other": {"Trap": 2}}}, WELLS),
]


class Checks(unittest.TestCase):
    def test_nothing_is_broken(self):
        self.assertEqual(effects.BROKEN, {})

    def test_came_did_not_and_nobody_can_tell(self):
        for a, r, before, yes, no in CASES:
            with self.subTest(a["type"], answer=r):
                self.assertIs(said(a, r, before, yes), True)
                self.assertIs(said(a, r, before, no), False)
                self.assertIsNone(said(a, r, {}, {}))

    def test_a_package_still_has_the_first_word(self):
        a, r = {"type": "assign_labor", "job": "mining", "count": 1}, {"ok": True, "assigned": ["x"]}
        b, n = ({"labor": {"jobs": {"mining": {"doing": k}}, "waiting": [{"labor": "mining", "holders": 3, "jobs": 5}]}} for k in (2, 2))
        self.assertIs(said(a, r, b, n), False)                      # report_base counts the miners: the waiting jobs have no say
        self.assertIsNone(said({"type": "give_room", "unit_id": 4, "kind": "office"}, {"ok": True}, ROOM, ROOM))      # he never waited for one

    def test_a_cut_list_says_nothing_of_who_is_gone(self):
        self.assertIsNone(said({"type": "built_first", "ids": [4]}, {"ok": True, "moved": [4]}, {}, {"built_watch": {"n": 50, "list": [{"id": 9}]}}))


class Share(unittest.TestCase):
    def run_fort(self, acts, ends):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t)
            day = lambda d: {"year": 250, "tick": d * 1200}  # noqa: E731
            (f / "journal.jsonl").write_text("".join(json.dumps({"kind": "decision", "date": day(d), "rule": "x", "action": a, "result": r}) + "\n" for d, a, r in acts)
                                             + '{"torn', encoding="utf-8")
            (f / "effects.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ends), encoding="utf-8")
            return LS.share(f)

    def test_each_kind(self):
        from effect_ledger import _target
        wood, well = {"type": "wood_focus", "on": True}, {"type": "place_well"}
        at = 250 * 336
        end = {"kind": "effect", "what": "x"}
        c = self.run_fort(
            [(1, wood, {"ok": True}), (2, well, {"ok": True}), (3, {"type": "join_levels"}, {"ok": True, "widened": {"tiles": 3}}),
             (4, {"type": "join_levels"}, {"ok": True, "widened": None}), (5, {"type": "speed_tuning", "on": True}, {"ok": True}),
             (299, wood, {"ok": True}), (6, wood, {"ok": False}), (7, wood, {"ok": True, "waiting": True}), (8, {"type": "scan_entrances"}, {"ok": True})],
            [{**end, "action": "wood_focus", "target": _target(wood), "at": at + 1, "day": at + 3, "verdict": "never"},
             {**end, "action": "place_well", "target": _target(well), "at": at + 2, "day": at + 90, "verdict": "unknown"}, {"kind": "day", "day": at + 300}])
        self.assertEqual({k: dict(v) for k, v in c.items()},
                         {"judged": {"wood_focus": 1}, "unknown": {"place_well": 1}, "no check": {"join_levels": 1}, "no word": {"speed_tuning": 1}, "open": {"wood_focus": 1}})
        self.assertEqual(LS.percent(c), 25.0)

    def test_an_empty_fort_has_no_share(self):
        self.assertIsNone(LS.percent(self.run_fort([], [])))


if __name__ == "__main__":
    from harness import finish, run
    for case in unittest.defaultTestLoader.loadTestsFromModule(sys.modules["__main__"]):
        for t in case:
            run(t._testMethodName, t.debug)          # each as a test of the harness: tests/run_all.py reads its totals line
    finish()
