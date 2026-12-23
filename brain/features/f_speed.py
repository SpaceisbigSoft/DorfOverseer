"""(0.106) The report's cost: the switch for its shared reads.

lua/ai-util.lua keeps the save's decoded records and an item's flags while they
stay the same, walks a few lists once a report, and gives the sliced walks
smaller slices. A game starts with all of it off; this rule turns it on
(speed_tuning) when the `speed` section says it is off. `speed_on` False: this
rule never runs, so a game started since reads as before 0.106, and one running
does from its next restart. `speed_reads` False: turned off in the running game
at the next full report.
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
    "limit_exempt": ["speed"],
    "sections": {"speed": {}},
    "classes": {"speed": "expansion", "speed_tuning": "expansion"},
    "words": {"speed_tuning": "the report's shared reads switched"},
}
