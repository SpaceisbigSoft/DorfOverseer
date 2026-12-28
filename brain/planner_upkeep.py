"""(0.106 upkeep) The per-cycle action slots, and "done, nothing changed" remembered.

Six forts, 5 Dec: 71% of the cycles spent all 3 ordinary slots, 45-49% of them
on upkeep (kitchen bans, trinkets, crops, recreation, traffic ...), and about
2,400 sends answered ok with nothing changed (kitchen_cheap 1,193 of 1,322).
Three parts, all switched by upkeep_on:

1. No-change memory. An ok answer that itself says it changed nothing (NO_CHANGE:
   one reader per action type, each on fields the bridge really sends) holds
   the same request upkeep_noop_first_s real seconds, then doubled, up to the
   action's own cap (NOOP_CAP_S). It ends early when what the request depends on
   changes (_inputs), when a request on the same object did change something,
   or when the game's time went back (an older save). Only the listed types can
   ever be held; danger's rules are exempt whatever they send (exempt()). A field
   that is missing is no proof of "nothing changed": not held.
2. Lanes. Upkeep steps (is_upkeep) have upkeep_slots of their own and never use
   an ordinary slot somebody else wants: they are looked at last and may use
   only the slots left over.
3. Ageing. A step held by the limit moves one rank up in its own class
   (survival, defence, expansion, upkeep) per upkeep_age_s real seconds, never
   above AGE_FLOOR: urgent steps (0-2) keep their place, and a step whose own
   rank is as good goes first. One held upkeep_overdue_s gets the single extra
   slot of the cycle, so no steady stream of better ranks can starve it.
4. (0.107.3) Survival and defence before the fort's other work, and settings that cost
   nothing outside the slots: planner_slot_order.

5. (0.109) A calm fort has upkeep_calm_slots more for the steps held longest: planner_calm_slots.

At most max_actions_per_cycle + upkeep_slots + 1 capped actions go in a cycle
(and upkeep_free_max settings, and the calm slots).
State: memory.ext["upkeep"] = {"noop": {...}, "wait": {...}}, under 4 KB.
Times are planner_switch.wall_now (real seconds; a replay's "wall_time")."""

from __future__ import annotations

import hashlib
import json

import hold_classes as _hc
import planner_calm_slots as _cs
import planner_slot_order as _so
from digest import _d, _l
from planner_core_base import EMERGENCY, TICKS_PER_DAY, abs_tick, limit_exempt
from planner_switch import wall_now
from real_hold import hold_s
from util import paced_age

DEFAULTS = {
    "upkeep_on": True,
    "upkeep_slots": 1,             # upkeep steps a cycle beside max_actions_per_cycle
    "upkeep_noop_first_s": 120,    # the first hold after "nothing changed", real seconds (doubles)
    "upkeep_noop_max_s": 1800,     # the longest one (an action's own cap may be lower: NOOP_CAP_S)
    "upkeep_age_s": 60,            # real seconds held by the limit for one rank up
    "upkeep_overdue_s": 1200,      # held this long: the cycle's one extra slot
    "upkeep_dig_finish_days": 7,   # (0.107.1) a level begun with no tile dug this long: its last tiles first (0: off)
    "upkeep_dig_yield_days": 28,   # (0.107.3) those last tiles wait this long at most for an urgent level being dug (0: off)
    "upkeep_one_order": True,      # (0.107.3) two rules' orders for one part in one cycle are one order
    "upkeep_sale_yields": True,    # (0.107.3) crafts to sell give way to what is needed (0.107.4: taken off or made fewer)
    "upkeep_idle_spares_sale": True,   # (0.118f) ...but not to the blocks that idle hands cut for want of work
    "upkeep_water_rest_days": 28,  # (0.107.4: 84) a month, as water_traffic's own check; (0.107.1) the tiles over the water all restricted: that water left alone this long (0: off)
    "upkeep_unstuck_rest_hours": 24,   # (0.107.1) a gate the game says is not stuck: asked again after this at the soonest
    "upkeep_bowyer_min_soldiers": 4,   # (0.107.1) soldiers before a bowyer's shop is dug for them (a flier or fire breather met: at once)
    "upkeep_cook_stuck_days": 7,   # (0.107.1) meals waiting this long at the one kept cook's kitchen open it to all (0: off)
    "upkeep_cook_open_days": 56,   # ... and it stays open this long
    "upkeep_order_waits_on": True,     # (0.109) furniture and mugs ordered again and again for what never gets them: held (order_effect)
    "upkeep_weave_rest_on": True,      # (0.109) weaving for the mood reserve that adds no cloth to it rests (planner_moods._weave_ok)
    **_so.DEFAULTS,                # (0.107.3) who gets the slots first, and what needs none
    **_cs.DEFAULTS,                # (0.109) a calm fort's slots for the steps that waited longest
}
AGE_FLOOR = 3            # ageing never lifts a step above this rank (0-2: urgent)
WAIT_GAP_S = 300         # not held by the limit for this long: its wait is over (0.109: or since the last cycle, _gap)
NOOP_KEEP = 16
WAIT_KEEP = 32
FORGET_S = 4 * 3600      # a hold long over: its doubling is forgotten

# Settings and tidying: nothing waits for them. Steps for drink, a letting go (a ban
# lifted) or of an urgent rank are ordinary whatever their type (is_upkeep).
UPKEEP_ACTIONS = frozenset({
    "kitchen_cheap", "kitchen_drinks", "kitchen_fat", "kitchen_skill", "seed_reserve", "set_farm_crops",
    "recreation", "give_trinkets", "paint_traffic", "relieve_haulers", "add_haulers", "pile_barrows",
    "feeder_link", "narrow_detail", "trim_labor", "blueprint_sites", "accept_cups", "keep_mousers",
    "pair_chairs", "sync_offices", "food_barrels", "herd_targets", "bench_caps", "social_places",
    "idle_crafting", "survey_water"})      # (0.107.1) the survey's slices: 387 of 3,097 actions in a night


def cfg_of(cfg, key):
    v = _d(cfg).get(key)
    return DEFAULTS[key] if v is None else v


def on(cfg) -> bool:
    return bool(cfg_of(cfg, "upkeep_on"))


def switched_on(memory, cfg=None) -> bool:
    """upkeep_on for a caller that may have no cfg: as select() last saw it."""
    if isinstance(cfg, dict) and cfg.get("upkeep_on") is not None:
        return on(cfg)
    return not _d(_d(getattr(memory, "ext", None)).get("upkeep")).get("off")


def book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        ext = {}
        memory.ext = ext
    b = ext.get("upkeep")
    if not isinstance(b, dict):
        b = ext["upkeep"] = {}
    for k in ("noop", "wait"):
        if not isinstance(b.get(k), dict):
            b[k] = {}
    return b


def _act(p) -> dict:
    return _d(getattr(p, "action", None))


# --- 1. nothing changed ------------------------------------------------------------------

def _none(r: dict, *keys) -> bool:
    """Every field was sent and is 0 or an empty list (Lua writes an empty table as {} or [])."""
    return all(k in r and not isinstance(r[k], bool) and r[k] in (0, [], {}) for k in keys)


def _ban(a, r):
    # a ban let go for want of better food ("short") sends `lifted`, not `banned`
    return _none(r, "lifted") if r.get("short") is True else _none(r, "banned")


# action type -> did this ok answer say that nothing changed?
NO_CHANGE = {
    "kitchen_cheap": _ban,
    "kitchen_drinks": _ban,
    "kitchen_fat": _ban,
    "seed_reserve": lambda a, r: _none(r, "banned", "lifted"),
    "set_farm_crops": lambda a, r: _none(r, "changed"),
    "recreation": lambda a, r: r.get("unchanged") is True or _none(r, "added", "released"),
    "give_trinkets": lambda a, r: _none(r, "given"),
    "paint_traffic": lambda a, r: a.get("audit") is True and _none(r, "repainted"),
    "prioritize_dig": lambda a, r: r.get("already") is True and _none(r, "tiles", "renewed") and not r.get("kept"),
    "free_dig_jobs": lambda a, r: _none(r, "freed", "renewed"),
    "assign_labor": lambda a, r: _none(r, "assigned", "repaired"),
    # (`placed` is only sent when a room was placed: ai-homes.lua)
    "house_dwarves": lambda a, r: _none(r, "housed", "freed", "merged", "upgraded") and not r.get("placed"),
    # the switch still stands the other way: asking again at once does no more
    "tool": lambda a, r: isinstance(r.get("enabled"), bool) and r["enabled"] is not a.get("enabled"),
}
# the longest hold, real seconds, where something may turn up that no input shows
NOOP_CAP_S = {"recreation": 3600, "prioritize_dig": 600, "free_dig_jobs": 600, "assign_labor": 300,
              "set_farm_crops": 120, "house_dwarves": 600, "give_trinkets": 600, "tool": 600}
# (0.107.1) the first hold where the next look has the same answer: nobody unhappy enough, and the lonely
# have no close friend in the fort (23 Dec: 5 ticks in 36 days moved nobody)
NOOP_FIRST_S = {"recreation": 900}
# (review) the bridge lets its cheap-food ban go when the worthier food falls under `keep`: a store
# that is not at least this many times `keep` (or not told) is looked at again after the first hold
KEPT_MARGIN = 3
# dwarves inside the recreation burrow are let out by the same call: never held longer
RECREATION_MEMBER_DAYS = 5
# what names the object of a request; a change to it makes every hold on it void
_OBJECT = ("project_id", "job", "name")
# parameters that are part of the request (amounts such as keep, max, count are not)
_PARAMS = ("ban", "lift", "drink", "thread", "variety", "audit", "unhappy", "shields", "priority", "house",
           "place", "upgrade", "enabled")


def exempt(p) -> bool:
    """Never held for "nothing changed": danger's own rules, whatever they send,
    and every step that only lets go."""
    import planner_refusal_streak as rs
    from planner_core_refusals import is_release
    a = _act(p)
    rule = str(getattr(p, "rule", "") or "")
    return (rule in EMERGENCY or rs.critical(p) or rule in rs.TRANSIENT_RULES
            or (a.get("type") == "assign_labor" and rule != "labor")      # the care rules' own hands
            or a.get("type") in rs.TRANSIENT_ACTIONS
            or _hc.rule_class(rule) == _hc.DEFENCE or is_release(a) or a.get("ban") is False
            or a.get("urgent") is True or a.get("drink") is True)


def _object(a: dict) -> str:
    return ":".join([str(a.get("type"))] + [str(a[k]) for k in _OBJECT if a.get(k) is not None])


def request_key(a: dict) -> str:
    """The object, then a digest of what is asked of it. Amounts aside; the places
    asked for friends and soldiers count as asked or not."""
    ask = {k: a[k] for k in _PARAMS if a.get(k) is not None}
    if isinstance(ask.get("ban"), list):
        ask["ban"] = sorted(map(str, ask["ban"]))
    if isinstance(ask.get("lift"), list):
        ask["lift"] = sorted(map(str, ask["lift"]))
    if a.get("type") == "recreation":
        ask.update({k: True for k in ("friends", "soldiers", "friends_most") if a.get(k) or k == "friends_most" and k in a})
    raw = json.dumps(ask, sort_keys=True, default=str)
    return f"{_object(a)}|{hashlib.sha1(raw.encode()).hexdigest()[:6]}"


def _inputs(a: dict, s) -> dict:
    """What the answer rests on, as far as the report shows it. An unknown one is left out."""
    s = _d(s)
    t = a.get("type")
    out = {"v": s.get("bridge_version")}
    b = _d(s.get("buildings"))
    if t in ("kitchen_cheap", "kitchen_drinks", "kitchen_fat"):
        out["kitchens"] = _d(b.get("workshops")).get("Kitchen")
    elif t in ("recreation", "assign_labor", "house_dwarves"):
        out["adults"] = _d(s.get("dwarves")).get("adults")
        if t == "recreation":            # (0.107.1) more or fewer of those it takes
            st = _d(_d(s.get("dwarves")).get("stress"))
            out["low"] = sum(int(st.get(k) or 0) for k in ("miserable", "very_unhappy"))
    elif t == "set_farm_crops":
        out["season"] = _d(s.get("date")).get("season")
        out["plots"] = _d(s.get("farms")).get("plots")
    elif t in ("prioritize_dig", "free_dig_jobs"):
        for p in _l(_d(s.get("projects")).get("open")):
            if isinstance(p, dict) and p.get("id") == a.get("project_id"):
                out["dug"] = _d(p.get("dig")).get("dug")
    return {k: v for k, v in out.items() if isinstance(v, (int, str)) and not isinstance(v, bool)}


def _same_inputs(old, new) -> bool:
    """An input that came or went unknown counts as changed: asked again."""
    return _d(old) == _d(new)


def _thin(a: dict, r: dict) -> bool:
    if a.get("type") != "kitchen_cheap" or r.get("short") is True:
        return False
    kept, keep = r.get("kept"), a.get("keep")
    return not (isinstance(kept, int) and isinstance(keep, int) and kept >= KEPT_MARGIN * keep)


def note_answer(memory, p, r, now: int, state=None, cfg=None) -> str | None:
    """An answer read: "none" (nothing changed, held), "changed", or None (not one of ours)."""
    a, r = _act(p), _d(r)
    said = NO_CHANGE.get(a.get("type"))
    if memory is None or not switched_on(memory, cfg) or said is None or r.get("ok") is not True or a.get("dry_run") or r.get("dry_run"):
        return None
    holds = book(memory)["noop"]
    if exempt(p) or not said(a, r):
        obj = _object(a) + "|"
        for k in [k for k in holds if k.startswith(obj)]:
            del holds[k]
        return "changed"
    wall = wall_now(state)
    key, inputs = request_key(a), _inputs(a, state)
    old = _d(holds.get(key))
    again = (old and _same_inputs(old.get("f"), inputs) and int(old.get("at") or 0) <= now
             and 0 <= paced_age(float(old.get("w") or 0), wall) < FORGET_S)
    n = min(int(old.get("n") or 0) + 1, 20) if again else 1
    most = min(float(cfg_of(cfg, "upkeep_noop_max_s")), NOOP_CAP_S.get(a["type"], float("inf")))
    if _thin(a, r):
        most = min(most, float(cfg_of(cfg, "upkeep_noop_first_s")))
    first = max(float(cfg_of(cfg, "upkeep_noop_first_s")), NOOP_FIRST_S.get(a["type"], 0))
    rec = {"n": n, "at": now, "w": int(wall), "s": int(hold_s(min(most, first * 2 ** (n - 1)), state).paced)}
    if inputs:
        rec["f"] = inputs
    if a["type"] == "recreation" and r.get("members") != 0:     # someone inside, or unknown
        rec["d"] = RECREATION_MEMBER_DAYS
    holds[key] = rec
    for k in sorted(holds, key=lambda k: holds[k].get("w", 0))[:-NOOP_KEEP]:
        del holds[k]
    return "none"


def noop_held(memory, p, state, cfg=None) -> str | None:
    """Why p is not sent again yet, or None. (No countdown in the words: the held
    lines are printed when they change.)"""
    a = _act(p)
    if memory is None or not on(cfg) or a.get("type") not in NO_CHANGE or exempt(p):
        return None
    holds, key = book(memory)["noop"], request_key(a)
    rec = holds.get(key)
    if not isinstance(rec, dict):
        return None
    if not _same_inputs(rec.get("f"), _inputs(a, state)):
        del holds[key]                  # over for good, also when the input changes back
        return None
    now, gone = abs_tick(state), paced_age(float(rec.get("w") or 0), wall_now(state))
    if (now < int(rec.get("at") or 0) or not 0 <= gone < float(rec.get("s") or 0)
            or (rec.get("d") and now - int(rec.get("at") or 0) >= rec["d"] * TICKS_PER_DAY)):
        return None
    return (f"{p.rule}: {str(a['type']).replace('_', ' ')} changed nothing last time (x{rec.get('n')}); "
            "asked again when its inputs change or after a while")


SURVEY_AGAIN = 8         # (0.107.1) the rank of a survey's slice when an older whole survey stands


# --- 2 and 3. lanes and ageing -----------------------------------------------------------

def is_upkeep(p) -> bool:
    a = _act(p)
    if a.get("type") == "survey_water" and p.priority < SURVEY_AGAIN:       # a fort's first: its wells wait for it
        return False
    return (a.get("type") in UPKEEP_ACTIONS and p.priority >= AGE_FLOOR and not limit_exempt(p.rule)
            and not exempt(p))


def lane(p) -> str:
    return "upkeep" if is_upkeep(p) else _hc.step_class(p)


def waited(memory, key: str, wall: float) -> float:
    """Seconds this step has been held by the limit (0: it is not waiting); by the
    game's pace at a raised speed cap (util.paced_age)."""
    v = _waiting(memory, key, wall)
    return max(0.0, paced_age(v[0], wall)) if v else 0.0


def _waiting(memory, key: str, wall: float):
    """The wait's record [since, last held, cycles], or None when it is over."""
    v = book(memory)["wait"].get(key)
    return v if isinstance(v, list) and len(v) in (2, 3) and 0 <= paced_age(v[1], wall) <= _gap(memory) else None


def _gap(memory) -> float:
    return max(WAIT_GAP_S, float(book(memory).get("gap") or 0))


def _note_gap(b: dict, now: int, wall: float) -> None:
    """(0.109) The seconds since the last cycle, when they are more than WAIT_GAP_S because the game runs
    slowly. Under 4 ticks a second (8 with the slow game's cycles two days apart) every wait was
    "over" by the next cycle: none aged, and what the first slots left out waited for ever."""
    at, tick = b.get("at"), b.get("tick")
    b["at"] = int(wall)
    if not isinstance(at, int) or not isinstance(tick, int):
        return
    gone = paced_age(at, wall)
    if WAIT_GAP_S < gone + 1 and 0 < gone <= now - tick:      # (under a tick a second the game stood: a wait is over)
        b["gap"] = int(gone) + 2
    else:
        b.pop("gap", None)


def waited_cycles(memory, key: str, wall: float) -> int:
    """The cycles in a row the limit held it (none known of a save from before: one)."""
    v = _waiting(memory, key, wall)
    return 0 if v is None else int(v[2]) if len(v) == 3 else 1


def no_slot(p) -> bool:
    """Outside the limit: its rule is, or (0.107.3) the step only lets people go (a
    burrow or keep-in lifted): the near-gates burrow stayed on the civilians five
    cycles and more because its off, rank 4, never got one of the three slots."""
    from planner_core_refusals import is_release
    if getattr(p, "rule", None) == "sale_yields":      # (0.107.4) the first half of a needed order, one a cycle at most
        return True
    return limit_exempt(p.rule) or (is_release(_act(p)) and _hc.step_class(p) != _hc.EXPANSION)


class Slots:
    """One cycle's action slots (planner_select.select)."""

    def __init__(self, memory, state, cfg, key_of):
        self.memory, self.cfg, self.key_of, self.state = memory, cfg, key_of, state
        self.on = on(cfg)
        self.first = self.on and _so.on(cfg)       # (0.107.3) survival and defence first
        self.free = self.vital = 0
        self.calm = None         # (0.109) the calm fort's slots
        self.turn = None         # the other work whose turn the extra slot is
        self.wall = wall_now(state)
        self.age_s = hold_s(cfg_of(cfg, "upkeep_age_s"), state, days=2, cycles=0).paced      # (as waited() counts)
        self.overdue_s = hold_s(cfg_of(cfg, "upkeep_overdue_s"), state).paced
        self.ordinary = self.upkeep = 0
        self.extra = False
        if not self.on:
            if memory is not None:
                book(memory)["off"] = True         # for the callers that have no cfg (switched_on)
            return
        b = book(memory)
        b.pop("off", None)
        now = abs_tick(state) if _d(state).get("date") else None
        if now is not None:
            if now < int(b.get("tick") or 0):      # an older save: nothing has waited in it
                b["wait"].clear()
            if cfg_of(cfg, "upkeep_calm_on"):
                _note_gap(b, now, self.wall)
            else:
                b.pop("gap", None)
            b["tick"] = now
        self.calm = _cs.Calm(state, memory, cfg)

    def _upkeep_room(self, limit: int) -> int:
        limit = min(limit, int(self.cfg["max_actions_per_cycle"]))      # a crisis' extra slots are recovery's
        return max(0, int(cfg_of(self.cfg, "upkeep_slots"))) + max(0, limit - self.ordinary) if limit > 0 else 0

    def _wait(self, p) -> float:
        return 0.0 if no_slot(p) else waited(self.memory, str(self.key_of(p)), self.wall)

    def _cycles(self, p) -> int:
        return 0 if no_slot(p) else waited_cycles(self.memory, str(self.key_of(p)), self.wall)

    def _is_free(self, p, limit: int) -> bool:
        return self.first and limit > 0 and _so.free(p) and self.free < int(_so.cfg_of(self.cfg, "upkeep_free_max"))

    def order(self, proposals: list, prio) -> list:
        """The proposals in the order they are looked at. Without waits: by priority, as
        ever, the upkeep last."""
        base = sorted(proposals, key=prio)
        if not self.on:
            return base
        step = max(1.0, self.age_s)
        lanes: dict = {}
        # (0.107.3) survival and defence are one class here: a step that waited passes a noisy rule of either
        def lane_(p):
            return "vital" if self.first and not is_upkeep(p) and _so.vital(p) else lane(p)
        for p in base:
            lanes.setdefault(lane_(p), []).append(p)
        long = int(_so.cfg_of(self.cfg, "upkeep_first_wait"))

        def rank(p):
            own, w = prio(p), self._wait(p)
            up = own if own <= AGE_FLOOR or not w else max(AGE_FLOOR, own - int(w // step))
            if self.first and w and up == AGE_FLOOR and self._cycles(p) >= long and _so.vital(p):
                return (up, -1, -w)
            return (up, up != own, -w)       # at one rank: its own first, then the longest wait
        queues = {k: iter(sorted(v, key=rank)) for k, v in lanes.items()}
        # each place of a class stays that class's: ageing moves nobody past another class
        out = [next(queues[k]) for k in (lane_(p) for p in base) if k != "upkeep"]
        if self.first:
            out = _so.first(out)
            self.turn = self._longest([p for p in out if not _so.vital(p) and not self._season(p)])
        self.calm.choose(self._held_last(proposals))
        return out + sorted(lanes.get("upkeep", []), key=lambda p: (-self._wait(p), prio(p)))

    def full(self, p, limit: int, waits: bool = True) -> bool:
        """No slot for p this cycle. Its wait is booked, unless something else holds it too (waits False)."""
        if limit_exempt(p.rule) or (self.on and no_slot(p)) or self._is_free(p, limit):
            return False
        used = self.ordinary + (self.upkeep if not self.on else 0)
        if self.on and is_upkeep(p):
            full = self.upkeep >= self._upkeep_room(limit)
        else:
            full = used >= limit
        if not full or not self.on:
            return full
        if limit > 0 and not self.extra and (self._wait(p) >= self.overdue_s or self._low_turn(p)):
            return False
        key = str(self.key_of(p))
        if limit > 0 and (self._season(p) or self.calm.lets(key, p)):
            return False
        if not waits:
            return True
        waits = book(self.memory)["wait"]
        first = min((_waiting(self.memory, key, self.wall) or [self.wall])[0], self.wall)
        waits[key] = [int(first), int(self.wall), waited_cycles(self.memory, key, self.wall) + 1]
        return True

    def _held_last(self, steps: list) -> list:
        """(0.109) [(key, cycles, seconds, step)] of the steps the limit held in the last cycle that held
        any (one that something else holds since then is passed over). Read before this cycle books its own."""
        waits = book(self.memory)["wait"]
        rows = [(k, n, self._wait(p), p) for p in steps for k in [str(self.key_of(p))] if (n := self._cycles(p))]
        last = max((waits[k][1] for k, *_ in rows), default=None)
        return [r for r in rows if waits[r[0]][1] == last]

    def _longest(self, work: list):
        """(0.107.3) The step the limit held longest, upkeep_low_wait cycles or more, up to the last
        cycle that held any of them (one that something else holds since then is passed over)."""
        waits = book(self.memory)["wait"]
        long = {str(self.key_of(p)): (n, self._wait(p)) for p in work
                if (n := self._cycles(p)) >= max(1, int(_so.cfg_of(self.cfg, "upkeep_low_wait")))}
        last = max((waits[k][1] for k in long), default=None)
        return max((k for k in long if waits[k][1] == last), key=long.get, default=None)

    def _over(self, p, limit: int) -> bool:
        return self.upkeep >= self._upkeep_room(limit) if is_upkeep(p) else self.ordinary >= limit

    def _low_turn(self, p) -> bool:
        """The extra slot is p's: its turn, and survival or defence has some of the others."""
        return bool(self.first and self.vital and self.turn is not None and str(self.key_of(p)) == self.turn)

    def _season(self, p) -> bool:
        """(0.109 s1) The season's hall, held a few cycles: a slot beside the others, once a season."""
        try:
            import planner_season_place as sp
            return (self._cycles(p) >= max(1, int(self.cfg.get("seasons_place_wait") or 1))
                    and sp.is_mine(p, self.state, self.cfg, self.memory))
        except Exception:  # noqa: BLE001  (it waits as before)
            return False

    def take(self, p, limit: int) -> None:
        self._charge(p, limit)
        if self.calm:            # after its slot: a new level is no reason against itself
            self.calm.saw(p, str(self.key_of(p)))

    def _charge(self, p, limit: int) -> None:
        if limit_exempt(p.rule) or (self.on and no_slot(p)):
            return
        key = str(self.key_of(p))
        if self._is_free(p, limit):
            self.free += 1
        elif self.on and self._over(p, limit) and self.calm.lets(key, p):
            self.calm.took(key)
        elif self.on and is_upkeep(p):
            if self.upkeep >= self._upkeep_room(limit):
                self.extra = True
            self.upkeep += 1
        elif self.on and self.ordinary >= limit:
            self.extra = self.extra or not self._season(p)
        else:
            self.ordinary += 1
            self.vital += self.first and _so.vital(p)
        if self.on:
            book(self.memory)["wait"].pop(key, None)

    def close(self) -> None:
        """The waits that ended are dropped; the newest go first when there are too many."""
        if not self.on:
            return
        _cs.note(book(self.memory), self.calm)
        waits = book(self.memory)["wait"]
        for k in [k for k in waits if not waited(self.memory, k, self.wall) and _l(waits[k])[1:2] != [int(self.wall)]]:
            del waits[k]
        for k in sorted(waits, key=lambda k: waits[k][0])[WAIT_KEEP:]:
            del waits[k]
