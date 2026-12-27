r"""(0.111, 10.4) A new Dwarf Fortress or DFHack, tried on a COPY of a game before a fort uses it: yes or no, with reasons.

    python brain\new_version.py look --dfhack dfhack-53.18-r1-Windows-64bit.zip [--df "D:\new Dwarf Fortress"]
        files only, a few seconds, no game: does this DFHack know that Dwarf Fortress, and has it every script, plugin
        and name this overseer uses. Also lists the places in the code that hang on a version.
    python brain\new_version.py try --from D:\DF-B --to D:\DF-New --dfhack <zip> [--df <folder>] --save region4 [--port 5099]
        the look; then a new game folder at --to with one copied save; that game is started, the save loaded, the self-test
        and every dry run done in it, two days played, saved, and that save loaded again. The game is closed.
        Nothing in --from is changed. --to must not exist yet; delete it yourself afterwards.
    python brain\new_version.py own --brain C:\Users\you\Documents\DF-AI-B --dfhack <zip>
        that fort's game gets a DFHack of its own (in its own folder, no longer the one Steam updates); its keeper
        stopped and its game closed first. The old file and folder stay beside the new ones.

The zip: "dfhack-<version>-Windows-64bit.zip" from DFHack's releases page on GitHub (not the source code). With --df: a
folder of the new Dwarf Fortress (the Steam folder after its update); its program and data go over the copy's.

Exit code 0: yes. 1: no. 2: could not be tried.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIXTURE = ROOT / "tests" / "fixtures" / "df-names.json"
EXE = "Dwarf Fortress.exe"
INI = "dfhooks_dfhack.ini"          # one line: the DFHack this game loads (absolute: Steam's; "hack/...": its own)
LEAVE = ("save", "gamelog.txt", "errorlog.txt", "stderr.log", "stdout.log", "crashlogs", "dfhack-reports", "ai-night-aside")
KEEP_OF_OLD = ("save", "prefs", "dfhack-config", "hack", "stonesense", "dfhooks.dll", INI)     # never taken from --df
ORDERS = ("performer", "scholar", "monster_hunter", "mercenary", "sanctuary")
ANCHOR, NEAR = "standing_orders_auto_collect_webs", 128        # lua/ai-bridge-report-fort.lua petition_orders_bind

# What hangs on a version, where it is, and what tells when it broke
PLACES = [
    ("DF's fields, types, enums and DFHack's functions", "every lua/*.lua; the list: tests/fixtures/df-names.json (its \"tag\")",
     "look: each name still in the new DFHack; try: the self-test, all dry runs"),
    ("addresses DFHack's own names miss: the petition orders", "lua/ai-bridge-report-fort.lua PETITION_ORDER_SYMBOLS",
     "look: the new symbols.xml; the bridge itself binds nothing that looks wrong"),
    ("DFHack scripts and plugins called", "quickfort, exterminate, makeown, gui/civ-alert, buildingplan ... in lua/*.lua",
     "look: each file still there"),
    ("raw reactions and work order recipes", "lua/ai-bridge-orders.lua, lua/ai-bridge-probes.lua ASSUMPTIONS",
     "try: \"game names the AI relies on\""),
    ("clicks: the title screen", "lua/ai-title.lua", "try: it loads the save that way"),
    ("clicks: trade, meetings, the World screen and the messenger, the light of the diplomat",
     "lua/ai-trade-screen.lua, ai-trade-choose.lua, ai-trade-depot.lua, ai-diplomacy.lua, ai-meeting-open.lua, ai-mission-send*.lua",
     "NOTHING here: only a caravan, a diplomat or a mission in a game shows it"),
    ("version pins of the tests", "brain/tools/gen_df_names.py and gen_df_fields.py TAG, tests/test_df_names.py",
     "changed by hand once a version is taken: run both with the new tag, then the suite"),
    ("DF against DFHack at the keeper's start", "brain/bridge_safety.py versions_line", "said in the keeper's log at each start"),
]


class No(Exception):
    """It can't be tried (exit code 2), as said."""


# --- the package of DFHack: a zip or a folder ---------------------------------------------------------------------------

class Pack:
    """DFHack's release zip, or a folder that holds the same (its "hack" inside, or that folder itself)."""

    def __init__(self, path):
        self.path = Path(path)
        self.zip = None
        if self.path.is_file():
            try:
                self.zip = zipfile.ZipFile(self.path)
            except (OSError, zipfile.BadZipFile) as e:
                raise No(f"{self.path} is no zip that can be read ({e})") from e
            self.names = {n for n in self.zip.namelist() if not n.endswith("/")}
        elif self.path.is_dir():
            if self.path.name.lower() == "hack":
                self.path = self.path.parent
            self.names = {p.relative_to(self.path).as_posix() for d in ("hack", "stonesense") for p in (self.path / d).rglob("*")
                          if p.is_file()} | {n for n in ("dfhooks.dll", INI) if (self.path / n).is_file()}
        else:
            raise No(f"there is no {self.path}")
        if "hack/dfhack-run.exe" not in self.names or "hack/symbols.xml" not in self.names:
            raise No(f"{self.path} is not DFHack for Windows (no hack/dfhack-run.exe or hack/symbols.xml in it): take "
                     "\"dfhack-<version>-Windows-64bit.zip\", not the source code")

    def raw(self, name: str) -> bytes:
        try:
            return self.zip.read(name) if self.zip else (self.path / name).read_bytes()
        except (KeyError, zipfile.BadZipFile) as e:
            raise OSError(f"{name} in {self.path} can't be read ({e}): load the zip down again") from e

    def read(self, name: str) -> bytes:
        try:
            return self.raw(name)
        except OSError:
            return b""

    def put(self, game: Path) -> None:
        """Into a game folder, as DFHack's guide has it: its files beside DF's own. The folder has no "hack" (own(), copy())."""
        for n in sorted(self.names):
            if n.split("/")[0] not in ("hack", "stonesense", "dfhooks.dll", INI) or ".." in n.split("/"):
                continue
            dest = game / n
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(self.raw(n))
        (game / INI).write_text("hack/dfhooks_dfhack.dll", encoding="utf-8")


# --- the look: files only -----------------------------------------------------------------------------------------------

def lua_text(lua: Path) -> str:
    out = []
    for p in sorted(lua.rglob("*.lua")):
        t = re.sub(r"--\[\[.*?\]\]", "", p.read_text(encoding="utf-8", errors="replace"), flags=re.S)
        out.append(re.sub(r"--[^\n]*", "", t))
    return "\n".join(out)


def tools_used(text: str) -> dict[str, tuple[str, ...]]:
    """What the Lua calls of DFHack's own: its name -> the files that may hold it."""
    used: dict[str, tuple[str, ...]] = {}
    for n in re.findall(r"reqscript\(['\"]([\w/-]+)['\"]\)", text):
        if not n.startswith("ai-") and not n.startswith("gui/ai-"):
            used[n] = (f"hack/scripts/{n}.lua",)
    for n in re.findall(r"require\(['\"]plugins\.([\w-]+)['\"]\)", text):
        used[f"plugins.{n}"] = (f"hack/lua/plugins/{n}.lua", f"hack/plugins/{n}.plug.dll")
    for n in re.findall(r"run_command(?:_silent)?\(\{?\s*['\"]([\w/-]+)", text):
        if not n.startswith("ai-") and n not in BUILTIN:
            used[n] = (f"hack/scripts/{n}.lua", f"hack/plugins/{n}.plug.dll")
    return used


BUILTIN = {"enable", "disable", "keybinding", "lua", "script", "ls", "help", "table"}
IDENT = re.compile(rb"[A-Za-z_][A-Za-z0-9_]{3,}(?=\0)")


def names_gone(text: str, dll: bytes, fixture: Path = FIXTURE) -> list[str] | None:
    """The DF names the Lua uses that the new dfhack.dll holds nowhere (every name is a text in it). None: can't tell."""
    from util import load_json
    fx = load_json(fixture, {})
    if not dll or not isinstance(fx.get("types"), dict):
        return None
    known = set(fx.get("globals") or {})
    for name, t in [*fx["types"].items(), *(fx.get("nested") or {}).items()]:
        known.add(name.split(".")[-1])
        known.update(t.get("f") or {})
        known.update(v for v in t.get("v") or [] if isinstance(v, str))
    used = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", text)) & known
    there = {m.decode() for m in IDENT.findall(dll)}
    return sorted(n for n in used - there if n.encode() + b"\0" not in dll)


def petition_words(symbols: str) -> str | None:
    """What is wrong with the petition orders in the new Windows tables, or None."""
    for name, body in re.findall(r"<symbol-table name='([^']*win64[^']*)'[^>]*>(.*?)</symbol-table>", symbols, re.S):
        if "LOCAL" in name:
            continue
        at = {k: int(v, 16) for k, v in re.findall(r"<global-address name='([^']+)' value='(0x[0-9a-fA-F]+)'", body)}
        base = at.get(ANCHOR)
        for o in [f"resident_{x}" for x in ORDERS] + ["citizenship"]:
            if f"standing_orders_petition_{o}" in at:
                continue
            a = at.get(f"standingorder_petition_{o}")
            if base is None or a is None or abs(a - base) > NEAR:
                return f"{name}: {'no address for ' + ANCHOR if base is None else 'the order for ' + o + (' has no address' if a is None else ' lies elsewhere now')}"
    return None


def knows_df(pack: Pack) -> list[str]:
    """The versions of Dwarf Fortress for Windows this DFHack is made for."""
    from bridge_safety import _version
    tables = re.findall(r"<symbol-table\b[^>]*\bname=['\"]([^'\"]+)['\"]", pack.read("hack/symbols.xml").decode("utf-8", "replace"))
    return sorted({v for v in map(_version, [t for t in tables if "win" in t.lower() and "LOCAL" not in t]) if v})


def look(pack: Pack, df: Path | None, lua: Path = ROOT / "lua", fixture: Path = FIXTURE) -> tuple[list[str], list[str], list[str]]:
    """(what is good, what is not, what could not be told)."""
    from bridge_safety import df_version
    good, bad, open_ = [], [], []
    symbols = pack.read("hack/symbols.xml").decode("utf-8", "replace")
    knows = knows_df(pack)
    have = df_version(df) if df else None
    if have is None:
        open_.append(f"this DFHack is for Dwarf Fortress {', '.join(knows) or '?'}"
                     + ("; no game folder given to hold against it" if not df else f"; {df} does not tell its version (release notes.txt)"))
    elif have in knows:
        good.append(f"this DFHack knows Dwarf Fortress {have}")
    else:
        bad.append(f"the game is Dwarf Fortress {have}, this DFHack knows only {', '.join(knows) or 'none'}: it would switch itself off")
    text = lua_text(lua)
    lost = [n for n, files in sorted(tools_used(text).items()) if not any(f in pack.names for f in files)]
    if lost:
        bad.append("DFHack scripts or plugins the AI calls are not in it: " + ", ".join(lost))
    else:
        good.append(f"every DFHack script and plugin the AI calls is in it ({len(tools_used(text))})")
    gone = names_gone(text, pack.read("hack/dfhack.dll"), fixture)
    if gone is None:
        open_.append("the names of DF's fields were not compared (no tests/fixtures/df-names.json, or no hack/dfhack.dll)")
    elif gone:
        bad.append(f"{len(gone)} name(s) the AI reads are gone: " + ", ".join(gone[:12]) + (" ..." if len(gone) > 12 else ""))
    else:
        good.append("every DF name the AI reads is still there")
    why = petition_words(symbols)
    if why:
        open_.append(f"petitions: {why}: the AI would leave those orders to you")
    return good, bad, open_


# --- the copy --------------------------------------------------------------------------------------------------------------

def inside(a: Path, b: Path) -> bool:
    return a == b or a.is_relative_to(b) or b.is_relative_to(a)


def set_port(game: Path, port: int) -> None:
    from util import load_json
    f = game / "dfhack-config" / "remote-server.json"
    d = load_json(f, {})
    d["port"] = port
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, indent=2), encoding="utf-8")


def port_taken(port: int) -> bool:
    from dfhack import port_listening
    return port_listening(port, 1.0) is True


def copy(src: Path, to: Path, pack: Pack, df: Path | None, save: str, port: int, root: Path = ROOT) -> Path:
    """The new game folder with one save in it. Its save folder."""
    src, to = src.resolve(), to.resolve()
    if to.exists():
        raise No(f"{to} is there already: nothing is written into it (give another --to, or delete it yourself)")
    for d in (src, root) + ((df.resolve(),) if df else ()):
        if inside(to, d):
            raise No(f"{to} and {d} lie one inside the other")
    if not (src / EXE).is_file():
        raise No(f"{src} holds no {EXE}")
    if df and not (df / EXE).is_file():
        raise No(f"{df} holds no {EXE}")
    if not 1024 < port < 65536 or port_taken(port):
        raise No(f"port {port} is in use (or no port): give another --port")
    from backup import safe_save_dir, tree_size
    from dfhack import save_roots
    import save_check
    found = Path(save) if Path(save).is_dir() and (Path(save) / "world.sav").is_file() else None
    if found is None and safe_save_dir(save):
        roots = [src / "save"] + [r for r in ([] if (src / "prefs" / "portable.txt").is_file() else save_roots(src))]
        found = next((r / save for r in roots if (r / save).is_dir()), None)
    if found is None:
        raise No(f"no save '{save}' in {src / 'save'} (a save's folder name, or its full path)")
    if save_check.damage(found):
        raise No(f"the save {found} is damaged ({save_check.damage(found)}): take another")
    need = sum(tree_size(p) if p.is_dir() else p.stat().st_size for p in src.iterdir() if p.name.lower() not in LEAVE) + tree_size(found)
    from night_guard import free_gb
    free = free_gb(to)
    if free is not None and free * 1e9 < need * 1.3 + 3e9:
        raise No(f"only {free:.0f} GB free on the disk of {to}: {need * 1.3 / 1e9 + 3:.0f} are needed")

    def skip(folder, names):
        return [n for n in names if Path(folder) == src and (n.lower() in LEAVE or n.lower() in ("hack", "stonesense"))]
    try:
        shutil.copytree(src, to, ignore=skip)
        if df:
            def not_mine(folder, names):
                return [n for n in names if Path(folder) == df.resolve() and n.lower() in (*KEEP_OF_OLD, *LEAVE)]
            shutil.copytree(df.resolve(), to, ignore=not_mine, dirs_exist_ok=True)
        pack.put(to)
        (to / "prefs").mkdir(exist_ok=True)
        (to / "prefs" / "portable.txt").write_text("", encoding="utf-8")
        shutil.copytree(found, to / "save" / found.name)
        if (to / "steam_api64.dll").is_file() and not (to / "steam_appid.txt").exists():
            (to / "steam_appid.txt").write_text("975370", encoding="utf-8")      # (without it the .exe hands over to Steam's own game)
        set_port(to, port)
        (to / "dfhack-config" / "script-paths.txt").write_text(f"+{root / 'lua'}\n", encoding="utf-8")
    except OSError as e:
        raise No(f"the copy broke off ({type(e).__name__}: {e}): delete {to} before another try") from e
    return to / "save" / found.name


# --- the try ----------------------------------------------------------------------------------------------------------------

class Game:
    """The copied game as a process of ours, and what is asked of it."""
    START_S, LOAD_S, SAVE_S, DAY_S = 240, 900, 600, 300

    def __init__(self, folder: Path, port: int):
        from bridge import Bridge
        from dfhack import DFHack
        self.folder, self.port, self.proc = folder, port, None
        self.df = DFHack(dfhack_run=folder / "hack" / "dfhack-run.exe", timeout_s=20.0, port=port)
        self.bridge = Bridge(self.df)

    def start(self) -> None:
        from dfhack import port_env
        self.proc = subprocess.Popen([str(self.folder / EXE)], cwd=str(self.folder), env=port_env(self.port),
                                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def close(self) -> None:
        """Only the process started here."""
        if self.alive():
            self.proc.kill()
            try:
                self.proc.wait(60)
            except subprocess.TimeoutExpired:
                pass

    def state(self) -> str:
        """"down", "title", "world", or "" (no clear answer yet)."""
        from dfhack import DFHackError, GameNotRunning
        from revive import Reviver
        try:
            out = self.df.run("lua", Reviver.PROBE_LUA)
        except GameNotRunning:
            return "down"
        except DFHackError:
            return ""
        m = re.search(r"SITE=(-?\d+)", out)
        return "title" if "NO-WORLD" in out else "world" if "WORLD-LOADED" in out and m else ""

    def load(self, save: str) -> str:
        return self.df.run("ai-title", "load", save)

    def selftests(self) -> list[str]:
        """The self-test's and the dry runs' failures."""
        import selftest
        real, out, bad = selftest.Bridge, io.StringIO(), []
        selftest.Bridge = lambda *a, **k: self.bridge
        try:
            selftest.RESULTS.clear()
            with contextlib.redirect_stdout(out):
                selftest.main([])
            bad += [f"self-test: {name}: {detail[:200]}" for level, name, detail in selftest.RESULTS if level == "FAIL"]
            if not selftest.RESULTS:
                bad.append("self-test: it did not run: " + out.getvalue().strip()[-200:])
            out.seek(0)
            out.truncate(0)
            with contextlib.redirect_stdout(out):
                code = selftest.main(["--dry-all"])
            if code:
                rows = [ln for ln in out.getvalue().splitlines() if "[FAIL]" in ln]
                bad.append(f"dry runs: {len(rows)} failed: " + "; ".join(x.strip()[:140] for x in rows[:5]))
        finally:
            selftest.Bridge = real
        return bad

    def date(self) -> int | None:
        from util import date_tick
        st = self.bridge.status()
        return date_tick(st.get("date")) if st.get("in_fort") else None

    def run_on(self) -> None:
        from bridge import BridgeError
        if self.bridge.status().get("paused"):
            try:
                self.bridge.act({"type": "unpause", "unstick": True})
            except BridgeError:
                pass                      # (asked again at the next look; days that don't pass are said)

    def newest(self) -> tuple[str, float] | None:
        rows = [(p.parent.name, p.stat().st_mtime) for p in (self.folder / "save").glob("*/world.sav")]
        return max(rows, key=lambda r: r[1]) if rows else None


def until(game, what, seconds: float, step: float = 3.0, clock=time.monotonic, sleep=time.sleep):
    """what() until it gives something, the game's end or the time: that something, "gone", or None."""
    end = clock() + seconds
    while clock() < end:
        if not game.alive():
            return "gone"
        got = what()
        if got:
            return got
        sleep(step)
    return None


def play(game, save: str, days: float, say, step: float = 3.0) -> list[str]:
    """The game started, loaded, tested, played, saved, loaded again: the reasons against (empty: none)."""
    from bridge import BridgeError
    from dfhack import DFHackError
    import save_check

    def up(name: str) -> str | None:
        game.start()
        got = until(game, lambda: game.state() in ("title", "world"), game.START_S, step)
        if got is not True:
            return ("the game ended as it started" if got == "gone" else
                    f"DFHack did not answer within {game.START_S // 60} minutes of the start (switched off: a version it does not know?)")
        out = game.load(name)
        if '"ok":true' not in out.replace(" ", ""):
            return f"the title screen could not load the save (lua/ai-title.lua): {out.strip()[-200:]}"
        got = until(game, lambda: game.state() == "world", game.LOAD_S, step)
        return None if got is True else f"the save '{name}' did not come up" + (": the game ended" if got == "gone" else "")
    bad: list[str] = []
    try:
        why = up(save)
        if why:
            return [why]
        info = game.bridge.handshake()
        say(f"Loaded: DFHack {info.get('dfhack_version')}, Dwarf Fortress {info.get('df_version')}, bridge {info.get('bridge_version')}")
        bad += game.selftests()
        say(f"Self-test and dry runs: {len(bad)} failure(s)")
        was = game.date()

        def played():
            game.run_on()
            now = game.date()
            return was is not None and now is not None and now - was >= days * 1200
        got = until(game, played, game.DAY_S * max(1.0, days), step)
        if got is not True:
            return bad + ["the game went down while it was played" if got == "gone" else f"{days:g} days were not played in {game.DAY_S * days / 60:.0f} minutes"]
        say(f"Played {days:g} day(s)")
        before = game.newest()
        game.df.run("quicksave")

        def saved():
            new = game.newest()
            return new and (before is None or new[1] > before[1]) and time.time() - new[1] > 3 * step and new[0]
        got = until(game, saved, game.SAVE_S, step)
        if not got or got == "gone":
            return bad + ["the game ended as it saved" if got == "gone" else "no save was written"]
        torn = save_check.damage(game.folder / "save" / got)
        if torn:
            return bad + [f"the save it wrote is damaged: {torn}"]
        game.close()
        why = up(got)
        if why:
            return bad + [f"its own save again: {why}"]
        say(f"Saved, and the save '{got}' loaded again")
    except (DFHackError, BridgeError, OSError, ValueError, KeyError) as e:
        bad.append(f"{type(e).__name__}: {str(e)[:300]}")
    finally:
        game.close()
    return bad


# --- a DFHack of its own ------------------------------------------------------------------------------------------------------

def own(brain: Path, pack: Pack, running=None) -> str:
    """The fort's game given the DFHack of `pack`, in its own folder. What to say; raises No."""
    from util import folder_lock, load_json
    cfg_file = brain / "config.json"
    cfg = load_json(cfg_file, {})
    exe = Path(str(cfg.get("df_launch") or ""))
    if exe.suffix.lower() != ".exe" or not exe.is_file():
        raise No(f"{cfg_file} names no game (\"df_launch\": the path of its {EXE})")
    game = exe.parent
    if "steamapps" in [p.lower() for p in game.parts]:
        raise No(f"{game} is Steam's own folder: Steam's DFHack entry points it back at Steam's DFHack at every start. "
                 "Give the fort a copy of the game first (docs/setup-guide.md, \"Several forts\")")
    lock = folder_lock(brain / "logs")
    if lock is None:
        raise No("this fort's keeper runs: stop it first")
    try:
        if running is None:
            import revive
            running = revive.own_game_state
        state = running(str(exe))
        if state is not False:
            raise No("this fort's game is open: close it first" if state else "whether this fort's game is open can't be told: nothing done")
        from bridge_safety import df_version
        have = df_version(game)
        if have and have not in knows_df(pack):
            raise No(f"the game is Dwarf Fortress {have}; this DFHack is not made for it")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for name in ("hack", "stonesense", INI, "dfhooks.dll"):
            if (game / name).exists():
                (game / name).rename(game / f"{name}.before-{stamp}")
        pack.put(game)
        shutil.copy2(cfg_file, cfg_file.with_name(f"config.json.before-{stamp}"))
        cfg["dfhack_run"] = str(game / "hack" / "dfhack-run.exe")
        from dfhack import write_atomic
        write_atomic(cfg_file, json.dumps(cfg, indent=2, ensure_ascii=False), sure=True)
    except OSError as e:
        raise No(f"broke off ({type(e).__name__}: {e}): what was there before is in {game} under the ending .before-...") from e
    finally:
        lock.close()
    return (f"{game} has its own DFHack now, and {cfg_file} calls it. Steam's updates no longer touch this fort. "
            f"Back again: put the files ending in .before-{stamp} back under their old names.")


# --- the words ------------------------------------------------------------------------------------------------------------------

def verdict(good, bad, open_, tried: bool, say=print) -> int:
    for x in good:
        say(f"  good: {x}")
    for x in open_:
        say(f"  not known: {x}")
    for x in bad:
        say(f"  AGAINST: {x}")
    if bad:
        say("NO: no fort on this version yet.")
        return 1
    if not tried:
        say("Nothing in the files speaks against it. That is no yes: \"try\" plays it on a copy.")
        return 0
    say("YES. Not shown by this: the clicks on the trade, meeting and World screens. Give it to one fort first, and read its log "
        "after its first caravan.")
    return 0


def main(argv: list[str] | None = None, game=Game, say=print) -> int:
    ap = argparse.ArgumentParser(prog="new_version.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("look", "try"):
        p = sub.add_parser(name)
        p.add_argument("--dfhack", required=True)
        p.add_argument("--df", type=Path)
        if name == "try":
            p.add_argument("--from", dest="src", type=Path, required=True)
            p.add_argument("--to", type=Path, required=True)
            p.add_argument("--save", required=True)
            p.add_argument("--port", type=int, default=5099)
            p.add_argument("--days", type=float, default=2.0)
    p = sub.add_parser("own")
    p.add_argument("--brain", type=Path, required=True)
    p.add_argument("--dfhack", required=True)
    a = ap.parse_args(argv)
    try:
        pack = Pack(a.dfhack)
        if a.cmd == "own":
            say(own(a.brain, pack))
            return 0
        found = look(pack, a.df or (a.src if a.cmd == "try" else None))
        if a.cmd == "look":
            say("What hangs on a version, where it is, and what tells:")
            for what, where, how in PLACES:
                say(f"  - {what}\n      in {where}\n      told by: {how}")
            return verdict(*found, tried=False, say=say)
        if found[1]:
            return verdict(*found, tried=False, say=say)          # (already no: no game is copied for it)
        say(f"Copying the game to {a.to} ...")
        save = copy(a.src, a.to, pack, a.df, a.save, a.port)
        good, bad, open_ = found
        bad = bad + play(game(a.to.resolve(), a.port), save.name, a.days, say)
        return verdict(good, bad, open_, tried=True, say=say)
    except No as e:
        say(f"Not tried: {e}.")
        return 2


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    if len(sys.argv) > 1 and sys.argv[1] == "try":
        # the bridge's log of a try stays out of this fort's own logs
        i = sys.argv.index("--to") + 1 if "--to" in sys.argv else 0
        if 0 < i < len(sys.argv):
            os.environ["DFAI_LOG_DIR"] = str(Path(sys.argv[i]).resolve().with_name(Path(sys.argv[i]).name + "-try-logs"))
    sys.exit(main())
