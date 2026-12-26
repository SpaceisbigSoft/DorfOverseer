"""(0.114) What kind of fort it is, told by its sliders: how many must work, and how much leisure the workers get.

The owner, 25 Dec 20:21, of "at least 45% of the adults work": his War-holds stood far under it; the rule may change, the fort
types must stay different. So the floor of workers follows the sliders (`workers_share`), in straight lines, no steps.

What the War-holds A, B, C and F show (66 seasons with 60 dwarves and more, some 50 reports; docs/fort-types.md). No share is a cliff:
  * drink and meals did not follow the share: 6 to 16 drinks a dwarf at 19 to 37% at work;
  * under 26% (six seasons, two of them blurred by squads away): 9 orders given up a season for 6, 39 placed for 56, and
    wealth grew by 55 a dwarf for 160 to 230;
  * the oldest haul had waited some 170 days (middle of 20 reports) up to 35%, 39 days (of 9, newer versions) at 36 to 47%.
So nobody goes under 30% (LOW), and a War-hold's floor is 36%. Every one of those forts was a War-hold: what the other types
keep is a choice, not a finding.

`gear_floor_by_type_on` False: `gear_afford_workers` (45%) for every fort, leisure as before."""

from __future__ import annotations

from digest import _d

MIDDLE, LOW, HIGH = 0.50, 0.30, 0.60          # all sliders in the middle; what hauling, food and care need in any fort; the most
FLOOR = {"militarism": -0.0011, "trade": 0.0005, "industriousness": 0.0005, "agriculture": 0.0003}
EASE = {"welfare": 0.004, "piety": 0.002, "outsiders": 0.0015, "industriousness": -0.005, "agriculture": -0.001}      # around 0.6: how much of the most leisure


def _slider(s: dict, name: str) -> float:
    v = _d(_d(_d(s).get("settings")).get("traits")).get(name)
    return max(-200.0, min(200.0, float(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def by_type(cfg) -> bool:
    from planner_gear_state import on
    return on(_d(cfg), "gear_floor_by_type_on") and on(_d(cfg), "gear_afford_on")


def workers_share(s: dict, cfg) -> float:
    """The share of the adults who work, whatever else is wanted."""
    if not by_type(cfg):
        return max(LOW, float(_d(cfg).get("gear_afford_workers", 0.45)))
    return max(LOW, min(HIGH, MIDDLE + sum(k * _slider(s, name) for name, k in FLOOR.items())))


def percent(s: dict, cfg) -> str:
    return f"{round(100 * workers_share(s, cfg))}%"


def ease(s: dict) -> float:
    """0.2 to 1: how much of the most leisure this fort gives its workers."""
    return max(0.2, min(1.0, 0.6 + sum(k * _slider(s, name) for name, k in EASE.items())))


def friends_most(s: dict, cfg, adults: int, before: int = 10) -> int:
    """Places for friends in the recreation burrow at most (the bridge takes 15, 10 before 0.114)."""
    return max(1, round(min(15.0, adults / 6) * ease(s))) if by_type(cfg) else before


def study_most(s: dict, cfg) -> int:
    """Scholars off other work at once (the bridge takes three)."""
    return max(1, round(3 * ease(s))) if by_type(cfg) else 2
