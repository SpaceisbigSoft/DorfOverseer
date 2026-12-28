r"""(0.111, 10.5) Is everything in place? What is still missing, in plain words, one thing to do after the other.

    python brain\setup_check.py            looks only
    python brain\setup_check.py --write    also does what it safely can: makes config.json with the paths it finds, and adds
                                           this folder's line to the game's script-paths.txt (a copy of each file
                                           is kept beside it; nothing else is changed)

It finds Steam's folders by itself; for a game elsewhere: --game "D:\DF-B". No game is started, nothing in a fort is touched.
Exit code 0: nothing is missing. 1: something is, as said.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
EXE, RUN = "Dwarf Fortress.exe", "dfhack-run.exe"
OK, DO, NOTE = "ok", "MISSING", "note"
KEYS = (("Ctrl-Shift-O", "keybinding add Ctrl-Shift-O@dwarfmode gui/ai-overseer"),
        ("Ctrl-Shift-H", 'keybinding add Ctrl-Shift-H "ai-bridge halt"'))


# --- finding things ------------------------------------------------------------------------------------------------------

def steam_roots() -> list[Path]:
    """Steam's own folder(s): the registry, then the usual places."""
    out: list[Path] = []
    if os.name == "nt":
        import winreg
        for hive, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    out.append(Path(str(winreg.QueryValueEx(k, name)[0])))
            except OSError:
                pass
    out += [Path(os.environ[v]) / "Steam" for v in ("ProgramFiles(x86)", "ProgramFiles") if os.environ.get(v)]
    return [p for i, p in enumerate(out) if p not in out[:i]]


def libraries(roots: list[Path]) -> list[Path]:
    """Every Steam library (steamapps/libraryfolders.vdf names them all)."""
    out: list[Path] = []
    for r in roots:
        out.append(r)
        try:
            text = (r / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        out += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    return [p for i, p in enumerate(out) if p not in out[:i]]


def find_games(libs: list[Path]) -> list[Path]:
    return [d for d in (x / "steamapps" / "common" / "Dwarf Fortress" for x in libs) if (d / EXE).is_file()]


def find_run(libs: list[Path], game: Path | None) -> Path | None:
    """dfhack-run.exe: the game's own DFHack first (the one its loader file names), else Steam's."""
    places = []
    if game:
        try:
            line = (game / "dfhooks_dfhack.ini").read_text(encoding="utf-8", errors="replace").splitlines()[0].strip()
            places.append((game / line.replace("\\", "/")).parent / RUN)
        except (OSError, IndexError):
            pass
        places.append(game / "hack" / RUN)
    places += [x / "steamapps" / "common" / "DFHack" / "hack" / RUN for x in libs]
    return next((p for p in places if p.is_file()), None)


# --- the check --------------------------------------------------------------------------------------------------------------

class Check:
    def __init__(self, root: Path = ROOT, roots: list[Path] | None = None, game: Path | None = None, write: bool = False):
        self.root, self.write = Path(root), write
        self.libs = libraries(steam_roots() if roots is None else roots)
        self.asked = Path(game) if game else None
        self.rows: list[tuple[str, str]] = []
        self.cfg: dict = {}
        self.unread = False          # config.json is there and tells nothing: which game is this fort's isn't known

    def say(self, level: str, text: str) -> None:
        self.rows.append((level, text))

    def run(self) -> list[tuple[str, str]]:
        self.python()
        self.config()
        game = self.game()
        if game:
            self.version(game)
            self.scripts(game)
            self.keys(game)
            self.saves(game)
        self.port(game)
        self.rest()
        self.live(game)
        return self.rows

    def python(self) -> None:
        v = sys.version_info
        if v < (3, 10):
            self.say(DO, f"Python is {v.major}.{v.minor}; 3.10 or newer is needed: install it from python.org, tick \"Add python.exe to PATH\".")
        else:
            self.say(OK, f"Python {v.major}.{v.minor}")

    def config(self) -> None:
        f = self.root / "config.json"
        try:
            text = f.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as e:
            if not isinstance(e, FileNotFoundError):
                self.unread = True                           # (0.117) there, but locked or in another code: never written over
                self.say(DO, f"config.json is there but can't be read ({type(e).__name__}): nothing is written over it. Close what has it open, or "
                             "save it as plain UTF-8, and run this again.")
                return
            found = self.asked or next(iter(find_games(self.libs)), None)
            run = find_run(self.libs, found)
            if self.write and found and run:
                try:
                    cfg = json.loads((self.root / "config.example.json").read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    cfg = {}
                self.cfg = {**cfg, "dfhack_run": str(run), "df_launch": str(found / EXE)}
                self.cfg.pop("df_save_dir", None)            # (found without it)
                port = self.theirs(found)
                if port:
                    self.cfg["dfhack_port"] = port
                with f.open("x", encoding="utf-8") as h:          # (0.117: only where there is none)
                    h.write(json.dumps(self.cfg, indent=2, ensure_ascii=False) + "\n")
                self.say(OK, f"config.json made, for the game in {found}")
            else:
                self.say(DO, "There is no config.json yet. " + (
                    f"Found: the game in {found}, and {run}. Run this again with --write and it is made with them." if found and run else
                    f"The game is in {found}, but no DFHack was found: install \"DFHack\" in Steam (it is free), start it once, run this again." if found else
                    "No Dwarf Fortress was found in Steam's folders: install it, or name its folder: python brain\\setup_check.py --game \"D:\\...\" --write"))
            return
        try:
            got = json.loads(text)
            if not isinstance(got, dict):
                raise ValueError("it holds no { ... }")
            self.cfg = got
        except ValueError as e:
            self.unread = True
            self.say(DO, f"config.json can't be read ({e}). In it every backslash is written twice (C:\\\\Games\\\\...), every line but the "
                         "last ends in a comma, and there are no remarks. Or take the file away and run this with --write.")
            return
        run = str(got.get("dfhack_run") or "")
        if not run.lower().endswith(RUN) or not Path(run).is_file():
            there = find_run(self.libs, self.asked)
            self.say(DO, f"config.json's \"dfhack_run\" must be the full path of {RUN}; it says {run or 'nothing'}, and that is not there."
                     + (f" Found one: {json.dumps(str(there))} (copy it as it stands, with its quotes)." if there else
                        " None was found: is DFHack installed in Steam?"))
        else:
            self.say(OK, f"DFHack's program: {run}")

    def game(self) -> Path | None:
        """The folder of this fort's game."""
        if self.unread and not self.asked:
            return None                                      # (0.117: Steam's game was taken for it, and got this fort's scripts)
        exe = str(self.cfg.get("df_launch") or "")
        found = self.asked or next(iter(find_games(self.libs)), None)
        if exe.lower().endswith(".exe") and Path(exe).is_file():
            from util import same_path
            if self.asked and not same_path(Path(exe).parent, self.asked):       # (0.117) or this fort's scripts went into the other's game
                self.say(DO, f"--game says {self.asked}, but config.json's \"df_launch\" is {exe}: which of the two is this fort's? Nothing is "
                             "written into either. Put the right one into config.json, or leave --game out.")
                return None
            self.say(OK, f"the game: {exe}")
            return Path(exe).parent
        if self.cfg:
            hint = f" Found one: {json.dumps(str(found / EXE))}." if found else ""
            if not exe:
                self.say(NOTE, "config.json names no game (\"df_launch\"): the keeper can't open it again when it closes (--revive)." + hint)
            elif exe.lower().startswith("steam:"):
                self.say(NOTE, "\"df_launch\" is a steam:// link: it works for one game on this PC. The path of its .exe also lets the "
                               "keeper tell it from other games." + hint)
            else:
                self.say(DO, f"config.json's \"df_launch\" is {exe}, and no {EXE} is there: with it the keeper takes your game for a stranger's "
                             "and leaves it alone. Put in the full path of the .exe." + hint)
                return self.asked                            # (0.117: Steam's game may be another fort's: nothing is written into a guess)
        return found

    def version(self, game: Path) -> None:
        from bridge_safety import versions_line
        run = str(self.cfg.get("dfhack_run") or "")
        hack = Path(run).parent if run and Path(run).is_file() else None
        if hack is None:
            return
        ok, line = versions_line(game, hack)
        self.say(OK if ok else NOTE if ok is None else DO, line)

    def scripts(self, game: Path) -> None:
        f, lua = game / "dfhack-config" / "script-paths.txt", self.root / "lua"
        try:
            text = f.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            text = ""
        from util import same_path
        lines = [ln.strip() for ln in text.splitlines()]
        mine = [ln for ln in lines if same_path(ln.lstrip("+- "), lua)]
        others = [ln for ln in lines if ln[:1] in ("+", "-") and ln not in mine and (Path(ln[1:].strip()) / "ai-bridge.lua").is_file()]
        if others:
            self.say(DO, f"{f} names another copy of this project too ({others[0]}): this game would run that one's scripts. Take that line out "
                         "(each fort's game names its own folder only).")
        if any(ln[0] in "+-" for ln in mine):
            self.say(OK, f"the game looks for the AI's scripts in {lua}")
        elif self.write and not others:
            try:
                f.parent.mkdir(parents=True, exist_ok=True)
                if f.is_file():
                    shutil.copy2(f, f.with_name("script-paths.before-ai.txt"))
                with f.open("a", encoding="utf-8") as h:
                    h.write(("" if not text or text.endswith("\n") else "\n") + f"+{lua}\n")
                self.say(OK, f"the line +{lua} added to {f}: it counts from the game's next start")
            except OSError as e:
                self.say(DO, f"couldn't write {f} ({e}): add the line +{lua} to it yourself.")
        else:
            self.say(DO, f"The game doesn't know the AI's scripts yet. Add this line to {f} (make the file if there is none), then "
                         f"close the game and start it again:  +{lua}" + ("   The line there lacks its + in front." if mine else "")
                         + ("" if others else "   Or run this with --write."))

    def keys(self, game: Path) -> None:
        text = ""
        for f in [game / "dfhack-config" / "init" / "dfhack.init", *(game / "dfhack-config" / "init").glob("*.init")]:
            try:
                text += "\n".join(ln for ln in f.read_text(encoding="utf-8", errors="replace").splitlines() if not ln.strip().startswith("#")) + "\n"
            except OSError:
                pass
        lost = [(k, line) for k, line in KEYS if k.lower() not in text.lower()]
        if lost:
            self.say(NOTE, f"no key for the AI's window yet ({', '.join(k for k, _ in lost)}). Add to "
                           f"{game / 'dfhack-config' / 'init' / 'dfhack.init'} and start the game again:  " + "   and   ".join(line for _, line in lost)
                           + "   Without them: type gui/ai-overseer in DFHack's launcher.")
        else:
            self.say(OK, "the keys for the AI's window and its halt are set")

    def saves(self, game: Path) -> None:
        own = self.cfg.get("df_save_dir")
        if own and not Path(str(own)).is_dir() and not (game / "prefs" / "portable.txt").is_file():
            self.say(DO, f"config.json's \"df_save_dir\" is {own}, and there is no such folder: take the line out (the usual places are found "
                         "without it), or put the right folder in.")
        from dfhack import save_roots
        roots = save_roots(game)
        n = sum(1 for r in roots for p in r.glob("*/world.sav"))
        if n:
            self.say(OK, f"{n} save(s) found in {', '.join(map(str, roots))}")
        else:
            self.say(DO, "No saved fort yet. The AI takes over a fort, it doesn't found the world: in the game make a world (Create new world), "
                         "Start playing, Fortress, choose a place, Embark, and save once the dwarves stand there.")

    @staticmethod
    def theirs(game: Path) -> int | None:
        """The port the game itself is set to."""
        from util import load_json
        v = load_json(game / "dfhack-config" / "remote-server.json", {}).get("port")
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 < v < 65536 else None

    def port(self, game: Path | None) -> None:
        mine = self.cfg.get("dfhack_port")
        mine = mine if isinstance(mine, int) and not isinstance(mine, bool) else 5000
        if game:
            theirs = self.theirs(game)
            if theirs and theirs != mine:
                self.say(DO, f"The game listens on port {theirs} (its dfhack-config\\remote-server.json), config.json's \"dfhack_port\" says {mine}: "
                             f"put {theirs} there.")
            elif not theirs and mine != 5000:
                self.say(NOTE, f"The game has no port of its own written down (dfhack-config\\remote-server.json): the keeper starts it on {mine}, "
                               "but started by hand it listens on 5000, another fort's port. Let the keeper start it.")
        for f in sorted(self.root.parent.glob("*/config.json")):
            if f.parent.resolve() == self.root.resolve() or not (f.parent / "lua" / "ai-bridge.lua").is_file():
                continue
            from util import load_json
            c = load_json(f, {})
            if (c.get("dfhack_port") or 5000) == mine and not c.get("bench_slot") and self.cfg:
                self.say(DO, f"{f.parent} uses the same port ({mine}): each fort needs its own (\"dfhack_port\" 5001, 5002, ... and the same "
                             "number in its game's dfhack-config\\remote-server.json).")

    def rest(self) -> None:
        if (self.root / "STOP").exists():
            self.say(DO, f"There is a file named STOP in {self.root}: while it is there the AI does nothing. Delete it.")
        from night_guard import free_gb
        gb = free_gb(self.root)
        if gb is not None and gb < 10:
            self.say(DO, f"Only {gb:.0f} GB free on the disk of {self.root}: a save on a full disk is lost. Make room (10 GB or more).")

        self.memory()

    def memory(self) -> None:
        """(0.115) Room for this fort's game: by what it took before, else a careful guess. A note: it is no fault of the setup."""
        import subprocess

        import fort_memory
        free = fort_memory.free_gb()
        if free is None or not fort_memory.check_on():
            return
        gb, sure = fort_memory.need(fort_memory.book(self.root))
        more = max(0.0, gb - fort_memory.open_now(self.root, subprocess.run))
        told = f"This fort takes {gb:.1f} GB of memory ({'measured' if sure else 'a careful guess: not measured yet'}); {free:.1f} are free"
        if free < more + fort_memory.RESERVE_GB:
            self.say(NOTE, f"{told}: too little with {fort_memory.RESERVE_GB:g} kept free. Close programs, or let fewer forts run.")
        else:
            self.say(OK, told + ".")

    def live(self, game: Path | None) -> None:
        """The running game. Asked only when the rest stands: its answers would only repeat what is said above."""
        if any(lv == DO for lv, _ in self.rows):
            self.say(NOTE, "the running game was not asked: first the points above.")
            return
        from bridge import Bridge, BridgeError
        from dfhack import DFHack, DFHackError, GameNotRunning, configured_port
        from selftest import expected_bridge_version
        from util import same_path
        cfg = self.root / "config.json"
        try:
            df = DFHack.from_config(cfg)
            df.port = configured_port(cfg)
            info = Bridge(df).handshake()
        except GameNotRunning:
            if df.port != 5000 and game and not self.theirs(game):      # (0.118p) by hand it would listen on 5000: not heard here again
                self.say(DO, f"No game answers on port {df.port}, and this one has no port of its own written down: started by hand it listens on "
                             "5000. Close it if it is open and let the keeper start it:  python brain\\keeper.py --revive")
                return
            self.say(DO, "The game is not running, or runs without DFHack: start it from the \"DFHack\" entry in Steam (a copy: its own .exe).")
            return
        except (DFHackError, BridgeError, OSError, ValueError, KeyError) as e:
            known = "is not a recognized" in str(e) or "not found" in str(e).lower()
            self.say(DO, "The game runs, but the AI's scripts are not in it: it reads script-paths.txt only as it starts, so close it and start "
                         "it again." if known else f"The game runs, but does not answer rightly: {str(e)[:300]}")
            return
        want, have = expected_bridge_version(), info.get("bridge_version")
        if want and want != have:
            self.say(DO, f"The game runs scripts of version {have}, this folder has {want}: close the game and start it again.")
            return
        self.say(OK, f"the game answers: DFHack {info.get('dfhack_version')}, the AI's scripts {have}")
        try:
            out = df.run("lua", "print('AT=' .. dfhack.getDFPath()) print('FORT=' .. tostring(dfhack.isMapLoaded()))")
        except (DFHackError, OSError, ValueError) as e:
            # (0.118) said nothing, and the check ended with "Nothing is missing"
            self.say(DO, f"The game answered once and then no more ({str(e)[:200]}): which game it is and whether a fort is loaded was not seen. "
                         "Run this check again.")
            return
        at = re.search(r"AT=(.*)", out)
        if game and at and at.group(1).strip() and not same_path(at.group(1).strip(), game):
            self.say(DO, f"The game that answers is the one in {at.group(1).strip()}, not {game}: is the right one open, is its port its own?")
        elif "FORT=true" in out:
            self.say(OK, "a fort is loaded")
        else:
            self.say(DO, "The game is open, but no fort is loaded: load one (Continue active game).")


def words(rows: list[tuple[str, str]], say=print) -> int:
    for level, text in rows:
        if level != DO:
            say(f"[{level}] {text}")
    todo = [t for lv, t in rows if lv == DO]
    if not todo:
        say("Nothing is missing. Next:  python brain\\overseer.py  shows what the AI would do and changes nothing.")
        return 0
    say(f"\nStill missing ({len(todo)}), in this order:")
    for i, t in enumerate(todo, 1):
        say(f"  {i}. {t}")
    return 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="setup_check.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="make config.json and add the script-paths.txt line where they are missing")
    ap.add_argument("--game", type=Path, help="the folder of this fort's Dwarf Fortress, when it is not Steam's")
    ap.add_argument("--steam", type=Path, help="Steam's folder, when it isn't found")
    a = ap.parse_args(argv)
    if a.game and not (a.game / EXE).is_file():
        print(f"There is no {EXE} in {a.game}.")
        return 1
    return words(Check(ROOT, [a.steam] if a.steam else None, a.game, a.write).run())


if __name__ == "__main__":
    sys.exit(main())
