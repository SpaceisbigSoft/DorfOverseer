"""(0.111) Ways to lose dwarves at the cavern way, its gallery and its Drop (the outside reader's list of 25 Dec, each checked).

    python tests/test_111_cavern_losses.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from test_110_caverns_open import DAY, READY, SITE, Fort  # noqa: E402

POST = {"x": 13, "y": 12, "z": 5}


def man(f, x, y, z):
    f.W.cits[2] = f.lua.table_from({"id": 2, "pos": f.lua.table_from({"x": x, "y": y, "z": z})})


@test("the gate shut on somebody on the way's stair: its hatch alone is opened for them, a beast below or not, and shut once they are up")
def _():
    f = Fort()
    f.play(400, READY)
    p = f.W.site[SITE].plan
    f.W.cits[3] = f.lua.table_from({"id": 3, "pos": f.lua.table_from({"x": 14, "y": 14, "z": 20})})     # (most live in the fort)
    man(f, p.top.x, p.top.y, 12)
    sealed = {"threats": {"sealed": {"all caverns": {"days": 9}}}}
    f.W.sealed = f.lua.table_from({"all caverns": f.lua.table_from({"ids": f.lua.table_from([])})})
    f.W.beasts = f.lua.table_from([f.lua.table_from({"cavern": True, "name": "Kol", "kind": "forgotten beast"})])
    w = f.report()
    assert w["open_for"] == "let_out" and w["gate"] == "open" and w["bridge_up"] and not w["hatch_closed"], w
    f.cycle(**sealed)
    assert f.report()["gate"] == "open", "not shut on them again"
    man(f, 14, 13, 20)
    f.cycle(**sealed)
    w = f.report()
    assert w["gate"] == "closed" and w["bridge_up"] and not w.get("shut_in"), (w, f.log[-3:])


@test("somebody in the tunnel beyond the raised bridge, the door locked: counted beyond the gate")
def _():
    f = Fort()
    f.play(400, READY)
    p = f.W.site[SITE].plan
    f.W.cits[3] = f.lua.table_from({"id": 3, "pos": f.lua.table_from({"x": 14, "y": 14, "z": 20})})
    t = p.tunnel[3]
    man(f, t.x, t.y, t.z)
    door = (p.door.x, p.door.y, p.door.z)
    f.bld(door).door_flags.forbidden = True
    real = f.W.group
    f.W.group = lambda x, y, z: 3 if (x, y, z) == (t.x, t.y, t.z) else real(x, y, z)
    w = f.report()
    assert w["beyond"] == 1 and w["shut_in"] == 1 and w["gate"] == "closed", w


@test("a pocket beside the stair, a level of floor over the cavern: still parted from it; with a hole in that floor it is not")
def _():
    for hole in (False, True):
        f = Fort(cave_x=16)
        f.play(200, lambda w: w["state"] in ("hatch", "hatch_building"))
        p = f.W.site[SITE].plan
        iso = f.W.mods["ai-cavern-open"]
        iso.ISO = f.lua.table_from({})
        assert iso.isolated(f.W.site[SITE]) is True
        x, y = p.top.x, p.top.y
        end = max(18, x + 2)
        for n in range(1, end - x + 1):
            f.tiles[x + n, y, 9] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})
        if hole:
            f.tiles[end, y, 9] = f.lua.table_from({"shape": "EMPTY", "material": "AIR"})
        iso.ISO = f.lua.table_from({})
        assert iso.isolated(f.W.site[SITE]) is (not hole), hole


@test("the ids of every beast go with the seal though the first one's layer is not known")
def _():
    import planner_cavern_seal as pcs
    c = [{"name": "Cavern1", "z_top": 146, "z_bottom": 123}]
    assert pcs.beast_far_side([{"id": 1, "layer": "upper_levels"}, {"id": 2, "layer": "Cavern1"}], c) == (None, [1, 2])
    assert pcs.beast_far_side([{"id": 2, "layer": "Cavern1"}], c) == ([[123, 146]], [2])


def squad(**kw):
    return {"id": 4, "name": "Bolts", "ai_orders": 1, "orders": 1, "stationed": dict(POST), **kw}


@test("a squad at the gallery or behind the Drop that is dry goes to drink; a player's order is left")
def _():
    import planner_cavern_choke as K
    import planner_drop as D
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG, caverns_choke_on=True), memory=Memory(), now=9 * DAY, citizens=60)
    gal = {"choke": {"state": "ready", "post": POST, "hatch": True, "hatch_for": "fight", "barrier": True, "inside": 5,
                     "target": {"id": 9, "name": "Kol"}, "asked_ticks": 100}}
    drop = {"state": "armed", "post": POST, "watch": {"near": None}}
    for rule, sec in ((K.choke, {"caverns": gal}), (D.ambush, {"drop": drop})):
        for kw, want in (({}, []), ({"parched": True}, ["squad_orders"]), ({"parched": True, "orders": 2}, [])):
            out = []
            rule({**sec, "military": {"squads": [squad(**kw)]}}, ctx, out, [])
            assert [p.action["type"] for p in out] == want, (rule.__name__, kw, [p.action for p in out])
    gal["choke"]["asked_ticks"] = DAY
    out = []
    K.choke({"caverns": gal, "military": {"squads": [squad()]}}, ctx, out, [])
    assert [p.action.get("step") for p in out] == ["open"]


@test("the Drop's table: the door it locked itself does not shut the gate on its builders; a danger does")
def _():
    import planner_drop as D
    from planner_core import Proposal
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory(), now=DAY, citizens=60)
    s = {"drop": {"state": "building", "table_open": 5}, "cavern_way": {"state": "ready", "dangers": [], "door": POST}}

    def left(why, **way):
        props = [Proposal("cavern_way_shut", {"type": "cavern_way", "step": "shut", "why": why}, why, 0)]
        D.make_way({**s, "cavern_way": {**s["cavern_way"], **way}}, ctx, props, [])
        return len(props)
    assert left("its door is locked (the seal or a lure holds it)") == 0
    assert left("enemies can reach the dwarves") == 1
    assert left("its door is locked (the seal or a lure holds it)", dangers=[{"id": 1, "d": 9}]) == 1


if __name__ == "__main__":
    finish()
