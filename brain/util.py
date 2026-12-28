"""(0.105.25, 13c) Small helpers the brain's modules shared as copies.

    load_json(path, default)   a JSON file, or the default when it is missing,
                               unreadable or of another type
    YEAR_TICKS, date_tick(d)   the game's clock: a date's absolute tick
    folder_lock(dir)           the folder's single-run lock (keeper.py, and a
                               manual overseer.py --autopilot)
    same_path(a, b)            two paths name the same folder (Windows' case
                               and slashes ignored)
    own_df_folder()            this DF-AI folder's own game folder (config's
                               df_launch .exe's folder), or None
    paced_age(since, now)      a hold's age when DF's speed cap is raised

`_d` / `_l` (a dict or list, else an empty one) live in digest.py; config.json
is read by dfhack.read_config.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

DAY_TICKS = 1200
YEAR_TICKS = 403200        # 12 months x 28 days x 1200 ticks


def date_tick(date) -> int:
    """A report date's absolute tick (year * YEAR_TICKS + tick); 0 for what
    is missing."""
    d = date if isinstance(date, dict) else {}
    return int(d.get("year") or 0) * YEAR_TICKS + int(d.get("tick") or 0)


def load_json(path, default=None):
    """The JSON in `path`; `default` when the file is missing or unreadable,
    or (a dict or list default) when it holds another type."""
    try:
        v = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    if isinstance(default, (dict, list)) and not isinstance(v, type(default)):
        return default
    return v


LOCK_NAME = "keeper.lock"


def folder_lock(folder: Path):
    """An open, locked file (`folder`/keeper.lock) while this process runs,
    or None when another process holds it. Close the file to let go. One
    autopilot per DF-AI folder: two would fight over the fort, its memory,
    the journal and the token count."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    f = open(folder / LOCK_NAME, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def lock_held(folder: Path) -> bool:
    """(0.118) Another process holds the folder's lock: the keeper's overseer or an autopilot runs."""
    try:
        lock = folder_lock(folder)
    except OSError:
        return False
    if lock is None:
        return True
    lock.close()
    return False


def _norm_path(p) -> str:
    s = str(p or "").strip().strip('"').replace("\\", "/")
    while len(s) > 1 and s.endswith("/") and not s.endswith(":/"):
        s = s[:-1]
    return os.path.normpath(s).replace("\\", "/").lower() if s else ""


def same_path(a, b) -> bool:
    """(0.105.48, K17) `a` and `b` name the same folder: DF's getDFPath and
    config.json may differ in case, slashes and a trailing slash. False when
    either is empty."""
    na, nb = _norm_path(a), _norm_path(b)
    return bool(na) and na == nb


def own_df_folder() -> str | None:
    """(0.105.48, K17) This DF-AI folder's own Dwarf Fortress folder: the
    folder of config.json's "df_launch" when it names the game's .exe; None
    for a steam:// link or no df_launch (then the game can't be told from
    the other five on the PC, and nothing is checked)."""
    try:
        from dfhack import read_config
        cmd = read_config().get("df_launch")
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(cmd, str) or not cmd.strip().lower().endswith(".exe"):
        return None
    s = cmd.strip().strip('"').replace("\\", "/")
    parent = s.rpartition("/")[0]
    return parent or None


def state_tick(state: dict) -> int:
    """A report's absolute tick, strictly (planner_core.abs_tick's twin, for
    the modules below the planner): a report without its date raises."""
    d = state["date"]
    return d["year"] * YEAR_TICKS + d["tick"]


# ---------------------------------------------------------------------------
# (r6 c2, 13c) The small type checks and config lookups the brain's modules
# each kept a copy of (`_int`, `_num`, `_c`, `_clamp`, `_d`, `_l`, ...). A
# module imports the one its copy was, under its old name (e.g.
# `from util import int_or_zero as _int`), so `module._int` still works and
# each caller keeps its exact behaviour. Where a module's copy differed from
# all of these it stays in that module, marked "kept local".
# ---------------------------------------------------------------------------

def as_dict(v) -> dict:
    """`v` when it is a dict, else an empty one (the old `_d`)."""
    return v if isinstance(v, dict) else {}


def as_list(v) -> list:
    """`v` when it is a list, else an empty one (the old `_l`)."""
    return v if isinstance(v, list) else []


def is_int(v) -> bool:
    """A whole number (bool is not one)."""
    return isinstance(v, int) and not isinstance(v, bool)


def int_or_none(v) -> int | None:
    """`v` when it is an int (not a bool), else None."""
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def int_or_zero(v) -> int:
    """`v` when it is an int (not a bool), else 0."""
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def int_or(v, default=None):
    """`v` when it is an int (not a bool), else `default`."""
    return v if isinstance(v, int) and not isinstance(v, bool) else default


def whole_or_none(v) -> int | None:
    """An int, or a float with no fraction as an int; None for the rest
    (bool included)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return None


def trunc_or_zero(v) -> int:
    """A number (not a bool) cut to an int; 0 for the rest."""
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def is_num(v) -> bool:
    """An int or a float (bool is not one)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def num_or_none(v):
    """`v` when it is an int or a float (not a bool), else None."""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def float_or_none(v) -> float | None:
    """A number (not a bool) as a float, else None."""
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def clamp(v, lo, hi):
    """`v` held within lo..hi."""
    return max(lo, min(hi, v))


def _planner_config() -> dict:
    # loaded when first asked: util is also used by modules below the planner
    from planner_config import PLANNER_CONFIG
    return PLANNER_CONFIG


def conf_get(cfg: dict, k: str):
    """cfg's `k`, else PLANNER_CONFIG's (which must have `k`, even when cfg
    has it: `cfg.get(k, PLANNER_CONFIG[k])`)."""
    return cfg.get(k, _planner_config()[k])


def conf_lookup(cfg: dict, k: str):
    """cfg's `k` when cfg has it, else PLANNER_CONFIG's (which then must
    have it)."""
    return cfg[k] if k in cfg else _planner_config()[k]


def conf_soft(cfg: dict | None, k: str):
    """cfg's `k` (cfg may be None), else PLANNER_CONFIG's, else None."""
    return (cfg or {}).get(k, _planner_config().get(k))


def site_of(key: str) -> str:
    """A fort key's site (what follows its last "#")."""
    return str(key).rpartition("#")[2]


def date_text(state: dict) -> str:
    """A report's date as "day month yYEAR"."""
    d = as_dict(state.get("date"))
    return f"{d.get('day')} {d.get('month')} y{d.get('year')}"


def state_run(path: Path) -> str | None:
    """(0.105.26) The run a kept season state belongs to: its leading "_run"
    (None for one kept before runs were marked)."""
    try:
        with open(path, "rb") as f:
            head = f.read(200).decode("utf-8", "replace")
    except OSError:
        return None
    m = re.match(r'\{"_run": "([^"]*)"', head)
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# (0.106 fps) The holds' pace. Many holds are kept in real seconds because a
# game day passes in ~12 s at DF's default 100 ticks a second. With the cap
# raised (brain/game_speed.py) the same seconds are three or five times the
# game days: a well shut, a dwarf's release or a survey held for years. Paced
# seconds count a stretch at a raised cap by its game ticks at HOLD_TPS, never
# slower than the real clock; at DF's default cap they are the real seconds,
# exactly. f_fps notes the clock each cycle (pace_note). Only for holds that
# stand for game time: a hold against flip-flop in thinking cycles, and a
# guard on the real world (a dead brain, a save, a popup) stay in real seconds.
# ---------------------------------------------------------------------------
HOLD_TPS = 100.0            # DF's default cap: the speed the holds were set at
PACE_MARKS = 600            # (wall, extra seconds) points kept; the older half is thinned past it
PACE_TICKS_MAX = 2000       # more ticks a second than this: another save was loaded, not speed
_PACE: dict = {"raised": False, "last": None, "marks": []}


def pace_reset() -> None:
    _PACE.update(raised=False, last=None, marks=[])


def _paced_on() -> bool:
    return bool(_planner_config().get("fps_on", True))


def pace_raised() -> bool:
    """DF's cap is over its default now, as last noted (and fps_on)."""
    return _PACE["raised"] and _paced_on()


def pace_behind(tick) -> bool:
    """The game is before the last tick noted: an older save was loaded."""
    last = _PACE["last"]
    return last is not None and is_num(tick) and tick < last[1]


def pace_note(wall, tick, cap) -> None:
    """The clock and the game's tick now, and DF's cap in force (None: not known,
    counted as the default: the holds then last their real seconds, the longer)."""
    raised = is_num(cap) and cap > HOLD_TPS
    last, marks = _PACE["last"], _PACE["marks"]
    _PACE["raised"] = raised
    if not (is_num(wall) and is_num(tick)):
        return
    _PACE["last"] = (wall, tick, raised)
    if last is None:
        return
    dw, dt = wall - last[0], tick - last[1]
    if not (raised or last[2]) or dw <= 0 or dt <= 0 or dt > dw * PACE_TICKS_MAX:
        return
    more = dt / HOLD_TPS - dw
    if more <= 0:
        return
    before = marks[-1][1] if marks else 0.0
    if not marks or marks[-1][0] < last[0]:
        marks.append((last[0], before))
    marks.append((wall, before + more))
    if len(marks) > PACE_MARKS:
        half = len(marks) // 2
        marks[:half] = marks[:half][::2]


def _pace_extra(wall) -> float:
    marks = _PACE["marks"]
    if not marks or wall <= marks[0][0]:
        return marks[0][1] if marks else 0.0
    if wall >= marks[-1][0]:
        return marks[-1][1]
    import bisect
    i = bisect.bisect_right(marks, wall, key=lambda m: m[0])
    (w0, e0), (w1, e1) = marks[i - 1], marks[i]
    return e0 + (e1 - e0) * (wall - w0) / (w1 - w0) if w1 > w0 else e1


def paced_age(since, now) -> float:
    """The seconds from `since` to `now` (wall clock) as a hold counts them: the
    real ones, and at a raised cap the game's ticks at HOLD_TPS when that is more."""
    if now <= since or not _PACE["marks"] or not _paced_on():
        return now - since
    return (now - since) + (_pace_extra(now) - _pace_extra(since))


def hold_fps(fps):
    """The ticks a second a wait in real minutes is turned into game ticks at:
    the measured ones, but at a raised cap never more than HOLD_TPS."""
    return min(fps, HOLD_TPS) if pace_raised() and is_num(fps) else fps


def pace_saved(n: int = 24) -> dict:
    """The clock for the fort's memory (a restart in the middle of a hold)."""
    marks = _PACE["marks"]
    if not marks:
        return {}
    step = max(1, -(-len(marks) // n))
    keep = marks[::-1][::step][::-1]
    last = _PACE["last"]
    return {"m": [[round(w, 1), round(e, 1)] for w, e in keep], "last": list(last) if last else None}


def pace_loaded(d) -> None:
    """Taken back after a restart; a clock already running, or a bad record, is left."""
    if _PACE["marks"] or not isinstance(d, dict):
        return
    m = [(r[0], r[1]) for r in as_list(d.get("m")) if isinstance(r, (list, tuple)) and len(r) == 2
         and is_num(r[0]) and is_num(r[1])]
    if not m or any(b[0] < a[0] or b[1] < a[1] for a, b in zip(m, m[1:])):
        return
    _PACE["marks"] = m
    last = d.get("last")
    if (_PACE["last"] is None and isinstance(last, (list, tuple)) and len(last) == 3
            and is_num(last[0]) and is_num(last[1])):
        _PACE["last"] = (last[0], last[1], last[2] is True)


def rotate(path: Path, names: list[Path]) -> bool:
    """(0.118f) `path` becomes names[0], that one names[1] ... the last one dropped; True when `path` was moved. Only the ones before
    the first free name are shifted, from the far end: on Windows a file that someone reads can't be renamed, and a try
    that fails halfway is made again at the next line, forty of which had dropped all forty old journals. Now a try leaves
    a free name behind, and the next one goes on from it."""
    try:
        free = next((i for i, n in enumerate(names) if not n.exists()), len(names) - 1)
        for i in range(free, 0, -1):
            names[i - 1].replace(names[i])
        path.replace(names[0])
        return True
    except OSError:
        return False
