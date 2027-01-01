"""order_check (0.105.46, I3): the order loop. Before the AI places a work
order: its inputs (bars of its metal, logs, stone, thread, cloth, plants,
leather) net of what the AI's open orders already claim, fuel (or a magma
workshop), a free workshop of its kind and a citizen with the labour. And
after an order of the AI's was cancelled as stuck: a memory per recipe (and
material) of what was missing then, so it isn't ordered again until that
changes or `order_miss_days` pass.

Why (the run check, 12-13 Nov, 24 h over six forts): metal_helm ordered 67
times and cancelled as stuck 16, stone_blocks 46/27, metal_greaves 34/15,
gauntlets 38/15, shields 30/11, boots 30/11, weave_plant_cloth 69/11, mail
shirts 73/9 ... Most were the copy cancels of _stuck_orders_rule: two or
three orders of one recipe in different metals, or of one metal whose bars
another order had taken, the older stuck, cancelled, placed again. Each
rule checked "bars >= need" by itself; none counted the bars the open
orders already claim.

Used by planner.select() for every work order any rule proposes (one
place, so every rule that orders is covered: the drink, food and mood rules'
own orders are left to them), and by planner.record() when a stuck order is
cancelled. Also: `approve_orders` (planner_orders._approve_rule) placed 674
times (30 a game year): every AI order waited 3 days for a manager who never
came to it. Once the AI has approved its own orders, its new orders are
approved as they are placed (`approve` on the work_order action).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import GEAR_METALS, PLANNER_CONFIG, SHOP_ALIASES, TICKS_PER_DAY, _has_shop

__all__ = ["order_feasible", "order_needs", "snapshot", "miss_key", "order_gate", "note_order_loop",
           "approve_on_place", "twin_ahead", "hold_lifted", "approve_repeat", "ORDER_CHECK_EXEMPT"]

# rules whose orders are not checked here: the fort's drink and food (their
# rules pick the recipe by what can be brewed or cooked), a strange mood's
# materials (a life on it) and the well's parts
ORDER_CHECK_EXEMPT = {"drink", "drink_fruit", "food", "well_parts", "mood", "mood_reserve", "mandate"}

WORKSHOP_JOBS_MAX = 10          # DF's jobs a workshop holds

# kind-metal recipes and the bars one item takes (planner_config gear_bars for
# the soldiers' kit; 1 elsewhere: a lower bound, so nothing is held wrongly)
GEAR_KEY = {"metal_battle_axe": "weapons", "metal_spear": "weapons", "metal_mace": "weapons",
            "metal_pick": "weapons", "metal_mail_shirt": "body", "metal_breastplate": "body",
            "metal_helm": "helms", "metal_shield": "shields", "metal_greaves": "pants",
            "metal_high_boots": "boots", "metal_gauntlets": "gloves"}
METAL_RECIPES = set(GEAR_KEY) | {"metal_bolts", "metal_crossbow", "metal_chain", "metal_anvil", "metal_flask", "metal_crafts", "metal_amulet",
                                 "metal_bracelet", "metal_ring", "metal_earring", "metal_table", "metal_chair",
                                 "metal_door", "metal_cabinet", "metal_chest", "metal_coffin",
                                 "metal_armor_stand", "metal_weapon_rack", "ballista_arrowheads",
                                 "metal_trap_blades"}
WOOD_RECIPES = {"wheelbarrow", "wood_crafts", "ballista_parts", "catapult_parts", "ballista_arrows",
                "make_charcoal"}
CLOTH_KIND = {"cloth_bag": "plant", "cloth_rope": "plant", "cloth_shoes": "plant", "cloth_socks": "plant",
              "cloth_trousers": "plant", "cloth_shirt": "plant", "silk_shoes": "silk", "silk_trousers": "silk",
              "silk_shirt": "silk", "yarn_shoes": "yarn", "yarn_trousers": "yarn", "yarn_shirt": "yarn",
              "yarn_bag": "yarn", "yarn_rope": "yarn", "silk_bag": "silk", "silk_rope": "silk"}
THREAD_KIND = {"weave_plant_cloth": "plant", "weave_yarn_cloth": "yarn", "weave_silk_cloth": "silk"}
# made with fuel unless at the magma workshop of its kind (charcoal needs none;
# sand is only collected). (0.105.119 item41) coke DOES burn one fuel a job: the
# vanilla raws' BITUMINOUS_COAL_TO_COKE / LIGNITE_TO_COKE carry [FUEL] (D, 25 Nov:
# two mood coke orders at fuel 0 cancelled by DF "Needs refined coal")
FUEL_SHOPS = {"MetalsmithsForge": "MagmaForge", "Smelter": "MagmaSmelter", "GlassFurnace": "MagmaGlassFurnace",
              "Kiln": "MagmaKiln"}
NO_FUEL = {"make_charcoal", "collect_sand"}
# the labour each workshop's work calls for (df.unit_labor tokens)
# (0.105.48, A2-10) 53.17: the mason's work is the stone carver's, its
# blocks the stonecutter's; MASON builds walls)
SHOP_LABOUR = {"Masons": "STONE_CARVER", "Mechanics": "MECHANIC", "Carpenters": "CARPENTER", "Bowyers": "BOWYER",
               "Loom": "WEAVER", "Clothiers": "CLOTHESMAKER", "Leatherworks": "LEATHER",
               "Farmers": "PROCESS_PLANT", "Smelter": "SMELT", "GlassFurnace": "GLASSMAKER",
               "WoodFurnace": "BURN_WOOD", "Kiln": "POTTERY", "Jewelers": "CUT_GEM"}
ARMOUR = {"metal_mail_shirt", "metal_breastplate", "metal_helm", "metal_shield", "metal_greaves",
          "metal_high_boots", "metal_gauntlets"}
WEAPONS = {"metal_battle_axe", "metal_spear", "metal_mace", "metal_pick", "metal_bolts", "metal_crossbow", "ballista_arrowheads",
           "metal_trap_blades"}
CRAFTS = {"metal_flask", "metal_crafts", "metal_amulet", "metal_bracelet", "metal_ring", "metal_earring"}


from util import int_or_none as _int  # noqa: E402  (r6 c2) was a copy here


def _shop_of(recipe: str) -> str | None:
    from planner_orders import order_shop        # (recipe_shop, then stone at the mason's or crafter's)
    shop = order_shop(recipe)
    if shop:
        return shop
    if recipe in METAL_RECIPES or recipe.startswith("metal_"):
        return "MetalsmithsForge"
    if recipe == "mechanisms":
        return "Mechanics"
    if recipe.startswith("leather_"):
        return "Leatherworks"
    if recipe.startswith("cloth_") or recipe.startswith("silk_") or recipe.startswith("yarn_"):
        return "Clothiers"
    if recipe in ("ballista_parts", "catapult_parts", "ballista_arrows"):
        return "Siege"
    if recipe == "wheelbarrow":
        return "Carpenters"
    return None


def _labour_of(recipe: str, shop: str | None) -> str | None:
    if shop in ("MetalsmithsForge", "MagmaForge"):
        if recipe in ARMOUR:
            return "FORGE_ARMOR"
        if recipe in WEAPONS:
            return "FORGE_WEAPON"
        if recipe in CRAFTS:
            return "METAL_CRAFT"
        return "FORGE_FURNITURE"
    if shop == "Craftsdwarfs":
        if recipe.startswith("wood") or recipe == "wooden_cups":
            return "WOOD_CRAFT"
        if recipe.startswith("bone"):
            return "BONE_CARVE"
        if recipe.startswith("stone_"):
            return "STONE_CRAFT"
        return None
    if shop == "Masons" and recipe == "stone_blocks":
        return "STONECUTTER"
    return SHOP_LABOUR.get(shop or "")


def order_needs(recipe, action: dict | None = None, cfg: dict = PLANNER_CONFIG) -> dict:
    """What an order of this recipe takes: {input: (key, per item) or None,
    fuel: bool, shop: name or None, labour: token or None}. `key` names the
    stock: "bars:IRON", "boulders", "wood", "thread:plant", "cloth:yarn",
    "thread_plants", "leather"."""
    r = str(recipe or "")
    a = _d(action)
    need: dict = {"input": None, "fuel": False, "shop": _shop_of(r), "labour": None}
    hammer = r == "metal_war_hammer" and cfg.get("counter_kit_on", True)
    if r in METAL_RECIPES or hammer:
        mat = str(a.get("material") or "")
        metal = mat.split(":", 1)[1] if mat.upper().startswith("INORGANIC:") else ""
        per = int(_d(cfg.get("gear_bars")).get("weapons" if hammer else GEAR_KEY.get(r, ""), 1) or 1)
        need["input"] = (f"bars:{metal.upper()}" if metal else "bars", per)
    elif r.startswith("stone_") or r == "mechanisms":
        need["input"] = ("boulders", 1)
    elif r.startswith("wooden_") or r in WOOD_RECIPES:
        need["input"] = ("wood", 1)
    elif r in THREAD_KIND:
        need["input"] = (f"thread:{THREAD_KIND[r]}", 1)
    elif r in CLOTH_KIND:
        need["input"] = (f"cloth:{CLOTH_KIND[r]}", 1)
    elif r == "process_plants":
        need["input"] = ("thread_plants", 1)
    elif r.startswith("leather_"):
        need["input"] = ("leather", 1)
    shop = need["shop"]
    need["fuel"] = bool(shop in FUEL_SHOPS and r not in NO_FUEL)
    need["labour"] = "FORGE_WEAPON" if hammer else _labour_of(r, shop)
    return need


def _gross(key: str, s: dict) -> int | None:
    """How much of an input the fort has (None: the report doesn't say)."""
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    gear = _d(_d(s.get("military")).get("gear"))
    if key.startswith("bars:"):
        if "error" in gear:
            return None
        if "all_bars" in gear:                   # every metal (furniture in silver...)
            bars = _d(gear.get("all_bars"))
        elif "bars" in gear:
            # the weapon-grade ones only (all_bars is left out when the fort has
            # no bars at all, and by a bridge before 0.104.95): another metal is
            # unknown unless there are no bars of any kind
            bars = _d(gear.get("bars"))
            if bars and key[5:] not in bars and key[5:] not in GEAR_METALS:
                return None
        else:
            return None
        return int(bars.get(key[5:]) or 0)
    if key == "bars":
        return _int(st.get("metal_bars"))
    if key == "boulders":
        usable = _int(_d(s.get("stone_use")).get("usable"))
        return usable if usable is not None else _int(st.get("boulders"))
    if key == "wood":
        return _int(st.get("wood"))
    if key.startswith("thread:"):
        kinds = _d(su.get("thread_kinds"))
        return _int(kinds.get(key[7:])) if kinds else _int(st.get("thread"))
    if key.startswith("cloth:"):
        kinds = _d(su.get("cloth_kinds"))
        return _int(kinds.get(key[6:])) if kinds else _int(st.get("cloth"))
    if key == "thread_plants":
        v = _int(su.get("thread_plants"))
        return v if v is not None else _int(st.get("plants"))
    if key == "leather":
        return _int(st.get("leather"))
    return None


def _claimed(key: str, s: dict, cfg: dict, extra=(), exclude_id=None, only=None) -> int:
    """The input the AI's open orders (and this cycle's chosen ones, `extra`:
    work_order actions) will take: what's left of each times its per item.
    Crafts to sell count too: they give way by being taken off (planner_work_clash.sale_yields).
    (0.109.4) only: the recipes whose claims count (planner_gear_now.bars_yield)."""
    total = 0
    rows = [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("by_ai")
            and o.get("id") != exclude_id and (only is None or o.get("recipe") in only)]
    for o in rows:
        n = needs_of_row(o, cfg)
        if n["input"] and n["input"][0] == key:
            total += max(0, int(o.get("amount_left") or 0)) * n["input"][1]
    for a in extra:
        if only is not None and a.get("recipe") not in only:
            continue
        n = order_needs(a.get("recipe"), a, cfg)
        if n["input"] and n["input"][0] == key:
            total += max(0, int(a.get("amount") or 0)) * n["input"][1]
    return total


def needs_of_row(o: dict, cfg: dict = PLANNER_CONFIG) -> dict:
    return order_needs(o.get("recipe"), {"material": o.get("material")}, cfg)


def _free_shops(shop: str, s: dict) -> int | None:
    """Built, reachable workshops of the kind open to orders, with room for a
    job (None: the report doesn't list that kind: furnaces, an older bridge)."""
    kinds = SHOP_ALIASES.get(shop, (shop,))
    rows = [w for w in _l(_d(s.get("order_desk")).get("workshops"))
            if isinstance(w, dict) and str(w.get("type")) in kinds]
    if not rows:
        return None
    room = [w for w in rows if w.get("built", True) and not w.get("blocked")
            and int(w.get("jobs") or 0) < WORKSHOP_JOBS_MAX]
    reach = sum(1 for w in room if not w.get("unreachable"))
    # (0.105.48, A2-1) "out of reach" alone never holds an order: the flag
    # may come from a dwarf cut off, and a workshop with room is counted
    return reach if reach else len(room)


def _holders(labour: str, s: dict) -> int | None:
    """Citizens with the labour, where the report says (an AI order's waiting
    job, the labour's waiting work); None: not said."""
    best = None
    for o in _l(s.get("orders")):
        j = _d(_d(o).get("jobs"))
        if j.get("labor") == labour and _int(j.get("holders")) is not None:
            best = max(best or 0, j["holders"])
    for w in _l(_d(s.get("labor")).get("waiting")):
        if isinstance(w, dict) and w.get("labor") == labour and _int(w.get("holders")) is not None:
            best = max(best or 0, w["holders"])
    return best


def _fuel(s: dict) -> int | None:
    return _int(_d(s.get("supplies")).get("fuel"))


def snapshot(recipe, s: dict, action: dict | None = None, cfg: dict = PLANNER_CONFIG) -> dict:
    """The numbers an order of this recipe turns on, now (None: unknown)."""
    n = order_needs(recipe, action, cfg)
    shop = n["shop"]
    b = _d(s.get("buildings"))
    known = b.get("workshops") is not None or b.get("furnaces") is not None
    return {"inputs": _gross(n["input"][0], s) if n["input"] else None,
            "fuel": _fuel(s) if n["fuel"] else None,
            "workshop": (None if not shop or not known else
                         (0 if not _has_shop(b, shop) else _free_shops(shop, s))),
            # (fix148 O3) built workshops of the kind, free or not: a new one is a
            # change, a busy one coming free is not
            "shops": None if not shop or not known else _shops_built(shop, s, b),
            "labour": _holders(n["labour"], s) if n["labour"] else None}


def _shops_built(shop: str, s: dict, b: dict) -> int | None:
    """Built workshops of the kind (None: the report doesn't list that kind)."""
    if not _has_shop(b, shop):
        return 0
    kinds = SHOP_ALIASES.get(shop, (shop,))
    rows = [w for w in _l(_d(s.get("order_desk")).get("workshops"))
            if isinstance(w, dict) and str(w.get("type")) in kinds and w.get("built", True)]
    return len(rows) if rows else None


def _label(key: str) -> str:
    if key.startswith("bars:"):
        return f"{key[5:].replace('_', ' ').lower()} bars"
    if ":" in key:                                   # thread:plant -> plant thread
        kind, sort = key.split(":", 1)
        return f"{sort} {kind}"
    return {"bars": "metal bars", "boulders": "stone the masons may use", "wood": "logs",
            "thread_plants": "plants that give thread"}.get(key, key)


def order_feasible(recipe, s: dict, action: dict | None = None, cfg: dict = PLANNER_CONFIG,
                   extra=(), exclude_id=None, claims=True) -> dict:
    """{"ok": True} or {"ok": False, "missing": "inputs"|"fuel"|"workshop"|
    "labour", "what": words}. Unknown counts never hold an order."""
    n = order_needs(recipe, action, cfg)
    r = str(recipe or "")
    if n["input"]:
        key, per = n["input"]
        have = _gross(key, s)
        if have:                    # (0.110) less what the dwarves turned down
            from planner_stock_word import left_of
            live = left_of(key, s) if _d(_d(s.get("stock_word")).get("dead")).get(key) else None
            have = have if live is None else live
        if have is not None:
            from planner_years import anvil_first
            from planner_gear_now import bars_yield
            free = have if not claims or anvil_first(recipe, have, cfg) else have - _claimed(
                key, s, cfg, extra, exclude_id, bars_yield(r, s, cfg) if key.startswith("bars") else None)
            if free < per:
                label = _label(key)
                miss = {"ok": False, "missing": "inputs", "key": key, "have": have,
                        "what": f"{have} {label}, {have - free} of them claimed by the AI's open orders "
                                f"(one {r.replace('_', ' ')} takes {per})"}
                from planner_minds import slab_goes   # (0.107.2 minds) a memorial's stone isn't the blocks'
                if not slab_goes(s, cfg, _d(action), miss):
                    return miss          # (0.107.4) here, so its bench and its worker are still looked at
    shop = n["shop"]
    b = _d(s.get("buildings"))
    known = ((b.get("workshops") is not None or b.get("furnaces") is not None)
             and "buildings" not in _d(s.get("_errors")))         # (0.118) unread is not "no workshop"
    if shop and known:
        if not _has_shop(b, shop):
            return {"ok": False, "missing": "workshop", "what": f"no {shop} workshop"}
        free = _free_shops(shop, s)
        if free == 0:
            return {"ok": False, "missing": "workshop",
                    "what": f"no free {shop} workshop (each is full or blocked to orders)"}
    if n["fuel"]:
        magma = FUEL_SHOPS.get(shop or "")
        has_magma = magma and int({**_d(b.get("workshops")), **_d(b.get("furnaces"))}.get(magma) or 0) > 0
        fuel = _fuel(s)
        if not has_magma and (known or not magma) and fuel is not None and fuel <= 0:      # (0.118) unread is not "no magma"
            return {"ok": False, "missing": "fuel", "what": "no charcoal or coke (and no magma workshop of its kind)"}
    if n["labour"]:
        h = _holders(n["labour"], s)
        if h == 0:
            return {"ok": False, "missing": "labour", "what": f"no citizen has the {n['labour']} labour"}
    return {"ok": True}


def miss_key(recipe, material=None) -> str:
    """(0.105.48, A2-3) The same key from the order (as the bridge reports
    it) and from the action: a material only when it names one
    (INORGANIC:<STONE, GEM or METAL>, the only kind an action carries). Any
    stone ("INORGANIC"), a recipe's fixed material (GLASS_GREEN) and a meal's
    ingredient count read as a material (GLASS_CLEAR) are no material."""
    mat = str(material or "").upper()
    if not mat.startswith("INORGANIC:"):
        mat = ""
    return f"{recipe}|{mat}"


def twin_ahead(orders, o: dict):
    """(0.109) The AI's identical one-time order (recipe and material) this one waits behind, or None.
    DF puts one job of a kind at a bench: of two orders alike only the first has a job, the other none
    until that one is done (188 saved states of the six forts: 60 such sets, never two with a job). It was called stuck at 14 days, cancelled, and its recipe held up to 56 days as "no
    free workshop, or no material" (mechanisms, beds, buckets, barrels, bins)."""
    def one(x):
        return (isinstance(x, dict) and x.get("by_ai") and x.get("recipe") and not x.get("repeats")
                and x.get("active") and x.get("validated") is not False)
    if not one(o) or _int(_d(o.get("jobs")).get("n")):
        return None
    key = miss_key(o["recipe"], o.get("material"))
    return next((x for x in _l(orders) if x is not o and one(x) and x.get("id") != o.get("id")
                 and (_int(_d(x.get("jobs")).get("n")) or 0) > 0
                 and miss_key(x["recipe"], x.get("material")) == key), None)


def _book(memory) -> dict:
    book = getattr(memory, "order_loop", None)
    if not isinstance(book, dict):
        book = {}
        try:
            memory.order_loop = book
        except AttributeError:
            pass
    book.setdefault("misses", {})
    return book


def _changed(rec: dict, now_snap: dict) -> bool:
    """The thing that was missing when the order was cancelled has grown.
    (fix148 O3) Never once the same order got stuck twice running: the hold
    then runs its time (pig_iron, smelt_ore placed again every ~15 min)."""
    if int(_int(rec.get("n")) or 1) >= 2:
        return False
    was = _d(rec.get("snap"))
    miss = rec.get("missing")

    def up(k, much=False):
        a, b = _int(was.get(k)), _int(now_snap.get(k))
        if a is None or b is None:
            return False
        return b >= a * 1.25 + 1 if much else b > a
    if miss in ("inputs", "fuel", "workshop", "labour"):
        return up(miss)
    # nothing visibly missing at the cancel: a new workshop of the kind, or a
    # quarter more of the input, fuel or workers (a log more among 600, a bar
    # of fuel more or a busy workshop coming free isn't a change: fix148 O3)
    return (up("shops") or up("inputs", much=True) or up("fuel", much=True)
            or up("labour", much=True))


def _miss_for(memory, recipe, material) -> dict | None:
    misses = _d(_d(getattr(memory, "order_loop", None)).get("misses"))
    rec = misses.get(miss_key(recipe, material))
    if not isinstance(rec, dict) and material:
        rec = misses.get(miss_key(recipe))         # booked without its material (an older bridge)
    return rec if isinstance(rec, dict) else None


def hold_lifted(p, s: dict, memory, cfg: dict = PLANNER_CONFIG) -> bool:
    """The older recipe hold (stuck_cancelled) gives way once what was missing
    at the cancel has come (bars arrived): booked here and changed since."""
    a = p.action
    rec = _miss_for(memory, a.get("recipe"), a.get("material"))
    return bool(rec) and _changed(rec, snapshot(a.get("recipe"), s, a, cfg))


def _supply_kept(s: dict, recipe: str, cfg: dict) -> bool:
    try:
        from planner_core import supply_order_kept
        return bool(supply_order_kept(s, recipe, cfg))
    except Exception:       # (never stops the gate)
        return False


LAVISH_NEEDS = 4        # (0.107.1) solid ingredients a lavish meal takes


def order_gate(p, s: dict, memory, cfg: dict, now: int, allowed=()) -> str | None:
    """None: the order may go. Else why it's held (select() lists it)."""
    a = p.action
    if a.get("type") != "work_order":
        return None
    from planner_stock_word import order_held          # (0.110) a heap the dwarves turned down; the reserves' orders too
    held_ = order_held(p, s, cfg, [q.action for q in allowed if q.action.get("type") == "work_order"])
    if held_:
        return held_
    a = p.action
    if p.rule in ORDER_CHECK_EXEMPT:
        return None
    from planner_order_life import never_held          # (0.110) none of its orders ever made a piece
    held_ = never_held(p, s, memory, cfg, now)
    if not held_:
        from planner_order_life import rested          # (0.113) ordered and taken off: a rest, whoever asks
        held_ = rested(p, s, memory, cfg, now)
    if not held_:
        from planner_order_hands import hands_held     # (0.110) luxury waits while the benches wait for hands
        held_ = hands_held(p, s, memory, cfg)
    if held_:
        return held_
    a = p.action
    if not cfg.get("order_check", True):
        return None
    recipe = str(a.get("recipe"))
    extra = [q.action for q in allowed if q.action.get("type") == "work_order"]
    from planner_built import link_order
    link = link_order(p, s, cfg)
    # (0.118) made again (_order_remake_rule): the order taken off for it in this cycle claims nothing. Nine stone orders
    # whose stone nobody could reach were cancelled to be made again in any stone, and not one was: held as
    # an order that stood still (planner_select), and with little stone by their own claim here
    gone = {q.action.get("order_id") for q in allowed if q.rule == p.rule == "order_remake"}
    if gone:
        s = dict(s, orders=[o for o in _l(s.get("orders")) if _d(o).get("id") not in gone])
    chk = order_feasible(recipe, s, a, cfg, extra=extra, claims=not link)
    if not chk["ok"]:
        return f"{p.rule}: no {recipe} order: {chk['what']}"
    from planner_core_base import MEAL_RECIPES
    from planner_newfields import nothing_for
    if recipe in MEAL_RECIPES and nothing_for(s, recipe):      # (0.116) two such orders stood 50 days in a new fort
        return f"{p.rule}: no {recipe} order: no food in store that a cook may take"
    from planner_fuel_share import share_held             # (0.117) one fuel a job: not twice the same
    held_ = share_held(p, s, memory, cfg, extra)
    if held_:
        return held_
    a = p.action
    if recipe == "prepare_lavish_meal" and p.rule != "food":
        # (0.107.1) cooked to be worth more: four of the worthier ingredients a meal (the bridge
        # counts them; 23 Dec: 2 to 6 in store, "needs unrotten cookable solid item" for 56 days)
        kept = _d(s.get("farms_kitchen")).get("cheap_kept")
        if isinstance(kept, int) and not isinstance(kept, bool):
            if kept < LAVISH_NEEDS:
                return (f"{p.rule}: no {recipe} order: {kept} of the {LAVISH_NEEDS} meat, cheese, flour or other "
                        "worthy ingredients one takes are in store")
            if isinstance(a.get("amount"), int) and a["amount"] > kept // LAVISH_NEEDS:
                p.action = dict(a, amount=kept // LAVISH_NEEDS)
    rec = _miss_for(memory, recipe, a.get("material"))
    if link:                # (0.109) a gate with no lever, for want of 2 mechanisms (D 49 days, A 36): no more than those
        held = order_feasible(recipe, s, a, cfg, extra=extra)["ok"] is False or rec
        if held and isinstance(a.get("amount"), int) and a["amount"] > link:
            p.action = dict(a, amount=link)
        rec = None
    if rec:
        from planner_stock_word import heap_frees
        if heap_frees(memory, a, rec.get("tick"), s, cfg):
            rec = None      # (0.110) its heap was written off for it: that was the hold
    if rec and isinstance(rec.get("tick"), int) and _supply_kept(s, recipe, cfg):
        rec = None          # (r1g8) drink and meals short or under the alarm: no stuck hold
    if rec and isinstance(rec.get("tick"), int):
        days = (now - rec["tick"]) // TICKS_PER_DAY
        wait = int(cfg.get("order_miss_days", 56))
        from planner_order_life import hold_over
        if hold_over(p, days, s, cfg):
            return None
        if 0 <= days < wait and not _changed(rec, snapshot(recipe, s, a, cfg)):
            what = rec.get("what") or "nothing the report shows"
            return (f"{p.rule}: the AI's {recipe} order was cancelled as stuck {days} day(s) ago ({what}): "
                    f"ordered again once that changes, or in {wait - days} day(s)")
    return None


def approve_on_place(memory, cfg: dict, now: int) -> bool:
    """The AI approved its own orders not long ago (the manager doesn't get to
    them): its new ones are approved as they're placed."""
    t = _d(getattr(memory, "order_loop", None)).get("approved")
    return isinstance(t, int) and 0 <= now - t < int(cfg.get("approve_on_place_days", 112)) * TICKS_PER_DAY


def approve_repeat(memory, waiting_ids, cfg: dict, now: int) -> bool:
    """The orders waiting now are the very ones the AI approved within
    `approve_after_days`: the approval didn't hold, approving again is a loop."""
    book = _d(getattr(memory, "order_loop", None))
    t = book.get("approved")
    ids = {str(i) for i in _l(book.get("approved_ids"))}
    return (isinstance(t, int) and 0 <= now - t < int(cfg.get("approve_after_days", 3)) * TICKS_PER_DAY
            and bool(waiting_ids) and {str(i) for i in waiting_ids} <= ids)


def note_order_loop(p, r: dict, s: dict, memory, now: int, cfg: dict = PLANNER_CONFIG) -> None:
    """record(): a stuck cancel of the AI's order books what was missing then
    (and the snapshot); an approve_orders that went through books its time and
    the orders it approved."""
    a = p.action
    if r.get("ok") is not True or memory is None or r.get("dry_run"):
        return
    book = _book(memory)
    if a.get("type") == "work_order":
        from planner_stock_word import note_own
        note_own(p, r, s, memory, cfg)
        return
    if a.get("type") == "approve_orders":
        book["approved"] = now
        book["approved_ids"] = [str(o.get("id")) for o in _l(s.get("orders"))
                                if isinstance(o, dict) and o.get("by_ai") and o.get("validated") is False][:200]
        return
    # (0.118) only what says it was stuck: a spare copy taken off under the same rule booked the recipe's 56-day hold as
    # well (116 copies in the games of 24 to 26 Dec). And an order that was gone already had ended by itself
    if a.get("type") != "cancel_work_order" or not a.get("stuck") or r.get("cancelled") is False:
        return
    o = next((o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("id") == a.get("order_id")), None)
    recipe = (o or {}).get("recipe") or a.get("stuck")
    if not recipe:
        return
    material = (o or {}).get("material")
    from planner_stock_word import note_stuck
    note_stuck(memory, recipe, material, o, s, now, cfg)          # (0.110) by material; a heap nobody took from is written off
    act = {"recipe": recipe, "material": material}
    chk = order_feasible(recipe, s, act, cfg, exclude_id=a.get("order_id"))
    jobs = _d((o or {}).get("jobs"))
    why = chk.get("what") if not chk["ok"] else (jobs.get("why") or "")
    if not why and o:
        from planner_core import order_job_state
        why = order_job_state(o)
    # (fix148 O3) stuck again soon after the last time: counted (no lift at 2)
    prev = _d(book["misses"].get(miss_key(recipe, material)))
    n = 1
    if isinstance(prev.get("tick"), int) and 0 <= now - prev["tick"] < int(cfg.get("stuck_again_days", 90)) * TICKS_PER_DAY:
        n = int(_int(prev.get("n")) or 1) + (prev.get("id") != a.get("order_id"))      # (0.110 r3) one order counts once
    book["misses"][miss_key(recipe, material)] = {
        "tick": now, "missing": chk.get("missing"), "what": str(why or "")[:160],
        "snap": snapshot(recipe, s, act, cfg), "n": n, "id": a.get("order_id")}
    # bounded: the oldest dropped past 200 recipes
    if len(book["misses"]) > 200:
        for k in sorted(book["misses"], key=lambda k: _d(book["misses"][k]).get("tick") or 0)[:-200]:
            book["misses"].pop(k, None)


def drink_fruit_rule(s: dict, memory, proposals: list, cfg: dict = PLANNER_CONFIG) -> None:
    """(0.99.5) An AI fruit brew with no fermentable fruit only ties up the
    stills (each job is made, then cancelled): cancel it. (fix148 O4) The
    bridge counts only fruit no job holds (brewable_growths), so the brew's
    own jobs read as "no fruit" and the drink rule's new order was cancelled
    at once (orders 2291-2302 in 7 min): an order with jobs open, or any while
    the drink rule ordered lately (a game day, at least 5 real minutes), is
    left be. The cancel is "stuck": the drink rule's stuck wait then applies."""
    from planner_core import Proposal, abs_tick
    import planner_backoff
    if _d(s.get("supplies")).get("brewable_growths") != 0:
        return
    lf = _d(getattr(memory, "last_fired", None)).get("drink")
    grace = max(TICKS_PER_DAY, planner_backoff.real_ticks(s, 5))
    if isinstance(lf, int) and 0 <= abs_tick(s) - lf < grace:
        return
    for o in _l(s.get("orders")):
        if (isinstance(o, dict) and o.get("by_ai") and o.get("recipe") == "brew_drink_from_fruit"
                and (o.get("amount_left") or 0) > 0 and isinstance(o.get("id"), int)
                and not int(_int(_d(o.get("jobs")).get("n")) or 0) > 0):
            growths = _d(s.get("stocks")).get("plant_growths", 0)
            # (0.110) one that brewed what fruit there was is done, not stuck: its recipe is not held for it
            some = _d(cfg).get("orders_end_on", True) is not False \
                and (_int(o.get("amount_total")) or 0) > (_int(o.get("amount_left")) or 0)
            proposals.append(Proposal("drink_fruit", {"type": "cancel_work_order", "order_id": o["id"],
                                                      **({} if some else {"stuck": "brew_drink_from_fruit"})},
                                      f"no fruit a still can brew ({growths} growths, none fermentable): "
                                      "cancel the fruit brew, its jobs only tie up the stills", 2))
            break
