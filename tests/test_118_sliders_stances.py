"""(0.118, 7.4) A season of building or arms in a fort short of stone or iron; the second weapon forged a few at a time.

    python tests/test_118_sliders_stances.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import planner_squad_arms as SA  # noqa: E402
import replay_states as R  # noqa: E402
import ruler_place as place  # noqa: E402
import ruler_stance as S  # noqa: E402
from planner_core import Memory, Proposal, abs_tick  # noqa: E402
from test_110_army_kinds import fort, got  # noqa: E402
from test_110_ruler_stance import CFG  # noqa: E402

OLD, D = dict(CFG, ruler_stance_poor_on=False), 1200


def report(path):
    return R.read_state(ROOT / "tests/fixtures" / f"{path}.json.gz")


def made(s, name, cfg=CFG, days=84):
    """Orders finished in a season, each six days after it was given; the fort's own stay open."""
    s, m, now, open_, filled, n = copy.deepcopy(s), Memory(), abs_tick(s), {}, [], 9000
    m.ext["ruler"], forts = {}, list(s["orders"])
    kinds = set()
    for day in range(days):
        t = now + day * D
        filled += [{"id": i, "n": o[2], "what": "Make " + o[1].replace("_", " "), "at": t} for i, o in open_.items() if t - o[0] >= 6 * D]
        open_ = {i: o for i, o in open_.items() if t - o[0] < 6 * D}
        s["ruler_stance"] = {"filled": filled[-24:]}
        s["orders"] = forts + [{"id": i, "recipe": o[1], "amount_left": 1} for i, o in open_.items()]
        S.look(s, m, t)
        for p in S.steps(s, m, name, cfg, [], t)[:1]:
            a = p.action
            assert place._refused(p, s, cfg, "") == "", a
            if a["type"] == "work_order":
                n += 1
                open_[n] = (t, a["recipe"], a["amount"])
                kinds.add(a["recipe"])
            elif a["type"] == "cancel_work_order":
                open_.pop(a["order_id"], None)
            S.sent(a, {"ok": True, "order_id": n}, m, t)
    return sum(x.get(name, 0) for x in S.counts(m).values()), kinds


@test("forts that had nothing to give a season of arms or of building: five orders and more now, none before")
def _():
    for path, name, want in (("f110/states/f-y256-autumn", "arm", "smelt_ore"), ("f110/states/f-y256-autumn", "build", "wooden_cabinet"),
                             ("f106/states/f-y253-winter", "arm", "mechanisms"), ("f110/states/a-y256-autumn", "arm", "smelt_ore"),
                             ("f110/states/g-y257-autumn", "build", "wooden_door")):
        s = report(path)
        n, kinds = made(s, name)
        assert n >= 5 and want in kinds, (path, name, n, kinds)
        assert made(s, name, OLD)[0] == 0, (path, name)


@test("copper ore beside the fort's own iron order, not the same ore twice, nor when the ore on order is not told")
def _():
    s = report("f110/states/a-y256-autumn")
    now = abs_tick(s)

    def ore(orders, proposals=()):
        t = dict(s, orders=orders)
        return [p.action["material"] for p in S.steps(t, Memory(), "arm", CFG, list(proposals), now) if p.action["recipe"] == "smelt_ore"]
    base = [o for o in s["orders"] if o.get("recipe") not in ("smelt_ore", "mechanisms")] + [{"id": 1, "recipe": "mechanisms", "amount_left": 1}]
    iron, copper = ({"id": 2, "recipe": "smelt_ore", "amount_left": 3, "material": f"INORGANIC:{x}"} for x in ("MAGNETITE", "TETRAHEDRITE"))
    assert ore(base + [iron]) == ["INORGANIC:TETRAHEDRITE"] and "INORGANIC:TETRAHEDRITE" not in ore(base + [copper])
    assert ore(base + [{"id": 2, "recipe": "smelt_ore", "amount_left": 3}]) == []
    planned = Proposal("smelt", {"type": "work_order", "recipe": "smelt_ore", "material": "INORGANIC:TETRAHEDRITE"}, "", 5)
    assert "INORGANIC:TETRAHEDRITE" not in ore(base, [planned])


@test("nothing guessed: mechanisms and bolts not told, or enough of them, ask nothing; every new recipe is the bridge's")
def _():
    s = report("f110/states/f-y256-autumn")
    s["stone_use"]["usable"] = 100
    assert "mechanisms" in {r[0] for r in S._arm(s, 98)}
    for v in (None, 6):
        t = copy.deepcopy(s)
        t["stocks"]["mechanisms_free"] = v
        assert "mechanisms" not in {r[0] for r in S._arm(t, 98)}
    t = copy.deepcopy(s)
    t["military"]["gear"]["bolts"] = 5000
    assert not {"smelt_ore", "metal_bolts"} & {r[0] for r in S._arm(t, 98)}
    text = (ROOT / "lua/ai-bridge-orders.lua").read_text(encoding="utf-8")
    for x in ["metal_bolts", "mechanisms"] + [f"wooden_{one}" for one, _h in S.PIECES]:
        assert f" {x} = " in text, x


@test("the second weapon: the soldiers' own arms on order, 36 bars forge six maces, 32 none; all ten when there are bars for them")
def _():
    assert got(fort(steel=36))[0][0]["amount"] == 6 and got(fort(steel=60))[0][0]["amount"] == 10
    assert got(fort(steel=32))[0] == []


@test("a fort on the line between maces and spears stays with the kind it began")
def _():
    m = Memory()
    s = fort(steel=36, militarism=55)
    s["dwarves"].update(total=294, adults=290)
    assert got(s, m)[0][0]["recipe"] == "metal_mace"
    s["settings"]["traits"]["militarism"] = 45
    assert got(s, m)[0][0]["recipe"] == "metal_mace" and got(s)[0][0]["recipe"] == "metal_spear"
    s["settings"]["traits"]["militarism"] = 35
    assert got(s, m)[0][0]["recipe"] == "metal_spear"
    assert SA.gear_mem(m)["kind_begun"] == "spear"


if __name__ == "__main__":
    raise SystemExit(finish())
