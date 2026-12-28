"""(0.106 homes) Rooms, prayer, clothes, ghosts and the stressed: what fort B showed.

The 5 Dec run, fort B (13.9% unhappy, the only fort over 10%): 42-44 of 91
dwarves without a bedroom from winter 253 on. Its level of 32 rooms had every
bed standing and every room given while it waited 233 days for cabinets and
doors, and planner_homes dug no other level while any bedrooms level stood
open; the asks before were refused by the full building slots. A ghost walked
99 days (y253 day 204 to 303) while no blank slab was made: the blank's order
had got stuck and was held. 45 cloth went into bags beside nine small orders
of shoes, 53 barefoot. In four years the stress care acted on nobody.

  bedrooms_block   an open level blocks the next one only while it is dug or
                   most of its beds are missing; a dormitory never does
  furniture_early  beds and doors of a level ordered while it is still dug
  temple_by_need   a second temple, then a shrine for the god with the most
                   unmet worshippers, by unmet prayer whatever the Piety; ended
                   when two of them changed nothing
  slab_rule        a walking ghost's blank slab past the stuck hold; one or two
                   blanks kept in store
  bags_wait        no more bags of cloth while many go without clothes
  danger_release   a soldier near breaking leaves the squad before the tantrum
                   (stress_release, lua/ai-feat-homes.lua), whatever they long for
  chronic_more     the chronic tantrum cases after the worst one

Each has its switch in brain/features/f_homes.py; a key that isn't in the
config (the feature left out) counts as off: the old behaviour.
"""

from __future__ import annotations

import math

from digest import _d, _l
from util import is_int as _num
from planner_core import (Proposal, TICKS_PER_DAY, _has_shop, _real_locations, _refused_wait, abs_tick,
                          player_rules, queued, stone_short, stuck_hold_days)

__all__ = ["CONFIG", "on", "level_beds", "bedrooms_block", "note_homes", "urgent_homes", "furniture_early",
           "furniture_order", "note_temple", "temple_by_need", "release_room", "leaving", "projects_read", "access_book", "record_access", "slab_rule", "bags_wait", "clothes_short", "danger_rows",
           "danger_release", "chronic_more", "journal_line"]

CONFIG = {
    "homes_on": True,
    # rooms
    "homes_next_level": True,          # an open bedrooms level blocks the next only while dug or short of beds
    "homes_beds_missing_share": 0.25,  # ...or while more than this share of its beds is missing
    "homes_levels_max": 3,             # bedroom levels (not dormitories) open at once at most
    "homes_urgent": True,              # a level past the slots' cap when many wait long
    "homes_urgent_roomless": 10,       # households without a room...
    "homes_urgent_days": 28,           # ...for this many days
    "homes_furniture": True,           # beds and doors ordered while the level is dug, boxes and cabinets last
    "homes_furniture_dug": 0.0,        # share of the level dug before its beds and doors are ordered (0.119: 0.4 before; the first tile)
    # prayer
    "homes_temple": True,
    "homes_temple_badly": 10,          # citizens badly missing prayer (or homes_temple_share of the fort)
    "homes_temple_share": 0.1,
    "homes_temple_god_min": 8,         # unmet worshippers of a god without a temple for a shrine of its own
    "homes_temples_max": 5,
    "homes_temple_gap_days": 168,      # from its opening until it is judged, and the next may come
    "homes_temple_better": 0.8,        # badly missing prayer down to this share: the last one helped
    "homes_temple_stop_days": 672,     # two that didn't help: none for this long
    # clothes and ghosts
    "homes_clothes": True,
    "homes_clothes_share": 0.1,        # citizens without shoes, trousers or shirt (the worst of the three)
    "homes_shoes_min": 3,              # leather or cloth in store before shoes are ordered (was 10)
    "homes_bags_enough": 0.2,          # bags a citizen in the fort: past this none while clothes are short
    "homes_slabs": True,
    "homes_slabs_ahead": 2,            # blank slabs kept
    "homes_slabs_min_citizens": 20,
    # visitors
    "homes_citizens_only": True,       # taverns, temples, libraries, guildhalls closed to visitors in every fort
    # stress
    "homes_stress": True,
    "homes_stress_cases": 3,           # dwarves the stress care and the chronic care see to in a cycle
    "homes_risk_longterm": 20000,      # long-term stress that counts as near breaking (was 50000)
    "homes_danger": True,
    "homes_danger_longterm": 10000,    # a very unhappy soldier with this much long-term stress leaves the squad
    # journal
    "homes_journal_days": 28,
}

BED = ("wooden_bed", "metal_bed")
DOOR = ("stone_door", "wooden_door", "metal_door", "glass_door")


def on(cfg: dict, key: str) -> bool:
    return bool(_d(cfg).get("homes_on") and _d(cfg).get(key))


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def _dorm(p: dict) -> bool:
    return _d(p.get("summary")).get("dormitory") is True or _d(p.get("action")).get("dormitory") is True


def projects_read(s: dict) -> bool:
    return ("projects" not in _d(s.get("_errors")) and isinstance(s.get("projects"), dict)
            and "error" not in s["projects"] and isinstance(s["projects"].get("open"), list))


# --- rooms ------------------------------------------------------------------------------

def level_beds(p: dict) -> int:
    return _n(_d(p.get("summary")).get("beds")) or _n(_d(p.get("furniture")).get("Bed"))


def bedrooms_block(s: dict, cfg: dict) -> str | None:
    """Why no new bedrooms level starts now, or None. The rooms of a level being
    furnished are zoned and given already (homes.rooms_wanted counts none of them)."""
    levels = [p for p in _open(s) if p.get("kind") == "bedrooms"]
    if not on(cfg, "homes_next_level"):
        return "a bedrooms level is open" if levels else None
    levels = [p for p in levels if not _dorm(p)]
    if len(levels) >= int(cfg["homes_levels_max"]):
        return f"{len(levels)} bedroom levels are open"
    for p in levels:
        fur = p.get("furnish")
        if p.get("phase") != "furnish" or not isinstance(fur, dict):
            return f"the bedrooms level {p.get('id')} is still dug"
        waiting = fur.get("waiting")
        missing, beds = waiting.get("Bed", 0) if isinstance(waiting, dict) else None, level_beds(p)
        if not _num(missing):
            return f"what the bedrooms level {p.get('id')} waits for is unread"
        if missing and (beds <= 0 or missing > beds * float(cfg["homes_beds_missing_share"])):
            return f"the bedrooms level {p.get('id')} waits for {missing} of its {beds} beds"
    return None


def note_homes(s: dict, memory, cfg: dict) -> None:
    """Since when many households have had no room (kept through an unread report)."""
    book = memory.ext.setdefault("homes", {})
    wanted, now = _d(s.get("homes")).get("rooms_wanted"), abs_tick(s)
    since = book.get("short_since")
    if _num(since) and since > now:
        book.pop("short_since")                 # an older save loaded
        since = None
    if not _num(wanted):
        return
    at = int(cfg["homes_urgent_roomless"])
    if wanted >= at and not _num(since):
        book["short_since"] = now
    elif wanted < at * 0.7:
        book.pop("short_since", None)


def urgent_homes(s: dict, memory, cfg: dict, proposals: list) -> None:
    """The bedrooms asked past the cap ("already 5 unfinished building projects":
    B's homes_dig, 60 households roomless, waited 82 days for another go)."""
    if not on(cfg, "homes_urgent"):
        return
    since, now = _d(memory.ext.get("homes")).get("short_since"), abs_tick(s)
    if not _num(since) or now - since < int(cfg["homes_urgent_days"]) * TICKS_PER_DAY:
        return
    for p in proposals:
        if p.rule == "homes_dig" and p.action.get("type") == "start_project":
            p.action = dict(p.action, urgent=True)
            p.priority = min(p.priority, 3)
            p.reason += f" (short for {(now - since) // TICKS_PER_DAY} days: ahead of the levels under way)"


def furniture_early(s: dict, cfg: dict, proposals: list) -> None:
    """Beds and doors for a bedrooms level that is still dug, less what is in
    store and ordered (B: the doors were ordered 140 days after the beds)."""
    if not on(cfg, "homes_furniture") or not projects_read(s) or "orders" in _d(s.get("_errors")):
        return
    su, st, b = _d(s.get("supplies")), _d(s.get("stocks")), _d(s.get("buildings"))
    due, need = [], {"Bed": 0, "Door": 0}
    for p in _open(s):
        dig = _d(p.get("dig"))
        if p.get("kind") == "bedrooms" and p.get("phase") == "dig" and _n(dig.get("total")) > 0 \
                and _n(dig.get("dug")) >= max(1, float(cfg["homes_furniture_dug"]) * _n(dig.get("total"))):
            due.append(p)
            for k in need:
                need[k] += _n(_d(p.get("furniture")).get(k))
        for k in need:
            need[k] += _n(_d(_d(p.get("furnish")).get("waiting")).get(k))
    if not due:
        return
    ordered = {p.action.get("recipe") for p in proposals if p.action.get("type") == "work_order"}
    logs = su.get("wood_reach") if _num(su.get("wood_reach")) else _n(st.get("wood"))
    what = f"the bedrooms level (project {due[0].get('id')}) is being dug"
    for kind, have, recipes in (("Bed", su.get("beds"), BED), ("Door", su.get("doors"), DOOR)):
        if not _num(have) or ordered & set(recipes):
            continue
        # (0.119) those on order count, but an order of one door holds back no other (28 Dec: 29 doors 56 days without one)
        coming = queued(s, set(recipes))
        if coming and need[kind] - have - coming < 3:
            continue
        n = min(need[kind] - have - coming, int(cfg["max_order"]))
        if n <= 0:
            continue
        recipe, shop = recipes[0], "Carpenters" if kind == "Bed" else "Masons"
        if kind == "Door" and (stone_short(s, n) or not _has_shop(b, "Masons")):
            recipe, shop = "wooden_door", "Carpenters"
        if recipe.startswith("wooden"):
            n = min(n, logs - 5)                # (never the last logs: a mood's, the well's bucket)
            logs -= max(0, n)
        if n <= 0 or not _has_shop(b, shop):
            continue
        proposals.append(Proposal("homes_furniture", {"type": "work_order", "recipe": recipe, "amount": n},
                                  f"{what}: {n} {kind.lower()}(s) made now, so its rooms are lived in as soon as "
                                  "they are dug", 3, True))


def furniture_order(s: dict, cfg: dict, proposals: list) -> None:
    """Of the furniture orders for the bedrooms: beds, then doors, boxes and cabinets
    last (one such order a cycle goes; by the alphabet the door came after both)."""
    if not on(cfg, "homes_furniture"):
        return
    homes, others = {}, set()
    for p in _open(s):
        for k, n in _d(_d(p.get("furnish")).get("waiting")).items():
            if p.get("kind") == "bedrooms":
                homes[k] = homes.get(k, 0) + _n(n)
            else:
                others.add(k)
    if not homes:
        return
    for p in proposals:
        r = str(p.action.get("recipe") or "")
        if p.rule != "furniture" or p.action.get("type") != "work_order":
            continue
        if (homes.get("Bed") or homes.get("Door")) and (
                r.endswith("_chest") and "Box" not in others or r.endswith("_cabinet") and "Cabinet" not in others):
            p.priority = max(p.priority, 4)


# --- prayer -----------------------------------------------------------------------------

def note_temple(s: dict, memory, cfg: dict) -> None:
    """The last temple raised for prayer: {at, id, n (temples then), badly, tries, opened,
    judged}. It is judged homes_temple_gap_days after it opened, by how many still badly
    miss prayer; one given up unbuilt is forgotten."""
    book, now = memory.ext.setdefault("homes", {}), abs_tick(s)
    t = book.get("temple")
    if not isinstance(t, dict):
        return
    if any(_num(t.get(k)) and t[k] > now for k in ("at", "opened", "gone", "judged")) or not _num(t.get("at")):
        book.pop("temple")                      # an older save loaded
        return
    if _num(t.get("judged")):
        return
    if not _num(t.get("opened")):
        loc = _d(s.get("locations"))
        if not projects_read(s) or "locations" in _d(s.get("_errors")) or not isinstance(loc.get("list"), list):
            return
        if any(p.get("kind") == "temple" and (p.get("id") == t.get("id") or t.get("id") is None) for p in _open(s)):
            t.pop("gone", None)
            return
        if _real_locations(_d(loc.get("count")), "TEMPLE", memory, _l(loc["list"])) > _n(t.get("n")):
            t["opened"] = now
            book.pop("temple_lost", None)
        elif now - t.setdefault("gone", now) >= 7 * TICKS_PER_DAY:      # (the locations are read every 2 days)
            # (0.107) the second one given up unbuilt: a rest, or a new one is dug every week for ever
            lost = _n(book.get("temple_lost")) + 1
            book["temple_lost"] = 0 if lost >= 2 else lost
            if _n(t.get("tries")) or lost >= 2:
                book["temple"] = {"at": t["at"], "tries": max(_n(t.get("tries")), 2 if lost >= 2 else 0), "judged": now}
            else:
                book.pop("temple")
        return
    badly = _d(_d(_d(s.get("needs")).get("needs")).get("PrayOrMeditate")).get("badly")
    if _num(badly) and now - t["opened"] >= int(cfg["homes_temple_gap_days"]) * TICKS_PER_DAY:
        better = badly <= float(cfg["homes_temple_better"]) * _n(t.get("badly"))
        t.update(judged=now, tries=0 if better else _n(t.get("tries")) + 1)


def temple_by_need(s: dict, memory, cfg: dict, citizens: int, proposals: list, notes: list) -> None:
    if not on(cfg, "homes_temple") or not projects_read(s):
        return
    errs, nd, loc = _d(s.get("_errors")), _d(s.get("needs")), _d(s.get("locations"))
    if {"needs", "locations"} & set(errs) or "error" in nd or not isinstance(loc.get("list"), list):
        return
    rules_ = player_rules(s)
    if rules_["fort_goal"] == "maintain" or not rules_["levels"].get("temple", True):
        return
    badly = _n(_d(_d(nd.get("needs")).get("PrayOrMeditate")).get("badly"))
    if badly < max(int(cfg["homes_temple_badly"]), math.ceil(citizens * float(cfg["homes_temple_share"]))):
        return
    if any(p.get("kind") == "temple" for p in _open(s)) or any(
            p.action.get("type") == "start_project" and p.action.get("kind") == "temple" for p in proposals):
        return
    temples = [e for e in _l(loc["list"]) if isinstance(e, dict) and e.get("type") == "TEMPLE"]
    real = _real_locations(_d(loc.get("count")), "TEMPLE", memory, temples)
    if real < 1 or real >= int(cfg["homes_temples_max"]):
        return                                  # the first one is the ladder's (or the urgent shrine)
    now, last = abs_tick(s), _d(_d(memory.ext.get("homes")).get("temple"))
    if last:
        if not _num(last.get("judged")):
            return                              # being built, or not used for long enough yet (note_temple)
        if _n(last.get("tries")) >= 2 and now - last["judged"] < int(cfg["homes_temple_stop_days"]) * TICKS_PER_DAY:
            notes.append(f"{badly} citizens badly miss prayer, and the last {last['tries']} temples raised for it "
                         "changed little: they lack the time, not the place")
            return
    try:
        import learning
        if "temple" in learning.held_levels(memory, now):
            return
    except Exception:  # noqa: BLE001  (an odd memory: not held)
        pass
    act = {"type": "start_project", "kind": "temple", "size": "shrine", "by_need": "prayer",
           "asked": {"badly": badly, "temples": real}}
    if real < 2:
        why = "the one temple can't hold them all: a second, to every god"
    else:
        have = {e.get("deity_hf") for e in temples} | {h for e in temples for h in _l(e.get("religion_deities"))}
        ids = _d(nd.get("deity_ids"))
        rows = sorted(((-_n(v), str(g)) for g, v in _d(nd.get("deities")).items()
                       if _num(ids.get(g)) and ids[g] not in have))
        if not rows or -rows[0][0] < int(cfg["homes_temple_god_min"]):
            return
        n, god = -rows[0][0], rows[0][1]
        act["deity_hf"] = ids[god]
        why = f"{n} of them pray to {god}, who has no temple here: a small shrine"
    proposals.append(Proposal("homes_temple", act, f"{badly} citizens badly miss prayer with {real} temple(s): {why}", 5))


# --- citizens only ------------------------------------------------------------------------

def access_book(memory) -> dict:
    """{location id: [visitors, non-citizens]}: what each location the AI made
    citizens-only let in before (planner_visitors restores exactly that)."""
    return _d(_d(_d(getattr(memory, "ext", None)).get("homes")).get("access"))


def record_access(action: dict, reply: dict, book: dict) -> None:
    """A citizens-only close: the bits as the bridge read them just before, the first
    time (`was`; `ours`: ids the AI had closed to visitors already, so open before).
    note_locations forgets them (restored, or yours)."""
    acc = book.setdefault("access", {})
    changed = [i for i in _l(reply.get("changed")) if _num(i)]
    if action.get("visitors") is False and action.get("non_citizens") is False:
        was, ours = _d(reply.get("was")), set(_l(action.get("ours")))
        for i in changed:
            w = _l(was.get(str(i)))
            if str(i) not in acc and len(w) == 2:
                acc[str(i)] = [bool(w[0]) or i in ours, bool(w[1])]


# --- clothes and ghosts -----------------------------------------------------------------

def clothes_short(s: dict, cfg: dict) -> int:
    """How many go without shoes, trousers or a shirt (the worst of the three) when
    that is homes_clothes_share of the fort or more; 0 otherwise or unread."""
    cl = _d(_d(s.get("needs")).get("clothing"))
    n = max((_n(v) for v in _d(cl.get("without")).values()), default=0)
    return n if n >= max(3, _n(cl.get("citizens")) * float(cfg["homes_clothes_share"])) else 0


def bags_wait(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """While many lack clothes, no bag is sewn of the cloth they need, once the fort
    has its share of bags (they fill with seeds as fast as they are made)."""
    if not on(cfg, "homes_clothes"):
        return
    from planner_stores import cloth_lack
    n = cloth_lack(s, cfg, clothes_short(s, cfg))        # (0.110) not the soldiers their uniform keeps bare
    bags = _d(_d(s.get("supplies")).get("bag_use")).get("bags")
    citizens = _n(_d(s.get("dwarves")).get("total"))
    if not n or not _num(bags) or bags < citizens * float(cfg["homes_bags_enough"]):
        return
    gone = [p for p in proposals if p.rule == "bags" and p.action.get("type") == "work_order"]
    if gone:
        proposals[:] = [p for p in proposals if not any(p is g for g in gone)]
        notes.append(f"{n} citizens lack shoes, trousers or a shirt: the cloth goes to those, no more bags "
                     f"({bags} in the fort)")


def slab_rule(s: dict, memory, cfg: dict, citizens: int, proposals: list) -> None:
    """A blank slab for each walking ghost with none while the `slabs` rule's order is
    held for an earlier one that got stuck (B: a ghost 80 days without one ordered; the
    hold is of the order, not of the stone), and a few blanks kept in store."""
    if not on(cfg, "homes_slabs") or {"supplies", "orders", "dead"} & set(_d(s.get("_errors"))):
        return
    su = _d(s.get("supplies"))
    blank = su.get("slabs")
    if (not _num(blank) or queued(s, {"stone_slab"}) or not _has_shop(_d(s.get("buildings")), "Masons")
            or not player_rules(s).get("engrave_slabs", True)):
        return
    ghosts = _n(_d(s.get("dead")).get("ghosts"))
    want = su.get("ghosts_unslabbed") if _num(su.get("ghosts_unslabbed")) else ghosts
    if ghosts:
        stuck = _d(_d(getattr(memory, "stuck_cancelled", None)).get("stone_slab"))
        at, now = stuck.get("tick"), abs_tick(s)
        if (_num(at) and 0 <= now - at < stuck_hold_days(stuck, cfg) * TICKS_PER_DAY and blank < want
                and not stone_short(s, 1) and not any(p.action.get("kind") == "slab" for p in proposals)):
            proposals.append(Proposal("homes_ghost_slab", {"type": "work_order", "recipe": "stone_slab",
                                                           "amount": want - blank},
                                      f"{want} walking ghost(s) have no memorial slab and {blank} blank one(s) are in "
                                      f"store; the last order got stuck {(now - at) // TICKS_PER_DAY} day(s) ago, and "
                                      "there is stone now: made without waiting that out", 2, True))
        return
    keep = int(cfg["homes_slabs_ahead"])
    if (citizens >= int(cfg["homes_slabs_min_citizens"]) and blank < keep
            and not stone_short(s, max(20, int(cfg.get("stone_low", 10))))
            and not any(p.action.get("recipe") == "stone_slab" for p in proposals)):
        proposals.append(Proposal("homes_slabs", {"type": "work_order", "recipe": "stone_slab", "amount": keep - blank},
                                  f"{blank} blank memorial slab(s) in store: {keep} kept, so a ghost is laid in days", 6,
                                  True))


# --- stress -----------------------------------------------------------------------------

def danger_rows(s: dict, cfg: dict) -> list:
    """The soldiers near breaking, the worst first: miserable, or very unhappy with
    long-term stress homes_danger_longterm and up. Never a leader or a child."""
    out = []
    for x in _l(_d(s.get("needs")).get("stressed")):
        if not isinstance(x, dict) or not _num(x.get("id")) or x.get("squad") is not True \
                or x.get("leader") or x.get("child"):
            continue
        if x.get("stress") == "miserable" or (x.get("stress") == "very_unhappy"
                                              and _n(x.get("longterm")) >= int(cfg["homes_danger_longterm"])):
            out.append(x)
    return sorted(out, key=lambda x: (x["stress"] != "miserable", -_n(x.get("longterm")), x["id"]))


LEAVING = ("squad_release", "stress_release", "squad_trim")


def leaving(proposals: list) -> int:
    """Soldiers this cycle's proposals already take out of the squads."""
    ids = {p.action.get("unit_id") for p in proposals if p.action.get("type") in LEAVING[:2]}
    return len(ids) + sum(_n(p.action.get("count")) for p in proposals if p.action.get("type") == "squad_trim")


def release_room(s: dict, cfg: dict, proposals: list) -> bool:
    """One more soldier can go and three (guard_min_soldiers) still stand; unread: no."""
    have = _d(s.get("military")).get("soldiers")
    return _num(have) and have - leaving(proposals) - 1 >= max(3, int(cfg.get("guard_min_soldiers", 3)))


def danger_release(s: dict, memory, cfg: dict, proposals: list) -> None:
    """One soldier a day out of the squad before the tantrum, whatever they long for:
    B's Obok, very unhappy and "longing to fight", stayed a soldier while his long-term
    stress went from 2,127 to 19,413. Not while enemies can reach the fort or the alarm
    is up (or either is unread), never under three soldiers."""
    if not on(cfg, "homes_danger") or not player_rules(s)["fill_squads"]:
        return
    if {"needs", "others_on_map", "military", "dwarves"} & set(_d(s.get("_errors"))):
        return
    around = s.get("others_on_map")
    if (not isinstance(around, dict) or "error" in around or around.get("threats_that_can_reach_dwarves")
            or not _num(around.get("threats_that_can_reach_dwarves")) or s.get("civ_alert") is not False):
        return
    if not release_room(s, cfg, proposals):
        return
    going = {p.action.get("unit_id") for p in proposals
             if p.action.get("type") in ("squad_release", "squad_swap", "stress_release")}
    from planner_people_effect import soldiers
    from planner_minds_worn import soldiers as worn
    for x in danger_rows(s, cfg) + soldiers(s, memory, cfg, abs_tick(s)) + worn(s, memory, cfg, abs_tick(s)):       # (0.112) and who does not mend in a squad; (0.118) whom a fight broke
        if x["id"] in going:
            continue
        p = Proposal("stress_danger", {"type": "stress_release", "unit_id": x["id"]},
                     f"{x.get('name') or x['id']} is {str(x['stress']).replace('_', ' ')} (long-term stress "
                     f"{_n(x.get('longterm'))}) in a squad: out of it before it comes to a tantrum, and not drafted "
                     "again until content", 2)
        if x.get("stuck"):
            p.action["stuck"] = x["stuck"]
            p.reason = (f"{x.get('name') or x['id']} has been {str(x['stress']).replace('_', ' ')} in a squad for {x['stuck']} days and does "
                        "not mend there: home, and not drafted again until content")
        if x.get("worn"):
            p.action["worn"], p.priority = x["worn"], 3
            p.reason = f"{x.get('name') or x['id']}: {x['why']}: home, and not drafted again until content"
        if _refused_wait(memory, p, abs_tick(s)) is None:
            proposals.append(p)
            return


def chronic_more(s: dict, cfg: dict, cases: list, proposals: list) -> None:
    """The chronic tantrum cases after the worst one: off their posts, and what each
    misses (an action not asked for another this cycle)."""
    if not on(cfg, "homes_stress"):
        return
    from planner_core import game_day
    from planner_tantrums import chronic_need_actions
    left = int(cfg["homes_stress_cases"]) - 1      # of those something can be done for
    for r in cases[1:]:
        if left <= 0:
            return
        before = len(proposals)
        head = f"{r.get('name') or r['id']} threw {_n(r.get('year'))} tantrums this year"
        if _l(r.get("posts")) or _l(r.get("medical")):
            proposals.append(Proposal("chronic_posts", {"type": "tantrum_step_down", "unit_id": r["id"],
                                                        "medical": True},
                                      f"{head}: off every post and the hospital work", 1))
        acts = [a for a in chronic_need_actions(s, cfg, r)
                if not any(p.action.get("type") == a[1]["type"] and p.action.get("recipe") == a[1].get("recipe")
                           and p.action.get("unit_id") == a[1].get("unit_id") for p in proposals)]
        if acts:
            need, action, words, is_order = acts[game_day(s) % len(acts)]
            proposals.append(Proposal("chronic_care", action, f"{head} and misses {need}: {words}", 3, is_order))
        left -= len(proposals) > before


# --- the journal ------------------------------------------------------------------------

def journal_line(s: dict, memory, cfg: dict) -> list[dict]:
    """Every homes_journal_days: rooms, clothes, prayer and the two worst thoughts."""
    book, now = memory.ext.setdefault("homes", {}), abs_tick(s)
    at = book.get("said")
    if _num(at) and 0 <= now - at < int(cfg["homes_journal_days"]) * TICKS_PER_DAY:
        return []
    h, nd = _d(s.get("homes")), _d(s.get("needs"))
    if not h or not nd:
        return []
    book["said"] = now
    from planner_society import stress_causes, unhappy_share
    top = [{"thought": c.get("thought"), "citizens": c.get("citizens")} for c in stress_causes(s)[:2]]
    return [{"unhappy_pct": round(100 * unhappy_share(s), 1), "roomless": h.get("rooms_wanted"),
             "free_rooms": h.get("free_bedrooms"), "levels": [[p.get("id"), p.get("phase")] for p in _open(s)
                                                              if p.get("kind") == "bedrooms"],
             "blocked": bedrooms_block(s, cfg), "without": _d(nd.get("clothing")).get("without"),
             "pray_badly": _d(_d(nd.get("needs")).get("PrayOrMeditate")).get("badly"),
             "ghosts": _d(s.get("dead")).get("ghosts"), "danger": [x["id"] for x in danger_rows(s, cfg)],
             "top": top}]
