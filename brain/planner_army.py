"""(0.105.0, round 2) An army that can fight.

Enemies are on in the new fort, and Teacheroar's live report (1 Nov) showed
an army that couldn't: 39 soldiers, 23 armed, 16 weapon places the game
left empty and "0 fillable" while 8 battle axes lay spare; nobody with a
shield though 4 lay spare; a crossbow squad with no quivers; bolts left at
the bowyer's; and when the AI hid from a titan the squads stood about
wherever they were. Here:

  * the gaps' reasons (the bridge's `weapon_gaps_why`, one per empty entry)
    are acted on: stale claims cleared, a material the fort hasn't got
    loosened, a shield entry for the metal squads while shields lie spare,
    the weapon the entries name ordered when there is none of it at all, and
    the player told what the AI can't mend (unreachable, forbidden);
  * quivers: a free one put on each crossbow soldier's place (the place's
    own quiver field: a quiver is not part of a uniform), leather ones made
    when there are too few;
  * bolts: a crossbow squad with no ammunition entry gets one;
  * hiding: the squads hold the civilian alert's shelter with the civilians
    while the AI hides from a great danger, and come out when the alert
    clears or the squads go to fight (Rules tab: "When hiding, squads
    wait in the shelter");
  * gates: an opening too wide to wall, or one refused for what stands in
    it, is cut where its open area leads down into the fort: a hatch on
    each stair down (lua/ai-gates.lua plan_cut), which the gate watcher
    locks like any other gate.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (AGENDA_THEMES, GEAR_WEAPONS, Proposal, all_clear, can_send, is_ranged, player_rules, queued,
                          reachable_threats, _has_shop)
from planner_shelter import plan_ready, squad_station_spot   # (0.105.45) the squads between the threat and the shelter

__all__ = ["fall_back", "_army_gear_rule", "_quiver_rule", "_bolts_rule", "_shelter_squads_rule", "_gate_cut_rule",
           "hiding", "danger_close", "_flask_rule", "WEAPON_RECIPES"]

AGENDA_THEMES.update({"gear_fix": "arm the soldiers", "quivers": "quivers for the crossbows",
                      "bolts": "bolts for the crossbows", "shelter_squads": "the squads stand between the threat and the civilians",
                      "gate_cut": "close the wide openings"})

# the weapon an entry names, and how the fort makes it
WEAPON_RECIPES = {"ITEM_WEAPON_AXE_BATTLE": "metal_battle_axe", "ITEM_WEAPON_SPEAR": "metal_spear",
                  "ITEM_WEAPON_MACE": "metal_mace", "ITEM_WEAPON_CROSSBOW": "wooden_crossbow"}

# reasons the AI mends itself (lua/ai-military.lua fix_gear_gaps)
FIXABLE = ("stale on a soldier's list", "wrong material", "fillable",
           # (0.105.2) forbidden or dumped weapons let go (none set to melt, none near enemies)
           "forbidden, dumped or to melt")


def _why(gear: dict) -> dict:
    return {k: int(v) for k, v in _d(gear.get("weapon_gaps_why")).items()
            if isinstance(v, int) and not isinstance(v, bool) and v > 0}


def _army_gear_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """The empty weapon entries, by the bridge's reasons; and the shields."""
    mil = _d(s.get("military"))
    g = _d(mil.get("gear"))
    rules_ = player_rules(s)
    if not rules_["make_gear"] or "error" in g or not int(g.get("on_duty") or g.get("soldiers") or 0):
        return
    why = _why(g)
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict)]
    sh = _d(g.get("shields"))
    spare_shields = int(_d(g.get("spare")).get("shields") or 0)
    metal_melee = [q for q in squads if "metal" in str(q.get("ai_uniform") or "").lower() and not is_ranged(q)
                   and (q.get("members") or 0) > 0]
    # (0.105.0 review) the places without a shield entry that add_shields mends
    # are the metal melee squads' only: a crossbow or player squad's don't count
    by_squad = sh.get("no_entry_squads")
    if isinstance(by_squad, dict):
        no_entry = sum(int(by_squad.get(str(q.get("id"))) or 0) for q in metal_melee)
    else:
        no_entry = int(sh.get("no_entry") or 0)          # (an older bridge: the fort's count)
    shields = bool(spare_shields > 0 and no_entry > 0 and metal_melee)
    # (0.109.3) "fillable" counts every empty place one free weapon fits: how many the hand-out
    # would really fill is its own dry run's number (weapon_gaps_fillable)
    empty = why.get("fillable", 0)
    from planner_gear_state import on
    exact = g.get("weapon_gaps_fillable")
    if empty and on(cfg, "gear_one_handout_on") and isinstance(exact, int) and not isinstance(exact, bool):
        why["fillable"] = min(empty, max(0, exact))
        if empty > why["fillable"]:
            notes.append(f"{empty - why['fillable']} soldier(s) without a weapon and no free one left for them "
                         "(those kept for the woodcutters or lying far out don't count): armed as new ones are made")
    fix = sum(why.get(k, 0) for k in FIXABLE)
    if fix or shields:
        bits = [f"{why[k]} {k}" for k in FIXABLE if why.get(k)]
        if shields:
            bits.append(f"{spare_shields} spare shields and no shield in the metal uniforms")
        proposals.append(Proposal("gear_fix", {"type": "fix_gear_gaps", "shields": shields},
                                  f"{int(g.get('weapon_gaps') or 0)} soldier place(s) without a weapon ("
                                  + "; ".join(bits) + "): mend the uniforms and hand the gear out", 3))
        # nothing to mend but the hand-out: not beside assign_weapons' own (planner_work_clash.one_handout)
        proposals[-1].only_handout = not shields and fix == why.get("fillable", 0)
    # an entry naming a weapon the fort has none of at all: make it
    wanted = {k: int(v) for k, v in _d(g.get("weapon_gaps_wanted")).items() if isinstance(v, int) and v > 0}
    bars = _d(g.get("bars"))
    for wid, n in sorted(wanted.items(), key=lambda x: -x[1]):
        recipe = WEAPON_RECIPES.get(wid)
        if not recipe or queued(s, {recipe}):
            continue
        n = min(n, cfg["max_gear_order"])
        if recipe == "wooden_crossbow":
            if int(g.get("crossbows_total") or 0) >= n:
                break               # (0.105.46, I3) the fort has them: handed out, not made again
            if _has_shop(s["buildings"], "Bowyers") and int(_d(s.get("stocks")).get("wood") or 0) >= n:
                proposals.append(Proposal("gear_fix_order", {"type": "work_order", "recipe": recipe, "amount": n},
                                          f"{n} crossbow place(s) and no crossbow to give: make {n} at the bowyer's",
                                          3, True))
            break
        metal = next((m for m in ("STEEL", "IRON", "BRONZE", "BISMUTH_BRONZE", "COPPER")
                      if (bars.get(m) or 0) >= n * 2), None)
        if metal and g.get("forges"):
            proposals.append(Proposal("gear_fix_order", {"type": "work_order", "recipe": recipe, "amount": n,
                                                          "material": f"INORGANIC:{metal}"},
                                      f"{n} soldier place(s) ask for {wid.split('_')[-1].lower()}s and the fort has "
                                      f"none: make {n} in {metal.lower().replace('_', ' ')}", 3, True))
        break
    if why.get("unreachable"):
        # (0.105.35) nothing waits for the player: weapons they can reach are
        # made for them (the AI's weapon, in the best metal with bars enough)
        n = min(why["unreachable"], cfg["max_gear_order"])
        recipe = GEAR_WEAPONS.get(rules_["gear_weapon"], "metal_battle_axe")
        metal = next((m for m in ("STEEL", "IRON", "BRONZE", "BISMUTH_BRONZE", "COPPER")
                      if (bars.get(m) or 0) >= n * 2), None)
        made = any(p.rule == "gear_fix_order" for p in proposals) or queued(s, {recipe})
        # (a weapon pile they can't reach would take every new one too: none
        # made once twice as many of the AI's weapon lie spare)
        from planner_military import WEAPON_IDS
        spare_ai = int(_d(g.get("spare_weapons")).get(WEAPON_IDS.get(rules_["gear_weapon"])) or 0)
        if spare_ai >= 2 * max(1, why["unreachable"]):
            notes.append(f"{why['unreachable']} soldier(s) can't get to the free weapons (behind a closed door "
                         f"or outside the gates) and {spare_ai} lie spare: no more made while that many lie "
                         "spare")
        elif metal and g.get("forges") and not made:
            proposals.append(Proposal("gear_fix_order", {"type": "work_order", "recipe": recipe, "amount": n,
                                                          "material": f"INORGANIC:{metal}"},
                                      f"{why['unreachable']} soldier(s) can't get to the free weapons (behind a "
                                      f"closed door or outside the gates): make {n} they can reach, in "
                                      f"{metal.lower().replace('_', ' ')}", 3, True))
        else:
            notes.append(f"{why['unreachable']} soldier(s) can't get to the free weapons (behind a closed door "
                         "or outside the gates): "
                         + ("new ones are on order" if made else "new ones are made once there is a forge and bars"))
    if why.get("forbidden, dumped or to melt"):
        notes.append(f"{why['forbidden, dumped or to melt']} weapon place(s) wait on weapons that are forbidden, "
                     "dumped or set to melt: the forbidden and dumped are let go when no enemy is near "
                     "(those set to melt go to the smelter; new ones are made in their place)")


def _quiver_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """A quiver on each crossbow soldier's place: free ones handed out, leather
    ones made (bridge 0.105.0: `ranged_places`, `quivers_assigned`, `quivers_free`)."""
    g = _d(_d(s.get("military")).get("gear"))
    if not isinstance(g.get("ranged_places"), int) or "error" in g:
        return
    need = g["ranged_places"] - int(g.get("quivers_assigned") or 0)
    # (i10) quivers set on a place but not on its list of items to carry:
    # never fetched (D and F, 24 Nov: none of 10 such carried, every listed
    # one carried); assign_quivers puts them on the list
    unlisted = g.get("quivers_unlisted")
    unlisted = unlisted if isinstance(unlisted, int) and not isinstance(unlisted, bool) and unlisted > 0 else 0
    free = int(g.get("quivers_free") or 0)
    if unlisted and not (need > 0 and free > 0):
        proposals.append(Proposal("quivers", {"type": "assign_quivers", "limit": min(10, unlisted)},
                                  f"{unlisted} crossbow soldier(s) given a quiver they never fetch (it isn't on "
                                  "their list of gear to carry): put it there", 3))
    if need <= 0:
        return
    if free > 0:
        proposals.append(Proposal("quivers", {"type": "assign_quivers", "limit": min(10, need + unlisted)},
                                  f"{need} crossbow soldier(s) without a quiver (they can't carry bolts) and "
                                  f"{free} free: give them one"
                                  + (f" ({unlisted} more given one they never fetch: put on their list)"
                                     if unlisted else ""), 3))
    short = need - free - queued(s, {"leather_quiver"})
    # the AI's own crossbow squad has its quivers ordered by the 0.100 rule
    # (planner_military _ranged_squad_rule): only a squad it doesn't cover
    ai_ranged = any(is_ranged(q) for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict))
    if short > 0 and player_rules(s)["make_gear"] and not ai_ranged:
        leather = int(_d(s.get("stocks")).get("leather") or 0)
        if leather > 0 and _has_shop(s["buildings"], "Leatherworks"):
            n = min(short, leather, cfg["max_quiver_order"])
            proposals.append(Proposal("quivers_order", {"type": "work_order", "recipe": "leather_quiver", "amount": n},
                                      f"{need} crossbow soldier(s) without a quiver, {free} free: make {n} of "
                                      "leather", 4, True))
        else:
            notes.append(f"{short} crossbow soldier(s) need a quiver: no leather or no leatherworks to make one")


def _flask_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.105.26) A waterskin or flask for each soldier: a squad set to carry
    water (carry_water, lua/ai-military.lua) fills nothing without one, and
    nothing made them (B: 28 soldiers died of thirst on the shelter order).
    Bridge: gear `flask_places` (soldiers), `flasks_assigned`, `flasks_free`
    (DF hands the free ones out itself). Leather waterskins at a leather
    works; with no leather, green glass vials at a glass furnace with sand."""
    g = _d(_d(s.get("military")).get("gear"))
    if not isinstance(g.get("flask_places"), int) or "error" in g or not player_rules(s)["make_gear"]:
        return
    short = (g["flask_places"] - int(g.get("flasks_assigned") or 0) - int(g.get("flasks_free") or 0)
             - queued(s, {"leather_waterskin", "glass_vial"}))
    if short <= 0:
        return
    b = s.get("buildings") or {}
    leather = int(_d(s.get("stocks")).get("leather") or 0)
    sup = _d(s.get("supplies"))
    bags, fuel = int(sup.get("sand_bags") or 0), int(sup.get("fuel") or 0)
    if _d(b.get("furnaces")).get("MagmaGlassFurnace"):      # (0.111 magma) it burns no charcoal
        fuel = max(fuel, bags)
    # (0.105.31 reserve fixes) leather kept for strange moods isn't spare:
    # glass vials whenever only the reserve (or less) is left, not only at 0
    from planner_mood_kit import kit_want      # (0.106) the mood kit's leather, else the old reserve
    keep = kit_want(s, cfg, "leather", int(cfg.get("reserve_leather") or 0)) \
        if isinstance(_d(s.get("stocks")).get("leather"), int) else 0
    spare = leather - keep
    if spare > 0 and _has_shop(b, "Leatherworks"):
        n = min(short, spare, cfg["max_quiver_order"])
        proposals.append(Proposal("flasks_order", {"type": "work_order", "recipe": "leather_waterskin", "amount": n},
                                  f"{short} soldier(s) without a waterskin or flask (they carry no water out): "
                                  f"make {n} of leather", 4, True))
    elif _has_shop(b, "GlassFurnace") and bags > 0 and fuel > 0:
        n = min(short, bags, fuel, cfg["max_quiver_order"])
        proposals.append(Proposal("flasks_order", {"type": "work_order", "recipe": "glass_vial", "amount": n},
                                  f"{short} soldier(s) without a waterskin or flask (they carry no water out) and "
                                  + ("no leather" if leather <= 0 else f"only the {leather} leather kept for strange moods")
                                  + f": make {n} glass vials", 4, True))
    else:
        notes.append(f"{short} soldier(s) without a waterskin or flask: no leather and leather works, nor glass "
                     "furnace with sand and fuel, to make one")


def war_stock_due(s: dict, memory, cfg: dict) -> str:
    """(item2) Why the crossbow squads keep a war reserve of bolts now ("" if
    not): a civilization at war with the fort, an enemy in reach or a siege
    (planner_war_hold._war_now), or a siege invitation open."""
    if not cfg.get("bolts_reserve_per_soldier"):
        return ""
    for c in _l(_d(s.get("world")).get("civs")):
        if isinstance(c, dict) and (c.get("relation") in ("TotalWar", "Skirmishing") or c.get("hostile")
                                    or c.get("at_war")):
            return f"at war with {c.get('name') or 'a civilization'}"
    try:
        from planner_war_hold import _war_now
        why = _war_now(s, memory, cfg)
        if why:
            return why
    except Exception:  # noqa: BLE001  (never stops the rule)
        pass
    try:
        from planner_siege_watch import _invited
        if _invited(s, memory):
            return "a siege invitation is open"
    except Exception:  # noqa: BLE001
        pass
    return ""


def _bolts_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """A squad with crossbows and no ammunition entry: bolts for it. (item2)
    At war, a combat-only reserve split off the squad's entry first, so the
    range's training doesn't shoot the war stock away."""
    war = None
    for q in _l(_d(s.get("military")).get("squads")):
        if not isinstance(q, dict) or q.get("id") is None or not (q.get("members") or 0):
            continue
        a = q.get("ammo")
        if isinstance(a, dict) and int(a.get("specs") or 0) == 0:
            proposals.append(Proposal("bolts", {"type": "squad_bolts", "squad_id": q["id"]},
                                      f"{q.get('name') or 'a crossbow squad'} has crossbows and no bolts set: "
                                      "bolts for combat and training", 3))
            return
        g = _d(_d(s.get("military")).get("gear"))
        # (item2) A, the War-hold (25 Nov): 10 crossbow soldiers at their range,
        # one entry for combat and training, the stock 125 -> 61 -> 19 -> 0 in
        # an hour while at war with the goblins. The bridge (squad_ammo
        # `reserve`, 0 when none) splits a combat-only entry off it.
        res = a.get("reserve") if isinstance(a, dict) else None
        if isinstance(res, int) and not isinstance(res, bool) and res == 0 and int(a.get("wanted") or 0) > 0:
            if war is None:
                war = war_stock_due(s, memory, cfg)
            n = int(q.get("members") or 0) * int(cfg.get("bolts_reserve_per_soldier") or 0)
            n = min(n, int(a.get("wanted") or 0) // 2)
            if war and n > 0:
                proposals.append(Proposal("bolts", {"type": "split_bolts", "squad_id": q["id"], "reserve": n},
                                          f"{war}: {q.get('name') or 'a crossbow squad'} keeps {n} of its "
                                          f"{a.get('wanted')} bolts for combat only (training at the range "
                                          "uses the rest up)", 3))
                return
        # (r2h4) DF hands bolts to an entry only when its equipment update
        # runs: 0 assigned in every crossbow squad of the 15-16 Nov run, with
        # 300-500 bolts in stock; the bridge (0.105.56+, `units`, gear
        # `bolts_free`) hands the free ones out itself (assign_bolts)
        free = g.get("bolts_free")
        if (isinstance(a, dict) and isinstance(a.get("units"), int) and isinstance(free, int)
                and not isinstance(free, bool)):
            short = int(a.get("wanted") or 0) - a["units"]
            # (0.109.2) a bolt or two "free" lie in a quiver or at a bench: 40 asks on 24 Dec, "no free bolts in a stockpile"
            if short > 0 and free >= min(short, int(cfg.get("bolts_handout_min") or 0)) and free > 0:
                proposals.append(Proposal("bolts", {"type": "assign_bolts", "limit": min(20, max(1, -(-short // 25)))},
                                          f"{q.get('name') or 'a crossbow squad'} has {a['units']} of the "
                                          f"{a.get('wanted')} bolts it asks for and {free} lie free: hand them out "
                                          "(DF doesn't by itself)", 3))
                return
            continue
        if (isinstance(a, dict) and int(a.get("wanted") or 0) > 0 and int(a.get("assigned") or 0) == 0
                and int(g.get("bolts") or 0) > 0):
            notes.append(f"{q.get('name') or 'a crossbow squad'} has bolts set but none handed out yet "
                         "(they must lie in a stockpile, not a workshop)")


def hiding(s: dict, memory, cfg: dict) -> tuple[bool, list]:
    """(hide, targets): the AI hides when great dangers can reach the dwarves,
    the squads aren't sent at them (fight or hide), and nothing else in reach
    is theirs to fight. Read the same way as _military_rules does."""
    from planner_matchup import fight_judged     # (r9, audit A6 #13) asks, writes no memory
    rules_ = player_rules(s)
    traits = _d(_d(s.get("settings")).get("traits"))
    threats = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    reach = [i for i in reachable_threats(s, traits, cfg) if i in threats]
    if reach and s.get("civ_alert") is False:            # (0.119 n5) shut in, life goes on: the squads don't hide from it alone
        from planner_alarm_walled import walled_ids
        shut = walled_ids(s, cfg)
        reach = [i for i in reach if i not in shut]
    if not reach:
        return False, []
    # (r1g5) the long alarm's all-out attack (planner_war_hold.unfought): no hiding from it
    from planner_war_hold import unfought
    uf = unfought(s, memory, cfg, reach)
    if uf.get("mode") == "fight":
        return False, list(uf.get("ids") or [])
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)]
    able = [q for q in squads if can_send(s, q, cfg, reach)]
    policy = rules_["attack_policy"]
    if policy == "all":
        # (0.105.48, K16) a fight called off for its losses is off under `all`
        # too (_military_rules): with nothing else to fight, the dwarves hide
        from planner_military import called_off_ids
        off = called_off_ids(s, memory)
        # (0.107.3) nor is a great danger past the squads fought under it since 0.105.137 (_military_rules):
        # read here as fought, the squads neither went nor held the choke (all six forts are on `all`)
        from planner_inside_beast import safety_cuts
        fire, cloud, g_in = safety_cuts(s, cfg, memory, threats, reach, policy)
        great = [i for i in reach if threats[i].get("great_danger") and i not in fire and i not in cloud and i not in off]
        fight = fight_judged(s, memory, cfg, [threats[i] for i in great], able, inside=set(great) <= g_in)[0] if great else False
        targets = [i for i in reach if i not in off and i not in fire and i not in cloud
                   and (not threats[i].get("great_danger") or fight)]
        return any(threats[i].get("great_danger") or i in fire for i in reach if i not in targets) and not targets, targets
    # (0.105.40b) a fire breather is hidden from like an unfought great danger
    # (0.105.54 merge) and any beast melee can't close on (fire, gas, dust,
    # webs: planner_matchup.melee_bar), as the military rules judge it
    from planner_matchup import melee_bar
    fire = {i for i in reach if threats[i].get("fire_breather") is True
            or (threats[i].get("great_danger") and melee_bar(threats[i]))}
    great = [i for i in reach if threats[i].get("great_danger") and i not in fire]
    if policy == "never":
        # (R32 c, the player) never attack is no sortie outside: one inside the
        # walls is the squads' (a great one only when they are strong enough)
        from planner_great_hold import great_inside
        ins = great_inside(s, [threats[i] for i in reach])
        g_in = [i for i in great if i in ins]
        fight = fight_judged(s, memory, cfg, [threats[i] for i in g_in], able)[0] if g_in else False
        targets = [i for i in reach if i in ins and i not in fire
                   and (not threats[i].get("great_danger") or fight)]
        return (bool(great) or bool(fire)) and not targets, targets
    fight = fight_judged(s, memory, cfg, [threats[i] for i in great], able)[0] if great else False
    targets = [i for i in reach if i not in fire and (not threats[i].get("great_danger") or fight)]
    return ((bool(great) and not fight) or bool(fire)) and not targets, targets


def hold_words(s: dict, memory, cfg: dict) -> str:
    """(R32 c) "too strong to go out at (N against M, Kx needed): the squads
    hold the choke" for the great dangers in reach the squads aren't sent
    at, with the numbers the military rules judge by (fight_or_hide, the
    recall's too); "" when there is no such verdict."""
    try:
        from planner_matchup import fight_judged, melee_bar
        from planner_great_hold import great_inside, too_strong_words
        traits = _d(_d(s.get("settings")).get("traits"))
        threats = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
        reach = [i for i in reachable_threats(s, traits, cfg) if i in threats]
        great = [i for i in reach if threats[i].get("great_danger") and threats[i].get("fire_breather") is not True
                 and not melee_bar(threats[i])]
        if player_rules(s).get("attack_policy") == "never":
            ins = great_inside(s, [threats[i] for i in great])
            great = [i for i in great if i in ins]
        if not great:
            return ""
        able = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and can_send(s, q, cfg, reach)]
        info: dict = {}
        fight = fight_judged(s, memory, cfg, [threats[i] for i in great], able, info=info)[0]
        return "" if fight else too_strong_words(info)
    except Exception:  # noqa: BLE001  (the words only)
        return ""


def fall_back(s: dict, cfg: dict, ids: list, why: str, proposals: list | None = None) -> list:
    """(0.105.48, K16) Squads called back from a fight they can't win: to the
    station between the danger and the civilians' shelter (the shelter plan)
    when there is one, else into the shelter while the alarm is up (Rules:
    squads_shelter; never the civilians' shelter when a plan is made), else
    simply recalled. The Proposals (rule squad_recall, priority 0)."""
    ids = [i for i in dict.fromkeys(ids) if i is not None]
    if not ids:
        return []
    if plan_ready(s):
        spot = squad_station_spot(s, cfg, proposals)
        if spot:
            at = {"x": spot["x"], "y": spot["y"], "z": spot["z"]}
            return [Proposal("squad_recall", {"type": "shelter_squads", "squads": ids, "station": at},
                             f"{why}: back to the post at x{at['x']} y{at['y']} z{at['z']} ({spot.get('why')})", 0)]
    elif player_rules(s).get("squads_shelter", True) and s.get("civ_alert") is True:
        return [Proposal("squad_recall", {"type": "shelter_squads", "squads": ids},
                         f"{why}: back into the shelter", 0)]
    return [Proposal("squad_recall", {"type": "squad_orders", "squad_id": i, "clear": True}, f"{why}: called back", 0)
            for i in ids]


def danger_close(s: dict, cfg: dict) -> bool:
    """(0.105.26) A great danger or a besieger within shelter_hold_tiles of
    the nearest dwarf (the bridge's distance_to_nearest_dwarf: x/y, a level
    counting 3). One whose distance isn't known counts when it can reach."""
    lim = cfg.get("shelter_hold_tiles", 20)
    for t in _l(_d(s.get("others_on_map")).get("threats")):
        if not isinstance(t, dict) or not (t.get("great_danger") or t.get("invader")):
            continue
        d = t.get("distance_to_nearest_dwarf")
        if isinstance(d, (int, float)) and not isinstance(d, bool):
            if d <= lim:
                return True
        elif t.get("can_reach_dwarves"):
            return True
    return False


def _shelter_squads_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """While the AI hides, the squads hold the civilian alert's shelter
    (lua/ai-military.lua shelter); out again when the alert clears or the
    squads are sent to fight."""
    from planner_core import abs_tick, TICKS_PER_DAY
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    hide, targets = hiding(s, memory, cfg)
    inside = [q for q in squads if q.get("sheltering")]
    # (0.105.22) a squad holds the shelter shelter_max_days at most, then
    # shelter_rest_days off to eat and drink: B (4 Nov) kept 7 squads on the
    # shelter order about two game years; 28 soldiers died of thirst where
    # they had killed the titan, 44 of the 49 hungry or parched were soldiers
    now = abs_tick(s)
    since = getattr(memory, "shelter_since", None) if memory is not None else None
    since = _d(since)
    rest = getattr(memory, "shelter_rest", None) if memory is not None else None
    rest = _d(rest)
    for q in inside:
        since.setdefault(str(q["id"]), now)
    for k in [k for k in since if k not in {str(q["id"]) for q in inside}]:
        del since[k]
    for k in [k for k, t in rest.items() if not isinstance(t, int) or t <= now]:
        del rest[k]
    if memory is not None:
        memory.shelter_since, memory.shelter_rest = since, rest
    # (0.105.26) ...but not mid-siege: the timer counts only while no great
    # danger or besieger is close (it let the squads out under the titan)
    close = danger_close(s, cfg)
    # (0.105.47, R2 item 7) C (titan inside, 20 recalls in 2 hours, the
    # shelter emptied): while the danger lasts a squad out to eat is back as
    # soon as it is fed, and the squads go out one at a time (planner_holdfast)
    from planner_holdfast import rest_done, rest_turn
    turns = bool(close or hide)
    if turns:
        back = rest_done(rest, squads, now, cfg)
        if back:
            notes.append(f"{len(back)} squad(s) fed and watered: back to the post now, not after "
                         f"{cfg['shelter_rest_days']} days")
    long_in = [] if close else [q for q in inside
                                if now - since.get(str(q["id"]), now) >= cfg["shelter_max_days"] * TICKS_PER_DAY]
    if turns:
        long_in = [q for q in long_in if not rest_turn(rest, now, q["id"])][:1]
    # (0.119 n6) dry_gate, 29 Dec: the store empty, six squads gathering to go out at the titan (planner_lastout), and five seconds
    # later all six sent off to eat for two days, their third day in the shelter being over: nobody went, and there is nothing to eat
    from planner_lastout import targets as going_out
    if going_out(memory):
        long_in, inside = [], []
    for q in long_in:
        proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"{q.get('name') or 'the squad'} has held the shelter {cfg['shelter_max_days']} "
                                  f"days: out for {cfg['shelter_rest_days']} to eat and drink", 1))
        rest[str(q["id"])] = now + cfg["shelter_rest_days"] * TICKS_PER_DAY
    # (0.105.24) a sheltered squad whose soldiers are thirsty or hungry (the
    # bridge's `parched`, ai-military members_state) is let out at once, as
    # the hospital burrow lets its thirsty out (0.105.22), and rests
    for q in inside:
        if q in long_in or not int(q.get("parched") or 0):
            continue
        if turns and rest_turn(rest, now, q["id"]):
            notes.append(f"{q['parched']} soldier(s) of {q.get('name') or 'the squad'} are thirsty or hungry: it "
                         "goes out to eat when the squad out now is back (one at a time while the danger lasts)")
            continue
        proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"{q['parched']} soldier(s) of {q.get('name') or 'the squad'} in the shelter are "
                                  f"thirsty or hungry: out for {cfg['shelter_rest_days']} days to eat and drink", 1))
        rest[str(q["id"])] = now + cfg["shelter_rest_days"] * TICKS_PER_DAY
    # (0.105.26) a gate lost while the alarm is on: the shelter made again
    # over the fort as it is now (away from the entrance now open)
    stale = _d(s.get("military")).get("shelter_stale")
    if s.get("civ_alert") and isinstance(stale, int) and stale > 0:
        proposals.append(Proposal("shelter_refresh", {"type": "refresh_shelter"},
                                  f"{stale} entrance(s) shut when the shelter was made are open now (a gate lost): "
                                  "the shelter is made again away from them", 0))
    if hide:
        # (0.107.3) not the squads after a werebeast loose inside: called in here and sent back at it, a cycle each
        from planner_military_weres import live_kills, were_ids
        beasts = were_ids(s)
        if beasts:
            squads = [q for q in squads if not beasts & set(live_kills(s, q))]
        if not player_rules(s).get("squads_shelter", True):
            return
        if s.get("civ_alert_ready") is not True and not s.get("civ_alert"):
            return                       # no shelter burrow yet (the alarm rule sets one up)
        # (0.105.45) F (27 Galena y257): a hill titan killed 42 in the shelter where
        # the civilians and two squads waited together. With the shelter plan
        # (planner_shelter) the squads stand between: at a choke on the threat's
        # walk to the shelter, else the barracks; never in the civilians' shelter
        if plan_ready(s):
            from planner_military_few import in_hand, is_bare      # (0.109 clash) one with no weapon shelters: bare_in's
            spot = squad_station_spot(s, cfg, proposals)
            ready = [q for q in squads if (q.get("members") or 0) > 0 and not is_bare(q, cfg)
                     and str(q["id"]) not in rest and not int(q.get("parched") or 0)
                     and not (q.get("orders") or 0) > int(q.get("ai_orders") or 0)]
            from planner_beast_strike import striking      # (0.113) the wave on the beast stays on it
            ready = [q for q in ready if not striking(q, memory, cfg)]
            # (0.112) a beast no melee may face: away from the choke its breath fills, but for the crossbows that match it
            from planner_breath_post import breath_archers, breath_rows
            breath = breath_rows(s, cfg)
            if breath:
                shoot = breath_archers(s, memory, cfg, breath, ready)
                front = squad_station_spot(s, cfg, proposals, archers=True) if shoot else None
                if front:
                    ready = [q for q in ready if q["id"] not in shoot]      # (_no_melee_beasts posts them there)
                gone = [q for q in ready if not spot and q.get("stationed")]
                proposals.extend(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"{q.get('name') or 'the squad'} leaves its post: no melee squad waits where "
                                          "the beast's breath reaches", 0) for q in gone)
            if spot:
                at = {"x": spot["x"], "y": spot["y"], "z": spot["z"]}
                if spot.get("drink") is False:
                    # (0.105.47) said: the station order has them carry water and food
                    notes.append(f"the squads' post at x{at['x']} y{at['y']} z{at['z']} has no drink on its level: "
                                 "they carry water and food there, and go out to eat one squad at a time")
                out = [q for q in ready if _d(q.get("stationed")) != at]
                if out:
                    ts = hold_words(s, memory, cfg)       # (R32 c) the verdict's numbers, said
                    proposals.append(Proposal("shelter_squads", {"type": "shelter_squads",
                                                                 "squads": [q["id"] for q in out], "station": at},
                                              f"the dwarves hide from a great danger"
                                              + (f", {ts}" if ts else "") + f": {len(out)} squad(s) stand "
                                              + ("back, " if breath else "between it and the civilians' shelter, ")
                                              + f"at x{at['x']} y{at['y']} z{at['z']} ({spot['why']})", 0))
                return
            notes.append("the dwarves hide from a great danger: no choke between it and the shelter and no "
                         "barracks away from it, so the squads keep their routine (never in the civilians' shelter)")
            for q in [q for q in inside if not q.get("stationed") and q not in long_in and in_hand(q) > 0
                      and not int(q.get("parched") or 0)]:
                proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"{q.get('name') or 'the squad'} leaves the civilians' shelter: a beast "
                                          "that reaches it finds the civilians and the squad together", 1))
            return
        out = [q for q in squads if (q.get("members") or 0) > 0 and not q.get("sheltering")
               and str(q["id"]) not in rest and not int(q.get("parched") or 0)      # (0.105.24)
               and not (q.get("orders") or 0) > int(q.get("ai_orders") or 0)]
        if out:
            proposals.append(Proposal("shelter_squads", {"type": "shelter_squads", "squads": [q["id"] for q in out]},
                                      f"the dwarves hide from a great danger: {len(out)} squad(s) wait in the "
                                      "shelter with the civilians", 0))
        return
    # out once the alarm is over (sent to fight, the kill order replaces the
    # shelter order itself: _military_rules); the recall there does it too
    # when nothing can reach the dwarves any more
    if inside and not targets and not s.get("civ_alert") and reachable_threats(
            s, _d(_d(s.get("settings")).get("traits")), cfg):
        for q in inside:
            if q in long_in or int(q.get("parched") or 0):
                continue
            proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                      f"the alarm is over: {q.get('name') or 'the squad'} leaves the shelter", 1))


def _gate_cut_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """An opening too wide to wall (or one refused for what stands in it) is
    cut where its open area leads down: hatches on the stairs down. The scan
    says which can be cut (`cut_hatches`) and why not (`cut_why`)."""
    rules_ = player_rules(s)
    ent = _d(s.get("entrances"))
    if not rules_["fortify_entrances"] or not ent.get("scanned") or "entrances" in s.get("_errors", {}):
        return
    from planner_core import abs_tick
    now = abs_tick(s)
    fails = getattr(memory, "gate_failures", None) or {}
    fail_ticks = getattr(memory, "gate_failure_ticks", None) or {}
    for e in _l(ent.get("entrances")):
        if not isinstance(e, dict) or e.get("sealed") or e.get("closing") or e.get("kind") != "surface":
            continue
        spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
        refused = spot in fails
        wide = (e.get("width") or 0) > cfg["fortify_max_width"]
        if not (wide or refused):
            continue
        # (0.105.0 review) a cut refused lately waits gate_retry_ticks, as a wall does
        when = fail_ticks.get("cut:" + spot)
        if "cut:" + spot in fails and isinstance(when, int) and 0 <= now - when < cfg["gate_retry_ticks"]:
            notes.append(f"the surface opening at x{e.get('x')} y{e.get('y')} couldn't be cut off below: "
                         f"{str(fails['cut:' + spot])[:160]} (tried again later)")
            continue
        from planner_military import _near_spot
        if _near_spot(e, getattr(memory, "gates_fortified", None) or {}):
            continue                  # cut (or walled) already: the next scan sees the hatches planned
        if isinstance(e.get("cut_hatches"), int) and e["cut_hatches"] > 0:
            proposals.append(Proposal("gate_cut", {"type": "cut_entrance", "entrance_id": e["id"]},
                                      f"the surface opening at x{e.get('x')} y{e.get('y')} is "
                                      + (f"{e.get('width')} wide" if wide else "refused a wall")
                                      + f": close the {e['cut_hatches']} stair(s) leading down from it with hatches, "
                                      "locked with the other gates", 5))
            return
        if wide and e.get("cut_why"):
            notes.append(f"the {e.get('width')}-wide surface opening at x{e.get('x')} y{e.get('y')} can't be cut "
                         f"off below either: {str(e['cut_why'])[:160]}")
