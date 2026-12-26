"""The upper ends of five sliders in a grown fort (0.111, 7.2): Greed, Outsiders, Craft, Trade focus, Noble deference.

Replayed over 38 reports each changed an action at +100 in 3 to 10 of them. Every deed here is what the slider's words in
the window say already, by an action the bridge has; each small, days apart, bounded, and only when the fort is grown, fed
and calm (planner_slider_shows.calm). Nothing is taken from anybody: goods, food and arms come first in every list.

  Greed      "hard bargains, gems hoarded"        a coffer in each office (two at +100); cut gems, gold and silver bought
                                                  for the hoard, last of all a caravan is asked for
  Outsiders  "guests, a bigger tavern"            seats for guests in the best tavern: 4 at +50, 8 at +100; one statue more made
  Craft      "fine materials, fine work"          libraries and guildhalls dressed up to 800 at +50, 1,600 at +100; statues of
                                                  the finest stone there is plenty of; gems set into goods a kind at
                                                  a time, not half of it (six stay for the moods); (0.112) gems set into the
                                                  fort's own furniture too: 20 to 85 cut gems lay in 20 of 23 grown forts
  Trade      "trade the surplus away"             wares of stone or wood to spare each month (twice at +100); twice the crafts an
                                                  agreement pays for; more given over the price, for better feelings
  Deference  "indulge them: every room"           a coffer in each noble's bedroom, a chair beside it at +100; one statue more made

  Mining     "deep: veins, exploring"             (0.112, from +100) a vein of ore or gems each week beside the levels being
                                                  dug: the Deep mine asked for one in 2 of 8 grown forts, all others' digging
                                                  went first. Up to the same store of ore and gems as before, and not over
                                                  `saga_vein_dig_per_miner` tiles waiting a miner

Off (`saga_deeds_on`): as 0.110. (`saga_veins_on`: Mining's alone; `saga_gems_on`: the gems in furniture.) ext["saga"]["set"]: {zone id: {what: how many put there}}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, _has_shop, abs_tick, queued, stone_short, zone_full_days
from util import int_or_none as _int

RULES = ("saga_hall", "saga_seat", "saga_coffer", "saga_wares", "saga_vein", "saga_gems")
CONFIG = {"saga_deeds_on": True, "saga_veins_on": True, "saga_gems_on": True, "saga_gems_cooldown_ticks": 14 * TICKS_PER_DAY,
          "saga_vein_dig_per_miner": 40, "saga_vein_tiles": 40,
          "saga_vein_cooldown_ticks": 7 * TICKS_PER_DAY, "saga_coffers_max": 8,
          "saga_hall_cooldown_ticks": 7 * TICKS_PER_DAY, "saga_seat_cooldown_ticks": 7 * TICKS_PER_DAY,
          "saga_coffer_cooldown_ticks": 7 * TICKS_PER_DAY, "saga_wares_cooldown_ticks": 28 * TICKS_PER_DAY,
          "saga_wares_stone": 60, "saga_wares_wood": 40,      # spare beyond what the fort keeps
          "saga_wares_unstored": 60}                          # so many goods still lying in the workshops: no more are made
FLUX = {"INORGANIC:" + x for x in ("DOLOMITE", "CHALK", "LIMESTONE", "MARBLE", "CALCITE")}    # steel's
FLUX_KEPT = 40


def _of(traits, k) -> float:
    v = _d(traits).get(k, 0)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def step(v: float) -> int:
    """0 under +50, 1 from there, 2 from +100."""
    return 0 if v < 50 else 1 if v < 100 else 2


def deeds_on(cfg) -> bool:
    return _d(cfg).get("saga_deeds_on") is True and _d(cfg).get("saga_sliders_on") is True


def more_statues(s: dict, traits: dict, cfg: dict) -> int:
    """How many more statues are kept ready for the temples, the tavern and the nobles' rooms."""
    if not deeds_on(cfg):
        return 0
    kinds = {_d(e).get("type") for e in _l(_d(s.get("locations")).get("list"))}
    inn = "INN_TAVERN" in kinds
    holy = 1 if "TEMPLE" in kinds and step(_of(traits, "piety")) and _of(traits, "craftsmanship") <= -50 else 0     # (else Craft's own one is there)
    return holy + (1 if inn and step(_of(traits, "outsiders")) else 0) + (1 if rooms_of(s, "bedroom", "office") and step(_of(traits, "deference")) else 0)


def on_the_way(s: dict, memory, now: int, cfg: dict) -> int:
    """Statues the report still counts as free though a room waits for them: a noble's, or one these rules placed in the last two days."""
    if not deeds_on(cfg):
        return 0
    rooms = [r for n in _l(_d(s.get("noble_demands")).get("nobles")) for r in _l(_d(n).get("rooms")) if isinstance(r, dict)]
    fired = _d(getattr(memory, "last_fired", None))
    lately = sum(1 for k in ("saga_shrine", "saga_tavern", "saga_hall") if _int(fired.get(k)) is not None and 0 <= now - fired[k] < 2 * TICKS_PER_DAY)
    return sum(_int(r.get("statues_pending")) or 0 for r in rooms) + lately


def finest(s: dict, traits: dict, cfg: dict) -> str | None:
    """The dearest stone the fort has plenty of (flux only past what steel needs), None: any will do."""
    if not deeds_on(cfg) or not step(_of(traits, "craftsmanship")):
        return None
    ok = [t for t in _l(s.get("stone_types")) if isinstance(t, dict) and str(t.get("token", "")).startswith("INORGANIC:")
          and (_int(t.get("value")) or 0) > 1 and (_int(t.get("count")) or 0) >= (FLUX_KEPT if t["token"] in FLUX else 10)]
    return max(ok, key=lambda t: (t["value"], t["count"]))["token"] if ok else None


def gems_set(cut: dict, traits: dict, cfg: dict) -> int:
    """Craft +50: the cut gems of one kind set into goods at a time (0: as before)."""
    if not deeds_on(cfg) or not step(_of(traits, "craftsmanship")):
        return 0
    n, total = _int(_d(cut).get("n")) or 0, _int(_d(cut).get("total")) or 0
    return max(0, min(10, n, total - 6))


def rooms_of(s: dict, *kinds) -> list:
    """The nobles' rooms of these kinds that already have what their office asks."""
    if "noble_demands" in _d(s.get("_errors")):
        return []
    out = {}
    for n in _l(_d(s.get("noble_demands")).get("nobles")):
        for r in _l(_d(n).get("rooms")):
            if isinstance(r, dict) and r.get("kind") in kinds and _int(r.get("zone_id")) is not None \
                    and _int(r.get("value")) is not None and r["value"] >= (_int(r.get("need")) or 0):
                out[r["zone_id"]] = r
    return [out[z] for z in sorted(out)]


def rule(s: dict, ctx, proposals: list, dress, place, due, spare: int, mine: dict) -> None:
    """Called by planner_slider_shows.rule in a calm, grown fort; `spare`: the free statues left."""
    cfg, t, now, book = ctx.cfg, ctx.traits, abs_tick(s), _d(mine.get("set"))
    if not deeds_on(cfg):
        return
    greed, guests, craft, trade, court = (_of(t, k) for k in ("greed", "outsiders", "craftsmanship", "trade", "deference"))

    def there(zone, what) -> int:
        return _int(_d(book.get(str(zone))).get(what)) or 0

    if step(craft) and spare > 0 and due("saga_hall"):
        top = 800 * step(craft)
        dress("saga_hall", "LIBRARY", "library", top, f"Craft {int(craft):+d}") \
            or dress("saga_hall", "GUILDHALL", "guildhall", top, f"Craft {int(craft):+d}")
    if step(guests) and "locations" not in _d(s.get("_errors")):
        inns = [e for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict) and e.get("type") == "INN_TAVERN"
                and _l(e.get("zones")) and not e.get("inactive")]
        # the best tavern first: the one the guests drink in
        inns.sort(key=lambda e: (-(_int(e.get("value")) or 0), e["zones"][0]))
        had = sum(there(e["zones"][0], "chair") for e in inns)
        e = next((e for e in inns if zone_full_days(ctx.memory, e["zones"][0], now) is None), None)
        if e and had < 4 * step(guests):
            place("saga_seat", e["zones"][0], "chair", f"Outsiders {int(guests):+d}: a seat more for guests in the tavern ({had + 1} of {4 * step(guests)})")
    if step(greed) or step(court):
        asked = [(r, "chest", step(greed), f"Greed {int(greed):+d}: a coffer in an office") for r in rooms_of(s, "office")]
        asked += [(r, "chest", min(1, step(court)), f"Noble deference {int(court):+d}: a coffer in a noble's bedroom") for r in rooms_of(s, "bedroom")]
        asked += [(r, "chair", step(court) - 1, f"Noble deference {int(court):+d}: a chair in a noble's bedroom") for r in rooms_of(s, "bedroom")]
        each: dict = {}
        for r, what, n, why in asked:
            z, kind = r["zone_id"], (r.get("kind"), what)
            each.setdefault(kind, sum(there(x["zone_id"], what) for x in rooms_of(s, r.get("kind"))))
            if there(z, what) < n and each[kind] < cfg["saga_coffers_max"] and zone_full_days(ctx.memory, z, now) is None:
                place("saga_coffer", z, what, why)
                break
    set_furniture(s, ctx, proposals)
    vein(s, ctx, proposals)
    if step(trade):
        w = wares(s, ctx.citizens, step(trade), cfg)
        if w:
            proposals.append(Proposal("saga_wares", {"type": "work_order", "recipe": w[0], "amount": w[1]},
                                      f"Trade focus {int(trade):+d}: {w[2]}: {w[1]} made into wares for the caravans", 7, True))


def set_furniture(s: dict, ctx, proposals: list) -> None:
    """Craft +50: cut gems nobody waits for set into the fort's furniture, a few of one kind, six always left for the moods."""
    from planner_core import mood_waits
    from planner_trade import keeps_treasures
    from planner_trade_city import sells_treasures
    cfg, craft = ctx.cfg, _of(ctx.traits, "craftsmanship")
    from planner_slider_ends import low
    giving = low(ctx.traits, "greed", cfg)                       # (0.118) "generous: sets gems into goods"
    much = max(step(craft), giving)
    who = f"Craft {int(craft):+d}" if step(craft) else f"Greed {int(_of(ctx.traits, 'greed')):+d}"
    cut = _d(_d(s.get("trade")).get("cut_gem"))
    gem, n, total = str(cut.get("token") or ""), _int(cut.get("n")) or 0, _int(cut.get("total")) or 0
    if (cfg.get("saga_gems_on") is not True or not much or not gem.startswith("INORGANIC:") or "trade" in _d(s.get("_errors"))
            or not _has_shop(_d(s.get("buildings")), "Jewelers") or queued(s, {"encrust_furniture"})
            or keeps_treasures(ctx.traits, ctx.memory) or sells_treasures(ctx.traits) or "cut_gem" in mood_waits(s)
            or any(p.action.get("recipe") == "encrust_goods" and p.action.get("material") == gem for p in proposals)):
        return
    other = sum(_int(_d(o).get("amount_left")) or 0 for o in _l(s.get("orders")) if _d(o).get("recipe") == "encrust_goods")
    same = sum(_int(_d(o).get("amount_left")) or 0 for o in _l(s.get("orders"))
               if _d(o).get("recipe") == "encrust_goods" and _d(o).get("material") in (gem, None))
    k = min(3 * much, n - same, total - other - 6)
    if k >= 2:
        proposals.append(Proposal("saga_gems", {"type": "work_order", "recipe": "encrust_furniture", "amount": k, "material": gem},
                                  f"{who}: {total} cut gems lie in store: {k} "
                                  f"{gem.split(':')[-1].lower().replace('_', ' ')} set into the fort's furniture", 7, True))


def vein(s: dict, ctx, proposals: list) -> None:
    """Mining +100: a vein beside the levels, not only when every level is dug."""
    from planner_core import mining_plan
    from planner_prospect import prospect_target
    cfg, mining, lab = ctx.cfg, _of(ctx.traits, "mining"), _d(s.get("labor"))
    miners = _int(lab.get("miners")) or 0
    from planner_slider_ends import low
    bold = mining < 100 and mining > -50 and low(ctx.traits, "caution", cfg)       # (0.118) not where it digs "only what it needs"
    if (cfg.get("saga_veins_on") is not True or mining < 100 and not bold or miners < 3 or {"labor", "industry"} & set(_d(s.get("_errors")))
            or not bold and not mining_plan(ctx.traits, cfg)["veins"] or (_int(lab.get("dig")) or 0) >= miners * cfg["saga_vein_dig_per_miner"]
            or any(p.action.get("type") in ("mine_ore", "explore_dig") for p in proposals)):
        return
    t = prospect_target(s, ctx.memory, cfg)
    if t:
        proposals.append(Proposal("saga_vein", {"type": "mine_ore", "metal": t[0], "count": cfg["saga_vein_tiles"], "prospect": True},
                                  (f"Caution {int(_of(ctx.traits, 'caution')):+d}" if bold else f"Mining {int(mining):+d}") + f": {t[1]}: a vein beside the levels being dug", 7))


def wares(s: dict, citizens: int, much: int, cfg: dict) -> tuple | None:
    """(recipe, how many, why) of what the fort has to spare, or None."""
    tr = _d(s.get("trade"))
    if not tr.get("depot") or "trade" in _d(s.get("_errors")) or not _has_shop(_d(s.get("buildings")), "Craftsdwarfs"):
        return None
    pile = _d(_d(_d(s.get("logistics")).get("storage")).get("finished_goods"))
    if (_int(pile.get("in_workshops")) or 0) >= cfg["saga_wares_unstored"] or (_int(tr.get("goods")) or 0) >= 2 * citizens * much:
        return None
    n, st, su = 5 * much, _d(s.get("stocks")), _d(s.get("stone_use"))
    stone, wood = _int(su.get("usable")), _int(st.get("wood"))
    if stone is not None and stone >= cfg["saga_wares_stone"] and not stone_short(s, n + 20) and not queued(s, {"stone_crafts"}):
        return "stone_crafts", n, f"{stone} boulders to spare"
    left = wood - round(citizens * cfg["wood_per_dwarf"]) if wood is not None else 0
    if left >= cfg["saga_wares_wood"] and not queued(s, {"wood_crafts"}):
        return "wood_crafts", n, f"{left} logs to spare"
    return None


# --- asked by the trade rules (planner_trade_wide.py) -------------------------------------------

def hoard_wants(s: dict, cfg: dict) -> list:
    """What a grasping fort buys when all it needs is bought: cut gems, gold, silver."""
    from planner_trade_city import sells_treasures
    traits = _d(_d(s.get("settings")).get("traits"))
    n = step(_of(traits, "greed")) if deeds_on(cfg) and not sells_treasures(traits) else 0       # (0.116: not bought back from what it sells)
    return [{"key": k, "count": 5 * n} for k in ("SMALLGEM", "BAR:GOLD", "BAR:SILVER")] if n else []


def trade_more(s: dict, cfg: dict) -> int:
    """Trade focus: 1, or 2 at +100 (the crafts an agreement pays for, a month)."""
    return max(1, step(_of(_d(_d(s.get("settings")).get("traits")), "trade"))) if deeds_on(cfg) else 1


def goodwill(traits, cfg: dict) -> float:
    """Trade focus: how much more may go over the price: half as much again at +100."""
    return 1 + 0.25 * step(_of(traits, "trade")) if deeds_on(cfg) else 1.0
