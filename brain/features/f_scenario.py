"""(f106) The scenario bench's word to the planner's side: none of the AI's rules.

On a marked test copy the report carries `scenario` = {run_id, staged} (lua/
ai-feat-scenario.lua); {} on every other fort. It is journalled once, so a run's
journal says itself what was staged and when. No rule may read it: an AI that
knew a danger was staged would not be the AI under test. The staging itself is
no action (a command of its own), so neither planner nor strategist can ask for it.
"""

from __future__ import annotations


def journal(s, memory) -> list[dict]:
    sec = s.get("scenario") if isinstance(s, dict) else None
    if not isinstance(sec, dict) or not sec.get("run_id"):
        return []
    ext = getattr(memory, "ext", None)
    if ext is None:
        return []
    mine = ext.setdefault("scenario", {})
    now = [sec["run_id"], sec.get("staged") or None]
    if mine.get("told") == now:
        return []
    mine["told"] = now
    return [{"kind": "scenario", "run_id": sec["run_id"], "staged": sec.get("staged") or None}]


FEATURE = {
    "name": "scenario",
    "sections": {"scenario": {}},
    "journal": journal,
}
