"""A shrine on the home landing and a later temple on another floor."""

from digest import _d, _l
from planner_core_base import TICKS_PER_YEAR, stamp_tick

CONFIG = {"shrine_on": True}
SEASON = TICKS_PER_YEAR // 4


def prayer(action):
    if action.get("type") == "build_blueprint":
        return _d(_d(action.get("bp")).get("zone")).get("kind") == "temple"
    return (action.get("type") in ("start_project", "quick_location") and action.get("kind") == "temple"
            and not action.get("profession"))


def enabled(traits, cfg):
    return cfg.get("shrine_on", CONFIG["shrine_on"]) and (traits.get("piety") or 0) >= 40


def used(s, memory, now):
    last = _d(_d(getattr(memory, "ext", None)).get("shrine")).get("season")
    report = _d(s.get("shrines"))
    tick = stamp_tick(report.get("started"))
    current = now // SEASON
    return last == current or report.get("season") == current or (tick is not None and tick // SEASON == current)


def target(s, traits, citizens):
    report = _d(s.get("shrines"))
    home = _d(report.get("home"))
    if type(home.get("elevation")) is not int:
        return None
    if not report.get("home_shrine"):
        return "home"
    if ((traits.get("piety") or 0) >= 60 and (traits.get("verticality") or 0) >= 20
            and citizens > 50 and not report.get("ceremonial")):
        return "ceremonial"
    return None


def offer(s, ctx, proposals, notes):
    from planner_building_rooms import more_temple
    from planner_core import Proposal, _refused_wait, level_refused

    if not enabled(ctx.traits, ctx.cfg) or used(s, ctx.memory, ctx.now) or level_refused(s, "temple", ctx.cfg):
        return
    if {"projects", "stocks", "locations"} & _d(s.get("_errors")).keys():
        return
    role = target(s, ctx.traits, ctx.citizens)
    if not role:
        return
    projects = _d(s.get("projects"))
    open_ = _l(projects.get("open"))
    if len(open_) >= (projects.get("max_open") or 2) or any(_d(p).get("kind") == "temple" for p in open_):
        return
    temple = {"type": "start_project", "kind": "temple"}
    if role == "home":
        edge = 5 if (ctx.traits.get("piety") or 0) >= 60 else 3  # a guess for the smaller room's footprint
        action = dict(temple, size="shrine", shrine_role=role, shrine_width=edge)
        why = "the first bedroom landing is open: give the fort a small shrine"
    else:
        action = dict(temple, size="grand", shrine_role=role)
        why = "the fort can hold a ceremonial temple on a different level from the home shrine"
        wish = more_temple(s, ctx.traits, ctx.cfg)
        if wish:
            god, hf, _ = wish
            action["deity_hf"] = hf
            why += f" for {god}"
    proposal = Proposal("build", action, why, 4)
    # Leave the prayer-room slot free for agreed petitions during shrine backoff.
    if ctx.memory is not None and _refused_wait(ctx.memory, proposal, ctx.now, s.get("bridge_version"), s) is not None:
        return
    proposals.append(proposal)


def limit(s, ctx, proposals, notes):
    if not enabled(ctx.traits, ctx.cfg) or not _d(s.get("shrines")):
        return
    rooms = [p for p in proposals if prayer(p.action) and p.action.get("type") != "quick_location"]
    if not rooms:
        proposals[:] = [p for p in proposals if not prayer(p.action)]
        return
    skip = used(s, ctx.memory, ctx.now)
    role = target(s, ctx.traits, ctx.citizens)
    if skip:
        pick = None
    elif role:
        pick = next((p for p in rooms if p.action.get("shrine_role") == role), None)
        if pick is None:
            pick = next((p for p in rooms if p.rule == "petition_build"), None)
    elif not _d(s.get("shrines")).get("home_shrine"):
        pick = next((p for p in rooms if p.rule == "petition_build"), None)
    else:
        requested = [p for p in rooms if p.action.get("deity_hf") is not None or p.action.get("religion") is not None
                     or p.action.get("by_need") == "prayer" or p.action.get("urgent")
                     or p.action.get("type") == "build_blueprint"]
        pick = min(requested, key=lambda p: p.priority, default=None)
    if pick is not None:
        pick.action = dict(pick.action, shrine_season=True)
    proposals[:] = [p for p in proposals if not prayer(p.action) or p is pick]


def record(action, reply, memory, now):
    if prayer(action) and reply.get("ok") is True and not reply.get("dry_run"):
        memory.ext.setdefault("shrine", {})["season"] = now // SEASON
