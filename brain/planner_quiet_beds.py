"""Tell the game about quiet digging and delay beds beside active digs."""

from math import ceil

import masterplan_floors
from digest import _d, _l
from planner_capacity import weapon_bars
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick


CONFIG = {
    "quiet_beds_on": True,
    "quiet_beds_wait_days": 7,  # Guess for how long dwarves will wait.
    "quiet_beds_pace": 4.5,  # Guess for tiles dug per miner per day.
}
KEPT = "the plan builds here"


def _integer(value, default=0):
    return value if type(value) is int else default


def _levels(rows):
    levels = {}
    for row in _l(rows):
        row = _d(row)
        project_id = row.get("id")
        if type(project_id) in (int, str):
            levels[project_id] = row
    return levels


def bedless(s, now: bool = False) -> bool:
    """now: rooms that still wait for their bed count for nobody (nobody sleeps in one yet)."""
    s = _d(s)
    homes = _d(s.get("homes"))
    wanted = _integer(homes.get("rooms_wanted"), None)
    if "homes" not in _d(s.get("_errors")) and wanted is not None:
        return wanted > _integer(homes.get("free_bedrooms")) + (0 if now else _integer(homes.get("free_waiting")))

    beds = _integer(_d(_d(s.get("buildings")).get("other")).get("Bed"), None)
    dwarves = _integer(_d(s.get("dwarves")).get("total"), None)
    return beds is None or dwarves is None or beds < dwarves


def arms_short(s) -> bool:
    s = _d(s)
    try:
        bars = weapon_bars(s)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        bars = 0
    ore = _integer(_d(s.get("industry")).get("ore_stock"))
    squads = _integer(_d(s.get("dwarves")).get("in_squads"))
    return bars + ore < max(10, 2 * squads)


def facts(s, memory, cfg, traits) -> dict:
    s = _d(s)
    try:
        mining = int(traits["mining"])
    except (KeyError, TypeError, ValueError, OverflowError):
        mining = 0

    plan = []
    for kind in ("bedrooms", "workshops", "storage", "dining"):
        action = {"type": "start_project", "kind": kind}
        try:
            elevations = masterplan_floors.elevs_for(memory, kind, action, traits, s.get("floors"), cfg)
        except Exception:
            elevations = []
        for z in elevations[:2]:
            if z not in plan:
                plan.append(z)

    miners = _integer(_d(s.get("labor")).get("miners"))
    return {
        "on": True,
        "bedless": bedless(s),
        "need": arms_short(s),
        "mining": mining,
        "piece": max(8, min(30, 5 * miners)),
        "plan": plan[:12],
    }


def quiet_action(action, s, memory, cfg=PLANNER_CONFIG):
    """The order as it is sent: `_quiet`'s, and before it what the halls' bays and the giving way say (0.120, mends)."""
    from planner_bays import sent
    from planner_work_places import work_action      # (0.120 p5) and the loads between shops and stores
    return work_action(_quiet(sent(action, s, cfg), s, memory, cfg), s, memory, cfg)


def _quiet(action, s, memory, cfg):
    """The order as it is sent (as planner_floors.floor_action: the proposal, the journal and the record keep their own):
    a copy with `quiet`, or the same object when it is none of ours, the switch is off or anything fails."""
    try:
        action_type = action.get("type")
        if action_type not in ("start_project", "mine_ore", "quarry") or "quiet" in action or not cfg.get("quiet_beds_on", True):
            return action
        from planner_core import _traits
        quiet = facts(s, memory, cfg, _d(_traits(s)))
        if action_type == "quarry":
            quiet["need"] = action.get("for_dead") is True or _integer(_d(_d(s).get("stone_use")).get("usable"), None) == 0
        elif action_type == "start_project":
            del quiet["need"]
        return dict(action, quiet=quiet)
    except Exception:  # noqa: BLE001  (the order as it was)
        return action


def let_ask_again(s, memory):
    if memory is None or not arms_short(s):
        return
    for key, refusal in list(memory.refusals.items()):
        why = _d(refusal).get("why")
        if '"mine_ore"' in key and isinstance(why, str) and KEPT in why:
            del memory.refusals[key]


def near(a, za, b, zb) -> bool:
    if type(za) is not int or type(zb) is not int or abs(za - zb) > 8:
        return False
    a, b = _d(a), _d(b)
    for axis in ("x", "y"):
        edges = (a.get(axis + "1"), a.get(axis + "2"), b.get(axis + "1"), b.get(axis + "2"))
        if any(type(edge) is not int for edge in edges):
            return False
        a1, a2 = sorted(edges[:2])
        b1, b2 = sorted(edges[2:])
        if max(a1 - b2, b1 - a2) > 8:
            return False
    return True


def beside(s, project_id) -> list[tuple[int | str, str, int]]:
    if type(project_id) not in (int, str):
        return []
    s = _d(s)
    registry = _levels(s.get("registry"))
    level = registry.get(project_id)
    if level is None:
        return []

    rows = []
    for other_id, project in _levels(_d(s.get("projects")).get("open")).items():
        other = registry.get(other_id)
        if other_id == project_id or project.get("phase") != "dig" or other is None:
            continue
        dig = _d(project.get("dig"))
        left = _integer(dig.get("total")) - _integer(dig.get("dug"))
        if left > 0 and near(level.get("bounds"), level.get("z"), other.get("bounds"), other.get("z")):
            rows.append((other_id, project.get("kind", ""), left))
    return rows


def wait(s, memory, cfg, proposals: list[Proposal], notes: list[str]):
    if memory is None:
        return
    s = _d(s)
    try:
        now = abs_tick(s)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return

    open_rows = _d(s.get("projects")).get("open")
    projects = _levels(open_rows)
    open_ids = {str(project_id) for project_id in projects}
    book = memory.ext.get("quiet_beds")
    if not isinstance(book, dict):
        book = memory.ext["quiet_beds"] = {}
    holds = book.get("holds")
    if not isinstance(holds, dict):
        holds = book["holds"] = {}
    for key, first in list(holds.items()):
        if type(first) is not int or first > now or (isinstance(open_rows, list) and key not in open_ids):
            del holds[key]

    miners = _integer(_d(s.get("labor")).get("miners"))
    cap = cfg.get("quiet_beds_wait_days", CONFIG["quiet_beds_wait_days"])
    pace = cfg.get("quiet_beds_pace", CONFIG["quiet_beds_pace"])
    if not projects or miners <= 0 or cap <= 0 or pace <= 0 or bedless(s, now=True):
        return

    kept = []
    noted = set()
    for proposal in proposals:
        action = proposal.action
        project_id = action.get("project_id")
        if action.get("type") != "furnish_project" or action.get("early") or type(project_id) not in (int, str):
            kept.append(proposal)
            continue
        kind = projects.get(project_id, {}).get("kind")
        if kind not in ("bedrooms", "suites"):
            kept.append(proposal)
            continue

        key = str(project_id)
        held_days = (now - holds.get(key, now)) / TICKS_PER_DAY
        tiles = sum(left for _, _, left in beside(s, project_id))
        days = tiles / (miners * pace)
        if tiles and held_days < cap and days <= cap - held_days:
            holds.setdefault(key, now)
            if key not in noted:
                notes.append(
                    f"the {kind} level (project {project_id}) is dug; its beds come when the digging beside it ends "
                    f"({tiles} tiles, {ceil(days)} day(s) at most): it would wake them"
                )
                noted.add(key)
        else:
            kept.append(proposal)
    proposals[:] = kept


def rule(s, memory, cfg, traits, proposals, notes):
    if not cfg.get("quiet_beds_on", CONFIG["quiet_beds_on"]):
        return
    wait(s, memory, cfg, proposals, notes)
