"""F66 counter-kits through the normal planner and fight journal."""

from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))

from harness import finish, need_lua, test
import features

if "counter_kit" not in features.NAMES:
    features.reset((*features.NAMES, "counter_kit"))

from design_rules import PRESET_SLIDERS
from planner import Memory, PLANNER_CONFIG, plan
from planner_core import TICKS_PER_DAY, abs_tick
from planner_fight_record import note_deaths
from test_110_army_kinds import fort


DAY = TICKS_PER_DAY
HAMMER = "ITEM_WEAPON_HAMMER_WAR"
SPEAR = "ITEM_WEAPON_SPEAR"
MAIL = "ITEM_ARMOR_MAIL_SHIRT"
PLATE = "ITEM_ARMOR_BREASTPLATE"
features.load()
CFG = dict(PLANNER_CONFIG, counter_kit_on=True, counter_kit_fit_on=False, gear_kinds_on=False)


def bench():
    s = fort()
    s["date"] = {"year": 257, "tick": 20 * DAY}
    s["civ_alert"] = False
    s["sliders"] = dict(PRESET_SLIDERS["War-hold"])
    s["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    s["stocks"].update(drink=3000, prepared_meals=3000)
    s.setdefault("supplies", {})["fuel"] = 100
    s["buildings"].setdefault("workshops", {})["MetalsmithsForge"] = 1
    s["order_desk"] = {"workshops": [{"type": "MetalsmithsForge", "built": True, "jobs": 0}]}
    s["labor"] = {"waiting": [{"labor": key, "holders": 1} for key in ("FORGE_ARMOR", "FORGE_WEAPON")]}
    s["orders"] = []
    s["counter_kit"] = {"ok": True, "free": {HAMMER: 1, SPEAR: 3, MAIL: 3, PLATE: 3},
                        "smiths": {"FORGE_WEAPON": 1, "FORGE_ARMOR": 1}}
    g = s["military"]["gear"]
    g.update(weapon_gaps=0, bolts=1000)
    g["spare"].update(weapons=10, body=10, helms=10, shields=10, boots=10, gloves=10, pants=10)
    g["spare_weapons"]["ITEM_WEAPON_AXE_BATTLE"] = 10
    q, control = s["military"]["squads"][:2]
    q.update(members=3, orders=0, ai_orders=0, routine="Off duty", ai_uniform="Melee, metal armor")
    q["power"].update(armed=3, in_hand=0)
    control.update(orders=0, ai_orders=0, routine="Ready")
    control["power"]["in_hand"] = control["members"]
    for row in s["army"]["squads"]:
        if row["id"] == q["id"]:
            row.update(here=3, vets=0, arms={})
    m = Memory()
    m.ext["gear"] = {"off_at": {str(q["id"]): abs_tick(s) - DAY}}
    return s, m


def encounter(base, m, eid, kind, tick, cfg=CFG, killed=True, lost=False):
    def report(at, targets):
        s = deepcopy(base)
        s["date"]["tick"] = at
        s["others_on_map"]["threats"] = targets
        features.note_cycle(s, m, cfg, abs_tick(s))
        return s

    enemy = {"id": eid, "kinds": [kind], "size": 5000, "race": "TEST",
             "great_danger": kind == "ForgottenBeast", "can_reach_dwarves": True}
    s = report(tick, [enemy])
    sid = s["military"]["squads"][1]["id"]
    features.record({"type": "squad_orders", "squad_id": sid, "kill": [eid]}, {"ok": True}, m, abs_tick(s), cfg)
    if killed:
        note_deaths(m, [{"kind": "death", "unit_id": eid, "killer_kind": "citizen", "hostile": True}])
    if lost:
        note_deaths(m, [{"kind": "death", "unit_id": 9000 + eid, "killer_id": eid, "hostile": False}])
    s = report(tick + DAY, [])
    return features.journal(s, m, cfg)


def kit_orders(s, m, cfg=CFG):
    return [p.action for p in plan(deepcopy(s), m, cfg)[0] if p.rule == "counter_kit_stock"]


def learned(s, m, kind="Undead"):
    encounter(s, m, 80, kind, DAY)
    encounter(s, m, 81, kind, 3 * DAY)


@test("two confirmed undead fights forge only the missing hammers from surplus stock")
def _():
    s, m = bench()
    encounter(s, m, 80, "Undead", DAY)
    assert kit_orders(s, m) == []
    encounter(s, m, 81, "Undead", 3 * DAY)
    assert kit_orders(s, m) == [{"type": "work_order", "recipe": "metal_war_hammer", "amount": 2, "material": "INORGANIC:STEEL"}]
    s["counter_kit"]["free"][HAMMER] = 3
    assert kit_orders(s, m) == []


@test("known beasts yield a bronze spear deficit, and the normal forge queue keeps its priority")
def _():
    s, m = bench()
    learned(s, m, "ForgottenBeast")
    s["counter_kit"]["free"][SPEAR] = 1
    s["military"]["gear"]["bars"] = {"BRONZE": 60}
    s["orders"] = [{"id": 1, "recipe": "metal_spear", "amount_left": 1, "material": "INORGANIC:BRONZE",
                    "by_ai": True, "validated": True, "active": True}]
    assert kit_orders(s, m) == [{"type": "work_order", "recipe": "metal_spear", "amount": 1, "material": "INORGANIC:BRONZE"}]
    for patch in ({"civ_alert": True}, {"counter_kit": {}}, {"order_desk": {"workshops": []}}, {"supplies": {"fuel": 0}}):
        assert kit_orders({**s, **patch}, m) == [], patch
    s["military"]["gear"]["kit"]["helms"]["given"] -= 1
    assert kit_orders(s, m) == []


@test("duplicate, vanished and ordinary enemies teach no counter-kit; a tie does not pick a threat")
def _():
    s, m = bench()
    encounter(s, m, 80, "Undead", DAY)
    encounter(s, m, 80, "Undead", 3 * DAY)
    encounter(s, m, 81, "Undead", 5 * DAY, killed=False)
    encounter(s, m, 82, "Invader", 7 * DAY)
    assert len(m.ext["counter_kit"]["fights"]) == 1 and kit_orders(s, m) == []
    encounter(s, m, 83, "Undead", 9 * DAY)
    encounter(s, m, 84, "ForgottenBeast", 11 * DAY)
    encounter(s, m, 85, "ForgottenBeast", 13 * DAY)
    assert kit_orders(s, m)[0]["recipe"] == "metal_war_hammer"     # the signed decision holds
    m.ext["counter_kit"].pop("choice")
    assert kit_orders(s, m) == []


@test("switch off retains legacy proposals; a reload preserves one stock plan and its live order")
def _():
    s, m = bench()
    learned(s, m)
    go = kit_orders(s, m)
    assert go
    off = dict(CFG, counter_kit_on=False)
    before = [(p.rule, p.priority, p.action) for p in plan(deepcopy(s), Memory.from_dict(m.to_dict()), off)[0]]
    old = m.to_dict()
    old["ext"].pop("counter_kit", None)
    ss = deepcopy(s)
    ss.pop("counter_kit")
    after = [(p.rule, p.priority, p.action) for p in plan(ss, Memory.from_dict(old), off)[0]]
    assert before == after
    s["orders"] = [{**go[0], "id": 2137, "by_ai": True, "amount_left": go[0]["amount"], "validated": True, "active": True}]
    m = Memory.from_dict(json.loads(json.dumps(m.to_dict())))
    assert not kit_orders(s, m)


@test("a native pending issue survives a lost reply and reload, and an alarm elects cancellation before readiness")
def _():
    s, m = bench()
    learned(s, m)
    cfg = dict(CFG, counter_kit_fit_on=True)
    sid = s["military"]["squads"][0]["id"]
    p = {"squad": sid, "owns": True, "worn": False, "at": abs_tick(s) - 20,
         "rows": [{"unit": n} for n in range(3)]}
    s["counter_kit"]["pending"] = p
    m = Memory.from_dict(json.loads(json.dumps(m.to_dict())))

    def modes(state, settings=cfg):
        return [a.action["mode"] for a in plan(deepcopy(state), m, settings)[0] if a.rule == "counter_kit_fit"]

    assert modes(s) == []
    assert modes({**s, "civ_alert": True}) == ["cancel"]
    assert modes(s, dict(cfg, counter_kit_fit_on=False)) == ["cancel"]
    p["worn"] = True
    assert modes(s) == ["finish"]
    p["rows"].pop()
    assert modes(s) == ["cancel"]


@test("issue uses a true AI rest, credits the squad's already assigned pieces, and backs off a refusal")
def _():
    s, m = bench()
    learned(s, m)
    cfg = dict(CFG, counter_kit_fit_on=True)
    s["settings"]["fill_squads"] = False
    q = s["military"]["squads"][0]
    sid = q["id"]
    m.rested_at[str(sid)] = abs_tick(s) - DAY
    q["ai_uniform"] += " |weapon:ITEM_WEAPON_AXE_BATTLE"
    s["counter_kit"]["assigned"] = {str(sid): {HAMMER: 2}}
    assert kit_orders(s, m) == []

    def issue(state, memory=m):
        return [p.action for p in plan(deepcopy(state), memory, cfg)[0]
                if p.rule == "counter_kit_fit" and p.action["mode"] == "issue"]

    [a] = issue(s)
    assert a["squad_id"] == sid and sid not in a["controls"] and a["weapon"] == HAMMER and a["plate"] is True
    for patch in ({"routine": "Ready"}, {"orders": 1}, {"training": True}, {"ai_uniform": None}):
        ss = deepcopy(s)
        ss["military"]["squads"][0].update(patch)
        assert not issue(ss, Memory.from_dict(m.to_dict())), patch
    features.record(a, {"ok": False}, m, abs_tick(s), cfg)
    assert not issue(s)
    s["date"]["tick"] += DAY
    assert len(issue(s, Memory.from_dict(json.loads(json.dumps(m.to_dict()))))) == 1


@test("actual casualties teach a losing fight; unsupported, inactive and suspended orders do not cover its deficit")
def _():
    s, m = bench()
    s["counter_kit"]["free"][SPEAR] = 1
    for i in (1, 3):
        encounter(s, m, 80 + i, "ForgottenBeast", i * DAY, killed=False, lost=True)
    assert len(m.ext["counter_kit"]["fights"]) == 2
    baseline = kit_orders(s, m)
    assert baseline and baseline[0]["recipe"] == "metal_spear"
    order = {"id": 70, "recipe": "metal_spear", "amount_left": 2, "material": "INORGANIC:STEEL",
             "active": True, "validated": True, "by_ai": True}
    for patch in ({"material": "INORGANIC:SILVER"}, {"active": False, "repeats": True}, {"jobs": {"n": 2, "suspended": 2}}):
        assert kit_orders({**s, "orders": [{**order, **patch}]}, m) == baseline
    assert not kit_orders({**s, "orders": [order]}, m)


@test("both off switches release a confirmed claim and leave the normal uniform choice alone")
def _():
    s, m = bench()
    sid = s["military"]["squads"][0]["id"]
    s["counter_kit"].update(policy=True, done={str(sid): {"at": abs_tick(s) - DAY}})
    for key in ("counter_kit_on", "counter_kit_fit_on"):
        cfg = {**CFG, "counter_kit_fit_on": True, key: False}
        def proposals(state):
            return [p.action for p in plan(deepcopy(state), Memory.from_dict(m.to_dict()), cfg)[0]]
        received = proposals(s)
        assert any(p.get("mode") == "retire" for p in received)
        plain = deepcopy(s)
        plain["counter_kit"].update(policy=False, done={})
        assert [p for p in received if p.get("type") != "counter_kit_fit"] == proposals(plain)


@test("a historic same-recipe cancellation leaves the current progressing order and selector alone")
def _():
    from planner_select import select

    s, m = bench()
    learned(s, m)
    now = abs_tick(s)
    m.stuck_cancelled["metal_war_hammer"] = {"tick": now - 90 * DAY, "order_id": 11}
    m.ext["order_life"] = {"open": {"21": {"at": now - DAY, "moved": now}}}
    s["orders"] = [{"id": 21, "recipe": "metal_war_hammer", "amount_left": 2, "material": "INORGANIC:STEEL",
                    "active": True, "validated": True, "by_ai": True}]
    p, _ = plan(s, m, CFG)
    assert not any(x.rule == "counter_kit_stock" for x in p)
    allowed, _ = select(p, s, m, CFG)
    assert not any(x.action.get("recipe") == "metal_war_hammer" for x in allowed)


@test("the fitting trial observes the actual dispatch decision when survival supplies lift its hold")
def _():
    s, m = bench()
    learned(s, m)
    cfg = dict(CFG, counter_kit_fit_on=True)
    q = s["military"]["squads"][0]
    q["power"].update(in_hand=3, armed=3)
    sid, now = q["id"], abs_tick(s)
    s["counter_kit"].update(pending={"squad": sid, "owns": True, "worn": False, "at": now - 20, "receipt": "the-actual-kit",
                                      "rows": [{"unit": n} for n in range(3)]},
                              probe={"squad": sid, "run": "test-run", "reloaded": False})

    def pilot(state, memory):
        return [a.action for a in plan(state, memory, cfg)[0] if a.rule == "counter_kit_fit"]

    [held] = pilot(deepcopy(s), Memory.from_dict(m.to_dict()))
    assert held["mode"] == "observe" and held["dispatch"] == {
        "run": "test-run", "squad": sid, "at": now - 20, "seen": now, "receipt": "the-actual-kit", "worn": False, "eligible": False}
    s["stocks"]["drink"] = 0
    [released] = pilot(s, m)
    assert released["mode"] == "cancel" and released["dispatch"]["eligible"] is True and not released["dispatch"]["worn"]
    # The action can lose its slot to survival work. A later good reading must carry that earlier eligibility.
    m = Memory.from_dict(json.loads(json.dumps(m.to_dict())))
    s["stocks"]["drink"] = 3000
    s["date"]["tick"] += 100
    s["counter_kit"]["pending"]["worn"] = True
    [recovered] = pilot(s, m)
    assert recovered["mode"] == "observe" and recovered["dispatch"]["first_eligible"] == now
    assert recovered["dispatch"]["early"] is True and not recovered["dispatch"]["eligible"]


@test("the melt reserve keeps one counter-kit and yields when the ordinary torso slots are short")
def _():
    from planner_counter_kit import keep_stock
    from planner_core import _traits

    s, m = bench()
    learned(s, m)
    ctx = features.context(s, m, CFG, _traits(s), s["dwarves"]["total"], {})
    assert keep_stock(s, ctx) == {HAMMER: 1, MAIL: 3, PLATE: 3}
    s["military"]["gear"]["kit"]["body"]["given"] -= 1
    assert keep_stock(s, ctx) == {HAMMER: 1}


@test("native issue dry-matches all items, restores a partial write, and verifies exact worn readback")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    rt = LuaRuntime()
    source = (ROOT / "lua/ai-counter-kit.lua").read_text(encoding="utf-8")
    fixture = (ROOT / "tests/fixtures/f66_counter_kit.lua").read_text(encoding="utf-8")
    uniform = (ROOT / "lua/ai-military-uniforms.lua").read_text(encoding="utf-8")
    rt.execute(fixture, source, uniform)


if __name__ == "__main__":
    raise SystemExit(finish())
