"""(0.110, 9.4) Animals trained and shown.

run200: "2 in training" for six years, no animal trained, 97 dwarves who may train. The fort never
had a training ground (a zone), and an order for an animal long dead stays on DF's list and
counts as "in training" for good, so no other was ever asked. The bridge lays one ground on free
floor and takes the dead orders off. A caged wild beast nobody will tame goes on show in a
meeting hall (three at most).

Switches: zoo_training_on, zoo_show_on (off: the Lua that places the cage has no test yet).
"""

from __future__ import annotations

from digest import _d
from planner_core import Proposal, TICKS_PER_DAY, abs_tick, young_fort

CONFIG = {"zoo_training_on": True, "zoo_show_on": False, "zoo_retry_days": 56, "zoo_show_max": 3}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _n(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def _failed(memory, kind, now, cfg) -> bool:
    t = _d(_d(getattr(memory, "ext", None)).get("zoo")).get(kind)
    return isinstance(t, int) and 0 <= now - t < conf(cfg, "zoo_retry_days") * TICKS_PER_DAY


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    w, now = _d(s.get("zoo_watch")), abs_tick(s)
    if not w or w.get("error") or young_fort(s, ctx.cfg) or s.get("civ_alert") is True:
        return
    if conf(ctx.cfg, "zoo_training_on"):
        an, herd = _d(_d(s.get("society")).get("animals")), _d(s.get("herd"))
        wanted = _n(w.get("orders")) + _n(an.get("war_candidates")) + _n(herd.get("tameable")) + _n(herd.get("hunt_candidates"))
        zone = _n(w.get("grounds")) == 0 and wanted > 0 and not _failed(ctx.memory, "training", now, ctx.cfg)
        tidy = _n(w.get("stale")) > 0 and not _failed(ctx.memory, "tidy", now, ctx.cfg)
        if zone or tidy:
            words = ([f"{_n(w.get('stale'))} training order(s) are for animals dead, gone or trained already"] if tidy
                     else []) + (["the animal trainers have no training ground"] if zone else [])
            proposals.append(Proposal("zoo_training", {"type": "zoo_training", "zone": zone, "tidy": tidy}, "; ".join(words) + ": put right", 6))
    if (conf(ctx.cfg, "zoo_show_on") and _n(w.get("beasts")) and _n(w.get("asked")) < conf(ctx.cfg, "zoo_show_max")
            and not any(p.rule == "tame_wild" for p in proposals) and not _failed(ctx.memory, "show", now, ctx.cfg)):
        proposals.append(Proposal("zoo_show", {"type": "zoo_show"},
                                  f"{w['beasts']} caged wild beast(s) stand in the store: one on show in a meeting hall", 8))


def record(action: dict, reply: dict, memory, now: int) -> None:
    t, r = action.get("type"), _d(reply)
    if t not in ("zoo_training", "zoo_show") or action.get("dry_run"):
        return
    if t == "zoo_training" and action.get("tidy") and not _n(r.get("cleared")):
        memory.ext["zoo"]["tidy"] = now
    if r.get("ok") is False or t == "zoo_training" and action.get("zone") and r.get("ok") is True and not r.get("zone"):
        memory.ext["zoo"][t[4:]] = now
