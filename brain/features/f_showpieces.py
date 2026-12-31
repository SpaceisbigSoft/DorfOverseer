"""(0.110 9.1) Showpieces: a landmark begun in time and built to its end, renewal that completes (lua/ai-feat-showpieces.lua).

The night of 24 Dec: 0 of 2 two-level halls finished; F looked for a site 57 times in two years, B 135 times, and began
nothing. A landmark waits for idle hands, 14% of the workers: that was so on 3 to 10 days in a hundred once the army grew.

  begun in time   no landmark for `showpieces_wait_days` (the first: after `showpieces_first_year`): idle hands are no
                  condition any more in a fort with the workers and miners for it. No site is looked for while it can't begin.
                  Once it could but for a building slot, levels that can wait leave the next free one to it.
  to the end      a landmark whose lower level was given up while another stands is taken up again (landmark_resume), twice at
                  most, not sooner than `showpieces_again_days`.
  renewal         the first shop of a kind stands closed to new orders once it is to go, may go with things lying in it, and
                  what is to be taken down is done first after two weeks: 0 of 7 renewals changed anything that night.
  openings        while the middle of a two-level hall is cut out over the hall below and has no rail yet, the zones under
                  it sleep and paths go round the edge (landmark_step careful); given back by the bridge itself.

ext: {"again": {landmark id: [times, tick]}}
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick
from util import int_or_none as _int

NAME = "showpieces"
CONFIG = {
    "showpieces_on": True,
    "showpieces_first_year": 1,           # whole years the fort has stood
    "showpieces_wait_days": 420,          # since the last landmark was begun
    "showpieces_workers": 20,
    "showpieces_miners": 3,
    "showpieces_dig_most": 300,           # tiles waiting to be dug: with more the miners have enough
    "showpieces_again_days": 56,
    "showpieces_resume_cooldown_ticks": 7 * TICKS_PER_DAY,
}


def opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def on(cfg) -> bool:
    return bool(_d(cfg).get("showpieces_on"))


def _n(v) -> int:
    return _int(v) or 0


def hands(s: dict, cfg: dict) -> bool:
    """The workers and miners a landmark takes, and miners who have not enough to dig already."""
    lab = _d(s.get("labor"))
    return (_n(lab.get("adults")) >= opt(cfg, "showpieces_workers") and _n(lab.get("miners")) >= opt(cfg, "showpieces_miners")
            and _n(lab.get("dig")) <= opt(cfg, "showpieces_dig_most"))


def overdue(s: dict, memory, cfg: dict) -> bool:
    """No landmark for long enough, in a fort with the hands for one."""
    if not on(cfg) or not hands(s, cfg):
        return False
    now = abs_tick(s)
    from planner_design import landmarks_of
    last = _d(landmarks_of(memory)).get("last_started")
    if isinstance(last, int):
        return now - last >= opt(cfg, "showpieces_wait_days") * TICKS_PER_DAY
    from planner_renewal import years
    return (years(s, memory) or 0) >= opt(cfg, "showpieces_first_year")


def _again(memory) -> dict:
    ext = memory.ext if isinstance(getattr(memory, "ext", None), dict) else {}
    return ext.setdefault(NAME, {}).setdefault("again", {})


def resume_rule(s, ctx, proposals, notes) -> None:
    """A landmark standing in part, its other level given up: that level again."""
    import planner_design as pd
    memory, cfg, now = ctx.memory, ctx.cfg, abs_tick(s)
    lm = pd.landmarks_of(memory)
    if not lm or pd.active_landmark(memory) is not None or not isinstance(_d(s.get("landmarks")).get("list"), list):
        return
    lab = _d(s.get("labor"))
    if (_n(lab.get("miners")) < opt(cfg, "showpieces_miners") or _n(lab.get("adults")) < opt(cfg, "showpieces_workers")
            or _n(lab.get("dig")) > opt(cfg, "showpieces_dig_most")):
        return
    for e in _l(lm.get("list")):
        if not isinstance(e, dict) or e.get("status") != "built" or not e.get("partial"):
            continue
        rep = pd._report_entry(s, e)
        if rep is None or rep.get("ground") == "surface" or rep.get("status") != "dropped":
            continue
        times, at = (_l(_again(memory).get(str(e["landmark_id"]))) + [0, None])[:2]
        since = at if isinstance(at, int) else e.get("done")
        if _n(times) >= 2 or not isinstance(since, int) or now - since < opt(cfg, "showpieces_again_days") * TICKS_PER_DAY:
            continue
        if pd.open_slots(s) <= 0 or pd.landmark_times(s, memory, ctx.traits, cfg) not in (None, "no hands to spare"):
            return
        proposals.append(Proposal("showpieces_resume", {"type": "landmark_resume", "landmark_id": e["landmark_id"]},
                                  f"{str(e.get('name'))[:40]} stands in part, a level of it was given up: dug to its end", 5))
        return


def hold_filter(s, ctx, proposals, notes) -> None:
    """The landmark that is due and lacks only a slot: ordinary levels leave it the next one."""
    import planner_design as pd
    from planner_slow_years import holding
    if holding(ctx.memory, ctx.cfg):
        return
    e = pd.active_landmark(ctx.memory)
    # (0.110 8.6) the ruler's own has a building place beside the fort's: no level of the fort's waits for it
    if (not e or e.get("ruler") is True or e.get("status") == "building" or not overdue(s, ctx.memory, ctx.cfg)
            or pd.landmark_times(s, ctx.memory, ctx.traits, ctx.cfg) is not None):
        return
    if pd.open_slots(s) > 1:
        return
    from hold_classes import EXPANSION, step_class
    held = [p for p in proposals if p.action.get("type") == "start_project" and step_class(p) == EXPANSION
            and not p.action.get("ruler") and not p.action.get("urgent")]      # (0.118: the royal suite, long waited for)
    if held:
        proposals[:] = [p for p in proposals if not any(p is q for q in held)]
        notes.append(f"{str(e.get('name'))[:40]} has waited long enough: the next building slot is its own ("
                     + ", ".join(sorted({q.rule for q in held})) + " later)")


def defer_displays(s, ctx, proposals, notes):
    from planner_design import active_landmark, landmark_request
    from planner_dig_budget import essential
    from planner_slow_years import holding

    slow = holding(ctx.memory, ctx.cfg)
    entry = active_landmark(ctx.memory)
    kept = []
    for p in proposals:
        a = p.action
        display = a.get("type") in ("blueprint_sites", "build_blueprint") or p.rule == "landmark_level"
        ruler = _d(entry).get("ruler") is True and p.rule in ("landmark", "landmark_sites", "landmark_level")
        if display and not ruler and not essential(p, s, ctx.cfg):
            if slow:
                continue
            if p.rule == "landmark" and a.get("type") == "build_blueprint":
                request = landmark_request(entry)
                if request:
                    p.action = dict(a, design_request=request)
        kept.append(p)
    if len(kept) < len(proposals):
        proposals[:] = kept
        notes.append("new showpieces wait while the game runs slowly")


def renewal_filter(s, ctx, proposals, notes) -> None:
    for p in proposals:
        if p.action.get("type") == "renewal_begin":
            p.action = dict(p.action, push=True)


def care_filter(s, ctx, proposals, notes) -> None:
    """While an opening is cut and has no rail, nobody gathers under it and paths go round its edge."""
    for p in proposals:
        if p.action.get("type") == "landmark_step":
            p.action = dict(p.action, careful=True)


def _record(action, reply, memory, now) -> None:
    if action.get("type") != "landmark_resume" or action.get("dry_run"):
        return
    lid, book = action.get("landmark_id"), _again(memory)
    times = _n((_l(book.get(str(lid))) + [0])[0])
    if reply.get("ok") is True:
        book[str(lid)] = [times + 1, now]
        for pid in _l(reply.get("project_ids")):        # its levels are dug anew: old stalls and raises are not theirs
            _d(getattr(memory, "dig_seen", None)).pop(str(pid), None)
        import planner_design as pd
        for e in _l(_d(pd.landmarks_of(memory)).get("list")):
            if isinstance(e, dict) and e.get("landmark_id") == lid:
                e.update(status="building", done=None, step_fails=0)
                for k in ("partial", "part_built", "levels_at", "missing_since"):
                    e.pop(k, None)
    elif not reply.get("waiting"):                      # it can't be: asked no more, or in another two months
        book[str(lid)] = [2 if reply.get("gone") else times, now]


def _off(s, ctx, proposals, notes) -> None:
    if _d(_d(s.get("renewal")).get("now")).get("push"):
        proposals.append(Proposal("showpieces_calm", {"type": "renewal_calm"},
                                  "showpieces_on is off: the renewal under way is hurried no more", 4))


FEATURE = {
    "name": NAME,
    "config": CONFIG,
    "rules": [("works", resume_rule), ("filter", hold_filter), ("filter", renewal_filter), ("filter", care_filter)],
    "off": _off,
    "record": _record,
    "classes": {"showpieces_resume": "expansion", "landmark_resume": "expansion",
                "showpieces_calm": "survival", "renewal_calm": "survival"},
    "sections": {},
    "words": {"landmark_resume": "dig the rest of a landmark that stands in part",
              "renewal_calm": "a renewal under way no longer hurried"},
    "themes": {"showpieces_resume": "a landmark to its end", "showpieces_calm": "a landmark to its end"},
}
