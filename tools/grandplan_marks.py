r"""(0.109 u1) The marks of floor plans the AI must not repeat -> lua/ai-grandplan-marks.lua.

The owner wants forts of the AI's own making: his are there to show what is possible, never to be copied.
So each of their floor plans is seen from afar (how open each cell of a 24 x 24 net over it is, 0-9), and
lua/ai-grandplan.lua throws away any composition with a level too near one of these marks. A mark can't be
built from: no room, door, way or size is in it, and nothing but the likeness check reads the file.

    python tools/grandplan_marks.py <folder with the forts' .json.gz>       (tools/study_save.py wrote them)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
# fort file: [(level, x1, y1, x2, y2)]: the box round one floor's made tiles
FLOORS = {
    "G-volcano": [(z, 95, 160, 192, 236) for z in (128, 131, 132, 133)],
    "waterfallpyramid": [(95, 55, 38, 163, 145), (98, 55, 36, 163, 144), (99, 55, 36, 163, 146), (101, 60, 40, 158, 140),
                         (103, 80, 60, 138, 120)],
    "Obsidian-Fortress": [(84, 24, 121, 48, 145), (176, 1, 85, 68, 163), (177, 3, 96, 60, 152), (178, 2, 93, 52, 157),
                          (179, 0, 80, 60, 165), (180, 18, 85, 50, 158), (181, 0, 85, 54, 163), (182, 0, 110, 45, 160)],
}


def lua_part(name="ai-grandplan"):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.eval("setmetatable({}, {__index = _G})")
    lua.globals().SRC, lua.globals().ENV = (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8"), env
    lua.execute("assert(load(SRC, 'grandplan', 't', ENV))()")
    return lua, env


def open_tiles(fort, z, x1, y1, x2, y2) -> set:
    import study_forts as S
    keep = (S.FLOOR, S.UP, S.DOWN, S.UPDOWN, S.OPEN, S.RAMP, S.RTOP)
    out = set()
    for y in range(max(0, y1), min(fort.Y - 1, y2) + 1):
        for x in range(max(0, x1), min(fort.X - 1, x2) + 1):
            i = y * fort.X + x
            if fort.made[z][i] and fort.kind[z][i] in keep:
                out.add((x, y))
    # the largest part that hangs together (no stray shaft or canal beside it)
    best: set = set()
    left = set(out)
    while left:
        part, todo = set(), [left.pop()]
        while todo:
            x, y = todo.pop()
            part.add((x, y))
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n in left:
                    left.remove(n)
                    todo.append(n)
        best = max(best, part, key=len)
    return best


def marks(folder: Path) -> dict[str, str]:
    import study_forts as S
    lua, env = lua_part()
    of = lua.eval("function(G, xs) local s = {} for i = 1, #xs, 2 do s[(xs[i+1] + 256) * 1024 + xs[i] + 256] = true end "
                  "return table.concat(G.mark_of(s)) end")
    out, n = {}, 0
    for name, floors in FLOORS.items():
        fort = S.Fort.load(folder / f"{name}.json.gz")
        for z, *box in floors:
            t = open_tiles(fort, z, *box)
            mx, my = sum(x for x, _ in t) // len(t), sum(y for _, y in t) // len(t)
            n += 1
            out[f"m{n:02d}"] = of(env, lua.table_from([v - m for p in sorted(t) for v, m in zip(p, (mx, my))]))
    return out


def main() -> int:
    got = marks(Path(sys.argv[1]))
    lines = ["-- ai-grandplan-marks: floor plans the AI's own compositions must not come out like (tools/grandplan_marks.py).",
             "-- Each is a 24 x 24 net of 0-9, how open the ground is there. Read by ai-grandplan's likeness check alone:",
             "-- nothing is drawn, chosen or built from it.", "--@ module = true", "", "PART_VERSION = '0.108.1'", "", "MARKS = {"]
    lines += [f"    {k} = '{v}'," for k, v in got.items()] + ["}", ""]
    (ROOT / "lua" / "ai-grandplan-marks.lua").write_text("\n".join(lines), encoding="utf-8")
    print(len(got), "marks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
