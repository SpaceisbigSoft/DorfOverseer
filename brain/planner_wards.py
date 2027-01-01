"""Remember busy days in the first hospital ward and ask for an annex."""

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, stamp_tick

CONFIG = {"wards_on": True, "wards_zone_reads_on": True}
WINDOW = 28
BUSY_DAYS = 3
HOLD_DAYS = 1  # A guess: wait a day before clearing a newly raised need.


def first_layout(s, ctx, proposals, notes):
    if not _d(s.get("wards")).get("available") or _d(_d(s.get("locations")).get("count")).get("HOSPITAL"):
        return
    for p in proposals:
        a = p.action
        if a.get("type") == "start_project" and a.get("kind") == "hospital":
            p.action = dict(a, ward_layout=True)


def report(s, cfg):
    if _d(cfg).get("wards_on", CONFIG["wards_on"]) is False:
        return {}
    ward = _d(s.get("wards"))
    return ward if type(ward.get("zone_id")) is int else {}


def note(s, memory, cfg):
    ward = report(s, cfg)
    tick = stamp_tick(s.get("date"))
    if not ward or tick is None:
        return
    old = _d(memory.ext.get("wards"))
    if old.get("zone") != ward["zone_id"]:
        old = memory.ext["wards"] = {"zone": ward["zone_id"]}
    day = tick // TICKS_PER_DAY
    beds, used = ward.get("finished"), ward.get("occupied")
    if type(beds) is not int or type(used) is not int or beds <= 0 or not 0 <= used <= beds:
        return
    days = sorted({d for d in _l(old.get("busy_days")) if type(d) is int and day - WINDOW < d <= day})
    if 100 * used > 70 * beds and day not in days:
        days.append(day)
    since = old.get("busy_since")
    if type(since) is int:
        if 100 * used < 30 * beds and day - since >= HOLD_DAYS:
            old.pop("busy_since")
            days = []
    elif len(days) >= BUSY_DAYS and 100 * used >= 30 * beds:
        old["busy_since"] = day
    old["busy_days"] = days
    if ward.get("cancelled_project") is not None and old.get("project") == ward["cancelled_project"]:
        old.pop("project", None)


def proposal(s, traits, cfg, memory):
    from planner_core import Proposal

    ward = report(s, cfg)
    if not ward or not memory or not ward.get("finished"):
        return None
    old = _d(memory.ext.get("wards"))
    if old.get("zone") != ward["zone_id"] or old.get("project") or ward.get("expansion"):
        return None
    if (_d(_d(s.get("locations")).get("count")).get("HOSPITAL") or 0) > 1:
        return None
    busy = type(old.get("busy_since")) is int
    welfare = traits.get("welfare") or 0
    citizens = _d(s.get("dwarves")).get("total") or 0
    if not busy and (welfare < 50 or citizens <= 60):
        return None
    why = ("the first ward used over 70% of its beds on three recent days" if busy
           else f"Welfare {welfare:+g} and {citizens} dwarves call for room to treat more patients")
    action = {"type": "start_project", "kind": "hospital", "beds": 4, "ward_zone": ward["zone_id"]}
    if busy:
        action["urgent"] = True
    return Proposal("build", action, why + ": add a four-bed ward", 1 if busy else 5)


def record(action, reply, memory, now):
    if action.get("kind") != "hospital" or type(action.get("ward_zone")) is not int:
        return
    project = reply.get("project_id")
    if reply.get("ok") is not True or reply.get("dry_run") or type(project) is not int:
        return
    old = _d(memory.ext.get("wards"))
    if old.get("zone") == action["ward_zone"]:
        old["project"] = project
