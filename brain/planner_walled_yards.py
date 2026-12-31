"""Optional gated surface space beside the completed garden court."""

from digest import _d
from planner_core import Proposal, TICKS_PER_DAY, TICKS_PER_YEAR
from planner_siege_lane import lane_quiet

CONFIG = {"walled_yards_on": True, "walled_yards_cooldown_ticks": 3 * TICKS_PER_DAY}  # a guess for retrying the same flats


def _mode(s, proposals, enabled):
    report = _d(s.get("walled_yards"))
    if not report.get("count") or "walled_yards" in _d(s.get("_errors")) or (report.get("enabled") is not False) == enabled:
        return False
    proposals.append(Proposal("walled_yards_mode", {"type": "walled_yards", "enabled": enabled},
                              "resume yard work and assignments" if enabled else "pause yard work and new assignments", 1))
    return True


def off(s, ctx, proposals, notes):
    _mode(s, proposals, False)


def offer(s, ctx, proposals, notes):
    if not ctx.cfg.get("walled_yards_on", True) or _mode(s, proposals, True) or (ctx.traits.get("surface") or 0) < 20:
        return
    report = _d(s.get("walled_yards"))
    if not report.get("court") or "walled_yards" in _d(s.get("_errors")) or ctx.rules.get("fortify_entrances") is False:
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return
    husbandry = ctx.traits.get("husbandry") or 0
    agriculture = ctx.traits.get("agriculture") or 0
    kinds = []
    if (ctx.traits.get("caution") or 0) < 50 and husbandry >= 40:
        kinds.append((husbandry, "pen"))
    if agriculture >= 40:
        kinds.append((agriculture, "plot"))
    pending = report.get("pending")
    if pending:
        kinds = [pair for pair in kinds if pair[1] == pending]
    elif report.get("year") == ctx.now // TICKS_PER_YEAR:
        return
    else:
        kinds = [pair for pair in kinds if not _d(report.get("done")).get(pair[1])]
    if not kinds:
        return
    data = ctx.memory.ext.setdefault("walled_yards", {})
    at = data.get("asked")
    if type(at) is int and 0 <= ctx.now - at < ctx.cfg["walled_yards_cooldown_ticks"]:
        return
    data["asked"] = ctx.now
    kind = max(kinds)[1]
    proposals.append(Proposal("walled_yards", {"type": "walled_yards", "kind": kind},
                              f"a walled {kind} with one gate beside the court", 8))
