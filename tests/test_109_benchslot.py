"""(0.109) The bench's test slot (brain/scenario_slot.py): a checkout that plays in a resting fort's game
without changing the fort's folder or the game's script-paths.txt. No game: the whole run over
test_106_scenario's fake one, and the in-game line over a fake DFHack.

    python tests/test_109_benchslot.py
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import scenario_bench as SB  # noqa: E402
import scenario_slot as SS  # noqa: E402
import test_106_scenario as T6  # noqa: E402
from util import folder_lock  # noqa: E402


class World(T6.World):
    """The fake slot made a test slot: the game's script paths name a fort's folder beside it."""

    def __init__(self, flag=True, sticks=False, lost=False, **kw):
        super().__init__(**kw)
        self.fort, self.sticks, self.lost, self.asked = self.dir / "DF-AI-D", sticks, lost, []
        for d in (self.fort / "lua", self.slot / "lua"):
            d.mkdir(parents=True)
            (d / "ai-bridge.lua").write_text("--")
        (self.fort / "logs").mkdir()
        self.paths = self.game / "dfhack-config" / "script-paths.txt"
        self.paths.parent.mkdir()
        self.paths.write_text(f"# scripts\n+{self.fort / 'lua'}\n")
        self.found = self.fort / "lua"
        cfg = json.loads((self.slot / "config.json").read_text())
        (self.slot / "config.json").write_text(json.dumps({**cfg, **({"bench_slot": True} if flag else {})}))

    def run_json(self, *args, timeout=None):
        if args[0] == "lua":
            self.asked.append((args[2:], self.loaded, folder_lock(self.fort / "logs") is None))
            if len(args) > 2 and not self.sticks:
                self.found = Path(args[2])
            elif self.lost:
                self.found = self.fort / "lua"
            return {"ok": True, "found": (self.found / "ai-bridge.lua").as_posix()}
        return super().run_json(*args, timeout=timeout)

    def files(self):
        return {p: p.read_bytes() for d in (self.fort, self.game / "dfhack-config") for p in d.rglob("*")
                if p.is_file() and p.name != "keeper.lock"}


@test("a test slot: the game pointed at its lua before the save is loaded, checked after; the fort's lock held, its files as before")
def _():
    with World() as w:
        before = w.files()
        r, _slot = w.run()
        assert r["outcome"] == "pass" and not r.get("trouble"), (r["reasons"], r.get("traceback"))
        lua = str(w.slot.resolve() / "lua")
        assert w.asked[0] == ((lua,), None, True), w.asked
        assert w.asked[1][0] == () and w.asked[1][1] == Path(r["copy"]).name and w.asked[1][2], w.asked
        assert r["lua"] == lua and r["borrowed_from"] == str(w.fort.resolve())
        assert w.files() == before
        lock = folder_lock(w.fort / "logs")                # let go
        assert lock is not None
        lock.close()


@test("the fort's lua still found (same version number or not): void, and no save loaded; lost after the load: nothing staged")
def _():
    with World(sticks=True) as w:
        r, _slot = w.run()
        assert r["outcome"] == "void" and "DF-AI-D" in r["reasons"][0], r["reasons"]
        assert w.loaded is None and r["game_closed"] is True
    with World(lost=True) as w:
        r, _slot = w.run()
        assert r["outcome"] == "void" and "DF-AI-D" in r["reasons"][0], r["reasons"]
        assert getattr(w, "staged_in", None) is None and w.site is None and r["source_untouched"] is True


@test("the fort's keeper at work, or the game's scripts naming no fort: void before the game is started")
def _():
    with World() as w:
        lock = folder_lock(w.fort / "logs")
        r, _slot = w.run()
        assert r["outcome"] == "void" and "own keeper" in r["reasons"][0] and w.cmds == [], r["reasons"]
        lock.close()
    with World() as w:
        w.paths.write_text("# nothing\n")
        r, _slot = w.run()
        assert r["outcome"] == "void" and "names none" in r["reasons"][0] and w.cmds == [], r["reasons"]


@test("a slot that is no test slot in a game that loads another folder's lua: void; its own folder's: as ever, no question more")
def _():
    with World(flag=False) as w:
        r, _slot = w.run()
        assert r["outcome"] == "void" and "make-slot" in r["reasons"][0] and w.cmds == [], r["reasons"]
        w.paths.write_text(f"+{w.slot / 'lua'}\n")
        r, _slot = w.run()
        assert r["outcome"] == "pass" and w.asked == [], r["reasons"]


@contextlib.contextmanager
def folders():
    d = Path(tempfile.mkdtemp(prefix="dfai-slot-"))
    try:
        fort, new, game = d / "DF-AI-D", d / "DFBench", d / "DF-D"
        for p in (fort / "lua", new, game / "prefs", game / "dfhack-config"):
            p.mkdir(parents=True)
        (fort / "lua" / "ai-bridge.lua").write_text("--")
        (game / "prefs" / "portable.txt").write_text("")
        (game / "dfhack-config" / "script-paths.txt").write_text(f"+{fort / 'lua'}\n")
        (fort / "config.json").write_text(json.dumps({
            "dfhack_run": "x.exe", "dfhack_port": 5003, "df_launch": str(game / "Dwarf Fortress.exe"),
            "api_key": "secret", "strategist_backend": "api"}))
        yield fort, new, game
    finally:
        shutil.rmtree(d, True)


@test("make-slot: only the game's keys are copied, never a secret; a second time, a fort's name or a wrong game is refused")
def _():
    with folders() as (fort, new, game):
        theirs = (fort / "config.json").read_bytes()
        assert SS.make(fort, new) is None
        text = (new / "config.json").read_text()
        cfg = json.loads(text)
        assert cfg["dfhack_port"] == 5003 and cfg["bench_slot"] is True and cfg["ruler_mode"] == "off"
        assert "secret" not in text and "strategist_backend" not in cfg
        assert sorted(p.name for p in new.iterdir()) == ["config.json", "logs"] and (fort / "config.json").read_bytes() == theirs
        assert "nothing is overwritten" in SS.make(fort, new) and (new / "config.json").read_text() == text
        other = new.parent / "DF-AI-T"
        other.mkdir()
        assert "named like a fort" in SS.make(fort, other)
        fresh = new.parent / "fresh"
        fresh.mkdir()
        (game / "dfhack-config" / "script-paths.txt").write_text("+/elsewhere/lua\n")
        assert "script-paths.txt names" in SS.make(fort, fresh)
        (game / "prefs" / "portable.txt").unlink()
        assert "portable" in SS.make(fort, fresh)
        assert not list(other.iterdir()) and not list(fresh.iterdir())


@test("make-slot on the command line refuses with exit code 3")
def _():
    with folders() as (fort, new, _game):
        root, SB.ROOT = SB.ROOT, new
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                assert SB.main(["make-slot", "--from", str(fort)]) == 0
                assert SB.main(["make-slot", "--from", str(fort)]) == 3
            assert "Refused" in out.getvalue()
        finally:
            SB.ROOT = root


@test("the line run in the game: the other AI folder out, ours first, DFHack's own kept; without a folder it only looks")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    assert '"' not in SS.SWAP and "\n" not in SS.SWAP
    lua = LuaRuntime(unpack_returned_tuples=True)
    said = []
    lua.globals().print = said.append
    run = lua.execute(r"""
        FILES = {['C:\\Docs\\DF-AI-D\\lua/ai-bridge.lua'] = true, ['C:\\Docs\\DFBench\\lua/ai-bridge.lua'] = true}
        BEFORE, AFTER = {'C:\\Docs\\DF-AI-D\\lua', 'C:\\mine'}, {}
        local function all() local o = {} for _, p in ipairs(BEFORE) do o[#o + 1] = p end
            o[#o + 1] = 'hack/scripts' for _, p in ipairs(AFTER) do o[#o + 1] = p end return o end
        dfhack = {filesystem = {isfile = function(p) return FILES[p] or false end}, internal = {
            getScriptPaths = all,
            removeScriptPath = function(p) for i, q in ipairs(BEFORE) do if q == p then table.remove(BEFORE, i) return true end end return false end,
            addScriptPath = function(p, before) table.insert(before and BEFORE or AFTER, p) return true end},
            findScript = function(n) for _, p in ipairs(all()) do if FILES[p .. '/' .. n .. '.lua'] then return p .. '/' .. n .. '.lua' end end end}
        function require() return {encode = function(t) return t.found .. '|' .. table.concat(t.removed, ',') end} end
        return function(code, ...) return assert(load(code))(...) end""")
    run(SS.SWAP)
    assert said[-1] == r"C:\Docs\DF-AI-D\lua/ai-bridge.lua|", said
    run(SS.SWAP, r"C:\Docs\DFBench\lua")
    assert said[-1] == r"C:\Docs\DFBench\lua/ai-bridge.lua|C:\Docs\DF-AI-D\lua", said
    run(SS.SWAP, r"C:\Docs\DFBench\lua")
    assert said[-1] == r"C:\Docs\DFBench\lua/ai-bridge.lua|", said
    assert list(lua.globals().BEFORE.values())[0] == r"C:\mine"


if __name__ == "__main__":
    finish()
