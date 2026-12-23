"""(0.107 years) What kept forts of 30 to 100 dwarves standing still in years 2 to 5.

Six forts, 5 Dec 2026, 0.105.150, five game years each; the 76 season reports from
252 on walked through the 0.107.0 planner:

  * cloth      30 to 50 of 90 dwarves had no trousers, shoes or shirt from 252 to the
               end. The cloth rule counted all thread together: A had 6 to 14 that no
               loom could take (the hospital's, webs not collected, thread claimed), so
               it asked for a weave of plant thread it had none of, the order check
               held it, and the 3 to 20 fibre plants in store were never processed:
               3 plant cloth, the moods' reserve, for three years, and DFHack's
               tailor, which sews for whoever lacks a piece, had nothing to sew. (D, by
               chance under 3 thread in all, went on to 52.) Each kind of thread is now
               counted by itself: plant thread woven, else fibre plants processed; silk
               and yarn woven beside it, wool shorn.
  * fibre      one plot at most grew a fibre crop, of 11 to 34, and only once the store
               had no fibre plant at all (E held 47 hemp seeds). While many lack
               clothes, one plot more for each years_fibre_per dwarves.
  * mandates   26 of the 28 "make" mandates seen in the reports were for things the AI
               has a recipe for but no table said so (quivers, catapult parts, helms,
               axes, amulets...): left unmet, for which DF jails a dwarf of the fort.
  * anvil      a second forge waits for an anvil, one bar of iron, and every bar was
               spoken for by the arms orders of the one forge: held in 15 of the
               reports. The anvil goes first.
  * slots      three steps a cycle, a game day, for 7 dwarves or 100: 17 steps on
               average were put off each cycle in the forts of 50 and more (gems, dairy,
               mechanisms, bedrooms, digging). One more slot from 50 dwarves, a second
               from 80; never while the alarm is up.

Each has its switch in CONFIG; years_on off, or a key left out: as before.
State, memory.ext["years"]: {"fibre": tick of the last plots asked}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, _best_metal, abs_tick, queued, thread_plants_here, wool_route

__all__ = ["CONFIG", "on", "slots_cfg", "slots_for", "cloth_orders", "fibre_plots", "fibre_due", "record", "mandate_recipe",
           "anvil_first"]

CONFIG = {
    "years_on": True,
    "years_cloth": True,
    "years_fibre": True,
    "years_fibre_per": 30,             # one fibre plot, and one more for each this many dwarves...
    "years_fibre_max": 4,              # ...at most, and never more than a quarter of the plots
    "years_fibre_meals": 3,            # meals a dwarf in store, or the plots stay with food
    "years_fibre_days": 28,            # between two askings
    "years_mandates": True,
    "years_anvil": True,
    "years_anvil_bars": 3,             # bars of the metal in store before the anvil takes one that is spoken for
    "years_slots": True,
    "years_slots_pop": [50, 80],       # one slot a cycle more from each of these
}

# item (and its subtype) of a mandate -> recipe; the plain furniture is in planner_core_base.MANDATE_RECIPES
MANDATES = {"QUIVER": "leather_quiver", "CATAPULTPARTS": "catapult_parts", "BALLISTAPARTS": "ballista_parts",
            "AMULET": "stone_amulet", "BRACELET": "stone_bracelet", "RING": "stone_ring", "EARRING": "stone_earring",
            "GOBLET": "stone_mugs", "CRUTCH": "wooden_crutch", "SPLINT": "wooden_splint", "TRAPPARTS": "mechanisms",
            "HATCH_COVER": "stone_hatch_cover", "FLOODGATE": "stone_floodgate"}
SUBTYPES = {"ITEM_WEAPON_AXE_BATTLE": "metal_battle_axe", "ITEM_WEAPON_SPEAR": "metal_spear",
            "ITEM_WEAPON_MACE": "metal_mace", "ITEM_WEAPON_PICK": "metal_pick",
            "ITEM_WEAPON_CROSSBOW": "wooden_crossbow", "ITEM_ARMOR_MAIL_SHIRT": "metal_mail_shirt",
            "ITEM_ARMOR_BREASTPLATE": "metal_breastplate", "ITEM_ARMOR_LEATHER": "leather_armor",
            "ITEM_HELM_HELM": "metal_helm", "ITEM_HELM_CAP": "leather_cap", "ITEM_PANTS_GREAVES": "metal_greaves",
            "ITEM_PANTS_LEGGINGS": "leather_leggings", "ITEM_GLOVES_GAUNTLETS": "metal_gauntlets"}
NO_EXTRA = ("soldier_swap",)            # each swap starts a new man on a whole new kit
JEWELLERY = ("AMULET", "BRACELET", "RING", "EARRING")


def on(cfg, key: str) -> bool:
    return bool(_d(cfg).get("years_on") and _d(cfg).get(key))


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _citizens(s: dict) -> int:
    return _n(_d(s.get("dwarves")).get("total"))


# --- slots ------------------------------------------------------------------------------

def slots_cfg(s: dict, cfg: dict) -> dict:
    """The config select() works with: more steps a cycle in a big, quiet fort."""
    base = _n(_d(cfg).get("max_actions_per_cycle"))
    if not on(cfg, "years_slots") or base <= 0 or _d(s).get("civ_alert") is not False:
        return cfg
    extra = sum(1 for x in _l(cfg.get("years_slots_pop")) if _citizens(s) >= _n(x) > 0)
    return dict(cfg, max_actions_per_cycle=base + extra, _years_extra=extra) if extra else cfg


def slots_for(p, cfg: dict) -> int:
    """The steps a cycle as this step sees them: the added ones are for work, not for moving soldiers about."""
    limit = cfg["max_actions_per_cycle"]
    return limit - _n(cfg.get("_years_extra")) if p.rule in NO_EXTRA else limit


# --- cloth ------------------------------------------------------------------------------

def cloth_orders(s: dict, cfg: dict, cloth: int, want: int, batch: int) -> Proposal | None | bool:
    """The next order of the cloth chain, by kind of thread; None: nothing to do
    now; False: not for this rule (switched off, or no thread by kind reported)."""
    su = _d(s.get("supplies"))
    if not on(cfg, "years_cloth") or not isinstance(su.get("thread_kinds"), dict) or not su["thread_kinds"]:
        return False
    import planner_mood_kit as MK
    from planner_comfort import clothes_short
    from planner_mood_help import dead_order, usable_thread
    rank = 3 if clothes_short(s, cfg) else 5
    th = usable_thread(s, cfg)
    head = f"only {cloth} cloth (the fort wants {want})"

    def order(recipe: str, n: int, why: str) -> Proposal | None:
        if n < 1 or queued(s, {recipe}) or dead_order(s, recipe, cfg):
            return None
        return Proposal("cloth", {"type": "work_order", "recipe": recipe, "amount": n}, f"{head}: {why}", rank, True)

    short = max(1, want - cloth)
    plant, plants = _n(th.get("plant")), _n(su.get("thread_plants"))
    steps = [("weave_plant_cloth", min(plant, batch, short), f"weave the {plant} plant thread")]
    if thread_plants_here(s):
        n = min(plants or batch, batch)
        steps.append(("process_plants", n, f"no plant thread to weave but {plants or 'some'} fibre plant(s) in store: "
                                           "process them for thread" if not plant else
                                           f"{plants or 'some'} fibre plant(s) in store: process them for thread"))
    for k in ("silk", "yarn"):
        steps.append((f"weave_{k}_cloth", min(_n(th.get(k)), batch, short), f"weave the {_n(th.get(k))} {k} thread"))
    if wool_route(s):
        steps.append(("shear_creature", min(5, _n(su.get("shearable_ready") or su.get("shearable"))),
                      "shear the animals with wool on them"))
    wool = _n(_d(MK.stock(s)).get("wool"))
    if wool > 0:
        steps.append(("spin_thread", min(5, wool), "spin the wool into thread"))
    return next((p for p in (order(*x) for x in steps) if p is not None), None)


# --- fibre plots --------------------------------------------------------------------------

def _crops(s: dict) -> dict:
    return {k: c for k, c in _d(_d(s.get("farms")).get("crops")).items() if isinstance(c, dict) and c.get("thread")}


def fibre_plots(s: dict, cfg: dict) -> int:
    """Plots that should grow a fibre crop now: 0 unless many lack clothes, cloth is short,
    and food and drink are not."""
    if not on(cfg, "years_fibre") or {"needs", "stocks", "farms", "supplies"} & set(_d(s.get("_errors"))):
        return 0
    from planner_comfort import clothes_short
    from planner_farms import drink_known_short
    st, n = _d(s.get("stocks")), _citizens(s)
    want = max(cfg["cloth_min"], n * cfg["cloth_per_dwarf"])
    if (not n or not clothes_short(s, cfg) or not isinstance(st.get("cloth"), int) or st["cloth"] >= want
            or drink_known_short(s, cfg) or _n(st.get("prepared_meals")) < n * cfg["years_fibre_meals"]
            or _n(_d(s.get("supplies")).get("thread_plants")) >= n
            or not any(_n(c.get("seeds")) > 0 for c in _crops(s).values())):
        return 0
    plots = _n(_d(s.get("farms")).get("built") or _d(s.get("farms")).get("plots"))
    return max(0, min(1 + n // max(1, _n(cfg["years_fibre_per"])), _n(cfg["years_fibre_max"]), plots // 4))


def fibre_due(s: dict, memory, cfg: dict, want: int) -> bool:
    """Fewer fibre plots than wanted this season, and not asked for lately."""
    if want <= sum(_n(c.get("planted")) for c in _crops(s).values()):
        return False
    last = _d(_d(getattr(memory, "ext", None)).get("years")).get("fibre")
    return not isinstance(last, int) or not 0 <= abs_tick(s) - last < _n(cfg["years_fibre_days"]) * TICKS_PER_DAY


def record(action, reply, memory, now) -> None:
    """The plots asked for: not again for years_fibre_days, whatever the answer."""
    a = _d(action if isinstance(action, dict) else getattr(action, "action", None))
    if a.get("type") != "set_farm_crops" or not a.get("thread_plots") or a.get("dry_run") or not isinstance(now, int):
        return
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    memory.ext.setdefault("years", {})["fibre"] = now


# --- mandates and the anvil -------------------------------------------------------------------

def mandate_recipe(m: dict, s: dict, cfg: dict, notes: list) -> tuple:
    """(recipe, metal) for a mandate the furniture table has none for; (None, None): no recipe;
    ("", None): there is one, but not the metal yet (said)."""
    if not on(cfg, "years_mandates"):
        return None, None
    item, token = str(m.get("item") or ""), str(m.get("material_token") or "")
    recipe = SUBTYPES.get(str(m.get("subtype") or "")) or MANDATES.get(item)
    if item in JEWELLERY and token.startswith("INORGANIC:") and not m.get("material_is_stone"):
        return f"metal_{item.lower()}", token
    if not recipe or not recipe.startswith("metal_"):
        return recipe, None
    metal = _best_metal(s, _n(m.get("remaining")) or 1, token or None)
    if metal is None:
        notes.append(f"mandate for {item.lower()}: not enough weapon-grade metal bars: made once the smelters have them")
        return "", None
    return recipe, metal


def anvil_first(recipe, have, cfg: dict) -> bool:
    """The anvil of a waiting forge takes a bar the arms orders have claimed."""
    return recipe == "metal_anvil" and on(cfg, "years_anvil") and _n(have) >= _n(cfg.get("years_anvil_bars"))
