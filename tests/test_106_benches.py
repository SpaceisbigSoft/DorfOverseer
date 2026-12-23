"""(0.106 benches) Workshops by need instead of by idle dwarves: planner_capacity
and features/f_benches, on trimmed season reports of the 5 Dec run
(fixtures/f106/benches_states.json: forts A-D).

    python tests/test_106_benches.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_capacity as C  # noqa: E402
import planner_industry as PI  # noqa: E402
import planner_industry_stone as PS  # noqa: E402
from features import f_benches as F  # noqa: E402
from planner import PLANNER_CONFIG, Memory, Proposal, plan  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(PLANNER_CONFIG, benches_on=False)
RAW = json.loads((ROOT / "tests/fixtures/f106/benches_states.json").read_text(encoding="utf-8"))


def state(name):
    return copy.deepcopy(RAW[name])


def later(s, days):
    s["date"]["tick"] += days * TICKS_PER_DAY
    while s["date"]["tick"] >= 403200:
        s["date"]["tick"] -= 403200
        s["date"]["year"] += 1
    return s


def rules(s, cfg=CFG, memory=None):
    out, notes = [], []
    PS._industry_rules(s, memory, cfg, s["dwarves"]["total"], out, notes)
    PI._bottleneck_rule(s, cfg, s["dwarves"]["total"], out, memory)
    return out, notes


def levels(ps):
    return [(p.rule, p.action["shops"], bool(p.action.get("urgent"))) for p in ps
            if p.action.get("type") == "start_project"]


def start(rule, *shops, **kw):
    return Proposal(rule, {"type": "start_project", "kind": "workshops", "shops": list(shops), **kw}, "r", 5)


def shaped(s, *ps, memory=None):
    ps, notes = list(ps), []
    F._shape(s, SimpleNamespace(cfg=CFG, memory=memory), ps, notes)
    return ps, notes


def idle(s):
    """The fort with its orders done and its drink full: nothing waits."""
    s["orders"], s["stuck"] = [], {"list": []}
    return s


@test("D, autumn 254, 98 dwarves: one mason's with cabinets and stands up to 298 days old, one still: more of both; "
      "the old rule asked for nothing (4 idle)")
def _():
    s = state("D-254-autumn")
    assert not levels(rules(s, OFF)[0]), "the old rule was quiet here"
    w = {x.shop: x for x in C.wants(s, CFG)}
    assert {"Masons", "Still"} <= set(w) and w["Masons"].have == 1, w
    assert levels(rules(s)[0])[0][1] == ["Still"], levels(rules(s)[0])           # brewing first (8.6 a dwarf)
    s["buildings"]["workshops"]["Still"] = 3
    assert "Masons" in levels(rules(s)[0])[0][1], levels(rules(s)[0])


@test("B, winter 253: 3.1 drink a dwarf on one still for 93 dwarves: a still first, urgent once it is seen falling")
def _():
    s = state("B-253-winter")
    assert not levels(rules(s, OFF)[0])
    p = rules(s)[0]
    assert levels(p)[0][:2] == ("bottleneck", ["Still"]), levels(p)
    m = Memory()
    m.ext = {"benches": {"drink": [[0, 4.6]]}}
    assert C.drink_falling(s, m, CFG)
    assert levels(rules(s, CFG, m)[0])[0] == ("bottleneck", ["Still"], True)
    brew = Proposal("drink", {"type": "work_order", "recipe": "brew_drink", "amount": 5}, "r", 4, True)
    assert shaped(s, brew, memory=m)[0][0].priority == 1
    s["stocks"]["drink"] = 40 * s["dwarves"]["total"]
    brew = Proposal("drink", {"type": "work_order", "recipe": "brew_drink", "amount": 5}, "r", 4, True)
    assert shaped(s, brew, memory=m)[0][0].priority == 4
    assert "Still" not in {w.shop for w in C.wants(s, CFG, m)}


@test("metal: B, winter 250, a level under way and the slots full: the three at once and urgent (old: nothing; "
      "B's wood furnace came a year later)")
def _():
    s = state("B-250-winter")
    assert not levels(rules(s, OFF)[0])
    assert levels(rules(s)[0])[0] == ("industry", ["WoodFurnace", "Smelter", "MetalsmithsForge"], True)
    s["supplies"]["anvils"] = 0
    p, notes = rules(s)
    assert levels(p)[0][1] == ["WoodFurnace", "Smelter"] and any("anvil" in n for n in notes)
    # nothing to burn: not this step
    s["supplies"].update(wood_reach=0, fuel=0)
    s["stocks"]["wood"] = 0
    s["stone_use"]["economic"] = {}
    assert not C.trio_ready(s, CFG)


@test("metal: a forge or a mood's smelter asked for alone brings the missing two; a mood's own level is left alone")
def _():
    s = state("B-250-winter")
    ps, _n = shaped(s, start("arms_forge", "MetalsmithsForge"), start("mood_reserve", "Smelter", mood=True),
                    start("mood", "Smelter", urgent=True, mood=True))
    assert set(ps[0].action["shops"]) == set(C.TRIO) and set(ps[1].action["shops"]) == set(C.TRIO), ps
    assert ps[2].action["shops"] == ["Smelter"]


@test("metal: a second smelter for 30 ore a smelter while bars are short; not with bars in plenty; a second forge "
      "waits for an anvil, which is ordered in iron")
def _():
    s = state("A-254-winter")
    s["military"]["gear"]["bars"] = {"IRON": 12}
    assert "Smelter" in {w.shop for w in C.wants(s, CFG)}, C.wants(s, CFG)
    s["orders"].append({"id": 9001, "recipe": "metal_shield", "job": "MakeShield", "by_ai": True, "amount_left": 15})
    out, _n = rules(s)
    a = [p for p in out if p.rule == "anvil"]
    assert a and a[0].action["material"] == "INORGANIC:IRON" and a[0].is_order, out
    assert "MetalsmithsForge" not in {w.shop for w in C.asks(s, CFG)}
    s["supplies"]["anvils"] = 1
    assert "MetalsmithsForge" in {w.shop for w in C.asks(s, CFG)}
    s["military"]["gear"]["bars"] = {"IRON": 200}
    s["orders"] = []
    assert "Smelter" not in {w.shop for w in C.wants(s, CFG)}


@test("a producer comes with its consumer: loom with the clothier's, tanner's with the leather works; a clothier's "
      "that stands without a loom asks for one")
def _():
    s = state("B-250-winter")
    ps, _n = shaped(s, start("bags", "Clothiers"), start("needs", "Leatherworks"))
    assert ps[0].action["shops"] == ["Loom", "Clothiers"] and ps[1].action["shops"] == ["Tanners", "Leatherworks"], ps
    s["buildings"]["workshops"]["Clothiers"] = 1
    assert "Loom" in {w.shop for w in C.wants(s, CFG)}
    s["buildings"]["workshops"]["Loom"] = 1
    assert "Loom" not in {w.shop for w in C.wants(s, CFG)}


@test("craft shops wait for the needed ones, then three at most until those stand, then as before")
def _():
    s = state("C-253-winter")
    s["projects"]["open"] = []
    ps, notes = shaped(s, start("needs_shops", "Craftsdwarfs", "Craftsdwarfs"))
    assert not ps and "Still" in notes[0], (ps, notes)
    # the needed ones under way: up to three craft shops
    want = [w.shop for w in C.wants(s, CFG)]
    s["projects"]["open"] = [{"id": 1, "kind": "workshops", "phase": "dig", "summary": {"workshops": want}}]
    s["buildings"]["workshops"]["Craftsdwarfs"] = 1
    assert shaped(s, start("needs_shops", *["Craftsdwarfs"] * 5))[0][0].action["shops"] == ["Craftsdwarfs"] * 2
    s["buildings"]["workshops"]["Craftsdwarfs"] = 3
    assert not shaped(s, start("needs_shops", "Craftsdwarfs"))[0]
    idle(s)
    s["projects"]["open"] = []
    s["stocks"]["drink"] = 40 * s["dwarves"]["total"]
    s["military"]["gear"]["bars"] = {"IRON": 200}
    assert not C.wants(s, CFG)
    assert len(shaped(s, start("needs_shops", *["Craftsdwarfs"] * 5))[0][0].action["shops"]) == 5


@test("a level of craft shops under way doesn't hold a needed one; two needed levels do")
def _():
    s = state("C-253-winter")                          # (its open level: one Craftsdwarf's)
    assert any(set(C.level_shops(p)) == {"Craftsdwarfs"} for p in s["projects"]["open"])
    assert levels(rules(s)[0])
    s["projects"]["open"] = [{"id": i, "kind": "workshops", "phase": "dig", "summary": {"workshops": [x]}}
                             for i, x in enumerate(("Ashery", "Kiln"))]
    assert not C.room_for(s, ["Masons"], CFG)


@test("labour: no more core benches than half the working civilians can stand at (D, summer 252: 13 for 41 dwarves); "
      "an unknown count staffs none; a still for the thirsty is asked all the same")
def _():
    s = state("D-252-summer")
    s["orders"] = [{"id": 1, "recipe": "stone_table", "job": "ConstructTable", "amount_left": 60}]
    s["stocks"]["boulders"] = 100
    assert "Masons" not in {w.shop for w in C.wants(s, CFG)}, C.staff_room(s, CFG)
    s["labor"]["adults"] = 40
    assert "Masons" in {w.shop for w in C.wants(s, CFG)}
    s["labor"] = {}
    s["dwarves"].pop("in_squads", None)
    assert C.civilians(s) == 0 and "Masons" not in {w.shop for w in C.wants(s, CFG)}
    s["stocks"]["drink"] = 20
    assert "Still" in {w.shop for w in C.wants(s, CFG)}


@test("an order's shop: a wooden table is the carpenter's, cloth armour the clothier's; no age in the report is not late")
def _():
    assert C.order_shop({"recipe": "wooden_table", "job": "ConstructTable"}) == "Carpenters"
    assert C.order_shop({"job": "MakeArmor", "mat_cats": ["cloth"]}) == "Clothiers"
    assert C.order_shop({"recipe": "metal_shield", "job": "MakeShield"}) == "MetalsmithsForge"
    assert C.order_shop({"recipe": "smelt_ore", "job": "SmeltOre", "jobs": {"at": "Furnace:Farmers"}}) == "Smelter"
    assert C.waiting_work({"orders": [{"id": 1, "recipe": "stone_door", "job": "ConstructDoor", "amount_left": 90}]},
                          CFG)["Masons"] == {"jobs": 90, "late": 0, "oldest": 0}


@test("overdue (D, 252: the loom's level 9 months in the digging): said for the inbox once it is 56 days, tried on free "
      "floor, then as a level of its own, the waits doubling")
def _():
    import suggest_inbox as SI
    s = state("D-252-summer")
    m = Memory()
    F.note_cycle(s, m, CFG)
    ctx = SimpleNamespace(cfg=CFG, memory=m)

    def go(days):
        later(s, days)
        F.note_cycle(s, m, CFG)
        ps, notes = [], []
        F._overdue(s, ctx, ps, notes)
        for p in ps:
            F.record(p.action, {"ok": False, "error": "no"}, m, 0)
        return ps, notes
    assert m.ext["benches"]["want"]["Loom"]["tries"] == 0
    assert go(50) == ([], [])
    ps, notes = go(7)
    assert ps[0].action == {"type": "place_mood_shop", "kind": "Loom"}, ps
    assert notes[0].startswith("quiet rule: a planned Loom does not stand,") and "dig" in notes[0], notes
    assert re.search(r"and (.+?) (?:has|have) not acted", notes[0]).group(1) == "bottleneck"
    import datetime
    hit = SI.detect_fort("D", [], [(datetime.datetime(2026, 12, 23), notes[0])])
    assert hit and "Loom" in json.dumps(hit, default=str), hit                    # it reaches the inbox
    assert [e["shop"] for e in F.journal(s, m)] == ["Loom"] and F.journal(s, m) == []
    assert not go(1)[0]                                                          # paced
    s["projects"]["open"][0]["started"] = dict(s["date"])                        # its level begun just now: its time first
    assert [p["kind"] for p in s["projects"]["open"] if "Loom" in C.level_shops(p)] and not go(28)[0]
    for p in s["projects"]["open"]:
        p.pop("started", None)
    ps, _n = go(1)
    assert ps[0].action["shops"] == ["Loom"] and ps[0].action["join"] is False and ps[0].action["urgent"], ps
    tries = sum(len(go(1)[0]) for _i in range(3 * 336))
    assert tries <= 5, tries                                                     # never answered: a few tries a year
    assert len(json.dumps(m.ext["benches"])) < 4096
    s["buildings"]["workshops"]["Loom"] = 1
    assert go(1) == ([], []) and "Loom" not in m.ext["benches"]["want"]


@test("a still whose level starts are spent (5, none seen built) is placed on free floor through select(), "
      "not proposed as a level that select() holds for ever")
def _():
    from planner_core import shop_count
    from planner_select import select
    s = state("B-253-winter")
    s["projects"]["open"] = []
    s["buildings"]["workshops"]["Masons"] = 9
    have = shop_count(s["buildings"], "Still")
    m = Memory()
    m.ext = {}
    F.note_cycle(s, m, CFG)
    later(s, 60)
    m.shops_started, m.shops_seen, m.shops_retried = {"Still": 2}, {"Still": have}, {"Still": 3}
    for _i in range(3):                    # its ordinary starts before didn't put the other way off
        F.record({"type": "start_project", "kind": "workshops", "shops": ["Still"]}, {"ok": True}, m, 0)
    F.note_cycle(s, m, CFG)

    def go():
        ps, notes = [], []
        PI._bottleneck_rule(s, CFG, s["dwarves"]["total"], ps, m)
        assert any("Still" in (p.action.get("shops") or []) for p in ps), ps                       # the level is still proposed first
        F._overdue(s, SimpleNamespace(cfg=CFG, memory=m), ps, notes)
        return select(ps, s, m, CFG)[0]
    out = go()
    assert [p.action for p in out if p.action["type"] == "place_mood_shop"] == [
        {"type": "place_mood_shop", "kind": "Still"}], out
    F.record(out[0].action, {"ok": False, "error": "no floor"}, m, 0)       # refused: paced as before
    assert not [p for p in go() if p.action["type"] == "place_mood_shop"]


@test("nothing is asked for ever: every report, each ask built the next month, comes to rest within the caps")
def _():
    for name in RAW:
        s, m, asked = state(name), Memory(), []
        s["projects"]["open"] = []
        s["buildings"]["furnaces"] = dict(s["buildings"]["furnaces"] or {})      # (an empty Lua table reads [])
        for i in range(40):
            F.note_cycle(s, m, CFG)
            ps, _n = rules(s, CFG, m)
            ps = [p for p in ps if p.action.get("type") == "start_project" or p.rule == "anvil"]
            if not ps:
                break
            for p in ps:
                for x in p.action.get("shops", []):
                    t = s["buildings"]["furnaces" if x in ("Smelter", "WoodFurnace") else "workshops"]
                    t[x] = int(t.get(x) or 0) + 1
                    asked.append(x)
                    if x == "MetalsmithsForge":
                        s["supplies"]["anvils"] = max(0, (s["supplies"].get("anvils") or 0) - 1)
                if p.rule == "anvil":
                    s["supplies"]["anvils"] = 1
            later(s, 28)
        assert i < 15 and not C.asks(s, CFG, m), (name, i, asked)
        n = s["dwarves"]["total"]
        assert all(C.standing(s["buildings"], k) <= max(3, 1 + n // 40) for k in C.LATE_KINDS), (name, asked)


@test("off: the old rules exactly, nothing remembered; a failed buildings read learns nothing; plan() runs clean")
def _():
    s = state("D-254-autumn")
    m = Memory()
    F.note_cycle(s, m, OFF)
    assert not C.book(m)
    ps, notes = [start("needs_shops", "Craftsdwarfs")], []
    F._shape(s, SimpleNamespace(cfg=OFF, memory=m), ps, notes)
    F._overdue(s, SimpleNamespace(cfg=OFF, memory=m), ps, notes)
    assert len(ps) == 1 and not notes
    F.note_cycle(dict(s, buildings={"error": "x"}), m, CFG)
    assert not C.book(m).get("want")
    _ps, notes = plan(s, Memory())
    assert not [n for n in notes if "_bottleneck_rule failed" in n or "_industry_rules failed" in n], notes


if __name__ == "__main__":
    finish()
