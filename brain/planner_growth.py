"""planner_growth: the fort's size and its own character (split out of
planner_building in 0.105.25, 13c): the population cap, newcomers and
sending dwarves away, the strain that holds them; further halls as the fort
grows (growth_candidates); the character slot and the weighted ladder of
levels. planner_building re-exports every name here."""

from __future__ import annotations

import math
from quirks import has_rule
from digest import _d, _l
from planner_core import *  # noqa: F401,F403

__all__ = ["BASIC_WORKSHOPS", "jail_plan", "tavern_factor", "LEARNING_NEEDS", "good_times", "strain_unhappy_lines", "fort_strain", "_pop_cap_rule", "note_pop_cap", "strain_hold", "_join_rule", "_shrink_rule", "CHARACTER_KINDS", "is_character_level", "character_slot_reserved", "character_slot_filter", "piety_slot", "LADDER_BASE", "LADDER_TRAITS", "_ladder_kind", "_ladder_word", "ladder_score", "GROWTH", "GROWTH_SOLDIERS", "GROWTH_ZONES", "GROWTH_MAX_OF", "GROWTH_AT", "GROWTH_EXTRA_SCORE", "GROWTH_MAX", "growth_want", "settled_times", "growth_wait", "growth_candidates", "TRAIT_NAMES_SHORT"]


# Workshops every fort needs; a workshops level is built when any is missing.
BASIC_WORKSHOPS = ["Still", "Kitchen", "Carpenters", "Masons", "Craftsdwarfs", "Butchers"]


def jail_plan(traits: dict, cfg: dict, citizens: int) -> dict | None:
    """Justice (lenient - harsh): None at -100 or lower (no jail: the sheriff
    beats or lets go); otherwise the jail comes at 15 / factor dwarves (30 at
    -100, 8 at +100) with a cell per 25 / factor dwarves (2 to 8: the bridge's
    limit; 0.96.0 said 12, which the bridge would have refused)."""
    j = traits.get("justice", 0) or 0
    if j <= -100:
        return None
    f = factor(traits, "justice")
    return {"min_dwarves": max(5, round(cfg["min_dwarves_for_jail"] / f)),
            "cells": max(2, min(8, int(citizens / (cfg["dwarves_per_cell"] / f))))}   # (the bridge takes 1-8)


def tavern_factor(traits: dict) -> float:
    """Outsiders: the tavern's size beside Welfare: x2^(Outsiders/200)
    (x1.41 at +100, x0.71 at -100): room for guests, or none."""
    return factor(traits, "welfare") * 2 ** ((traits.get("outsiders", 0) or 0) / 200)


LEARNING_NEEDS = ("LearnSomething", "ThinkAbstractly")


def good_times(s: dict, memory, traits: dict, cfg: dict, pace: float = 1.0) -> bool:
    """Prosperous and quiet enough for a set piece, in a fort that cares how
    it looks (Grandeur or Craftsmanship above 0): an established fort of
    `garden_min_citizens`+, well fed and watered, nothing threatening, hands
    to spare, and the last set piece `garden_every_years` ago (sooner for a
    grand fort, later for a plain one)."""
    if young_fort(s, cfg):
        return False
    # a fort that cares how it looks: Grandeur or Craftsmanship above the middle
    if traits.get("grandeur", 0) <= 0 and traits.get("craftsmanship", 0) <= 0:
        return False
    if (s["dwarves"].get("total") or 0) < cfg["garden_min_citizens"]:
        return False
    # (0.102.1) fed and watered, not rich: 15 drinks a dwarf (the young-fort
    # line) kept every big fort out (region2, 228 dwarves, ~2 a dwarf), so no
    # garden or great hall ever started at Grandeur 60
    if food_per_dwarf(s) < cfg["good_times_food_per_dwarf"]:
        return False
    drink = (_d(s.get("stocks")).get("drink") or 0) / max(1, s["dwarves"].get("total") or 1)
    if drink < cfg["good_times_drink_per_dwarf"]:
        return False
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return False
    idle_need = idle_line(s, cfg, "garden_idle_share") / (2 if traits.get("grandeur", 0) >= 50 else 1)
    if _idle_share(s) < idle_need:
        return False
    last = memory.last_garden_tick
    # (0.105.47) pace: the statue garden's own (planner_garden.garden_pace, by Agriculture)
    every = cfg["garden_every_years"] / factor(traits, "grandeur") / max(1.0, float(pace or 1.0))
    return last is None or abs_tick(s) - last >= every * TICKS_PER_YEAR


def strain_unhappy_lines(s: dict, cfg: dict, traits: dict | None = None) -> tuple[float, float]:
    """(0.105.33) The unhappy shares that hold newcomers and let them come
    again, leaned by Growth: x factor(growth), kept within x0.5..x2 (the
    Merchant city at +60 holds at 30% and lets go at 18%, the Hermit hold at
    -60 at 13% and 8%; neutral forts 20% and 12%). Drink and meals stay
    unscaled: those are survival, not character."""
    t = traits if traits is not None else _traits(s)
    f = max(0.5, min(2.0, factor({"growth": float(_d(t).get("growth", 0) or 0)}, "growth")))
    return (round(cfg["strain_unhappy_pct"] * f, 1), round(cfg["strain_unhappy_ok_pct"] * f, 1))


def _of_all(s: dict, share):
    """The unhappy share of the citizens on the map, over them and the soldiers away."""
    from planner_recovery import fort_pop
    on_map, every = _d(s.get("dwarves")).get("total"), fort_pop(s)
    if not isinstance(share, (int, float)) or not isinstance(on_map, int) or not every or every <= on_map:
        return share
    return round(share * on_map / every, 1)


def fort_strain(s: dict, cfg: dict, held: bool = False, traits: dict | None = None) -> list:
    """(0.104.106) Why the fort can't take more dwarves now: too many
    unhappy, drink or meals too short a dwarf. While held, the "ok" levels
    must all be reached to let go (no flicker). [] when it's fine or unread.
    (0.105.33) Never while the fort is young: on day 17 of every fort of the
    8 Nov run there were no meals yet ("meals 0 a dwarf"), and the cap sat at
    7 through year 250, turning away the first waves. The unhappy lines lean
    with Growth (strain_unhappy_lines).
    (0.105.33 fix) A young fort skips only the unhappy and meals lines: one
    short of drink still takes no newcomers."""
    young = young_fort(s, cfg)
    import outcomes
    m = outcomes.measure(s)
    out = []
    un, dr, me = m.get("unhappy_pct"), m.get("drink_pd"), m.get("meals_pd")
    # (0.109.1) of the whole fort: with 27 of 106 on a raid the share of those
    # at home ran a third too high (the soldiers away counted with the rest)
    un = _of_all(s, un)
    k = "_ok" if held else ""
    # (0.105.8) and only once a few dwarves are unhappy: B (Monastery, 7
    # dwarves) was held at 7 from 12:24 for one miserable dwarf (14.3%, over
    # the 12% to let go), the only way under it nobody unhappy at all
    from planner_recovery import fort_pop
    pop = int(fort_pop(s) or 0)
    few = isinstance(un, (int, float)) and pop > 0 and un * pop / 100 < cfg.get("strain_unhappy_min", 3) - 0.01
    hold_at, ok_at = strain_unhappy_lines(s, cfg, traits)
    # (r2 h9) a young fort is let off the unhappy line only before a hold: a
    # fort under 20 dwarves turns "young" whenever its drink falls under 15 a
    # dwarf (established()), and F's hold went off and on with it (29 flips of
    # the cap between 20 and 100 in y250-y253, at 80-100% unhappy). The meals
    # line stays off for a young fort (day 17: no meals yet)
    young_un = young and not held
    if isinstance(un, (int, float)) and un >= (ok_at if held else hold_at) and not few and not young_un:
        out.append(f"{un:g}% unhappy")
    if isinstance(dr, (int, float)) and dr < cfg["strain_drink" + k + "_pd"]:
        out.append(f"drink {dr:g} a dwarf")
    if isinstance(me, (int, float)) and me < cfg["strain_meals" + k + "_pd"] and not young:
        out.append(f"meals {me:g} a dwarf")
    return out


from util import conf_lookup as _h9  # noqa: E402  (r6 c2) was a copy here


def _beds_short(s: dict) -> bool:
    """Fewer beds than dwarves (the buildings report): crowding."""
    import outcomes
    fb = outcomes.measure(s).get("free_beds")
    return isinstance(fb, (int, float)) and fb < 0


def _few_unhappy(s: dict, cfg: dict) -> bool:
    """(0.118v) Too few unhappy to shut a small fort's gate for that alone, with a bed for everyone. The Deep mine of 27 Dec: a year
    without a wave, 25 dwarves at last, 10 beds free, 18 drinks and 10 meals a dwarf, and 5 unhappy (20%) closed the cap at 25."""
    import outcomes
    from planner_recovery import fort_pop
    m = outcomes.measure(s)
    un, beds, pop = _of_all(s, m.get("unhappy_pct")), m.get("free_beds"), int(fort_pop(s) or 0)
    return (isinstance(un, (int, float)) and isinstance(beds, (int, float)) and beds >= 0
            and un * pop / 100 < cfg.get("strain_unhappy_min_beds", 8) - 0.01)


def note_pop_cap(s: dict, memory, cfg: dict) -> None:
    """(r2 h9) The cap's hold booked once a cycle (note_cycle, before plan):
    plan() reads it through strain_hold on a copy and never writes memory."""
    rules_ = player_rules(s)
    so = _d(s.get("society"))
    if not rules_["set_pop_cap"] or not isinstance(so.get("pop_cap"), int):
        return
    mode, _n = growth_mode(s, cfg)
    holds = rules_["fort_goal"] != "maintain" and mode != "shrink"
    strain_hold(s, memory, cfg, holds, None, write=True)


def strain_hold(s: dict, memory, cfg: dict, holds: bool = True, notes: list | None = None,
                write: bool = False) -> list:
    """(r2 h9) The strain that holds newcomers out now, with hysteresis and a
    minimum hold (memory.pop_cap_hold): the cap flipped 29 times in F and 11 in
    E between the survival floor (20, the strain hold) and Growth's 100, as
    drink and moods crossed the lines and back within days.
      * a hold begins (or ends) and then stands h9_pop_cap_min_hold_days
        (a hold for drink or meals short begins at once);
      * it ends only once the strain has been gone h9_pop_cap_release_days
        without a break (the "ok" lines of fort_strain, held=True);
      * unhappiness alone holds at most h9_strain_unhappy_max_days, unless
        beds are short: keeping migrants out did not make E's dwarves happier
        in three years at 20 (its unhappiness was not from crowding); it holds
        again only once the fort was no longer that unhappy.
    Returns the strain words ([] when newcomers may come). Not in Maintain or
    Extreme-low Growth (holds False): nothing is booked."""
    import copy as _copy
    h = getattr(memory, "pop_cap_hold", None)
    if not isinstance(h, dict):
        h = {}
        if write:
            try:
                memory.pop_cap_hold = h
            except Exception:  # noqa: BLE001
                pass
    if not write:
        h = _copy.deepcopy(h)                              # plan() reads, note_pop_cap books
    d = _d(s.get("date"))
    now = int(d.get("year") or 0) * TICKS_PER_YEAR + int(d.get("tick") or 0)
    for k in ("since", "clear_since", "unhappy_since", "unhappy_ok_since"):
        if isinstance(h.get(k), int) and h[k] > now:      # an older save loaded
            h.pop(k, None)
    regime = h.get("regime")
    if regime is None and getattr(memory, "strain_hold", False):
        regime = h["regime"] = "held"                      # an older memory: held, since unknown
    held = regime == "held"
    strain = fort_strain(s, cfg, held)
    if not holds:
        return strain
    if not held and strain and all("unhappy" in w for w in strain) and _few_unhappy(s, cfg):
        strain = []
    day = TICKS_PER_DAY
    unhappy_only = bool(strain) and all("unhappy" in w for w in strain)
    # unhappiness alone, for long and not from crowding: no longer a hold
    if not unhappy_only:
        if not strain or any("unhappy" not in w for w in strain):
            h.pop("unhappy_since", None)
    # (0.109.1) the fort got over it, and unhappiness may hold again, only once
    # it has been under the line to let go (not just under the one to hold) for
    # h9_strain_unhappy_clear_days without a break: C, y255-y256, dipped to
    # 19.1% (the hold's line 20) and a second hold of 168 days began at once
    if not any("unhappy" in w for w in fort_strain(s, cfg, True)):
        if not isinstance(h.get("unhappy_ok_since"), int):
            h["unhappy_ok_since"] = now
        if now - h["unhappy_ok_since"] >= int(_h9(cfg, "h9_strain_unhappy_clear_days")) * day:
            h.pop("unhappy_spent", None)
    else:
        h.pop("unhappy_ok_since", None)
    if not unhappy_only:
        pass
    elif h.get("unhappy_spent") and not _beds_short(s):
        if notes is not None:
            notes.append(f"unhappiness alone ({'; '.join(strain)}) no longer holds newcomers out: it did for "
                         f"{int(_h9(cfg, 'h9_strain_unhappy_max_days'))} days and the fort is no happier, with beds "
                         "for everyone (not crowding); drink or meals short still hold them")
        strain = []
    else:
        if not isinstance(h.get("unhappy_since"), int):
            h["unhappy_since"] = now
        if (now - h["unhappy_since"] >= int(_h9(cfg, "h9_strain_unhappy_max_days")) * day
                and not _beds_short(s)):
            h["unhappy_spent"] = True
            h.pop("unhappy_since", None)
            if notes is not None:
                notes.append(f"newcomers were held out {int(_h9(cfg, 'h9_strain_unhappy_max_days'))} days for "
                             f"unhappiness alone ({'; '.join(strain)}) and the fort is no happier; there are beds "
                             "for everyone, so it isn't crowding: migrants are let in again (drink or meals "
                             "short still hold them)")
            strain = []
    want = "held" if strain else "open"
    since = h.get("since")
    stood = not isinstance(since, int) or now - since >= int(_h9(cfg, "h9_pop_cap_min_hold_days")) * day
    if want == "held":
        h.pop("clear_since", None)
    if regime is None:
        h.update(regime=want, since=now)
        return strain
    if want == regime:
        return strain
    if want == "open":
        # the strain is gone: the hold ends once that has lasted, and the hold has stood
        if not isinstance(h.get("clear_since"), int):
            h["clear_since"] = now
        cleared = now - h["clear_since"] >= int(_h9(cfg, "h9_pop_cap_release_days")) * day
        if cleared and stood:
            h.update(regime="open", since=now)
            h.pop("clear_since", None)
            return []
        words = h.get("words") or "strained"
        if notes is not None:
            notes.append(f"the strain eased {(now - h['clear_since']) // day} day(s) ago: newcomers stay held until "
                         f"it has lasted {int(_h9(cfg, 'h9_pop_cap_release_days'))} days"
                         + ("" if stood else f" and the hold has stood {int(_h9(cfg, 'h9_pop_cap_min_hold_days'))}"))
        return [f"easing, held a while yet ({words})"]
    # newly strained: the open cap stands its time first, unless drink or
    # meals are short (survival: a wave into a dry fort dies of thirst)
    survival = any(w.startswith(("drink", "meals")) for w in strain)
    if not stood and not survival:
        if notes is not None:
            notes.append(f"the fort is strained ({'; '.join(strain)}) but the cap was opened only "
                         f"{(now - since) // day} day(s) ago: it stays open "
                         f"{int(_h9(cfg, 'h9_pop_cap_min_hold_days'))} days before it is held again (no flip-flop)")
        return []
    h.update(regime="held", since=now, words="; ".join(strain))
    return strain


def _pop_cap_rule(s: dict, memory, cfg: dict, citizens: int, proposals: list, notes: list) -> None:
    """DF's population cap from the Growth slider (Expand) or the size the
    fort had when Maintain was chosen. Lasts for the session; set again
    after a restart."""
    rules_ = player_rules(s)
    so = s["society"]
    if not rules_["set_pop_cap"] or not isinstance(so.get("pop_cap"), int):
        return
    mode, n = growth_mode(s, cfg)
    if rules_["fort_goal"] == "maintain":
        cap = memory.maintain_pop or citizens
        strict = cap                       # births only to replace losses
        why = f"Maintain: hold the fort at {cap} dwarves"
    elif mode == "uncapped":
        cap = strict = cfg["uncapped"]
        why = "Growth: no population cap"
    elif mode == "shrink":
        cap = strict = cfg["min_citizens"]
        why = "Growth: no newcomers while the fort shrinks"
    else:
        cap = n
        strict = cap + 20
        why = f"Growth: the fort grows toward {cap} dwarves"
    holds = rules_["fort_goal"] != "maintain" and mode != "shrink"
    strain = strain_hold(s, memory, cfg, holds, notes)
    held_why = []
    if s.get("fps_low") and holds:
        # slow game: no newcomers for now. Held at the fort's size when it first
        # ran slowly (deaths don't shrink it further; births replace losses)
        cap = min(cap, memory.fps_cap or max(7, citizens))
        held_why.append(f"the game runs slowly (FPS {s.get('fps_low')})")
    if strain and holds:
        # (0.104.106) the fort can't carry the dwarves it has: no newcomers
        # until it can, held at its size when the strain began. (0.104.120)
        # its own size, and also while the game runs slowly: Teacheroar's
        # slow-game cap of 405 (29 Oct) held nothing at 296 dwarves, 51% unhappy
        # (0.104.138) and never above the fort's size now: the remembered size
        # (293 when the strain began) let 76 newcomers into a fort of 217 after
        # the massacre; births still come through the strict cap
        cap = min(cap, memory.strain_cap or max(7, citizens), max(7, citizens))
        held_why.append(f"the fort is strained ({'; '.join(strain)})")
    if held_why:
        strict = cap + 10
        why = " and ".join(held_why) + ": no newcomers for now"
    cap = max(7, cap)
    strict = max(strict, cap)
    # (item5) the floor: a fort under it takes migrants and has children
    # whatever the sliders say (the fort stays small and closed, not extinct);
    # Extreme-low Growth shrinks the fort on purpose and is left alone
    floor = int(cfg.get("survival_floor") or 0)
    babies = {}
    if floor and citizens < floor and mode != "shrink":
        if cap < floor or strict < floor + 10:
            why = (f"{why}; but the fort is down to {citizens} dwarves, under its floor of {floor}: "
                   f"migrants and births let in up to it")
        cap = max(cap, floor)
        strict = max(strict, floor + 10)
        for k, ck in (("baby_cap", "floor_baby_cap"), ("baby_pct", "floor_baby_pct")):
            have, want = so.get(k), int(cfg.get(ck) or 0)
            if isinstance(have, int) and not isinstance(have, bool) and want and have < want:
                babies[k] = want
        h = _d(s.get("homes"))
        if isinstance(h.get("couples"), int):
            notes.append(f"the fort is under its floor of {floor} dwarves ({citizens}; {h.get('couples')} married "
                         f"couple(s), {h.get('children') or 0} child(ren)): DF's cap stays open to migrants and "
                         "births whatever the sliders; under 20 dwarves DF sends no strange moods")
        if babies:
            why += ("; DF's baby cap raised (" + ", ".join(f"{k.replace('_', ' ')} {so.get(k)} -> {v}"
                                                          for k, v in babies.items()) + ")")
    # (0.105.46, I4) a fallen fort's cap opened to migrants past the strain and
    # slow-game holds (brain/planner_recovery.py open_cap)
    try:
        from planner_recovery import open_cap
        cap, strict, why = open_cap(s, memory, cfg, citizens, cap, strict, why, babies)
    except Exception as e:  # noqa: BLE001
        notes.append(f"the recovery's population cap failed ({type(e).__name__}): the cap as the sliders say")
    if (so["pop_cap"] != cap or (isinstance(so.get("strict_pop_cap"), int) and so["strict_pop_cap"] != strict)
            or babies):
        proposals.append(Proposal("pop_cap", {"type": "set_population_cap", "cap": cap, "strict": strict, **babies},
                                  f"{why}: population cap {so['pop_cap']} (strict {so.get('strict_pop_cap')}) "
                                  f"-> {cap} (strict {strict})", 4))


JOIN_FLOOR_MINUTES = 10          # (fix148 X5) the short look's real-time floor
JOIN_FLOOR_LONG_MINUTES = 60     # ...and the fortnight's, once every level was seen


def _join_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.104.108, phase 12g; the player's findings after 38 years) Areas
    side by side on one level met only through the stairs, and corridors
    ended in rock. Every few days the bridge looks at the levels the AI built
    on, in turn, and joins two areas whose corridors come within 20 tiles
    through plain rock (2 wide, never into a room)."""
    if young_fort(s, cfg):
        return
    now = abs_tick(s)
    last = memory.last_join_tick
    days = max(1, int(memory.join_wait_days or 2))
    # (fix148 X5) and a real-time floor: a game day passes in ~15-40 s, so the
    # 2-day look came every minute or so (9b7dbef0)
    from planner_backoff import real_ticks
    wait = max(days * TICKS_PER_DAY, real_ticks(s, JOIN_FLOOR_MINUTES if days <= 2 else JOIN_FLOOR_LONG_MINUTES,
                                                     days=28 if days <= 2 else 84))   # (0.107.2) tidying: it takes an action's slot
    if last is not None and 0 <= now - last < wait:
        return
    proposals.append(Proposal("join_levels", {"type": "join_levels"},
                              "join areas on the same level that meet only through the stairs, "
                              "and corridors that end in rock; else widen a 1-wide corridor", 9))


def _shrink_rule(s: dict, memory, cfg: dict, citizens: int, proposals: list) -> None:
    """Extreme low Growth: send one dwarf away every so often (DFHack's
    emigration), never below the minimum. Not in Maintain."""
    mode, days = growth_mode(s, cfg)
    if mode != "shrink" or player_rules(s)["fort_goal"] == "maintain" or citizens <= cfg["min_citizens"]:
        return
    last = memory.last_expel_tick
    if last is not None and 0 <= abs_tick(s) - last < days * TICKS_PER_DAY:
        return
    import planner_lurkers as lurk            # (0.113) not the next one while the last still walks about
    if lurk.not_the_next(s, cfg):
        return
    proposals.append(Proposal("expel", {"type": "expel_dwarf", **lurk.followed(cfg)},
                              f"Growth (Extreme low): the fort shrinks, one dwarf leaves every {days} days; "
                              f"{citizens} now", 5))


# (0.105.10, 14.1 step 3) the levels that are the fort's own character: the
# weighted ladder's kinds, a set piece, or a level grown with the fort
CHARACTER_KINDS = {"jail", "suites", "tavern", "library", "barracks", "archery", "memorial", "temple", "garden"}


def is_character_level(a: dict) -> bool:
    """A start_project action (or an open project) that is the fort's own character."""
    a = _d(a)
    return bool(a.get("kind") in CHARACTER_KINDS or a.get("set_piece") or a.get("growth")
                or _d(a.get("summary")).get("set_piece"))


def homeless(s: dict) -> int:
    """(0.118v) Households with no bedroom, past the free ones they can walk to and those whose bed is on its way (planner_homes'
    own sum); 0 when the report doesn't say. The beds that stand count the hospital's, the barracks' and the jail's too: the Deep
    mine of 27 Dec had 28 beds for 25 dwarves and 7 of them without a room, the Merchant city 49 for 44 and 4."""
    h = _d(s.get("homes"))
    if "error" in h or "homes" in _d(s.get("_errors")):
        return 0
    n = {k: h[k] if isinstance(h.get(k), int) and not isinstance(h.get(k), bool) else 0
         for k in ("rooms_wanted", "rooms_reachable", "free_bedrooms", "free_waiting")}
    reach = n["rooms_reachable"] if "rooms_reachable" in h else n["rooms_wanted"]
    return max(0, n["rooms_wanted"] - min(n["free_bedrooms"], reach) - n["free_waiting"])


def character_slot_reserved(s: dict, traits: dict, cfg: dict, memory, open_: list) -> str | None:
    """(0.105.10, 14.1 step 3) Is the last free building slot the fort's own?
    Once the basics are met (beds for everyone, food and drink, the basic
    workshops, a dining hall), and no level of the fort's character is
    under way, one of the two slots goes to it: storage, bedrooms ahead of
    need and workshop levels for bottlenecks take the other. Why: the six
    forts' slots (y250-257) went to storage (9-13 levels each), bedrooms and
    workshop levels; barracks, temples, gardens and libraries got 0-4, so
    six presets built the same forts. A reason in words, or None."""
    if young_fort(s, cfg) or player_rules(s)["fort_goal"] == "maintain":
        return None
    # (review) a slow game or a crisis holds expansion: the need goes ahead
    if s.get("fps_low") or (memory is not None and _d(getattr(memory, "crisis", None)).get("why")):
        return None
    max_open = _d(s.get("projects")).get("max_open") or 2
    mine = set(getattr(memory, "character_projects", None) or []) if memory is not None else set()
    if len(open_) != max_open - 1 or any(is_character_level(p) or p.get("id") in mine for p in open_):
        return None
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    b = _d(s.get("buildings"))
    if int(_d(b.get("other")).get("Bed") or 0) < citizens or homeless(s):
        return None
    if not _d(b.get("zones")).get("DiningHall"):
        return None
    shops = {**_d(b.get("workshops")), **_d(b.get("furnaces"))}
    if any(not shops.get(w) for w in BASIC_WORKSHOPS):
        return None
    drink = int(_d(s.get("stocks")).get("drink") or 0) / citizens
    if food_per_dwarf(s) < cfg["character_food_per_dwarf"] or drink < cfg["character_drink_per_dwarf"]:
        return None
    return "beds, food, drink and workshops enough"


def character_slot_filter(s: dict, proposals: list, notes: list) -> list:
    """(0.105.10) While the last slot is the fort's own, no other rule's
    ordinary new level takes it (urgent levels have slots of their own)."""
    cs = _d(s.get("_character_slot"))
    if not cs:
        return proposals
    import crisis
    held = [p for p in proposals if p.action.get("type") == "start_project" and not p.action.get("urgent")
            and not is_character_level(p.action) and p.rule not in crisis.RECOVERY_RULES]
    if held:
        notes.append(f"the last building slot waits for the fort's own {cs.get('kind')} level: "
                     + ", ".join(sorted({f"{p.action.get('kind')} ({p.rule})" for p in held})) + " wait")
    return [p for p in proposals if p not in held]


def first_basics(s: dict, cfg: dict, memory, rooms_share: float | None = None, beds_coming: int = 0) -> bool:
    """(0.116, out of piety_slot) A bed for everyone, the hall, the basic benches, food and drink over the lower lines, no crisis, no
    slow game: a young fort may begin on what is its own. `rooms_share`: bedrooms dug (their beds on the way) for that share will do."""
    if s.get("fps_low") or (memory is not None and _d(getattr(memory, "crisis", None)).get("why")):
        return False
    if {"stocks", "buildings", "dwarves"} & set(_d(s.get("_errors"))):
        return False
    citizens = int(_d(s.get("dwarves")).get("total") or 0)
    if citizens < 1:                            # (not told: no fort of one)
        return False
    b = _d(s.get("buildings"))
    zones, homes, need = _d(b.get("zones")), int(_d(b.get("other")).get("Bed") or 0), citizens
    if rooms_share is not None:                 # (a room has its zone from the day its level is dug, weeks before the bed)
        homes, need = max(homes, int(zones.get("Bedroom") or 0)), citizens * rooms_share
    if homes + beds_coming < need or not zones.get("DiningHall"):
        return False
    shops = {**_d(b.get("workshops")), **_d(b.get("furnaces"))}
    if any(not shops.get(w) for w in BASIC_WORKSHOPS):
        return False
    drink = int(_d(s.get("stocks")).get("drink") or 0) / citizens
    return (food_per_dwarf(s) >= cfg["character_piety_food_per_dwarf"]
            and drink >= max(cfg["character_piety_drink_per_dwarf"], cfg["urgent_drink_per_dwarf"]))


def piety_slot(s: dict, traits: dict, cfg: dict, memory, open_: list) -> str | None:
    """(0.105.23, 14.1 step 4b) The Monastery's bend of the character slot:
    at Piety `character_piety_bend` and up, the last free slot may go to a
    shrine before food and drink reach the basics (B: its slot shut for
    want of drink while it held 3 drink a dwarf, the ladder's temple behind
    storage), with beds for all, a dining hall and the basic workshops, food
    and drink over their own lower lines, and never in a crisis or a slow
    game. A reason in words, or None (character_slot_reserved holds the slot
    itself once the basics are met)."""
    if (traits.get("piety", 0) or 0) < cfg["character_piety_bend"]:
        return None
    # (0.115) a young fort too: the lines below are its beds, hall, benches, food and drink. "Young" lasts until 40 meals a
    # dwarf lie in store: on the model the Monastery's first temple stood 72 days after the Garden fort's
    # (one: the further ones wait until the fort is grown)
    if player_rules(s)["fort_goal"] == "maintain" or young_fort(s, cfg) and _d(_d(s.get("locations")).get("count")).get("TEMPLE"):
        return None
    max_open = _d(s.get("projects")).get("max_open") or 2
    mine = set(getattr(memory, "character_projects", None) or []) if memory is not None else set()
    if len(open_) != max_open - 1 or any(is_character_level(p) or p.get("id") in mine for p in open_):
        return None
    if not first_basics(s, cfg, memory):
        return None
    drink = int(_d(s.get("stocks")).get("drink") or 0) / max(1, int(_d(s.get("dwarves")).get("total") or 0))
    return (f"Piety {int(traits.get('piety', 0)):+d}: a shrine before food and drink are met "
            f"({food_per_dwarf(s):.0f} food, {drink:.1f} drink a dwarf)")


LADDER_BASE = {"jail": 9.5, "suites": 9.0, "tavern": 8.5, "library": 8.0, "barracks": 7.5, "archery": 7.0,
               "memorial": 6.5, "temple": 6.0, "garden": 5.5, "great hall": 5.0, "hospital": 5.5}


# (slider, divisor): +100 on the slider adds 100/divisor to the level's score
LADDER_TRAITS = {"jail": [("justice", 50)], "suites": [("deference", 50)],
                 "tavern": [("welfare", 100), ("outsiders", 100)], "library": [("welfare", 100), ("craftsmanship", 100)],
                 "barracks": [("militarism", 40)], "archery": [("militarism", 50)],
                 "memorial": [("grandeur", 100), ("piety", 100)], "temple": [("piety", 33)],
                 "garden": [("grandeur", 50), ("agriculture", 100)],   # (0.105.47) the Garden fort's gardens
                 "great hall": [("grandeur", 40)],
                 "hospital": [("welfare", 50)]}


def _ladder_kind(action: dict) -> str:
    return action.get("set_piece") or action.get("kind") or "?"


def _ladder_word(action: dict) -> str:
    return _ladder_kind(action)


def ladder_score(action: dict, s: dict, traits: dict, cfg: dict, memory=None) -> float:
    """(0.98) How urgent an optional level is: its place in the old ladder,
    plus the sliders that care about it, plus 2 when dwarves are distracted
    by the need it meets (a tavern for company, a library for learning, a
    temple for prayer), plus the fort's own leaning on those sliders (small:
    a tie-breaker that makes two default forts order things differently)."""
    kind = _ladder_kind(action)
    score = LADDER_BASE.get(kind, 5.0)
    lean = {}
    if memory is not None and isinstance(getattr(memory, "culture", None), dict):
        from leanings import totals
        lean = totals(memory.culture)
    for slider, div in LADDER_TRAITS.get(kind, []):
        if slider == "agriculture" and not cfg.get("garden_fort", True):
            continue                          # (0.105.47) the Garden fort's term, with its switch
        score += ((traits.get(slider, 0) or 0) + 0.5 * (lean.get(slider, 0) or 0)) / div
    # (0.103.2) quirks that put a hall first
    if memory is not None:
        for rule, k in (("mead_hall", "tavern"), ("library_first", "library"), ("memorials_first", "memorial"),
                        ("legend_pride", "garden"), ("legend_pride", "great hall")):
            if kind == k and has_rule(getattr(memory, "culture", None), rule):
                score += 2.0
    if action.get("growth"):
        score += GROWTH_EXTRA_SCORE           # (0.104.85) a second hall after the first-time needs
    needs = {"tavern": SOCIAL_NEEDS, "library": LEARNING_NEEDS, "temple": ("PrayOrMeditate",)}.get(kind)
    if needs and unmet(s, *needs) >= cfg["needs_build_at"]:
        score += 2.0
    if kind in ("barracks", "archery") and not action.get("growth"):
        from planner_squads_train import long_bare
        if long_bare(s, memory, cfg, kind):
            score += 8.0                      # (0.118t) above a temple's 10.5 and its longing's 2
    # (0.103.20) the season's character decision put this hall first
    if memory is not None:
        import season
        if season.raised(memory, abs_tick(s)) == kind:
            score += season.RAISE_BONUS
        import ruler_charter
        score += ruler_charter.order_bonus(memory, kind)          # (dev109) the ruler's order of halls
    return round(score, 2)


# kind: (where it is counted, dwarves for each one at neutral sliders, the
# sliders that want more, the words). The want: citizens / per x the mean of
# 2^(slider/100); soldiers for barracks.
GROWTH = {
    "tavern": ("INN_TAVERN", 70, ("outsiders", "welfare"), "tavern"),
    "library": ("LIBRARY", 120, ("craftsmanship", "welfare"), "library"),
    "hospital": ("HOSPITAL", 150, ("welfare",), "hospital"),
    "barracks": ("Barracks", 20, ("militarism",), "barracks"),
    # (0.104.161, 14.1) a martial fort's ranges grow with its army, a devout
    # fort raises grander temples, a harsh one a prison (counted by cells:
    # each jail cell is its own dungeon zone). The 14.1 exit test: War-hold
    # and Monastery, a game year each, built the same levels.
    "archery": ("ArcheryRange", 40, ("militarism",), "archery range"),
    "temple": ("TEMPLE", 100, ("piety",), "temple"),
    "jail": ("Dungeon", 25, ("justice",), "jail cell"),
}


GROWTH_SOLDIERS = {"barracks", "archery"}     # counted by soldiers, not citizens


GROWTH_ZONES = {"barracks", "archery", "jail"}  # counted by zones, not locations


GROWTH_MAX_OF = {"jail": 24}                  # cells: three jails of 8


# (0.104.161) kinds only a fort whose slider asks for them grows (slider, config key of its line)
GROWTH_AT = {"archery": ("militarism", "archery_more_militarism"), "temple": ("piety", "temple_more_piety"),
             "jail": ("justice", "prison_justice_at")}


GROWTH_EXTRA_SCORE = -3.5     # below a set piece at neutral sliders; a slider of +100 brings one level


GROWTH_MAX = 4                    # at most this many of each


def growth_want(kind: str, traits: dict, citizens: int, soldiers: int) -> int:
    where, per, sliders, _ = GROWTH[kind]
    f = sum(factor(traits, x) for x in sliders) / len(sliders)
    base = soldiers if kind in GROWTH_SOLDIERS else citizens
    return max(0, min(GROWTH_MAX_OF.get(kind, GROWTH_MAX), int(base * f // per)))


def settled_times(s: dict, memory, traits: dict, cfg: dict) -> bool:
    """(0.104.161, 14.1) Settled enough for the fort to keep growing its
    character (a second barracks, a prison, a grander temple): established,
    fed and watered, nothing that can reach the dwarves, not strained. Unlike
    good_times it doesn't ask that the fort cares how it looks, nor for idle
    hands or a set piece's wait: War-hold (Grandeur -40) never had good times,
    so its barracks never grew past the first."""
    if young_fort(s, cfg):
        return False
    cit = int(_d(s.get("dwarves")).get("total") or 0)
    if cit < cfg["garden_min_citizens"]:
        return False
    if food_per_dwarf(s) < cfg["good_times_food_per_dwarf"]:
        return False
    if (_d(s.get("stocks")).get("drink") or 0) / max(1, cit) < cfg["good_times_drink_per_dwarf"]:
        return False
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return False
    return not fort_strain(s, cfg)


def growth_wait(memory, kind: str, now: int, cfg: dict) -> str:
    """(0.104.161) Why a further hall of this kind waits ('' if it needn't):
    one a season, and a lifetime cap (a hall whose count never rises in the
    report must not be dug again and again)."""
    rec = _d(_d(getattr(memory, "culture", None)).get("growth_levels")).get(kind)
    if not isinstance(rec, dict):
        return ""
    if int(rec.get("n") or 0) >= cfg["growth_levels_max"]:
        return f"{rec.get('n')} built already"
    t = rec.get("tick")
    if isinstance(t, int) and 0 <= now - t < cfg["growth_gap_days"] * TICKS_PER_DAY:
        return f"the last one {(now - t) // TICKS_PER_DAY} days ago"
    return ""


def growth_candidates(s: dict, traits: dict, cfg: dict, memory, allow: dict, kinds_open, locations: dict,
                      zones: dict, citizens: int) -> list:
    """A second (or further) hall of a kind the fort has, while it has fewer
    than its size and sliders want, one kind at a time and at most one of a
    kind a season. (0.104.161) A kind the fort's sliders lean toward comes in
    settled times; any other waits for good times (which a plain fort never
    has: War-hold's barracks never grew past the first)."""
    settled = settled_times(s, memory, traits, cfg)
    good = good_times(s, memory, traits, cfg)
    if not (settled or good):
        return []
    soldiers = int(_d(s.get("military")).get("soldiers") or 0)
    now = abs_tick(s)
    out = []
    for kind, (where, per, sliders, word) in GROWTH.items():
        if not allow.get(kind, True) or kind in kinds_open:
            continue
        if not (good or (settled and sum(factor(traits, x) for x in sliders) / len(sliders) > 1)):
            continue                      # (0.104.161) the sliders don't ask for it: good times only
        if kind in GROWTH_AT and (traits.get(GROWTH_AT[kind][0], 0) or 0) < cfg[GROWTH_AT[kind][1]]:
            continue                      # (0.104.161) only a fort whose slider asks for it
        if kind == "jail" and (not justice_held(s) or not jail_plan(traits, cfg, citizens)):
            continue                      # nobody to fill the cells
        if kind == "archery" and not any(is_ranged(q) and (q.get("members") or 0) > 0
                                         for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)):
            continue                      # no crossbows to train
        have = int((zones if kind in GROWTH_ZONES else locations).get(where) or 0)
        want = growth_want(kind, traits, citizens, soldiers)
        if have < 1 or have >= want:
            continue                      # the first one is the ladder's own; enough already
        if growth_wait(memory, kind, now, cfg):
            continue
        why = ", ".join(f"{TRAIT_NAMES_SHORT.get(x, x)} {int(traits.get(x, 0) or 0):+d}" for x in sliders
                        if traits.get(x))
        if kind == "tavern":
            action = {"type": "start_project", "kind": "tavern",
                      "tables": max(4, min(20, math.ceil(citizens / 10 * tavern_factor(traits))))}
        elif kind == "library":
            action = {"type": "start_project", "kind": "library", "bookcases": 6}
        elif kind == "hospital":
            action = {"type": "start_project", "kind": "hospital", "beds": max(4, min(12, citizens // 20))}
        elif kind == "archery":
            action = {"type": "start_project", "kind": "archery", "lanes": 3, "length": 12}
        elif kind == "temple":
            # a temple to all gods (no deity): the bridge knows "shrine" and "grand" only
            action = {"type": "start_project", "kind": "temple",
                      "size": "grand" if (traits.get("piety", 0) or 0) >= 100 else "shrine"}
        elif kind == "jail":
            action = {"type": "start_project", "kind": "jail", "cells": max(2, min(8, want - have))}
        else:
            action = {"type": "start_project", "kind": "barracks", "beds": 20}
        action["growth"] = True
        base = f"{soldiers} soldiers" if kind in GROWTH_SOLDIERS else f"{citizens} dwarves"
        tail = {"temple": f": another, {action.get('size')} temple to all gods",
                "jail": f": a prison, another jail of {action.get('cells')} cells"}.get(kind, f": another {word}")
        out.append((action, f"{base} and {have} {word}{'s' if have > 1 else ''}; the fort wants {want}"
                            + (f" ({why})" if why else "") + tail))
    return out


TRAIT_NAMES_SHORT = {"outsiders": "Outsiders", "welfare": "Welfare", "craftsmanship": "Craft",
                     "militarism": "Militarism", "piety": "Piety", "justice": "Justice"}
