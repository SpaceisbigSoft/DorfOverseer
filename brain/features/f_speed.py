"""(0.106) The report's cost: the switch for its shared reads.

lua/ai-util.lua keeps the save's decoded records and an item's flags while they
stay the same, walks a few lists once a report, and gives the sliced walks
smaller slices. `speed_reads` False puts every read back as it was: this rule
tells the bridge (speed_tuning) when its `speed` section says otherwise. The
bridge starts with them on and forgets a switch when the game restarts, so the
two are compared at each full report. (`speed_on` False only stops this rule.)
"""

from __future__ import annotations


def _reads_rule(s, ctx, proposals, notes) -> None:
    from planner_core import Proposal
    sec = s.get("speed")
    if not isinstance(sec, dict) or not isinstance(sec.get("on"), bool):
        return                      # an older bridge, or the section failed: nothing known
    want = ctx.cfg.get("speed_reads", True) is not False
    if sec["on"] != want:
        proposals.append(Proposal("speed", {"type": "speed_tuning", "on": want},
                                  f"the report's shared reads are {'off' if want else 'on'} in the game, "
                                  f"speed_reads is {want}", 90))


FEATURE = {
    "name": "speed",
    "config": {"speed_on": True, "speed_reads": True},
    "rules": [("late", _reads_rule)],
    "sections": {"speed": {}},
    "classes": {"speed": "expansion", "speed_tuning": "expansion"},
    "words": {"speed_tuning": "the report's shared reads switched"},
}
