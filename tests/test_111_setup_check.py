"""(0.111 setup) From nothing to a running fort: brain/setup_check.py on a made-up PC, step by step as a newcomer does it;
and the whole brain readable by Python 3.10, which the guide promises.

    python tests/test_111_setup_check.py
"""

from __future__ import annotations

import io
import json
import os
import shutil
import socket
import sys
import tempfile
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import dfhack  # noqa: E402
import setup_check as C  # noqa: E402

test = make_test()


class Pc:
    """Steam in one library, the game and DFHack in another, this project in Documents."""

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dfai-new-"))
        self.steam, self.lib = self.dir / "Steam", self.dir / "Games"
        (self.steam / "steamapps").mkdir(parents=True)
        (self.steam / "steamapps" / "libraryfolders.vdf").write_text(
            '"libraryfolders" { "0" { "path" "%s" } "1" { "path" "%s" } }' % tuple(str(p).replace("\\", "\\\\") for p in (self.steam, self.lib)))
        self.game = self.lib / "steamapps" / "common" / "Dwarf Fortress"
        self.hack = self.lib / "steamapps" / "common" / "DFHack" / "hack"
        self.root = self.dir / "Documents" / "DF-AI"
        (self.root / "lua").mkdir(parents=True)
        (self.root / "lua" / "ai-bridge.lua").write_text("BRIDGE_VERSION = 'x'")
        shutil.copy2(ROOT / "config.example.json", self.root)
        return self

    def __exit__(self, *a):
        shutil.rmtree(self.dir, ignore_errors=True)

    def install(self, version="53.17"):
        self.game.mkdir(parents=True, exist_ok=True)
        (self.game / C.EXE).write_text("")
        (self.game / "release notes.txt").write_text(f"Release notes for {version} (some day)")

    def install_dfhack(self):
        self.hack.mkdir(parents=True, exist_ok=True)
        (self.hack / C.RUN).write_text("")
        (self.hack / "symbols.xml").write_text("<symbol-table name='v0.00.00 win64 LOCAL'/><symbol-table name='v0.53.17 win64 STEAM'/>")

    def look(self, write=False, game=None):
        rows = C.Check(self.root, [self.steam], game, write).run()
        said: list = []
        code = C.words(rows, said.append)
        return code, [t for lv, t in rows if lv == C.DO], "\n".join(said)


def answers(f):
    real = dfhack.DFHack.run
    dfhack.DFHack.run = f
    return lambda: setattr(dfhack.DFHack, "run", real)


@test("nothing installed, then the game, then DFHack: each time the next thing to do; --write makes config.json and the script line, and only once")
def _():
    with Pc() as pc:
        code, todo, _ = pc.look()
        assert code == 1 and "No Dwarf Fortress was found" in todo[0], todo
        pc.install()
        assert "no DFHack was found" in pc.look()[1][0]
        pc.install_dfhack()
        code, todo, _ = pc.look()
        assert "Run this again with --write" in todo[0] and not (pc.root / "config.json").exists(), todo
        code, todo, _ = pc.look(write=True)
        assert len(todo) == 1 and "No saved fort yet" in todo[0], todo
        cfg = json.loads((pc.root / "config.json").read_text())
        assert Path(cfg["dfhack_run"]) == pc.hack / C.RUN and Path(cfg["df_launch"]) == pc.game / C.EXE and "df_save_dir" not in cfg
        paths = pc.game / "dfhack-config" / "script-paths.txt"
        assert paths.read_text() == f"+{pc.root / 'lua'}\n"
        (pc.root / "config.json").write_text(json.dumps({**cfg, "mine": 1}))
        pc.look(write=True)
        assert json.loads((pc.root / "config.json").read_text())["mine"] == 1 and paths.read_text().count("+") == 1


@test("the example copied by hand, a broken file, another project's line, a port that differs, two forts on one port, STOP: each said plainly")
def _():
    with Pc() as pc:
        pc.install()
        pc.install_dfhack()
        (pc.game / "save" / "region1").mkdir(parents=True)
        (pc.game / "save" / "region1" / "world.sav").write_text("x")
        cfg = pc.root / "config.json"
        shutil.copy2(pc.root / "config.example.json", cfg)
        todo = pc.look()[1]
        assert "\"dfhack_run\" must be the full path" in todo[0] and json.dumps(str(pc.hack / C.RUN)) in todo[0], todo
        cfg.write_text('{"dfhack_run": "C:\\Games\\x"}')
        assert "every backslash is written twice" in pc.look()[1][0]
        cfg.write_text(json.dumps({"dfhack_run": str(pc.hack / C.RUN), "df_launch": str(pc.game / "gone.exe")}))
        assert any("a stranger's" in t for t in pc.look()[1])
        good = {"dfhack_run": str(pc.hack / C.RUN), "df_launch": str(pc.game / C.EXE)}
        cfg.write_text(json.dumps(good))
        other = pc.dir / "Documents" / "DF-AI-B"
        (other / "lua").mkdir(parents=True)
        (other / "lua" / "ai-bridge.lua").write_text("")
        (other / "config.json").write_text("{}")
        (pc.game / "dfhack-config").mkdir()
        (pc.game / "dfhack-config" / "script-paths.txt").write_text(f"# mine\n+{other / 'lua'}\n{pc.root / 'lua'}")
        (pc.game / "dfhack-config" / "remote-server.json").write_text('{"port": 5003}')
        (pc.root / "STOP").write_text("")
        code, todo, _ = pc.look(write=True)
        text = "\n".join(todo)
        for want in ("names another copy of this project", "lacks its + in front", "listens on port 5003", "uses the same port (5000)", "named STOP"):
            assert want in text, (want, text)
        assert "+" + str(pc.root / "lua") not in (pc.game / "dfhack-config" / "script-paths.txt").read_text()      # not beside another's


@test("(0.117) a config.json that is there but can't be read is never written over; --game against config.json writes into neither game")
def _():
    with Pc() as pc:
        pc.install()
        pc.install_dfhack()
        cfg, real = pc.root / "config.json", Path.read_text
        cfg.write_text('{"mine": 1}')

        def locked(self, *a, **k):
            if self == cfg:
                raise PermissionError("in use")
            return real(self, *a, **k)
        Path.read_text = locked
        try:
            todo = pc.look(write=True)[1]
        finally:
            Path.read_text = real
        assert "PermissionError" in todo[0] and cfg.read_text() == '{"mine": 1}', todo
        cfg.write_text('{"mine": 1}', encoding="utf-16")
        was = cfg.read_bytes()
        assert "UnicodeDecodeError" in pc.look(write=True)[1][0] and cfg.read_bytes() == was
        b = pc.dir / "DF-B"
        b.mkdir()
        (b / C.EXE).write_text("")
        cfg.write_text(json.dumps({"dfhack_run": str(pc.hack / C.RUN), "df_launch": str(pc.game / C.EXE)}))
        todo = pc.look(write=True, game=b)[1]
        assert any("which of the two" in t for t in todo), todo
        assert not list(pc.dir.rglob("script-paths.txt"))


@test("the versions don't match: said before anything else is tried")
def _():
    with Pc() as pc:
        pc.install("53.18")
        pc.install_dfhack()
        todo = pc.look(write=True)[1]
        assert "VERSIONS DON'T MATCH" in todo[0] and "knows only 53.17:" in todo[0], todo


@test("all set: the game closed, without the scripts, with old ones, without a fort, another game on the port; then nothing is missing")
def _():
    from selftest import expected_bridge_version
    want = expected_bridge_version()
    with Pc() as pc, socket.socket() as srv:
        pc.install()
        pc.install_dfhack()
        (pc.game / "save" / "region1").mkdir(parents=True)
        (pc.game / "save" / "region1" / "world.sav").write_text("x")
        pc.look(write=True)
        got = {"v": want, "fort": "true", "at": str(pc.game)}

        def run(self, *a, timeout=None):
            if got["v"] == "closed":
                raise dfhack.GameNotRunning("x")
            if got["v"] is None:
                raise dfhack.DFHackError("dfhack-run exited with code 1:\nai-bridge is not a recognized command.")
            if a[0] == "lua":
                return f"AT={got['at']}\nFORT={got['fort']}\n"
            return json.dumps({"ok": True, "protocol": __import__("bridge").EXPECTED_PROTOCOL, "bridge_version": got["v"], "dfhack_version": "53.17-r1"})
        back = answers(run)
        try:
            for change, words in (({"v": "closed"}, "The game is not running"), ({"v": None}, "the AI's scripts are not in it"),
                                  ({"v": "0.1"}, "runs scripts of version 0.1"), ({"v": want, "fort": "false"}, "no fort is loaded"),
                                  ({"fort": "true", "at": "/elsewhere"}, "the one in /elsewhere")):
                got.update(change)
                code, todo, _ = pc.look()
                assert code == 1 and len(todo) == 1 and words in todo[0], (words, todo)
            got["at"] = str(pc.game)
            code, todo, said = pc.look()
            assert code == 0 and not todo and "Nothing is missing" in said, said
        finally:
            back()


@test("a copy with a DFHack of its own: that one is found, not Steam's; its port too")
def _():
    with Pc() as pc:
        pc.install()
        pc.install_dfhack()
        mine = pc.dir / "DF-B"
        shutil.copytree(pc.game, mine)
        shutil.copytree(pc.hack, mine / "hack")
        (mine / "dfhooks_dfhack.ini").write_text("hack/dfhooks_dfhack.dll")
        (mine / "dfhack-config").mkdir()
        (mine / "dfhack-config" / "remote-server.json").write_text('{"port": 5001}')
        pc.look(write=True, game=mine)
        cfg = json.loads((pc.root / "config.json").read_text())
        assert Path(cfg["dfhack_run"]) == mine / "hack" / C.RUN and cfg["dfhack_port"] == 5001 and Path(cfg["df_launch"]).parent == mine


@test("the example's empty lines mean 'not set': no game known, the save folder found by itself")
def _():
    with Pc() as pc:
        ex = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
        assert ex["df_launch"] == "" and ex["df_save_dir"] == ""
        old = dfhack.CONFIG_PATH
        dfhack.CONFIG_PATH = pc.root / "config.example.json"
        try:
            import revive
            import util
            pc.install()
            (pc.game / "save").mkdir()
            assert util.own_df_folder() is None and revive.launch_command() is None
            assert dfhack.save_roots(pc.game) == [pc.game / "save"]
        finally:
            dfhack.CONFIG_PATH = old


@test("a new set-up whose game the keeper starts itself: its one fort is loaded; of several none is guessed, said, and nothing is given up")
def _():
    import night_guard
    import pin
    import revive
    import util
    with Pc() as pc:
        pc.install()
        save = pc.game / "save"
        for n, name in enumerate(("region1", "autosave 1")):
            (save / name).mkdir(parents=True)
            (save / name / "world.sav").write_text("x")
            os.utime(save / name / "world.sav", (1000 + n, 1000 + n))
        old = dfhack.CONFIG_PATH
        dfhack.CONFIG_PATH = pc.root / "config.json"
        dfhack.CONFIG_PATH.write_text(json.dumps({"df_launch": str(pc.game / C.EXE), "df_save_dir": str(save)}))
        try:
            assert pin.current() in (None, {}) and util.own_df_folder()
            assert revive.load_candidates() == (["autosave 1", "region1"], None)
            (save / "region2").mkdir()
            (save / "region2" / "world.sav").write_text("x")
            assert revive.load_candidates() == ([], None)
            t, said = [0.0], []
            rv = revive.Reviver(said.append, dfhack=object(), launcher=lambda c: None, clock=lambda: t[0])
            rv.probe, rv.session_ending = lambda: "title", lambda: None
            for _i in range(40):
                t[0] += 60
                rv.tick()
            assert len(said) == 1 and "load your fort in the game once" in said[0], said
            assert not (night_guard.logs() / night_guard.GAVE_UP).exists() and not rv.tries.said
            revive.LAST_FORT.write_text("{}")                # a folder that did run: never guessed
            assert revive.load_candidates() == ([], None)
        finally:
            dfhack.CONFIG_PATH = old
            revive.LAST_FORT.unlink(missing_ok=True)


def newer(text: str) -> list[int]:
    out, stack = [], []
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        name = tokenize.tok_name[t.type]
        quote = t.string.lstrip("rRbBfFuU")
        quote = quote[:3] if quote[:3] in ('"""', "'''") else quote[:1]
        if name in ("STRING", "FSTRING_START"):
            if stack and (any(quote == q or (len(q) == 1 and q in t.string.lstrip("rRbBfFuU")) for q in stack) or "\\" in t.string):
                out.append(t.start[0])
            if name == "FSTRING_START":
                stack.append(quote)
        elif name == "FSTRING_END":
            stack.pop()
        elif name == "NL" and stack and any(len(q) == 1 for q in stack):
            out.append(t.start[0])
    return out


@test("every file of the brain and the tools can be read by Python 3.10: no f-string with its own quotes, a backslash or a line break inside its braces")
def _():
    if sys.version_info < (3, 12):
        for d in ("brain", "tools"):                            # (an older Python says it itself)
            for p in sorted((ROOT / d).rglob("*.py")):
                compile(p.read_text(encoding="utf-8"), str(p), "exec")
        return
    bad = []
    for d in ("brain", "tools"):
        for p in sorted((ROOT / d).rglob("*.py")):
            bad += [f"{p.relative_to(ROOT)}:{n}" for n in newer(p.read_text(encoding="utf-8"))]
    assert not bad, bad
    assert newer('x = f"{f"a"}"\n') and newer("y = f'{a[\"b\"]}'\n") == [] and newer('z = f"{d["k"]}"\n')


if __name__ == "__main__":
    finish()
