"""(0.109.2) "Save the game before each new level": the level waits until the
save is on the disk. DFHack's quicksave only asks for one (DF writes it over
the next frames), and the project was marked saved at the asking.

memory.saved_before holds "asked:<time>:<project>" from the asking on, the
project alone once its save was seen (kept in the save, so a restart of the
overseer goes on waiting, and a co-pilot Yes isn't asked for twice). One save
serves whichever level comes next: two asked for in one cycle each called for
its own, over and over, and neither ever started.
"""

from __future__ import annotations

import time
from pathlib import Path

STABLE_S = 10               # the save's folder unchanged this long: written whole
ASK_AGAIN_S = 600           # no save by then: asked for again


def _parts(mark) -> tuple[float | None, str]:
    """(when it was asked for, or None: the save was seen; the project)"""
    if isinstance(mark, str) and mark.startswith("asked:"):
        at, _, pid = mark[6:].partition(":")
        try:
            return float(at), pid
        except ValueError:
            return None, ""
    return None, mark if isinstance(mark, str) else ""


def chosen(memory, pid: str) -> bool:
    """This project was agreed to: its save was asked for or made."""
    return bool(pid) and _parts(memory.saved_before)[1] == pid


def written(root, save_dir: str, asked: float, now: float) -> bool:
    """A whole save of this fort's on the disk, written since `asked`."""
    from backup import _ours, folder_mtime, save_mtime
    p = _ours(Path(root), save_dir, asked)
    try:
        return p is not None and save_mtime(p) >= asked - 2 and now - folder_mtime(p) >= STABLE_S
    except OSError:
        return False


def ready(memory, pid: str, df_path, save_dir, ask, say, now: float | None = None) -> bool:
    """True: the level may start. Else the save is asked for (`ask`, which may
    raise) or waited for. Where the saves are kept isn't known: nothing to look
    at, so the asking counts, as it did before."""
    from dfhack import save_root
    now = time.time() if now is None else now
    at, held = _parts(memory.saved_before)
    if held == pid and at is None:
        return True
    root = save_root(df_path, save_dir) if df_path and isinstance(save_dir, str) and save_dir else None
    # (the save another level asked for serves this one too)
    if held and at is not None and 0 <= now - at and (held == pid or now - at < ASK_AGAIN_S):
        if (root is None and (held == pid or now - at >= STABLE_S)) or root is not None and written(root, save_dir, at, now):
            memory.saved_before = pid
            return True
        if now - at < ASK_AGAIN_S:
            say("  the save before the new level isn't on the disk yet; the level waits")
            return False
        if root is not None and not (Path(root) / save_dir).is_dir():
            say(f"  no save folder {save_dir} found to look at: the new level starts without knowing it was saved")
            memory.saved_before = pid
            return True
        say(f"  no new save on the disk {ASK_AGAIN_S // 60} minutes after it was asked for: asked for again")
    ask()
    memory.saved_before = f"asked:{int(now)}:{pid}"
    say("  saving the game before digging a new level; it starts once the save is on the disk")
    return False
