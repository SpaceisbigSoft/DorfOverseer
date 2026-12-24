"""(0.109 x3) How many miners are kept to digging for a level that stands still, and what they do."""

from __future__ import annotations

from digest import _d, _l

# (0.109 x3) what the report says of a tile whose dig job nobody can take (lua dig_progress)
DIG_BARRED = ("can't reach", "no open ground", "warm stone", "hidden", "aquifer", "damp")


FED = 1.5        # (0.109.1) nobody is kept under so many times the urgent line; those kept are let go at the line itself


def fed(s: dict, cfg: dict, times: float = 1.0) -> bool:
    """Drink and meals at `times` the urgent line or over; a stocks section that failed is not."""
    if "stocks" in _d(s.get("_errors")) or _d(s.get("stocks")).get("error"):
        return False
    mouths = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    return not any(isinstance(n := _d(s.get("stocks")).get(k), (int, float))
                   and n < times * mouths * cfg[f"urgent_{line}_per_dwarf"] for k, line in (("drink", "drink"), ("prepared_meals", "meals")))


def free_miners(s: dict, cfg: dict, proposals: list) -> None:
    """(0.109.1) Drink or meals short: the miners kept to digging brew, plant and cook again."""
    n = sum(1 for r in _l(_d(s.get("labor")).get("miners_now")) if isinstance(r, dict) and r.get("kept"))
    if n and not fed(s, cfg):
        from planner_core import Proposal
        proposals.append(Proposal("free_miners", {"type": "free_miners"},
                                  f"drink or meals are short: the {n} miner(s) kept to digging go back to all their work", 1))


def keep_miners(s: dict, cfg: dict, dig: dict) -> int:
    """(0.109 x3) How many miners to keep to digging for a level that stands still: its jobs wait
    for a miner in open, dry, cold reach. The bench, 23 Dec: 4 miners, 4 picks held, 11 dwarves
    on every other labour, nobody idle: no tile dug in 45 days, at priority 1 too, but in the 10
    days of an alarm that stopped the other work. Half the miners at most, the rest as before."""
    miners = int(_d(s.get("labor")).get("miners") or 0)
    if not fed(s, cfg, FED):
        return 0
    if not miners or not int(dig.get("queued") or 0) or not any(
            "no worker" in str(w) and not any(b in str(w) for b in DIG_BARRED) for w in _l(dig.get("waiting"))):
        return 0
    return max(0, min(int(cfg.get("dig_keep_miners") or 0), max(1, miners // 2)))


def miners_doing(s: dict) -> str:
    rows = [r for r in _l(_d(s.get("labor")).get("miners_now")) if isinstance(r, dict)]
    return (" (the miners now: " + ", ".join(
        str(r.get("job")) + ("" if r.get("pick") is not False else " with no pick") + (" (kept)" if r.get("only") else "")
        for r in rows) + ")") if rows else ""
