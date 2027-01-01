"""(1 Jan 2027, night 7) Time that stands still though the AI unpauses it.

All four forts of night 7 froze so: the liaison's Requests screen was left, every `unpause` said ok, and the date never
moved again. The stall clock of the main loop begins anew at every poll that finds the game paused, so nothing saw it.
Here the clock is the date alone. One step at a time, a look after each (the journal's kind `stuck`):
  1  look, and take the popups off
  2  leave whatever screen lies over the map, as Esc does
  3  a meeting still waits behind DF's light: open it again, so that it is answered by another way of pressing
  4  take the first waiting meeting off the light (a guess: the last thing that could hold the game; that meeting is lost)
Then it begins again every ten minutes. Off (`stuck_steps_on`): nothing of this runs.
"""

from __future__ import annotations

from planner_config import PLANNER_CONFIG

__all__ = ["StuckWatch", "STUCK_AFTER_S", "STUCK_STEP_S", "STUCK_AGAIN_S", "stuck_allowed"]

STUCK_AFTER_S = 90.0      # a guess: the loop's own unpause (30 s) has had two goes
STUCK_STEP_S = 30.0       # a guess: what a step did shows within seconds
STUCK_AGAIN_S = 600.0


def stuck_allowed(st: dict, free: bool) -> bool:
    """`free`: unattended, autopilot, not halted, not held, no stop file, no fallen fort (the loop's own words). Running
    with the date still is the loop's own popup rule; a screen with a rule of its own (meeting, trade, world) and a save are left to the loop too."""
    return bool(PLANNER_CONFIG.get("stuck_steps_on", True) is not False and free and st.get("in_fort") and st.get("paused")
                and not any(st.get(k) for k in ("meeting", "trade_open", "world_open", "saving")))


class StuckWatch:
    def __init__(self):
        self.held, self.step, self.at = None, 0, float("-inf")

    def due(self, held_since, held_s: float, now: float) -> int:
        """The step to take now (1 to 4), or 0. `held_since` names the stall: another one starts at step 1."""
        if held_since != self.held:
            self.held, self.step, self.at = held_since, 0, float("-inf")
        if held_s < STUCK_AFTER_S or now - self.at < (STUCK_AGAIN_S if self.step >= 4 else STUCK_STEP_S):
            return 0
        self.step = 1 if self.step >= 4 else self.step + 1
        self.at = now
        return self.step

    def act(self, step: int, st: dict, bridge, say, journal, held_s: float) -> bool:
        """Takes the step. True when a meeting was opened again: the loop may answer it once more."""
        waits = bool(st.get("meeting_waiting"))
        opened = False
        r = bridge.act({"type": "unpause", "unstick": True, "stuck_step": step})
        if step == 3 and waits:
            m = bridge.act({"type": "open_meeting"})
            opened = bool(m.get("ok") and (m.get("clicking") or m.get("open")))
            r = {**r, "meeting": m.get("error") or ("opened" if opened else "not opened")}
        journal({"kind": "stuck", "step": step, "held_s": int(held_s), "ok": bool(r.get("ok")),
                 **{k: r[k] for k in ("seen", "did", "popups_cleared", "meeting", "error") if r.get(k) is not None}})
        say(f"Unattended: the date has stood still for {int(held_s)} s though the game was unpaused; step {step} of 4"
            + (f": {r.get('did')}" if r.get("did") else "") + (f" ({r['meeting']})" if r.get("meeting") else "") + ".")
        return opened
