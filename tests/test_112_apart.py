"""0.112: no way up out of a cavern stays open for months (fort B, 257-258), and who goes where when a beast nobody can
fight comes up all the same.

    python tests/test_112_apart.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_army as PA  # noqa: E402
import planner_shelter as PS  # noqa: E402
import test_106_caverns as C6  # noqa: E402
import test_112_mend_log as ML  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

LUA = ROOT / "lua"
NAMES = ("ai-well-safety", "ai-cavern-feet", "ai-cavern-ways", "ai-stair-plug", "ai-cavern-lids")


class Well:
    """B's cavern well 18: its shaft x135 y131 (z143-165), its stairs x134 y131 down to z143, the cavern floor at z137."""

    def __init__(self, rock=(), gallery=False, phase="done"):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.L = L = LuaRuntime(unpack_returned_tuples=True)
        self.w = w = L.execute(C6.WORLD, C6.T(L, {n: C6.lua_src(f"{n}.lua") for n in NAMES}))
        L.execute("""local W = ...
          W.digs, W.P = {}, 0
          local old = W.B.quickfort_apply
          W.B.quickfort_apply = function(mode, cells, z, x, y, cmd, dry)
              if mode == 'dig' and dry ~= true then W.digs[#W.digs + 1] = {x = x, y = y, z = z, key = cells[1].text} end
              return old(mode, cells, z, x, y, cmd, dry)
          end""", w)
        for z in range(143, 167):
            self.tile(134, 131, z, "STAIR_UPDOWN" if z > 143 else "STAIR_UP", 1)
            self.tile(135, 131, z, "EMPTY", 0)
        for x in range(120, 150):                                   # the cavern: its floor at z137, air to z142
            for y in range(120, 145):
                if x < 133 or x > 134 or y < 128 or y > 134:         # (a pillar of rock under the well's stairs)
                    self.tile(x, y, 137, "FLOOR", 5, True)
        for x, y in rock:
            self.tile(x, y, 143, "FLOOR", 1)
        p = {"id": 18, "kind": "well", "phase": phase, "z": 166, "anchor": {"x": 135, "y": 131}, "shaft": list(range(165, 142, -1)),
             "open_shaft": True, "shaft_stairs": [{"x": 134, "y": 131, "z": z} for z in range(166, 142, -1)]}
        if gallery:                                                 # (east to west: the fort's end first)
            p["gallery"] = [{"x": x, "y": 131} for x in range(127, 134)]
            p["fort_door"] = {"x": 127, "y": 131, "z": 166, "kind": "door"}
            for x in range(126, 134):
                self.tile(x, 131, 166, "FLOOR", 1)
        w.list = C6.T(L, [p])

    def tile(self, x, y, z, shape, group, cave=False, **more):
        self.w.set(x, y, z, shape, cave, C6.T(self.L, more))
        self.w.groups[self.w.k(x, y, z)] = group

    def at(self, *who):
        self.w.cits = C6.T(self.L, [{"id": 1 + i, "name": n, "x": x, "y": y, "z": z} for i, (n, x, y, z) in enumerate(who)])

    def job(self, key, worker=None):
        row = self.L.eval("function(w) local r = {id = 41, suspended = false, worker = w} r.set = function(v) r.suspended = v end return r end")(worker)
        self.w.jobs[key] = row
        return row

    def data(self):
        return self.w.B.load_projects()

    def dig(self):
        """What was ordered dug is dug."""
        shape = {"d": "FLOOR", "j": "STAIR_DOWN", "i": "STAIR_UPDOWN", "u": "STAIR_UP"}
        for g in self.w.digs.values():
            if g.key[0] == "d":
                self.tile(g.x, g.y, g.z, "FLOOR", 1)
            else:
                self.tile(g.x, g.y, g.z, shape[g.key[0]], 5)
        return [(g.x, g.y, g.z, g.key[0]) for g in self.w.digs.values()]

    def wall(self, key):
        x, y, z = (int(v) for v in key.split(","))
        self.w.bld[key] = None
        self.tile(x, y, z, "WALL", 0, material="CONSTRUCTION")


def rescued(**kw):
    """The stair to Fikod dug, he is up."""
    f = Well(**kw)
    f.at(("Fikod", 131, 135, 137))
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert r.ok, r.error
    return f, f.dig()


@test("(lua) the stair to a stranded dwarf leaves the well by one corridor tile in rock; the wall is ordered there once he is up, "
      "Alu alive in another cavern and the caverns sealed or not; no wall on the cavern floor")
def _():
    f, digs = rescued()
    assert digs[0][2:] == (143, "d") and digs[1][2:] == (143, "j") and digs[-1][2:] == (137, "u"), digs
    px, py, _z, _k = digs[0]
    assert abs(px - 134) + abs(py - 131) == 1 and (px, py) != (135, 131) and abs(digs[1][0] - 134) + abs(digs[1][1] - 131) == 2, digs
    w, key = f.w, f"{px},{py},143"
    w.beasts = C6.T(f.L, [{"name": "Alu", "cavern": True, "x": 278, "y": 262, "z": 117}])
    w.sealed = C6.T(f.L, {"all caverns": {"ids": []}})
    assert w.F.step(f.data(), False) is None, "he is still down there"
    assert any("Fikod is still beyond it" in str(r.why) for r in w.F.report(f.data()).values())
    f.at(("Fikod", 100, 100, 166))
    assert "feet" in list(w.WS.report().todo.values())
    r = w.F.step(f.data(), False)
    assert r.stage == "plug" and r.placed == 1 and list(w.placed.values()) == [key], (dict(r), list(w.placed.values()))
    f.wall(key)
    assert w.F.step(f.data(), False) is None and list(w.placed.values()) == [key]
    rows = [dict(r) for r in w.F.report(f.data()).values()]
    assert rows and all(r["closed"] for r in rows), rows
    top = digs[1]
    assert w.F.capped(top[0], top[1], top[2], f.data()) is True, "the cavern way's own rules count the stair as shut"


@test("(lua) the last look counts everyone: a child in the well's column, a madman on a far cavern tile, one on the stair; the job is held "
      "while the wall is being built, let go after; not while the AI is halted")
def _():
    f, digs = rescued()
    key = "{},{},{}".format(*digs[0][:3])
    for who in (("Likot, Dwarven Child", 135, 131, 150), ("Onul, mad", 121, 144, 137), ("Fikod", *digs[2][:3]), ("Momuz", *digs[0][:3])):
        f.at(who)
        assert f.w.F.step(f.data(), False) is None and not list(f.w.placed.values()), who
    f.at()
    f.w.F.step(f.data(), False)
    job = f.job(key)
    f.w.F.watch(f.data())
    assert job.suspended is False
    f.at(("Momuz, his mason, on the wrong side", *digs[1][:3]))
    f.w.F.watch(f.data())
    assert job.suspended is True
    f.at()
    f.w.halted = True
    f.w.F.watch(f.data())
    assert job.suspended is True
    f.w.halted = False
    f.w.F.watch(f.data())
    assert job.suspended is False


@test("(lua) somebody shut in all the same: the wall comes down at once; somebody stranded below months later: down with it and the hatch "
      "opened, then built again")
def _():
    f, digs = rescued()
    key = "{},{},{}".format(*digs[0][:3])
    f.at()
    f.w.F.step(f.data(), False)
    f.wall(key)
    f.at(("Momuz", *digs[1][:3]))
    f.w.F.watch(f.data())
    f.w.F.watch(f.data())
    assert list(f.w.removed.values()) == [key], "once a day, no more"
    f.tile(*digs[0][:3], "FLOOR", 1)
    f.at()
    f.w.F.watch(f.data())
    assert f.w.F.step(f.data(), False).stage == "plug"
    f.wall(key)
    f.w.now += 100 * 1200
    top = digs[1]
    hatch = C6.T(f.L, {"type": "Hatch", "id": 1458, "built": True, "locked": True})
    f.w.bld[f"{top[0]},{top[1]},143"] = hatch
    f.w.list[1].rescue.hatch = C6.T(f.L, {"x": top[0], "y": top[1], "z": 143})
    f.at(("Stinthad", 131, 135, 137))
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert r.ok and list(f.w.removed.values()) == [key, key] and hatch.locked is False, dict(r)
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert not r.ok and r.digging, "asked again while it comes down"


@test("(lua) a corridor tile with a way round it is none: another side, or the plain stair as before; switched off: as before")
def _():
    f, digs = rescued(rock=[(132, 132), (133, 130)])                 # (west and what touches it are open)
    assert digs[0][3] == "d" and (digs[0][0], digs[0][1]) in ((134, 130), (134, 132)), digs
    f, digs = rescued(rock=[(133, 130), (133, 132), (135, 130), (135, 132)])
    assert all(d[3] != "d" for d in digs) and f.w.list[1].rescue.plug is None, digs
    f = Well()
    f.w.C.set_switches(C6.T(f.L, {"plug": False}), False)
    f.at(("Fikod", 131, 135, 137))
    assert f.w.WS.rescue(131, 135, 137, 18, False).ok and all(d[3] != "d" for d in f.dig())


@test("(lua) a well given up: the wall in its gallery behind the door; one in use keeps its water")
def _():
    f = Well(gallery=True, phase="cancelled")
    f.at()
    r = f.w.F.step(f.data(), False)
    assert r.stage == "plug" and list(f.w.placed.values()) == ["128,131,166"], dict(r)
    f.wall("128,131,166")
    f.w.list[1].phase = "dig"                                        # (taken up again: its water is wanted)
    f.w.F.watch(f.data())
    assert list(f.w.removed.values()) == ["128,131,166"]


@test("(lua) a well in use keeps its water; caverns_plug_wells_on: its gallery is walled while a great beast in its cavern keeps the shaft "
      "shut, and opened after; never with somebody at the well")
def _():
    f = Well(gallery=True)
    f.at()
    f.w.list[1].shaft_gate = C6.T(f.L, {"layer_guard": True})
    assert f.w.F.step(f.data(), False) is None and not list(f.w.placed.values())
    f.w.C.set_switches(C6.T(f.L, {"plugwells": True}), False)
    f.at(("Ushat, drinking", 132, 131, 166))
    assert f.w.F.step(f.data(), False) is None
    f.at()
    assert f.w.F.step(f.data(), False).stage == "plug"
    f.wall("128,131,166")
    f.w.F.watch(f.data())
    assert not list(f.w.removed.values())
    f.w.list[1].shaft_gate.layer_guard = None                        # (Smoxspu is dead)
    f.w.F.watch(f.data())
    assert list(f.w.removed.values()) == ["128,131,166"]


# --- 28 Slate to 2 Felsite 258: Smoxspu comes up all the same ---

def inside(beast=None, squads=None, z=141):
    """The day after: it is in the fort, at the stair (x134 y131), z141."""
    b = dict(beast or ML.BEAST, pos={"x": 134, "y": 131, "z": z}, layer="upper_levels", inside=True)
    s = ML.fort(b)
    s["entrances"] = {"intruders_inside": [16696], "entrances": []}
    s["shelter_plan"]["barracks"] = [{"x": 130, "y": 128, "z": 141, "walkable": True, "squads": [192, 200, 203, 214, 215]},
                                     {"x": 124, "y": 164, "z": 168, "walkable": True, "squads": []}]
    if squads:
        s["military"]["squads"] = squads
    return s


def orders(s, **cfg):
    from planner_military_threats import _no_melee_beasts
    p, notes = [], []
    th = {t["id"]: t for t in s["others_on_map"]["threats"]}
    _no_melee_beasts(s, Memory(), {**PLANNER_CONFIG, **cfg}, th, set(th), s["military"]["squads"], p, notes)
    return p, notes


@test("the squads wait in a barracks it is not near, though theirs is beside it, and don't change while it is far; near all of them: the farthest")
def _():
    s = inside()
    spot = PS.squad_station_spot(s, PLANNER_CONFIG)
    assert (spot["kind"], spot["z"]) == ("barracks", 168), spot
    for q in s["military"]["squads"]:
        q["stationed"] = {"x": 124, "y": 164, "z": 168}
    s["others_on_map"]["threats"][0]["pos"]["z"] = 157                 # (it climbs; both are far: they stay)
    assert PS.squad_station_spot(s, PLANNER_CONFIG)["z"] == 168
    s["others_on_map"]["threats"][0]["pos"].update(x=126, y=160, z=165)
    assert PS.squad_station_spot(s, PLANNER_CONFIG)["z"] == 141, "it is at theirs now: the other one"
    s["shelter_plan"]["barracks"][0].update(x=120, y=150, z=165)
    assert PS.squad_station_spot(s, PLANNER_CONFIG)["z"] == 168 or PS.squad_station_spot(s, PLANNER_CONFIG)["z"] == 165


@test("crossbows, however strong, don't stand in the open before its dust: no choke, no kill order, one on it called back; before webs they do")
def _():
    strong = [ML.squad(200, 9000.0, 9000.0), ML.squad(203, 129.3)]
    p, notes = orders(inside(squads=strong))
    assert not [x for x in p if x.action["type"] == "squad_station" or x.action.get("kill")], [x.action for x in p]
    assert any("no fortification stands between" in n for n in notes), notes
    on = [dict(strong[0], ai_orders=1, orders=1, kill_ids=[16696])]
    p, _n = orders(inside(squads=on))
    assert [x.action for x in p if x.action["type"] == "squad_orders"] == [{"type": "squad_orders", "squad_id": 200, "clear": True}], [x.action for x in p]
    webs = {k: v for k, v in ML.BEAST.items() if k not in ("breath", "breath_fx")}
    webs["breath"] = ["web"]
    s = inside(webs, strong)
    s["shelter_plan"]["current"] = {"levels": [150]}
    p, _n = orders(s)
    assert [x.action["squad_id"] for x in p if x.action["type"] == "squad_station"] == [200], [x.action for x in p]
    p, _n = orders(inside(squads=strong), post_off_breath_on=False)
    assert [x for x in p if x.action["type"] == "squad_station" or x.action.get("kill")], "switched off: as before"


@test("the whole evening through the hiding rule: at the alarm, inside, on their level: nobody is ever sent within 25 tiles of it")
def _():
    for pos in ((150, 110, 133), (134, 131, 139), (134, 131, 141), (134, 131, 153), (128, 158, 166)):
        s = inside()
        s["others_on_map"]["threats"][0]["pos"] = dict(zip("xyz", pos))
        p, _n = ML.shelter(s)
        for x in p:
            at = x.action.get("station")
            assert at, x.action
            assert max(abs(at["x"] - pos[0]), abs(at["y"] - pos[1])) + 3 * abs(at["z"] - pos[2]) >= 25, (pos, at)


if __name__ == "__main__":
    finish()
