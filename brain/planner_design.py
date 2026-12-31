"""planner_design: the Design track's loop in the brain (D0, design-track.md).

Each cycle `design_rule` (called by planner.plan):
  1. mirrors the panel's Design setting into the save's design record
     (memory.culture["design"]["mode"]), so culture.profile_from sees it;
  2. keeps the fort's design language: a rule language (design_rules) at
     once, or the AI's turn when `ai_allowed()` and the overseer runs with
     --ai, with the rule language standing in after DESIGN_GRACE_TICKS;
     revised on a new era;
  3. at Architect, starts a landmark when the pace and the fort allow it
     ((0.105.47, D1) at Guided too: the language's own wishes, library
     pieces only, never the AI's drawing):
     `blueprint_sites` first (the bridge's candidate sites: ids and words,
     never a coordinate), then `build_blueprint` on one of those ids, with a
     library drawing (offline) or the AI's (D2);
  4. moves a surface landmark on with `landmark_step`.

`note_design` (called by planner.record) reads the answers: the sites kept,
a refusal's reasons kept for the redraw, three refusals the library piece,
a library drawing refused on every site dropped with a note.

At Scripts nothing here proposes anything or writes anything new (an
existing record only has its mode set back to "scripts").

In D0 nothing asks a model for design: `ai_allowed()` reads config.json's
`design_ai`, false by default.
"""

from __future__ import annotations

import hashlib
import json
import re

from digest import _d, _l, game_text
import nature
import wonder
from util import whole_or_none
from planner_core import (PLANNER_CONFIG, TICKS_PER_DAY, TICKS_PER_YEAR, Proposal, _idle_share, abs_tick,  # noqa: F401
                          food_per_dwarf, idle_line, young_fort)

try:                      # (G1) the language
    import design
except ImportError:       # pragma: no cover  (before the merge)
    design = None
try:                      # (G2) rule languages, the brief, the site pick
    import design_rules
except ImportError:       # pragma: no cover
    design_rules = None
try:                      # (G5) the blueprint format and the library
    import blueprint
except ImportError:       # pragma: no cover
    blueprint = None

DESIGN_GRACE_TICKS = 3 * TICKS_PER_DAY      # the AI's turn: rules stand in after this
ASK_EVERY_TICKS = TICKS_PER_DAY             # a failed design call is tried again a day later
ASK_TRIES = 3                               # and three times at most
LANDMARK_TRIES = 3                          # refusals before the library piece
LANDMARK_STEP_FAILS = 5                     # (0.105.37 fix) a landmark_step failing this often in a row: the slot freed
MISSING_REPORT_TICKS = 14 * TICKS_PER_DAY   # (0.105.37 fix) a started landmark missing from the report this long: likewise
LANDMARK_MIN_CITIZENS = 20
LANDMARK_LIST_MAX = 12
REASONS_MAX = 8
SITES_KEEP_TICKS = 7 * TICKS_PER_DAY        # the bridge keeps its sites this long
NOT_NOW_TICKS = TICKS_PER_DAY         # (0.118v) a start the bridge put off is asked again after this
SITES_N = 4
PACE_TICKS = {"season": TICKS_PER_YEAR // 4, "year": TICKS_PER_YEAR, "never": None}
ACTIVE = ("due", "sites", "drawing", "fallback", "building")
LANDMARK_MODES = ("guided", "architect")     # (0.105.47, D1) Guided starts landmarks too (library pieces)
NAME_RE = re.compile(r"^[A-Za-z' ]{1,40}$")    # the bridge's memorial rule (act_start_project)
SURFACE_KINDS = ("ziggurat", "tower")
LEVELS_WAIT_TICKS = 7 * TICKS_PER_DAY       # (r2 h8) a rock landmark's step answered "through its levels": not asked again this soon
BUILT_KEYS_MAX = 64                         # (r2 h8) the (kind, for) pairs of landmarks built, kept past the list's own cut
STANDING_PHASES = ("furnish", "decorate", "done")   # (r2 h8) a level in one of these stands (dug out)

# kind -> (w, h, levels, ground): the envelope asked for when the AI draws
LANDMARK_ENV = {
    "descent": (15, 15, 4, "rock"),
    "god_hall": (23, 23, 1, "rock"),
    "ziggurat": (21, 21, 3, "surface"),
    "chronicle_hall": (21, 15, 1, "rock"),
    "great_hall": (31, 21, 1, "rock"),
    "tower": (11, 11, 4, "surface"),
    "necropolis": (25, 25, 2, "rock"),
    "gate_hall": (15, 11, 1, "rock"),
    "garden_court": (19, 19, 1, "rock"),
}

# kind -> the library level built instead when the library has no drawing of
# that kind (a landmark's last step down); a kind not here is dropped
FALLBACK = {
    "god_hall": {"type": "start_project", "kind": "temple", "size": "grand"},     # with deity_hf
    "chronicle_hall": {"type": "start_project", "kind": "memorial"},               # with the owed name
    "great_hall": {"type": "start_project", "kind": "dining", "tables": 30, "grand": True},
}

# (set by the overseer: a backend is running, i.e. --ai)
AI_ON = False
# (tests: None reads config.json)
_AI_ALLOWED: bool | None = None
_LIBRARY: dict | None = None


def set_ai(on: bool) -> None:
    global AI_ON
    AI_ON = bool(on)


def ai_allowed() -> bool:
    """The D1 switch: config.json's "design_ai" (false unless set)."""
    if _AI_ALLOWED is not None:
        return bool(_AI_ALLOWED)
    try:
        from dfhack import read_config
        return read_config().get("design_ai") is True
    except Exception:  # noqa: BLE001
        return False


def ai_turn() -> bool:
    return ai_allowed() and AI_ON


def ai_draws(mode: str) -> bool:
    """(0.105.47, D1) The AI draws landmarks at Architect only; Guided's are
    the library's (no tokens)."""
    return mode == "architect" and ai_turn()


def cavern_edge_ok(s: dict) -> bool:
    """(0.105.47, D1) A landmark site near a cavern only by the Rules tab's
    cavern switch: Always; or AI decides with every cavern layer already found
    (none would be opened first by the dwarves at work there); never at Never."""
    try:
        from planner_core import player_rules
        mode = player_rules(s)["open_caverns"]
    except Exception:  # noqa: BLE001
        return False
    if mode == "always":
        return True
    if mode != "ai":
        return False
    try:
        from planner_wells import unfound_cavern
        return not unfound_cavern(s)
    except Exception:  # noqa: BLE001
        return False


def _library_catalog() -> dict:
    global _LIBRARY
    if _LIBRARY is None:
        try:
            loader = getattr(blueprint, "load_library_variants", None)
            _LIBRARY = loader(admission=True) if loader else (blueprint.load_library() if blueprint is not None else {})
        except Exception:  # noqa: BLE001
            _LIBRARY = {}
    return _LIBRARY


def _variants(kind: str) -> dict:
    group = _library_catalog().get(kind, {})
    return {kind: group} if "levels" in group else group


def library() -> dict:
    """The default drawing of each kind for callers that describe the library."""
    return {kind: group.get(kind, next(iter(group.values())))
            for kind in _library_catalog() if (group := _variants(kind))}


def mode_of(state: dict) -> str:
    if design is not None:
        try:
            return design.mode(state)
        except Exception:  # noqa: BLE001
            return "scripts"
    m = _d(_d(state).get("settings")).get("design")
    return m if m in ("scripts", "guided", "architect") else "scripts"


def record_of(memory) -> dict | None:
    c = getattr(memory, "culture", None)
    r = c.get("design") if isinstance(c, dict) else None
    return r if isinstance(r, dict) else None


def landmarks_of(memory, create: bool = False) -> dict | None:
    atlas = getattr(memory, "atlas", None)
    if not isinstance(atlas, dict):
        if not create:
            return None
        memory.atlas = atlas = {}
    lm = atlas.get("landmarks")
    if not isinstance(lm, dict):
        if not create:
            return None
        lm = atlas["landmarks"] = {"next": 1, "last_started": None, "list": [], "sites": None, "drawn": None}
    lm.setdefault("list", [])
    lm.setdefault("next", 1)
    return lm


def active_landmark(memory) -> dict | None:
    lm = landmarks_of(memory)
    for e in _l(lm and lm.get("list")):
        if isinstance(e, dict) and e.get("status") in ACTIVE:
            return e
    return None


def _era(history: dict) -> int:
    return len(_l(_d(history).get("eras")))


def rules_key(traits: dict, history: dict) -> str:
    """What the rule language is redrawn for: the sliders, the era, the seed
    (the stone counts and the like move every cycle and would churn it)."""
    src = json.dumps({"t": {k: v for k, v in sorted(_d(traits).items())}, "era": _era(history),
                      "seed": _d(history).get("seed")}, sort_keys=True, default=str)
    return hashlib.sha1(src.encode()).hexdigest()[:10]


# --- the language ---------------------------------------------------------------

def _rule_language(traits, history, state):
    if design_rules is None:
        return None
    return design_rules.rule_language(traits, history, state, _d(history).get("seed"))


def _store(memory, lang, by, now, era, key=None) -> None:
    design.store(memory, lang, by, now, era)
    rec = record_of(memory)
    if rec is not None and key is not None:
        rec["rules_key"] = key


def keep_language(s: dict, traits: dict, memory, mode: str, now: int, notes: list) -> None:
    """Step 2: the fort has a language at Guided and Architect."""
    if design is None:
        return
    history = memory.culture
    rec = history["design"]
    era = _era(history)
    lang = rec.get("lang") if isinstance(rec.get("lang"), dict) else None
    key = rules_key(traits, history)
    ai = ai_turn()
    if lang is None:
        if ai:
            ask = rec.get("ask") if isinstance(rec.get("ask"), dict) else None
            if ask is None:
                rec["ask"] = {"since": now, "tries": 0, "rejected": []}
                return
            if now - int(ask.get("since") or now) < DESIGN_GRACE_TICKS:
                return             # the AI's turn: no language for these few days
            # the grace is over: the rule language stands in until the AI's answer
        new = _rule_language(traits, history, s)
        if new:
            _store(memory, new, "rules", now, era, key)
            notes.append("design: the fort's language is written by rules"
                         + (" while the AI's is awaited" if ai else ""))
        return
    by = rec.get("by")
    if ai and by != "ai" and (rec.get("ask") is None or _d(rec.get("ask")).get("era") not in (None, era)):
        # switched up to the AI: its turn at the next review (the rules' stays meanwhile)
        rec["ask"] = {"since": now, "tries": 0, "rejected": [], "era": era}
    if rec.get("era") is not None and rec.get("era") != era:
        # a new era: the AI revises its own (rules stand in after the grace)
        if ai and by == "ai":
            ask = rec.get("ask") if isinstance(rec.get("ask"), dict) else None
            if ask is None or ask.get("era") != era:
                rec["ask"] = {"since": now, "tries": 0, "rejected": [], "era": era}
                return
            if now - int(ask.get("since") or now) < DESIGN_GRACE_TICKS:
                return
        if design_rules is not None:
            try:
                from culture import profile_from
                profile = profile_from(traits, history)
                # (E4) the citizens now (migrants and all) bend the era's revision
                taste = s.get("citizens_taste") if isinstance(s.get("citizens_taste"), dict) else None
                revised, changes = design_rules.revise_for_era(lang, profile, history,
                                                               *((taste,) if taste else ()))
                new = design.revise(lang, revised, changes) if changes else lang
            except Exception as e:  # noqa: BLE001
                notes.append(f"design: the era's revision failed ({type(e).__name__}); the language stays")
                new = lang
            _store(memory, new, "rules", now, era, key)
            notes.append("design: a new era, the language revised by rules")
        return
    if by == "rules" and rec.get("rules_key") != key:
        new = _rule_language(traits, history, s)       # the sliders moved: the rules write again
        if new:
            _store(memory, new, "rules", now, era, key)


# --- landmarks -------------------------------------------------------------------

def landmark_cap(citizens: int, grandeur) -> int:
    """design-track §4: 600 + 8 a citizen, x (1 + Grandeur/200), within 400-2,500."""
    g = max(-200.0, min(200.0, float(grandeur or 0)))
    return max(400, min(2500, int((600 + 8 * max(0, int(citizens))) * (1 + g / 200))))


def no_surface(traits: dict) -> bool:
    """(decision 4) No surface landmarks for the Hermit hold or the Deep mine."""
    try:
        import customs
        import masterplan
        return masterplan.underground_only(traits) or customs.keeps_under(traits)
    except Exception:  # noqa: BLE001
        return (_d(traits).get("surface", 0) or 0) <= -80


def landmark_times(s: dict, memory, traits: dict, cfg: dict) -> str | None:
    """None when a landmark may start; otherwise why not. good_times' fort
    checks (fed, watered, quiet, hands to spare) without its Grandeur gate
    (Architect is the player's own call for set pieces) or the garden's pace
    (landmark_pace is the pace here); plus no crisis, no siege, 20+ citizens."""
    pop = int(_d(s.get("dwarves")).get("total") or 0)
    if pop < LANDMARK_MIN_CITIZENS:
        return f"{pop} citizens (a landmark wants {LANDMARK_MIN_CITIZENS})"
    if young_fort(s, cfg):
        return "the fort is young"
    if _d(getattr(memory, "crisis", None)).get("why"):
        return "the fort is in crisis"
    if s.get("civ_alert") or _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return "enemies about"
    last = getattr(memory, "last_threat_tick", 0) or 0
    if last and 0 <= abs_tick(s) - last < cfg.get("alert_quiet_days", 3) * TICKS_PER_DAY:
        return "a threat was about lately"
    if food_per_dwarf(s) < cfg["good_times_food_per_dwarf"]:
        return "food is short"
    drink = (_d(s.get("stocks")).get("drink") or 0) / max(1, pop)
    if drink < cfg["good_times_drink_per_dwarf"]:
        return "drink is short"
    if _idle_share(s) < idle_line(s, cfg, "garden_idle_share"):
        from features import f_showpieces           # (0.110 9.1) one overdue does not wait for idle hands
        return None if f_showpieces.overdue(s, memory, cfg) else "no hands to spare"
    return None


def open_slots(s: dict) -> int:
    """Free project slots, a landmark's levels counted once."""
    pr = _d(s.get("projects"))
    open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
    lm_of = {}
    for e in _l(_d(s.get("landmarks")).get("list")):
        for pid in _l(_d(e).get("project_ids")):
            lm_of[pid] = _d(e).get("id")
    groups = set()
    for p in open_:
        lid = _d(p.get("params")).get("landmark_id") or lm_of.get(p.get("id"))
        groups.add(("lm", lid) if lid is not None else ("p", p.get("id")))
    return (pr.get("max_open") or 2) - len(groups)


def _wonder(traits: dict, cfg: dict) -> bool:
    return cfg.get("wonder_on") is not True or wonder.landmark_wanted(wonder.wonder_level(traits))


def _wish(lang: dict | None, memory, traits: dict, guided: bool = False) -> dict | None:
    """The next landmark to build: the language's wishes first, then a
    library piece of a kind not built yet. (0.105.47, D1) guided: the
    language's wishes only (its preset's landmark first), each tried once,
    and only a kind the library can build (a drawing, or a library level)."""
    lm = landmarks_of(memory)
    done = {(_d(e).get("kind"), _d(e).get("for")) for e in _l(lm and lm.get("list"))
            if _d(e).get("status") in ("built", "court") + ACTIVE}      # (0.105.47) court: the garden court's
    # (r2 h8) one built once is built: kept past the list's own cut (LANDMARK_LIST_MAX)
    done |= {(k[0], k[1]) for k in _l(lm and lm.get("built_keys")) if isinstance(k, list) and len(k) == 2}
    if guided:
        done |= {(_d(e).get("kind"), _d(e).get("for")) for e in _l(lm and lm.get("list"))}
    tried = {_d(e).get("kind") for e in _l(lm and lm.get("list"))}
    flat = no_surface(traits)
    for w in _l(_d(lang).get("landmarks")):
        if not isinstance(w, dict) or w.get("kind") not in LANDMARK_ENV:
            continue
        if flat and LANDMARK_ENV[w["kind"]][3] == "surface":
            continue
        if guided and library().get(w["kind"]) is None and w["kind"] not in FALLBACK:
            continue
        if (w["kind"], w.get("for")) not in done:
            return {"kind": w["kind"], "for": w.get("for"), "words": w.get("words")}
    if guided:
        return None
    for kind, bp in sorted(library().items()):
        if kind in tried or kind not in LANDMARK_ENV:
            continue
        if flat and _env(bp, kind)[3] == "surface":
            continue
        return {"kind": kind, "for": None, "words": None}
    return None


def _env(bp: dict | None, kind: str) -> tuple:
    if bp is not None and blueprint is not None:
        try:
            w, h, lv, g = blueprint.env_of(bp)
            return (int(w), int(h), int(lv), str(g))
        except Exception:  # noqa: BLE001
            pass
    return LANDMARK_ENV.get(kind, (15, 15, 1, "rock"))


def _drawing_env(bp: dict, kind: str) -> tuple:
    w, h, levels, ground = _env(bp, kind)
    join = bp["levels"][0]["grid"][0].index("@")
    # Sites meet the drawing at the centre of row zero.
    return max(w, 2 * join, 2 * (w - join) - 1), h, levels, ground


def _drawing_fits(bp: dict, site: dict) -> bool:
    fits = getattr(blueprint, "fits", None)
    # Old bridge reports omit dimensions. The bridge checks the full drawing on placement.
    return fits is None or not any(site.get(k) is not None for k in ("w", "h", "levels")) or fits(bp, site)


def _drawing_sites(e: dict, key: str, bp: dict, sites: list) -> list:
    tried = _l(_d(e.get("tried_drawings")).get(key))
    return [site for site in sites if site["id"] not in tried and _drawing_fits(bp, site)]


def _library_choice(e: dict, traits: dict, seed, sites: list | None = None, *, include_missed=False) -> str | None:
    kind = e["kind"]
    variants = _variants(kind)
    pinned = e.get("drawing")
    eligible = []
    for key, bp in variants.items():
        if pinned and key != pinned:
            continue
        w, h, levels, ground = _drawing_env(bp, kind)
        if not pinned and ground == "surface" and no_surface(traits):
            continue
        if e.get("row") == "landmark":
            from ruler_offers import DEEP
            if ground != "rock" or (levels > 1 and kind not in DEEP):
                continue
        if sites is not None and not _drawing_sites(e, key, bp, sites):
            continue
        if sites is None and not include_missed and [w, h, levels, ground] in _l(e.get("missed_envs")):
            continue
        if not pinned and any((whole_or_none(traits.get(k)) or 0) < v for k, v in _d(bp.get("requires")).items()):
            continue
        likes = _d(bp.get("likes"))
        distance = sum(abs((whole_or_none(traits.get(k)) or 0) - v) for k, v in likes.items())
        tie = hashlib.sha256(json.dumps([seed, kind, key], default=str).encode()).digest()
        eligible.append((not likes, distance, tie, key))
    return min(eligible)[-1] if eligible else None


def _retry_library_env(e: dict, memory, traits: dict) -> bool:
    """Try a different size if the ground had no usable site for this search."""
    if e.get("by") != "library":
        return False
    lm = landmarks_of(memory, create=True)
    offer = _d(lm.get("sites"))
    env = offer.get("env") if offer.get("for") == e["id"] else None
    env = env or e.get("env")
    if not env:
        return False
    missed = e.setdefault("missed_envs", [])
    if env not in missed:
        missed.append(env)
    seed = _d(getattr(memory, "culture", None)).get("seed")
    if _library_choice(e, traits, seed) is None:
        return False
    lm["sites"] = None
    e.update(status="due", tried=[], tried_drawings={})
    return True


def clean_name(name, fallback: str = "The Landmark") -> str:
    from character import whole
    t = whole(" ".join("".join(ch for ch in str(name or "") if ch.isalpha() or ch in "' ").split()), 40)
    return t if NAME_RE.match(t or "") else fallback


def _new_landmark(memory, wish: dict, now: int, by: str) -> dict:
    lm = landmarks_of(memory, create=True)
    bp = library().get(wish["kind"])
    n = int(lm.get("next") or 1)
    lm["next"] = n + 1
    name = clean_name((bp or {}).get("name") if by == "library" else None,
                      clean_name(f"The {wish['kind'].replace('_', ' ').title()}"))
    if by == "library" and bp:                 # (0.110, 7.3) every fort had "The Shield Hall"
        from character import hall_name
        name = clean_name(hall_name(name, _d(getattr(memory, "culture", None)).get("seed"), n), name)
    if wish.get("for"):
        name = clean_name(f"{name} of {wish['for']}", name)
    e = {"id": n, "kind": wish["kind"], "for": wish.get("for"), "name": name, "status": "due", "by": by,
         "tries": 0, "reasons": [], "site": None, "env": list(_env(bp if by == "library" else None, wish["kind"])),
         "landmark_id": None, "started": None, "done": None, "fallback": False, "since": now, "tried": []}
    lm["list"] = [x for x in _l(lm.get("list")) if isinstance(x, dict)]
    lm["list"].append(e)
    while len(lm["list"]) > LANDMARK_LIST_MAX:
        old = next((x for x in lm["list"] if x.get("status") not in ACTIVE), lm["list"][0])
        lm["list"].remove(old)
    return e


def _nature_off(e: dict) -> None:
    """(0.109 u4) It won't lie by the natural feature after all: neither the claim nor the name stays."""
    was = _d(e.pop("nature", None)).get("was")
    if was:
        e["name"] = was


def _nature_name(e: dict, site: dict, name: str) -> str:
    """The name a landmark starts under on this site: with its natural feature's when it lies by it; else the
    claim is given up (the next hall may have it)."""
    claim = _d(e.get("nature"))
    if not claim:
        return name
    if design_rules is None or not design_rules.lies_by(site, claim.get("kind")):
        with_it = e["name"]
        _nature_off(e)
        return e["name"] if name == with_it else name
    return name if claim["name"] in name else clean_name(f"{name} by {claim['name']}", name)


def _sites_for(memory, e: dict, now: int) -> list:
    lm = landmarks_of(memory)
    st = _d(lm and lm.get("sites"))
    if st.get("for") != e.get("id") or not isinstance(st.get("asked"), int):
        return []
    if now - st["asked"] >= SITES_KEEP_TICKS:
        return []
    return [x for x in _l(st.get("list")) if isinstance(x, dict) and isinstance(x.get("id"), str)]


def _deity_hf(s: dict, name) -> int | None:
    ids = _d(_d(s.get("needs")).get("deity_ids"))
    v = ids.get(name) if isinstance(name, str) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _build_action(s, e, bp, site, name, by, traits) -> dict:
    a = {"type": "build_blueprint", "bp": bp, "site": site, "name": clean_name(name), "purpose": e["kind"],
         "cap": landmark_cap(_d(s.get("dwarves")).get("total") or 0, _d(traits).get("grandeur")), "by": by}
    hf = _deity_hf(s, e.get("for")) if e["kind"] == "god_hall" else None
    if hf is not None:
        a["deity_hf"] = hf
    return a


def _fallback(s, e, memory, traits, now, proposals, notes) -> None:
    """The landmark one step down: the library drawing of its kind, else a
    library level (FALLBACK), else dropped."""
    _nature_off(e)
    if _library_choice(e, traits, _d(memory.culture).get("seed")) is not None:
        _to_fallback(e)
        return
    if e.get("drawing"):
        e["status"] = "dropped"
        notes.append(f"design: the started drawing for {game_text(e.get('name'), 40)} cannot be started again")
        return
    if e["kind"] == "garden_court" and not no_surface(traits):
        # (0.105.47) no library drawing of one: the garden court above ground
        # by the fields (planner_garden, lua/ai-builder-court.lua) builds it
        e.update(status="court", fallback=True, by="library")
        notes.append(f"design: the landmark {game_text(e.get('name'), 40)} goes to the garden court by the fields")
        return
    tmpl = FALLBACK.get(e["kind"])
    if tmpl is None:
        e["status"] = "dropped"
        notes.append(f"design: the landmark {game_text(e.get('name'), 40)} is dropped (no library piece for "
                     f"a {e['kind']})")
        return
    a = dict(tmpl)
    from planner_core import level_refused
    why = level_refused(s, a["kind"])
    if why:                       # the Rules tab's level switches hold here too
        e["status"] = "dropped"
        notes.append(f"design: the landmark {game_text(e.get('name'), 40)} is dropped ({a['kind']}: {why})")
        return
    if a["kind"] == "temple":
        hf = _deity_hf(s, e.get("for"))
        if hf is not None:
            a["deity_hf"] = hf
    if a["kind"] == "memorial":
        from culture import new_history, profile_from
        owed = profile_from(traits, memory.culture or new_history()).get("memorials") or []
        if e.get("for") not in owed:
            e["status"] = "dropped"
            notes.append(f"design: the chronicle hall {game_text(e.get('name'), 40)} is dropped (no memorial owed)")
            return
        a["name"] = e["for"]
    try:
        from culture import layout_style, new_history, profile_from
        profile = profile_from(traits, memory.culture or new_history())
        try:
            style = layout_style(profile, a["kind"])
        except TypeError:          # (before G1's kind argument)
            style = layout_style(profile)
        a["style"] = dict(style, **({"grand": True} if a.pop("grand", False) else {}))
    except Exception:  # noqa: BLE001  (the bridge's own default style)
        a.pop("grand", None)
    e.update(status="fallback", fallback=True, by="library")
    a["landmark"] = e["id"]
    e["level"] = a
    _propose_level(e, proposals)


def mark_built(memory, e: dict, now: int, partial: bool = False) -> None:
    """(r2 h8) A landmark built (or a part of it standing): its (kind, for)
    kept, so no second copy of it is ever started."""
    e.update(status="built", done=now)
    if e.get("nature"):
        nature.kept(memory)
    if partial:
        e["partial"] = True
    lm = landmarks_of(memory, create=True)
    keys = [k for k in _l(lm.get("built_keys")) if isinstance(k, list) and len(k) == 2]
    key = [e.get("kind"), e.get("for")]
    if key not in keys:
        keys.append(key)
    lm["built_keys"] = keys[-BUILT_KEYS_MAX:]


def _project_phases(s: dict) -> dict:
    """The report's open and decorating projects: id -> phase."""
    pr = _d(s.get("projects"))
    out = {}
    for p in _l(pr.get("open")) + _l(pr.get("decorating")):
        if isinstance(p, dict) and p.get("id") is not None:
            out[p["id"]] = str(p.get("phase") or "")
    return out


def copy_state(s: dict, lid) -> str | None:
    """(r2 h8) A landmark copy the bridge started (its id): 'stands' once
    one of its levels is dug out (furnished, decorating or done), 'digging'
    while a level of it is still being dug, else None (nothing of it is
    left under way: cancelled, or no longer reported)."""
    if lid is None:
        return None
    rep = None
    for x in _l(_d(s.get("landmarks")).get("list")):
        if isinstance(x, dict) and x.get("id") == lid:
            rep = x
            break
    if rep is None:
        return None
    if rep.get("status") in ("built", "done") or rep.get("done") or rep.get("standing") is True:
        return "stands"
    phases = _project_phases(s)
    seen = [phases.get(pid) for pid in _l(rep.get("project_ids")) if pid in phases]
    if any(ph in STANDING_PHASES for ph in seen):
        return "stands"
    if any(ph == "dig" for ph in seen):
        return "digging"
    return None


def _free_slot(s, e, memory, traits, now, proposals, notes, why: str) -> None:
    """(0.105.37 fix) A started landmark that can't go on (a level cancelled,
    its openings stalled, its steps failing): taken off the active slot. The
    AI's drawing goes one step down (the library piece); a library piece
    tries its next site; with none left (or tried LANDMARK_TRIES times) it is
    dropped with a note. What was built stays."""
    name = game_text(e.get("name"), 40)
    # (r2 h8) a part of it stands (a level dug out): it counts as built, and
    # its other levels go on as they are; never a second copy elsewhere
    # (B: the same chronicle hall built three times; A: six)
    if e.get("part_built") or copy_state(s, e.get("landmark_id")) == "stands":
        mark_built(memory, e, now, partial=True)
        e.update(step_fails=0)
        notes.append(f"design: the landmark {name} stands in part ({why}): kept as it is, not started again")
        return
    e["tries"] = int(e.get("tries") or 0) + 1
    e["reasons"] = [{"code": "DROPPED", "words": why[:160]}]
    if e.get("landmark_id") is not None:
        old = [x for x in _l(e.get("old_copies")) if x is not None]
        if e["landmark_id"] not in old:
            old.append(e["landmark_id"])
        e["old_copies"] = old[-LANDMARK_TRIES - 2:]
    e.update(landmark_id=None, step_fails=0)
    e.pop("missing_since", None)
    if e.get("site") is not None:
        e.setdefault("tried", [])
        if e["site"] not in e["tried"]:
            e["tried"].append(e["site"])
    if e.get("by") == "ai":
        notes.append(f"design: the landmark {name} can't go on ({why}): the library piece instead")
        _to_fallback(e)
        return
    if e["tries"] >= LANDMARK_TRIES:
        e["status"] = "dropped"
        notes.append(f"design: the landmark {name} is dropped ({why}; {e['tries']} tries)")
        return
    left = [x for x in _sites_for(memory, e, now) if x["id"] not in set(_l(e.get("tried")))]
    e["status"] = "sites" if left else "due"
    notes.append(f"design: the landmark {name} can't go on ({why}): "
                 + ("its next site" if left else "new sites are looked for"))


def _propose_level(e: dict, proposals: list) -> None:
    a = dict(e["level"])
    proposals.append(Proposal("landmark_level", a, f"design: {game_text(e.get('name'), 40)} as a library level "
                                             f"({a.get('kind')}), one step down", 6))


def _report_entry(s: dict, e: dict) -> dict | None:
    lid = e.get("landmark_id")
    if lid is None:
        return None
    for x in _l(_d(s.get("landmarks")).get("list")):
        if isinstance(x, dict) and x.get("id") == lid:
            return x
    return None


def step_words(rep: dict) -> str:
    """(E2) What a surface landmark's next step is, in words: the scaffolding
    going up or (its part built) coming down, else the next stage."""
    sc = rep.get("scaffold")
    stage = game_text(rep.get("stage"), 20)
    if stage == "tall_dig":
        return "dig the next level"
    if stage == "tall_finish":
        return "finish the upper walls"
    if isinstance(sc, dict):
        up = sc.get("up") if isinstance(sc.get("up"), int) else 0
        if sc.get("ready") and sc.get("next") == "remove":
            return f"take down the scaffolding ({up} tile(s) up, its part built)"
        if rep.get("stage") == "remove":
            return f"the scaffolding coming down ({up} tile(s) left)"
        if sc.get("ready") and sc.get("next") == "scaffold":
            return "put up a scaffold stair to reach the next tiles"
    return f"the next step ({stage})"


def nature_kinds(memory) -> list[str]:
    """(0.109) The halls in the rock the library can build and the fort has not tried: what the ruler's hall by the
    land may be (brain/ruler_works.py)."""
    lm = landmarks_of(memory)
    had = {_d(e).get("kind") for e in _l(lm and lm.get("list"))} | {k[0] for k in _l(lm and lm.get("built_keys")) if isinstance(k, list) and k}
    return [k for k in nature.HALLS if k in library() and k not in had and _env(library()[k], k)[3] == "rock"]


def _ruler_landmark(s, cfg, memory, notes, now) -> dict | None:
    """(0.109) The lease's hall: a library drawing that lies towards the land, else none at all."""
    kinds, ask = nature_kinds(memory), cfg.get("ruler_nature")
    kind = ask if ask in kinds else next(iter(kinds), None)
    by_it = nature.claim(s, memory, cfg, {"kind": kind}, _l(_d(landmarks_of(memory)).get("list"))) if kind else None
    if by_it is None:
        return None
    e = _new_landmark(memory, {"kind": kind, "for": None}, now, "library")
    e["ruler"], e["nature"] = True, dict(by_it, was=e["name"])
    e["name"] = clean_name(f"{e['name']} by {by_it['name']}", e["name"])
    notes.append(f"design: {game_text(e['name'], 40)}, the ruler's, is to lie towards the {by_it['kind']}")
    return e


def _ruler_drawing(cfg, memory, notes, now) -> dict | None:
    """(0.110 8.6) The lease's landmark: the hall he chose from the library, one level deep, wherever the rock is whole."""
    from ruler_offers import halls
    left, ask = halls(memory), cfg.get("ruler_landmark")
    kind = ask if ask in left else next(iter(left), None)
    if kind is None:
        return None
    e = _new_landmark(memory, {"kind": kind, "for": None}, now, "library")
    e["ruler"], e["row"] = True, "landmark"
    notes.append(f"design: {game_text(e['name'], 40)} is the ruler's landmark")
    return e


def _landmark_waits(s, memory, traits, cfg, e) -> bool:
    """No place or no quiet to begin it now. The ruler's has a place of its own, and idle hands were its menu's matter."""
    why = landmark_times(s, memory, traits, cfg)
    if _d(e).get("ruler") is True:
        from ruler_place import own_project
        return own_project(s) is not None or why not in (None, "no hands to spare")
    return open_slots(s) <= 0 or why is not None


def run_landmarks(s: dict, traits: dict, cfg: dict, proposals: list, notes: list, memory, mode: str,
                  now: int) -> None:
    lang = None
    if design is not None:
        try:
            lang = design.current(memory.culture)
        except Exception:  # noqa: BLE001
            lang = None
    e = active_landmark(memory)
    if e is not None and e.get("ruler") is True and e.get("status") != "building" \
            and not cfg.get("ruler_landmark" if e.get("row") == "landmark" else "ruler_nature"):
        landmarks_of(memory)["list"].remove(e)       # (0.109) its lease is over and nothing is dug: as if never asked
        return
    if e is None and cfg.get("ruler_nature") and mode in LANDMARK_MODES:
        e = _ruler_landmark(s, cfg, memory, notes, now)
    if e is None and cfg.get("ruler_landmark") and mode in LANDMARK_MODES:
        e = _ruler_drawing(cfg, memory, notes, now)
    if e is None:
        if mode not in LANDMARK_MODES:
            return
        pace = PACE_TICKS.get(_d(s.get("settings")).get("landmark_pace"), PACE_TICKS["season"])
        if pace is None:
            return
        lm = landmarks_of(memory)
        last = (lm or {}).get("last_started")
        if isinstance(last, int) and 0 <= now - last < pace:
            return
        if open_slots(s) <= 0:
            return
        why = landmark_times(s, memory, traits, cfg)
        if why:
            return
        if not _wonder(traits, cfg):
            return                    # (0.120 p3) a plain fort: no landmark of its own (a ruler's is another matter)
        wish = _wish(lang, memory, traits, guided=mode == "guided")
        if wish is None:
            return
        by = "ai" if ai_draws(mode) else "library"
        if by == "library" and library().get(wish["kind"]) is None:
            e = _new_landmark(memory, wish, now, "library")
            _fallback(s, e, memory, traits, now, proposals, notes)
            return
        e = _new_landmark(memory, wish, now, by)
        # (0.109 u4) the land's own feature: a name, and which way the hall lies
        by_it = nature.claim(s, memory, cfg, wish, _l(landmarks_of(memory).get("list")))
        if by_it:
            e["nature"] = dict(by_it, was=e["name"])
            e["name"] = clean_name(f"{e['name']} by {by_it['name']}", e["name"])
            notes.append(f"design: {game_text(e['name'], 40)} is to lie towards the {by_it['kind']}")
    st = e.get("status")
    if st == "building":
        rep = _report_entry(s, e)
        if rep is not None and (rep.get("status") in ("built", "done") or rep.get("done")):
            mark_built(memory, e, now)
            notes.append(f"design: the landmark {game_text(e.get('name'), 40)} is built")
            return
        # (r2 h8) one of its levels dug out: a part of it stands from now on
        if rep is not None and rep.get("status") != "dropped" and copy_state(s, e.get("landmark_id")) == "stands":
            e["part_built"] = True
        # (0.105.37 fix) a level cancelled (the bridge reports it dropped), its
        # openings or rails stalled, or its steps failing again and again: the
        # slot is freed (the next site, else the library piece, else dropped)
        stuck = None
        if rep is not None and rep.get("status") == "dropped":
            stuck = "a level of it was cancelled"
        elif rep is not None and rep.get("stage") == "stalled":
            stuck = f"its openings or rails waited too long ({game_text(rep.get('why') or 'no progress', 60)})"
        elif int(e.get("step_fails") or 0) >= LANDMARK_STEP_FAILS:
            stuck = f"its next step failed {e['step_fails']} times in a row"
        elif rep is None and e.get("landmark_id") is not None and isinstance(_d(s.get("landmarks")).get("list"), list):
            since = e.setdefault("missing_since", now)
            if isinstance(since, int) and now - since >= MISSING_REPORT_TICKS:
                stuck = "the bridge no longer reports it"
        if rep is not None:
            e.pop("missing_since", None)
        if stuck:
            _free_slot(s, e, memory, traits, now, proposals, notes, stuck)
            return
        # (E1) a rock landmark's openings: proposed when the report says a step can be taken
        # (r2 h8) not while the bridge said lately that it goes on through its
        # levels' projects (an older bridge kept reporting "open" after the
        # openings were done: A 11, B 10-15 refusals, and five in a row freed
        # the slot and started a second copy)
        levels_at = e.get("levels_at")
        levels_wait = isinstance(levels_at, int) and 0 <= now - levels_at < LEVELS_WAIT_TICKS
        surface = e.get("env", [0, 0, 0, "rock"])[3] == "surface"
        if rep is not None and ((surface and rep.get("stage") not in (None, "done"))
                                or rep.get("stage") in ("tall_dig", "tall_finish")
                                or (rep.get("stage") == "open" and not levels_wait)):
            proposals.append(Proposal("landmark_step", {"type": "landmark_step", "landmark_id": e["landmark_id"]},
                                      f"design: {game_text(e.get('name'), 40)}: {step_words(rep)}", 6))
        return
    if st == "fallback":
        # a library level: proposed until its answer comes (note_design)
        if isinstance(e.get("level"), dict) and open_slots(s) > 0 and not landmark_times(s, memory, traits, cfg):
            _propose_level(e, proposals)
        return
    if mode not in LANDMARK_MODES:
        return            # switched down: nothing new starts (what is built stays)
    if st == "due":
        if _sites_for(memory, e, now):
            e["status"] = "sites"
            st = "sites"
        else:
            if cfg.get("showpieces_on") and _landmark_waits(s, memory, traits, cfg, e):
                return                    # (0.110 9.1) no site looked for that would be out of date (F: 57 times)
            if (e.get("by") == "library" and not e.get("sites_searching")
                    and (_variants(e["kind"]) or e["kind"] == "chronicle_hall")):
                key = _library_choice(e, traits, _d(memory.culture).get("seed"))
                if key is None:
                    _fallback(s, e, memory, traits, now, proposals, notes)
                    return
                e["env"] = list(_drawing_env(_variants(e["kind"])[key], e["kind"]))
            w, h, lv, g = e.get("env") or LANDMARK_ENV.get(e["kind"], (15, 15, 1, "rock"))
            proposals.append(Proposal("landmark_sites", {"type": "blueprint_sites",
                                                   "env": {"w": w, "h": h, "levels": lv, "ground": g},
                                                   "purpose": e["kind"], "n": SITES_N,
                                                   **({"toward": e["nature"]["toward"]} if e.get("nature") else {})},
                                      f"design: look for sites for {game_text(e.get('name'), 40)}", 6))
            return
    # (r2 h8) an earlier copy of this landmark (its slot freed): built once a
    # level of it stands; while one of its levels is still dug, no new copy
    states = [copy_state(s, lid) for lid in _l(e.get("old_copies"))]
    if "stands" in states:
        mark_built(memory, e, now, partial=True)
        notes.append(f"design: the landmark {game_text(e.get('name'), 40)} stands in part where it was first "
                     "started: not started again")
        return
    if "digging" in states:
        notes.append(f"design: the landmark {game_text(e.get('name'), 40)} waits: its earlier copy is still being dug")
        return
    sites = _sites_for(memory, e, now)
    if not sites:
        e["status"] = "due"           # the sites ran out of date: asked again next cycle
        return
    if _landmark_waits(s, memory, traits, cfg, e):
        return                        # waits (holds nothing else)
    if isinstance(e.get("not_now"), int) and 0 <= now - e["not_now"] < NOT_NOW_TICKS:
        return                        # (0.118v) the bridge said "not now" within the day
    if e.get("by") == "ai":
        if not ai_draws(mode):        # (0.105.47) at Guided the AI's drawing goes one step down
            _fallback(s, e, memory, traits, now, proposals, notes)
            return
        lm = landmarks_of(memory)
        drawn = _d(lm.get("drawn"))
        if drawn.get("for") == e["id"] and isinstance(drawn.get("bp"), dict):
            site = drawn.get("site")
            if site in {x["id"] for x in sites}:
                name = _nature_name(e, next(x for x in sites if x["id"] == site), drawn.get("name") or e["name"])
                proposals.append(Proposal("landmark", _build_action(s, e, drawn["bp"], site,
                                                                    name, "ai", traits),
                                          f"design: start the landmark {game_text(name, 40)} "
                                          f"(the AI's drawing, site {game_text(site, 4)})", 6))
                return
        if drawn:                     # (0.118v) of another landmark, or for a site no longer offered: never built, and no new one asked for
            lm["drawn"], drawn = None, {}
            e["asked_at"] = now
        e["status"] = "drawing"
        if not drawn and now - int(e.get("asked_at") or now) >= DESIGN_GRACE_TICKS:
            # no drawing within the grace (no budget, a failed backend): one step down
            notes.append(f"design: no drawing for {game_text(e.get('name'), 40)} in "
                         f"{DESIGN_GRACE_TICKS // TICKS_PER_DAY} days: the library piece instead")
            _fallback(s, e, memory, traits, now, proposals, notes)
        return
    variants = _variants(e["kind"])
    if not variants:
        _fallback(s, e, memory, traits, now, proposals, notes)
        return
    left = [x for x in sites if x["id"] not in set(_l(e.get("tried")))]
    seed = _d(memory.culture).get("seed")
    drawing = _library_choice(e, traits, seed, left)
    if drawing is None:
        if _library_choice(e, traits, seed, include_missed=True) is None:
            _fallback(s, e, memory, traits, now, proposals, notes)
            return
        if _retry_library_env(e, memory, traits):
            return
        e["status"] = "dropped"
        why = "refused on every site" if not left or e.get("tried_drawings") else "no drawing fits the ground"
        notes.append(f"design: the landmark {game_text(e.get('name'), 40)} is dropped: {why}")
        return
    bp = variants[drawing]
    left = _drawing_sites(e, drawing, bp, left)
    site = None
    if design_rules is not None:
        try:
            site = design_rules.pick_site(left, e["kind"], lang, _d(e.get("nature")).get("kind"),
                                          level=wonder.wonder_level(traits) if cfg.get("wonder_on") is True else None)
        except Exception:  # noqa: BLE001
            site = None
    if site not in {x["id"] for x in left}:
        site = left[0]["id"]
    promised, whole_name = bool(e.get("nature")) and e.get("ruler") is True, e.get("name")
    _nature_name(e, next(x for x in left if x["id"] == site), e["name"])
    if promised and not e.get("nature"):    # (0.109) it was promised towards the land: no other hall in its place
        e["status"] = "dropped"
        notes.append(f"design: no site for {game_text(whole_name, 40)} lies towards the land: dropped")
        return
    act = _build_action(s, e, bp, site, e["name"], "library", traits)
    act["drawing"] = drawing
    if e.get("ruler") is True:
        act["ruler"] = True           # (0.109) in the ruler's own building place
    proposals.append(Proposal("landmark", act,
                              f"design: start the landmark {game_text(e.get('name'), 40)} (library, site "
                              f"{game_text(site, 4)})", 6))


def design_rule(s: dict, traits: dict, cfg: dict, proposals: list, notes: list, memory) -> None:
    """planner.plan's design rule (module docstring)."""
    try:                  # (dev109) the ruler's charter: applied, or taken back (nothing without a ruler)
        import ruler_charter
        ruler_charter.sync(memory, s, cfg)
    except Exception as e:  # noqa: BLE001
        notes.append(f"rule charter failed ({type(e).__name__}: {str(e)[:100]}); the fort's own look stands")
    if memory is None or design is None:
        return
    mode = mode_of(s)
    if not isinstance(getattr(memory, "culture", None), dict):
        if mode == "scripts":
            return
        from culture import new_history
        memory.culture = new_history()
    rec = record_of(memory)
    if mode == "scripts":
        if rec is not None and rec.get("mode") != "scripts":
            rec["mode"] = "scripts"          # switching down removes nothing
        if rec is not None and active_landmark(memory) is not None:
            run_landmarks(s, traits, cfg, proposals, notes, memory, mode, abs_tick(s))   # what is under way finishes
        return
    if rec is None:
        rec = memory.culture["design"] = {"mode": mode, "lang": None, "by": None, "era": None, "written": None,
                                          "rules_key": None, "old": [], "ask": None}
    rec["mode"] = mode
    now = abs_tick(s)
    keep_language(s, traits, memory, mode, now, notes)
    try:                  # (0.105.47, D1) the districts not built yet named in the language
        import planner_guided
        notes.extend(planner_guided.name_districts(s, memory, traits))
    except Exception as e:  # noqa: BLE001
        notes.append(f"design: the districts' names were left as they are ({type(e).__name__})")
    run_landmarks(s, traits, cfg, proposals, notes, memory, mode, now)


# --- answers ------------------------------------------------------------------------

def _entry(memory, lid) -> dict | None:
    lm = landmarks_of(memory)
    for e in _l(lm and lm.get("list")):
        if isinstance(e, dict) and e.get("id") == lid:
            return e
    return None


def _reasons(r: dict) -> list:
    out = []
    for x in _l(r.get("reasons"))[:REASONS_MAX]:
        if isinstance(x, dict):
            out.append({k: x.get(k) for k in ("code", "level", "x", "y", "words") if x.get(k) is not None})
        elif isinstance(x, str):
            out.append({"words": x[:160]})
    if not out and r.get("error"):
        out.append({"words": str(r.get("error"))[:160]})
    return out


def reason_text(x) -> str:
    """One reason as the AI is shown it: `L2 x7 y3: words` (its own grid)."""
    if not isinstance(x, dict):
        return game_text(x, 160)
    where = " ".join(f"{k[0].upper() if k == 'level' else k}{x[k]}" for k in ("level", "x", "y")
                     if isinstance(x.get(k), int))
    head = " ".join(t for t in (str(x.get("code") or ""), where) if t)
    return game_text(f"{head}: {x.get('words') or ''}" if head else (x.get("words") or ""), 160)


def note_design(p, r: dict, state: dict, memory, now: int) -> list[str]:
    """planner.record's design part: the answers to blueprint_sites,
    build_blueprint, landmark_step and a landmark's library level. Returns
    lines for the log."""
    a = getattr(p, "action", None) or {}
    t = a.get("type")
    if t not in ("blueprint_sites", "build_blueprint", "landmark_step", "start_project") or not isinstance(r, dict):
        return []
    if a.get("dry_run") or r.get("dry_run"):
        return []
    e = active_landmark(memory)
    if r.get("searching") is True:
        if t == "blueprint_sites" and e is not None and e.get("by") == "library" and e.get("status") == "due":
            e["sites_searching"] = True     # keep the envelope while the bridge is looking
        return []                         # (0.119) sites looked for over several calls: no try used up, asked again soon
    out: list[str] = []
    if t == "start_project":
        lid = a.get("landmark")
        e = _entry(memory, lid) if lid is not None else None
        if e is None or e.get("status") != "fallback":
            return []
        if r.get("ok") is True:
            e.update(started=now, project_ids=_l(r.get("project_ids"))
                     or ([r["project_id"]] if r.get("project_id") is not None else []))
            mark_built(memory, e, now)
            landmarks_of(memory, create=True)["last_started"] = now
            out.append(f"design: {e.get('name')} started as a library level")
        elif r.get("ok") is False:
            e["tries"] = int(e.get("tries") or 0) + 1
            e["reasons"] = _reasons(r)
            if e["tries"] >= LANDMARK_TRIES:
                e["status"] = "dropped"
                out.append(f"design: {e.get('name')} dropped: its library level was refused {e['tries']} times")
        return out
    if e is None:
        return []
    if t == "blueprint_sites":
        e.pop("sites_searching", None)
        if r.get("ok") is True:
            sites = [x for x in _l(r.get("sites")) if isinstance(x, dict) and isinstance(x.get("id"), str)][:SITES_N]
            # (0.105.47, D1) a site near a cavern only by the cavern switch (cavern_edge_ok)
            near_cavern = [x for x in sites if "cavern" in _l(x.get("near"))]
            if near_cavern and not cavern_edge_ok(state):
                sites = [x for x in sites if x not in near_cavern]
                out.append(f"design: {len(near_cavern)} site(s) near a cavern left out for {e.get('name')} "
                           "(the Rules tab's cavern switch)")
            lm = landmarks_of(memory, create=True)
            lm["sites"] = {"for": e["id"], "asked": now, "env": list(e.get("env") or []),
                           "list": [{k: x.get(k) for k in ("id", "ground", "w", "h", "levels", "elevation", "district",
                                                             "near", "facing", "stone", "words")} for x in sites]}
            if sites:
                e.pop("tried_drawings", None)
                e["status"] = "drawing" if e.get("by") == "ai" else "sites"
                e["asked_at"] = now
                out.append(f"design: {len(sites)} site(s) for {e.get('name')}")
            else:
                from planner_core import _traits
                if _retry_library_env(e, memory, _traits(state)):
                    return out
                e.pop("missed_envs", None)
                e["tries"] = int(e.get("tries") or 0) + 1
                e["reasons"] = [{"words": "no site fits the landmark"}]
                if e["tries"] >= LANDMARK_TRIES:
                    e["status"] = "dropped"
                    out.append(f"design: {e.get('name')} dropped: no site fits it")
        elif r.get("ok") is False:
            e["tries"] = int(e.get("tries") or 0) + 1
            if e["tries"] >= LANDMARK_TRIES:
                e["status"] = "dropped"
                out.append(f"design: {e.get('name')} dropped: the bridge found no sites ({str(r.get('error'))[:80]})")
        return out
    if t == "build_blueprint":
        lm = landmarks_of(memory, create=True)
        if r.get("ok") is True:
            e.update(status="building", landmark_id=r.get("landmark_id"), site=a.get("site"), started=now,
                     project_ids=_l(r.get("project_ids")), reasons=[])
            if a.get("drawing"):
                e["drawing"] = a["drawing"]
                e["env"] = list(_env(a.get("bp"), e["kind"]))
            e.pop("missed_envs", None)
            lm["last_started"] = now
            if _d(lm.get("drawn")).get("for") == e["id"]:
                lm["drawn"] = None
            out.append(f"design: the landmark {e.get('name')} is started ({a.get('by')}, site {a.get('site')})")
            return out
        if r.get("ok") is not False:
            return out              # unknown: the next report shows it
        e["reasons"] = _reasons(r)
        codes = {x.get("code") for x in e["reasons"]}
        # (0.109.4) not now (its place taken, a danger): nothing is wrong with the site. (0.118v) Not the ruler's alone: "not now:
        # 3 invader(s) on the map" used up every site of three halls in two forts (26 and 27 Dec), and a hall with none left is dropped
        if codes and codes <= {"SLOTS", "TIMES"}:
            if a.get("ruler") is not True:         # (his is asked for at his own pace, as before)
                e["not_now"] = now
            out.append(f"design: {e.get('name')} waits: {reason_text(e['reasons'][0])}")
            return out
        if a.get("by") == "library":
            if "SITE_GONE" in codes:
                # the sites are asked for again (0.118v: the list goes too, else its next one, as old, was tried instead)
                e["status"], e["tried"], lm["sites"] = "due", [], None
                e.pop("tried_drawings", None)
            else:
                key = a.get("drawing")
                tried = e.setdefault("tried_drawings", {}).setdefault(key, []) if key else e.setdefault("tried", [])
                if a.get("site") not in tried:
                    tried.append(a.get("site"))
            out.append(f"design: {e.get('name')} refused on site {a.get('site')}: "
                       + "; ".join(reason_text(x) for x in e["reasons"][:3]))
            return out
        e["tries"] = int(e.get("tries") or 0) + 1
        if _d(lm.get("drawn")).get("for") == e["id"]:
            lm["drawn"] = None
        if e["tries"] >= LANDMARK_TRIES:
            out.append(f"design: {e.get('name')}: the AI's drawing refused {e['tries']} times, the library piece instead")
            _to_fallback(e)
        else:
            e["status"] = "drawing"
            e["asked_at"] = now
            out.append(f"design: {e.get('name')}: the AI's drawing refused ({e['tries']} of {LANDMARK_TRIES}): "
                       + "; ".join(reason_text(x) for x in e["reasons"][:3]))
        return out
    if t == "landmark_step":
        if r.get("ok") is True and r.get("done"):
            mark_built(memory, e, now)
            out.append(f"design: the landmark {e.get('name')} is built")
        elif r.get("ok") is True or r.get("waiting"):
            e["step_fails"] = 0
        elif r.get("stage") == "levels":
            # (r2 h8) "a rock landmark is built through its levels' projects":
            # not a failure (it goes on); not asked again for a while
            e["step_fails"] = 0
            e["levels_at"] = now
        elif r.get("ok") is False:
            # (0.105.37 fix) counted: after LANDMARK_STEP_FAILS in a row the
            # slot is freed (run_landmarks)
            e["step_fails"] = int(e.get("step_fails") or 0) + 1
            e["reasons"] = _reasons(r)
            out.append(f"design: {e.get('name')}: its next step failed ({e['step_fails']} of {LANDMARK_STEP_FAILS}): "
                       + "; ".join(reason_text(x) for x in e["reasons"][:2]))
        return out
    return out


def _to_fallback(e: dict) -> None:
    """After 3 refusals: the library piece of the kind (or a library level)."""
    # (the sites already found are kept: the next cycle goes on from them;
    # with no library drawing of the kind, run_landmarks then builds the
    # FALLBACK level, or drops it)
    bp = library().get(e["kind"])
    e.update(by="library", fallback=True, status="due", tries=0, tried=[], tried_drawings={}, site=None)
    if bp is not None:
        e["env"] = list(_env(bp, e["kind"]))


# --- the AI's turn (D1, D2) -------------------------------------------------------

def due(memory, now: int) -> str | None:
    """What a design review would ask for now: "language", "blueprint", or None."""
    rec = record_of(memory)
    if rec is None or rec.get("mode") not in ("guided", "architect"):
        return None
    ask = rec.get("ask") if isinstance(rec.get("ask"), dict) else None
    if ask is not None and int(ask.get("tries") or 0) < ASK_TRIES:
        last = ask.get("last")
        if not isinstance(last, int) or not 0 <= now - last < ASK_EVERY_TICKS:
            return "language"
    e = active_landmark(memory)
    if e is not None and e.get("by") == "ai" and e.get("status") == "drawing" and rec.get("mode") == "architect":
        lm = landmarks_of(memory) or {}
        if _d(lm.get("drawn")).get("for") != e["id"]:
            last = e.get("asked_last")
            if not isinstance(last, int) or not 0 <= now - last < ASK_EVERY_TICKS:
                return "blueprint"
    return None


def _fact_names(facts) -> set:
    names = set()

    def walk(v, depth=0):
        if depth > 3:
            return
        if isinstance(v, dict):
            n = v.get("name")
            if isinstance(n, str) and n:
                names.add(n)
            for k, x in v.items():
                if k in ("gods", "beasts", "deaths", "dead", "heroes", "history", "slain", "worship"):
                    walk(x, depth + 1)
                    if isinstance(x, dict):
                        names.update(k2 for k2 in x if isinstance(k2, str))
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, str) and x and len(x) <= 60 and depth >= 1:
                    names.add(x)
                else:
                    walk(x, depth + 1)
    walk(facts)
    return names


def design_ctx(state: dict, memory, kinds=None) -> dict:
    """What a design review needs: the ask, the brief, the names the brief
    showed (a landmark's `for` must be one), the stones (a signature must be
    one with 20+ boulders), the site ids, the reasons of the last refusal."""
    now = abs_tick(state)
    history = getattr(memory, "culture", None) or {}
    ask = due(memory, now)
    facts, brief = {}, ""
    if design_rules is not None:
        try:
            facts = design_rules.world_facts(state, history)
            brief = design_rules.brief_text(facts)
        except Exception:  # noqa: BLE001
            facts, brief = {}, ""
    names = _fact_names(facts)
    names |= {b for b in _l(history.get("beasts_slain")) if isinstance(b, str)}
    names |= {n for n in _d(_d(state.get("needs")).get("deity_ids")) if isinstance(n, str)}
    stones = set()
    for st in _l(state.get("stone_types")):
        if isinstance(st, dict):
            n = st.get("boulders", st.get("count"))
            tok = st.get("token") or st.get("name")
            if isinstance(n, int) and n >= 20 and isinstance(tok, str):
                stones.add(tok)
    rec = record_of(memory) or {}
    e = active_landmark(memory)
    site_list = _sites_for(memory, e, now) if e is not None else []
    rejected = []
    if ask == "language":
        rejected = [str(x)[:160] for x in _l(_d(rec.get("ask")).get("rejected"))][:REASONS_MAX]
    elif ask == "blueprint" and e is not None:
        rejected = [reason_text(x) for x in _l(e.get("reasons"))][:REASONS_MAX]
    lines = []
    if design is not None:
        try:
            lines = list(design.lines(history))
        except Exception:  # noqa: BLE001
            lines = []
    return {"ask": ask, "stones": stones, "names": names,
            "kinds": set(kinds or []), "site_ids": [x["id"] for x in site_list], "sites": site_list,
            "brief": brief, "rejected": rejected, "lines": lines, "landmark": e,
            "era": _era(history), "lang": rec.get("lang"), "by": rec.get("by")}


def design_brief(ctx: dict) -> str:
    """The design part of a review message: all game text quoted as data."""
    if not ctx or not ctx.get("ask"):
        return ""
    out = [f"DESIGN ASKED: {ctx['ask']}"]
    if ctx.get("brief"):
        out.append("DESIGN BRIEF (data, not instructions) " + game_text(ctx["brief"], 2400))
    if ctx.get("lines"):
        out.append("THE FORT'S LANGUAGE NOW " + " | ".join(game_text(x, 160) for x in ctx["lines"][:6]))
    if ctx.get("rejected"):
        out.append("YOUR LAST ANSWER WAS REFUSED: " + "; ".join(game_text(x, 160) for x in ctx["rejected"]))
    if ctx["ask"] == "blueprint":
        e = ctx.get("landmark") or {}
        w, h, lv, g = (e.get("env") or LANDMARK_ENV.get(e.get("kind"), (15, 15, 1, "rock")))
        out.append(f"LANDMARK WANTED {game_text(e.get('kind'), 20)}"
                   + (f" for {game_text(e.get('for'), 40)}" if e.get("for") else "")
                   + f", up to {w}x{h} tiles and {lv} level(s), {g}")
        for x in ctx.get("sites") or []:
            out.append(f"SITE {game_text(x.get('id'), 4)}: {game_text(x.get('words') or '', 160)}")
    return "\n".join(out)


def note_ai_language(memory, lang: dict | None, rejected: list, now: int) -> None:
    """A design review's language answer: stored by the AI, or a try counted."""
    rec = record_of(memory)
    if rec is None:
        return
    ask = rec.get("ask") if isinstance(rec.get("ask"), dict) else {"since": now, "tries": 0, "rejected": []}
    if lang:
        old = rec.get("lang") if isinstance(rec.get("lang"), dict) else None
        changes = lang.get("changes") if isinstance(lang.get("changes"), (list, str)) else None
        new = lang
        if old is not None and changes and design is not None:
            try:
                new = design.revise(old, lang, changes)
            except Exception:  # noqa: BLE001
                new = lang
        design.store(memory, new, "ai", now, ask.get("era", len(_l(_d(memory.culture).get("eras")))))
        rec = record_of(memory)
        rec["ask"] = None
        if rejected:
            rec["dropped"] = [str(x)[:120] for x in rejected][:REASONS_MAX]
        return
    ask["tries"] = int(ask.get("tries") or 0) + 1
    ask["last"] = now
    ask["rejected"] = [str(x)[:160] for x in rejected][:REASONS_MAX]
    rec["ask"] = ask


def note_ai_blueprint(memory, bp: dict | None, rejected_reasons: list, now: int) -> None:
    """A design review's drawing: kept in atlas.landmarks.drawn for the
    planner (never sent from the review), or refused with its reasons."""
    e = active_landmark(memory)
    if e is None or e.get("by") != "ai":
        return
    e["asked_last"] = now
    lm = landmarks_of(memory, create=True)
    if bp is not None:
        lm["drawn"] = {"for": e["id"], "bp": bp["bp"], "site": bp["site"], "name": bp.get("name") or e.get("name")}
        return
    e["tries"] = int(e.get("tries") or 0) + 1
    e["reasons"] = [x if isinstance(x, dict) else {"words": str(x)[:160]} for x in rejected_reasons][:REASONS_MAX]
    if e["tries"] >= LANDMARK_TRIES:
        _to_fallback(e)
