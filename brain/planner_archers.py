"""planner_archers (0.119): when a squad may take crossbows, and how the crossbow squad gets its men.

The night of 28 Dec. War-hold: The Thundering Warhounds, a crossbow squad, had 1 man of 10 for two years: the draft
filled it to the crossbows there were (planner_gear_arms.draft_pace), crossbows were made for the men it had; five more
squads were raised beside it. Then four birds made ten axemen a second crossbow squad, one crossbow and 15 bolts in the
fort: 44 days on 7 were still unarmed. Monastery: an ettin at the gates, the fort's one real squad was made a crossbow
squad (0 crossbows, 0 bolts; "one melee squad stays" counted a new squad of one unarmed dwarf), 9 men unarmed for days.

  * hold: why a squad may not change to crossbows now: an alarm, no real melee squad left beside it, a crossbow squad
    not yet full and armed, no crossbows and bolts lying ready for its men (stock makes them first, the squad keeps its
    axes meanwhile).
  * places: crossbows for the empty places too, while the fort wants more soldiers: the draft follows them.
  * fill_waits: no further squad while those are being made, WAIT_DAYS at most.
"""

from __future__ import annotations

from digest import _d
from planner_core import GEAR_METALS, TICKS_PER_DAY, _has_shop, abs_tick, is_ranged, queued, reachable_threats

__all__ = ["MELEE_MIN", "BOLTS_EACH", "WAIT_DAYS", "alarm", "keeps_melee", "full", "hold", "stock", "places", "fill_waits"]

MELEE_MIN = 3           # armed men that make a melee squad: one man is none
# bolts in store a man before a squad changes over; the rest are made afterwards. Ten men's are two lots: a fort with
# wood alone may make three a year whatever it fells (planner_bolts bolts_wood_free), so none waits for ever
BOLTS_EACH = 5
WAIT_DAYS = 28          # a new squad waits so long at most for the crossbow squad's next man
BOWS = {"wooden_crossbow", "metal_crossbow"}


def _n(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def _heads(squads: list) -> int:
    return sum(int(q.get("members") or 0) for q in squads)


def _open(q: dict) -> int:
    """The places the draft can fill (the leader's seat is not one)."""
    return max(0, min(9, int(q.get("size") or 0) - 1) - max(0, int(q.get("members") or 0) - (1 if q.get("leader") else 0)))


def alarm(s: dict, cfg: dict, traits: dict | None) -> str:
    """No squad changes its weapon now: why, or ""."""
    if s.get("civ_alert") is True:
        return "the alarm is up"
    return "an enemy can reach the dwarves" if reachable_threats(s, _d(traits), cfg) else ""


def keeps_melee(manned: list, q: dict) -> bool:
    """A real melee squad stays beside `q`."""
    def real(x):
        armed = _n(_d(x.get("power")).get("armed"))
        n = int(x.get("members") or 0)
        return not is_ranged(x) and min(n, n if armed is None else armed) >= MELEE_MIN
    return any(real(x) for x in manned if x.get("id") != q.get("id"))


def _bows(g: dict) -> int | None:
    """Every crossbow the fort has (an older bridge: those in hand and those lying free); None: not read."""
    if "error" in g:
        return None
    seen = [_n(g.get(k)) for k in ("crossbows_total", "ranged_armed", "spare_crossbows")]
    return None if seen[0] is None and seen[2] is None else max(seen[0] or 0, (seen[1] or 0) + (seen[2] or 0))


def full(g: dict, ranged: list, more: int = 0) -> bool:
    """Every crossbow squad has its men, and there is a crossbow for each. With no more soldiers wanted (`more`) three quarters are
    its men: nobody comes to fill it, and a fort at its number never had a second one after a killer bird."""
    total = _bows(g)
    return total is not None and total >= _heads(ranged) and not any(
        _open(q) and (more > 0 or 4 * int(q.get("members") or 0) < 3 * int(q.get("size") or 0)) for q in ranged)


def _lacks(g: dict, memory, ranged: list, q: dict) -> tuple[int, int] | None:
    """(crossbows, bolts) short before `q` can change over; None: the fort's weapons weren't read."""
    from planner_bolt_supply import idle_bolts
    total, bolts = _bows(g), _n(g.get("bolts"))
    if total is None or bolts is None:
        return None
    n, shooters = int(q.get("members") or 0), _heads(ranged)
    return max(0, n - max(0, total - shooters)), max(0, BOLTS_EACH * (n + shooters) - max(0, bolts - idle_bolts(memory)))


def hold(s: dict, g: dict, cfg: dict, memory, traits: dict | None, manned: list, ranged: list, q: dict,
         another: bool = False, more: int = 0) -> str:
    """Why `q` keeps its weapons for now ("": it may take crossbows). another: a crossbow squad beside those there are."""
    why = alarm(s, cfg, traits)
    if why:
        return why
    if not keeps_melee(manned, q):
        return "no other melee squad"
    if another and ranged and not full(g, ranged, more):
        return "the crossbow squad there is isn't full and armed"
    return "stock" if _lacks(g, memory, ranged, q) != (0, 0) else ""


def stock(s: dict, g: dict, cfg: dict, proposals: list, memory, ranged: list, q: dict) -> None:
    """The crossbows, then the bolts, for a squad that waits only for them."""
    from planner_military_squads import _crossbow_order
    lack = _lacks(g, memory, ranged, q)
    if lack is None or _heads(ranged) > (_bows(g) or 0):
        return                                       # (the archers there are come first)
    wood, shop = int(_d(s.get("stocks")).get("wood") or 0), _has_shop(s.get("buildings") or {}, "Bowyers")
    bows = lack[0] - queued(s, BOWS)
    name = q.get("name") or "a squad"
    if bows > 0:
        _crossbow_order(s, g, cfg, proposals, int(q.get("members") or 0), bows, shop, wood,
                        f"{name} is to shoot and keeps its weapons until {q.get('members')} crossbows lie ready")
    elif lack[1] and not ranged:                     # (with archers in the fort theirs are made anyway, five times as many)
        from planner_bolts import bolts_order
        n = int(q.get("members") or 0)
        bolts_order(s, g, cfg, proposals, memory, n, n * BOLTS_EACH, shop, wood)


def places(ranged: list, more: int) -> int:
    """Empty places of the crossbow squads the fort has men wanted for (`more`: soldiers short)."""
    return max(0, min(int(more or 0), sum(_open(q) for q in ranged)))


def fill_waits(s: dict, memory, cfg: dict, squads: list, more: int) -> str:
    """No new squad yet: the crossbow squad has empty places and crossbows for them can be made. "" otherwise, and once
    WAIT_DAYS went by without another man in it."""
    from planner_army_size import _bound
    out = _bound(s)
    ranged = [q for q in squads if is_ranged(q) and int(q.get("members") or 0) > 0 and not q.get("training")
              and q.get("id") not in out]
    n, ext = min(places(ranged, more), int(cfg.get("h4_crossbow_order_max", 5))), getattr(memory, "ext", None)
    if n <= 0 or not isinstance(ext, dict):
        return ""
    g = _d(_d(s.get("military")).get("gear"))
    bars = _d(g.get("bars"))
    if not (queued(s, BOWS) or _has_shop(s.get("buildings") or {}, "Bowyers") and int(_d(s.get("stocks")).get("wood") or 0) >= n
            or g.get("forges") and any((bars.get(m) or 0) >= n + cfg["bolt_bars_keep"] for m in GEAR_METALS)):
        return ""
    now, r, days = abs_tick(s), _d(ext.get("archers")), WAIT_DAYS * TICKS_PER_DAY
    since, last, heads = _n(r.get("since")), _n(r.get("last")), _heads(ranged)
    if since is None or last is None or r.get("heads") != heads or not 0 <= now - last <= days:
        since = now
    ext["archers"] = {"since": since, "last": now, "heads": heads}
    if now - since > days:
        return ""
    return (f"{ranged[0].get('name') or 'the crossbow squad'} has {sum(_open(q) for q in ranged)} empty place(s): crossbows for "
            "them before another squad is raised")
