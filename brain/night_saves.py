"""(0.110, 1.3) The saves of the night queue: starting points, and a fort's own autosaves kept safe.

STARTING POINTS. A store folder with a catalogue (starting-points.json) and one whole copy of a save for
each name: forts of several ages, and fixed ones for comparisons. The save a point is made from is only
read; a point is never written again, and its sum (md5 over every file) is looked at before each use.

ASIDE. DF writes its season saves and DFHack's quicksave over "autosave 1..3" whatever fort is loaded, and
the keeper's reviver loads the newest of them. So before a copy plays for hours in a fort's game, that
fort's autosaves (and "AI restore" copies) are moved out of the save folder: renamed on the same disk,
never copied or opened. `put_back` moves what the run saved to <game>/old-saves/<run>/ and the fort's own
back in place. The list is written first, so a crash at any moment leaves enough to finish: the queue's
next start does it, and so does the fort's own keeper before it loads anything.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

CATALOGUE = "starting-points.json"
ASIDE = "ai-night-aside"
LIST = "aside.json"
OWN = ("autosave*", "AI restore*")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,59}$")


# --- starting points ------------------------------------------------------------------------

def read(store) -> dict:
    """{name: point}. A catalogue that is there but can't be read is an error, never an empty one."""
    f = Path(store) / CATALOGUE
    if not f.is_file():
        return {}
    d = json.loads(f.read_text(encoding="utf-8-sig"))
    if not isinstance(d, dict) or not isinstance(d.get("points"), dict):
        raise ValueError(f"{f} is no catalogue")
    return d["points"]


def _write(path: Path, data: dict) -> None:
    from dfhack import write_atomic
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(data, indent=1, ensure_ascii=False), sure=True)


def total(folder: Path) -> str:
    h = hashlib.md5()
    for p in sorted(Path(folder).rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
        if p.is_file():
            h.update(p.relative_to(folder).as_posix().encode() + b"\0" + str(p.stat().st_size).encode() + b"\0")
            with p.open("rb") as f:
                for part in iter(lambda: f.read(1 << 20), b""):
                    h.update(part)
    return h.hexdigest()


def add(store, name: str, source, year=None, note: str = "", now: datetime | None = None) -> dict:
    """A copy of the save `source` kept in the store as `name`. Raises ValueError with the reason."""
    import save_check
    store, source = Path(store).resolve(), Path(source).resolve()
    if not NAME.match(name or "") or name.endswith("."):
        raise ValueError(f"not a name for a starting point: {name!r} (letters, figures, - _ .)")
    if not (source / "world.sav").is_file():
        raise ValueError(f"no save at {source}")
    why = save_check.damage(source)
    if why:
        raise ValueError(f"the save is damaged: {why}")
    if store.is_relative_to(source) or source.is_relative_to(store):
        raise ValueError("the store and the save lie inside one another")
    points = read(store)
    dest = store / name
    if name in points or dest.exists():
        raise ValueError(f"there is a starting point {name} already: nothing is overwritten")
    before = total(source)
    part = store / f"{name}.partial"
    if part.exists():
        raise ValueError(f"{part} is left from an add that broke off: take it away first")
    try:
        shutil.copytree(source, part, copy_function=shutil.copyfile)
        if total(part) != before or total(source) != before:
            raise ValueError("the save changed while it was copied (its game is running?)")
        part.rename(dest)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    points[name] = {"path": name, "from": str(source), "added": f"{now or datetime.now():%Y-%m-%d %H:%M}", "md5": before,
                    "mb": round(sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) / 1e6), "year": year, "note": note}
    _write(store / CATALOGUE, {"points": points})
    return points[name]


def find(store, name: str, sure: bool = True) -> Path:
    """The folder of a starting point, whole as it was put there. Raises ValueError."""
    p = read(store).get(name)
    if not p:
        raise ValueError(f"no starting point {name} in {store}")
    folder = Path(store) / str(p["path"])
    if not (folder / "world.sav").is_file():
        raise ValueError(f"the starting point {name} is not at {folder}")
    if sure and total(folder) != p.get("md5"):
        raise ValueError(f"the starting point {name} is not as it was put there: {folder}")
    return folder


def copy_into(store, name: str, game, as_name: str) -> Path:
    """A starting point copied into a game's save folder under a new name."""
    src, root = find(store, name), Path(game) / "save"
    if not as_name.lower().startswith("ai run "):
        raise ValueError('the copy\'s name must begin with "AI Run "')
    dest = root / as_name
    if not root.is_dir() or dest.parent != root or dest.exists():
        raise ValueError(f"no free place at {dest}")
    shutil.copytree(src, dest, copy_function=shutil.copyfile)
    return dest


# --- a fort's autosaves out of the way ---------------------------------------------------------

def aside(game, run_id: str) -> list[str]:
    """The fort's own autosaves moved out of the save folder. The names moved. OSError: everything put back."""
    root, box = Path(game) / "save", Path(game) / ASIDE / run_id
    names = sorted({p.name for pat in OWN for p in root.glob(pat) if p.is_dir()})
    _write(box / LIST, {"run": run_id, "names": names, "at": f"{datetime.now():%Y-%m-%d %H:%M}"})
    try:
        for n in names:
            (root / n).rename(box / n)
    except OSError:
        put_back(game)
        raise
    return names


def pending(game) -> list[Path]:
    return sorted(p.parent for p in (Path(game) / ASIDE).glob(f"*/{LIST}"))


def _free(p: Path) -> Path:
    n, out = 1, p
    while out.exists():
        n += 1
        out = p.with_name(f"{p.name} ({n})")
    return out


def put_back(game) -> dict:
    """{"back": the fort's own, "run": what the run had saved, now under old-saves}. Only with the game closed.
    Can be done again after any break-off: a name whose own save still lies in the box is the run's in the save folder."""
    game = Path(game)
    root, out = game / "save", {"back": [], "run": []}
    for box in pending(game):
        d = json.loads((box / LIST).read_text(encoding="utf-8"))
        names = d["names"]
        kept = game / "old-saves" / str(d["run"])
        here = {p.name for pat in OWN for p in root.glob(pat) if p.is_dir()}
        theirs = [n for n in sorted(here) if n not in names or (box / n).is_dir()]
        for n in theirs:
            kept.mkdir(parents=True, exist_ok=True)
            to = _free(kept / n)
            (root / n).rename(to)
            out["run"].append(str(to))
        for n in names:
            if (box / n).is_dir():
                (box / n).rename(root / n)
                out["back"].append(n)
        (box / LIST).unlink()
        try:
            box.rmdir()
            box.parent.rmdir()
        except OSError:
            pass
    return out


MEND_S = 30


def mend_own(log, sleep=None, stop=lambda: False) -> bool:
    """The fort's keeper, before anything else: autosaves a broken-off night left aside put back. Until they are
    (its game still runs, a file is held) this waits and tries again: the reviver would load whatever the night's
    copy wrote, and the overseer act on that copy. False: `stop` said so meanwhile. Whatever the switches say: with
    nothing aside it does nothing. (A night at work holds this folder's lock, so no keeper gets here meanwhile.)"""
    import time
    import revive
    from dfhack import PROJECT_ROOT, logs_dir
    from util import own_df_folder
    said, game = None, "the game's folder"
    while True:
        try:
            if logs_dir().resolve() != (PROJECT_ROOT / "logs").resolve():
                return True              # the keeper of a run on a copy: what lies aside is aside for it
            game = own_df_folder()
            if not game or not pending(game):
                return True
            state = revive.own_game_state()
            if state is True:
                why = "its game runs: close it (the night's copy may be loaded in it, not this fort)"
            elif state is not False:     # (0.110 r3) not known is not closed: a running game would write over them
                why = "whether its game runs can't be told: nothing is moved until it can"
            else:
                got = put_back(game)
                log(f"Night: a night broke off: this fort's own saves are back in place ({', '.join(got['back']) or 'none'})"
                    + (f"; what the night's run had saved is under {Path(game) / 'old-saves'}" if got["run"] else "") + ".")
                return True
        except Exception as e:  # noqa: BLE001  (whatever it is: the reviver must not load the night's copy)
            why = f"they could not be put back ({type(e).__name__}: {str(e)[:160]})"
        if why != said:
            log(f"Night: needs you: this fort's autosaves may still lie aside in {Path(game) / ASIDE} from a night that broke "
                f"off, and {why}. Nothing is started or loaded before; tried again every {MEND_S} s.")
            said = why
        for _ in range(MEND_S):
            if stop():
                return False
            (sleep or time.sleep)(1)
