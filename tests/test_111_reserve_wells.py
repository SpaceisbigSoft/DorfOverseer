"""(0.111 reserve) Fort B, spring 254: three wells set round the AI's own bucket cistern, taken for a pool; its water went to
2/7 and none of the four ever gave any.
    python tests/test_111_reserve_wells.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_builder as T  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402


def zones(*boxes):
    T.LUA.execute("""local list = ...; df = df or {}; df.global = df.global or {}; df.global.world = df.global.world or {}
      df.civzone_type = df.civzone_type or {}; df.civzone_type.Pond = df.civzone_type.Pond or 5
      df.global.world.buildings = df.global.world.buildings or {}; local b = df.global.world.buildings
      b.other = b.other or {}; b.other.ANY_ZONE = {}
      for _, z in ipairs(list) do table.insert(b.other.ANY_ZONE, {type = df.civzone_type.Pond, name = 'AI winter cistern',
        x1 = z[1], y1 = z[2], x2 = z[1], y2 = z[2], z = z[3]}) end""",
                  T.LUA.table_from([T.LUA.table_from(list(b)) for b in boxes]))


@test("water round the AI's own bucket cistern is no shore for a well; a pool without such a zone is")
def _():
    T.W.reset()
    T.pond()
    zones()
    assert T.well(dry=True).ok
    zones((71, 49, 80))
    r = T.well(dry=True)
    assert not r.ok, (r.x, r.y)
    zones((71, 49, 70))
    assert T.well(dry=True).ok, "a cistern on another level"
    zones()


@test("who is below: the fort's own alone when asked so; the lake's fish are not")
def _():
    T.LUA.execute("""df.global.world.units = {active = {{pos = {x = 1, y = 1, z = 5}, own = true}, {pos = {x = 1, y = 1, z = 5}}}}
      dfhack.units = dfhack.units or {}; dfhack.units.isDead = function() return false end
      OLDC = dfhack.units.isCitizen; dfhack.units.isCitizen = function(u) return u.own == true end""")
    here = T.LUA.table_from([T.LUA.table_from({"x": 1, "y": 1})])
    assert T.B.units_on_tiles(here, 5) == 2 and T.B.units_on_tiles(here, 5, True) == 1
    T.LUA.execute("dfhack.units.isCitizen = OLDC")


if __name__ == "__main__":
    finish()
