"""(0.111 setup) brain/new_version.py: a new Dwarf Fortress or DFHack looked at and tried on a copy, never on a fort's own game;
a fort given a DFHack of its own. Made-up game folders, zips and answers: no game.

    python tests/test_111_setup_new_version.py
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import new_version as N  # noqa: E402

test = make_test()
TEXT = N.lua_text(ROOT / "lua")
FX = json.loads(N.FIXTURE.read_text(encoding="utf-8"))
NAMES = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", TEXT))


def table(name="v0.53.18 win64 STEAM", far=False, lost=None):
    rows = ["standing_orders_auto_collect_webs"] + [f"standingorder_petition_resident_{x}" for x in N.ORDERS] + ["standingorder_petition_citizenship"]
    return f"<symbol-table name='{name}' os-type='windows'>" + "".join(
        f"<global-address name='{r}' value='{hex(0x1418c4200 + i + (0x9000 if far and i == 3 else 0))}'/>" for i, r in enumerate(rows) if r != lost) + "</symbol-table>"


class Pc:
    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dfai-newv-"))
        self.game, self.brain, self.to = self.dir / "DF-B", self.dir / "DF-AI-B", self.dir / "DF-New"
        for d in ("save/region4", "save/autosave 1", "prefs", "data", "hack/scripts", "dfhack-config"):
            (self.game / d).mkdir(parents=True)
        (self.game / N.EXE).write_text("old game")
        (self.game / "data" / "x.txt").write_text("old")
        (self.game / "gamelog.txt").write_text("long")
        (self.game / "release notes.txt").write_text("Release notes for 53.17")
        (self.game / "prefs" / "portable.txt").write_text("")
        (self.game / N.INI).write_text("D:\\Steam\\DFHack\\hack\\dfhooks_dfhack.dll")
        (self.game / "hack" / "old.dll").write_text("old")
        (self.game / "dfhack-config" / "remote-server.json").write_text('{"port": 5001, "allow_remote": false}')
        for s in ("region4", "autosave 1"):
            (self.game / "save" / s / "world.sav").write_bytes(b"x" * 9000)
        self.brain.mkdir()
        (self.brain / "logs").mkdir()
        (self.brain / "config.json").write_text(json.dumps({"df_launch": str(self.game / N.EXE), "dfhack_run": "D:\\Steam\\x\\dfhack-run.exe", "mine": 1}))
        self.df = self.dir / "new DF"
        for d in ("data", "save", "prefs"):
            (self.df / d).mkdir(parents=True)
        (self.df / N.EXE).write_text("new game")
        (self.df / "data" / "x.txt").write_text("new")
        (self.df / "prefs" / "init.txt").write_text("the player's own")
        (self.df / "release notes.txt").write_text("Release notes for 53.18")
        return self

    def __exit__(self, *a):
        shutil.rmtree(self.dir, ignore_errors=True)

    def zip(self, name="dfhack.zip", less=(), symbols=None, dll=None):
        files = {"dfhooks.dll": "h", N.INI: "hack/dfhooks_dfhack.dll", "hack/dfhack-run.exe": "r", "hack/dfhooks_dfhack.dll": "d",
                 "hack/symbols.xml": symbols or table(), "hack/dfhack.dll": dll if dll is not None else "\0".join(sorted(NAMES)) + "\0"}
        files.update({fs[0]: "s" for fs in N.tools_used(TEXT).values()})
        f = self.dir / name
        with zipfile.ZipFile(f, "w") as z:
            for n, t in files.items():
                if n not in less:
                    z.writestr(n, t)
        return f

    def all(self):
        return {p.relative_to(self.game).as_posix(): p.read_bytes() for p in self.game.rglob("*") if p.is_file()}


def no(fn, *words):
    try:
        fn()
    except N.No as e:
        assert all(w in str(e) for w in words), e
        return
    raise AssertionError("it was done")


@test("the look: a DFHack that fits is no 'against'; one for another game, a script gone, a field's name gone, an order's address elsewhere: each named")
def _():
    with Pc() as pc:
        good, bad, open_ = N.look(N.Pack(pc.zip()), pc.df)
        assert not bad and not open_ and len(good) == 3, (bad, open_)
        good, bad, open_ = N.look(N.Pack(pc.zip()), pc.game)
        assert "53.17, this DFHack knows only 53.18" in bad[0], bad
        bad = N.look(N.Pack(pc.zip(less=("hack/scripts/exterminate.lua",))), pc.df)[1]
        assert len(bad) == 1 and "exterminate" in bad[0], bad
        dll = "\0".join(sorted(NAMES - {"plotinfo"})) + "\0"
        bad = N.look(N.Pack(pc.zip(dll=dll)), pc.df)[1]
        assert len(bad) == 1 and "1 name(s)" in bad[0] and "plotinfo" in bad[0], bad
        assert "monster_hunter lies elsewhere" in N.look(N.Pack(pc.zip(symbols=table(far=True))), pc.df)[2][0]
        assert "citizenship has no address" in N.look(N.Pack(pc.zip(symbols=table(lost="standingorder_petition_citizenship"))), pc.df)[2][0]
        (pc.dir / "src.zip").write_bytes(pc.zip(less=("hack/dfhack-run.exe",)).read_bytes())
        no(lambda: N.Pack(pc.dir / "src.zip"), "not the source code")
        (pc.dir / "torn.zip").write_bytes(b"PK")
        no(lambda: N.Pack(pc.dir / "torn.zip"), "no zip")


@test("the names looked for are those of tests/fixtures/df-names.json the Lua uses: many, and none of a comment")
def _():
    used = NAMES & {f for t in FX["types"].values() for f in (t.get("f") or {})}
    assert len(used) > 800 and "fake_name" not in TEXT
    assert {"quickfort", "exterminate", "plugins.buildingplan", "deteriorate"} <= set(N.tools_used(TEXT)), sorted(N.tools_used(TEXT))


@test("the copy: one save, the new game's files, its own DFHack, port and scripts; the fort's game untouched to the byte")
def _():
    with Pc() as pc:
        before = pc.all()
        save = N.copy(pc.game, pc.to, N.Pack(pc.zip()), pc.df, "region4", 5099)
        t = pc.to
        assert save == t.resolve() / "save" / "region4" and [p.name for p in (t / "save").iterdir()] == ["region4"]
        assert (t / N.EXE).read_text() == "new game" and (t / "data" / "x.txt").read_text() == "new" and not (t / "prefs" / "init.txt").exists()
        assert (t / N.INI).read_text() == "hack/dfhooks_dfhack.dll" and (t / "hack" / "dfhack-run.exe").is_file() and not (t / "hack" / "old.dll").exists()
        assert json.loads((t / "dfhack-config" / "remote-server.json").read_text()) == {"port": 5099, "allow_remote": False}
        assert (t / "dfhack-config" / "script-paths.txt").read_text() == f"+{ROOT / 'lua'}\n" and not (t / "gamelog.txt").exists()
        assert pc.all() == before
        no(lambda: N.copy(pc.game, pc.to, N.Pack(pc.zip()), None, "region4", 5099), "is there already")
        no(lambda: N.copy(pc.game, pc.game / "in", N.Pack(pc.zip()), None, "region4", 5099), "one inside the other")
        no(lambda: N.copy(pc.game, pc.dir / "n2", N.Pack(pc.zip()), None, "nosave", 5099), "no save 'nosave'")
        (pc.game / "save" / "region4" / "world.sav").write_bytes(b"\0" * 9000)
        no(lambda: N.copy(pc.game, pc.dir / "n2", N.Pack(pc.zip()), None, "region4", 5099), "is damaged")
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen(1)
            no(lambda: N.copy(pc.game, pc.dir / "n2", N.Pack(pc.zip()), None, "autosave 1", s.getsockname()[1]), "in use")
        assert not (pc.dir / "n2").exists()


class Fake:
    """A copied game: what it does at each step is said by `ill`."""
    START_S, LOAD_S, SAVE_S, DAY_S = 1, 1, 1, 1

    def __init__(self, folder, port, ill=""):
        self.folder, self.ill, self.up, self.loaded, self.t, self.starts, self.log = Path(folder), ill, False, None, 0, 0, []
        me = self

        class DF:
            def run(self, *a):
                assert a == ("quicksave",)
                if me.ill == "nosave":
                    return ""
                d = me.folder / "save" / "autosave 1"
                d.mkdir(parents=True, exist_ok=True)
                (d / "world.sav").write_bytes(b"\0" * 9000 if me.ill == "torn" else b"y" * 9000)
                return ""

        class Bridge:
            def handshake(self):
                return {"dfhack_version": "53.18-r1", "df_version": "v0.53.18", "bridge_version": "x"}
        self.df, self.bridge = DF(), Bridge()

    def start(self):
        self.starts, self.up, self.loaded = self.starts + 1, self.ill != "ends", None

    def alive(self):
        return self.up

    def close(self):
        self.log.append("closed") if self.up else None
        self.up = False

    def state(self):
        return "down" if self.ill == "mute" else "world" if self.loaded else "title"

    def load(self, save):
        if self.ill == "title" or self.ill == "again" and self.starts == 2:
            return '{"ok": false, "error": "a list never opened"}'
        self.loaded = save
        return '{"ok": true}'

    def selftests(self):
        return ["self-test: game names: 3 missing"] if self.ill == "selftest" else []

    def date(self):
        if self.ill == "crash" and self.t > 1000:
            self.up = False
        self.t += 0 if self.ill == "still" else 600
        return self.t

    def run_on(self):
        pass

    def newest(self):
        rows = [(p.parent.name, p.stat().st_mtime) for p in (self.folder / "save").glob("*/world.sav")]
        return max(rows, key=lambda r: r[1]) if rows else None


@test("the try: yes only when it started, loaded, passed, played, saved and loaded its own save; every other end is a no with its reason, the game closed")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        said: list = []
        g = Fake(Path(tmp) / "a", 1)
        assert N.play(g, "region4", 2, said.append, step=0.02) == [] and g.starts == 2 and not g.up and g.loaded == "autosave 1", said
        for ill, words in {"ends": "ended as it started", "mute": "did not answer", "title": "could not load the save", "selftest": "3 missing",
                           "still": "were not played", "crash": "went down while it was played", "nosave": "no save was written",
                           "torn": "is damaged", "again": "its own save again"}.items():
            g = Fake(Path(tmp) / ill, 1, ill)
            bad = N.play(g, "region4", 2, said.append, step=0.02)
            assert len(bad) == 1 and words in bad[0] and not g.up, (ill, bad)


@test("the command: no in the files, no game copied; yes; and what a yes does not show is said")
def _():
    with Pc() as pc:
        said: list = []
        args = ["try", "--from", str(pc.game), "--to", str(pc.to), "--save", "region4"]
        assert N.main(args + ["--dfhack", str(pc.zip())], Fake, said.append) == 1 and not pc.to.exists() and said[-1].startswith("NO"), said
        real, N.play = N.play, lambda g, s, d, say: real(g, s, d, say, step=0.02)
        try:
            assert N.main(args + ["--df", str(pc.df), "--dfhack", str(pc.zip())], Fake, said.append) == 0, said
        finally:
            N.play = real
        assert said[-1].startswith("YES") and "trade, meeting" in said[-1]
        assert N.main(args + ["--df", str(pc.df), "--dfhack", str(pc.zip())], Fake, said.append) == 2 and "is there already" in said[-1]
        assert N.main(["look", "--dfhack", str(pc.zip())], Fake, said.append) == 0 and "That is no yes" in said[-1]


@test("a DFHack of its own for a fort: only with its keeper and game closed, never in Steam's folder, never one for another game; the old kept")
def _():
    from util import folder_lock
    with Pc() as pc:
        right = N.Pack(pc.zip(symbols=table("v0.53.17 win64 STEAM")))
        before = pc.all()
        no(lambda: N.own(pc.brain, right, lambda exe: True), "game is open")
        no(lambda: N.own(pc.brain, right, lambda exe: None), "can't be told")
        no(lambda: N.own(pc.brain, N.Pack(pc.zip("b.zip")), lambda exe: False), "not made for it")
        lock = folder_lock(pc.brain / "logs")
        no(lambda: N.own(pc.brain, right, lambda exe: False), "keeper runs")
        lock.close()
        assert pc.all() == before
        words = N.own(pc.brain, right, lambda exe: False)
        cfg = json.loads((pc.brain / "config.json").read_text())
        assert Path(cfg["dfhack_run"]) == pc.game / "hack" / "dfhack-run.exe" and Path(cfg["dfhack_run"]).is_file() and cfg["mine"] == 1
        assert (pc.game / N.INI).read_text() == "hack/dfhooks_dfhack.dll" and "Steam's updates no longer touch" in words
        old = sorted(p.name.split(".before-")[0] for p in pc.game.glob("*.before-*"))
        assert old == [N.INI, "hack"] and len(list(pc.brain.glob("config.json.before-*"))) == 1
        steam = pc.dir / "Steam" / "steamapps" / "common" / "Dwarf Fortress"
        shutil.copytree(pc.game, steam)
        (pc.brain / "config.json").write_text(json.dumps({"df_launch": str(steam / N.EXE)}))
        no(lambda: N.own(pc.brain, right, lambda exe: False), "Steam's own folder")


if __name__ == "__main__":
    finish()
