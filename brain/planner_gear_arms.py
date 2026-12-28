"""planner_gear_arms (106 gear): what the army lacks, and what is forged for it.

Why (six War-holds, 5 Dec): body armour, helms, shields, greaves, boots and
gauntlets were counted by what the soldiers on duty WORE. Squads in their
staggered months off wear nothing, so the forge armed people who already had
their armour: at the end every soldier had a shirt and a helm of his own and
178 helms, 103 shirts and 71 shields lay spare in six forts, while 10 of 57
soldiers of fort A had gauntlets. Only the first short kind was ordered, and
only once the bars for all of it lay ready: A's 17 iron bars waited for the 20
that ten greaves take.

- Need: every soldier's place that asks for the piece (the whole army). Had:
  the pieces GIVEN (DF's own hand-out, the bridge's `kit`, `shields`,
  `melee_given`), the spare ones, and the ones on order.
- Weapons first, then body armour and helms until `gear_core_share` have them,
  then the emptiest kind; several kinds in one cycle while the bars last.
- Spare pieces nobody can take: one small batch more after a month, and none
  again before a piece has been handed out (or a year).
- Weapons (and with bars in plenty shirts and helms) a few ahead of the next
  soldiers, who are drafted at the pace of the arms (draft_pace)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import (GEAR_METALS, GEAR_WEAPONS, TICKS_PER_DAY, TICKS_PER_YEAR, Proposal, _has_shop, abs_tick,
                          is_ranged, player_rules, queued)
from planner_gear_away import places_away
from planner_gear_state import gear_mem, on

__all__ = ["arms_truth", "spare_release", "arms_orders", "draft_pace", "book_release", "readiness", "KINDS", "PAIRS"]

# kind -> (the report's worn count, the recipe, the words, the bridge's kit slot)
KINDS = {"weapons": ("armed", None, "weapons", None), "body": ("armored", "metal_mail_shirt", "body armour", "body"),
         "helms": ("helmed", "metal_helm", "helms", "helms"),
         "shields": ("shielded", "metal_shield", "shields", "shields"),
         "boots": ("booted", "metal_high_boots", "metal boots", "boots"),
         "gloves": ("gloved", "metal_gauntlets", "gauntlets", "gloves"),
         "pants": ("legged", "metal_greaves", "greaves", "pants")}
CORE = ("body", "helms")
PAIRS = {"boots", "gloves"}
CROSSBOWS = {"wooden_crossbow", "metal_crossbow"}


def _n(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def _slot(gear: dict, kind: str) -> dict:
    return _d(gear.get("shields")) if kind == "shields" else _d(_d(gear.get("kit")).get(KINDS[kind][3]))


def _training(squads: list) -> int:
    """Places of the training squad (no uniform, no weapons: never short)."""
    return sum(int(q.get("members") or 0) for q in squads if q.get("training") or q.get("training_squad"))


# no melee weapon a dwarf can use: tools, shooters, and what is too big for his hands
NO_MELEE = ("ITEM_WEAPON_PICK", "CROSSBOW", "BLOWGUN", "ITEM_WEAPON_BOW", "_TRAINING", "SWORD_2H", "AXE_GREAT", "HALBERD",
            "MAUL", "PIKE")


def any_melee(squads: list) -> bool:
    """Do the fort's melee squads take any melee weapon? The template's uniform does
    until _uniform_weapon_rule asks for the AI's own kind; a squad to come does too."""
    rows = [q for q in squads if (q.get("members") or 0) > 0 and not is_ranged(q)
            and not (q.get("training") or q.get("training_squad"))]
    return not rows or any(("|weapon:" not in str(q["ai_uniform"])) if q.get("ai_uniform") else q.get("uniform") is False
                           for q in rows)


def _spare_weapons(gear: dict, rules_: dict, squads: list | None = None) -> int:
    """Free weapons for the melee squads: the AI's own kind, and (0.107 x3, `squads`
    given) every sword, mace or spear while a squad's uniform takes any. Every
    fort starts with an axe, a mace and a sword; "0 spare" was said beside them,
    and the first soldiers waited for the first iron axe."""
    from planner_military_squads import WEAPON_IDS
    rows = gear.get("spare_weapons")
    if isinstance(rows, dict):
        own = int(rows.get(WEAPON_IDS.get(rules_["gear_weapon"])) or 0)
        if squads is None or not any_melee(squads):
            return own
        return sum(int(v) for k, v in rows.items() if isinstance(v, (int, float)) and not isinstance(v, bool)
                   and (k == WEAPON_IDS.get(rules_["gear_weapon"]) or not any(w in str(k) for w in NO_MELEE)))
    return int(_d(gear.get("spare")).get("weapons") or 0)


def axes_only(q: dict) -> bool:
    """A squad whose uniform takes the AI's own weapon and no other."""
    return "|weapon:" in str(q.get("ai_uniform") or "") or (not q.get("ai_uniform") and q.get("uniform") is not False)


def _open_places(q: dict) -> int:
    return min(9, int(q.get("size") or 0) - 1) - max(0, int(q.get("members") or 0) - (1 if q.get("leader") else 0))


def spare_split(gear: dict, rules_: dict, squads: list, empty: int, due: int = 0) -> dict:
    """The spare weapons against the `empty` melee places, by what each squad's uniform
    takes (0.107.4; one squad that takes any weapon made three maces count for the empty
    places of a squad that takes axes only). `lack`: places nothing spare fits;
    `own` / `other`: what is left over of the AI's kind (`due` more on order), of the rest."""
    own = _spare_weapons(gear, rules_)
    other = max(0, _spare_weapons(gear, rules_, []) - own) if isinstance(gear.get("spare_weapons"), dict) else 0
    melee = [q for q in squads if (q.get("members") or 0) > 0 and not is_ranged(q)
             and not (q.get("training") or q.get("training_squad"))]
    if not any_melee(squads):
        other = 0
    # (a squad whose arms weren't read: its places count as before, for any weapon)
    fixed = sum(max(0, int(q["members"]) - _n(_d(q.get("power")).get("armed"))) for q in melee
                if axes_only(q) and _n(_d(q.get("power")).get("armed")) is not None)
    if all(axes_only(q) for q in melee) and melee:
        fixed = empty
    fixed = min(max(0, empty), fixed)
    free, own = empty - fixed, own + due             # (free below 0: more given than soldiers, room as before)
    left = max(0, free - other)                      # places of any kind the other weapons don't fill
    return {"lack": max(0, fixed + left - own), "own": max(0, own - fixed - left), "other": max(0, other - free),
            "fixed": fixed}


def _melee_given(s: dict, gear: dict) -> int:
    """Melee soldiers with a weapon given (or in hand). A pick in hand is none;
    one given fills the place (another axe wouldn't be handed out: the uniform
    rule asks for the AI's weapon first)."""
    picks = int(_d(s.get("labor")).get("soldier_picks") or 0)
    held = max(0, int(gear.get("armed") or 0) - picks - int(gear.get("ranged_armed") or 0))
    given = _n(gear.get("melee_given"))
    return held if given is None else max(held, given)


def readiness(s: dict) -> dict:
    """Both counts for the reports: {kind: [held, given]} over the soldiers
    (held: in hand or worn; given: DF's hand-out), and `soldiers`."""
    gear = _d(_d(s.get("military")).get("gear"))
    if not gear or "error" in gear:
        return {}
    held, out = _d(gear.get("held")), {"soldiers": int(gear.get("soldiers") or 0)}
    for kind, (worn, _r, _w, _s) in KINDS.items():
        h = _n(held.get(worn))
        h = _n(gear.get(worn)) if h is None else h
        if kind == "weapons":
            g = _n(gear.get("melee_given"))
            if g is not None:
                # (crossbows: those in hand; each place's crossbow is ranged_report's)
                g += int(gear.get("ranged_armed") or 0)
        else:
            g = _n(_slot(gear, kind).get("given"))
        out[kind] = [h, g]
    return out


def _want(s: dict, memory, cfg: dict, traits: dict, citizens: int, many_idle: bool) -> int:
    from planner_military_squads import soldiers_wanted
    try:
        return int(soldiers_wanted(s, citizens, cfg, many_idle, memory))
    except Exception:  # noqa: BLE001  (never stops the orders)
        return 0


def arms_truth(s: dict, memory, cfg: dict, rules_: dict, traits: dict, citizens: int, squads: list,
               many_idle: bool) -> dict | None:
    """{soldiers, ahead, rows, short, waiting}; None when the bridge does not
    count the given pieces (the old rule stands then). A row: kind, recipe,
    words, need, given, held, spare, on order, missing."""
    gear = _d(_d(s.get("military")).get("gear"))
    if "error" in gear or _n(gear.get("melee_given")) is None or _n(_d(_slot(gear, "body")).get("given")) is None:
        return None
    spare = _d(gear.get("spare"))
    train_n = _training(squads)
    soldiers = max(0, int(gear.get("soldiers") or 0) - train_n)
    ranged = sum(int(q.get("members") or 0) for q in squads if is_ranged(q))
    templates = [t for t in _l(_d(s.get("military")).get("uniform_templates")) if isinstance(t, str)]
    ahead = 0
    if gear.get("forges") and (soldiers or templates):
        ahead = max(0, min(_want(s, memory, cfg, traits, citizens, many_idle) - soldiers,
                           int(cfg.get("gear_ahead", 5))))
    leather = [q for q in squads if "leather" in str(q.get("ai_uniform") or "").lower() and (q.get("members") or 0) > 0]
    metal_n = sum(int(q.get("members") or 0) for q in squads if "metal" in str(q.get("ai_uniform") or "").lower())
    from planner_squad_arms import apart                 # (0.110 7.4) squads with a weapon of their own: their own rule
    foot_, own_bare = apart(memory, cfg, squads)
    taken = foot_ if on(cfg, "gear_any_weapon_on") else None        # whose uniforms say which spare weapons count
    kinds = ["weapons", "body", "helms"]
    if "legged" in gear and metal_n:
        kinds += ["shields", "boots", "gloves", "pants"]   # (a leather uniform takes none of these)
    rows = []
    for kind in kinds:
        worn, recipe, words, _slot_name = KINDS[kind]
        pair = 2 if kind in PAIRS else 1
        held = int(gear.get(worn) or 0)
        if kind == "weapons":
            recipe = GEAR_WEAPONS[rules_["gear_weapon"]]
            need, given, free = max(0, soldiers - ranged - own_bare), _melee_given(s, gear), _spare_weapons(gear, rules_, taken)
            held = max(0, held - int(gear.get("ranged_armed") or 0))
        else:
            slot = _slot(gear, kind)
            need, given = _n(slot.get("entries")), _n(slot.get("given"))
            if need is None or given is None:
                continue                              # this kind wasn't read: nothing ordered on a guess
            need = min(need, soldiers)
            if kind not in CORE:
                need = min(need, metal_n)
            free = int(spare.get(kind) or 0)
        given = min(given, need)
        if kind == "weapons":                         # (0.109) given, but nobody can walk to it: no weapon
            away, near = places_away(s, memory, cfg, traits)
            away = min(away, max(0, given - held))
            if away:                                  # (the spare ones out there are no spares for them either)
                free, given = min(free, need - given + near), given - away
        order = queued(s, {recipe})
        empty = need - given
        over = 0
        if kind == "weapons" and taken is not None:
            split = spare_split(gear, rules_, foot_, empty)
            if split["lack"]:                         # what no empty place takes is no spare for them
                free, over = min(free, empty - split["lack"]), split["other"]
        missing = empty - free // pair - order
        target = need
        if kind == "weapons" and on(cfg, "gear_any_weapon_on"):
            # (0.107 x3) places whose every free weapon lies where nobody can walk: those are no spares for them
            far = _unreachable(s, memory, gear)
            again = min(far, empty) - order
            if isinstance(gear_mem(memory).get("far"), dict):
                gear_mem(memory)["far"]["due"] = far if again > max(0, missing) else 0    # (book_release)
            missing = max(missing, again) if far else missing
        if kind == "weapons" and ahead:
            missing, target = missing + max(0, ahead - over), need + ahead
        rows.append({"kind": kind, "recipe": recipe, "words": words, "need": need, "given": given, "held": held,
                     "spare": free, "order": order, "empty": empty, "target": target, "missing": max(0, missing)})
    by = {r["kind"]: r for r in rows}
    _upgrade(s, cfg, rules_, gear, foot_, by)
    if leather and gear.get("forges"):
        # the next squad to go from leather to metal: its shirts and helms lie
        # ready for all of it (planner_military dresses it once they do)
        from planner_dress import core_metal
        next_ = min(leather, key=lambda q: int(q.get("members") or 0))
        n, worn = int(next_.get("members") or 0), core_metal(gear, next_, cfg)      # (0.118: what they wear is theirs)
        for kind in CORE:
            r = by.get(kind)
            if r:
                r["missing"] = max(r["missing"], n - worn[kind] - r["spare"] - r["order"])
    bars = sum(v for v in _d(gear.get("bars")).values() if isinstance(v, (int, float)))
    if ahead and bars >= int(cfg.get("gear_ahead_bars", 20)) and not any(r["missing"] and r["kind"] in CORE for r in rows):
        for kind in CORE:                             # bars in plenty: the next soldiers' shirts and helms too
            r = by.get(kind)
            if r:
                r["missing"] = max(0, ahead - max(0, r["spare"] - r["empty"]) - r["order"])
                r["target"] = r["need"] + ahead
    stop = int(cfg.get("gear_spare_stop", 3))
    # spare pieces beside empty places: not picked up yet (or they don't fit);
    # with a squad in leather the metal ones lie for its change of uniform
    waiting = [(r["kind"], r["recipe"], r["words"], r["empty"]) for r in rows
               if r["empty"] > 0 and r["spare"] // (2 if r["kind"] in PAIRS else 1) >= stop
               and not (leather and r["kind"] in CORE)]
    core = float(cfg.get("gear_core_share", 0.8))

    def rank(r):
        share = 1 - r["missing"] / max(1, r["target"])
        if r["kind"] == "weapons":                    # those made ahead wait for the soldiers' own shirts and helms
            tier = 0 if r["empty"] > r["spare"] + r["order"] else 2
        else:
            # (0.107 x3) a shield next (it parries what armour only softens, for one bar), then the limbs
            tier = 1 if r["kind"] in CORE and share < core else 3 if r["kind"] == "shields" and share < core else 4
        return tier, round(share, 3), list(KINDS).index(r["kind"])
    short = [(r["kind"], r["recipe"], r["words"], r["missing"]) for r in sorted(rows, key=rank) if r["missing"] > 0]
    return {"soldiers": soldiers, "ahead": ahead, "rows": by, "short": short, "waiting": waiting}


def _unreachable(s: dict, memory, gear: dict) -> int:
    """Places that have had no weapon within walking reach for a week (a pile outside
    the gate or at a trap): made for them once a month at most, whatever lies there,
    and (0.107.4) not again, for a year, while as many are still without: the new ones came
    to lie on the wrong side too (a batch every 28 days). While their soldiers are outside with an alarm on, nothing (they come home)."""
    n, m, now = _d(gear.get("weapon_gaps_why")).get("unreachable"), gear_mem(memory), abs_tick(s)
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        m.pop("far", None)
        return 0
    rec = m.get("far")
    if not isinstance(rec, dict) or not isinstance(rec.get("tick"), int) or not 0 <= now - rec["tick"] <= TICKS_PER_YEAR:
        rec = m["far"] = {"tick": now}
    if s.get("civ_alert") is True or now - rec["tick"] < 7 * TICKS_PER_DAY:
        return 0
    made, got = rec.get("made"), rec.get("ordered_for")
    if isinstance(got, int) and n >= got:
        return 0
    return n if not isinstance(made, int) or not 0 <= now - made < 28 * TICKS_PER_DAY else 0


def _upgrade(s: dict, cfg: dict, rules_: dict, gear: dict, squads: list, by: dict) -> None:
    """(0.107 x3) Armed with what there was; once nothing else is short and bars lie
    idle, the AI's own weapon for a whole squad (_uniform_weapon_rule hands them out
    when they are all there), so an old copper mace is no weapon for good."""
    w = by.get("weapons")
    bars = sum(v for v in _d(gear.get("bars")).values() if isinstance(v, (int, float)))
    if (not w or not on(cfg, "gear_any_weapon_on") or not gear.get("forges")
            or bars < int(cfg.get("gear_ahead_bars", 20)) or any(r["missing"] > 0 for r in by.values())):
        return
    ns = [int(q.get("members") or 0) for q in squads if (q.get("members") or 0) > 0 and q.get("ai_uniform")
          and not is_ranged(q) and "|weapon:" not in str(q["ai_uniform"])]
    # (0.117) a squad still in leather gets its metal first: a War-hold ordered 8 axes for 8 armed men before one shield
    if ns and not any("leather" in str(q.get("ai_uniform") or "").lower() for q in squads if (q.get("members") or 0) > 0):
        n = min(ns) - _spare_weapons(gear, rules_) - w["order"]
        if n > 0:
            w["missing"], w["target"] = n, max(w["target"], w["need"] + n)


def no_smelter(s: dict, cfg: dict, truth: dict, short: list, proposals: list) -> None:
    """(0.107 x3) A forge, iron ore, and nothing that smelts it: 5 to 12 months in four of
    six forts (C, 5 Dec: 53 ore in store, no bar until the next winter); or a smelter
    and no fuel nor a furnace to char the first (B: the whole of 251)."""
    from planner_core import _workshops_busy
    b, ores = _d(s.get("buildings")), _d(_d(s.get("industry")).get("ores"))
    gear = _d(_d(s.get("military")).get("gear"))
    bars = sum(v for v in _d(gear.get("bars")).values() if isinstance(v, (int, float)))
    need = int(cfg["gear_bars"][short[0][0]]) * int(short[0][3])
    if (not on(cfg, "gear_smithy_on") or not truth["soldiers"] or bars >= need
            or not any(ores.get(m) for m in ("IRON", "COPPER")) or "buildings" in _d(s.get("_errors"))):
        return
    open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
    coming = {str(k) for p in open_ for k in _d(p.get("furniture"))}
    shops = [x for x in ("WoodFurnace", "Smelter") if not _has_shop(b, x)]
    if shops == ["WoodFurnace"] and (_d(s.get("supplies")).get("fuel") != 0 or _d(b.get("furnaces")).get("MagmaSmelter")):
        return                                        # the smelter works: fuel there, or magma
    if not shops or _workshops_busy(open_) or coming & set(shops):
        return
    proposals.append(Proposal("arms_forge", {"type": "start_project", "kind": "workshops", "shops": shops},
                              f"soldiers lack {short[0][2]}, {int(bars)} bars for the forge and ore lies about: build "
                              + " and ".join(shops) + " to smelt it", 4))


def spare_release(s: dict, memory, cfg: dict, truth: dict, notes: list) -> list:
    """Kinds whose spare pieces have lain beside empty places for a month
    (they don't fit, or can't be reached): one batch of `gear_anyway_max` is
    made all the same, and none again before a soldier has been given one or a
    year has gone by. Changes truth["short"]."""
    now, out = abs_tick(s), []
    since_all = getattr(memory, "gear_spare_since", None)
    gear_mem(memory)["release"] = {}                  # what this cycle releases
    book = gear_mem(memory).setdefault("anyway", {})
    mine = gear_mem(memory).setdefault("spare_since", {})
    live = {w[0] for w in truth["waiting"]}
    for k in [k for k in mine if k not in live]:
        mine.pop(k, None)
    for kind, _recipe, words, _empty in truth["waiting"]:
        r = truth["rows"][kind]
        since = mine.setdefault(kind, _d(since_all).get(kind) if isinstance(_d(since_all).get(kind), int) else now)
        if now - since < cfg["gear_weapons_anyway_ticks"]:
            if r["missing"] <= 0:
                notes.append(f"{r['spare']} spare {words} not picked up yet: waiting before making more")
            continue
        b = _d(book.get(kind))
        if b and r["given"] <= int(b.get("given") or 0) and 0 <= now - int(b.get("tick") or 0) < TICKS_PER_YEAR:
            continue                                  # the last batch reached nobody: no more of it
        n = min(r["empty"] - r["order"], int(cfg.get("gear_anyway_max", 3)))
        if n <= 0 or r["missing"] > 0:
            continue
        # (booked once the order has really gone in: planner_gear_arms.book_release)
        gear_mem(memory).setdefault("release", {})[kind] = {"recipe": r["recipe"], "given": r["given"]}
        r["missing"] = n
        truth["short"].append((kind, r["recipe"], words, n))
        out.append(kind)
        notes.append(f"{r['spare']} spare {words} lie unused for a month beside {r['empty']} soldier(s) without: "
                     f"making {n} new")
    return out


def book_release(action: dict, reply: dict, memory, now: int) -> None:
    """The batch beside spares nobody takes was ordered (a refused order, or one
    the limits held back, uses up nothing)."""
    m = gear_mem(memory)
    if (isinstance(m.get("far"), dict) and action.get("type") == "work_order" and not action.get("dry_run")
            and action.get("recipe") in set(GEAR_WEAPONS.values()) and _d(reply).get("ok") is True
            and m["far"].get("due")):                 # (an order made for them, not the squads' ordinary one)
        m["far"].update(made=now, ordered_for=m["far"].pop("due"))
    for kind, r in list(_d(m.get("release")).items()):
        if (action.get("type") == "work_order" and action.get("recipe") == r.get("recipe")
                and not action.get("dry_run") and _d(reply).get("ok") is not False):
            m.setdefault("anyway", {})[kind] = {"given": int(r.get("given") or 0), "tick": now}
            m["release"].pop(kind, None)


def arms_orders(s: dict, memory, cfg: dict, truth: dict, short: list, proposals: list, notes: list) -> None:
    """The forge's orders: up to `gear_orders_per_cycle` kinds while the bars
    last, each as many as they allow (`gear_order_min` or all that is missing).
    The first kind there are no bars for keeps its bars: nothing lower takes them."""
    gear = _d(_d(s.get("military")).get("gear"))
    bars = {m: int(_d(gear.get("bars")).get(m) or 0) for m in GEAR_METALS}
    bars_in = dict(bars)
    # (0.106.3) a metal the order check would hold the order for (its last bars claimed by open orders)
    # is passed over: the last steel bar, the helms' order's, was chosen for the third soldier's axe
    # with iron in store, and nothing was ordered (B, 23 Dec)
    from order_check import _claimed
    from planner_dress import least as dress_least    # (0.112) one piece at once rather than three in a season
    taken = {m: 0 for m in GEAR_METALS}               # by this cycle's orders here
    done, waits = 0, ""
    fighting = any(k in ("weapons",) + CORE for k, *_ in short)
    for key, recipe, what, n in short:
        if done >= int(cfg.get("gear_orders_per_cycle", 2)):
            break
        cost = int(cfg["gear_bars"][key])
        want = min(n, cfg["max_gear_order"])
        least = min(want, int(cfg.get("gear_order_min", 3)))
        prime = key == "weapons" or key in CORE
        keep = 0 if prime else int(cfg.get("gear_bars_keep", 4))
        # steel for weapons, shirts and helms; for the rest only once those are made
        metals = GEAR_METALS if prime else [m for m in GEAR_METALS if m != "STEEL"] + ([] if fighting else ["STEEL"])
        # (0.107.4) the whole batch from bars nobody claims (the first was enough: 12 steel, 11 claimed,
        # read as steel for three axes, and the order check held it beside free iron)
        got = [(m, min(bars[m] - keep, bars_in[m] - taken[m] - _claimed(f"bars:{m}", s, cfg)) // cost)
               for m in metals]
        got = [(m, c) for m, c in got if c > 0]
        metal, can = next(((m, c) for m, c in got if c >= want), max(got, key=lambda x: x[1], default=("", 0)))
        if can < max(1, least) and key == "weapons":  # (0.109.4) the bare soldiers' own, before armour's claims on the bars
            from planner_gear_now import bare_melee, bars_yield
            bare = min(want, bare_melee(s, cfg))
            only = bars_yield(recipe, s, cfg) if bare else None
            got = [(m, min(bars[m], bars_in[m] - _claimed(f"bars:{m}", s, cfg, only=only)) // cost)
                   for m in metals] if only else []
            better = next(((m, c) for m, c in got if c >= bare), max(got, key=lambda x: x[1], default=("", 0)))
            # (0.112: one piece may do; then only for more of them than the unclaimed bars give)
            if better[1] > 0 and (can < dress_least(cfg, truth["rows"][key], least) or min(better[1], bare) > can):
                metal, can, want, least = *better, bare, 1
        least = min(least, dress_least(cfg, truth["rows"][key], least))
        if can < max(1, least):
            waits = waits or f"soldiers lack {what}: waiting for {max(1, least) * cost + keep} bars of weapon-grade metal"
            if prime and metal:
                bars[metal] = 0                       # saved for these
            continue
        amount = min(want, can)
        bars[metal] -= amount * cost
        taken[metal] += amount * cost
        r = truth["rows"][key]
        done += 1
        p = Proposal(
            "arms",
            {"type": "work_order", "recipe": recipe, "amount": amount, "material": f"INORGANIC:{metal}"},
            f"{truth['soldiers']} soldiers, {r['given']} of {r['need']} places given {what} ({r['held']} held now, "
            f"{r['spare']} spare)" + (f", {truth['ahead']} more to be drafted" if r["target"] > r["need"] else "")
            + f": make {amount} in {metal.lower().replace('_', ' ')}", 3, True)
        if done > 1:
            p.rule = "arms_kit"                       # (one order of a rule a cycle, with days between: its own pace)
        proposals.append(p)
    if not waits or done:
        return
    rules_ = player_rules(s)
    ores = _d(_d(s.get("industry")).get("ores"))
    if (_has_shop(_d(s.get("buildings")), "Smelter") and ores
            and ("smelting" in (memory.libraries_imported or []) or not rules_["import_smelting"]
                 or "ore_stock_by" in _d(s.get("industry")))):
        notes.append(f"{waits} (the ore is being mined and smelted)")
    else:
        notes.append(f"{waits} (steel, iron, bronze, copper): "
                     + ("the AI mines the ore and builds the smelter for it" if ores else
                        "no ore of it uncovered yet: the AI smelts once the miners find some, or a caravan brings bars"))


GIVEN_SINCE = (0, 104, 60)             # the bridge that first counted the weapons given


def _older_bridge(s: dict) -> bool:
    """The report comes from a bridge from before the given weapons were counted
    (a version that isn't said is no proof of it)."""
    try:
        return tuple(int(x) for x in str(s.get("bridge_version") or "").split(".")) < GIVEN_SINCE \
            if s.get("bridge_version") else False
    except ValueError:
        return False


def draft_pace(s: dict, memory, cfg: dict, rules_: dict, citizens: int,
               squads: list) -> tuple[int | None, str, dict | None]:
    """(the most soldiers the arms allow now, why, {ranged?: places}): how many
    more a melee squad may take for the axes there are, and a crossbow squad
    for the crossbows (axes arm no shooter). (None, "", None) when nothing
    holds the drafting: the switch off, gear making off on the Rules tab, an
    older bridge, or an enemy about (the fort needs numbers then). The guard
    (`guard_min_soldiers` from `guard_min_adults` adults) never waits for arms.

    W5 (six forts, summer 252): 27 soldiers with 3 weapons in fort D; half of
    each fort drafted before there were weapons, ~30 civilians left to work."""
    if not on(cfg, "gear_draft_on") or not rules_.get("make_gear", True):
        return None, "", None
    from planner_war_hold import _cannot_make, _war_now
    if _war_now(s, memory, cfg):
        return None, "", None
    gear = _d(_d(s.get("military")).get("gear"))
    from planner_recovery import soldiers_away
    adults, off = _n(_d(s.get("dwarves")).get("adults")), soldiers_away(s)
    adults = citizens + off if adults is None else min(adults + off, citizens + off)      # (0.118) as soldiers_wanted
    floor = int(cfg.get("guard_min_soldiers", 3)) if adults >= int(cfg.get("guard_min_adults", 15)) else 0
    from planner_draft_guard import danger_soldiers, small_guard
    floor = max(floor, small_guard(s, memory, cfg, adults))              # (0.118) a small fort's two never wait for arms either
    floor = max(floor, danger_soldiers(s, memory, cfg, citizens)[0])     # (0.106.2) nor the few for a danger just gone
    none = {False: 0, True: 0, "guard": floor}
    if "error" not in gear and _n(gear.get("melee_given")) is None and _older_bridge(s):
        return None, "", None                         # no count to go by, and never was
    if not gear or "error" in gear or _n(gear.get("melee_given")) is None:
        return floor, "the soldiers' weapons couldn't be read this cycle", none
    ranged = [q for q in squads if is_ranged(q)]
    seats = sum(max(int(q.get("size") or 0), int(q.get("members") or 0)) for q in ranged)
    bows = min(seats, max(int(_n(gear.get("crossbows_total")) or 0), int(gear.get("ranged_armed") or 0)))
    from planner_squad_arms import apart                 # (0.110 7.4)
    all_squads, (squads, own_bare) = squads, apart(memory, cfg, squads)
    melee = _melee_given(s, gear) + _spare_weapons(gear, rules_, squads if on(cfg, "gear_any_weapon_on") else None)
    axes_due = bows_due = 0
    if not _cannot_make(s, memory, cfg, None):
        axes_due = queued(s, {GEAR_WEAPONS[rules_["gear_weapon"]]})
    if ranged:
        bows_due = min(max(0, seats - bows), queued(s, CROSSBOWS))
    coming, train_n = axes_due + bows_due, _training(all_squads)
    shooters = sum(int(q.get("members") or 0) for q in ranged)
    fighters = max(0, sum(int(q.get("members") or 0) for q in all_squads) - shooters - train_n - own_bare)
    room = {False: max(0, melee + axes_due - fighters), True: max(0, bows + bows_due - shooters),
            "guard": floor}
    if on(cfg, "gear_any_weapon_on"):
        # (0.107.4) a mace arms nobody in a squad that takes axes only
        left = spare_split(gear, rules_, squads, fighters - _melee_given(s, gear), axes_due)
        foot = [q for q in squads if not is_ranged(q) and not (q.get("training") or q.get("training_squad"))]
        fixed = [q for q in foot if axes_only(q) and _open_places(q) > 0]
        anyone = any(not axes_only(q) and _open_places(q) > 0 for q in foot) or not fixed
        room["axes"] = left["own"]
        room[False] = left["own"] + (left["other"] if anyone else 0)
    pace = max(floor, shooters + fighters + train_n + room[False] + room[True])
    return pace, (f"{melee + bows} weapon(s) in hand and {coming} on order: more are drafted as the weapons come"
                  + (f" (a guard of {floor} stands whatever the arms)" if floor else "")), room
