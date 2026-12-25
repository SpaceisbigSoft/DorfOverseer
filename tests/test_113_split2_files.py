"""(0.113 split2) The eleven Lua files that stood at the size limit and brain/overseer.py, taken apart: room in each,
each hub loads the same from its file (as the game does), from its text with the parts handed over and from whole_src
(as the tests do), and neither half reads a file-scope local only the other has.

    python tests/test_113_split2_files.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import WHOLE, hub_src, whole_src  # noqa: E402
from test_112_split import LOAD as LOAD_112, _code, _top_locals  # noqa: E402

LOAD = LOAD_112.replace("__newindex =", "__concat = function() return 'x' end, __newindex =")   # (paths put together as a file loads)

LUA_DIR = ROOT / "lua"
# hub: (part, the table of locals handed on, some of the part's names, or None: a part of a bigger module)
SPLIT = {"ai-overseer-settings": ("ai-overseer-settings-presets", "SETTINGS_PART_LOCALS", ["for_ai", "apply_preset", "sanitize"]),
         "ai-feat-weres": ("ai-weres-vaults", "WERES_PART_LOCALS", ["build", "lock_watch", "report"]),
         "ai-camera": ("ai-camera-finds", "CAMERA_PART_LOCALS", ["find_slow", "build_tour", "step"]),
         "ai-labor": ("ai-labor-trim", "LABOR_PART_LOCALS", ["narrow", "trim", "gather_plants", "assign"]),
         "ai-feat-gates": ("ai-gatewatch-split", "GATEWATCH_PART_LOCALS", ["note_report", "resume", "judge"]),
         "ai-cavern-junctions": ("ai-cavern-junctions-walls", "JUNCTION_PART_LOCALS", ["hold_walls", "find", "gate_spot"]),
         "ai-threats": ("ai-threats-weather", "PART_LOCALS", None),
         "ai-waterworks-steps": ("ai-waterworks-report", "WATERWORKS_PART_LOCALS", None),
         "ai-bridge-actions-civic": ("ai-bridge-actions-stores", "ACTIONS_PART_LOCALS", None),
         "ai-builder-sites": ("ai-builder-sites-stairwell", "FLOORS_PART_LOCALS", None),
         "ai-builder-floors": ("ai-builder-floors-keep", "FLOORS_PART_LOCALS", None)}


def text(n):
    return (LUA_DIR / f"{n}.lua").read_text(encoding="utf-8")


@test("room: 6,000 bytes free in each file taken apart and in each part; 8,000 in overseer.py and its part")
def _():
    for hub, (part, _t, _f) in SPLIT.items():
        for n in (hub, part):
            assert (LUA_DIR / f"{n}.lua").stat().st_size <= 54_000, n
    for n in ("overseer", "overseer_presets"):
        assert (ROOT / "brain" / f"{n}.py").stat().st_size <= 60 * 1024 - 8_000, n


@test("load: from the file, from the text with its part and from whole_src the same names; the marks agree")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    version = re.search(r"^BRIDGE_VERSION = '([^']+)'", text("ai-bridge"), re.M).group(1)
    assert set(WHOLE) == {h for h, v in SPLIT.items() if v[2]}
    for hub, (part, tab, fns) in SPLIT.items():
        if not fns:
            continue
        for src in (hub_src(f"{hub}.lua"), whole_src(f"{hub}.lua")):
            L = LuaRuntime(unpack_returned_tuples=True)
            a, b, env = L.execute(LOAD, str(LUA_DIR / f"{hub}.lua"), src, hub)
            assert a == b, (hub, set(a.split()) ^ set(b.split()))
            for f in fns:
                assert f"{f}:function" in a.split(), (hub, f)
            given = re.search(rf"^{tab} = \{{(.*)\}}$", text(hub), re.M).group(1)
            for pair in given.split(", "):
                assert env[tab][pair.split(" = ")[0]] is not None, (hub, pair)
            assert env.PART_VERSIONS[part] == version, hub
            assert (env.PART_VERSION or env.PART_VERSIONS[hub]) == version, hub


@test("the parts of ai-threats, ai-waterworks, ai-builder and ai-bridge stand in their module's list, after what they use")
def _():
    for mod, line, first, then in (("ai-threats", "PARTS", "weather", "survey"), ("ai-waterworks", "PARTS", "steps", "report"),
                                   ("ai-builder", "PARTS", "sites", "sites-stairwell"), ("ai-builder", "PARTS", "floors", "floors-keep"),
                                   ("ai-bridge", "BRIDGE_PARTS", "ai-bridge-actions-civic", "ai-bridge-actions-stores")):
        listed = re.findall(r"'([\w-]+)'", re.search(rf"^{line} = \{{(.*?)\}}", text(mod), re.M | re.S).group(1))
        assert listed.index(first) + 1 == listed.index(then), (mod, first, then)


@test("locals: neither half reads a file-scope local only the other has")
def _():
    for hub, (part, tab, _f) in SPLIT.items():
        h, p = text(hub), text(part)
        for mine, other in ((h, p), (p, h)):
            code = "\n".join(l for l in _code(mine).split("\n") if tab not in l)
            for name in _top_locals(other) - _top_locals(mine) - {"part_path"}:
                hits = [l.strip() for l in code.split("\n") if re.search(rf"(?<![\w.:]){name}\b(?!\s*=[^=])", l)]
                hits = [l for l in hits if not re.search(rf"\blocal (?:function )?(?:\w+, )*{name}\b", mine)]
                assert not hits, (hub, name, hits[:2])


@test("overseer: a patch of a name there reaches the presets' part, its own functions too")
def _():
    sys.path.insert(0, str(ROOT / "brain"))
    import overseer
    import overseer_presets
    assert overseer_presets._ov is overseer
    old = overseer.load_json, overseer.fort_run
    try:
        overseer.load_json = lambda *_a: {"W#3": {"name": "Monastery", "run": "r1"}}
        assert overseer.fort_run("W#3") == "r1"
        assert overseer.preset_due("W#3", "Monastery", None) == "the save shows no preset"
    finally:
        overseer.load_json, overseer.fort_run = old


if __name__ == "__main__":
    finish()
