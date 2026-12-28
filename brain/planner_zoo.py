"""(0.110, 9.4) Animals trained and shown.

run200: "2 in training" for six years, no animal trained, 97 dwarves who may train. The fort never
had a training ground (a zone), and an order for an animal long dead stays on DF's list and
counts as "in training" for good, so no other was ever asked. The bridge lays one ground on free
floor and takes the dead orders off. A caged wild beast nobody will tame goes on show in a
meeting hall (three at most).

(0.112) Why no beast was ever caught or trained, from the reports of 25 Dec:
  * five cages lay free and not one cage trap stood. The traps inside the gate (planner_defence, 5.6) wait for
    five free mechanisms, the stock rule keeps four: with nothing else to link they could never be laid. Three
    more are made for them (zoo_catch_on);
  * the war's and the hunters' trainers asked for the same dog in the same cycle: the hunters' came first and
    the war order was refused, every year (A: 4 of 4, F: 1 of 1). Now they share: whoever has the smaller part of
    what it wants gets the odd one (zoo_share_on);
  * two dogs "in training" since 251, still so six weeks after the ground was laid. The report now says what each
    order waits on (zoo_watch.who: a pet, caged, on a chain, no trainer).

(0.118) Seen in games 7 and 8: five of five forts of 257 trained their two dogs within weeks of the ground, a War-hold
one for war and one for the hunt in its first winter. DF takes the war or hunting flag off such an order and leaves it on
the list, so both stood "in training" for good and were counted twice. Taken off now, under a rule of its own name
(zoo_trained): the morning page counts it.

(0.118q) Not one beast was ever tamed: only a fort of high Husbandry (a Garden fort) asks for it, and the two beasts
that went on show in all the logs, coatis, stood in fort B, whose Husbandry is middling. There the trainers now tame the beast on show, one a
call, where it stands; a fort of few animals leaves it wild, a Garden fort keeps its own rule (planner_husbandry).

Switches: zoo_training_on, zoo_show_on, zoo_catch_on, zoo_share_on, zoo_tame_shown_on.
"""

from __future__ import annotations

from digest import _d
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick, queued, stone_short, young_fort

CONFIG = {"zoo_training_on": True, "zoo_show_on": True, "zoo_retry_days": 56, "zoo_show_max": 3,
          "zoo_catch_on": True, "zoo_share_on": True, "zoo_tame_shown_on": True}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _n(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def _failed(memory, kind, now, cfg) -> bool:
    t = _d(_d(getattr(memory, "ext", None)).get("zoo")).get(kind)
    return isinstance(t, int) and 0 <= now - t < conf(cfg, "zoo_retry_days") * TICKS_PER_DAY


def share(proposals: list, s: dict, traits: dict, cfg: dict) -> None:
    """One animal can't be trained for war and for the hunt: the two orders of this cycle parted."""
    war = next((p for p in proposals if p.rule == "war_animals"), None)
    hunt = next((p for p in proposals if p.rule == "train_hunt"), None)
    if war is None or hunt is None:
        return
    from planner_husbandry import hunt_animals_wanted
    an, herd = _d(_d(s.get("society")).get("animals")), _d(s.get("herd"))
    wars, hunts = _n(an.get("war_candidates")), _n(herd.get("hunt_candidates"))
    n = min(wars, hunts)
    a, b = _n(war.action.get("max")), _n(hunt.action.get("max"))
    own_war, own_hunt = min(a, wars - n), min(b, hunts - n)      # those only the one side can take are not shared
    a, b = a - own_war, b - own_hunt
    if a + b <= n:
        return
    want_hunt = max(1, hunt_animals_wanted(traits, cfg))
    has_hunt = _n(herd.get("hunters")) / want_hunt
    # (what is in training counts as the war's in the report: the trained alone are compared)
    has_war = _n(an.get("war_trained")) / max(1, 2 * want_hunt)
    for_hunt = min(b, max(n - a, n // 2 + (n % 2 if has_hunt < has_war else 0)))
    for p, k in ((hunt, own_hunt + for_hunt), (war, own_war + min(a, n - for_hunt))):
        if k <= 0:
            proposals.remove(p)
        else:
            p.action = dict(p.action, max=k)


def catch(s: dict, ctx, proposals: list) -> None:
    """The mechanisms the cage traps inside the gate wait for (planner_defence._cages lays them)."""
    from culture import profile_from
    from planner_defence import CONFIG as gate
    cfg = ctx.cfg
    c, each = _d(_d(s.get("siege_lane")).get("cages")), _n(cfg.get("defence_cages_a_gate", gate["defence_cages_a_gate"]))
    ways = s.get("entrances")
    mech = ways.get("free_mechanisms") if isinstance(ways, dict) else None
    if cfg.get("defence_sneaks_on", gate["defence_sneaks_on"]) is not True or not isinstance(mech, int) or not each \
            or not all(isinstance(c.get(k), int) for k in ("traps", "empty", "free")) \
            or c["traps"] >= each or c["free"] - c["empty"] < each or mech >= each + 2:
        return
    if (queued(s, {"mechanisms"}) or any(_d(p.action).get("recipe") == "mechanisms" for p in proposals) or stone_short(s, 10)
            or not _has_shop(_d(s.get("buildings")), "Mechanics")
            or profile_from(ctx.traits, ctx.memory.culture)["traps"] in ("none", "cage")):
        return
    proposals.append(Proposal("zoo_catch", {"type": "work_order", "recipe": "mechanisms", "amount": each + 4 - mech},
                              f"{c['free']} cages lie in store and no cage trap stands inside the gate: it wants {each + 2} free "
                              f"mechanisms and there are {mech}", 7, True))


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    if conf(ctx.cfg, "zoo_share_on"):
        share(proposals, s, ctx.traits, ctx.cfg)
    w, now = _d(s.get("zoo_watch")), abs_tick(s)
    if not w or w.get("error") or young_fort(s, ctx.cfg) or s.get("civ_alert") is True:
        return
    if conf(ctx.cfg, "zoo_catch_on") and not {"stocks", "orders", "buildings", "entrances"} & set(_d(s.get("_errors"))):
        catch(s, ctx, proposals)
    if conf(ctx.cfg, "zoo_training_on"):
        an, herd = _d(_d(s.get("society")).get("animals")), _d(s.get("herd"))
        wanted = _n(w.get("orders")) + _n(an.get("war_candidates")) + _n(herd.get("tameable")) + _n(herd.get("hunt_candidates"))
        zone = _n(w.get("grounds")) == 0 and wanted > 0 and not _failed(ctx.memory, "training", now, ctx.cfg)
        tidy = _n(w.get("stale")) > 0 and not _failed(ctx.memory, "tidy", now, ctx.cfg)
        if zone or tidy:
            words = ([f"{_n(w.get('stale'))} training order(s) are for animals dead, gone or trained already"] if tidy
                     else []) + (["the animal trainers have no training ground"] if zone else [])
            ready = _n(w.get("trained")) if tidy else 0
            if ready:
                words.insert(0, f"{ready} animal(s) trained for war or the hunt")
            action, said = {"type": "zoo_training", "zone": zone, "tidy": tidy}, "; ".join(words) + ": put right"
            proposals.append(Proposal("zoo_trained", action, said, 6) if ready else Proposal("zoo_training", action, said, 6))
    if (conf(ctx.cfg, "zoo_show_on") and _n(w.get("beasts")) and _n(w.get("asked")) < conf(ctx.cfg, "zoo_show_max")
            and not any(p.rule == "tame_wild" for p in proposals) and not _failed(ctx.memory, "show", now, ctx.cfg)):
        proposals.append(Proposal("zoo_show", {"type": "zoo_show"},
                                  f"{w['beasts']} caged wild beast(s) stand in the store: one on show in a meeting hall", 8))
    if conf(ctx.cfg, "zoo_tame_shown_on"):
        tame_shown(s, ctx, proposals)


def tame_shown(s: dict, ctx, proposals: list) -> None:
    """(0.118q) A fort of middling Husbandry tames the beast it shows. (0.118u) All on show tame: no other is."""
    from planner_husbandry import herd_band, herd_cap
    w, herd = _d(s.get("zoo_watch")), _d(s.get("herd"))
    if ("herd" in _d(s.get("_errors")) or herd.get("error") or _n(w.get("shown")) <= _n(w.get("shown_tame")) or not _n(herd.get("tameable")) or not _n(herd.get("trainers"))
            or herd_band(ctx.traits, ctx.cfg) != "mid" or _n(herd.get("tame")) >= herd_cap(ctx.traits, ctx.cfg, ctx.citizens)
            or any(p.rule == "tame_wild" for p in proposals)):
        return
    kinds = ", ".join(str(_d(k).get("name") or "?").lower() for k in (herd.get("tameable_kinds") or [])[:3])
    proposals.append(Proposal("tame_wild", {"type": "tame_wild", "max": 1},
                              f"a beast stands on show in the hall and can be tamed ({kinds}): the animal trainers tame it", 8))


def record(action: dict, reply: dict, memory, now: int) -> None:
    t, r = action.get("type"), _d(reply)
    if t not in ("zoo_training", "zoo_show") or action.get("dry_run"):
        return
    if t == "zoo_training" and action.get("tidy") and not _n(r.get("cleared")):
        memory.ext["zoo"]["tidy"] = now
    if r.get("ok") is False and t == "zoo_show" or t == "zoo_training" and action.get("zone") and not r.get("zone"):
        memory.ext["zoo"][t[4:]] = now
