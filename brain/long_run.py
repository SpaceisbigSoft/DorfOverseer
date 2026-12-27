"""(0.118, 10.1 and the 72 hours) What only a run of days meets. The keeper's own, beside brain/night_guard.py.

  * keep_awake: Windows sent to sleep by its power plan stops every fort. Told once a minute that the PC is in use, for as
    long as a keeper lives; the screen may go dark.
  * Still: the game answers and is neither halted nor saving, yet its date has not moved for STILL_S (a window that no rule
    knows). The overseer's own tries (popups, meetings, trade, the World screen) are over long before. The planned restart
    never came either: it wants the overseer's word of the last 20 minutes, and with no date moving no cycle runs. The game
    is asked to save, and SAVE_S later closed by its own number; the reviver opens it on its newest save.
  * game_lock: logs/keeper.lock is one keeper a folder. A folder copied with its config.json plays the first one's game: two
    AIs on one fort. One lock a game, for the whole PC.

Off: "long_awake_on", "long_still_on", "long_one_game_on" (config.json, or in "switches_off"). No tokens, nothing raises.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from night_guard import alert, on

STILL_S = 3600
SAVE_S = 600                  # from the asked save to the close
LOOK_S = 60
STATUS_MAX_S = 300            # the overseer's last word of the game older than this: not known, counted anew
CLOSE_WORD_S = 120            # ...and to close the game a word this young: it may have gone on since an older one
_AWAKE = {"at": float("-inf")}


# --- awake ----------------------------------------------------------------------------------

def keep_awake(clock=time.monotonic, call=None) -> bool:
    """Windows doesn't go to sleep by itself while this keeper lives (it ends with the process)."""
    try:
        now = clock()
        if now - _AWAKE["at"] < LOOK_S or (os.name != "nt" and call is None):
            return False
        _AWAKE["at"] = now
        if call is None:
            import ctypes
            call = lambda v: ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(v))  # noqa: E731
        call(0x80000001 if on("long_awake_on") else 0x80000000)      # ES_CONTINUOUS, with ES_SYSTEM_REQUIRED
        return True
    except Exception:  # noqa: BLE001
        return False


# --- a date that stands -----------------------------------------------------------------------

class Still:
    """How long the date of this fort's own game has stood, by what this keeper saw go by itself (a PC that slept, or
    a clock that was set, is no game that stands)."""

    def __init__(self, log, rv, clock=time.monotonic, wall=time.time):
        self.log, self.rv, self.clock, self.wall = log, rv, clock, wall
        self.at, self.mark, self.quiet, self.asked = clock(), None, 0.0, None
        self.saving, self.word_at = False, None      # of the last look: a save under way or no word meanwhile; when the overseer's word was

    def _date(self):
        """The game's date by the overseer's last poll; None: it may stand, or nobody knows."""
        import fresh_start
        from dfhack import PROJECT_ROOT
        from util import load_json
        d = load_json(fresh_start.calm_file(), {})
        at, date = d.get("status_at"), d.get("date")
        self.saving, self.word_at = False, at
        if isinstance(at, (int, float)) and (self.wall() - at > STATUS_MAX_S or d.get("in_fort") and d.get("saving") and not d.get("halted")):
            self.saving = True
        if not isinstance(at, (int, float)) or not 0 <= self.wall() - at <= STATUS_MAX_S or not isinstance(date, list):
            return None
        if not d.get("in_fort") or d.get("halted") or d.get("saving") or (PROJECT_ROOT / "STOP").exists():
            return None
        if getattr(self.rv, "world_since", None) is None or not self.rv._own_fort():
            return None
        if fresh_start.FreshStart._held(SimpleNamespace(rv=self.rv)):       # loading, a fallen fort, Windows ending
            return None
        return date

    def look(self) -> None:
        now = self.clock()
        gone = now - self.at
        if gone < LOOK_S:
            return
        self.at = now
        date = self._date() if on("long_still_on") else None
        if date is None and self.asked is not None and self.saving and on("long_still_on"):
            return                      # (0.118) the save it asked for: the wait goes on after it, it is not begun anew
        if date is None or date != self.mark:
            self.mark, self.quiet, self.asked = date, 0.0, None
            return
        self.quiet += min(gone, 2 * LOOK_S)
        if self.quiet < STILL_S:
            return
        if self.asked is None:
            self.asked = self.quiet
            alert(f"the game's date has not moved for {int(self.quiet) // 60} minutes, and nothing the AI tried helped: it is asked to "
                  f"save, and closed and opened again in {SAVE_S // 60} minutes if it still stands.", self.log)
            try:
                self.rv._dfhack().run("quicksave")
            except Exception:  # noqa: BLE001  (its newest save is what there is)
                pass
        elif self.quiet - self.asked >= SAVE_S and self.wall() - self.word_at <= CLOSE_WORD_S and self.rv.close_game(
                self.wall(), f"the game's date has not moved for {int(self.quiet) // 60} minutes"):
            self.mark, self.quiet, self.asked = None, 0.0, None


# --- one keeper a game ----------------------------------------------------------------------------

def game_lock(log, sleep=time.sleep, tries: int = 30):
    """(may this keeper go on, the lock it holds or None). Refused only when another living keeper has this very game;
    what can't be told refuses nobody. Tried for a while: a keeper that hands over lets go within seconds."""
    try:
        import fresh_start
        from util import _norm_path, folder_lock, own_df_folder
        game = own_df_folder()
        if not on("long_one_game_on") or not game or not Path(game).is_dir():
            return True, None
        place = fresh_start.pc_dir().parent / "games" / hashlib.sha256(_norm_path(game).encode()).hexdigest()[:16]
        for i in range(max(1, tries)):
            lock = folder_lock(place)
            if lock is not None:
                try:                                    # (whose it is, for the refusal's words only: the lock is held without it)
                    (place / "game.json").write_text(json.dumps({"game": game, "keeper": fresh_start.label()}), encoding="utf-8")
                except Exception:  # noqa: BLE001
                    pass
                return True, lock
            if i + 1 < tries:
                sleep(1)
    except Exception:  # noqa: BLE001
        return True, None
    try:
        who = json.loads((place / "game.json").read_text(encoding="utf-8")).get("keeper")
    except (OSError, ValueError, AttributeError):
        who = None
    alert(f"another keeper ({who or 'of another folder'}) already plays this folder's game ({game}): not started, two AIs would fight "
          "over one fort. Needs you: give this folder its own game (config.json's df_launch and dfhack_port; "
          "python brain\\setup_check.py).", log)
    return False, None
