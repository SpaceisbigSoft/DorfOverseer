"""planner_military_arms (106 gear, split out of planner_military): weapons and
armour for the soldiers. What is short and what is ordered is
planner_gear_arms' with `gear_on`; off, the rule as it stood in 0.105.152."""

from __future__ import annotations

from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_military_squads import *  # noqa: F401,F403

__all__ = ["gear_rules"]


def _smithy(s: dict, cfg: dict) -> list:
    """The forge, and with it the furnaces it gets its bars from. Alone (five of six
    forts) it stood 5 to 12 months without a bar, 40 iron ore beside it: the forge
    built, the mood and industry rules asked for the smelter a season later."""
    from planner_gear_state import on
    b, shops = _d(s.get("buildings")), ["MetalsmithsForge"]
    if on(cfg, "gear_smithy_on") and not _has_shop(b, "Smelter") and _d(_d(s.get("industry")).get("ores")):
        shops = (["WoodFurnace"] if not _has_shop(b, "WoodFurnace") else []) + ["Smelter"] + shops
    return shops


def gear_rules(s: dict, memory, cfg: dict, rules_: dict, traits: dict, citizens: int, squads: list,
               many_idle: bool, proposals: list, notes: list) -> None:
    mil = s["military"]
    # Gear: weapons, body armour, helms for every soldier, made at a forge in
    # the best metal there are bars for. Only with a uniform set: without one
    # the game doesn't hand the gear out.
    gear = _d(mil.get("gear"))
    # judged on soldiers on duty (off duty they put weapons away); an older
    # bridge without the on-duty count: all soldiers
    soldiers = gear.get("on_duty") if "on_duty" in gear else (gear.get("soldiers") or 0)
    soldiers = soldiers or 0
    just_trained = (memory.last_train_tick is not None
                    and 0 <= abs_tick(s) - memory.last_train_tick < cfg["gear_wait_ticks"])
    # (106 gear) the pieces GIVEN to the whole army decide what is made (None:
    # switched off, or a bridge that doesn't count them: as before)
    truth = None
    # the bridge follows the switch (its own part of this job: who is drafted
    # first, the tools, the trim's order, the axes, the months counted on duty)
    want_mode = bool(cfg.get("gear_on", True))
    if isinstance(gear.get("mode"), bool) and gear["mode"] != want_mode:
        proposals.append(Proposal("gear_mode", {"type": "gear_mode", "on": want_mode},
                                  f"the army's gear rules are {'on' if want_mode else 'off'} in the config: the "
                                  "bridge follows", 3))
    if cfg.get("gear_on", True) and cfg.get("gear_truth_on", True):
        from planner_gear_arms import arms_truth
        truth = arms_truth(s, memory, cfg, rules_, traits, citizens, squads, many_idle)
    if truth is not None:
        soldiers, just_trained = truth["soldiers"] or truth["ahead"], False
    if rules_["make_gear"] and soldiers and "error" not in gear and not just_trained:
        spare, bars = _d(gear.get("spare")), _d(gear.get("bars"))
        wants = [("weapons", "armed", GEAR_WEAPONS[rules_["gear_weapon"]], "weapons"),
                 ("body", "armored", "metal_mail_shirt", "body armour"),
                 ("helms", "helmed", "metal_helm", "helms")]
        # the rest of a kit, once a squad wears the metal uniform (a leather one
        # takes none of it) and the bridge counts it (0.61)
        if "legged" in gear and any("metal" in str(q.get("ai_uniform") or "").lower() for q in squads):
            wants += [("shields", "shielded", "metal_shield", "shields"),
                      ("pants", "legged", "metal_greaves", "greaves"),
                      ("boots", "booted", "metal_high_boots", "metal boots"),
                      ("gloves", "gloved", "metal_gauntlets", "gauntlets")]
        # a soldier holding a miner's pick isn't armed for this: the pick goes
        # back once the uniform asks for the AI's weapon (_uniform_weapon_rule)
        picks = int(_d(s.get("labor")).get("soldier_picks") or 0)
        held = {"armed": max(0, (gear.get("armed") or 0) - picks - int(gear.get("ranged_armed") or 0))}
        # (0.104.60) a melee weapon given to a soldier's place counts, fetched or
        # not (the AI hands them out itself; more aren't made meanwhile)
        if isinstance(gear.get("melee_given"), int):
            held["armed"] = max(held["armed"], int(gear["melee_given"]))
        # crossbow soldiers aren't counted for melee weapons (_ranged_squad_rule arms them)
        ranged_n = sum(int(q.get("members") or 0) for q in squads if is_ranged(q))
        if isinstance(gear.get("spare_weapons"), dict):
            # only the AI's own weapon counts as spare (others may not suit the uniform)
            spare = dict(spare, weapons=int(gear["spare_weapons"].get(WEAPON_IDS.get(rules_["gear_weapon"])) or 0))
        # boots and gauntlets come and are worn in pairs: two spares a soldier
        pairs = {"boots", "gloves"}
        short = [(k, r, w, (soldiers - ranged_n if k == "weapons" else soldiers) - held.get(h, gear.get(h) or 0)
                  - ((spare.get(k) or 0) // (2 if k in pairs else 1)) - queued(s, {r}))
                 for k, h, r, w in wants]
        short = [x for x in short if x[3] > 0]
        # Spares lying unused: soldiers aren't picking them up (often a uniform
        # that asks for something else), so more would only be wasted metal.
        waiting = [x for x in short
                   if (spare.get(x[0]) or 0) // (2 if x[0] in pairs else 1) >= cfg["gear_spare_stop"]]
        if truth is not None:
            short, waiting = truth["short"], truth["waiting"]
        # (0.104.138) twice with nothing changed: it doesn't help here (456 runs
        # in two days, every result "0 replaced", the spares the same)
        seen = _d(memory.unstick_seen)
        same = seen.get("sig") == spare_sig(gear) and int(seen.get("n") or 0) >= 2
        if waiting and same:
            notes.append("untangling the uniforms twice changed nothing: left until the spare gear changes")
        if waiting and not same and int(gear.get("on_duty") or 0) > 0:
            # (0.99.7) region2: each soldier had 17-19 items assigned for a
            # 9-item uniform, 31 of them in other dwarves' hands, and nobody
            # picked anything up. DFHack's uniform-unstick frees them.
            proposals.append(Proposal("unstick_uniforms", {"type": "unstick_uniforms"},
                                      f"{len(waiting)} kind(s) of gear lie spare while the soldiers on duty go "
                                      "without: untangle the uniforms' assignments (DFHack uniform-unstick)", 4))
        # (0.104.58) gear the game lost track of (assigned to a dead soldier's
        # place, or on no list): never handed out until it's put back (Enxah:
        # a battle axe on the ground assigned to no one, 7 of 26 armed)
        stray = _d(gear.get("stray"))
        # what the bridge moves: anything assigned to no one, weapons on no list
        movable = {k: v for k, v in _d(stray.get("orphan")).items()}
        if _d(stray.get("unlisted")).get("WEAPON"):
            movable["WEAPON"] = int(movable.get("WEAPON") or 0) + int(stray["unlisted"]["WEAPON"])
        if movable and int(gear.get("on_duty") or 0) > 0:
            kinds = sorted(movable)
            proposals.append(Proposal("stray_gear", {"type": "free_stray_gear", "limit": 100},
                                      f"{sum(int(v or 0) for v in movable.values())} piece(s) of gear "
                                      f"({', '.join(k.lower() for k in kinds)}) "
                                      "the game assigns to no soldier and never hands out: put them back "
                                      "on its list so the soldiers get them", 3))
        # (0.104.60) DF leaves the weapon entry of a uniform empty while free
        # weapons of its kind lie about (Enxah: 19 melee places "given 0", 19
        # spare battle axes, the armour handed out): after a week of that, the
        # AI puts them on the soldiers' places itself
        # (0.107 x3) DF's own hand-out gets a day, none at all in a danger (it got a week for weapons and
        # three days for armour: two bare soldiers among goblins, b4, 23 Dec, with weapons free beside them)
        from planner_draft_guard import held_danger
        from planner_gear_state import on
        rush = on(cfg, "gear_fast_on")
        hurry = rush and bool(reachable_threats(s, traits, cfg) or held_danger(s, memory, cfg, 7))

        def wait(ticks):
            return 0 if hurry else min(ticks, TICKS_PER_DAY) if rush else ticks
        since = memory.gear_spare_since.get("weapon_gaps")
        if (_weapon_gaps(gear) and isinstance(since, int)
                and abs_tick(s) - since >= wait(cfg["assign_weapons_wait_ticks"])):
            proposals.append(Proposal("assign_weapons", {"type": "assign_weapons", "limit": 10},
                                      f"{int(gear['weapon_gaps'])} soldier place(s) the game gives no weapon "
                                      "though free ones lie about: hand them out to the soldiers", 1 if hurry else 3))
        # (0.105.8) the same for armour: E's 7 bare-handed soldiers with 5
        # left and 5 right gauntlets free; uniform-unstick changed nothing
        kit = _d(gear.get("kit"))
        since = memory.gear_spare_since.get("kit_gaps")
        if (int(kit.get("fillable") or 0) > 0 and isinstance(since, int)
                and abs_tick(s) - since >= wait(cfg["assign_kit_wait_ticks"])):
            empty = {k: int(_d(_d(kit.get(k)).get("why")).get("fillable") or 0)
                     for k in ("body", "helms", "pants", "gloves", "boots")}
            empty = {k: v for k, v in empty.items() if v}
            proposals.append(Proposal("assign_kit", {"type": "assign_kit", "limit": 20},
                                      f"{int(kit['fillable'])} soldier place(s) the game gives no armour though "
                                      "free pieces that fit lie about"
                                      + (f" ({', '.join(f'{k} {v}' for k, v in empty.items())})" if empty else "")
                                      + ": hand them out to the soldiers", 3))
        released = []
        if truth is not None:
            from planner_gear_arms import spare_release
            released = spare_release(s, memory, cfg, truth, notes)
        for k, _r, what, _n in (waiting if truth is None else ()):
            since = memory.gear_spare_since.get(k)
            # (0.104.57) weapons that lie unused a month aren't the uniform's
            # (Enxah: 3 battle axes reachable, none ever assigned, 7 of 26
            # soldiers armed): new ones are made all the same
            # (0.104.138) armour and helms too: Teacheroar's 5 body armour and 4
            # helms lay unused 6,600 days (loose on floors, never handed out)
            # while ~20 soldiers went without, and none was made again
            # (0.105.35) every kind of the kit: shields, greaves, boots and
            # gauntlets too (nothing waits for the player to check the uniforms)
            if (isinstance(since, int)
                    and abs_tick(s) - since >= cfg["gear_weapons_anyway_ticks"]):
                released.append(k)
                notes.append(f"{spare.get(k)} spare {what} lie unused for a month: making new ones anyway")
                continue
            if isinstance(since, int) and abs_tick(s) - since >= cfg["gear_unused_ticks"]:
                days = max(1, (since + cfg["gear_weapons_anyway_ticks"] - abs_tick(s)) // TICKS_PER_DAY)
                notes.append(f"{spare.get(k)} {what} lie unused while soldiers go without (they may not fit the "
                             f"squads' uniforms: the AI makes {rules_['gear_weapon']}s for weapons): the uniforms "
                             f"are untangled and the gear handed out, and new ones are made if they still lie "
                             f"unused in {days} days")
            else:
                notes.append(f"{spare.get(k)} spare {what} not picked up yet: waiting before making more")
        short = [x for x in short if x not in waiting or x[0] in released]
        if short and truth is not None and not truth["soldiers"] and not gear.get("forges"):
            pass                                     # (106 gear) no soldier yet: no forge asked for spares alone
        elif short and not gear.get("forges"):
            # (0.105.35) the AI builds the forge itself (it asked the player before)
            open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
            forge_planned = any(isinstance(p, dict) and any(k in _d(p.get("furniture"))
                                                             for k in ("MetalsmithsForge", "MagmaForge"))
                                for p in open_)
            if forge_planned or _has_shop(_d(s.get("buildings")), "MetalsmithsForge"):
                notes.append(f"soldiers lack {short[0][2]} and no forge is ready to make them: waiting for "
                             "the forge being built")
            elif _workshops_busy(open_):
                notes.append(f"soldiers lack {short[0][2]} and the fort has no forge: one is built once the "
                             "workshops under way are done")
            else:
                shops = _smithy(s, cfg)
                proposals.append(Proposal("arms_forge", {"type": "start_project", "kind": "workshops",
                                                         "shops": shops},
                                          f"soldiers lack {short[0][2]} and the fort has no forge to make them: "
                                          "build one" + (" with the furnaces that make its bars" if len(shops) > 1
                                                         else ""), 4))
        elif (short and not gear.get("squads_with_uniform")
              and not [t for t in _l(mil.get("uniform_templates")) if isinstance(t, str)]):
            # (with the fort's uniform templates the AI gives the squad one itself)
            # (0.105.35) kept: the AI's uniforms are the fort's templates, and
            # the bridge has no way to make a template
            ask_player(notes, f"soldiers lack {', '.join(x[2] for x in short)}, but no squad has a uniform and "
                              "the fort has no uniform template, which the AI can't make: the gear isn't handed "
                              "out meanwhile; the AI gives every squad one as soon as a template exists "
                              "(military screen, Equip)")
        elif short and truth is not None:
            from planner_gear_arms import arms_orders, no_smelter
            no_smelter(s, cfg, truth, short, proposals)
            arms_orders(s, memory, cfg, truth, short, proposals, notes)
        elif short:
            key, recipe, what, n = short[0]
            n = min(n, cfg["max_gear_order"])
            need = n * cfg["gear_bars"][key]
            metal = next((m for m in GEAR_METALS if (bars.get(m) or 0) >= need), None)
            if metal:
                proposals.append(Proposal(
                    "arms", {"type": "work_order", "recipe": recipe, "amount": n, "material": f"INORGANIC:{metal}"},
                    f"{soldiers} soldiers, {gear.get(GEAR_HELD[key]) or 0} "
                    f"have {what}: make {n} in {metal.lower().replace('_', ' ')}", 3, True))
            elif (_has_shop(s["buildings"], "Smelter") and _d(_d(s.get("industry")).get("ores"))
                  and ("smelting" in (memory.libraries_imported or []) or not rules_["import_smelting"]
                       or "ore_stock_by" in _d(s.get("industry")))):
                # the AI is on it: ore mined, a smelter, DFHack's smelting orders in
                notes.append(f"soldiers lack {what}: waiting for {need} bars of weapon-grade metal "
                             "(the ore is being mined and smelted)")
            else:
                # (0.105.35) said, not asked: the industry rule builds the
                # furnaces and mines a vein once ore is uncovered near the fort
                ores = _d(_d(s.get("industry")).get("ores"))
                notes.append(f"soldiers lack {what} and there aren't {need} bars of a weapon-grade metal "
                             "(steel, iron, bronze, copper): "
                             + ("the AI mines the ore and builds the smelter for it" if ores else
                                "no ore of it uncovered yet: the AI smelts once the miners find some, or a "
                                "caravan brings bars"))
