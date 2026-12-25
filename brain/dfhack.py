"""Talk to a running Dwarf Fortress + DFHack from Python.

For now this goes through dfhack-run.exe (the same tool you tested by hand).
Later we can swap in a direct connection to DFHack's remote server on port 5000
without changing the code that calls these functions.
"""

from __future__ import annotations

import json
import os
import errno
import socket
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"


def read_config(path: Path | None = None) -> dict:
    """(13c) config.json as a dict ({} when it is missing, unreadable or not
    an object). `path` defaults to CONFIG_PATH as it is at the call (tests
    point it elsewhere)."""
    from util import load_json
    return load_json(CONFIG_PATH if path is None else path, {})


def write_atomic(path: Path, text: str, sure: bool = False) -> None:
    """(0.100) Write a file whole or not at all: to a temporary file beside it,
    then swapped in. The keeper may kill a stuck overseer mid-write, and a
    half-written report, index or last-fort file lost history or split a
    fort's logs. (0.108.1) `sure`: on the disk before the swap. Windows writes
    the swap first and the text up to half a minute later: after the blue screen
    of 23 Dec, 03:42, five of six memory.json were zeros from end to end. For the
    few files a restart needs; it costs some ms."""
    path = Path(path)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            if sure:
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
        # (review) Windows refuses the swap while another program has the
        # file open (the reviver reading last-fort.json, a virus scan): a
        # few short tries, then the error; the temporary file never stays
        for attempt in range(5):
            try:
                tmp.replace(path)
                return
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.05 * (attempt + 1))
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def logs_dir() -> Path:
    """(13c) The logs folder: DFAI_LOG_DIR if set (tests/run_all.py points it
    at a temporary folder, so tests no longer write fake soak rows and probe
    files into the real logs), else DF-AI\\logs."""
    return Path(os.environ.get("DFAI_LOG_DIR") or PROJECT_ROOT / "logs")


def save_roots(df_path: str | Path | None) -> list[Path]:
    """(0.99.13) Where Dwarf Fortress keeps saves, most likely first: config's
    df_save_dir if set, DF's user folder (%APPDATA%\\Bay 12 Games\\Dwarf
    Fortress\\save, where the Steam game saves unless it runs portable), then
    the game's own folder (portable saves). The tools used only the last one,
    which on this PC holds 2023 saves: the backups copied those, and the test
    copies landed where the game doesn't look."""
    roots: list[Path] = []
    cfg = read_config()
    if cfg.get("df_save_dir"):
        roots.append(Path(cfg["df_save_dir"]))
    # (0.105.42) a portable copy (prefs/portable.txt) saves only in its own
    # folder: the user folder there holds another game's saves under the same
    # names ("autosave 2", "region4"), and on 13 Nov C's and D's keepers picked
    # A's newer one from it and loaded A's fort into their games
    if df_path and (Path(df_path) / "prefs" / "portable.txt").is_file():
        # (0.105.48, K17) ... and config's df_save_dir is not put first there:
        # config.example.json names the user folder, so a copied config made
        # the backups and the revive's candidates another game's saves
        own = Path(df_path) / "save"
        return [own] if own.is_dir() else []
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append(Path(appdata) / "Bay 12 Games" / "Dwarf Fortress" / "save")
    if df_path:
        roots.append(Path(df_path) / "save")
    out: list[Path] = []
    for r in roots:
        if r.is_dir() and r not in out:
            out.append(r)
    return out


def save_root(df_path: str | Path | None, save_dir: str | None = None) -> Path | None:
    """The save folder that holds `save_dir` (the newest copy when both do),
    else the likeliest one."""
    roots = save_roots(df_path)
    if save_dir:
        having = [r for r in roots if (r / save_dir).is_dir()]
        if len(having) == 1:
            return having[0]
        if having:
            from backup import folder_mtime
            return max(having, key=lambda r: folder_mtime(r / save_dir))
    return roots[0] if roots else None


class DFHackError(RuntimeError):
    """Raised when DFHack can't be reached or a command fails."""


ACCESS_VIOLATION = {3221225477, -1073741819}   # 0xC0000005, unsigned and signed


class GameNotRunning(DFHackError):
    """Dwarf Fortress (with DFHack) isn't running, so nothing answered."""


class NotStarted(DFHackError):
    """(0.105.40 review) dfhack-run could not be started at all (the program
    gone, a command line too long): nothing reached the game."""


def not_started(e: OSError) -> bool:
    """(0.105.40 review) An OSError of starting the process itself: the
    program missing (FileNotFoundError), or the command line too long
    (Windows' error 206, POSIX E2BIG)."""
    return (isinstance(e, FileNotFoundError) or getattr(e, "winerror", None) == 206
            or getattr(e, "errno", None) == errno.E2BIG)


class NoAnswer(DFHackError):
    """(0.105.40 review) dfhack-run started but gave no answer in time: what
    it carried may have run."""


def configured_port(path: Path = CONFIG_PATH) -> int | None:
    """(0.105.1) The DFHack port this DF-AI folder talks to: config.json's
    "dfhack_port" (two games side by side: each DF-AI copy names its own
    game's port), else the DFHACK_PORT environment variable, else None (DFHack's
    default, 5000). DFHack's server and dfhack-run both read DFHACK_PORT first."""
    v = read_config(Path(path)).get("dfhack_port")
    if isinstance(v, int) and 0 < v < 65536:
        return v
    try:
        v = int(os.environ.get("DFHACK_PORT") or 0)
        return v if 0 < v < 65536 else None
    except ValueError:
        return None


def port_env(port: int | None) -> dict | None:
    """(0.105.1) The environment for dfhack-run and a game this folder starts:
    DFHACK_PORT set to its port (None: the inherited environment unchanged)."""
    if not port:
        return None
    env = dict(os.environ)
    env["DFHACK_PORT"] = str(port)
    return env


DEFAULT_PORT = 5000          # DFHack's RPC server (dfhack-run talks to it), unless DFHACK_PORT says otherwise
PROBE_TIMEOUT_S = 3.0      # (0.105.151 merge) Windows retries a refused localhost connect for ~2 s before it says refused; a listening port answers at once
PROBE_AFTER_OK_S = 30.0      # a call answered this recently: the game is up, no probe
_REAL_RUN = subprocess.run   # (item18) a test that fakes subprocess.run gets no probe


def port_listening(port: int, timeout: float = PROBE_TIMEOUT_S) -> bool | None:
    """(item18) Is DFHack's RPC port listening on this PC? True, False (the
    connection refused: nothing there, the game closed), or None (the probe
    itself failed or timed out: unknown, the caller spawns dfhack-run as
    before). C, 5 Dec: dfhack-run spawned while DF was closed (planned
    restarts every 3 h, resets) crashed in MSVCP140: 80 Windows crash reports."""
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout):
            return True
    except ConnectionRefusedError:
        return False
    except (OSError, ValueError):
        return None


@dataclass
class DFHack:
    dfhack_run: Path
    timeout_s: float = 10.0
    port: int | None = None             # (0.105.1) config "dfhack_port"; None: DFHack's default
    # (item18) port -> True/False/None (port_listening); "auto": the real probe
    # unless subprocess.run is faked (tests); None: never probed
    port_probe: Callable | str | None = "auto"
    _ok_at: float | None = field(default=None, repr=False, compare=False)

    def probe_port(self) -> int:
        """The port dfhack-run will talk to: config's, else DFHACK_PORT, else 5000."""
        if self.port:
            return int(self.port)
        try:
            v = int(os.environ.get("DFHACK_PORT") or 0)
        except ValueError:
            v = 0
        return v if 0 < v < 65536 else DEFAULT_PORT

    def game_down(self) -> bool:
        """(item18) True only when the probe says nothing listens on DFHack's
        port (never on a probe error: fail open). Skipped while a call answered
        in the last PROBE_AFTER_OK_S (each probe is a connection DFHack's server
        drops), when dfhack-run is missing (NotStarted says that), and when
        subprocess.run is faked and no probe was given."""
        probe = self.port_probe
        if probe == "auto":
            probe = port_listening if subprocess.run is _REAL_RUN else None
        if not callable(probe):
            return False
        if self._ok_at is not None and 0 <= time.monotonic() - self._ok_at < PROBE_AFTER_OK_S:
            return False
        try:
            if not Path(self.dfhack_run).exists():
                return False
            return probe(self.probe_port()) is False
        except Exception:
            return False

    @classmethod
    def from_config(cls, path: Path = CONFIG_PATH) -> "DFHack":
        if not path.exists():
            raise DFHackError(
                f"Missing {path.name}. Copy config.example.json to config.json "
                "and set the path to dfhack-run.exe."
            )
        cfg = json.loads(path.read_text(encoding="utf-8"))
        exe = Path(cfg["dfhack_run"])
        # (0.100, security pass) the program itself: a .bat or .cmd wrapper
        # would hand the JSON (game text in it) to cmd.exe to parse again
        if exe.suffix.lower() not in (".exe", ""):
            raise DFHackError(f"dfhack_run must be dfhack-run.exe itself, not {exe.name}")
        if not exe.exists():
            raise DFHackError(f"dfhack-run not found at: {exe}")
        return cls(dfhack_run=exe, timeout_s=float(cfg.get("timeout_s", 10.0)), port=configured_port(path))

    def run(self, *args: str, timeout: float | None = None) -> str:
        """Run a DFHack command or script in the live game and return its output.
        timeout: this call's own limit (the full report at a low frame rate
        takes longer than a command); default the config's timeout_s."""
        limit = timeout or self.timeout_s
        if self.game_down():
            # (item18) nothing listens on DFHack's port: dfhack-run is not spawned
            # (it crashed in MSVCP140 with the game closed, 80 crash reports on 5 Dec)
            raise GameNotRunning(
                "Dwarf Fortress isn't running (nothing listens on DFHack's port "
                f"{self.probe_port()}). Start it from the DFHack entry in Steam."
            )
        said = self._by_line(args, limit)       # (0.112) over DFHack's port itself: no program started
        if said is not None:
            return said
        try:
            proc = subprocess.run(
                [str(self.dfhack_run), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=limit,
                env=port_env(self.port),        # (0.105.1) this folder's game, when two run
            )
        except subprocess.TimeoutExpired as e:
            self._ok_at = None              # (item18) probe again before the next spawn
            raise NoAnswer(f"DFHack did not answer within {limit}s") from e
        except OSError as e:
            # (0.100) Windows couldn't start it (the program gone mid-run, a
            # command line over 32K): one failed call, not a crashed cycle.
            # (0.105.40 review) NotStarted only when the process itself could
            # not be made: nothing reached the game. Any other OSError (later,
            # talking to it) may come after the game ran the command
            if not_started(e):
                raise NotStarted(f"couldn't run dfhack-run: {e}") from e
            raise DFHackError(f"couldn't run dfhack-run: {e}") from e

        output = (proc.stdout or "") + (proc.stderr or "")
        # dfhack-run says "Could not connect" (exit 2) when nothing listens; on
        # Windows it can also crash outright when the game is closed (exit
        # 0xC0000005, an access violation, with no output: seen Oct 23)
        if ((proc.returncode == 2 and "Could not connect" in output)
                or (proc.returncode in ACCESS_VIOLATION and not output.strip())):
            self._ok_at = None              # (item18) probe again before the next spawn
            raise GameNotRunning(
                "Dwarf Fortress isn't running (or DFHack isn't loaded). "
                "Start it from the DFHack entry in Steam."
            )
        if proc.returncode != 0:
            raise DFHackError(
                f"dfhack-run exited with code {proc.returncode}:\n{output.strip()}"
            )
        self._ok_at = time.monotonic()      # (item18) the game answered: no probe for a while
        return output

    def _by_line(self, args: tuple, limit: float) -> str | None:
        """(0.112) The call over DFHack's own port (direct_line); None: nothing was sent, dfhack-run does it.
        Its errors are the ones dfhack-run's end would have raised."""
        if subprocess.run is not _REAL_RUN and not callable(self.port_probe):
            return None                          # (a test's own dfhack-run)
        import direct_line as L
        port = self.probe_port()
        if not L.fit(port, args) or not Path(self.dfhack_run).exists():
            return None
        try:
            code, output = L.call(port, args, limit if L.line(port)["proved"] else min(limit, L.TRIAL_S))
        except L.NotSent as e:
            if not e.refused:
                L.fault(port)
            else:                                # (proved or not: no program is started against a closed port)
                self._ok_at = None               # nobody listens: the game is closed (dfhack-run would say so, or crash)
                raise GameNotRunning("Dwarf Fortress isn't running (nothing listens on DFHack's port "
                                     f"{port}). Start it from the DFHack entry in Steam.") from e
            return None
        except TimeoutError as e:
            self._ok_at = None
            if not L.line(port)["proved"]:
                L.fault(port)
                return None
            raise NoAnswer(f"DFHack did not answer within {limit}s") from e
        except L.Broken as e:
            L.fault(port)
            self._ok_at = None
            if not L.line(port)["proved"]:
                return None                      # (only a read was tried: dfhack-run asks again)
            raise DFHackError(f"the line to DFHack broke: {e}") from e
        if not L.line(port)["proved"]:
            if code or not L.readable(output):
                L.fault(port)
                return None
            L.line(port)["proved"] = True
        if code:
            raise DFHackError(f"DFHack answered with code {code}:\n{output.strip()}")
        self._ok_at = time.monotonic()
        return output

    def run_json(self, *args: str, timeout: float | None = None) -> dict:
        """Run a script that prints one line of JSON and return it parsed."""
        output = self.run(*args, timeout=timeout) if timeout else self.run(*args)
        for line in reversed(output.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                return json.loads(line)
        raise DFHackError(f"No JSON in output of {' '.join(args)}:\n{output.strip()}")
