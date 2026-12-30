"""(0.120, wave 3) A first farm where the usual level finds none, on volcano1's real ground.

    python tests/test_120_farm_last.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402

from pathlib import Path  # noqa: E402


LAND = Path(__file__).parent / "fixtures" / "f120" / "volcano1.embark.json.gz"
GARDEN = (162, 126, 175, 173)
DEEP = (142, 126, 174, 172)


def cut(E, x, y, zt, zb):
    for z in range(zb, zt + 1):
        shape = "STAIR_DOWN" if z == zt else "STAIR_UP" if z == zb else "STAIR_UPDOWN"
        E.W.set(x, y, z, shape, E.lua.table_from({"hidden": False}))


def embark(stair):
    E = EW.Embark(str(LAND))
    cut(E, *stair)
    x, y, zt, _ = stair
    for u in list(E.W.units.values())[3:7]:
        u.pos = E.lua.table_from({"x": x, "y": y, "z": zt})
    return E


def ask(E, **more):
    r = E.act("farm_plots", tiles=60, dig=True, underground=True, **more)
    return r[0] if isinstance(r, tuple) else r


def farm_level(r):
    assert r["ok"], r
    level = r["level"]
    assert level["ok"], r
    return level


def projects(E):
    saved = E.mod("ai-builder").load_projects()
    return EW.plain(saved[0] if isinstance(saved, tuple) else saved)["list"]


def cell_tiles(project, layer):
    anchor = project["anchor"]
    for cell in project["cells"][layer]:
        text = cell["text"]
        w, h = 1, 1
        if "(" in text:
            w, h = map(int, text[text.index("(") + 1:-1].split("x"))
        ax, ay = anchor["x"] + cell["x"], anchor["y"] + cell["y"]
        for x in range(ax, ax + w):
            for y in range(ay, ay + h):
                yield x, y, project["z"]


def keep_deep_soil(E):
    E.mod("ai-shafts")
    B = E.mod("ai-builder")
    B.add_work_boxes = E.lua.eval("""
        function(real)
            return function(boxes, ...)
                local result = real(boxes, ...)
                for z = 160, 173 do
                    boxes[#boxes + 1] = {
                        x1 = 120, y1 = 96, x2 = 170, y2 = 122, z = z,
                        shaft_kept = 's9', why = 'kept for a second staircase',
                    }
                end
                return result
            end
        end
    """)(B.add_work_boxes)


@test("Garden finds at least 30 farm tiles down a hall")
def _():
    level = farm_level(ask(embark(GARDEN)))
    assert level["summary"]["farm_tiles"] >= 30, level

    r = ask(embark(GARDEN), last=False)
    assert not r["ok"] and "no free soil" in r["error"], r


@test("Deep finds farm soil within the elevation limit")
def _():
    level = farm_level(ask(embark(DEEP), max_elev=173))
    assert level["summary"]["farm_tiles"] >= 9, level
    assert level["elevation"] <= 173, level

    r = ask(embark(DEEP), max_elev=173, last=False)
    assert not r["ok"] and "no free soil" in r["error"], r


@test("the saved farm plots dig out safely and connect to the fort")
def _():
    E = embark(GARDEN)
    level = farm_level(ask(E))
    project = next(p for p in projects(E) if p["id"] == level["project_id"])
    plots = set(cell_tiles(project, "build"))
    assert len(plots) == level["summary"]["farm_tiles"] > 0, project

    dug = list(cell_tiles(project, "dig"))
    sx, sy, top, _ = GARDEN
    dug.extend((sx, sy, z) for z in range(project["z"], top + 1))

    def dig_state():
        return tuple(E.W.peek(x, y, z).shape for x, y, z in dug)

    previous = dig_state()
    for _ in range(40):
        E.work()
        current = dig_state()
        if current == previous:
            break
        previous = current

    home = E.W.home()
    for x, y, z in sorted(plots):
        tile = E.W.peek(x, y, z)
        assert tile.shape == "FLOOR" and tile.mat == "SOIL", (x, y, z, tile)
        assert E.W.group(x, y, z) == home, (x, y, z)
    assert E.danger() == []


@test("fresh Garden embarks choose the same stair, elevation and tile count")
def _():
    results = []
    for _ in range(2):
        level = farm_level(ask(embark(GARDEN)))
        results.append((
            EW.plain(level["stair"]),
            level["elevation"],
            level["summary"]["farm_tiles"],
        ))
    assert results[0] == results[1], results


@test("kept ground for a second stair gives way to the first farm")
def _():
    E = embark(DEEP)
    keep_deep_soil(E)
    level = farm_level(ask(E, max_elev=173))
    assert "second stair" in (level.get("gave_way") or ""), level

    E = embark(DEEP)
    keep_deep_soil(E)
    E.mod("ai-builder").fort_has_field = E.lua.eval("function() return true end")
    r = ask(E, max_elev=173)
    assert not r["ok"], r


if __name__ == "__main__":
    sys.exit(finish())
