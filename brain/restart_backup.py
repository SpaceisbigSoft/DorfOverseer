"""(0.109.1) A copy of the save at each planned restart, while the game is closed.

DF's three autosaves span about an hour of play (24 Dec: a year in ~2 h) and
the day's copy (brain/backup.py) was nine hours old by morning. The keeper has
just waited for a save to be written and closed the game: the one moment the
folder surely isn't written to. It is copied into backups/ like the day's copy
(same place, same mark, so the reviver's restore finds it), marked "restart":
the newest KEEP of those stay, under MAX_MB, beside the day's and week's
copies, which they neither push out nor count for. The day's copy
keeps its own clock (backups/last.json is not touched, so the run check
still comes once a day). Off: config.json "restart_backup_on": false.
"""

from __future__ import annotations

import shutil
import time
from datetime import datetime
from pathlib import Path

import backup

KEEP = 5                     # the last restarts' copies kept (some 15 h)
MAX_MB = 450                 # ... and under this together (a save is ~65 MB)
FREE_MIN = 5_000_000_000     # the disk keeps this much free
KIND = "restart"


def is_restart(copy: Path) -> bool:
    return (backup.copy_fort(copy) or {}).get("kind") == KIND


def thin(copies: list) -> int:
    """The oldest restart copies past KEEP or MAX_MB removed (the newest always stays). How many stay."""
    order = sorted(copies, key=lambda c: (backup.copy_time(c) or 0.0, c.name), reverse=True)
    total = kept = 0
    for c in order:
        total += backup.tree_size(c)
        if kept and (kept >= KEEP or total > MAX_MB * 1_000_000):
            backup._remove_copy(c)
            total = float("inf")        # and every older one
        else:
            kept += 1
    return kept


def _free(p: Path) -> int:
    return shutil.disk_usage(p).free


def take(src: Path | None, now: float | None = None, cfg: dict | None = None) -> str | None:
    """Copy the save folder `src` (the game closed). A line for the log, or
    None (switched off, no fort pinned, no save). Raises nothing."""
    try:
        return _take(src, time.time() if now is None else now, cfg)
    except Exception as e:  # noqa: BLE001  (a copy never stops the restart)
        return f"no copy of the save at this restart ({type(e).__name__}: {str(e)[:120]})"


def _take(src, now, cfg) -> str | None:
    if cfg is None:
        from dfhack import read_config
        cfg = read_config()
    if (cfg if isinstance(cfg, dict) else {}).get("restart_backup_on", True) is False:
        return None
    import pin
    p = pin.current()
    if not p or src is None or not Path(src).is_dir():
        return None
    src = Path(src)
    if not backup.safe_save_dir(src.name):
        return f"no copy of the save: its folder name {src.name[:40]!r} isn't a plain folder name"
    import save_check
    why = save_check.damage(src)
    if why:
        return f"no copy of the save '{src.name}': {why}"
    size = backup.tree_size(src)
    backup.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if _free(backup.BACKUP_DIR) < size + FREE_MIN:
        return "no copy of the save: under 5 GB free on the disk"
    root = backup.BACKUP_DIR / src.name
    dest = root / datetime.fromtimestamp(now).strftime("%Y-%m-%d %H%M")
    if dest.exists():
        return None
    part = dest.with_name(dest.name + ".partial")
    shutil.rmtree(part, ignore_errors=True)
    try:
        before = backup.folder_mtime(src)
        shutil.copytree(src, part)
        if backup.folder_mtime(src) > before or backup.tree_size(part) != size:
            shutil.rmtree(part, ignore_errors=True)
            return "no copy of the save: it changed while it was copied"
        backup._rename(part, dest)
    except OSError as e:
        shutil.rmtree(part, ignore_errors=True)
        return f"couldn't copy the save to {dest} ({e})"
    run = pin.run_id()              # as the restore looks for it (revive.restore_from_backup), not the pin's own
    fort = {"world": p["world"], "site_id": p["site"], "fort_run": run}
    backup._write_fort_mark(dest, fort, src.name, backup.save_mtime(src), kind=KIND)
    ours = backup.copies_of(p["world"], p["site"], None, run=run)
    kept = thin([c for c in ours if is_restart(c)])
    return f"a copy of the save ({src.name}, {size / 1e6:.0f} MB) is in {dest}; the last {kept} restarts' kept"
