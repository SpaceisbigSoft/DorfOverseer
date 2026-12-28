"""(item5) Siege works and the field guard: ballistae at the gates, archers
behind fortifications, a squad out to a caravan under attack, dangerous
wild animals near the dwarves outside hunted.

The bridge's `siege` section (lua/ai-siege.lua report, daily, cached a day)
lists each gated surface entrance with its fortifications, the floor behind
them (`posts`), the natural walls beside it that could take more (`carve`:
smooth and thin, `smooth`: thin and rough, `dig`: 2-thick, its inner tile
dug first), the siege engines near it and a spot for a ballista
(`engine_spot`); the siege engines (`ai`: the AI's, by name or its record),
`built`/`planned` of the AI's, the parts and arrows (`ammo`), the dwarves
with the siege operating and siege engineering labours. Its `field_watch`
section (each pulse) lists the hostiles near a caravan's merchants
(`caravan`: dangers and hostile wild animals, distance to the nearest
merchant) and the hostile wild animals out under the sky near the dwarves
(`wild`: distance to the nearest dwarf outside and to any dwarf, `reach`:
DF's walk groups), each with fire_breather, great, flier, size.

The rules (_siege_rules), each behind its Rules switch:
  * siege_engines (Fortification or Engineering at `siege_slider` or more,
    `siege_min_citizens` citizens, no enemy in reach, no besieger on the
    map): a siege workshop (placed 5x5 near the gate: ai-layouts' workshop rooms are 3x3 shops'),
    then a ballista at each gated surface entrance
    with a spot (`siege_engines_max` at most, one more at Extreme), its
    parts ordered while one waits for them, ballista arrows (and their
    arrowheads, in a metal there are bars of) to `siege_ammo_per_engine` a
    built engine, and the siege operating labour to a dwarf an engine;
  * fortifications carved beside the gated surface entrances (smoothed
    first) when nothing is in reach and no besieger is on the map, for
    the archers (archer_posts: a fort
    with a crossbow squad or Fortification at `archer_post_slider`) or for
    the ballistae to shoot through (siege_engines, engines wanted);
    (0.105.54: or once a siege or a great beast has been seen, before the
    next: threat_seen);
  * archer_posts: in a siege (invaders on
    the map, none in reach of the dwarves yet) or (0.105.54) with a great
    beast held off outside the gates, the free crossbow squads with bolts are
    posted behind them (the gate guard takes the rest). Never while the AI
    hides (a great danger it doesn't fight: planner_army hiding), with a
    fire breather among the besiegers (fire passes fortifications), or at
    the Rules tab's "never";
  * caravan_guard: a hostile within `caravan_guard_tiles` of a merchant: a
    free squad with enough armed goes at it (one only, a squad already on
    it is enough); never a fire breather, never a great danger (unless the
    Rules tab says attack everything), never while evil weather is about
    (planner_weather: the squads would walk out into it), never at "never";
  * wildlife_hunts: a hostile wild animal (a large predator, one DF
    agitated, or (0.105.47) one at grips with a citizen: `attacking`) that
    can walk to the dwarves, within `wild_near_tiles` of a
    dwarf outside or `wild_reach_tiles` of any: a free squad goes at it,
    under the same rules as the caravan guard; a big one
    (`wild_big_size`) only for a squad that beats it alone at about even
    odds (0.105.54, planner_matchup.fight_bar; `wild_big_power` without rows);
  * the squads sent are not called back by "no more threats" while what
    they were sent at is still listed (the animals are no threat to the
    game, so _military_rules would call them back every cycle).
  * (R29 W2) invite_siege, the Rules' "Invite a siege (test)" (off by
    default; the Army tab, or logs/rules-request.json {"rules":
    {"invite_siege": true}}): on, one `invite_siege` action
    (lua/ai-siege.lua: DFHack's force queues DF's army event for a civ at
    war with the fort), never while enemies are already on the map or in a
    crisis; the bridge records it in the save (field_watch.invited) and
    turns the switch off, so it happens once per fort; a switch turned on
    again after that is turned off by the same action's refusal.
    (0.105.123) The civ by reach; an invitation waiting is looked at daily
    (the bridge watches 7 days for its army, then tries the next civ, 3 at
    most); one that ended with no army allows a new one by the switch. The
    siege's watch and its summary: planner_siege_watch.
Without a `siege` / `field_watch` section (an older bridge) nothing here
proposes or notes anything.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (PLANNER_CONFIG, RECIPE_SHOPS, TICKS_PER_DAY, Proposal, _best_metal, _has_shop, _traits,
                          abs_tick, can_fight, can_post, can_send, is_ranged, player_rules, queued, reachable_threats)

__all__ = ["siege_of", "field_of", "_siege_rules", "siege_lean", "engines_wanted", "SIEGE_CONFIG", "threat_seen",
           "beasts_outside", "_invite_rule"]

SIEGE_CONFIG = {
    "siege_slider": 50,                 # Fortification or Engineering at least this for siege engines
    "siege_min_citizens": 30,           # ...and a fort this big
    "siege_engines_max": 2,             # ballistae at most (one more at Extreme, slider 150+)
    "siege_ammo_per_engine": 10,        # ballista arrows kept for each built engine
    "siege_ammo_order_max": 10,         # ballista arrows in one order at most
    "siege_operators_per_engine": 1,    # dwarves with the siege operating labour per built engine
    "siege_operators_max": 3,
    "archer_post_slider": 50,           # Fortification for the posts without a crossbow squad
    "archer_fortify_tiles": 4,          # tiles smoothed or carved in one go
    "archer_post_fortifications": 3,    # fortifications wanted at an entrance
    "caravan_guard_tiles": 12,          # a hostile this near a merchant: the caravan is under attack
    "wild_near_tiles": 15,              # a hostile wild animal this near a dwarf outside is hunted
    "wild_reach_tiles": 25,             # ...or this near any dwarf it can walk to
    "wild_big_size": 200000,            # a body this big (a dwarf is ~6,000 as DF counts it) is hunted only by...
    # (0.105.48, K1) was 12, under every armed squad of both forts (filtered nothing): a 200,000
    # body scores ~20 (planner_military.threat_power), and squads go at fight_ratio (2) times that
    "wild_big_power": 40,               # ...a squad of this power (lua/ai-military squad_power)
    # cooldowns (select(): <rule>_cooldown_ticks)
    "siege_shop_cooldown_ticks": 7 * TICKS_PER_DAY,
    "siege_shop_room_on": True,         # (inbox2) no 5x5 of free floor in the fort: a workshops level's room dug for it
    "siege_engine_cooldown_ticks": 7 * TICKS_PER_DAY,
    "siege_parts_cooldown_ticks": 7 * TICKS_PER_DAY,
    "siege_ammo_cooldown_ticks": 7 * TICKS_PER_DAY,
    "siege_operator_cooldown_ticks": 14 * TICKS_PER_DAY,
    "fortify_post_cooldown_ticks": 3 * TICKS_PER_DAY,
    "fortify_tries": 3,                 # (0.109.1) so many asks with nothing changed (0: no end)...
    "fortify_rest_days": 84,            # ...and that entrance rests this long (planner_fortify)
    "archer_post_cooldown_ticks": 300,
    "caravan_guard_cooldown_ticks": 100,
    "wild_hunt_cooldown_ticks": 300,
    # (0.105.48, K16; A6 #16) a squad on a wild animal or a caravan's attacker
    # stays on it until it is this many times the distance above away, for
    # this long at most (it was recalled at the edge and sent again)
    "wild_keep_factor": 2.0,
    "wild_keep_ticks": TICKS_PER_DAY,
    "invite_siege_cooldown_ticks": TICKS_PER_DAY,     # (R29 W2) the test switch's action, a day apart at most
    "invite_beast_cooldown_ticks": TICKS_PER_DAY,     # (0.105.142) the beast test switch's action, a day apart at most
}
from planner_birds import CONFIG as _BIRDS  # noqa: E402  (0.109.1)
for _k, _v in {**SIEGE_CONFIG, **_BIRDS}.items():
    PLANNER_CONFIG.setdefault(_k, _v)
for _r, _shop in (("ballista_parts", "Siege"), ("catapult_parts", "Siege"), ("ballista_arrows", "Siege"),
                  ("ballista_arrowheads", "MetalsmithsForge")):
    RECIPE_SHOPS.setdefault(_r, _shop)


from planner_core import AGENDA_THEMES  # noqa: E402  (R29 W2)
AGENDA_THEMES.setdefault("invite_siege", "a siege invited to test the defence")
AGENDA_THEMES.setdefault("invite_beast", "a forgotten beast invited to test the cavern defence")


# (r6 c2) kept local: unlike util's helpers (SIEGE_CONFIG)
def _c(cfg: dict, k: str):
    return cfg.get(k, SIEGE_CONFIG[k])


from util import is_num as _num  # noqa: E402  (r6 c2) was a copy here


def _on(s: dict, k: str) -> bool:
    return _d(s.get("settings")).get(k) is not False


def siege_of(s: dict) -> dict:
    """The bridge's siege section; {} when absent or failed."""
    sg = _d(s.get("siege"))
    return {} if sg.get("error") or "siege" in _d(s.get("_errors")) else sg


def field_of(s: dict) -> dict:
    """The bridge's field_watch section; {} when absent or failed."""
    f = _d(s.get("field_watch"))
    return {} if f.get("error") or "field_watch" in _d(s.get("_errors")) else f


def siege_lean(s: dict) -> int:
    """The higher of Fortification and Engineering (effective, -200..200)."""
    t = _traits(s)
    return max(int(t.get("fortification", 0) or 0), int(t.get("engineering", 0) or 0))


def engines_wanted(lean: int, cfg: dict) -> int:
    if lean < _c(cfg, "siege_slider"):
        return 0
    return _c(cfg, "siege_engines_max") + (1 if lean >= 150 else 0)


def _besieged(s: dict) -> bool:
    """(fix3) Invaders on the map, outside the gates for now: no building at
    the walls then (the masons and engineers would be out among them)."""
    from planner_gates import gate_invaders
    return bool(gate_invaders(s))


def threat_seen(memory) -> bool:
    """(0.105.54, "fight back") A siege on the fort's record (culture
    history) or a great danger (beast, titan...) seen on the surface or in
    reach (memory.last_great_tick): the archers' fortifications are carved
    before the next one comes, crossbow squad or not."""
    if memory is None:
        return False
    if int(_d(getattr(memory, "culture", None)).get("sieges") or 0) > 0:
        return True
    return bool(getattr(memory, "last_great_tick", 0))


def beasts_outside(s: dict) -> list:
    """(0.105.54) Great dangers (a forgotten beast, a titan...) out on the
    surface that can't reach the dwarves now (held off by the gates): the
    crossbows shoot at them from behind the fortifications as at besiegers."""
    from planner_core import held_off_threats
    return [t for t in held_off_threats(s) if t.get("great_danger") and not t.get("invader")
            and t.get("layer") in (None, "surface", "upper_levels")]


def _entrances(sg: dict) -> list:
    return [e for e in _l(sg.get("entrances")) if isinstance(e, dict) and isinstance(e.get("id"), int)
            and not e.get("error") and e.get("sealed") and e.get("kind") != "cavern"]


def _squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]


def _weather(s: dict, cfg: dict) -> str:
    try:
        from planner_weather import weather_danger
        return weather_danger(s, cfg)
    except Exception:  # noqa: BLE001  (no weather word: nothing held)
        return ""


BALLISTA_PARTS = 3      # (0.110) DFHack 53.17 buildings.lua, siegeengine_input: quantity 3 (1 a ballista was ordered)


def _kinds(sg: dict) -> tuple[int, int]:
    """The AI's ballistae (planned, built): a bolt thrower takes other parts and the soldiers' bolts."""
    rows = [g for g in _l(sg.get("engines")) if isinstance(g, dict) and g.get("ai")]
    if not rows:
        return int(sg.get("planned") or 0), int(sg.get("built") or 0)
    mine = [g for g in rows if g.get("kind") in (None, "ballista")]
    return sum(1 for g in mine if not g.get("built")), sum(1 for g in mine if g.get("built"))


# --- siege engines --------------------------------------------------------------------------

def _engine_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    if not _on(s, "siege_engines"):
        return
    sg = siege_of(s)
    if not sg:
        return
    lean = siege_lean(s)
    want = engines_wanted(lean, cfg)
    citizens = int(_d(s.get("dwarves")).get("total") or 0)
    if want <= 0 or citizens < _c(cfg, "siege_min_citizens"):
        return
    if reachable_threats(s, _traits(s), cfg) or _besieged(s):
        return                          # building waits for quiet; the squads have the fight
    b = _d(s.get("buildings"))
    has_shop = _has_shop(b, "Siege") or int(sg.get("shops") or 0) > 0
    ents = _entrances(sg)
    held = None
    if not has_shop and ents:
        from planner_siege_search import siege_room_wanted, siege_search_held      # (item16) "still looking" in a row: backs off
        held = siege_search_held(memory, abs_tick(s), cfg)
        if held is not None:
            notes.append(f"siege_shop: no free 5x5 room found for a siege workshop after several searches; "
                         f"looked for again in {held} day(s)")
            open_ = _l(_d(s.get("projects")).get("open"))
            from planner_core_fort import _workshops_busy
            if "projects" not in _d(s.get("_errors")) and not _workshops_busy(open_) \
                    and siege_room_wanted(memory, abs_tick(s), cfg):
                proposals.append(Proposal("siege_shop", {"type": "start_project", "kind": "workshops", "shops": ["Siege"]},
                                          f"Fortification or Engineering at {lean}: no free 5x5 of floor in the fort for "
                                          "a siege workshop: a room on a workshops level for it", 6))
    if not has_shop and ents and held is None:
        from planner_siege_spot import shop_entrance      # (0.109.2) by the engines' gate, not the lowest stair
        by = shop_entrance(ents)
        proposals.append(Proposal("siege_shop", {"type": "place_siege_shop", "entrance_id": by["id"]},
                                  f"Fortification or Engineering at {lean}: a siege workshop for ballista parts and "
                                  f"arrows, by the gate at x{by.get('x')} y{by.get('y')} if there's room, "
                                  "else on free floor elsewhere in the fort (r2h7: a 5x5 room will do)", 6))
    ai = int(sg.get("ai_engines") or 0)
    if ai < want:
        spot = next((e for e in ents if not int(e.get("engines_near") or 0) and isinstance(e.get("engine_spot"), dict)),
                    None)
        if spot is not None:
            sp = spot["engine_spot"]
            proposals.append(Proposal("siege_engine", {"type": "place_siege_engine", "entrance_id": spot["id"],
                                                       "kind": "ballista"},
                                      f"Fortification or Engineering at {lean}: a ballista behind the entrance at "
                                      f"x{spot.get('x')} y{spot.get('y')} (at x{sp.get('x')} y{sp.get('y')}, facing "
                                      f"{str(sp.get('facing') or 'out').lower()}), {ai + 1} of {want}", 6))
        elif ents and not any(int(e.get("engines_near") or 0) for e in ents) and ai == 0:
            notes.append("siege engines wanted, but no gated entrance has fortifications with free roofed floor "
                         "behind them for a ballista yet (they are carved first)")
    ammo = _d(sg.get("ammo"))
    planned, built = _kinds(sg)
    # parts for the engines placed and waiting (buildingplan holds them for parts)
    if planned and has_shop:
        have = int(ammo.get("ballista_parts") or 0) + queued(s, {"ballista_parts"})
        want_parts = planned * BALLISTA_PARTS
        if have < want_parts:
            proposals.append(Proposal("siege_parts", {"type": "work_order", "recipe": "ballista_parts",
                                                      "amount": want_parts - have},
                                      f"{planned} ballista(e) placed wait for parts ({BALLISTA_PARTS} each): make "
                                      f"{want_parts - have} at the siege workshop", 5, True))
    if built and has_shop:
        target = built * _c(cfg, "siege_ammo_per_engine")
        arrows = int(ammo.get("siege_ammo") or 0) + queued(s, {"ballista_arrows"})
        if arrows < target:
            n = min(target - arrows, _c(cfg, "siege_ammo_order_max"))
            heads = int(ammo.get("arrowheads") or 0) + queued(s, {"ballista_arrowheads"})
            if heads < n:
                metal = _best_metal(s, n - heads)
                if metal and _has_shop(b, "MetalsmithsForge"):
                    proposals.append(Proposal("siege_ammo", {"type": "work_order", "recipe": "ballista_arrowheads",
                                                             "amount": n - heads, "material": metal},
                                              f"{built} ballista(e) and {arrows} arrows: {n - heads} arrowheads "
                                              f"of {metal.split(':')[-1].lower()} at the forge", 5, True))
                elif heads == 0:
                    notes.append(f"{built} ballista(e) with {arrows} arrows: arrowheads need metal bars and a forge "
                                 "(none to spare yet)")
            # (0.110) arrows of the heads that lie there: one only ordered is no material yet, and
            # DF cancels an order whose material is missing
            there = int(ammo.get("arrowheads") or 0)
            if there > 0:
                proposals.append(Proposal("siege_ammo", {"type": "work_order", "recipe": "ballista_arrows",
                                                         "amount": min(n, there)},
                                          f"{built} ballista(e) and {arrows} arrows (wanted {target}): "
                                          f"{min(n, there)} arrows at the siege workshop", 5, True))
    if built:
        ops = sg.get("operators")
        want_ops = min(built * _c(cfg, "siege_operators_per_engine"), _c(cfg, "siege_operators_max"))
        if isinstance(ops, int) and ops < want_ops:
            proposals.append(Proposal("siege_operator", {"type": "assign_labor", "job": "SIEGEOPERATE",
                                                         "count": want_ops - ops},
                                      f"{built} ballista(e) built and {ops} siege operator(s): the labour given to "
                                      f"{want_ops - ops} more", 5))


# --- fortifications and the archer posts ----------------------------------------------------

def _fortify_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """Fortifications beside the gated surface entrances, in quiet times: for
    the archers (Rules: archer_posts; a crossbow squad, or Fortification at
    archer_post_slider) or for the ballistae to shoot through (Rules:
    siege_engines, and engines wanted). One entrance a cycle."""
    ents = _entrances(siege_of(s))
    if not ents:
        return
    fort = int(_traits(s).get("fortification", 0) or 0)
    ranged = [q for q in _squads(s) if is_ranged(q)]
    # (0.105.54) a siege or a great beast seen: before the next one, whatever
    # the squads and the slider
    for_posts = _on(s, "archer_posts") and (bool(ranged) or fort >= _c(cfg, "archer_post_slider")
                                            or threat_seen(memory))
    for_engines = (_on(s, "siege_engines") and engines_wanted(siege_lean(s), cfg) > 0
                   and int(_d(s.get("dwarves")).get("total") or 0) >= _c(cfg, "siege_min_citizens"))
    if not (for_posts or for_engines) or reachable_threats(s, _traits(s), cfg) or _besieged(s):
        return
    from planner_core import abs_tick
    from planner_fortify import resting, step_of
    need = _c(cfg, "archer_post_fortifications")
    for e in ents:
        have = int(e.get("fortifications") or 0)
        if have >= need:
            continue
        step = step_of(e)
        if step is None:
            continue
        if resting(e, step, memory, cfg, abs_tick(s)):      # (0.109.1) three asks and nothing changed: the next one
            notes.append(f"the entrance at x{e.get('x')} y{e.get('y')}: its wall asked for again and again and "
                         f"nothing comes of it ({step}): left for a season")
            continue
        words = {"carve": "fortifications carved into the smoothed wall",
                 "smooth": "the thin wall smoothed (fortifications are carved into smooth rock)",
                 "dig": "the inner half of a 2-thick wall dug out from inside (the outer half takes the "
                        "fortifications)"}[step]
        who = "archers" if for_posts else "the ballistae"
        seen = (" (a siege or a great beast has come before: ready for the next)"
                if for_posts and not ranged and fort < _c(cfg, "archer_post_slider") else "")
        proposals.append(Proposal("fortify_post", {"type": "fortify_post", "entrance_id": e["id"],
                                                   "max": _c(cfg, "archer_fortify_tiles")},
                                  f"the entrance at x{e.get('x')} y{e.get('y')} has {have} fortification(s) for "
                                  f"{who} to shoot through: {words}{seen}", 6))
        return


def _post_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    if not _on(s, "archer_posts"):
        return
    ents = _entrances(siege_of(s))
    if not ents:
        return
    ranged = [q for q in _squads(s) if is_ranged(q)]
    # posting the crossbows in a siege, (0.105.54) or with a great beast
    # outside the shut gates: weakened from behind the fortifications while
    # the civilians shelter
    from planner_gates import gate_invaders
    inv = gate_invaders(s)
    beasts = beasts_outside(s)
    inv = inv + [t for t in beasts if t not in inv]
    if not inv or not ranged:
        return
    policy = player_rules(s)["attack_policy"]
    if policy == "never":
        return
    from planner_army import hiding
    if hiding(s, memory, cfg)[0]:
        notes.append("besiegers outside, but the AI hides from a danger it doesn't fight: the crossbows wait in "
                     "the shelter, not at the posts")
        return
    if policy != "all" and any(t.get("fire_breather") is True for t in inv):
        notes.append("a fire breather is among the besiegers: no archers at the fortifications (fire passes "
                     "through them)")
        return
    post = [e for e in ents if int(e.get("posts") or 0) > 0]
    if not post:
        return
    from planner_gates import main_gate
    mg = main_gate(s, memory)
    e = min(post, key=lambda x: (0 if mg and x.get("id") == mg.get("id") else 1, x["id"]))
    free = [q for q in ranged if can_post(q, cfg) and not q.get("ai_orders") and not (q.get("orders") or 0)]
    if not free:
        return
    # (0.105.54) a squad without bolts shoots nothing: the ones with bolts go
    # (the bolts rules set and make them for the others meanwhile)
    shooting = [q for q in free if _shoots(q)]
    if not shooting:
        notes.append(f"{len(inv)} enemy/enemies outside the gates, but the crossbow squads have no bolts yet: "
                     "none posted at the fortifications until bolts are handed out")
        return
    ids = [q["id"] for q in shooting][:6]
    who = (f"{len(inv)} besieger(s)" if not beasts else
           f"{', '.join(sorted({str(t.get('name') or 'a great beast') for t in beasts}))[:60]}"
           + (f" and {len(inv) - len(beasts)} besieger(s)" if len(inv) > len(beasts) else ""))
    proposals.append(Proposal("archer_post", {"type": "archer_post", "entrance_id": e["id"], "squads": ids},
                              f"{who} outside, none in reach yet: {len(ids)} crossbow squad(s) "
                              f"behind the fortifications at x{e.get('x')} y{e.get('y')}", 0))
    # the gate guard holds the gate with the others
    for p in list(proposals):
        if p.action.get("type") == "guard_gate":
            rest = [x for x in _l(p.action.get("squads")) if x not in ids]
            if not rest:
                proposals.remove(p)
            elif rest != _l(p.action.get("squads")):
                p.action = dict(p.action, squads=rest)


# --- squads sent out: the caravan and the wildlife ------------------------------------------

def _targeted(s: dict, proposals: list) -> set:
    out = set()
    for q in _squads(s):
        if q.get("ai_orders"):
            out |= {x for x in _l(q.get("kill_ids")) if isinstance(x, int)}
    for p in proposals:
        if p.action.get("type") == "squad_orders":
            out |= {x for x in _l(p.action.get("kill")) if isinstance(x, int)}
    return out


def _shoots(q: dict) -> bool:
    """A crossbow squad with bolts (the bridge's power.ranged: shooters with
    ammo); a bridge without the count: the crossbow uniform alone."""
    n = _d(q.get("power")).get("ranged")
    if isinstance(n, int) and not isinstance(n, bool):
        return n > 0
    return is_ranged(q)


def _free_squad(s: dict, cfg: dict, proposals: list, big: bool = False, shooters: bool = False, rows=None):
    free = _free_squads(s, cfg, proposals, big, shooters, rows)
    return free[0] if free else None


def _free_squads(s: dict, cfg: dict, proposals: list, big: bool = False, shooters: bool = False, rows=None) -> list:
    ordered = {p.action.get("squad_id") for p in proposals if p.action.get("type") in ("squad_orders", "archer_post",
                                                                                      "guard_gate")}
    for p in proposals:
        if p.action.get("type") in ("archer_post", "guard_gate", "shelter_squads"):
            ordered |= set(_l(p.action.get("squads")))
    ids = [r.get("id") for r in rows or ()]
    free = [q for q in _squads(s) if can_send(s, q, cfg, ids) and not q.get("ai_orders") and not (q.get("orders") or 0)
            and q["id"] not in ordered and not is_ranged(q)]
    free += [q for q in _squads(s) if can_send(s, q, cfg, ids) and not q.get("ai_orders") and not (q.get("orders") or 0)
             and q["id"] not in ordered and is_ranged(q)]       # crossbows after the melee squads
    free.sort(key=lambda q: not can_fight(q, cfg))      # (one that must gather its weapons first: the last)
    if big and rows:
        # (0.105.54) a big one: the squad that beats it alone at about even
        # odds (planner_matchup.fight_bar; was `wild_big_power`, set for 2x)
        # (0.119) ...at the owner's 1.25x where it is outside, as planner_holdfast judges the order: picked at even odds it was refused each time
        from planner_matchup import fight_bar, full_go, matchup
        bar = fight_bar(rows, cfg)["bar"] if any(r.get("inside") for r in rows) else full_go(rows, cfg)[0]
        free = [q for q in free if _num(_d(q.get("power")).get("power")) and matchup(rows, [q])[0] >= bar]
    elif big:
        free = [q for q in free if _num(_d(q.get("power")).get("power"))
                and _d(q.get("power"))["power"] >= _c(cfg, "wild_big_power")]
    if shooters:
        free = [q for q in free if _shoots(q)]
    return free


def _held(s: dict, cfg: dict, what: str, notes: list) -> bool:
    """Why no squad goes out now (noted): the Rules tab's never, the alarm up
    for something else, evil weather about."""
    if player_rules(s)["attack_policy"] == "never":
        return True
    w = _weather(s, cfg)
    if w:
        notes.append(f"{what}, but {w[:80]}: no squad walks out into it")
        return True
    return False


def _caravan_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    if not _on(s, "caravan_guard"):
        return []
    f = field_of(s)
    if not f or not int(f.get("merchants") or 0):
        return []
    lim = _c(cfg, "caravan_guard_tiles")
    rows = [r for r in _l(f.get("caravan")) if isinstance(r, dict) and isinstance(r.get("id"), int)
            and _num(r.get("distance")) and r["distance"] <= lim]
    if not rows:
        return []
    policy = player_rules(s)["attack_policy"]
    from planner_military import called_off_ids
    off = called_off_ids(s, memory)
    ok = [r for r in rows if r["id"] not in off and (policy == "all" or (not r.get("fire_breather") and not r.get("great")))]
    names = ", ".join(str(r.get("name") or "?") for r in rows[:3])
    if not ok:
        notes.append(f"{names} by the caravan: too dangerous to send a squad at (fire, or a great danger)")
        return []
    if _held(s, cfg, f"{names} by the caravan", notes):
        return []
    done = _targeted(s, proposals)
    new = [r["id"] for r in ok if r["id"] not in done]
    if not new:
        return [r["id"] for r in ok]
    q = _free_squad(s, cfg, proposals, rows=ok)
    if q is None:
        notes.append(f"{names} by the caravan and no squad with {cfg.get('min_squad_to_fight', 3)}+ armed free "
                     "to send")
        return [r["id"] for r in ok]
    proposals.append(Proposal("caravan_guard", {"type": "squad_orders", "squad_id": q["id"], "kill": new[:10]},
                              f"{names} within {lim} tiles of the caravan's merchants: send "
                              f"{q.get('name') or 'the squad'} to guard it", 1, guard=True))
    return [r["id"] for r in ok]


def _wild_threat_rows(s: dict, cfg: dict, have: set) -> list:
    """(0.105.48, K1) The wildlife among others_on_map.threats (planner_core.
    wildlife_threat: no alarm, no gates for them) that walks to the dwarves
    within `wild_reach_tiles` of one: in the caverns or inside, where the field
    watch (out under the sky) doesn't look. A flier only by the field watch
    (near dwarves outside)."""
    from planner_core import wildlife_threats
    lim = _c(cfg, "wild_reach_tiles")
    out = []
    for t in wildlife_threats(s, cfg):
        d = t.get("distance_to_nearest_dwarf")
        if (isinstance(t.get("id"), int) and t["id"] not in have and t.get("can_reach_dwarves") is True
                and not t.get("flier") and _num(d) and d <= lim):
            out.append({"id": t["id"], "name": t.get("name"), "size": t.get("size"), "distance": d,
                        "reach": True, "wild": True})
    return out


def _wild_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    if not _on(s, "wildlife_hunts"):
        return []
    import planner_birds
    f = field_of(s)
    near, reach_lim = _c(cfg, "wild_near_tiles"), _c(cfg, "wild_reach_tiles")
    rows = [r for r in _l(f.get("wild")) if isinstance(r, dict) and isinstance(r.get("id"), int)
            and r.get("reach") is True      # (fix3) on both: one that can't walk to them is no hunt
            and ((_num(r.get("distance_outside")) and r["distance_outside"] <= near)
                 or (_num(r.get("distance")) and r["distance"] <= reach_lim))]
    # (0.105.48, K1) a flier out under the sky (War-hold's falcon) has no reach
    # by DF's walk groups: near the dwarves outside, a crossbow squad goes
    rows += [r for r in _l(f.get("wild")) if isinstance(r, dict) and isinstance(r.get("id"), int)
             and r.get("flier") and r.get("reach") is not True and r not in rows
             and _num(r.get("distance_outside")) and r["distance_outside"] <= near]
    if isinstance(s.get("others_on_map"), dict):
        rows += _wild_threat_rows(s, cfg, {r["id"] for r in rows})
        rows += planner_birds.alarming(s, cfg, {r["id"] for r in rows})
    if not rows:
        return []
    policy = player_rules(s)["attack_policy"]
    ok = [r for r in rows if policy == "all" or not r.get("fire_breather")]
    names = ", ".join(str(r.get("name") or "?") for r in rows[:3])
    if not ok:
        notes.append(f"{names} near the dwarves outside: it breathes fire, no squad goes at it")
        return []
    # (0.105.51) a pack (planner_core.wild_pack): the free squads go only when
    # they beat it (the alarm is up for it: no sortie short of that, the
    # civilians in); with the alarm up for something else, the squads have that
    from planner_core import wild_pack
    wp = wild_pack(s, cfg)
    pack = set(wp["ids"]) if wp["danger"] else set()
    # (0.109.1) the birds are planner_birds' whatever the pack or the alarm for them: its own bar, its posts
    birds = [r for r in ok if planner_birds.on(cfg) and planner_birds.is_bird(r, cfg)]
    if pack and not wp["fight"] and pack & {r["id"] for r in ok}:
        if len(birds) < len(ok):
            notes.append(f"{wp['danger']}: no squad is sent at them")
        if not birds:
            return []
        ok = birds
    if s.get("civ_alert") and not (pack and pack & {r["id"] for r in ok}):
        if not birds or planner_birds.worse(s, memory, cfg):
            return []                   # the alarm is up for something else: the squads have that
        ok = birds
    if _held(s, cfg, f"{names} near the dwarves outside", notes):
        return []
    done = _targeted(s, proposals)
    new = [r for r in ok if r["id"] not in done]
    if not new:
        return [r["id"] for r in ok]
    # (0.109.1) the birds: strong crossbows, else a veteran melee squad where they strike (planner_birds)
    if planner_birds.on(cfg):
        birds = [r for r in new if planner_birds.is_bird(r, cfg)]
        if birds:
            taken = planner_birds.resting(s, memory)        # veterans take turns
            taken |= {i for p in proposals if p.action.get("type") in ("squad_station", "hunt_send")
                     for i in [p.action.get("squad_id"), *_l(p.action.get("squad_ids"))]}
            planner_birds.send(s, memory, cfg, proposals, notes, birds,
                               [q for q in _free_squads(s, cfg, proposals, rows=birds) if q["id"] not in taken])
            new = [r for r in new if r not in birds]
            names = ", ".join(str(r.get("name") or "?") for r in new[:3])
            if not new:
                return [r["id"] for r in ok]
    big = any(_num(r.get("size")) and r["size"] >= _c(cfg, "wild_big_size") for r in new)
    # (0.105.48, K1) never melee at a flier: crossbows with bolts, or nothing
    fliers = all(r.get("flier") for r in new)
    q = _free_squad(s, cfg, proposals, big=big, shooters=fliers, rows=new)
    if q is None:
        notes.append(f"{names} near the dwarves outside and no squad free to hunt "
                     + ("it (a flier: a crossbow squad with bolts only)" if fliers else
                        "so big a beast" if big else "it"))
        return [r["id"] for r in ok]
    if not fliers and not _shoots(q):         # (0.118) a flier beside the ground animals: not on a melee squad's list
        new = [r for r in new if not r.get("flier")]
        names = ", ".join(str(r.get("name") or "?") for r in new[:3])
    # (0.105.47, I7d 2e) one already at grips with a dwarf (the bridge's
    # `attacking`: C's giant coyote, E's giant chipmunks) goes first
    hit = [r for r in new if r.get("attacking")]
    what = "attacking a dwarf" if hit else "a dangerous wild animal"
    proposals.append(Proposal("wild_hunt", {"type": "squad_orders", "squad_id": q["id"],
                                            "kill": [r["id"] for r in hit + [r for r in new if r not in hit]][:10]},
                              f"{names} ({what}) near the dwarves at work outside: send "
                              f"{q.get('name') or 'the squad'} to kill it", 1 if hit else 2))
    return [r["id"] for r in ok]


def _kept_near(s: dict, cfg: dict) -> set:
    """(0.105.48, K16; A6 #16) The wild animals and the caravan's attackers
    still within `wild_keep_factor` times their rule's distance (the wildlife
    rule's ones out of its distance, or with an alarm up: no new squad, but
    the one on it isn't called back at the edge)."""
    k = float(_c(cfg, "wild_keep_factor"))
    near, reach_lim = _c(cfg, "wild_near_tiles") * k, _c(cfg, "wild_reach_tiles") * k
    car = _c(cfg, "caravan_guard_tiles") * k
    f = field_of(s)
    out = set()
    for r in _l(f.get("wild")):
        if isinstance(r, dict) and isinstance(r.get("id"), int) and (
                (_num(r.get("distance_outside")) and r["distance_outside"] <= near)
                or (_num(r.get("distance")) and r["distance"] <= reach_lim)):
            out.add(r["id"])
    for r in _l(f.get("caravan")):
        if isinstance(r, dict) and isinstance(r.get("id"), int) and _num(r.get("distance")) and r["distance"] <= car:
            out.add(r["id"])
    if isinstance(s.get("others_on_map"), dict):
        from planner_core import wildlife_threats
        for t in wildlife_threats(s, cfg):
            d = t.get("distance_to_nearest_dwarf")
            if isinstance(t.get("id"), int) and _num(d) and d <= reach_lim:
                out.add(t["id"])
    return out


def _keep_on(s: dict, guarded: set, proposals: list, notes: list, near: set | None = None,
             memory=None, cfg: dict | None = None) -> None:
    """A squad on a caravan's attacker or a wild animal still listed is not
    called back for "no more threats" (the game doesn't count an animal as a
    threat, so _military_rules would recall it every cycle). (0.105.48, K16)
    Nor one on such an animal just past the rules' distance (`near`:
    _kept_near) while its kill order is younger than `wild_keep_ticks`."""
    near = set(near or ()) - set(guarded)
    if not guarded and not near:
        return
    squads = {q["id"]: q for q in _squads(s)}
    from planner_holdfast import holdfast
    rec = _d(holdfast(memory).get("kill")) if memory is not None else {}
    now = abs_tick(s)
    limit = _c(cfg or {}, "wild_keep_ticks")
    kept = []
    for p in proposals:
        a = p.action
        q = squads.get(a.get("squad_id"))
        if not (p.rule == "squad_recall" and a.get("clear") and q is not None and "no more threats" in p.reason):
            continue
        kill = {x for x in _l(q.get("kill_ids")) if isinstance(x, int)}
        since = _d(rec.get(str(q["id"]))).get("since")
        young = not isinstance(since, int) or not isinstance(now, int) or 0 <= now - since < limit
        if kill & guarded or (kill & near and young):
            kept.append(p)
    for p in kept:
        proposals.remove(p)
    if kept:
        notes.append(f"{len(kept)} squad(s) stay on the caravan's attackers or the wild animals they were sent at")


def _invite_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(R29 W2) The Rules' "Invite a siege (test)": one army called by
    DFHack's force (the bridge keeps the record and turns the switch off).
    Waits while enemies are on the map or the fort is in a crisis.
    (0.105.123) An invitation waiting (field_watch.invited.state 'waiting')
    is looked at once a day, switch or no switch: the bridge looks for an
    army set out for the fort and, after 7 days with none, tries the next
    civ (3 at most). One that brought an army is the fort's one; one that
    ended with no army ('no_army') allows a new one when the switch is on;
    (0.105.127) so does one that came, once it is over (the switch is the player's yes)."""
    done = _d(field_of(s).get("invited"))
    state = done.get("state") if done.get("tick") is not None else None
    if state == "waiting":
        tries = [t for t in _l(done.get("tries")) if isinstance(t, dict)]
        civ = done.get("civ_name") or "no civ named"
        from planner_holdfast import holdfast
        mine = _d(holdfast(memory).get("invited")) if memory is not None else {}
        if mine.get("tick") == done.get("tick") and mine.get("came"):
            proposals.append(Proposal("invite_siege", {"type": "invite_siege", "came": True},
                                      f"the invited siege came (invaders seen since the invitation, {civ}): the "
                                      "bridge records it as the fort's one", 6))
            return
        proposals.append(Proposal("invite_siege", {"type": "invite_siege"},
                                  f"the invited siege waits on {civ} (civ {len(tries) or 1} of at most 3): the bridge "
                                  "looks for its army set out for the fort, and after 7 days with none tries the "
                                  "next civ", 6))
        return
    if _d(s.get("settings")).get("invite_siege") is not True:
        return
    from planner_core import held_off_threats
    if _besieged(s) or reachable_threats(s, _traits(s), cfg) or [t for t in held_off_threats(s) if t.get("invader")]:
        notes.append("Invite a siege (test) is on: it waits while enemies are already on the map")
        return
    if _d(getattr(memory, "crisis", None)).get("why") if memory is not None else False:
        notes.append("Invite a siege (test) is on: it waits until the crisis is over")
        return
    again = ""
    if done.get("tick") is not None and state != "no_army":   # (0.105.127) a test again, once the last one is over
        again = (f" (again: the last invited siege came, year {done.get('year')}, "
                 f"{done.get('civ_name') or 'no civ named'}; a bigger war party if no army comes)")
    elif state == "no_army":
        tried = [str(t.get("civ_name") or t.get("civ_id")) for t in _l(done.get("tries")) if isinstance(t, dict)]
        again = f" (again: the last invitation brought no army, tried {', '.join(tried) or 'no civ'})"
    proposals.append(Proposal("invite_siege", {"type": "invite_siege"},
                              "the Rules' \"Invite a siege (test)\" is on: DFHack's force calls one army of the "
                              f"nearest civ at war with the fort{again} (the switch then turns itself off)", 6))


def _invite_beast_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.105.142) The Rules' "Invite a forgotten beast (test)" (off by default;
    logs/rules-request.json {"rules": {"invite_beast": true}}): on, one
    `invite_beast` action: the bridge sets one of the world's forgotten beasts
    down in the cavern beyond the AI cavern way and turns the switch off.
    Waits while a great danger is already on the map or the fort is in a crisis."""
    if _d(s.get("settings")).get("invite_beast") is not True:
        return
    threats = _l(_d(s.get("others_on_map")).get("threats"))
    if [t for t in threats if isinstance(t, dict) and t.get("great_danger")]:
        notes.append("Invite a forgotten beast (test) is on: it waits while a great danger is already on the map")
        return
    if _d(getattr(memory, "crisis", None)).get("why") if memory is not None else False:
        notes.append("Invite a forgotten beast (test) is on: it waits until the crisis is over")
        return
    proposals.append(Proposal("invite_beast", {"type": "invite_beast"},
                              "the Rules' \"Invite a forgotten beast (test)\" is on: one of the world's forgotten "
                              "beasts is set down in the cavern beyond the AI cavern way (the switch then turns "
                              "itself off)", 6))


def _siege_rules(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    if not isinstance(s.get("settings"), dict):
        return
    _invite_rule(s, memory, cfg, proposals, notes)
    _invite_beast_rule(s, memory, cfg, proposals, notes)
    _engine_rule(s, memory, cfg, proposals, notes)
    _fortify_rule(s, memory, cfg, proposals, notes)
    _post_rule(s, memory, cfg, proposals, notes)
    guarded = set(_caravan_rule(s, memory, cfg, proposals, notes))
    guarded |= set(_wild_rule(s, memory, cfg, proposals, notes))
    _keep_on(s, guarded, proposals, notes, _kept_near(s, cfg), memory, cfg)
