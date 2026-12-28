"""(0.109 buildtime) Where a level's time goes, and three waits taken out.

Six forts, 5 Dec 2026, 324 levels finished: digging took half the days of the small
levels, furnishing two thirds of the barracks (42 days dug, 115 furnished), suites
(59, 138), bedrooms (51, 96) and taverns (14, 101). Behind that:

  dig_waits    a level with nothing dug for 56 days was given up as "no dwarf gets to
               it": 22 of the 29 cancelled levels. In all 15 the season reports caught, its
               first tile was in reach and the miners were at another level; the same
               kind was started again a day or two later in 15 cases, and waited anew.
               (0.107's own check knows this; the older 56-day rule did not.) Now it
               keeps its place in the queue while that is so.
  short        one open order of a kind held back the rest: of 320 kinds of piece that
               levels waited for, 86 had an order for only a part (35 beds behind an
               order of 6). The missing pieces are ordered beside it, at the bench
               with less to do.
  early        only bedrooms had their beds and doors made while they were dug. The
               other levels too now, while the benches have little else to do.

The mason's bench itself (one until the fifth year) is 0.106's: planner_capacity."""

from __future__ import annotations

from digest import _d, _l
from planner_building_stores import FURNITURE_RECIPES, METAL_FURNITURE, WOODEN_FURNITURE
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick, queued, recipe_shop, stone_short
from planner_core_base import stamp_tick
from planner_capacity import standing
from order_check import order_needs
from planner_orders import order_shop
from planner_comfort import projects_read
from planner_moods import reach_wood
from planner_slots import BRIDGE_URGENT_EXTRA, miners_elsewhere

__all__ = ["CONFIG", "dig_waits", "pieces", "copies_kept", "record_early"]

CONFIG = {
    "buildtime_on": True,
    "buildtime_dig_waits": True,       # a level in reach that waits for busy miners isn't given up as unreached...
    "buildtime_dig_wait_days": 168,    # ...for this long
    "buildtime_short": True,           # the pieces an open order doesn't cover are ordered beside it
    "buildtime_short_min": 3,          # ...from this many
    "buildtime_early": True,           # pieces of levels still being dug, where the bench has little to do
    "buildtime_early_dug": 0.25,       # ...once this share of the level is dug
    "buildtime_early_load": 6,         # ...and while fewer pieces than this wait on each bench of the kind
    "buildtime_cooldown_ticks": TICKS_PER_DAY,
}
RULE = "buildtime"
# free pieces the report counts; the others are ordered early once a level (memory)
IN_STORE = {"Bed": "beds", "Door": "doors", "Cabinet": "cabinets", "Table": "tables", "Chair": "chairs"}
EARLY_KINDS = tuple(IN_STORE) + ("Box", "Armorstand", "Weaponrack", "Coffin", "Bookcase")     # no statues: decor
# (0.119) a dining hall's pieces are ordered as soon as its first tile is dug, however full the bench: with 49 to 90 dwarves
# it was never "nearly free" and the Monastery's halls stood 55 to 105 days without tables and chairs (28 Dec)
AT_ONCE, AT_ONCE_KINDS = "dining", ("Table", "Chair", "Door")
HURRIED = {"dining": ("Table", "Chair", "Door"), "bedrooms": ("Bed", "Door")}      # `hall_recipes`
NOT_EARLY = {"landmark", "well", "farms", "way_in", "were_cells", "memorial"}


def on(cfg: dict, key: str) -> bool:
    return bool(_d(cfg).get("buildtime_on", True) and _d(cfg).get(key, CONFIG[key]))


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def family(kind: str) -> set:
    r = FURNITURE_RECIPES[kind]
    if kind == "Bed":
        return {"wooden_bed", "metal_bed"}
    return {x for x in (r, WOODEN_FURNITURE.get(r), METAL_FURNITURE.get(r), r.replace("stone_", "glass_")) if x}


# --- a level whose digging waits its turn ----------------------------------------------

def waits_its_turn(s: dict, p: dict, cfg: dict) -> bool:
    """Nothing dug, but its digging begins where a dwarf walks (the bridge's `reach`)
    and the miners are at another level. Anything unread: no (given up as before)."""
    dig, reach = _d(p.get("dig")), _d(_d(p.get("dig")).get("reach"))
    if p.get("phase") != "dig" or _n(dig.get("dug")) or p.get("kind") in ("landmark", "well", "way_in"):
        return False
    since, miners = stamp_tick(p.get("started")), _d(s.get("labor")).get("miners")
    if since is None or not isinstance(miners, int) or miners < 1:
        return False
    age = (abs_tick(s) - since) // TICKS_PER_DAY
    return (0 <= age < int(cfg.get("buildtime_dig_wait_days", CONFIG["buildtime_dig_wait_days"]))
            and _n(reach.get("reachable")) > 0 and miners_elsewhere(s, p, miners))


def dig_waits(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    if not on(cfg, "buildtime_dig_waits") or not projects_read(s):
        return
    import dig_owner
    by_id = {p.get("id"): p for p in _open(s)}
    cap = _d(s.get("projects")).get("max_open")
    crowded = (isinstance(cap, int) and len(by_id) >= cap + BRIDGE_URGENT_EXTRA
               and any(_d(q.action).get("type") == "start_project" and _d(q.action).get("urgent") for q in proposals))
    for q in list(proposals):
        a = _d(q.action)
        p = by_id.get(a.get("project_id"))
        if q.rule == "slots" and dig_owner.owns(p, cfg):
            continue                    # (0.110 1.9) given up by its named cause: judged already
        if a.get("type") == "cancel_project" and a.get("unreached") and p and waits_its_turn(s, p, cfg):
            if crowded:                 # an urgent level finds no place at all: one gives way to it, as before
                crowded = False
                continue
            proposals.remove(q)
            notes.append(f"the {p.get('kind')} level (project {p.get('id')}): nothing dug yet, but its first tiles are "
                         "in reach and the miners are at another level: it keeps its place, not given up")


# --- the pieces --------------------------------------------------------------------------

def waiting_pieces(s: dict) -> dict:
    out: dict = {}
    for p in _open(s):
        for k, n in _d(_d(p.get("furnish")).get("waiting")).items():
            if k in FURNITURE_RECIPES and _n(n) > 0:
                out[k] = out.get(k, 0) + _n(n)
    return out


def _early(s: dict, cfg: dict, book: dict) -> tuple[dict, dict]:
    """({kind: pieces} of the levels far enough dug, {kind: {level: pieces not yet made ahead for it}}).
    What lies in store is counted for some kinds; of the others the pieces made ahead are taken off."""
    need, ids = {}, {}
    if not on(cfg, "buildtime_early"):
        return need, ids
    share = float(cfg.get("buildtime_early_dug", CONFIG["buildtime_early_dug"]))
    for p in _open(s):
        dig = _d(p.get("dig"))
        total, dug = _n(dig.get("total")), _n(dig.get("dug"))
        if p.get("phase") != "dig" or p.get("kind") in NOT_EARLY or total <= 0 or dug <= 0:
            continue
        soon = dug < share * total                      # (0.119) hardly begun: a dining hall's tables, chairs and doors alone
        if soon and p.get("kind") != AT_ONCE:
            continue
        done = _d(book.get(str(p.get("id"))))
        for k in AT_ONCE_KINDS if soon else EARLY_KINDS:
            n = _n(_d(p.get("furniture")).get(k))
            left = n - _n(done.get(k))
            if left > 0 and not (p.get("kind") == "bedrooms" and k in ("Bed", "Door")):  # (homes orders those)
                need[k] = need.get(k, 0) + (n if k in IN_STORE else left)
                ids.setdefault(k, {})[str(p.get("id"))] = left
    return need, ids


def hall_recipes(s: dict) -> set:
    """(0.119) What a dining or bedroom level, dug and waiting, still lacks of the pieces that make it of use (orders_first)."""
    out: set = set()
    for p in _open(s):
        for k, n in _d(_d(p.get("furnish")).get("waiting")).items():
            if k in HURRIED.get(p.get("kind"), ()) and _n(n) > 0:
                out |= family(k)
    return out


def _work(s: dict, cfg: dict, proposals: list) -> tuple[dict, int]:
    """({shop: jobs still to do on each bench of the two kinds}, the logs all of it will take):
    the open orders (their amount_left holds the jobs handed out, 0.118) and this
    cycle's proposals as urgent as ours."""
    b, jobs, logs = _d(s.get("buildings")), {"Masons": 0, "Carpenters": 0}, 0
    rows = [(o, max(_n(o.get("amount_left")), _n(_d(o.get("jobs")).get("n")))) for o in _l(s.get("orders"))
            if isinstance(o, dict)]
    rows += [(p.action, _n(p.action.get("amount"))) for p in proposals
             if _d(p.action).get("type") == "work_order" and p.priority <= 3]
    for o, n in rows:
        shop, takes = order_shop(o.get("recipe")), order_needs(o.get("recipe"), o, cfg)["input"]
        if shop in jobs:
            jobs[shop] += n
        if takes and takes[0] == "wood":
            logs += n * takes[1]
    return {k: n / max(1, standing(b, k)) for k, n in jobs.items()}, logs


def _in_store(s: dict, kind: str) -> int | None:
    """Free pieces of a kind, or None: not counted, or not read."""
    v = _d(s.get("supplies")).get(IN_STORE.get(kind))
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def pieces(s: dict, memory, cfg: dict, proposals: list) -> None:
    """The pieces no open order covers: those levels wait for beside the order that is
    open (`short`), those of a level being dug when the bench is nearly free (`early`)."""
    if not projects_read(s) or "orders" in _d(s.get("_errors")) or not isinstance(s.get("orders"), list):
        return
    b, waits = _d(s.get("buildings")), waiting_pieces(s)
    book = _d(_d(_d(getattr(memory, "ext", None)).get("buildtime")).get("early"))
    for i in set(book) - {str(p.get("id")) for p in _open(s)}:
        del book[i]                                     # (a level closed; an open one is never forgotten)
    ahead, ids = _early(s, cfg, book)
    dining = {str(p.get("id")) for p in _open(s) if p.get("kind") == AT_ONCE}
    asked = {_d(p.action).get("recipe") for p in proposals if _d(p.action).get("type") == "work_order"}
    (load, claimed), busy = _work(s, cfg, proposals), float(cfg.get("buildtime_early_load", CONFIG["buildtime_early_load"]))
    citizens = _n(_d(s.get("dwarves")).get("total"))
    logs = reach_wood(s) - 5 - claimed                  # (never the last logs: a mood's, the well's bucket)
    spare = _n(_d(s.get("stocks")).get("wood")) - citizens * int(cfg["wood_per_dwarf"]) - claimed     # for what stone does too
    for kind in sorted(set(waits) | set(ahead)):
        same = family(kind)
        if same & asked:
            continue                                    # another rule orders it this cycle
        have = queued(s, same)
        store = _in_store(s, kind)
        n = waits.get(kind, 0) - have - (store or 0)
        short = on(cfg, "buildtime_short") and have > 0 and n >= int(cfg.get("buildtime_short_min", CONFIG["buildtime_short_min"]))
        if not short:
            if waits.get(kind) and not have or kind not in ahead:
                continue                                # the furniture rule's own order
            if kind in IN_STORE and store is None:
                continue                                # how many lie in store is not known
            owed = max(0, n)                            # what a finished level still lacks comes first
            n = min(n + ahead[kind], owed + sum(ids[kind].values()))
            if n <= 0:
                continue
        n = min(n, int(cfg["max_order"]))
        stone = FURNITURE_RECIPES[kind] if kind != "Bed" else None
        wooden = WOODEN_FURNITURE.get(stone) if stone else "wooden_bed"
        ways = []                                       # (jobs on the bench now, recipe, pieces)
        if stone and _has_shop(b, "Masons") and not stone_short(s, max(n, int(cfg["stone_low"]))):
            ways.append((load["Masons"], stone, n))
        wood = min(n, logs, spare) if stone else min(n, logs)       # (a bed is made of nothing else)
        if wooden and _has_shop(b, "Carpenters") and wood >= min(n, 3):
            ways.append((load["Carpenters"], wooden, wood))
        at_once = not short and kind in AT_ONCE_KINDS and bool(dining & set(ids[kind]))
        if not short and not at_once:
            ways = [w for w in ways if w[0] < busy]     # never beside pieces a finished level waits for
        if not ways:
            continue
        on_bench, recipe, n = min(ways)
        shop = recipe_shop(recipe) or ("Carpenters" if recipe.startswith("wooden") else "Masons")
        load[shop] = on_bench + n / max(1, standing(b, shop))
        if recipe == wooden:
            logs, spare = logs - n, spare - n
        action = {"type": "work_order", "recipe": recipe, "amount": n}
        word = recipe.replace("_", " ")
        if short:
            why = (f"levels wait for {waits[kind]} {kind.lower()}(s) and only {have} are on order: "
                   f"{n} more ({word}) beside them")
        else:
            over, made = n - owed, {}
            for i, left in ids[kind].items():
                if over > 0:
                    made[i] = min(left, over)
                    over -= made[i]
            action["early"] = {"kind": kind, "made": made}
            why = f"level(s) {', '.join(ids[kind])} are being dug{'' if at_once else ' and the bench is nearly free'}: {n} {word} made now"
        proposals.append(Proposal(RULE, action, why, 3 if short or at_once else 4, True))


def copies_kept(s: dict, cfg: dict, proposals: list) -> None:
    """The second order of a piece is no copy while the levels need it beside the rest: the
    trim of doubled orders (stuck_order, 14 days still) leaves it. One that stands alone
    and still is cancelled as before, and stuck_sweep ends any at its 56 days."""
    if not on(cfg, "buildtime_short") or not projects_read(s):
        return
    waits = waiting_pieces(s)
    of = {str(o.get("id")): o for o in _l(s.get("orders")) if isinstance(o, dict)}
    gone: list = []
    for p in list(proposals):
        a = _d(p.action)
        if p.rule != "stuck_order" or a.get("type") != "cancel_work_order" or a.get("stuck"):
            continue
        o = of.get(str(a.get("order_id")))
        kind = next((k for k in waits if o and o.get("recipe") in family(k)), None)
        if kind:
            rest = dict(s, orders=[x for x in of.values() if x is not o and x not in gone])
            if queued(rest, family(kind)) + (_in_store(s, kind) or 0) < waits[kind]:
                proposals.remove(p)
            else:
                gone.append(o)


def record_early(action: dict, reply: dict, memory) -> None:
    """How many pieces of a kind were made ahead for which level (never more than it has)."""
    e = _d(action.get("early"))
    if reply.get("ok") is not True or action.get("dry_run") or not e:
        return
    book = memory.ext["buildtime"].setdefault("early", {})
    for i, n in _d(e.get("made")).items():
        got = book.setdefault(str(i), {})
        got[e["kind"]] = _n(got.get(e["kind"])) + _n(n)
