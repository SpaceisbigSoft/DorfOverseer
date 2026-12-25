"""The ruler's charter (dev109): what a fort is, chosen once, and what it changes.

    facts(state, ...)                       what the site, stone, neighbours and founders say (a founding's FACTS)
    seeds(facts, seed)                      a few leads to choose a character from
    scripted_charter(state, seed, others)   a charter with no AI at all
    apply(charter, memory, state, cfg)      the charter put to work -> {"applied", "held"}
    sync(memory, state, cfg)                each cycle: applied, or taken back (planner_design.design_rule)
    taboo_filter(s, ctx, proposals, notes)  the taboo kept in the plan, its cost counted (features/f_charter.py)
    distance(a, b)                          in how many of FIELDS two charters differ (0-8)

What it moves, and by what road:
  grammar   the design language's hall shape, motif, stone and size (design.current lays it over the
            language the rules wrote) and the spacing of new levels. Only new levels: one started keeps
            its style. Nothing at Design = Scripts: that switch is the owner's.
  plan      the order of the halls: a bonus on the build ladder (planner_growth.ladder_score). By itself
            that moves little (docs/ruler-catalog.md question 2); the ruler's agenda takes order(charter).
  stance    the ruler's first stance, for one season.
  danger    a small lean (at most 15) on Caution, Fortification, Engineering, Outsiders or Grandeur in the
            weights engine, as a site's own leanings: it settles the style of gates, traps and level doors.
            Never tactics, never Militarism, never downwards on Caution or Fortification, and never against
            a slider the owner moved the other way.
  taboo     see TABOO_WORDS: each is kept in the plan and has a cost that is counted.
ambition, obsession and voice are words for the AI and the player: no code reads them.

The applied part is memory.culture["charter"] (saved with the fort's culture), the taboo's cost
memory.ext["charter"]. Pure: no game access, no tokens; planner modules are imported inside functions.
"""

from __future__ import annotations

import hashlib
import json

import customs
import design
import nature
from ruler_turn import ROW_KINDS, STANCES, TABOOS
from util import as_dict as _d, as_list as _l

DAY = 1200
SEASON = 84 * DAY
DANGERS = ("hides", "holds", "baits", "duels")

# --- the grammar: only what lua/ai-layouts.lua draws apart (tests/test_109_ruler_charter.py) ---------
SHAPES = tuple(design.HALLS)
# One motif for each form motif_mask draws: design.MOTIFS has 17 names for 6 forms (an axe and a
# hammer are both drawn as the cross), so offering all of them would promise a difference nobody sees.
MOTIFS = ("none", "ring", "cross", "spiral", "star", "wave")
STONES = ("dark", "light", "warm", "cool")
SPACINGS = ("close", "even", "wide")
SPACING_SHIFT = {"close": -60, "even": 0, "wide": 60}       # on the Spacing slider
SPACING_SCALE = {"close": 90, "even": 100, "wide": 120}     # the halls' size in % (design.SCALE: 80-150)
# (never "wide": it shortens the main halls too, and a big dining hall then fits on no floor)
SHAPE_ASPECT = {"plain": "long", "rounded": "long", "pillared": "square", "octagonal": "square", "round": "square",
                "cruciform": "square", "nave": "long"}
# how bedrooms and workshops stand together (lua/ai-layouts-rooms.lua ROOM_PLANS); plain: the usual rows
SHAPE_ROOMS = {"rounded": "crescent", "pillared": "court", "octagonal": "honeycomb", "round": "rotunda",
               "cruciform": "cross", "nave": "nave"}
MOTIF_ARMS = {"ring": "ring", "spiral": "ring", "cross": "cross", "star": "cross"}     # else a corridor

LADDER = {"temple": "temple", "jail": "jail", "archery": "archery", "library": "library", "tavern": "tavern",
          "dining": "great hall", "garden": "garden", "memorial": "memorial", "barracks": "barracks"}
ORDER_BONUS = (3.0, 2.5, 2.0, 1.5, 1.0, 0.5)                # season.RAISE_BONUS at most

LEANS = {"hides": {"caution": 15, "outsiders": -10}, "holds": {"fortification": 15},
         "baits": {"engineering": 15, "caution": 5}, "duels": {"grandeur": 10, "outsiders": -10}}

NO_WOOD, NO_ARMS, NO_STATUES, NO_SURFACE = customs.TABOO_WOOD, customs.TABOO_ARMS, customs.TABOO_STATUES, \
    customs.TABOO_SURFACE
TABOO_WORDS = {
    NO_WOOD: "cabinets, chests, stands and bookcases in stone or metal only; they wait when "
             "there is none. Tables, chairs, beds, doors and coffins are free, and all of it while the fort is young.",
    NO_ARMS: "spare helms, armour and shields are never sold, so caravans are paid in crafts and meals.",
    NO_STATUES: "no statues in new halls or nobles' rooms and no statue garden, so less value and less to admire.",
    NO_SURFACE: "no tower, ziggurat, garden court or field hall, and no new level at the surface.",
}
COST_UNIT = {NO_WOOD: "pieces of furniture not made of wood", NO_ARMS: "helms, armour and shields kept from sale",
             NO_STATUES: "statues and gardens gone without", NO_SURFACE: "buildings above ground gone without"}
COST_AGAIN = 28 * DAY         # the same refusal, repeated each cycle, counts once in this long
COST_KEYS = 12
STONE_QUEUE = 12               # so many of a piece on order in stone: more wouldn't come sooner, the wooden one waits

FIELDS = ("taboo", "danger", "stance", "shape", "stone", "motif", "spacing", "plan")


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e12 else 0


def _h(*parts) -> int:
    return int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:12], 16)


def _pick(options, *seed):
    options = list(options)
    return options[_h(*seed) % len(options)] if options else None


def _traits(state) -> dict:
    return _d(_d(_d(state).get("settings")).get("traits"))


def _now(state) -> int:
    from planner_core import abs_tick
    try:
        return int(abs_tick(_d(state)))
    except Exception:  # noqa: BLE001  (a report without a date)
        return 0


# --- the facts of a founding ----------------------------------------------------------------------------

def _tones(state) -> tuple[list[dict], set]:
    from culture import _tone
    stones, tones = [], set()
    for st in _l(_d(state).get("stone_types")):
        st = _d(st)
        rgb = st.get("rgb")
        if not isinstance(st.get("token"), str) or _n(st.get("count")) <= 0:
            continue
        here = []
        if isinstance(rgb, (list, tuple)) and len(rgb) >= 3 and all(isinstance(c, (int, float)) for c in rgb):
            t = _tone(rgb)
            here = [k for k in STONES if t.get(k)]
        tones.update(here)
        stones.append({"name": str(st.get("name") or st["token"])[:30], "count": _n(st["count"]), "tone": here})
    stones.sort(key=lambda x: (-x["count"], x["name"]))
    return stones[:6], tones


def taboos(state) -> list[str]:
    """The taboos that would cost this fort something: one its sliders keep anyway is no sacrifice."""
    import masterplan
    t = _traits(state)
    out = [NO_WOOD]
    if _n(t.get("trade")) > -50:
        out.append(NO_ARMS)
    out.append(NO_STATUES)
    if not masterplan.underground_only(t) and not customs.has(t, "hidden_hold") and _builds_above(state, t):
        out.append(NO_SURFACE)
    return out


def _builds_above(state, traits: dict) -> bool:
    """Would this fort ever build above ground? A field or market hall, a garden court or a surface landmark
    in its own language; an Architect builds every library landmark, towers too."""
    if design.mode(state) == "architect":
        return True
    try:
        import design_rules
        import planner_construct
        import planner_garden
        from planner_core import PLANNER_CONFIG as cfg
        with customs.taboo_lifted():
            built = {"settings": {"traits": traits}, "buildings": {"other": {"TradeDepot": 1}}}
            if planner_construct.hall_kind(built, traits, cfg) or planner_garden.court_wanted(traits, cfg):
                return True
        if design.mode(state) == "scripts":
            return False
        lang = design_rules.rule_language(traits, {}, _d(state), "fort")
        return any(_d(w).get("kind") in design_rules.SURFACE_KINDS for w in _l(lang.get("landmarks")))
    except Exception:  # noqa: BLE001  (not known: not offered)
        return False


def grammar(state) -> dict:
    """The grammar lists for this fort. Stone: the tones seen on hand; all four while fewer than two are
    known (a founding has no stone yet), since a tone that never turns up falls back to the commonest."""
    _stones, tones = _tones(state)
    return {"shape": list(SHAPES), "motif": list(MOTIFS), "spacing": list(SPACINGS),
            "stone": [x for x in STONES if x in tones] if len(tones) >= 2 else list(STONES)}


def facts(state, kinds=None) -> dict:
    """What a founding may choose from and what it should know, from the report. Text of the game is data."""
    from digest import game_text
    s = _d(state)
    stones, _tones_ = _tones(s)
    water, dip, taste = _d(s.get("water")), _d(s.get("diplomacy")), _d(s.get("citizens_taste"))
    low = _d(_d(s.get("map")).get("dwarves")).get("z_bottom")
    caverns = [low - _d(c)["z_top"] for c in _l(_d(s.get("map")).get("layers"))
               if str(_d(c).get("name")).startswith("Cavern") and isinstance(_d(c).get("z_top"), int)
               and isinstance(low, int) and _d(c)["z_top"] < low]
    ores = _d(_d(s.get("industry")).get("ores"))
    site = {"fort": game_text(_d(s.get("fort")).get("name") or "", 40),
            "running_water": any(_d(b).get("kind") == "river" for b in _l(water.get("bodies"))),
            "magma_known": _n(_d(water.get("magma")).get("tiles")) > 0,
            "first_cavern_levels_down": min(caverns) if caverns else None,
            "ore_seen": [str(k)[:20].lower() for k, v in sorted(ores.items(), key=lambda kv: -_n(_d(kv[1]).get("tiles")))
                         if _n(_d(v).get("tiles")) > 0][:6],
            "trees_the_elves_allow": dip.get("tree_cap") if isinstance(dip.get("tree_cap"), int) else None}
    civs = [{"name": game_text(_d(c).get("name") or "", 40), "race": str(_d(c).get("race") or "")[:20].lower(),
             "relation": str(_d(c).get("relation") or "")[:20]} for c in _l(dip.get("civs"))[:6]]
    land = nature.lead(s)                   # (0.109 u4) what lies beside the first stair, to build by
    if land:
        site["nature"] = land
    likes = _d(taste.get("likes"))
    founders = {"adults": _n(_d(s.get("dwarves")).get("adults")),
                "professions": sorted(str(k)[:30] for k in _d(_d(s.get("dwarves")).get("professions")))[:10],
                "leader": next((game_text(_d(n).get("name") or "", 60) for n in _l(s.get("nobles"))), None),
                "dreams": [str(k).replace("_", " ").lower()[:40] for k, _v in
                           sorted(_d(taste.get("dreams")).items(), key=lambda kv: (-_n(kv[1]), str(kv[0])))[:3]],
                "lean_to": [str(k)[:20] for k, _v in
                            sorted(_d(taste.get("leanings")).items(), key=lambda kv: (-_n(kv[1]), str(kv[0])))[:3]],
                "love": [game_text(_d(x).get("name") or "", 30) for k in ("materials", "creatures")
                         for x in _l(likes.get(k))[:2]]}
    lists = [k for k in kinds if isinstance(k, str) and k] if isinstance(kinds, (list, tuple)) else []
    return {"site": site, "stones_on_hand": stones or "none yet: a tone that never turns up falls back to the "
                                                       "commonest stone",
            "neighbours": civs, "founders": founders, "grammar": grammar(s), "row_kinds": lists or list(ROW_KINDS),
            "taboos": taboos(s), "taboo_means": {t: TABOO_WORDS[t] for t in taboos(s)},
            "look_follows_the_charter": design.mode(s) != "scripts"}


def seeds(fact: dict, seed) -> list[str]:
    """Leads for a founding, the same for the same fort and different for its sisters."""
    f = _d(fact)
    site, people = _d(f.get("site")), _d(f.get("founders"))
    out = []
    war = [_d(c) for c in _l(f.get("neighbours")) if "war" in str(_d(c).get("relation")).lower()]
    if war:
        out.append(f"{war[0].get('name')} ({war[0].get('race')}) is at war with the fort.")
    elif _l(f.get("neighbours")):
        out.append("No neighbour is at war with the fort.")
    if _l(people.get("dreams")):
        out.append(f"What the founders dream of most: {people['dreams'][_h(seed, 'dream') % len(people['dreams'])]}.")
    if _l(people.get("love")):
        out.append(f"One of them loves {_pick(people['love'], seed, 'love')}.")
    if isinstance(site.get("first_cavern_levels_down"), int):
        out.append(f"The first cavern lies {site['first_cavern_levels_down']} levels under their feet.")
    if isinstance(site.get("nature"), str):
        out.append(f"{site['nature']} A hall can be made to lie towards it and carry its name.")
    if _l(site.get("ore_seen")):
        out.append(f"Ore in the rock: {', '.join(site['ore_seen'][:3])}.")
    a = _pick(ARCHETYPES, seed, "lead")
    out.append(f"One lead among many: {a['obsession']}.")
    return out


# --- a charter without any AI --------------------------------------------------------------------------

ARCHETYPES = (
    {"ambition": ["A wall no siege has crossed", "A cell for every wrong"], "obsession": "doors that hold",
     "voice": "Short orders, no praise.", "danger": "holds", "stance": "arm", "shape": ("cruciform", "plain"),
     "motif": ("cross", "none"), "stone": ("dark", "cool"), "spacing": ("close", "even"), "taboo": (NO_ARMS, NO_STATUES),
     "plan": ["jail", "archery", "bolts", "temple", "dining", "depot"]},
    {"ambition": ["Every god given a house", "The dead remembered by name"], "obsession": "candles and silence",
     "voice": "Slow, half in prayer.", "danger": "holds", "stance": "comfort", "shape": ("nave", "octagonal"),
     "motif": ("ring", "star"), "stone": ("light", "warm"), "spacing": ("wide", "even"), "taboo": (NO_WOOD, NO_STATUES),
     "plan": ["temple", "library", "bedrooms", "stores", "mist"]},
    {"ambition": ["A table long enough for all", "Songs that travel"], "obsession": "the size of the feast",
     "voice": "Loud and generous.", "danger": "duels", "stance": "comfort", "shape": ("pillared", "rounded"),
     "motif": ("star", "wave"), "stone": ("warm", "light"), "spacing": ("wide",), "taboo": (NO_WOOD, NO_ARMS),
     "plan": ["tavern", "dining", "bedrooms", "craft", "temple"]},
    {"ambition": ["Work no other hand could copy", "A name on every caravan"], "obsession": "the perfect joint",
     "voice": "Dry, exact, never satisfied.", "danger": "baits", "stance": "craft", "shape": ("octagonal", "plain"),
     "motif": ("wave", "none"), "stone": ("cool", "warm"), "spacing": ("even", "close"), "taboo": (NO_WOOD, NO_SURFACE),
     "plan": ["craft", "library", "tavern", "dining", "jail", "magma"]},
    {"ambition": ["To be found by nobody", "To need nobody"], "obsession": "footprints above",
     "voice": "Whispers, and few of them.", "danger": "hides", "stance": "build", "shape": ("round", "rounded"),
     "motif": ("spiral", "ring"), "stone": ("dark", "cool"), "spacing": ("close",), "taboo": (NO_SURFACE, NO_STATUES),
     "plan": ["bedrooms", "stores", "library", "temple", "bolts"]},
    {"ambition": ["To know what lies under the stone", "A book from every dwarf"], "obsession": "unanswered questions",
     "voice": "Curious, forever digressing.", "danger": "hides", "stance": "craft", "shape": ("round", "nave"),
     "motif": ("spiral", "star"), "stone": ("light", "cool"), "spacing": ("wide", "even"), "taboo": (NO_ARMS, NO_SURFACE),
     "plan": ["library", "craft", "temple", "bedrooms", "tavern", "nature"]},
    {"ambition": ["A town where a camp stood", "Children in every hall"], "obsession": "empty beds",
     "voice": "Warm and impatient.", "danger": "holds", "stance": "grow", "shape": ("rounded", "pillared"),
     "motif": ("ring", "wave"), "stone": ("warm", "light"), "spacing": ("even", "wide"), "taboo": (NO_ARMS, NO_WOOD),
     "plan": ["bedrooms", "dining", "tavern", "stores", "craft", "plan"]},
    {"ambition": ["To be sung of for one great kill", "A hall worthy of the tale"], "obsession": "the beast below",
     "voice": "Boasts, then means it.", "danger": "baits", "stance": "arm", "shape": ("pillared", "cruciform"),
     "motif": ("cross", "spiral"), "stone": ("dark", "light"), "spacing": ("wide", "close"), "taboo": (NO_STATUES, NO_ARMS),
     "plan": ["archery", "suits", "bolts", "tavern", "jail", "ambush"]},
)


def _draw(state, seed) -> dict:
    a = _pick(ARCHETYPES, seed, "archetype")
    may, offered = grammar(state), taboos(state)

    def of(key, allowed):
        return _pick([x for x in a[key] if x in allowed] or allowed, seed, key)
    plan = list(a["plan"])
    if _h(seed, "plan") % 2:                       # the first two change places: two forts of one mind still part
        plan[0], plan[1] = plan[1], plan[0]
    return {"ambition": list(a["ambition"]), "obsession": a["obsession"], "taboo": of("taboo", offered),
            "danger": a["danger"], "grammar": {k: of(k, may[k]) for k in ("shape", "stone", "motif", "spacing")},
            "voice": a["voice"], "stance": a["stance"], "plan": plan}


def scripted_charter(state, seed, others=()) -> dict:
    """A charter drawn from the fort's seed: the same fort always the same one. others: the sister forts'
    charters, kept at least 3 fields away while a dozen draws allow it."""
    rest = [c for c in others or () if isinstance(c, dict)]
    best = None
    for i in range(12):
        c = _draw(state, seed if i == 0 else f"{seed}#{i}")
        near = min((distance(c, o) for o in rest), default=len(FIELDS))
        if best is None or near > best[0]:
            best = (near, c)
        if near >= 3:
            break
    return best[1]


def apart(charter, others, may, least: int = 3) -> tuple[dict, list[str]]:
    """The charter with its look moved on until it stands `least` fields away from every sister's:
    (charter, the grammar fields changed). Only the look is touched, only to values `may` offers (a
    founding's facts["grammar"]) and first to ones no sister has; ambition, plan and all else stay the ruler's."""
    rest = [c for c in others or () if isinstance(c, dict)]
    out, changed = dict(charter, grammar=dict(_d(charter.get("grammar")))), []

    def near(c):
        return min((distance(c, o) for o in rest), default=len(FIELDS))
    for key in ("motif", "shape", "stone", "spacing"):
        if near(out) >= least:
            break
        used = [_d(o.get("grammar")).get(key) for o in rest]
        best = max((x for x in _l(_d(may).get(key)) if isinstance(x, str)), default=None,
                   key=lambda x: (near(dict(out, grammar=dict(out["grammar"], **{key: x}))), -used.count(x)))
        if best is None or best == out["grammar"].get(key):
            continue
        moved = dict(out, grammar=dict(out["grammar"], **{key: best}))
        if (near(moved), sum(distance(moved, o) for o in rest)) > (near(out), sum(distance(out, o) for o in rest)):
            out["grammar"][key] = best
            changed.append(key)
    return out, changed


def _ch(ambition, obsession, taboo, danger, shape, stone, motif, spacing, voice, stance, plan) -> dict:
    return {"ambition": ambition, "obsession": obsession, "taboo": taboo, "danger": danger,
            "grammar": {"shape": shape, "stone": stone, "motif": motif, "spacing": spacing},
            "voice": voice, "stance": stance, "plan": plan}


# Six rulers for one site (Hammerstirred, spring 250: goblins at total war, ore, a cavern 23 levels down).
EXAMPLES = {
    "The Warden": _ch(["No goblin past the second door"], "doors that hold", NO_ARMS, "holds", "cruciform", "dark",
                      "cross", "close", "Short orders, no praise.", "arm", ["jail", "archery", "bolts", "temple"]),
    "The Abbot": _ch(["Every god given a house"], "candles and silence", NO_WOOD, "holds", "nave", "light", "ring",
                     "wide", "Slow, half in prayer.", "comfort", ["temple", "library", "bedrooms"]),
    "The Host": _ch(["A table long enough for all"], "the size of the feast", NO_WOOD, "duels", "pillared", "warm",
                    "star", "wide", "Loud and generous.", "comfort", ["tavern", "dining", "bedrooms", "craft"]),
    "The Hidden": _ch(["To be found by nobody"], "footprints above", NO_STATUES, "hides", "round", "dark", "spiral",
                      "close", "Whispers, and few of them.", "build", ["bedrooms", "stores", "library"]),
    "The Maker": _ch(["Work no other hand could copy"], "the perfect joint", NO_WOOD, "baits", "octagonal", "cool",
                     "wave", "even", "Dry, exact, never satisfied.", "craft", ["craft", "library", "tavern", "dining"]),
    "The Founder": _ch(["A town where a camp stood"], "empty beds", NO_ARMS, "holds", "plain", "warm", "none", "even",
                       "Warm and impatient.", "grow", ["bedrooms", "dining", "tavern", "stores"]),
}


def distance(a, b) -> int:
    """In how many of FIELDS two charters differ, 0-8. Words (ambition, obsession, voice) don't count: they
    change nothing in the fort. A plan differs when its first three steps do."""
    def flat(c):
        c = _d(c)
        g = _d(c.get("grammar"))
        return (c.get("taboo"), c.get("danger"), c.get("stance"), g.get("shape"), g.get("stone"), g.get("motif"),
                g.get("spacing") or "even", tuple(str(x) for x in _l(c.get("plan"))[:3]))
    return sum(x != y for x, y in zip(flat(a), flat(b)))


# --- the charter at work ----------------------------------------------------------------------------------

def clean(charter) -> dict:
    """The parts of a charter that are in the vocabulary, whatever the save or a caller hands over."""
    c, g = _d(charter), _d(_d(charter).get("grammar"))
    out = {}
    for key, allowed in (("taboo", TABOOS), ("danger", DANGERS), ("stance", STANCES)):
        if isinstance(c.get(key), str) and c[key] in allowed:
            out[key] = c[key]
    look = {k: g[k] for k, allowed in (("shape", SHAPES), ("motif", MOTIFS), ("stone", STONES), ("spacing", SPACINGS))
            if isinstance(g.get(k), str) and g[k] in allowed}
    if look:
        out["grammar"] = look
    plan = []
    for k in _l(c.get("plan")):
        if isinstance(k, str) and k in ROW_KINDS and k not in plan:
            plan.append(k)
    if plan:
        out["plan"] = plan[:8]
    return out


def order(charter) -> list[str]:
    """The charter's halls in order, for the ruler's agenda."""
    return list(clean(charter).get("plan") or [])


def language(look: dict, cfg=None) -> dict:
    """The design language fields a grammar sets (laid over the rules' language by design.current).
    Switch charter_rooms_on: rooms in clusters of the shape's own, the motif laid in the floors."""
    own = _d(cfg).get("charter_rooms_on", True) is True
    out: dict = {}
    if look.get("shape"):
        out.update(hall=look["shape"], aspect=SHAPE_ASPECT[look["shape"]])
        if own and look["shape"] in SHAPE_ROOMS:
            out["rooms"] = SHAPE_ROOMS[look["shape"]]
    if look.get("motif"):
        out.update(motif=look["motif"], arms=MOTIF_ARMS.get(look["motif"], "corridor"), symmetry="none")
        if look["motif"] != "none":
            out["finish"] = {"statues": 2}        # outside a pillared hall a motif stands in its statues
            if own:
                out["inlay"] = True
    if look.get("stone"):
        # the rules' signature stone and stone per kind would win over the tone (culture.stone_for)
        out["materials"] = {"palette": look["stone"], "signature": None, "by_kind": {}}
    if look.get("spacing"):
        out["scale"] = SPACING_SCALE[look["spacing"]]
    return out


def _slider(v) -> float:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e12 else 0


def _lean(danger, traits: dict) -> dict:
    """The attitude's lean, without any part that goes against a slider the owner moved."""
    return {k: v for k, v in LEANS.get(danger, {}).items() if _slider(traits.get(k)) * v >= 0}


def _key(c: dict) -> str:
    return hashlib.sha1(json.dumps(c, sort_keys=True).encode()).hexdigest()[:10]


def _own(memory) -> dict:
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext.get("charter")
    if not isinstance(e, dict):
        e = memory.ext["charter"] = {}
    return e


def apply(charter, memory, state, cfg=None) -> dict:
    """Put a charter to work. Safe to call every cycle: the same charter changes nothing the second time.
    {"applied": [field], "held": [{"field", "why"}]}; held is what an owner's switch or slider keeps back."""
    c = clean(charter)
    applied, held = [], []
    if not c or memory is None:
        release(memory)
        return {"applied": applied, "held": held}
    if not isinstance(getattr(memory, "culture", None), dict):
        from culture import new_history
        memory.culture = new_history()
    traits, now = _traits(state), _now(state)
    old = _d(memory.culture.get("charter"))
    key = _key(c)
    rec = {"key": key, "since": old["since"] if old.get("key") == key and isinstance(old.get("since"), int) else now}
    look = c.get("grammar") or {}
    if look:
        if design.mode(state) == "scripts":
            held.append({"field": "grammar", "why": "Design is at Scripts: the look is the layout library's"})
        else:
            rec["look"] = language(look, cfg)
            shift = SPACING_SHIFT.get(look.get("spacing"), 0)
            if shift:
                rec["spacing"] = shift
            applied += [f"grammar.{k}" for k in ("shape", "stone", "motif", "spacing") if k in look]
            own = _n(traits.get("spacing"))
            if own * shift < 0:
                held.append({"field": "grammar.spacing", "why": f"the Spacing slider is at {own}: at most back to 0"})
    lean = _lean(c.get("danger"), traits)
    if lean:
        rec["lean"] = lean
        applied.append("danger")
    if c.get("danger") and len(lean) < len(LEANS[c["danger"]]):
        held.append({"field": "danger", "why": "part of it goes against the owner's sliders"})
    if c.get("plan"):
        rec["order"] = c["plan"]
        applied.append("plan")
        for k in c["plan"]:
            why = _refused(state, LADDER.get(k), cfg)
            if why:
                held.append({"field": f"plan.{k}", "why": why})
    if c.get("taboo"):
        rec["taboo"] = c["taboo"]
        applied.append("taboo")
    book = _d(_d(getattr(memory, "ext", None)).get("ruler"))
    own = _own(memory)                             # (kept while the charter is switched off)
    if c.get("stance"):
        if book and own.get("stance_of") != key:
            if old.get("key") != key and book.get("stance") is None:
                from ruler_stance import of
                book["stance"] = {"name": of(c["stance"], cfg), "until": now + SEASON}
            own["stance_of"] = key                 # once for each charter
        applied.append("stance")
    if rec != old:
        memory.culture["charter"] = rec
    if own.get("taboo", old.get("taboo")) != rec.get("taboo"):
        for k in ("cost", "seen", "lost", "spared"):         # another taboo: its cost starts at nothing
            own.pop(k, None)
    own["taboo"] = rec.get("taboo")
    customs.set_taboo(rec.get("taboo"))
    return {"applied": applied, "held": held}


def _refused(state, kind, cfg) -> str | None:
    if kind is None:
        return None
    try:
        from planner_core import level_refused
        return level_refused(state, kind)
    except Exception:  # noqa: BLE001  (a report without settings refuses nothing)
        return None


def release(memory) -> None:
    """No charter (any more): the fort goes on as its sliders say. What was built stays."""
    customs.set_taboo(None)
    if isinstance(getattr(memory, "culture", None), dict):
        memory.culture.pop("charter", None)


def current(memory, cfg) -> dict | None:
    """The ruler's charter when it counts: the ruler is on, and so is charter_on."""
    cfg = _d(cfg)
    if cfg.get("ruler_mode", "off") not in ("scripted", "frozen", "live") or cfg.get("charter_on", True) is not True:
        return None
    c = _d(_d(getattr(memory, "ext", None)).get("ruler")).get("charter")
    return c if isinstance(c, dict) and c else None


def sync(memory, state, cfg) -> dict | None:
    """Each cycle, before the plan: the charter applied, or taken back when the ruler is off."""
    c = current(memory, cfg)
    if c is None:
        release(memory)
        return None
    return apply(c, memory, state, cfg)


def order_bonus(memory, kind: str) -> float:
    """What the charter's hall order adds to a ladder score (0 without a charter)."""
    seq = _l(_d(_d(getattr(memory, "culture", None)).get("charter")).get("order"))
    halls = [LADDER[k] for k in seq if isinstance(k, str) and k in LADDER]
    i = halls.index(kind) if kind in halls else len(ORDER_BONUS)
    return ORDER_BONUS[i] if i < len(ORDER_BONUS) else 0.0


# --- the taboo in the plan ----------------------------------------------------------------------------------

def _count(memory, key: str, n: int, now: int) -> None:
    e = _own(memory)
    seen = e["seen"] = _d(e.get("seen"))
    last = seen.get(key)
    if n <= 0 or isinstance(last, int) and 0 <= now - last < COST_AGAIN:
        return
    seen[key] = now
    while len(seen) > COST_KEYS:
        del seen[min(seen, key=lambda k: seen[k] if isinstance(seen[k], int) else 0)]
    e["cost"] = _n(e.get("cost")) + int(n)


def cost(memory) -> dict | None:
    """What the taboo has cost so far: {"taboo", "n", "unit"}, None without one."""
    t = _d(_d(getattr(memory, "culture", None)).get("charter")).get("taboo")
    if not isinstance(t, str) or t not in COST_UNIT:
        return None
    return {"taboo": t, "n": _n(_d(_d(getattr(memory, "ext", None)).get("charter")).get("cost")), "unit": COST_UNIT[t]}


def taboo_filter(s, ctx, proposals, notes) -> None:
    """The plan's last look at the taboo. The selling and the building above ground are refused where they are
    planned (customs.TABOO); here their cost is counted, and wood and statues are taken out."""
    t = customs.TABOO
    if t is None or ctx.memory is None or not _d(_d(ctx.memory.culture).get("charter")).get("taboo"):
        return
    said = {NO_WOOD: _no_wood, NO_ARMS: _no_arms, NO_STATUES: _no_statues, NO_SURFACE: _no_surface}[t](
        s, ctx, proposals)
    if said:
        c = cost(ctx.memory)
        notes.append(f"the ruler's taboo ({t}): {', '.join(said)}; {c['n']} {c['unit']} so far")


def note_sent(action, reply, memory) -> str:
    """(0.110 2.8) An order the game took against the letter of the taboo: the kinds it leaves free (tables, chairs, doors),
    a young fort's, one of a fort without stone. Counted, and told: the first of each piece in words ("" else). In the
    run of 24 Dec eighteen went out in 200 days and nobody was told the taboo has exceptions."""
    a, t = _d(action), _d(_d(getattr(memory, "culture", None)).get("charter")).get("taboo")
    if t not in (NO_WOOD, NO_STATUES) or a.get("type") != "work_order" or _d(reply).get("ok") is not True or a.get("dry_run"):
        return ""
    from planner_building_stores import WOODEN_FURNITURE
    recipe = a.get("recipe")
    if recipe not in (set(WOODEN_FURNITURE.values()) if t == NO_WOOD else {"stone_statue"}):
        return ""
    e = _own(memory)
    spared = e["spared"] = {k: v for k, v in _d(e.get("spared")).items() if _n(v)}
    first = recipe not in spared
    spared[recipe] = _n(spared.get(recipe)) + max(1, _n(a.get("amount")))
    what = str(recipe).replace("wooden_", "wooden ").replace("_", " ")
    why = "the taboo leaves it free" if t == NO_WOOD and not customs.forbids_recipe(recipe) else \
        "no stone for it" if t == NO_WOOD else "for the gods, the dead or a mood"
    return f"The ruler's taboo ({t}) gave way: {what} ordered, {why}" if first else ""


def exceptions(memory) -> dict | None:
    """{"n", "words"}: what was ordered against its letter so far, None for nothing."""
    e = _d(_d(getattr(memory, "ext", None)).get("charter"))
    rows = {k: _n(v) for k, v in _d(e.get("spared")).items() if _n(v)}
    if not rows:
        return None
    return {"n": sum(rows.values()), "words": ", ".join(f"{n} {k.replace('_', ' ')}{'s' if n > 1 else ''}" for k, n in sorted(rows.items(), key=lambda x: (-x[1], x[0]))[:4])}


# A life or the fort's safety hangs on these: no taboo reaches them.
FREE_RULES = ("mood", "cavern", "gate", "hospital", "were", "seal", "coffin", "burial", "well", "mandate")


def _free(rule) -> bool:
    return str(rule).startswith(FREE_RULES)


def _no_wood(s, ctx, proposals) -> list[str]:
    from planner_building_stores import WOODEN_FURNITURE
    from planner_core import _has_shop, queued, stone_short, young_fort
    stone_of = {w: st for st, w in WOODEN_FURNITURE.items() if customs.forbids_recipe(w)}
    young, said, drop, remade = young_fort(s, ctx.cfg), [], [], False
    ordered = {_d(p.action).get("recipe") for p in proposals}
    for p in proposals:
        a = p.action
        if a.get("type") != "work_order" or a.get("recipe") not in stone_of or _free(p.rule):
            continue
        stone, n = stone_of[a["recipe"]], max(1, _n(a.get("amount")))
        have_stone = not stone_short(s, n) and _has_shop(_d(s.get("buildings")), "Masons")
        if have_stone and queued(s, {stone}) < STONE_QUEUE and stone not in ordered:
            p.action = dict(a, recipe=stone)
            p.reason += " (stone: the ruler allows no wooden furniture)"
            ordered.add(stone)
        elif young or not have_stone:
            continue                               # the first rooms come first; and no hall waits for stone it can't have
        else:
            drop.append(p)
            remade = remade or p.rule == "order_remake"
            words = a["recipe"].replace("wooden_", "").replace("_", " ")
            _count(ctx.memory, a["recipe"], n, ctx.now)
            said.append(f"{n} {words}(s) not made of wood")
    if remade:                                     # the old order isn't taken off with nothing to replace it
        drop += [p for p in proposals if p.rule == "order_remake" and p.action.get("type") == "cancel_work_order"]
    proposals[:] = [p for p in proposals if not any(p is d for d in drop)]
    return said


def _no_arms(s, ctx, proposals) -> list[str]:
    import planner_trade_terms as terms
    if not [c for c in _l(_d(s.get("trade")).get("caravans")) if isinstance(c, dict)]:
        return []
    with customs.taboo_lifted():
        free = terms.surplus(s, ctx.cfg, ctx.memory)
    n = sum(_n(free.get(k)) for k in ("helms", "armor", "shields"))
    _count(ctx.memory, "caravan", n, ctx.now)
    return [f"{n} spare helms, armour and shields not offered to the caravan"] if n else []


def _no_statues(s, ctx, proposals) -> list[str]:
    said, drop = [], []
    for p in proposals:
        a = p.action
        if a.get("type") == "start_project" and a.get("kind") == "garden":
            drop.append(p)
            _count(ctx.memory, "garden", 1, ctx.now)
            said.append("no statue garden")
        elif a.get("type") == "start_project" and a.get("kind") not in ("temple", "memorial", "tombs"):
            n = _n(_d(a.get("style")).get("statues"))
            if n:
                p.action = dict(a, style=dict(a["style"], statues=0))
                if a.get("kind") == "dining":      # the one other hall that takes the style's statues
                    _count(ctx.memory, "dining", n, ctx.now)
                    said.append(f"{n} statue(s) left out of a dining hall")
        elif p.rule in ("grandeur", "noble_value") and (a.get("what") == "statue" or a.get("recipe") == "stone_statue"):
            drop.append(p)
            _count(ctx.memory, p.rule, max(1, _n(a.get("amount"))), ctx.now)
            said.append("no statue for a room")
    proposals[:] = [p for p in proposals if not any(p is d for d in drop)]
    return said


def _no_surface(s, ctx, proposals) -> list[str]:
    import planner_construct
    import planner_garden
    from planner_design import SURFACE_KINDS
    lost = []
    with customs.taboo_lifted():
        hall = planner_construct.hall_kind(s, ctx.traits, ctx.cfg)
        if hall:
            lost.append(hall)
        if planner_garden.court_wanted(ctx.traits, ctx.cfg, ctx.memory):
            lost.append("garden_court")
    lang = design.current(ctx.memory.culture) or {}
    lost += [w["kind"] for w in _l(lang.get("landmarks")) if _d(w).get("kind") in SURFACE_KINDS]
    e = _own(ctx.memory)
    gone = [k for k in _l(e.get("lost")) if isinstance(k, str)]
    for k in lost:
        if k not in gone and len(gone) < COST_KEYS:        # one of each, once: it is never built
            gone.append(k)
            e["cost"] = _n(e.get("cost")) + 1
    e["lost"] = gone
    return [f"no {k.replace('_', ' ')}" for k in dict.fromkeys(lost)]
