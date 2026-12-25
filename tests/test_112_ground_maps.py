"""(0.112, 4.9 and 8.5) Every site search and works planner on made-up embarks (tests/embark_world.py), the real bridge
under them: a plan or a no in plain words; never a Lua error, a search without end, or a tile marked for digging that
lets in water, magma, an aquifer or a cavern.

    python tests/test_112_ground_maps.py [map ...]      # with maps (or `all`): only those, and what each search answered
"""

from __future__ import annotations

import json
import re
import sys

from harness import finish, need_lua, test
import embark_world as EW  # noqa: E402
import stairsite  # noqa: E402

SAY = list(EW.MAPS) if "all" in sys.argv[1:] else [a for a in sys.argv[1:] if a in EW.MAPS]
# the others (heavy aquifer, rock, dunes, flat, deep soil, winter) are neighbours of these: by hand, some 20 s each
MAPS = SAY or ("brook_sand", "volcano", "aquifer_light", "shore", "glacier")
ASK = {"seed": 1, "want": stairsite.want(), "shallow": True}
BUSY = ("searching", "looking", "scanning", "planning", "again")
CODE = re.compile(r"attempt to|\.lua:|stack traceback|\bnil\b|table: 0x|EMBARK")
DONE: dict = {}


def follow(E, action, days=1, **a):
    """The action's answer once its search is through; `days`: a work asked a step a day, the dwarves at it between."""
    for _ in range(300):
        r = E.act(action, **a)
        if any(r.get(k) for k in BUSY):
            E.W.tick(30)
            continue
        days -= 1
        E.work()
        if days < 1 or not (r.get("ok") or r.get("waiting")):
            return r
    raise AssertionError(f"{action} never answers: {r}")


def embark(name):
    """The map with its first level dug and four of the seven living in it; every answer on the way in `got`."""
    if name in DONE:
        return DONE[name]
    E, got = EW.Embark(name), {}

    def do(what, action, **a):
        r = got[what] = follow(E, action, **a)
        # the works' own plugs and breaches are dug at the very end by their own step: nothing here marks one
        bad = E.danger()
        assert not bad, (name, what, bad[:5])
        if SAY:
            print(f"  {what}: {json.dumps(r, default=str)[:300]}")
        return r

    do("stair", "found_fort", site=ASK)
    do("stores", "start_project", kind="storage", piles=["food", "wood", "stone"])
    E.inside(4)
    E.finish()
    do("shops", "start_project", kind="workshops", shops=["Carpenters", "Masons", "Still"])
    E.finish()
    do("beds", "start_project", kind="bedrooms", rooms=4, room_size=3)
    E.finish()
    do("farm", "farm_plots", tiles=20, dig=True)
    do("field", "farm_plots", tiles=20, outside=True)
    do("depot", "place_surface", kind="depot")
    do("hall", "place_hall", kind="field_hall")
    do("quarry", "quarry", count=20)
    do("sand", "sand_zone")
    do("grass", "make_pasture", tiles=40)
    r = E.act("scan_entrances")
    for e in (r.get("entrances") or [])[:1]:
        do("gate", "fortify_entrance", entrance_id=e["id"], style="drawbridge")
        do("killzone", "build_killzone", entrance_id=e["id"], traps=3, kind="cage")
    W = E.mod("ai-water")
    for _ in range(200):
        if E.call(W.scan_step, 40351200, 1.0).get("done"):
            break
        E.W.tick(30)                        # (the scan goes on in the frames between)
    else:
        raise AssertionError("the water survey never ends")
    E.finish()
    do("well", "place_well")
    do("lake", "lake_cistern", open_caverns=True, caverns={})
    for kind in ("moat", "irrigation", "pump", "mist"):
        do(kind, "water_work", kind=kind, days=12)
    do("wheel", "water_work", kind="power", source="wheel")
    do("magma pit", "water_work", kind="magma", shop="MagmaForge", days=12)
    do("magma glass", "water_work", kind="magma", shop="MagmaGlassFurnace", days=12)
    do("magma hall", "water_work", kind="magma", shop="MagmaForge", days=12, forge={"shops": ["MagmaForge", "MagmaSmelter"]})
    DONE[name] = E, got
    return E, got


def no(r) -> str:
    assert r.get("ok") is not True, r
    return str(r.get("error") or "")


for _name in MAPS:
    @test(f"{_name}: every search ends in a plan or a plain no, nothing dangerous is marked, no Lua error")
    def _(name=_name):
        need_lua()
        E, got = embark(name)
        for what, r in got.items():
            if r.get("ok") is not True:
                why = str(r.get("error") or r.get("stage") or "")
                assert len(why) >= 12 and not CODE.search(why), (name, what, r)
        assert not E.errors, (name, E.errors)
        assert got["stair"].get("ok") and got["stores"].get("ok") and got["shops"].get("ok") and got["beds"].get("ok"), {
            k: v.get("error") for k, v in got.items()}


@test("a glacier: the stair goes through the ice to the rock; the same ice on a frozen brook is water, never dug")
def _():
    need_lua()
    if SAY:
        return
    E, got = embark("glacier")
    assert got["stair"]["rock"] and got["stair"]["levels"] == 4, got["stair"]
    assert "soil" in no(got["farm"]) and "soil" in no(got["field"]), got["farm"]
    F = EW.Embark("glacier")
    r = follow(F, "found_fort", site=dict(ASK, ice=False))
    assert "frozen water" in no(r), r
    E = EW.Embark("winter")
    B = E.mod("ai-builder")
    ice = [(x, y) for y in range(100, 109) for x in range(86, 95) if E.W.peek(x, y, 60).mat == "FROZEN_LIQUID"]
    assert len(ice) > 20
    for x, y in ice:
        col, why = B.found_column(x, y, 60)[:2]
        assert col is None and "frozen water" in why, (x, y, why)


@test("an aquifer under the whole embark: a short stair that ends in the dry soil over it, none without the switch")
def _():
    need_lua()
    if SAY:
        return
    for name in ("aquifer_light",):
        E, got = embark(name)
        st = got["stair"]
        assert st["over_aquifer"] and st["levels"] == 2 and st["z"] - st["levels"] == 58, st
        assert got["farm"]["ok"], got["farm"]
        F = EW.Embark(name)
        r = follow(F, "found_fort", site=dict(ASK, shallow=False))
        assert "an aquifer" in no(r), r


@test("a brook 20 tiles from the gate: a well on its bank, though the search has little time; the sea is no pond")
def _():
    need_lua()
    if SAY:
        return
    E, got = embark("brook_sand")
    w = got["well"]
    assert w.get("ok") and w.get("shore"), w
    assert "nearest surface pond" not in no(embark("shore")[1]["well"])


if __name__ == "__main__":
    finish()
