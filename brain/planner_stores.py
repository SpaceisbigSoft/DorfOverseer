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
    "stores_table_milk": 30,           # milk in store: no more is drawn
    "stores_table_cheese": 20,         # cheeses an order at most
    "stores_dress_on": True,
    "stores_spare_on": True,
    "stores_spare": 6,                 # free pieces of each kind kept for the next arrivals
    "stores_bins_on": True,
    "stores_bins_empty": 6,            # empty bins off the piles: no more are made
    "stores_herd_on": True,
    "stores_herd_days": 14,            # days a grazer waits for grass before the butcher has one
}
SEASONS = ("spring", "summer", "autumn", "winter")
WORTHY = ("cheese", "meat")
DYE_CROPS = {"MUSHROOM_CUP_DIMPLE", "ROOT_HIDE", "BUSH_SLIVER", "WEED_BLADE"}     # nobody eats or drinks them


def conf(cfg, k):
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
    """The plots, a "dead" one that holds a crop in some season counted alive (nothing is ever set
    on ground where nothing grows: those hold none)."""
    if cfg is None:
        from planner_core import PLANNER_CONFIG as cfg
    if not conf(cfg, "stores_sown_on"):
        return plots
    return [dict(p, dead=None, sown=True) if p.get("dead") and any(_l(p.get("crops"))) else p for p in plots]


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
    under = min(target, sum(_n(p.get("tiles")) for p in live if p.get("underground")))
    room = {True: under, False: min(max(0, cap - under), sum(_n(p.get("tiles")) for p in live if not p.get("underground")))}
    from planner_comfort import clothes_short
    cloth = _n(_d(s.get("stocks")).get("cloth"))
    fibre_due = cloth < citizens or bool(clothes_short(s, cfg))
    grown: dict = {}
    for p in live:
        i = SEASONS.index(now)
        c = (_l(p.get("crops")) + ["", "", "", ""])[i]
        if c:
            grown[c] = grown.get(c, 0) + _n(p.get("tiles"))
    seeds = {k: _n(c.get("seeds")) + grown.get(k, 0) for k, c in crops.items()}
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
    rest = resting(s, b.get("rest"), cfg, citizens)
    sig, last = fields_sig(s, plots, rest), _d(b.get("fields"))
    if last.get("sig") == sig and (_fallow(plots) <= _n(last.get("fallow"))
                                   or _within(last.get("t"), now, 1)) and \
            _within(last.get("t"), now, conf(cfg, "stores_fields_again_days")):
        return True
    names = {k: str(c.get("name") or k.lower()) for k, c in _crops(s).items()}
    here = plan[str(_d(s.get("farms")).get("season"))]
    proposals.append(Proposal(
        "stores_fields", {"type": "stores_fields", "plan": plan, "sig": sig},
        f"the season's fields for a target of {target} tiles: "
        + (", ".join(f"{names.get(k, k)} {n}" for k, n in here) or "none")
        + (f"; at rest with plenty in store: {', '.join(names.get(k, k) for k in rest[:4])}" if rest else "")
        + "; the spare plots lie fallow", 4))
    return True


def lopsided(s: dict, cfg: dict) -> bool:
    """One drink over 60% of the store: some brews are asked for another plant before anyone minds."""
    if not conf(cfg, "stores_fields_on"):
        return False
    by = {k: _n(v) for k, v in _d(_d(s.get("supplies")).get("drink_by_kind")).items()}
    return bool(by) and max(by.values()) > 0.6 * sum(by.values())


# --- 3.7: the table ----------------------------------------------------------------------------

def table_mode(s: dict, cfg: dict) -> str | None:
    """"feed" (under the target: cook what there is), "good" (over it: good meals, or none), None: unread."""
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    meals, pop = st.get("prepared_meals"), _n(_d(s.get("dwarves")).get("total"))
    if {"stocks", "supplies"} & _errors(s) or not isinstance(meals, int) or isinstance(meals, bool) or pop <= 0:
        return None
    servings = su.get("meal_servings")
    have = min(meals, servings) if isinstance(servings, int) and not isinstance(servings, bool) else meals
    return "feed" if have < pop * cfg["meals_per_dwarf"] else "good"


def worthy(s: dict) -> int:
    st = _d(s.get("stocks"))
    return sum(_n(st.get(k)) for k in WORTHY) + _n(_d(s.get("supplies")).get("flour"))


def table_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg = ctx.cfg
    mode = table_mode(s, cfg) if conf(cfg, "stores_table_on") else None
    if mode is None:
        return
    from planner_core import MEAL_RECIPES
    have, held = worthy(s), []
    milk = _n(_d(s.get("supplies")).get("milk"))
    for p in list(proposals):
        r = p.action.get("recipe") if p.action.get("type") == "work_order" else None
        if mode == "good" and r in MEAL_RECIPES and (r != "prepare_lavish_meal" or have < conf(cfg, "stores_table_worthy")):
            held.append(p)
        elif r == "milk_creature" and milk >= conf(cfg, "stores_table_milk"):
            held.append(p)
    if held:
        proposals[:] = [p for p in proposals if not any(p is h for h in held)]
        meals = [h for h in held if h.action.get("recipe") in MEAL_RECIPES]
        if meals:
            notes.append(f"the meals are at their target and {have} units of cheese, flour and meat are in store: "
                         "no more plain ones are cooked")
    cheese(s, ctx, proposals, milk)


def cheese(s: dict, ctx, proposals: list, milk: int) -> None:
    """An order for the milk in store, whatever cheese is kept (it keeps, and lifts every meal)."""
    if milk < 5 or young_fort(s, ctx.cfg) or not _has_shop(_d(s.get("buildings")), "Farmers"):
        return
    n = min(int(conf(ctx.cfg, "stores_table_cheese")), milk)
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


def bins_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    w = _d(_d(s.get("stores_watch")).get("bins"))
    if not conf(ctx.cfg, "stores_bins_on") or young_fort(s, ctx.cfg) or not _n(w.get("full")) or s.get("civ_alert") is True:
        return
    if _n(w.get("empty")) < 3 or _n(w.get("made")) >= 3 or _within(_read(ctx.memory).get("bins_failed"), abs_tick(s), 56):
        return
    proposals.append(Proposal("stores_bins", {"type": "stores_bin_pile"},
                              f"{w['full']} finished-goods pile(s) are full of single things with no tile left for a bin "
                              f"and {w['empty']} empty bins lie about: a small pile of bins that takes the goods out of them", 5))


# --- 3.6: the herd's grass --------------------------------------------------------------------------------

def _keeps_all(memory) -> bool:
    from quirks import has_rule
    return has_rule(getattr(memory, "culture", None), "no_slaughter")


def herd_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import player_rules
    since = _read(ctx.memory).get("bare_since")
    now, so = abs_tick(s), _d(s.get("society"))
    if (not conf(ctx.cfg, "stores_herd_on") or not _n(so.get("grazers_unpastured")) or not isinstance(since, int)
            or now - since < conf(ctx.cfg, "stores_herd_days") * TICKS_PER_DAY or _keeps_all(ctx.memory)
            or not player_rules(s).get("pasture_animals") or s.get("civ_alert") is True
            or not _has_shop(_d(s.get("buildings")), "Butchers")):
        return
    if any(p.action.get("type") in ("make_pasture", "pasture", "slaughter_one") for p in proposals):
        return
    proposals.append(Proposal("stores_cull", {"type": "stores_cull"},
                              f"{so['grazers_unpastured']} grazing animal(s) have had no grass for "
                              f"{(now - since) // TICKS_PER_DAY} days and no patch is left for them: the hungriest "
                              "goes to the butcher before it starves", 5))


# --- the feature's hooks ------------------------------------------------------------------------------------

def note_cycle(s: dict, memory, cfg: dict) -> None:
    b, now = book(memory), abs_tick(s)
    if not {"farms", "stocks"} & _errors(s) and _crops(s):
        b["rest"] = resting(s, b.get("rest"), cfg, max(1, _n(_d(s.get("dwarves")).get("total"))))
    so = _d(s.get("society"))
    if isinstance(so.get("grazers_unpastured"), int):
        if so["grazers_unpastured"] <= 0:
            b.pop("bare_since", None)
        elif not isinstance(b.get("bare_since"), int) or b["bare_since"] > now:
            b["bare_since"] = now


def record(action: dict, reply: dict, memory, now: int) -> None:
    t, r = action.get("type"), _d(reply)
    if action.get("dry_run") or t not in ("stores_fields", "stores_bin_pile"):
        return
    b = book(memory)
    if t == "stores_fields":
        if r.get("ok") is True:
            b["fields"] = {"sig": action.get("sig"), "t": now, "fallow": _n(r.get("fallow"))}
            b.pop("fields_failed", None)
        elif r.get("ok") is False:
            b["fields_failed"] = now
    elif r.get("ok") is False:
        b["bins_failed"] = now
