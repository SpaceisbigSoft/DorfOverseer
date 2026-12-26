"""0.113, the water review mended: a well's stairs shut at their top (ai-stair-cut) against whoever is or goes below.

    python tests/test_113_mend_water.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import test_106_caverns as C6  # noqa: E402
import test_113_oldstairs_cut as O  # noqa: E402
import test_113_shorewell_builder as S  # noqa: E402

TOP = O.TOP


def foot(f):
    return next(dict(r) for r in f.w.F.report(f.data()).values() if r.kind == "well")


@test("(1) the top shut or being shut: no wall planned at the stair's foot, its hatch stays locked, and it is not called closed; "
      "opened again: walled as ever")
def _():
    f = O.Well()
    f.at()
    assert foot(f)["due"] == "walls"
    assert f.w.F.step(f.data(), False).stage == "cut_cut"
    f.tile(134, 131, 166, "STAIR_DOWN", 1, designated=True)
    for state in ("marked", "hole", "planned", "shut"):
        if state == "hole":
            f.channelled()
        elif state == "planned":
            f.beat()
        elif state == "shut":
            f.built(TOP, "FLOOR")
            f.beat()
        assert f.row()["state"] == state, f.row()
        r = f.w.F.step(f.data(), False) if state != "hole" else None
        assert r is None, (state, dict(r))
        assert foot(f).get("due") is None and "at their top" in foot(f)["why"] and foot(f)["closed"] is False, foot(f)
        assert f.w.bld["134,131,143"].locked is True and len(f.w.F.load_book().open) == 0, state
    f.built(TOP, "STAIR_DOWN")
    assert foot(f)["due"] == "walls"


@test("(1) masons on their way down to the foot: the top step waits for them")
def _():
    f = O.Well()
    f.at()
    f.w.C.set_switches(C6.T(f.L, {"cut": False}), False)
    assert f.w.F.step(f.data(), False).stage == "walls" and f.w.F.holding_open(18)
    f.w.C.set_switches(C6.T(f.L, {"cut": True}), False)
    assert f.step() is None and "masons" in f.row()["why"], f.row()


@test("(3) DFHack's false after deconstruct is 'ordered, a dwarf does it': success; the hatch is asked off once a day, the other wells are not kept waiting")
def _():
    f = O.Well(phase="cancelled", hall=True, old=False)
    f.at()
    f.w.C.set_switches(C6.T(f.L, {"cut": True, "cutlids": True}), False)
    f.w.list[1].cancelled_tick = f.w.now - 90 * 1200
    f.built(O.SHAFT, "FLOOR")
    f.w.bld[TOP] = C6.T(f.L, {"type": "Hatch", "id": 955, "built": True, "locked": True})
    f.cut.DECONSTRUCT_FN = None
    f.L.execute("""local C = ... C.asked = 0
      C.dfhack = {buildings = {findAtTile = function() return {} end, deconstruct = function() C.asked = C.asked + 1 return false end}}""", f.cut)
    assert f.step() == "cut_lid"
    assert f.step() is None and f.cut.asked == 1 and "taken off" in f.row()["why"], f.row()
    f.w.now += 1300
    assert f.step() == "cut_lid"
    f.w.bld[TOP] = None
    assert f.step() == "cut_cut", "once it is off: at once"


@test("(4) a floor refused keeps no stair from somebody below; a stair refused is asked again in a moment, not in a day")
def _():
    f = O.Well()
    f.at()
    assert f.step() == "cut_cut"
    f.channelled()
    f.w.no[TOP] = True
    f.beat()
    f.w.no[TOP] = None
    assert f.row().get("due") is None and "floor" in f.row()["why"], f.row()
    f.at(("Momuz", 134, 131, 165))
    f.beat()
    f.beat()
    assert f.last() == [f"Cd {TOP}"], f.last()

    f = O.Well()
    f.at()
    f.floored()
    f.at(("Stinthad", 131, 135, 137))
    f.w.no[TOP] = True
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert not r.ok and r.digging
    f.w.no[TOP] = None
    f.w.now += 150
    f.beat()
    assert f.last() == [f"Cd {TOP}"], f.last()


@test("(5) a constructed stair being taken away while somebody is below: the removal's job goes too; the rescue keeps the step for them; dry as live")
def _():
    f = O.Well()
    f.at()
    f.floored()
    f.built(TOP, "STAIR_DOWN")
    f.cut.UNMARK_FN = None
    f.L.execute("""local C = ... C.gone = 0
      local job = {job_type = 3, pos = {x = 134, y = 131, z = 166}}
      C.jobs = {job}
      C.df = {global = {world = {jobs = {list = {}}}}, job_type = {DigChannel = 1, Dig = 2, RemoveConstruction = 3}, tile_dig_designation = {No = 0}}
      C.require = function() return {listpairs = function() return ipairs(C.jobs) end} end
      C.dfhack = {job = {removeJob = function() C.jobs = {} C.gone = C.gone + 1 end},
                  maps = {getTileFlags = function() return {} end, getTileBlock = function() return {flags = {}} end}}""", f.cut)
    assert f.row()["state"] == "marked", f.row()
    book = f.cut.load_book()
    book.ours[TOP] = "cut"                                           # (our order)
    f.w.site["ai-overseer/stair-cut"] = book
    well = f.w.list[1]
    assert f.cut.open_for(well, True) is None and f.cut.gone == 0
    assert f.cut.open_for(well, False) is None and f.cut.gone == 1 and f.row()["state"] == "ladder"
    assert f.cut.load_book().open[TOP] == f.w.now and f.step() is None


@test("whoever a floor or a wall would shut in: residents and the insane too; the list not read: nobody is shut in, nothing begun")
def _():
    f = O.Well()
    f.w.WS.CITIZENS_FN = None
    f.L.execute("""local WS, W = ...
      W.guest = {id = 7, pos = {x = 134, y = 131, z = 150}}
      WS.df = {mood_type = {Berserk = 7}, global = {cur_year = 0, cur_year_tick = 0}}
      WS.dfhack = {df2utf = function(s) return s end, units = {getCitizens = function(no_guests, insane) if W.fail then error('x') end return (not no_guests and insane) and {W.guest} or {} end,
        getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end, getReadableName = function() return 'Olon, monster slayer' end}}""", f.w.WS, f.w)
    assert f.step() is None and "Olon" in f.row()["why"], f.row()
    f.w.fail = True
    assert f.step() is None and "could not be read" in f.row()["why"], f.row()
    f.w.fail = None
    f.w.guest.pos.z = 166
    f.w.guest.pos.x = 100
    assert f.step() == "cut_cut"


@test("a given-up well floored at its stairs alone, its shaft a hole beside them: its rescue stair is not called shut")
def _():
    f = O.Well(phase="cancelled")
    f.built(TOP, "FLOOR")
    assert f.cut.floored(f.w.list[1]) is False
    f.built(O.SHAFT, "FLOOR")
    assert f.cut.floored(f.w.list[1]) is True


@test("(2) lone builder: a part lying on the site's own tile, a well's hole with no walk group, is there already; elsewhere no walk still means nobody")
def _():
    lua, env, W, act = S.world()
    lua.execute("""local env, W = ... local was = env.GAME.group
      env.GAME.group = function(x, y, z) if x == 10 and y == 10 or x == 50 then return 0 end return was(x, y, z) end
      W.site.jobs[1].items[1].item = {x = 10, y = 10, z = 3}""", env, W)
    assert act(id=5, dry_run=True).unit == 2
    lua.execute("local W = ... W.site.jobs[1].items[1].item = {x = 50, y = 10, z = 3}", W)
    assert "no free dwarf" in act(id=5, dry_run=True).error


@test("(7) the leash that holds soldiers too (a danger): the brain asks for no lone builder, as the bridge would refuse")
def _():
    s = S.report([S.WELL], near_gates={"on": True}, arrivals={"leash": {"on": True}})
    assert len(S.ask(s)[0]) == 1
    s["arrivals"]["leash"]["soldiers"] = True
    assert S.ask(s)[0] == []


@test("one reading of who is below: a resident holds the locks while no beast is loose below, not with one, not once he lives there; "
      "a berserk one never; a citizen always; nobody of them is dropped down an opened shaft")
def _():
    f = O.Well()
    WS, w = f.w.WS, f.w
    def who(x, y, z, **kw):
        w.cits = C6.T(f.L, [{"id": 7, "name": "Olon", "x": x, "y": y, "z": z, **kw}])
    beast = C6.T(f.L, [{"name": "Alu", "cavern": True}])
    hatch = C6.T(f.L, {"x": 134, "y": 131, "z": 143})
    def held():
        return {"lid": WS.lid_block(18), "gate": WS.gate_block(18, True, False), "door": WS.door_blocked(hatch),
                "feet": next((r.why for r in w.F.report(f.data()).values() if r.kind == "well" and "Olon" in str(r.why)), None)}
    for kw, b, holds in (({"guest": True}, None, True), ({"guest": True}, beast, False), ({"berserk": True}, None, False),
                         ({"guest": True, "berserk": True}, None, False), ({}, beast, True)):
        w.beasts = b or C6.T(f.L, [])
        who(131, 135, 137, **kw)
        got = held()
        if b:
            got.pop("feet")                                  # (the beast itself holds the masons back)
        assert all(bool(v) is holds for v in got.values()), (kw, bool(b), got)
    w.beasts = C6.T(f.L, [{"name": "Alu", "cavern": True, "caged": True}])
    who(131, 135, 137, guest=True)
    assert WS.lid_block(18) == "Olon", "a caged one is none"
    w.beasts = C6.T(f.L, [])
    for _i in range(15):                                     # (half a day between looks: he lives there)
        w.now += 600
        last = WS.lid_block(18)
    assert last is None and foot(f)["due"] == "walls" and f.row()["due"] == "cut"
    who(134, 131, 150, guest=True)                           # (come up to the stairs: he counts again)
    assert WS.lid_block(18) == "Olon" and f.row().get("due") is None
    w.beasts = beast
    who(135, 131, 143, guest=True, berserk=True)
    assert WS.gate_block(18, False, False) == "Olon" and WS.column_block(18) == "Olon"
    who(134, 131, 166, berserk=True)
    assert f.row().get("due") is None and "Olon" in f.row()["why"], "nobody is dropped"


@test("the reading itself: DFHack's citizens are the fort's own, the rest guests; the berserk by their mood; unread: the citizens alone keep a lock")
def _():
    f = O.Well()
    WS = f.w.WS
    WS.CITIZENS_FN = None
    f.L.execute("""local WS, W = ...
      local function u(id, mood) return {id = id, mood = mood, pos = {x = id, y = 1, z = 166}} end
      local a, b, c = u(1, -1), u(2, 7), u(3, -1)
      WS.df = {mood_type = {Berserk = 7}, global = {cur_year = 0, cur_year_tick = 0}}
      WS.dfhack = {df2utf = function(s) return s end, units = {getPosition = function(x) return x.pos.x, 1, 166 end, getReadableName = function(x) return 'u' .. x.id end,
        getCitizens = function(own, mad) if not own and W.fail then error('x') end return own and {a} or {a, b, c} end}}""", WS, f.w)
    rows = [dict(r) for r in WS.everybody().values()]
    assert [(r["id"], bool(r["guest"]), r["berserk"], bool(r.get("yields"))) for r in rows] == [(1, False, False, False), (2, True, True, True), (3, True, False, False)], rows
    assert [r.id for r in WS.keepers().values()] == [1, 3]
    f.w.fail = True
    assert WS.everybody() is None and [r.id for r in WS.keepers().values()] == [1]


if __name__ == "__main__":
    finish()
