"""(0.105.0) The keeper's pin: the world and site an unattended run started
with, so the run can't cross into another world's fort.

DF's "autosave N" folders are shared by every world, and logs/last-fort.json
follows whichever fort the overseer last ran (a manual daytime run changes
it). The keeper pins the fort it starts with (logs/keeper-pin.json); the
reviver loads only that world's saves, the daily backup copies only that
fort, and the overseer under the keeper (DFAI_PIN=1) refuses to act on any
other fort, saying so.

    p = pin.current()                  # {"world", "site", "save_dir", "df_path", "run"?} or None
    pin.take(keeper_started)           # the keeper: pin the fort once it is known
    pin.matches(world, site)           # True when nothing is pinned
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from dfhack import PROJECT_ROOT
from util import load_json


def _log_dir() -> Path:
    return Path(os.environ.get("DFAI_LOG_DIR") or PROJECT_ROOT / "logs")


PIN_FILE = _log_dir() / "keeper-pin.json"
LAST_FORT = _log_dir() / "last-fort.json"


def _read(path: Path) -> dict:
    return load_json(path, {})


def site_of(fort_key) -> str:
    """The site id from a fort key ("<save folder>#<site id>")."""
    return str(fort_key or "").rpartition("#")[2]


def current() -> dict | None:
    d = _read(PIN_FILE)
    return d if d.get("world") and d.get("site") else None


def clear() -> None:
    try:
        PIN_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def take(started: float, at_title: bool = False, log=None) -> dict | None:
    """Pin the fort from logs/last-fort.json: written since the keeper started
    (the overseer ran it this run), or, with the game at the title screen
    (nothing ran yet), the last fort played. Returns the pin, or None while
    the fort isn't known yet. A first run in a fresh world has no
    last-fort.json: nothing is pinned until the overseer has run once."""
    p = current()
    if p and p.get("started") == started:
        return p
    try:
        fresh = LAST_FORT.stat().st_mtime >= started
    except OSError:
        return None
    if not fresh and not at_title:
        return None
    d = _read(LAST_FORT)
    site = site_of(d.get("fort"))
    if not d.get("world") or not site or not d.get("save_dir"):
        return None
    why = foreign_game(d.get("df_path"))
    if why:
        # (0.105.48, K17) six forts share world, site and folder names: a
        # last-fort.json copied with the folder (or written while this
        # folder's port reached another game) names another game's folder
        if log and EXTRAS_SAID.get("foreign") != why:
            log(f"Keeper: not pinned: {why}.")
        EXTRAS_SAID["foreign"] = why
        return None
    p = {"world": d["world"], "site": site, "save_dir": d["save_dir"], "df_path": d.get("df_path"),
         "started": started, "pinned_at": time.time()}
    if isinstance(d.get("run"), str) and d["run"]:
        p["run"] = d["run"]       # (0.105.48, K8) this fort's run id: only its backups are restored
    try:
        PIN_FILE.parent.mkdir(parents=True, exist_ok=True)
        from dfhack import write_atomic
        write_atomic(PIN_FILE, json.dumps(p), sure=True)
    except OSError:
        return None
    if log:
        log(f"Keeper: pinned to the world '{p['world']}', site {p['site']} (save folder '{p['save_dir']}'): "
            "only this fort is loaded, copied and run until the keeper stops.")
    return p


EXTRAS_SAID: dict = {}


def foreign_game(df_path) -> str | None:
    """(0.105.48, K17) Why the game folder `df_path` (DF's getDFPath, as the
    overseer writes it to last-fort.json) is not this DF-AI folder's own game
    (config's df_launch), or None when it is, or when either is unknown."""
    from util import own_df_folder, same_path
    own = own_df_folder()
    if not own or not isinstance(df_path, str) or not df_path.strip() or same_path(own, df_path):
        return None
    return (f"the fort's game is {df_path}, not this folder's own game {own} (config.json's df_launch); "
            "check dfhack_port in config.json")


def stop_refusal(world, site, df_path=None) -> str | None:
    """(0.105.152) The keeper stopping: why the fort in the game is not shown to
    be this run's own (it is then left as it is), or None when it is. Unlike
    refusal(), not knowing is a refusal: no pin, a game that names no world or
    site, or (the six forts share both) one that doesn't name its folder though
    this side knows which it should be. Only when neither config.json nor the
    pin knows a folder does the world and site alone decide."""
    p = current()
    if not p:
        return "this run has no pinned fort yet"
    if not world or site is None or site == "":
        return "the game did not say which fort is loaded"
    why = refusal(world, site, df_path=df_path, always=True)
    if why:
        return why.rstrip(".")
    from util import own_df_folder, same_path
    live = df_path if isinstance(df_path, str) and df_path.strip() else None
    pinned = p.get("df_path") if isinstance(p.get("df_path"), str) and p["df_path"].strip() else None
    if live is None:
        return "the game did not say which folder it runs from" if (pinned or own_df_folder()) else None
    if pinned and not same_path(pinned, live):
        return f"the game runs from {live}, the pinned fort's from {pinned}"
    return None


def expected() -> dict | None:
    """(0.105.152) The pinned fort as the `expect` of an action the game checks
    itself: {world, site_id, df_path?}, or None with no pin."""
    p = current()
    if not p:
        return None
    site = str(p["site"])
    out = {"world": p["world"], "site_id": int(site) if site.lstrip("-").isdigit() else site}
    if isinstance(p.get("df_path"), str) and p["df_path"].strip():
        out["df_path"] = p["df_path"]
    return out


def run_id() -> str | None:
    """(0.105.48, K8) The pinned fort's run id: logs/last-fort.json's (the
    overseer writes it each cycle, only for the pinned fort) when it names the
    pinned world and site, else the pin's own (taken at the title it may be
    the last run's, or none). None with no pin or no run known."""
    p = current()
    if not p:
        return None
    d = _read(LAST_FORT)
    if (isinstance(d.get("run"), str) and d["run"] and str(d.get("world") or "") == str(p["world"])
            and site_of(d.get("fort")) == str(p["site"])):
        return d["run"]
    r = p.get("run")
    return r if isinstance(r, str) and r else None


def matches(world, site) -> bool:
    p = current()
    if not p:
        return True
    return str(world or "") == str(p["world"]) and str(site if site is not None else "") == str(p["site"])


def refusal(world, site, df_path=None, always: bool = False) -> str | None:
    """The overseer under the keeper: a line saying why it won't act on this
    fort, or None when it may (DFAI_PIN unset: the player's own run).

    (0.105.48, K17) With `df_path` (the live game's folder), also when that
    game is not this folder's own (config's df_launch): the six forts share
    world and site, so a config.json without its own dfhack_port drove
    another keeper's game.

    (0.105.152) `always`: asked by the keeper itself. DFAI_PIN is set for the
    overseer it starts, never for its own process, so its check as it stops
    never refused anything."""
    if not always and not os.environ.get("DFAI_PIN"):
        return None
    why = foreign_game(df_path)
    if why:
        return f"Not this folder's game: {why}. Not acting on it."
    if matches(world, site):
        return None
    p = current() or {}
    return (f"Pinned: the keeper runs the world '{p.get('world')}', site {p.get('site')}; the game has "
            f"'{world}', site {site} loaded. Not acting on it (load the pinned fort, or stop the keeper).")
