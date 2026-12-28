"""(0.106 benches) Workshops by need, not by idle dwarves: pure functions over
the fort report, used by planner_industry (_bottleneck_rule),
planner_industry_stone (_industry_rules) and brain/features/f_benches.py.

The six forts of 5 Dec had one mason's shop until late in year 5 and one forge
throughout: a second bench waited for 25% of the adults to be idle, and these
forts run at 2-10%. Now:

  * wants()          the shops the fort should have and lacks: a producer whose
                     consumer stands (loom for the clothier's), a bench more by
                     the population (one per benches_per dwarves) when work
                     waits for it, a bench more when its orders are old and many;
                     never past what the civilians can staff (staff_room)
  * capacity_rule()  the most needed of them, together in one workshops level
  * trio_rule()      wood furnace, smelter and forge as one step, once ore and
                     something to burn are in reach
  * shape_levels()   a filter: producers join their consumers' level, the metal
                     shops join each other, craft shops wait for needed ones,
                     brewing goes first while drink per dwarf falls
  * book / overdue   how long each want has stood unmet (f_benches keeps it), and
                     the other way tried when that is too long

Everything asked for depends on facts that building it changes, so a fort that
has its benches asks for nothing (tests/test_106_benches.py runs that to the end).
"""

from __future__ import annotations

from dataclasses import dataclass

from digest import _d, _l
from planner_core import (BREW_RECIPES, BUILDABLE_SHOPS, JOB_SHOPS, SHOP_ALIASES, STALE_PROJECT_DAYS,
                          TICKS_PER_DAY, Proposal, abs_tick, has_farms, queued, recipe_shop, shops_max,
                          young_fort)

CONFIG = {
    "benches_on": True,
    # one bench of the kind, and one more for every this many dwarves
    "benches_per": {"Still": 40, "Masons": 40, "Carpenters": 40, "Smelter": 40, "MetalsmithsForge": 40},
    "benches_waiting_min": 5,        # jobs waiting per bench before the population's next one is built
    "benches_old_days": 21,          # an order this old counts as late ...
    "benches_old_jobs": 8,           # ... and this many late jobs per bench ask for one more, whatever the population
    "benches_late_min_pop": 30,      # late jobs ask for one more only from this many dwarves (a still: always)
    "benches_metal_min_pop": 10,     # the three metal shops as an urgent step only from this many dwarves
    "benches_staff_share": 0.5,      # core benches at most this share of the civilians who work
    "benches_drink_enough": 1.5,     # no second still while drink is over this many times its target and not falling
    "benches_drink_fall": 0.85,      # drink per dwarf under this share of the season's best: falling
    "benches_ore_waiting": 30,       # ore stones in store that ask for a second smelter while bars are short
    "benches_forge_bars": 10,        # weapon-grade bars in store before a second forge (metal, not the bench, is short)
    "benches_per_level": 3,          # shops asked for together in one level
    "benches_levels_max": 2,         # workshops levels of needed shops under way at once
    "benches_craft_max": 3,          # Craftsdwarf's shops at most until the needed ones stand
    "benches_urgent_days": 28,       # a want this old may use the urgent slots
    "benches_overdue_days": 56,      # planned but not standing (median 37 days, longest 195 on 5 Dec): another way
    "benches_retry_max_days": 336,   # the waits between tries double up to this
}

# the kinds a fort's work hangs on (Craftsdwarfs, Jewelers, Bowyers... keep the idle rule)
CORE = ("Still", "Kitchen", "Carpenters", "Masons", "Smelter", "MetalsmithsForge", "WoodFurnace", "Loom",
        "Clothiers", "Farmers", "Tanners", "Leatherworks", "Mechanics", "Butchers")
LATE_KINDS = ("Still", "Kitchen", "Carpenters", "Masons", "Smelter", "MetalsmithsForge", "Loom", "Clothiers")
CRAFT_ONLY = {"Craftsdwarfs", "Jewelers", "Bowyers"}
TRIO = ("WoodFurnace", "Smelter", "MetalsmithsForge")
PRODUCER = {"Clothiers": "Loom", "Leatherworks": "Tanners"}     # what the consumer's material comes from
FURNITURE = ("Table", "Chair", "Door", "Cabinet", "Box", "Coffin", "Statue", "Slab", "Armorstand", "Weaponrack")
WEAPON_BARS = ("STEEL", "IRON", "BRONZE", "BISMUTH_BRONZE", "COPPER")


def conf(cfg, key):
    v = cfg.get(key) if isinstance(cfg, dict) else None
    return CONFIG[key] if v is None else v


def on(cfg) -> bool:
    return bool(conf(cfg, "benches_on"))


def _as_int(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def standing(b: dict, shop: str) -> int:
    """How many of a kind stand, under any of its names (a count that isn't a number is none)."""
    places = {**_d(b.get("workshops")), **_d(b.get("furnaces"))}
    return sum(_as_int(places.get(k)) for k in SHOP_ALIASES.get(shop, (shop,)))


def has(b: dict, shop: str) -> bool:
    return standing(b, shop) > 0


def _known(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def book(memory) -> dict:
    """This job's own memory ({} when there is none; read only: f_benches writes it)."""
    return _d(_d(getattr(memory, "ext", None)).get("benches"))


# --- the report, read --------------------------------------------------------------

def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def level_shops(p: dict) -> list:
    """The workshops an open level brings."""
    if p.get("kind") != "workshops":
        return []
    sm = _d(p.get("summary"))
    out = [x for x in _l(sm.get("workshops")) or _l(sm.get("shops")) if isinstance(x, str)]
    return out or [k for k in _d(p.get("furniture")) if k in BUILDABLE_SHOPS]


def coming(s: dict, shop: str) -> int:
    """Benches of a kind that open levels bring, however long they take (overdue() sees to the late ones)."""
    names = set(SHOP_ALIASES.get(shop, (shop,))) | {shop}
    return sum(1 for p in _open(s) for x in level_shops(p) if x in names)


def room_for(s: dict, shops, cfg: dict) -> bool:
    """May a level of needed shops start beside those under way? Not when one
    brings any of them, nor past benches_levels_max; a level of craft shops,
    or one stuck furnishing, doesn't count."""
    if any(coming(s, x) for x in set(shops)):
        return False
    busy = [p for p in _open(s) if p.get("kind") == "workshops"
            and _as_int(_d(p.get("furnish")).get("days")) < STALE_PROJECT_DAYS
            and not (level_shops(p) and set(level_shops(p)) <= CRAFT_ONLY)]
    return len(busy) < int(conf(cfg, "benches_levels_max"))


def order_shop(o: dict) -> str | None:
    """Where an order is made: its recipe's shop, the shop its job waits at,
    its material, then its job. ("Furnace:..." is not read: 0.105.150's
    reports name furnaces with the workshops' words, "Furnace:Farmers".)"""
    r = str(o.get("recipe") or "")
    shop = recipe_shop(r) if r else None
    if shop:
        return shop
    at = str(_d(o.get("jobs")).get("at") or "")
    if at.startswith("Workshop:") and at[9:] in BUILDABLE_SHOPS:
        return at[9:]
    if r.startswith("metal_"):
        return "MetalsmithsForge"
    cats = {str(x) for x in _l(o.get("mat_cats"))}
    if cats & {"cloth", "silk", "yarn"}:
        return "Clothiers"
    if "leather" in cats:
        return "Leatherworks"
    return JOB_SHOPS.get(str(o.get("job")))


def waiting_work(s: dict, cfg: dict) -> dict:
    """{shop: {"jobs", "late", "oldest"}}: the orders' jobs still to do, those
    of orders at least benches_old_days old, and the oldest order's age (from
    the report's `stuck` list; an age it doesn't give is not known, so not late)."""
    ages = {str(x.get("key")): _as_int(x.get("age_days")) for x in _l(_d(s.get("stuck")).get("list"))
            if isinstance(x, dict)}
    out: dict = {}
    for o in _l(s.get("orders")):
        if not isinstance(o, dict):
            continue
        n, shop = _as_int(o.get("amount_left")), order_shop(o)
        if n <= 0 or not shop:
            continue
        w = out.setdefault(shop, {"jobs": 0, "late": 0, "oldest": 0})
        age = ages.get(f"order:{o.get('id')}", 0)
        w["jobs"] += n
        w["oldest"] = max(w["oldest"], age)
        if age >= conf(cfg, "benches_old_days"):
            w["late"] += n
    return out


def pieces_waiting(s: dict) -> int:
    """Stone furniture the open levels wait for (ordered or not yet)."""
    return sum(_as_int(n) for p in _open(s) for k, n in _d(_d(p.get("furnish")).get("waiting")).items() if k in FURNITURE)


def weapon_bars(s: dict) -> int:
    bars = _d(_d(_d(s.get("military")).get("gear")).get("bars"))
    return sum(_as_int(bars.get(m)) for m in WEAPON_BARS)


def fuel_in_reach(s: dict) -> bool:
    """Something the smelter can burn: fuel in stock, coal dug, or a few logs a dwarf can walk to."""
    from planner_moods import reach_wood
    eco = _d(_d(s.get("stone_use")).get("economic"))
    return (_as_int(_d(s.get("supplies")).get("fuel")) > 0 or reach_wood(s) >= 5
            or any(_as_int(_d(eco.get(k)).get("n")) > 0 for k in ("COAL_BITUMINOUS", "LIGNITE")))


def ore_in_reach(s: dict) -> bool:
    ind = _d(s.get("industry"))
    return _as_int(ind.get("ore_stock")) > 0 or any(_as_int(_d(v).get("tiles")) > 0 for v in _d(ind.get("ores")).values())


def fed(s: dict, shop: str, cfg: dict) -> bool:
    """Is there material for a second bench of this kind to work on? An order
    that waits for wood or metal is not served by another bench. Not reported: no."""
    st, sup = _d(s.get("stocks")), _d(s.get("supplies"))
    if shop == "Still":
        from planner_core import brewable_counts
        return sum(brewable_counts(s)) >= 10
    if shop == "Carpenters":
        from planner_moods import reach_wood
        return reach_wood(s) >= 10
    if shop == "Masons":
        return _as_int(st.get("boulders")) >= 10
    if shop == "Smelter":
        return _as_int(_d(s.get("industry")).get("ore_stock")) > 0 and fuel_in_reach(s)
    if shop == "MetalsmithsForge":
        return weapon_bars(s) >= conf(cfg, "benches_forge_bars")
    if shop == "Loom":
        return _as_int(st.get("thread")) >= 10
    if shop == "Clothiers":
        return _as_int(st.get("cloth")) >= 20
    if shop == "Kitchen":
        n = _as_int(_d(s.get("dwarves")).get("total"))
        return (_as_int(st.get("prepared_meals")) < n * cfg["meals_per_dwarf"]
                and _as_int(st.get("plants")) + _as_int(st.get("meat")) + _as_int(st.get("fish")) >= 20 and "fuel" in sup)
    return False


# --- drink ---------------------------------------------------------------------------

def drink_per(s: dict) -> float | None:
    drink, n = _d(s.get("stocks")).get("drink"), _as_int(_d(s.get("dwarves")).get("total"))
    return drink / n if _known(drink) and n > 0 else None


def drink_falling(s: dict, memory, cfg: dict) -> bool:
    """Drink per dwarf well under the best of the last season's samples
    (f_benches takes one a week). No samples yet: not known, False (the
    fort's own drink target still counts, drink_low)."""
    now = drink_per(s)
    past = [x[1] for x in _l(book(memory).get("drink")) if isinstance(x, (list, tuple)) and len(x) == 2 and _known(x[1])]
    return now is not None and bool(past) and now < max(past) * conf(cfg, "benches_drink_fall")


def drink_enough(s: dict, memory, cfg: dict) -> float:
    from planner_farms import drink_target_per_dwarf
    return drink_target_per_dwarf(s, memory, cfg) * conf(cfg, "benches_drink_enough")


def brew_first(s: dict, memory, cfg: dict) -> bool:
    """Brewing before the other work: drink per dwarf under its target, or
    falling and not plenty."""
    from planner_farms import drink_target_per_dwarf
    per = drink_per(s)
    if per is None:
        return False
    return per < drink_target_per_dwarf(s, memory, cfg) or (per < drink_enough(s, memory, cfg)
                                                            and drink_falling(s, memory, cfg))


# --- labour --------------------------------------------------------------------------

def civilians(s: dict) -> int:
    """Adults who work and are no soldiers; 0 when the report doesn't say."""
    n = _d(s.get("labor")).get("adults")
    if _known(n):
        return int(n)
    dw = _d(s.get("dwarves"))
    if _known(dw.get("adults")) and _known(dw.get("in_squads")):
        return max(0, int(dw["adults"]) - int(dw["in_squads"]))
    return 0


def staff_room(s: dict, cfg: dict) -> int:
    """How many more core benches the civilians can staff: those standing and
    coming, against benches_staff_share of them. The labour rules put more
    hands on a trade whose jobs wait (_labor_waiting_rule); this never asks
    for a bench nobody could stand at."""
    b = _d(s.get("buildings"))
    have = sum(standing(b, k) + coming(s, k) for k in CORE if k in ("Still", "Kitchen", "Carpenters", "Masons",
                                                                    "Smelter", "MetalsmithsForge", "Loom", "Clothiers"))
    return int(civilians(s) * conf(cfg, "benches_staff_share")) - have


def holders(s: dict, shop: str) -> int | None:
    """Dwarves with the labour of the jobs waiting at a shop, or None when not reported."""
    seen = [_as_int(_d(o.get("jobs")).get("holders")) for o in _l(s.get("orders")) if isinstance(o, dict)
            and _known(_d(o.get("jobs")).get("holders")) and order_shop(o) == shop]
    return max(seen) if seen else None


# --- the wants ----------------------------------------------------------------------

@dataclass
class Want:
    shop: str
    have: int          # standing
    target: int        # standing wanted
    why: str
    rank: int          # lower first
    first: bool = False   # the fort has none (a missing link, not one more)


def wants(s: dict, cfg: dict, memory=None) -> list[Want]:
    """The core benches the fort should have and doesn't, most needed first.
    Levels under way are not subtracted here (asks() does): a want ends when
    the shop stands."""
    b = _d(s.get("buildings"))
    if "error" in b or not (_d(b.get("workshops")) or _d(b.get("furnaces"))):
        return []
    n = _as_int(_d(s.get("dwarves")).get("total"))
    young = young_fort(s, cfg)
    out: list[Want] = []
    if not young:
        for user, maker in PRODUCER.items():
            if has(b, user) and not has(b, maker):
                out.append(Want(maker, 0, 1, f"a {user} stands and no {maker} makes its material", 1, True))
    from planner_metal_later import waits as metal_waits            # (0.119) in year one rooms and goods to sell come first
    if (not young or has_farms(s)) and trio_ready(s, cfg) and not metal_waits(s, memory, cfg):          # (as _industry_rules: a young fort with farms too)
        for x in trio_missing(s):
            out.append(Want(x, 0, 1, "ore and something to burn are in reach", 1, True))
    dry = brew_first(s, memory, cfg)
    work = waiting_work(s, cfg)
    per = _d(conf(cfg, "benches_per"))
    room = staff_room(s, cfg) + sum(coming(s, k) for k in LATE_KINDS)
    more: list[Want] = []
    for shop in LATE_KINDS:
        have = standing(b, shop)
        if have < 1 or (young and not (shop == "Still" and dry)):
            continue
        w = work.get(shop, {"jobs": 0, "late": 0, "oldest": 0})
        jobs = max(w["jobs"], pieces_waiting(s)) if shop == "Masons" else w["jobs"]
        by_pop = 1 + n // int(per[shop]) if _as_int(per.get(shop)) > 0 else 0
        cap = max(by_pop, shops_max(cfg, n))
        late = w["late"] / have
        if have >= cap or not fed(s, shop, cfg):
            continue
        who = holders(s, shop)
        if who is not None and who <= have:
            continue                                    # nobody to stand at another
        if shop == "Still":
            if dry and have < by_pop:
                why = f"{drink_per(s):.1f} drink a dwarf" + (" and falling" if drink_falling(s, memory, cfg) else "")
            elif have < by_pop and (drink_per(s) or 0) < drink_enough(s, memory, cfg):
                why = f"{drink_per(s) or 0:.1f} drink a dwarf"
            elif dry and late >= conf(cfg, "benches_old_jobs"):
                why = f"{w['late']} brews of old orders wait"
            else:
                continue
            more.append(Want(shop, have, have + 1, f"{why}, {have} for {n} dwarves", 0 if dry else 2))
            continue
        if shop == "Smelter":
            ore = _as_int(_d(s.get("industry")).get("ore_stock"))
            short = weapon_bars(s) < cfg["smelt_when_bars_below"]
            if have < by_pop and short and ore >= conf(cfg, "benches_ore_waiting") * have:
                more.append(Want(shop, have, have + 1, f"{ore} ore wait and only {weapon_bars(s)} bars", 3))
                continue
        if have < by_pop and jobs >= conf(cfg, "benches_waiting_min") * have:
            more.append(Want(shop, have, have + 1, f"{jobs} jobs wait on {have}, for {n} dwarves", 3))
        elif late >= conf(cfg, "benches_old_jobs") and n >= conf(cfg, "benches_late_min_pop"):
            more.append(Want(shop, have, have + 1,
                             f"{w['late']} jobs of orders up to {w['oldest']} days old wait on {have}", 4))
    # the most waiting work per bench first; only as many as the hands allow (a still for the thirsty always)
    more.sort(key=lambda x: (x.rank, -work.get(x.shop, {}).get("late", 0) / x.have, LATE_KINDS.index(x.shop)))
    for x in more:
        if x.rank == 0 or room > 0:
            out.append(x)
            room -= 1
    return sorted(out, key=lambda x: x.rank)


def needs_anvil(s: dict, shop: str) -> bool:
    """A forge is built around an anvil: none in stock (known) means none can be."""
    v = _d(s.get("supplies")).get("anvils")
    return shop == "MetalsmithsForge" and _known(v) and v <= 0


def asks(s: dict, cfg: dict, memory=None) -> list[Want]:
    """The wants no level under way brings yet and that can be built now."""
    return [w for w in wants(s, cfg, memory)
            if w.have + coming(s, w.shop) < w.target and not needs_anvil(s, w.shop)]


def age_days(s: dict, memory, shop: str) -> int:
    rec = _d(_d(book(memory).get("want")).get(shop))
    return max(0, (abs_tick(s) - rec["since"]) // TICKS_PER_DAY) if isinstance(rec.get("since"), int) else 0


# --- the rules -------------------------------------------------------------------------

def capacity_rule(s: dict, cfg: dict, proposals: list, memory=None) -> bool:
    """The most needed benches, up to benches_per_level in one level (rule
    `bottleneck`); a second forge's anvil first. True when one is proposed."""
    from planner_farms import drink_known_short
    ws = [w for w in wants(s, cfg, memory)]
    forge = next((w for w in ws if w.shop == "MetalsmithsForge" and not w.first), None)
    if (forge and needs_anvil(s, forge.shop) and not coming(s, forge.shop) and not queued(s, {"metal_anvil"})
            and not any(p.rule == "anvil" for p in proposals)):
        bars = _d(_d(_d(s.get("military")).get("gear")).get("bars"))
        metal = next((m for m in ("IRON", "STEEL") if _as_int(bars.get(m)) >= 4), None)    # (DF: iron or steel only)
        if metal:
            proposals.append(Proposal("anvil", {"type": "work_order", "recipe": "metal_anvil", "amount": 1,
                                                "material": f"INORGANIC:{metal}"},
                                      f"another forge is wanted ({forge.why}) and there is no anvil: make one in "
                                      f"{metal.lower()}", 5, True))
    todo = [w for w in asks(s, cfg, memory) if w.shop not in TRIO or not w.first]        # (the trio: trio_rule)
    if not todo:
        return False
    top = todo[0]
    dry = top.shop == "Still" and top.rank == 0
    if dry and age_days(s, memory, "Still") < conf(cfg, "benches_overdue_days"):
        pick = [top]                                # a still alone takes the drink's own building slot
    else:
        pick = todo[:int(conf(cfg, "benches_per_level"))]
        pick = [w for w in pick if room_for(s, [w.shop], cfg)]
    if not pick or not (dry or room_for(s, [w.shop for w in pick], cfg)):
        return False
    a = {"type": "start_project", "kind": "workshops", "shops": [w.shop for w in pick]}
    if (dry and (drink_falling(s, memory, cfg) or drink_known_short(s, cfg))
            or max(age_days(s, memory, w.shop) for w in pick) >= conf(cfg, "benches_urgent_days")):
        a["urgent"] = True
    proposals.append(Proposal("bottleneck", a, "benches by need: "
                              + "; ".join(f"{w.shop} ({w.why})" for w in pick), 2 if dry else 4))
    return True


def trio_missing(s: dict) -> list:
    return [w for w in TRIO if not has(_d(s.get("buildings")), w)]


def trio_ready(s: dict, cfg: dict) -> bool:
    """Ore and something to burn in reach, and the shops a fort lives by standing."""
    b = _d(s.get("buildings"))
    return (_as_int(_d(s.get("dwarves")).get("total")) >= conf(cfg, "benches_metal_min_pop")
            and ore_in_reach(s) and fuel_in_reach(s)
            and all(has(b, x) for x in ("Still", "Kitchen", "Carpenters", "Masons")))


def trio_rule(s: dict, cfg: dict, proposals: list, notes: list) -> bool:
    """Wood furnace, smelter and forge in one step (rule `industry`), as an
    urgent level. False when this isn't the time (the old rule then looks)."""
    if not trio_ready(s, cfg):
        return False
    ask = [w for w in trio_missing(s) if not coming(s, w)]
    if ask and needs_anvil(s, "MetalsmithsForge") and "MetalsmithsForge" in ask:
        ask.remove("MetalsmithsForge")
        notes.append("no forge yet: it is built around an anvil and the fort has none (a caravan brings one)")
    if ask and room_for(s, ask, cfg):
        ore = _as_int(_d(s.get("industry")).get("ore_stock"))
        proposals.append(Proposal("industry", {"type": "start_project", "kind": "workshops", "shops": ask,
                                               "urgent": True},
                                  f"ore ({ore} dug) and fuel are in reach: {', '.join(ask)} together, so the first bar "
                                  "waits for none of them", 3))
    return True


def shape_levels(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """The filter over every rule's proposals (module docstring)."""
    from planner_metal_later import waits as metal_waits
    metal = trio_ready(s, cfg) and not metal_waits(s, memory, cfg)
    needed = [w for w in asks(s, cfg, memory) if age_days(s, memory, w.shop) < 2 * conf(cfg, "benches_overdue_days")]
    unmet = [w for w in wants(s, cfg, memory)
             if not needs_anvil(s, w.shop) and age_days(s, memory, w.shop) < 2 * conf(cfg, "benches_overdue_days")]
    brew = brew_first(s, memory, cfg)
    crafts = standing(_d(s.get("buildings")), "Craftsdwarfs") + coming(s, "Craftsdwarfs")
    b = _d(s.get("buildings"))
    for p in list(proposals):
        a = _d(getattr(p, "action", None))
        if brew and a.get("type") == "work_order" and a.get("recipe") in BREW_RECIPES and p.priority > 1:
            p.priority = 1
            continue
        if a.get("type") != "start_project" or a.get("kind") != "workshops" or a.get("crossbows") or p.rule == "mood":
            continue
        shops = [x for x in _l(a.get("shops")) if isinstance(x, str)]
        if p.rule == "needs_shops":
            if needed:
                proposals.remove(p)
                notes.append(f"craft shops wait: {', '.join(w.shop for w in needed)} go first")
                continue
            if unmet:
                k = int(conf(cfg, "benches_craft_max")) - crafts
                if k <= 0:
                    proposals.remove(p)
                    notes.append(f"{crafts} Craftsdwarf's shops are enough until "
                                 f"{', '.join(w.shop for w in unmet)} stand")
                    continue
                shops = shops[:k]
        add = []
        for user, maker in PRODUCER.items():
            if user in shops and maker not in shops and not has(b, maker) and not coming(s, maker):
                add.append(maker)
        if metal and set(shops) & set(TRIO):
            add += [x for x in trio_missing(s) if x not in shops and not coming(s, x) and not needs_anvil(s, x)]
        if add or shops != _l(a.get("shops")):
            p.action = dict(a, shops=add + shops)
            if add:
                p.reason += f" (with {', '.join(add)}, which it needs)"


# --- overdue ------------------------------------------------------------------------

def overdue(s: dict, cfg: dict, memory) -> list[dict]:
    """Wanted, and not standing after benches_overdue_days: [{shop, days, tries, due, stage}]."""
    out = []
    now = abs_tick(s)
    for shop, rec in _d(book(memory).get("want")).items():
        rec = _d(rec)
        days = age_days(s, memory, shop)
        if days < conf(cfg, "benches_overdue_days") or not isinstance(rec.get("last"), int) or needs_anvil(s, shop):
            continue
        lv = next((p for p in _open(s) if shop in level_shops(p)), None)
        stage = f"its level (project {lv.get('id')}) is in \"{lv.get('phase')}\"" if lv else "no level brings it"
        began = _d(_d(lv).get("started"))              # a level begun lately gets its time before another way
        fresh = (_known(began.get("year")) and _known(began.get("tick"))
                 and 0 <= now - abs_tick({"date": began}) < conf(cfg, "benches_overdue_days") * TICKS_PER_DAY)
        out.append({"shop": shop, "days": days, "tries": _as_int(rec.get("tries")), "stage": stage,
                    "due": now >= _as_int(rec.get("next")) and not fresh})
    return sorted(out, key=lambda x: -x["days"])


def starts_held(memory, shop: str, have: int) -> bool:
    """select() holds new levels for this shop: started twice or more, none seen
    built since (its own re-starts come 56 days apart, three at most)."""
    return (_as_int(_d(getattr(memory, "shops_started", None)).get(shop)) >= 2
            and _d(getattr(memory, "shops_seen", None)).get(shop) == have)


def overdue_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """An overdue bench said for the suggestion inbox (its "quiet rule" lines)
    and tried another way: placed on free floor inside, else a small level of
    its own as urgent; by turns, the waits doubling.
    (cross round, slots 1) While select() holds the shop's levels, the placing
    goes whatever level is proposed: that level would only be held again, and a
    fort short of drink kept its one still for good."""
    from planner_core import _refused_wait
    from planner_moods import PLACE_MOOD_SHOPS
    late = overdue(s, cfg, memory)
    for x in late:
        notes.append(f"quiet rule: a planned {x['shop']} does not stand, over {x['days'] // 28 * 28} days wanted "
                     f"({x['stage']}; {x['tries']} other ways tried), and bottleneck has not acted well enough")
    wanted = {w.shop: w for w in wants(s, cfg, memory)}
    for x in late:
        shop = x["shop"]
        if not x["due"] or shop not in wanted:
            continue
        held = starts_held(memory, shop, wanted[shop].have)
        if not held and any(shop in _l(_d(p.action).get("shops")) or _d(p.action).get("kind") == shop for p in proposals):
            continue
        why = f"{shop} wanted for {x['days']} days ({wanted[shop].why}) and {x['stage']}: "
        place = Proposal("bottleneck", {"type": "place_mood_shop", "kind": shop}, why + "place one on free floor inside", 3)
        if (shop in PLACE_MOOD_SHOPS | {"WoodFurnace"} and (held or x["tries"] % 2 == 0)
                and _refused_wait(memory, place, abs_tick(s)) is None):
            if held:                     # the same rule acts once a cycle: its level goes without this shop
                for p in [p for p in proposals if p.rule == "bottleneck" and shop in _l(_d(p.action).get("shops"))]:
                    rest = [y for y in p.action["shops"] if y != shop]
                    p.action = dict(p.action, shops=rest)
                    p.priority = max(p.priority, place.priority + 1)
                    if not rest:
                        proposals.remove(p)
            proposals.append(place)
        elif held:
            continue                     # no floor for it now: a level comes when select() lets one through
        else:
            proposals.append(Proposal("bottleneck", {"type": "start_project", "kind": "workshops", "shops": [shop],
                                                     "urgent": True, "join": False},
                                      why + "a small level of its own", 3))
        return
