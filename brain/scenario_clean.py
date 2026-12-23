"""(0.106.2) `scenario_bench.py clean`: the copies of a save the bench's runs left
behind (hundreds of MB each), listed with their sizes, or deleted.

What may go, all of it: a real folder (no link) straight in the game's own save
folder, named "AI Run ...", holding the mark the bench wrote (ai-scenario.json) with
a run id of the bench's and this very folder's name. A copy carried on by hand under
another name, scenario.py's own copies, a folder without the mark: never. Nothing
is deleted while a game of that folder runs, or when that can't be told, nor a
copy whose slot has a keeper or a run at work."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

PREFIX = "AI Run "
YOUNG_S = 120                # a mark this new without its slot's name: perhaps a run just starting


def is_link(p: Path) -> bool:
    return p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction())


def size(folder: Path) -> int:
    n = 0
    for d, dirs, files in os.walk(folder):          # (links aren't followed)
        for f in files:
            try:
                n += os.lstat(os.path.join(d, f)).st_size
            except OSError:
                pass
    return n


def mark(folder: Path) -> tuple[dict | None, str]:
    """(the bench's mark, "") of a folder that may go, or (None, why not)."""
    from scenario_mark import COPY_FILE
    f = folder / COPY_FILE
    if not folder.name.startswith(PREFIX):
        return None, "not named as a run's copy"
    if is_link(folder) or not folder.is_dir():
        return None, "no real folder (a link)"
    if is_link(f) or not f.is_file():
        return None, f"no {COPY_FILE}: not known to be the bench's"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, f"its {COPY_FILE} can't be read"
    if not isinstance(d, dict) or not str(d.get("run_id")).startswith("scn-") or not d.get("scenario"):
        return None, "marked by another tool, not by the bench"
    if d.get("copy") != folder.name:
        return None, f"its {COPY_FILE} names another folder ({d.get('copy')})"
    return d, ""


def running(game: Path) -> str | None:
    """Why the game of this folder may be at work, or None."""
    import revive
    for exe in {str(game / "Dwarf Fortress.exe"), str(game.resolve() / "Dwarf Fortress.exe")}:
        pids = revive._exe_pids(exe, subprocess.run)
        if pids is None:
            return "whether this game runs can't be told"
        if pids:
            return f"this game is running (process {', '.join(map(str, pids))})"
    return None


def _writable(func, path, _exc) -> None:
    os.chmod(path, stat.S_IWRITE | stat.S_IREAD)     # (a file marked read-only)
    func(path)


def _rmtree(p: Path) -> None:
    import sys
    shutil.rmtree(p, **({"onexc": _writable} if sys.version_info >= (3, 12) else {"onerror": _writable}))


def remove(folder: Path) -> None:
    """All of it, the mark last: a deletion that broke off can be done again."""
    from scenario_mark import COPY_FILE
    for p in sorted(folder.iterdir()):
        if p.name == COPY_FILE:
            continue
        if p.is_dir() and not is_link(p):
            _rmtree(p)
        else:
            try:
                p.unlink()
            except PermissionError:
                if is_link(p):
                    p.rmdir()                        # (a junction: the link alone)
                else:
                    _writable(os.unlink, p, None)
    (folder / COPY_FILE).unlink()
    folder.rmdir()


def delete(folder: Path, game: Path) -> str | None:
    """Deletes one copy; the reason when it did not. Everything is looked at again here."""
    d, why = mark(folder)
    if d is None:
        return why
    why = running(game)
    if why:
        return why
    lock = None
    logs = Path(d["slot"]) / "logs" if d.get("slot") else None
    if logs is not None and logs.is_dir():
        from util import folder_lock
        lock = folder_lock(logs)
        if lock is None:
            return f"a keeper or a run is at work in its slot ({d['slot']})"
    try:
        from scenario_mark import COPY_FILE
        if lock is None and abs(time.time() - (folder / COPY_FILE).stat().st_mtime) < YOUNG_S:
            return "made this minute: a run may be starting"
        remove(folder)
    except OSError as e:
        return f"not all of it could be deleted: {e}"
    finally:
        if lock is not None:
            lock.close()
    return None


def mb(n: int) -> str:
    return f"{n / 1e6:,.0f} MB"


def main(game_dir, really: bool = False, out=print) -> int:
    game = Path(game_dir)
    root = game / "save"
    if not root.is_dir():
        out(f"No save folder at {root}")
        return 3
    own, others = [], []
    for p in sorted(root.iterdir()):
        if p.name.startswith(PREFIX):
            d, why = mark(p)
            (own if d else others).append((p, d if d else why))
    total, freed, bad = 0, 0, 0
    if not own:
        out(f"No copy of the bench's in {root}")
    for p, d in own:
        n = size(p)
        total += n
        if not really:
            out(f"{mb(n):>10}  {p.name}")
            continue
        why = delete(p, game)
        if why:
            bad += 1
            out(f"{mb(n):>10}  KEPT     {p.name}: {why}")
        else:
            freed += n
            out(f"{mb(n):>10}  deleted  {p.name}")
    for p, why in others:
        out(f"{'':>10}  left alone: {p.name}: {why}")
    if really:
        out(f"{len(own) - bad} deleted ({mb(freed)}), {bad} kept.")
        return 1 if bad else 0
    if own:
        out(f"{len(own)} {'copy' if len(own) == 1 else 'copies'}, {mb(total)}. Nothing was deleted; add --delete to delete them for good.")
    return 0
