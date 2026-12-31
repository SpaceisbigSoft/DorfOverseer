"""Check saved blueprint preview geometry, evidence and offline CLI behavior."""

from hashlib import sha256
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory

from harness import finish, test, need_lua
from lua_modules_util import module_src

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "blueprint_preview.py"
FIXTURES = ROOT / "tests" / "fixtures" / "blueprints"
ROOM = FIXTURES / "good_small_room.json"
ROOM_BYTES = ROOM.read_bytes()
ROOM_DIGEST = sha256(ROOM_BYTES).hexdigest()
SITE = {"v": 1, "blueprint_sha256": ROOM_DIGEST, "fort": "Fixture fort", "save_epoch": "fixture-1",
        "source": "Saved survey", "observed_at": "2026-12-31", "join": [2, 0, 0],
        "covered": [{"x": 0, "y": 0, "z": 0, "w": 6, "h": 5}], "egress": [[5, 2, 0]]}


def load_preview():
    sys.path.insert(0, str(CLI.parent))
    prior_path, prior_flag = list(sys.path), sys.dont_write_bytecode
    try:
        import blueprint_preview
        assert sys.path == prior_path and sys.dont_write_bytecode == prior_flag
        assert Path(blueprint_preview.blueprint.__file__).resolve() == ROOT / "brain" / "blueprint.py"
        return blueprint_preview
    finally:
        sys.path.pop(0)


def run(folder, source, dest, site=None, script=CLI):
    cmd = [sys.executable, "-B", str(script), str(source), str(dest)]
    if site is not None:
        cmd.extend(["--site", str(site)])
    env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONPATH"}
    return subprocess.run(cmd, cwd=folder, env=env, capture_output=True, check=False)


@test("preview CLI runs from outside the repo and leaves existing output intact")
def _():
    with TemporaryDirectory() as folder:
        out = Path(folder) / "preview.html"
        result = run(folder, ROOM, out)
        assert result.returncode == 0, result.stderr
        page = out.read_text(encoding="utf-8")
        assert "Format valid · Site unchecked" in page and "Site ground unknown" in page
        assert "Coverage unknown" in page and "Declared egress unknown" in page
        before = out.read_bytes()
        result = run(folder, ROOM, out)
        assert result.returncode == 2 and b"Cannot write preview" in result.stderr
        assert out.read_bytes() == before and ROOM.read_bytes() == ROOM_BYTES
        assert list(Path(folder).iterdir()) == [out]


@test("preview finds the checker in a differently named checkout and can validate a tall hall")
def _():
    tall = ROOT / "brain" / "landmarks" / "great_hall_2.json"
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        clone = folder / "fort-tools-checkout"
        (clone / "tools").mkdir(parents=True)
        (clone / "brain").mkdir()
        script = clone / "tools" / CLI.name
        copyfile(CLI, script)
        for name in ("blueprint.py", "blueprint_halls.py", "util.py"):
            copyfile(ROOT / "brain" / name, clone / "brain" / name)
        for port in (CLI, script):
            out = folder / f"{port.parents[1].name}.html"
            result = run(folder, tall, out, script=port)
            assert result.returncode == 0, result.stderr
            assert "The Oval Dining Hall" in out.read_text(encoding="utf-8")


@test("preview uses the repository checker and matches the unrotated Lua 5.3 footprint and cost")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    preview = load_preview()
    lua = LuaRuntime(unpack_returned_tuples=True)
    translate = lua.execute("""
        local lsrc, bsrc = ...
        local layouts = setmetatable({}, {__index = _G})
        assert(load(lsrc, 'ai-layouts', 't', layouts))()
        local env = setmetatable({reqscript = function(name)
            assert(name == 'ai-layouts')
            return layouts
        end}, {__index = _G})
        assert(load(bsrc, 'ai-blueprints', 't', env))()
        return env.to_layouts
    """, module_src("ai-layouts.lua"), module_src("ai-blueprints.lua"))

    def lua_value(value):
        if isinstance(value, dict):
            return lua.table_from({key: lua_value(item) for key, item in value.items()})
        if isinstance(value, list):
            return lua.table_from([lua_value(item) for item in value])
        return value

    for source in sorted(FIXTURES.glob("good_*.json")):
        bp = json.loads(source.read_bytes())
        actual = preview.drawing(bp)
        translated = translate(lua_value(bp), 0)
        expected = {(x, y, translated.dz[level]) for level in range(1, len(translated.levels) + 1)
                    for x, column in translated.levels[level].footprint.items() for y in column.keys()}
        assert {tile.relative for tile in actual.tiles} == expected, source.name
        assert all(tile.glyph != "_" for tile in actual.tiles), source.name
        assert (0, 0, 0) in expected
        assert actual.estimate == dict(translated.cost.items()), source.name
    assert sum(tile.glyph == "#" for tile in preview.drawing(json.loads(ROOM_BYTES)).tiles) == 15


@test("preview refuses a one-tile shift onto declared egress at the same coverage")
def _():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        site = folder / "site.json"
        for shift, code in ((0, 0), (1, 1)):
            raw = json.dumps({**SITE, "join": [2 + shift, 0, 0]}).encode()
            site.write_bytes(raw)
            out = folder / f"shift{shift}.html"
            result = run(folder, ROOM, out, site)
            assert result.returncode == code, result.stderr
            page = out.read_text(encoding="utf-8")
            assert "25 of 25 footprint tiles covered" in page
            if shift:
                assert "Refused: footprint overlaps declared egress</strong> at (5, 2, 0)" in page
            else:
                assert "No overlap with declared egress" in page
            assert site.read_bytes() == raw and ROOM.read_bytes() == ROOM_BYTES


@test("preview intersects exact tiles and large rectangles and keeps unknown apart from zero")
def _():
    preview = load_preview()
    plan = preview.drawing(json.loads(ROOM_BYTES))
    fields = {k: v for k, v in SITE.items() if k not in ("covered", "egress")}
    unknown = preview.site_check(fields, ROOM_DIGEST, plan)
    empty = preview.site_check({**fields, "covered": [], "egress": []}, ROOM_DIGEST, plan)
    assert unknown.covered is unknown.overlap is None
    assert empty.covered == empty.overlap == set()
    assert "0 of 25 footprint tiles covered" in preview.render_plan(plan, empty)
    assert "Coverage unknown. Declared egress unknown." in preview.render_plan(plan, unknown)

    flat = [[x, y, 0] for x in range(6) for y in range(5)] + [[0, 0, -1]]
    points = preview.site_check({**SITE, "covered": flat}, ROOM_DIGEST, plan)
    huge = [{"x": -10**8, "y": -10**8, "z": 0, "w": 10**9, "h": 10**9}]
    rectangles = preview.site_check({**SITE, "covered": huge, "egress": [
        {"x": 5, "y": 2, "z": 0, "w": 1, "h": 1}
    ]}, ROOM_DIGEST, plan)
    assert len(points.covered) == 25 and points == rectangles
    assert preview.render_plan(plan, points) == preview.render_plan(plan, rectangles)


@test("preview binds evidence to exact input bytes and renders annotations as inert text")
def _():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source, site = folder / "room.json", folder / "site.json"
        out, stale = folder / "preview.html", folder / "stale.html"
        data = {**json.loads(ROOM_BYTES), "annotation": '<img src="bad"> & Urist',
                "action": {"type": "build_blueprint", "target": "action-sentinel"}}
        raw = json.dumps(data).encode()
        site_raw = json.dumps({**SITE, "blueprint_sha256": sha256(raw).hexdigest()}).encode()
        source.write_bytes(raw)
        site.write_bytes(site_raw)
        result = run(folder, source, out, site)
        assert result.returncode == 0, result.stderr
        page = out.read_text(encoding="utf-8")
        assert "&lt;img src=&quot;bad&quot;&gt; &amp; Urist" in page and "Intent unavailable" in page
        assert not any(mark in page for mark in ("<img", "<script", "action-sentinel"))
        assert source.read_bytes() == raw and site.read_bytes() == site_raw
        source.write_bytes(raw + b" ")
        result = run(folder, source, stale, site)
        assert result.returncode == 1, result.stderr
        page = stale.read_text(encoding="utf-8")
        assert "Saved site unavailable" in page and "different blueprint revision" in page and "Coverage unknown" in page
        assert source.read_bytes() == raw + b" " and site.read_bytes() == site_raw


if __name__ == "__main__":
    finish()
