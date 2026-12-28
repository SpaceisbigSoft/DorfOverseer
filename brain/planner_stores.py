"""(0.110) What the fort keeps: fields, the table, clothes on backs, bins, the herd's grass.

Each package has a switch of its own (CONFIG below); off, the rules are 0.109.5's.

  stores_sown_on   (1.13) A plot was "dead" when no free seed fitted it. Right after sowing every
      seed is in the ground, so the four night forts of 24 Dec read "6 farm tiles (+335 with
      nothing to sow)" and laid 890 tiles nobody needed. A plot that holds a crop is a field.
  stores_fields_on (3.7) The season's fields are planned: tiles by need, two or three crops a
      still brews by share, a fibre and a kitchen crop; a crop with plants for months in store
      rests, and spare plots lie fallow. run200: 28 of 36 plots grew plump helmets with 3,221 of
      them in store, and 1,341 of 1,356 drinks were their wine. lua/ai-feat-stores.lua sets it.
  stores_table_on  (3.7) One kitchen plan over the kitchen's rules: below the target anything is
      cooked; above it only good meals, and only with worthy food for them; cheese by the milk in
      store (251 milk, five cheeses at a time), no milking while milk waits.
  stores_dress_on  (3.6) Of run200's citizens without trousers every one was a soldier with no
      greaves given: 70 soldiers and 51 legged, 19 bare; 69 and 52, 17 bare; the shoes likewise
      (70 and 64: 6 bare; 69 and 66: 3 bare). Their uniform replaces clothes, so a piece it can't
      give leaves the man bare, 156 trousers in store or not. For such a man it goes over clothes.
  stores_spare_on  (3.6) A few pieces of each kind sewn ahead of the next migrants.
  stores_bins_on   (3.6) No more bins while empty ones find no tile, and a pile of bins beside
      the full one that takes the goods out of it.
  stores_herd_on   (3.6) Grazers no grass was found for go to the butcher before they starve.

0.111, from the probes on forts A and B of 25 Dec (227 and 296 goods in the workshops, the goods piles 95% full):

  stores_room_on   (3.6) Storage by what really wants it: clothing counts as finished goods (DF stores it there; it
      was counted as armour, whose piles stood half empty), things nobody can walk to don't count; a level for full
      piles holds up to three piles of a kind instead of one of 21 tiles, and comes after 84 days instead of 168
      while the workshops are cluttered.
  stores_stop_on   (3.6) No crafts for idle hands or for sale while the workshops are cluttered with those made.
  stores_sell_on   (4.2) Wood, bone and shell crafts are for sale too, to caravans that take no offence; the dearest
      load goes first (a full bin is one walk).

State: memory.ext["stores"], written in note_cycle and record only.
"""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick, queued, young_fort

CONFIG = {
    "stores_sown_on": True,
    "stores_fields_on": True,
    "stores_fields_rest_pd": 3.0,      # plants of one crop a dwarf in store: it rests from here ...
    "stores_fields_rest_min": 60,      # (... and never below this many)
    "stores_fields_wake": 0.5,         # ... until under this share of it
    "stores_fields_over": 1.25,        # tiles sown at most, of the target
    "stores_fields_again_days": 14,    # the same plan is not sent again within this
    "stores_fields_fail_days": 28,     # the bridge could not: the old rule has the plots for this long
    "stores_table_on": True,
    "stores_table_worthy": 8,          # units of cheese, flour and meat for a good meal order above the target
    "stores_table_back": 0.85,         # under this share of the meals' target the plain ones are cooked again
    "stores_table_milk": 30,           # milk in store: no more is drawn
    "stores_table_cheese": 20,         # cheeses an order at most
    "stores_dress_on": True,
    "stores_spare_on": True,
    "stores_spare": 6,                 # free pieces of each kind kept for the next arrivals
    "stores_bins_on": True,
    "stores_bins_empty": 6,            # empty bins off the piles: no more are made
    "stores_room_on": True,
    "stores_room_rooms": 3,            # piles of one kind in a storage level at most...
    "stores_room_most": 6,             # ... and in all
    "stores_room_clutter": 100,        # finished goods and clothes in the workshops: the next level comes sooner...
    "stores_room_gap": 0.5,            # ... after this share of storage_gap_days
    "stores_room_shop": 40,            # so many of a kind left in the workshops...
    "stores_room_share": 0.8,          # ...and its piles count as full from this share on (0.9 else)
    "stores_stop_on": True,
    "stores_stop_at": 60,              # finished goods in the workshops: no more for idle hands or for sale...
    "stores_stop_back": 30,            # ... until fewer than this
    "stores_stop_goods": 30,           # ... and never with fewer goods to sell than this
    "stores_sell_on": True,
    "stores_herd_on": True,
    "stores_herd_days": 14,            # days a grazer waits for grass before the butcher has one
}
SEASONS = ("spring", "summer", "autumn", "winter")
WORTHY = ("cheese", "meat")
DYE_CROPS = {"MUSHROOM_CUP_DIMPLE", "ROOT_HIDE", "BUSH_SLIVER", "WEED_BLADE"}     # nobody eats or drinks them


def conf(cfg, k):
    """A setting; every switch reads False while the whole feature is off (stores_on: other planners ask here)."""
    if k.endswith("_on") and _d(cfg).get("stores_on") is False:
        return False
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _errors(s: dict) -> set:
    return set(_d(s.get("_errors")))


def _read(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("stores"))


def book(memory) -> dict:
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    if not isinstance(memory.ext.get("stores"), dict):
        memory.ext["stores"] = {}
    return memory.ext["stores"]


def _within(t, now, days) -> bool:
    return isinstance(t, int) and 0 <= now - t < days * TICKS_PER_DAY


# --- 1.13: sown plots are fields ------------------------------------------------------------

def sown_fields(plots: list, cfg: dict | None = None) -> list:
    """The plots, a "dead" one the bridge saw sown (now, or within a month) counted alive. A crop
    merely set for it is no crop: with no seed of it nothing is ever sown there."""
    if cfg is None:
        from planner_core import PLANNER_CONFIG as cfg
    if not conf(cfg, "stores_sown_on"):
        return plots
    return [dict(p, dead=None) if p.get("dead") and True in (p.get("sown"), p.get("lately")) else p for p in plots]


# --- 3.7: the season's fields ---------------------------------------------------------------

def _crops(s: dict) -> dict:
    return {k: v for k, v in _d(_d(s.get("farms")).get("crops")).items() if isinstance(v, dict)}


def rest_line(cfg: dict, citizens: int) -> int:
    return max(int(conf(cfg, "stores_fields_rest_min")), int(citizens * float(conf(cfg, "stores_fields_rest_pd"))))


def resting(s: dict, before, cfg: dict, citizens: int) -> list:
    """The crops with enough plants in store: from rest_line on, until under its stores_fields_wake."""
    line, was = rest_line(cfg, citizens), set(_l(before))
    return sorted(k for k, c in _crops(s).items()
                  if _n(c.get("stock")) >= (line * float(conf(cfg, "stores_fields_wake")) if k in was else line))


def plants_plenty(s: dict, memory, cfg: dict, citizens: int) -> bool:
    """Ten plants a dwarf that a still or the cooks can use: more land feeds nobody."""
    if not conf(cfg, "stores_fields_on") or {"farms", "stocks"} & _errors(s):
        return False
    return sum(_n(c.get("stock")) for c in _crops(s).values() if c.get("brews")) >= 10 * citizens


def _share(crops: dict, names: list, tiles: int, seeds: dict) -> list:
    """`tiles` over the crops in even parts, none more than its seeds sow (one at least); what is
    left goes to those with seeds to spare."""
    out, left = {k: 0 for k in names}, tiles
    open_ = list(names)
    while left > 0 and open_:
        part = max(1, left // len(open_))
        for k in list(open_):
            n = min(part, left, max(1, seeds[k]) - out[k])
            out[k], left = out[k] + n, left - n
            if out[k] >= max(1, seeds[k]):
                open_.remove(k)
            if left <= 0:
                break
    return [[k, n] for k, n in out.items() if n > 0]


def fields_plan(s: dict, memory, cfg: dict, citizens: int, plots: list, target: int) -> dict | None:
    """{season: [[crop, tiles], ...]} for the plots under ground and on the surface; None: unread."""
    crops, now = _crops(s), str(_d(s.get("farms")).get("season") or "")
    if not crops or now not in SEASONS or {"farms", "stocks"} & _errors(s):
        return None
    rest = set(resting(s, _read(memory).get("rest"), cfg, citizens))
    cap = math.ceil(target * float(conf(cfg, "stores_fields_over")))
    live = [p for p in plots if not p.get("dead")]
    from planner_comfort import clothes_short
    cloth = _n(_d(s.get("stocks")).get("cloth"))
    fibre_due = cloth < citizens or bool(clothes_short(s, cfg))
    grown: dict = {}
    for p in live:
        i = SEASONS.index(now)
        c = (_l(p.get("crops")) + ["", "", "", ""])[i]
        if c and p.get("sown") is True:                # (set is not sown: no seed, no crop)
            grown[c] = grown.get(c, 0) + _n(p.get("tiles"))
    seeds = {k: _n(c.get("seeds")) + grown.get(k, 0) for k, c in crops.items()}
    under = min(target, sum(_n(p.get("tiles")) for p in live if p.get("underground")))
    # (0.119) plots under the ground with no seed to sow take nothing from the field under the sky (28 Dec: 28 of 34 bare)
    sown = min(under, sum(seeds[k] for k, c in crops.items() if c.get("underground") and k not in rest and c.get("seed") is not False))
    room = {True: under, False: min(max(0, cap - sown), sum(_n(p.get("tiles")) for p in live if not p.get("underground")))}
    plan = {}
    for season in SEASONS:
        rows = []
        for below in (True, False):
            if room[below] <= 0:
                continue
            can = [k for k, c in crops.items() if bool(c.get("underground")) is below and season in _l(c.get("seasons"))
                   and seeds[k] > 0 and k not in rest and c.get("seed") is not False]
            by_stock = sorted(can, key=lambda k: (_n(crops[k].get("stock")), -seeds[k], k))
            brew = [k for k in by_stock if crops[k].get("brews")][:3]
            fibre = [k for k in by_stock if crops[k].get("thread") and k not in brew][:1] if fibre_due else []
            other = [k for k in by_stock if not crops[k].get("brews") and not crops[k].get("thread")
                     and k not in DYE_CROPS][:1]
            if brew and sum(seeds[k] for k in brew) < room[below]:       # the plain crop fills what the few seeds leave
                most = max((k for k in can if crops[k].get("brews")), key=lambda k: (seeds[k], k))
                brew += [most] if most not in brew else []
            side = [k for k in fibre + other if k not in brew]
            cap_side = max(1, room[below] // 6)          # a fibre and a kitchen crop: a sixth each at most
            rows += _share(crops, brew + side, room[below], {k: min(seeds[k], cap_side) if k in side else seeds[k]
                                                              for k in brew + side})
        plan[season] = rows
    return plan


def thirsty(s: dict, cfg: dict) -> bool:
    """Drink short, or soon: the brewable crops get their plots before any other."""
    from planner_farms import drink_known_short
    from planner_farms_supply import brew_plants_low
    return drink_known_short(s, cfg) or bool(brew_plants_low(s, cfg))


def fields_target(s: dict, memory, cfg: dict, citizens: int) -> int:
    from planner_core import _traits
    from planner_farms import farm_target, thirsty_farm_extra
    want = farm_target(s, _traits(s) if isinstance(s.get("settings"), dict) else {}, citizens, cfg)
    return min(cfg["max_farm_tiles"], want + thirsty_farm_extra(s, memory, citizens, cfg, want)[0])


def _fallow(plots: list) -> int:
    return sum(1 for p in plots if not p.get("dead") and p.get("fallow") and _n(p.get("options")) > 0)


def fields_sig(s: dict, plots: list, rest: list) -> str:
    d = _d(s.get("date"))
    return f"{d.get('year')}-{_d(s.get('farms')).get('season')}:{sum(1 for p in plots if not p.get('dead'))}:{','.join(rest)}"


def fields_rule(s: dict, memory, cfg: dict, citizens: int, plots: list, proposals: list) -> bool:
    """The season's plan sent when the season, the plots or the crops at rest changed. True: the
    plan has the plots (sent now or standing); False: the old rule goes on."""
    if not conf(cfg, "stores_fields_on") or memory is None or not isinstance(s.get("stores_watch"), dict) \
            or not _d(s.get("stores_watch")).get("fields"):
        return False                                   # off, or an older bridge
    b, now = _read(memory), abs_tick(s)
    if _within(b.get("fields_failed"), now, conf(cfg, "stores_fields_fail_days")):
        return False
    target = fields_target(s, memory, cfg, citizens)
    plan = fields_plan(s, memory, cfg, citizens, plots, target)
    if not plan or not any(plan.values()) and not resting(s, b.get("rest"), cfg, citizens):
        return False
    rest, dry = resting(s, b.get("rest"), cfg, citizens), thirsty(s, cfg)
    sig, last = fields_sig(s, plots, rest), _d(b.get("fields"))
    first = sorted(k for k, c in _crops(s).items() if c.get("brews")) if dry else []
    # (0.110 r3) drink fell short since the plan was sent: the brewable crops go first now, not at its next turn
    if last.get("sig") == sig and not (first and last.get("first") is False and not _within(last.get("t"), now, 1)) and (_fallow(plots) <= _n(last.get("fallow"))
                                   or _within(last.get("t"), now, 1)) and \
            _within(last.get("t"), now, conf(cfg, "stores_fields_again_days")):
        return True
    names = {k: str(c.get("name") or k.lower()) for k, c in _crops(s).items()}
    here = plan[str(_d(s.get("farms")).get("season"))]
    proposals.append(Proposal(
        "stores_fields", {"type": "stores_fields", "plan": plan, "sig": sig, "rest": rest,
                          "under": sorted(k for k, c in _crops(s).items() if c.get("underground")),
                          "first": first},
        f"the season's fields for a target of {target} tiles: "
        + (", ".join(f"{names.get(k, k)} {n}" for k, n in here) or "none")
        + (f"; at rest with plenty in store: {', '.join(names.get(k, k) for k in rest[:4])}" if rest else "")
        + "; the spare plots lie fallow", 4))
    return True


def fields_stand(s: dict, memory, cfg: dict) -> bool:
    """(0.117) The season's plan has the plots: no other rule sows them. Four of the five grown-fort runs of the seventh game were sent the plan
    (plump helmets at rest) and, a day or two later, booze_variety's set_farm_crops, which put helmets back into 87 to 91 plot
    seasons, the fallow ones too, for the 9 to 12 days till the next plan."""
    if not conf(cfg, "stores_fields_on") or memory is None or getattr(memory, "farm_crops_player", False) \
            or not _d(s.get("stores_watch")).get("fields"):
        return False
    b = _read(memory)
    last = _d(b.get("fields"))                    # (a standing plan is sent again each stores_fields_again_days: an older one is none)
    return bool(last.get("sig")) and _within(last.get("t"), abs_tick(s), 2 * conf(cfg, "stores_fields_again_days")) and not _within(b.get("fields_failed"), abs_tick(s), conf(cfg, "stores_fields_fail_days"))


def lopsided(s: dict, cfg: dict) -> bool:
    """One drink over 60% of the store: some brews are asked for another plant before anyone minds."""
    if not conf(cfg, "stores_fields_on"):
        return False
    by = {k: _n(v) for k, v in _d(_d(s.get("supplies")).get("drink_by_kind")).items()}
    return bool(by) and max(by.values()) > 0.6 * sum(by.values())


# --- 3.7: the table ----------------------------------------------------------------------------

def table_target(s: dict, memory, cfg: dict) -> float:
    """The meals wanted, as the food rule counts them (the Stockpile slider and the winter's store too)."""
    from planner_core import _traits, winter_factor
    from planner_reserves import stock_factor
    from planner_newfields import meals_line
    from planner_table import winter_waived
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    stock = stock_factor(traits, cfg)
    return meals_line(s, cfg, _n(_d(s.get("dwarves")).get("total")) * cfg["meals_per_dwarf"]
                      * stock * (1.0 if winter_waived(s, cfg) else winter_factor(s, memory)), stock)


def table_mode(s: dict, memory, cfg: dict) -> str | None:
    """"feed" (short of meals: cook what there is), "good" (enough: good meals, or none), None: unread.
    Good from the target on; back to feed under stores_table_back of it."""
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    meals, pop = st.get("prepared_meals"), _n(_d(s.get("dwarves")).get("total"))
    if {"stocks", "supplies"} & _errors(s) or not isinstance(meals, int) or isinstance(meals, bool) or pop <= 0:
        return None
    servings = su.get("meal_servings")
    have = min(meals, servings) if isinstance(servings, int) and not isinstance(servings, bool) else meals
    line = table_target(s, memory, cfg) * (float(conf(cfg, "stores_table_back")) if _read(memory).get("table") == "good" else 1.0)
    return "good" if have >= line else "feed"


def worthy(s: dict) -> int:
    st = _d(s.get("stocks"))
    su = _d(s.get("supplies"))
    return sum(_n(st.get(k)) for k in WORTHY) + _n(su.get("flour")) + _n(_d(su.get("bush")).get("leaves"))      # (0.117) the bushes'


def table_plan(s: dict, memory, cfg: dict) -> dict | None:
    """What the kitchen, the dairy and the quern do now, decided once for the rules that each saw a part:
    {mode, worthy, plain, lavish, ban (keep drink and cheap food from the cooks), milk (draw more), cheese (n)}."""
    mode = table_mode(s, memory, cfg) if conf(cfg, "stores_table_on") else None
    if mode is None:
        return None
    have, milk = worthy(s), _n(_d(s.get("supplies")).get("milk"))
    rich = have >= conf(cfg, "stores_table_worthy")
    return {"mode": mode, "worthy": have, "plain": mode == "feed", "lavish": mode == "feed" or rich,
            "ban": mode == "good" and rich, "milk": milk < conf(cfg, "stores_table_milk"),
            "cheese": min(int(conf(cfg, "stores_table_cheese")), milk) if milk >= 5 else 0}


def _refused(a: dict, plan: dict, dry: bool = False) -> bool:
    from planner_core import MEAL_RECIPES
    r = a.get("recipe") if a.get("type") == "work_order" else None
    if r in MEAL_RECIPES:
        return not plan["lavish" if r == "prepare_lavish_meal" else "plain"]
    if r == "milk_creature":
        return not plan["milk"]
    if a.get("type") == "kitchen_drinks" and dry:       # (0.110 r3) drink is short: none of it goes into the pots
        return False
    return a.get("type") in ("kitchen_drinks", "kitchen_cheap") and a.get("ban") is True and not plan["ban"]


def table_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    """The kitchen's rules (food, needs_meal, meal_drink, meal_cheap, dairy, milking) held to the one plan."""
    plan = table_plan(s, ctx.memory, ctx.cfg)
    if plan is None:
        return
    from planner_newfields import drink_for_cups
    dry = thirsty(s, ctx.cfg) or drink_for_cups(s, ctx.memory, ctx.cfg)      # (0.115) under its target, not only at the last
    held = [p for p in proposals if _refused(p.action, plan, dry)]
    if held:
        proposals[:] = [p for p in proposals if not any(p is h for h in held)]
        if any(str(h.action.get("recipe")).endswith("_meal") for h in held):
            notes.append(f"the meals are at their target and {plan['worthy']} units of cheese, flour, meat and bush leaves are in "
                         "store: no more plain ones are cooked")
    cheese(s, ctx, proposals, plan["cheese"])


def cloth_lack(s: dict, cfg: dict, n: int) -> int:
    """Of n citizens without a piece of clothing, those cloth can help: a soldier whose uniform
    replaces clothes stays bare whatever is sewn (run200: 19 of 19, and no bag was made for them)."""
    if not conf(cfg, "stores_dress_on"):
        return n
    return max(0, n - _n(_d(_d(s.get("stores_watch")).get("dress")).get("bare")))


def cheese(s: dict, ctx, proposals: list, n: int) -> None:
    """An order for the milk in store, whatever cheese is kept (it keeps, and lifts every meal)."""
    from planner_type_work import herd_early
    if n < 1 or young_fort(s, ctx.cfg) and not herd_early(s, ctx.cfg, ctx.memory) or not _has_shop(_d(s.get("buildings")), "Farmers"):
        return
    milk = _n(_d(s.get("supplies")).get("milk"))
    for p in proposals:
        if p.action.get("recipe") == "make_cheese":
            p.action["amount"] = max(n, _n(p.action.get("amount")))
            return
    if queued(s, {"make_cheese"}) or "orders" in _errors(s):
        return
    proposals.append(Proposal("stores_cheese", {"type": "work_order", "recipe": "make_cheese", "amount": n},
                              f"{milk} milk waits in store: make {n} cheese (worth five times a plant in a meal)", 5, True))


# --- 3.6: clothes ----------------------------------------------------------------------------------

def dress_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    w = _d(_d(s.get("stores_watch")).get("dress"))
    due, back = _n(w.get("due")), _n(w.get("back"))
    if not conf(ctx.cfg, "stores_dress_on"):
        if _n(w.get("over")):
            proposals.append(Proposal("stores_dress", {"type": "stores_dress", "off": True},
                                      "uniforms go in place of clothes again (stores_dress_on is off)", 6))
        return
    if due + back <= 0:
        return
    words = []
    if due:
        words.append(f"{due} soldier(s) go bare: the uniform replaces their clothes and the fort has no piece of "
                     "armour for that place. They wear it over their own clothes")
    if back:
        words.append(f"{back} have their armour now: in place of clothes again")
    proposals.append(Proposal("stores_dress", {"type": "stores_dress"}, "; ".join(words), 4))


def spare_wanted(s: dict, cfg: dict) -> int:
    """Free pieces of each kind kept ahead of the next arrivals (0 while the fort is full, or its cap unread)."""
    if not conf(cfg, "stores_spare_on"):
        return 0
    cap, pop = _d(s.get("society")).get("pop_cap"), _n(_d(s.get("dwarves")).get("total"))
    if not isinstance(cap, int) or isinstance(cap, bool) or pop >= cap:
        return 0
    return int(conf(cfg, "stores_spare"))


# --- 3.6: bins ----------------------------------------------------------------------------------------

def bins_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    w = _d(_d(s.get("stores_watch")).get("bins"))
    if not conf(ctx.cfg, "stores_bins_on") or not isinstance(w.get("empty"), int):
        return
    if w["empty"] >= conf(ctx.cfg, "stores_bins_empty") and any(p.rule == "bins" for p in proposals):
        proposals[:] = [p for p in proposals if p.rule != "bins"]
        notes.append(f"{w['empty']} empty bins find no tile on the full piles: no more are made")


def bins_to_room(s: dict, cfg: dict) -> int:
    """(0.118y) Free tiles of the finished-goods piles that take a bin and have none, past the empty bins lying about; 0 while the
    workshops are not cluttered with goods (planner_industry's bins rule)."""
    if not conf(cfg, "stores_bins_on") or "stores_watch" in _errors(s) or cluttered(s, cfg) < conf(cfg, "stores_room_clutter"):
        return 0
    w = _d(s.get("stores_watch"))
    n = sum(max(0, min(_n(r.get("free")), _n(r.get("max_bins")) - _n(r.get("bins"))))
            for r in _l(_d(w.get("goods")).get("piles")) if isinstance(r, dict) and not r.get("only") and not r.get("far"))
    return max(0, n - _n(_d(w.get("bins")).get("empty")))


def bins_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    w = _d(_d(s.get("stores_watch")).get("bins"))
    if not conf(ctx.cfg, "stores_bins_on") or young_fort(s, ctx.cfg) or not _n(w.get("full")) or s.get("civ_alert") is True:
        return
    if _n(w.get("empty")) < 3 or _n(w.get("made")) >= 3 or _within(_read(ctx.memory).get("bins_failed"), abs_tick(s), 56):
        return
    proposals.append(Proposal("stores_bins", {"type": "stores_bin_pile"},
                              f"{w['full']} finished-goods pile(s) are full of single things with no tile left for a bin "
                              f"and {w['empty']} empty bins lie about: a small pile beside it, a bin a tile, for what is made from now on", 5))


# --- 3.6 (0.111): room for what is made ------------------------------------------------------------------

# things of a kind to a tile, as a bin or a barrel holds them (a guess on the low side: too much room does no harm)
PER_TILE = {"finished_goods": 5, "food": 8, "cloth": 5, "leather": 5, "gems": 10, "ammo": 5, "weapons": 3, "armor": 3}


def storage_rows(s: dict, cfg: dict) -> dict:
    """logistics.storage with its loose things sorted: clothing with the finished goods, what no citizen can walk to left
    out. As the bridge sent it while stores_room_on is off, or from an older bridge."""
    st = _d(_d(s.get("logistics")).get("storage"))
    if not conf(cfg, "stores_room_on") or "error" in st:
        return st
    out = {k: dict(r) if isinstance(r, dict) else r for k, r in st.items()}
    ar, fg = _d(out.get("armor")), _d(out.get("finished_goods"))
    if ar and fg:
        lie, shop, off = (_n(ar.get(k)) for k in ("clothes", "clothes_in_workshops", "clothes_cut_off"))
        ar["loose"] = max(0, _n(ar.get("loose")) - lie - shop)
        fg["loose"] = _n(fg.get("loose")) + max(0, lie - off) + shop
        if shop:
            ar["in_workshops"] = max(0, _n(ar.get("in_workshops")) - shop)
            fg["in_workshops"] = _n(fg.get("in_workshops")) + shop
    for r in out.values():
        if isinstance(r, dict) and _n(r.get("cut_off")):
            r["loose"] = max(0, _n(r.get("loose")) - _n(r.get("cut_off")))
    return out


def cluttered(s: dict, cfg: dict) -> int:
    """Finished goods, clothes among them, lying in the workshops."""
    return _n(_d(storage_rows(s, cfg).get("finished_goods")).get("in_workshops"))


def storage_piles(s: dict, cfg: dict, kinds: list, size: int) -> list:
    """The piles of a level for these full kinds: as many of each as its loose things fill, each kind one first."""
    kinds = kinds[:4]
    if not conf(cfg, "stores_room_on"):
        return kinds
    # (0.118c) no pile for finished goods anywhere: one with the first level, whatever it is dug for. Game 8's Garden fort and
    # War-hold dug theirs for wood alone, and the next came half a year later or not: cups drunk from only off a pile, goods in the shops
    fg = _d(storage_rows(s, cfg).get("finished_goods"))
    if kinds and "finished_goods" not in kinds and fg.get("tiles") == 0 and _n(fg.get("loose")):
        kinds = kinds[:3] + ["finished_goods"]
    st, tiles = storage_rows(s, cfg), max(9, size * size - 4)
    # (stone: one pile, its tiles have a cap of their own by Industriousness)
    want = {k: 1 if k == "stone" else min(int(conf(cfg, "stores_room_rooms")),
                   math.ceil(_n(_d(st.get(k)).get("loose")) / (tiles * PER_TILE.get(k, 1)))) for k in kinds}
    out = list(kinds)
    for turn in range(2, int(conf(cfg, "stores_room_rooms")) + 1):
        out += [k for k in kinds if want[k] >= turn][:max(0, int(conf(cfg, "stores_room_most")) - len(out))]
    return out


def full_share(s: dict, cfg: dict, kind: str, usual: float) -> float:
    """How full a kind's piles are when they count as full. The last tiles never fill (fort A, 25 Dec: 150 pieces of food
    in the kitchens with 202 of 234 tiles used, 270 goods in the workshops with 102 of 114): sooner while they wait."""
    if not conf(cfg, "stores_room_on"):
        return usual
    n = _d(_d(s.get("food_store")).get("items")).get("in_shops") if kind == "food" else None    # (the survey's own count has seeds in it)
    if n is None:
        n = _d(storage_rows(s, cfg).get(kind)).get("in_workshops")
    return min(usual, float(conf(cfg, "stores_room_share"))) if _n(n) >= conf(cfg, "stores_room_shop") else usual


def storage_gap(s: dict, cfg: dict) -> float:
    """Days between two levels for full piles."""
    gap = cfg["storage_gap_days"]
    if conf(cfg, "stores_room_on") and cluttered(s, cfg) >= conf(cfg, "stores_room_clutter"):
        gap *= float(conf(cfg, "stores_room_gap"))
    return gap


STOP_RULES = ("crafts", "idle", "export", "export_stock")


def stopped(s: dict, memory, cfg: dict) -> bool:
    if not conf(cfg, "stores_stop_on") or "logistics" in _errors(s):
        return False
    line = conf(cfg, "stores_stop_back" if _read(memory).get("stop") else "stores_stop_at")
    return (_n(_d(_d(_d(s.get("logistics")).get("storage")).get("finished_goods")).get("in_workshops")) >= line
            and _n(_d(s.get("trade")).get("goods")) >= conf(cfg, "stores_stop_goods"))


def stop_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    """No crafts for idle hands or for sale while those made fill the workshops (each more slows the shop)."""
    from planner_trade_wide import EXPORTS
    if not stopped(s, ctx.memory, ctx.cfg):
        return
    made = {"stone_crafts", "metal_crafts", "wood_crafts", "bone_crafts", *EXPORTS.values()}
    held = [p for p in proposals if p.rule in STOP_RULES and p.action.get("type") == "work_order"
            and p.action.get("recipe") in made]
    if held:
        proposals[:] = [p for p in proposals if not any(p is h for h in held)]
        n = _d(_d(_d(s.get("logistics")).get("storage")).get("finished_goods")).get("in_workshops")
        notes.append(f"{n} finished goods lie in the workshops: no more crafts to sell until they are stored or sold")


def sell_terms(s: dict, cfg: dict) -> dict:
    """The trade terms' part: which crafts go to the depot, and in what order."""
    return {"any_craft": True, "by_load": True} if conf(cfg, "stores_sell_on") else {}


# --- 3.6: the herd's grass --------------------------------------------------------------------------------

def _keeps_all(memory) -> bool:
    from quirks import has_rule
    return has_rule(getattr(memory, "culture", None), "no_slaughter")


def herd_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The bridge says how long each beast it may take has gone without a pasture (herd.days)."""
    from planner_core import player_rules
    so, wait = _d(s.get("society")), int(conf(ctx.cfg, "stores_herd_days"))
    due = [d for d in _l(_d(_d(s.get("stores_watch")).get("herd")).get("days")) if _n(d) >= wait]
    if (not conf(ctx.cfg, "stores_herd_on") or not due or not _n(so.get("grazers_unpastured")) or _keeps_all(ctx.memory)
            or not player_rules(s).get("pasture_animals") or s.get("civ_alert") is True
            or not _has_shop(_d(s.get("buildings")), "Butchers")):
        return
    if any(p.action.get("type") in ("make_pasture", "pasture", "slaughter_one") for p in proposals):
        return
    proposals.append(Proposal("stores_cull", {"type": "stores_cull", "days": wait},
                              f"{len(due)} spare grazing animal(s) have had no grass for {max(map(_n, due))} days and no "
                              "patch is left for them: the hungriest goes to the butcher before it starves", 5))


def off_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The whole feature off: the uniforms it laid over clothes go back."""
    if _n(_d(_d(s.get("stores_watch")).get("dress")).get("over")):
        dress_rule(s, ctx, proposals, notes)


# --- the feature's hooks ------------------------------------------------------------------------------------

def note_cycle(s: dict, memory, cfg: dict) -> None:
    b, now = book(memory), abs_tick(s)
    if not {"farms", "stocks"} & _errors(s) and _crops(s):
        b["rest"] = resting(s, b.get("rest"), cfg, max(1, _n(_d(s.get("dwarves")).get("total"))))
    mode = table_mode(s, memory, cfg)
    if mode:
        b["table"] = mode
    if "logistics" not in _errors(s):
        b["stop"] = stopped(s, memory, cfg)


def record(action: dict, reply: dict, memory, now: int) -> None:
    t, r = action.get("type"), _d(reply)
    if action.get("dry_run") or t not in ("stores_fields", "stores_bin_pile"):
        return
    b = book(memory)
    if t == "stores_fields":
        if r.get("ok") is True:
            b["fields"] = {"sig": action.get("sig"), "t": now, "fallow": _n(r.get("fallow")), "first": bool(action.get("first"))}
            b.pop("fields_failed", None)
        elif r.get("ok") is False:
            b["fields_failed"] = now
    elif r.get("ok") is False:
        b["bins_failed"] = now
