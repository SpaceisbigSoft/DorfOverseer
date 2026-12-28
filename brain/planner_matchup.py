"""planner_matchup: a threat judged against the fort's squads (0.105.45, Phase 11 (a)).

The bridge (lua/ai-threat-facts.lua) puts on each `others_on_map.threats` row
what the threat brings to a fight: its attacks (and venom), breath kinds
(fire, dragonfire, web, poison gas, dust, "deadly"), webs, no pain / no
exertion / no stun, regeneration, a natural-armour hint, raising the dead,
its speed and its wounds, with `facts = 1`. The squads' `power` (lua/ai-
military.lua squad_power) is split into `melee_power` and `ranged_power`.

- `facts_mult(t)`: what the facts add to a threat's strength (with reasons),
  used by planner_military.threat_power when the row has `facts`.
- `squad_weights(t)`: how much melee and ranged power count against it (a
  fire breather: only ranged; a flier: ranged more, melee less).
- `judge(threats, squads, factor)` and `matchup(t, squads)`: the squads'
  effective strength against the threats' need, the ratio and the reasons in
  words. With rows that have no `facts` (an older bridge) the ratio is the
  old one exactly: total power against threat_power.

Why (A, 4-5 Nov): a breathing titan scored 39 against squads of 488 and 25
soldiers died in six minutes; F's hill titan killed 42 in the shelter.
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["BREATH_WEIGHT", "facts_mult", "squad_weights", "squad_split", "judge", "matchup", "fight_bar", "strike_bar", "weakened", "clusters", "groups_apart", "all_out", "siege_days", "losses_turned", "fire_breather", "melee_bar", "shoots", "ranged_only", "fight_bar_of", "beast_plan", "fight_judged", "INSIDE_FLOOR", "inside_floor", "fight_or_hide"]

# (0.105.45) a breath's weight against squads that close in (the highest of
# its kinds counts): fire and dragonfire burn a squad in its armour, deadly
# dust or poison gas lays out everyone in the cloud, webs hold soldiers
# while it strikes
BREATH_WEIGHT = {"dragonfire": 6.0, "fire": 4.0, "poison_gas": 5.0, "dust": 2.5, "web": 2.0,
                 "spit": 1.5, "rock": 1.5, "other": 1.5, "deadly": 6.0}
SYNDROME_ATTACK = 2.0       # venom in a bite or sting
DEADLY_ATTACK = 2.5         # ...whose syndrome kills or cripples
NO_PAIN = 1.3
NO_EXERT = 1.15
NO_STUN = 1.15
REGENERATES = 1.5
ARMOR_STEP = 0.25           # per level of natural armour (0-3)
WEBS = 1.3                  # spins webs (no web spray)
UNDEAD_RAISER = 1.5
OTHER_ABILITY = 1.5         # an ability the bridge couldn't name (was x3 for any, GREAT_ABILITY)
FLIER = 1.5                 # as GREAT_FLIER
SPEED_LO, SPEED_HI = 0.8, 1.3

# how much melee (wm) and ranged (wr) power count against a threat that...
WEIGHT_FIRE = (0.0, 1.0)            # breathes fire or dragonfire: only ranged
WEIGHT_CLOUD = (0.35, 1.0)          # breathes poison gas or deadly dust
WEIGHT_DUST = (0.6, 1.0)            # breathes dust (no deadly syndrome known)
WEIGHT_WEB = (0.6, 1.0)             # sprays or spins webs
WEIGHT_FLIER = (0.6, 1.25)          # flies: it picks its fights, crossbows reach it
WEIGHT_VENOM = (0.8, 1.1)           # venom in its attacks: every blow taken counts

BREATH_WORDS = {"dragonfire": "dragonfire", "fire": "fire", "poison_gas": "poison gas", "dust": "dust",
                "web": "webs", "spit": "spit", "rock": "rocks", "other": "something"}


from util import num_or_none as _num  # noqa: E402  (r6 c2) was a copy here


def _breath(t: dict) -> list:
    return [str(b) for b in _l(t.get("breath"))]


# (0.105.140 G6) The weights for a row from the newer bridge (`facts_v` 2:
# strength, main/edged/latching attacks, the venom's and the breath's class).
# The old weighting was breath-led (Deathlobster's "deadly" vapour that only
# lays dwarves out: x6) and missed what the live killers had: B's Crawledace
# (17 dead in 12 s: a latching bite that impairs, two edged horns, webs) was
# judged 2.6x and every squad went.
STR_REF = 1000.0                    # strength x sqrt(strength / this) (a dwarf ~1000; beasts 773-1775)
STR_LO, STR_HI = 300.0, 3000.0      # strength read within these
MAIN_STEP = 0.2                     # per main attack past the first
EDGE_STEP, EDGE_MAX = 0.15, 2       # per edged attack, the first two
MAIN_MAX = 6                        # (r140 verifier) main attacks counted, at most (an endless number read: not a crash)
VENOM_LATCHED = {"kill": 2.5, "disable": 2.0, "mild": 1.3}   # a venom in a latching attack (it holds on)
VENOM_LOOSE = {"kill": 2.0, "disable": 1.6, "mild": 1.2}     # in one that doesn't latch
WEBS_V2 = 1.5                       # spins or sprays webs
WEBS_VENOM = 1.5                    # ...and more with a latching venom (held, then bitten)
BREATH_V2 = {"dragonfire": 6.0, "fire": 4.0}                 # fire is fire
CLOUD_V2 = {"kill": 4.0, "disable": 2.0, "mild": 1.3}        # gas, vapour or dust by what it does (Deathlobster: 2, was 6)
CLOUD_UNKNOWN = 1.5                 # a cloud whose effects can't be read
SPIT_V2 = 1.3                       # spit, rocks, something else
FLIER_V2 = 1.2


def facts_v2(t: dict) -> bool:
    """(0.105.140 G6) A row with the newer bridge's facts."""
    return bool(t.get("facts")) and (_num(t.get("facts_v")) or 0) >= 2


def _facts_mult_v2(t: dict) -> tuple[float, list]:
    mult, why = 1.0, []
    st = _num(t.get("strength"))
    st = st if st is not None and abs(st) < 1e12 else None      # (r140 verifier) nan or an endless number: unknown
    if st and st > 0:
        f = (max(STR_LO, min(STR_HI, st)) / STR_REF) ** 0.5
        mult *= f
        if f >= 1.1 or f <= 0.9:
            why.append(f"it is {'strong' if f > 1 else 'weak'} (strength {int(st)}, x{f:.2g})")
    att = _d(t.get("attacks"))
    main = _num(att.get("main")) or 0
    main = int(min(main, MAIN_MAX)) if main == main else 0
    edge = _num(att.get("edge")) or 0
    edge = int(min(edge, 99)) if edge == edge else 0
    fa = 1 + MAIN_STEP * max(0, main - 1) + EDGE_STEP * min(edge, EDGE_MAX)
    if fa > 1:
        mult *= fa
        why.append(f"it strikes {max(main, 1)} way(s) at once, {edge} edged (x{fa:.2g})")
    venom = str(att.get("venom") or "")
    latch = bool(att.get("venom_latch"))
    if venom in VENOM_LATCHED:
        f = (VENOM_LATCHED if latch else VENOM_LOOSE)[venom]
        mult *= f
        why.append({"kill": "its venom kills", "disable": "its venom lays out", "mild": "its venom hurts"}[venom]
                   + (" and it holds on" if latch else "") + f" (x{f:g})")
    elif att.get("deadly") or att.get("syndrome") or t.get("syndrome_attack"):
        f = VENOM_LOOSE["kill" if att.get("deadly") else "mild"]
        mult *= f
        why.append(f"its attacks carry a venom (x{f:g})")
    br = set(_breath(t))
    if t.get("webs") or "web" in br:
        f = WEBS_V2 * (WEBS_VENOM if venom in VENOM_LATCHED and latch else 1.0)
        mult *= f
        why.append(f"its webs hold soldiers (x{f:g})")
    fire = [BREATH_V2[b] for b in br if b in BREATH_V2]
    fx = str(t.get("breath_fx") or "")
    if fire:
        f = max(fire)
        mult *= f
        why.append(f"it breathes {'dragonfire' if 'dragonfire' in br else 'fire'} (x{f:g})")
    elif br & {"poison_gas", "dust"}:
        f = CLOUD_V2.get(fx, CLOUD_V2["kill"] if "deadly" in br and not fx else CLOUD_UNKNOWN)
        mult *= f
        what = "poison gas" if "poison_gas" in br else "dust"
        why.append(f"it breathes {what}" + {"kill": " that kills", "disable": " that lays dwarves out",
                                             "mild": " that hurts"}.get(fx, "") + f" (x{f:g})")
    elif br & {"spit", "rock", "other"}:
        mult *= SPIT_V2
        why.append(f"it spits or throws something (x{SPIT_V2:g})")
    elif t.get("abilities") and not t.get("undead_raiser") and not t.get("webs"):
        mult *= OTHER_ABILITY
        why.append(f"it has abilities the AI can't name (x{OTHER_ABILITY:g})")
    mult, why = _facts_common(t, mult, why)
    if t.get("flier"):
        mult *= FLIER_V2
        why.append("it flies")
    if t.get("body_mat"):
        why.append(f"its body is {str(t['body_mat']).split(':')[-1].lower()}")
    k = _num(t.get("kills"))
    if k and k >= 5:
        why.append(f"it has killed {int(k)}")
    return mult, why


def _facts_common(t: dict, mult: float, why: list) -> tuple[float, list]:
    """The weights both formulas share: toughness, healing, armour, raising
    the dead, speed (reasons appended)."""
    tough = [w for k, w in (("no_pain", "feels no pain"), ("no_exert", "never tires"), ("no_stun", "can't be stunned"))
             if t.get(k)]
    for k, f in (("no_pain", NO_PAIN), ("no_exert", NO_EXERT), ("no_stun", NO_STUN)):
        if t.get(k):
            mult *= f
    if tough:
        why.append("it " + ", ".join(tough))
    if t.get("regenerates"):
        mult *= REGENERATES
        why.append(f"it heals its wounds (x{REGENERATES:g})")
    lvl = _num(t.get("armor"))
    if lvl and lvl > 0:
        lvl = min(3, lvl)
        mult *= 1 + ARMOR_STEP * lvl
        why.append(f"it is armoured ({t.get('armor_kind') or 'tough hide'})")
    if t.get("undead_raiser"):
        mult *= UNDEAD_RAISER
        why.append("it raises the dead")
    sp = _num(t.get("speed"))
    if sp and sp > 0:
        f = max(SPEED_LO, min(SPEED_HI, 0.85 + 0.15 * sp))
        mult *= f
        if sp >= 1.5:
            why.append(f"it is fast ({sp:.1f}x a dwarf)")
        elif sp <= 0.6:
            why.append("it is slow")
    return mult, why


def _facts_wounds(t: dict, mult: float, why: list) -> tuple[float, list]:
    lost = _num(t.get("blood_lost"))
    if lost and lost > 0:
        mult *= 1 - 0.6 * min(lost, 0.8)
        why.append(f"it has lost {round(lost * 100)}% of its blood")
    wounds = _num(t.get("wounds"))
    if wounds and wounds >= 10:
        mult *= 0.85
        why.append(f"it carries {int(wounds)} wounds")
    return mult, why


def facts_mult(t: dict) -> tuple[float, list]:
    """What the bridge's facts add to a threat's strength: (multiplier,
    reasons). Flight counts here too (as GREAT_FLIER did). (0.105.140 G6) A
    row from the newer bridge (facts_v 2) is weighed by _facts_mult_v2."""
    if facts_v2(t):
        return _facts_wounds(t, *_facts_mult_v2(t))
    mult, why = 1.0, []
    br = _breath(t)
    if br:
        w = max(BREATH_WEIGHT.get(b, 1.5) for b in br)
        mult *= w
        kinds = [BREATH_WORDS.get(b, b) for b in br if b != "deadly"]
        why.append(f"it breathes {' and '.join(kinds) or 'a cloud'}"
                   + (" that kills" if "deadly" in br else "") + f" (x{w:g})")
    elif t.get("abilities") and not t.get("undead_raiser"):
        mult *= OTHER_ABILITY
        why.append(f"it has abilities the AI can't name (x{OTHER_ABILITY:g})")
    att = _d(t.get("attacks"))
    if att.get("deadly"):
        mult *= DEADLY_ATTACK
        why.append(f"its attacks carry a deadly venom (x{DEADLY_ATTACK:g})")
    elif t.get("syndrome_attack") or att.get("syndrome"):
        mult *= SYNDROME_ATTACK
        why.append(f"its attacks carry a venom (x{SYNDROME_ATTACK:g})")
    if t.get("webs") and "web" not in br:
        mult *= WEBS
        why.append("it spins webs")
    mult, why = _facts_common(t, mult, why)
    if t.get("flier"):
        mult *= FLIER
        why.append("it flies")
    return _facts_wounds(t, mult, why)


def squad_weights(t: dict, inside: bool = False) -> tuple[float, float, list]:
    """(melee weight, ranged weight, reasons) against one threat. A row with
    no facts: (1, 1, []), the old judgement.

    (0.105.138) `inside`: the beast is inside the fort, among the dwarves.
    Its breath (fire, a cloud, dust, webs) already weighs in its strength
    (facts_mult's x2-6); outside the melee share is cut again for it (the
    soldiers who close in walk into it, and they need not). Inside it falls
    on soldiers and civilians alike whether the squads close in or not, and
    hiding is no way out: the breath counts once (no melee cut for it)."""
    if not t.get("facts"):
        return 1.0, 1.0, []
    br = set(_breath(t))
    wm, wr, why = 1.0, 1.0, []

    def take(w, words):
        nonlocal wm, wr
        wm, wr = wm * w[0], max(wr, w[1])
        why.append(words)
    if inside:
        if br - {"spit", "rock", "other"} or t.get("webs") or t.get("fire_breather") is True:
            why.append("inside the fort its breath falls on everyone: counted once, in its strength")
        br = set()
        t = {k: v for k, v in t.items() if k not in ("webs", "fire_breather")}
    if br & {"fire", "dragonfire"} or t.get("fire_breather") is True:
        take(WEIGHT_FIRE, "against its fire only ranged squads count")
    elif "poison_gas" in br or ("dust" in br and "deadly" in br) or "deadly" in br:
        take(WEIGHT_CLOUD, "its cloud lays out soldiers who close in: ranged squads count more")
    elif "dust" in br:
        take(WEIGHT_DUST, "its dust falls on soldiers who close in")
    if "web" in br or t.get("webs"):
        take(WEIGHT_WEB, "its webs hold the soldiers who close in")
    if t.get("flier"):
        take(WEIGHT_FLIER, "it flies: crossbows count more, melee less")
    if t.get("syndrome_attack") or _d(t.get("attacks")).get("syndrome"):
        take(WEIGHT_VENOM, "every blow it lands poisons")
    return wm, wr, why


def squad_split(q: dict) -> tuple[float, float]:
    """A squad's (melee, ranged) power; an older bridge's squad (no split):
    all of its power as melee."""
    p = _d(q.get("power"))
    total = float(_num(p.get("power")) or 0)
    m, r = _num(p.get("melee_power")), _num(p.get("ranged_power"))
    if m is None or r is None:
        return total, 0.0
    return float(m), float(r)


def judge(threats, squads: list, factor=None, inside: bool = False) -> dict:
    """The squads against the threats: {army (effective), total (the raw
    power sum), need, ratio, reasons}. `factor(t)`: what the fort learned
    of that kind (memory.fight_factor), 1 by default. `inside`: the
    threats are inside the fort, among the dwarves (squad_weights)."""
    from planner_military import threat_power
    ts = [t for t in (threats if isinstance(threats, list) else [threats]) if isinstance(t, dict)]
    melee = ranged = total = 0.0
    for q in squads or []:
        if isinstance(q, dict):
            m, r = squad_split(q)
            melee, ranged = melee + m, ranged + r
            total += float(_num(_d(q.get("power")).get("power")) or 0)
    need, wm_sum, wr_sum, reasons = 0.0, 0.0, 0.0, []
    for t in ts:
        f = float(factor(t)) if callable(factor) else 1.0
        n = threat_power(t) * f
        wm, wr, why = squad_weights(t, inside)
        need += n
        wm_sum, wr_sum = wm_sum + wm * n, wr_sum + wr * n
        if t.get("facts"):
            for w in facts_mult(t)[1] + why:
                if w not in reasons:
                    reasons.append(w)
    if need > 0 and any(t.get("facts") for t in ts):
        army = melee * wm_sum / need + ranged * wr_sum / need
    else:
        army = total
    if army < total * 0.5 and ranged < melee and any(t.get("facts") for t in ts):
        reasons.append(f"the squads are mostly melee ({melee:.0f} melee, {ranged:.0f} ranged)")
    return {"army": army, "total": total, "need": need, "ratio": army / max(1.0, need), "reasons": reasons}


def matchup(t, squads: list, factor=None, inside: bool = False) -> tuple[float, list]:
    """(ratio, reasons): the squads' strength against the threat (a row or a
    list of rows), weighing melee and ranged power by what it brings. The
    squads go at fight_bar's bar (about even odds since 0.105.54) or better."""
    j = judge(t, squads, factor, inside)
    return j["ratio"], j["reasons"]


# --- (0.105.54) when to fight -------------------------------------------------------------
# The player (15 Nov): "fight back": the squads went out only on a clear win
# (fight_ratio 2x), else everyone hid. Now the sortie bar is about even odds
# (`fight_even_ratio`); a clear win only where the audit's reasons hold (a
# fire breather: crossbows only; a great danger whose abilities the AI can't
# read). An enemy all wounded or falling back lowers the bar; a group apart
# from the main body (stragglers, a rearguard, one wandering invader) is a
# strike of its own; a siege that lasts (`siege_wait_max_days`, 0.109.5: at good odds only), a shelter
# short of drink or food, thirst deaths or the unhappy share rising end the
# wait (an all-out attack); the losses guard (a third lost, half wounded)
# still calls the squads back. Every decision says why.

def _rows(threat) -> list:
    return [t for t in (threat if isinstance(threat, list) else [threat]) if isinstance(t, dict)]


def fire_breather(t: dict) -> bool:
    return t.get("fire_breather") is True or bool(set(_breath(t)) & {"fire", "dragonfire"})


def unknown_powers(t: dict) -> bool:
    """A great danger with abilities the AI can't read: none read at all (an
    older bridge), or ones the bridge couldn't name."""
    if not (t.get("great_danger") and t.get("abilities")):
        return False
    br = _breath(t)
    return not t.get("facts") or "other" in br or (not br and not t.get("undead_raiser"))


INSIDE_FLOOR = 0.8        # (0.105.138) inside, the bar never goes below this share of even odds


def fight_bar(threat, cfg: dict, inside: bool = False) -> dict:
    """The bar the squads' matchup ratio must reach to go at these threats
    (a row or a list): {bar, why, ranged_only}. About even odds
    (`fight_even_ratio`) for invaders and beasts; a clear win (`fight_ratio`)
    against a fire breather (and crossbows only) or a great danger whose
    abilities aren't known; a flier: crossbows only. For the other builders'
    rules to call too.

    (0.105.138, the player 29 Nov) `inside`: the beast is inside the fort,
    among the dwarves (the shelter is the fort, hiding is impossible): about
    even odds (`fight_even_ratio`), whatever it breathes or whatever the AI
    can't read of it. Which squads close in (a fire breather) is the
    caller's to say: ranged_only is False here."""
    rows = _rows(threat)
    even = float(cfg.get("fight_even_ratio", 1.0))
    clear = float(cfg.get("fight_ratio", 2.0))
    if inside:
        return {"bar": even, "ranged_only": False,
                "why": f"it is inside the fort, among the dwarves: about even odds ({even:g}x)"}
    if any(fire_breather(t) for t in rows):
        return {"bar": clear, "ranged_only": True,
                "why": f"it breathes fire: never melee, crossbows only and at a clear win ({clear:g}x)"}
    if any(unknown_powers(t) for t in rows):
        return {"bar": clear, "ranged_only": False,
                "why": f"its abilities can't be read: a clear win ({clear:g}x) wanted"}
    if any(t.get("flier") for t in rows) and all(t.get("flier") for t in rows):
        # (0.105.54 merge) a flier inside the fort is in reach of melee: fought
        # however the fort is armed (a fort with no crossbow squad left it free)
        if any(t.get("inside") is True for t in rows):
            return {"bar": even, "ranged_only": False, "why": f"about even odds ({even:g}x); it flies but is inside"}
        return {"bar": even, "ranged_only": True, "why": f"about even odds ({even:g}x); it flies: crossbows"}
    return {"bar": even, "ranged_only": False, "why": f"about even odds ({even:g}x)"}


def weakened(t: dict, cfg: dict, retreating=()) -> str:
    """Why this threat is weakened ("" if it isn't): wounded (blood lost,
    many wounds: the bridge's threat facts) or falling back (farther from the
    dwarves than last cycle: planner_holdfast's distance record)."""
    lost = _num(t.get("blood_lost"))
    if lost is not None and lost >= float(cfg.get("fight_wounded_blood", 0.25)):
        return f"wounded ({round(lost * 100)}% of its blood lost)"
    w = _num(t.get("wounds"))
    if w is not None and w >= int(cfg.get("fight_wounded_wounds", 6)):
        return f"wounded ({int(w)} wounds)"
    if t.get("id") in set(retreating or ()):
        return "falling back"
    return ""


def strike_bar(threat, cfg: dict, retreating=(), inside: bool = False) -> tuple[float, str]:
    """fight_bar, lowered by `fight_weak_factor` when every one of them is
    wounded or falling back (never for a fire breather): (bar, why).
    `inside` (0.105.138): fight_bar's inside bar (about even), lowered for a
    weakened beast too but never below INSIDE_FLOOR of even odds."""
    rows = _rows(threat)
    fb = fight_bar(rows, cfg, inside=inside)
    bar, why = fb["bar"], fb["why"]
    weak = [weakened(t, cfg, retreating) for t in rows]
    if rows and all(weak) and (inside or not any(fire_breather(t) for t in rows)):
        f = float(cfg.get("fight_weak_factor", 0.8))
        bar *= f
        why = f"{why}; {'they are' if len(rows) > 1 else 'it is'} {weak[0]}: the bar x{f:g}"
    if inside:
        bar = max(bar, inside_floor(cfg))
    return bar, why


def gate_ratio(cfg: dict) -> float:
    """(0.119) The owner, 28 Dec, of squads that hold the gate: "wait for 1.25". One number, `parley_go_ratio` (planner_parley)."""
    from planner_parley import _conf
    return float(_conf(cfg, "parley_go_ratio"))


def full_go(threat, cfg: dict) -> tuple[float, str]:
    """The bar to go out at these, nothing taken off it for wounds: the owner's, or a clear win where fight_bar wants one."""
    fb, own = fight_bar(threat, cfg), gate_ratio(cfg)
    if fb["bar"] >= own:
        return fb["bar"], fb["why"]
    return own, f"{own:g}x to go out from the gate" + ("; it flies: crossbows" if fb["ranged_only"] else "")


def go_bar(threat, cfg: dict, retreating=()) -> tuple[float, str]:
    """(0.119) The bar for squads at home to go out at enemies outside. strike_bar (even odds) is for a fight that goes on and
    for those inside the fort. All of them wounded or falling back: times `fight_weak_factor`, as there."""
    full, why = full_go(threat, cfg)
    even = fight_bar(threat, cfg)["bar"]
    f = strike_bar(threat, cfg, retreating)[0] / even if even else 1.0
    return round(full * f, 3), why + (f"; they are wounded or falling back: the bar x{f:g}" if f < 1 else "")


def inside_floor(cfg: dict) -> float:
    """(0.105.138) The lowest bar for a great beast inside the fort: a fight
    going on, a wounded beast lower it no further than this."""
    return INSIDE_FLOOR * float((cfg or {}).get("fight_even_ratio", 1.0))


def _pos(t: dict):
    p = _d(t.get("pos"))
    if all(isinstance(p.get(k), (int, float)) and not isinstance(p.get(k), bool) for k in ("x", "y", "z")):
        return p
    return None


def _gap(a: dict, b: dict) -> float:
    return max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) + 3 * abs(a["z"] - b["z"])


def clusters(rows: list, link: float) -> list:
    """The threats grouped by distance (single link: one within `link` tiles
    of another is in its group), largest first. Rows without a position
    join the largest group (where they are is unknown)."""
    rows = _rows(rows)
    placed = [t for t in rows if _pos(t)]
    groups: list = []
    for t in placed:
        p = _pos(t)
        near = [g for g in groups if any(_gap(p, _pos(o)) <= link for o in g)]
        merged = [t]
        for g in near:
            merged.extend(g)
            groups.remove(g)
        groups.append(merged)
    groups.sort(key=lambda g: (-len(g), min(str(x.get("id")) for x in g)))
    rest = [t for t in rows if not _pos(t)]
    if rest:
        if groups:
            groups[0].extend(rest)
        else:
            groups.append(rest)
    return groups


def groups_apart(rows: list, cfg: dict) -> list:
    """The groups apart from the main body (the largest group): stragglers,
    a rearguard, one wandering invader. [] when they are all together."""
    gs = clusters(rows, float(cfg.get("fight_split_tiles", 15)))
    return gs[1:] if len(gs) > 1 else []


def _siege(memory) -> dict:
    h = getattr(memory, "holdfast", None) if memory is not None else None
    return _d(_d(h).get("siege"))


def siege_army_off(memory) -> bool:
    """(0.118y) The army outside was judged too strong to go out at (planner_holdfast._army_go)."""
    return _d(_siege(memory).get("army")).get("on") is False


def siege_days(s: dict, memory) -> float:
    """How long the siege (invaders or a great danger in reach, without a
    break: planner_holdfast's record) has lasted, in game days; 0 if none."""
    from planner_core import TICKS_PER_DAY, abs_tick
    since = _siege(memory).get("since")
    if not isinstance(since, int):
        return 0.0
    return max(0, abs_tick(s) - since) / TICKS_PER_DAY


def all_out(s: dict, memory, cfg: dict, ratio=None, ids=()) -> str:
    """Why the wait is over ("" while it isn't): the siege has lasted
    `siege_wait_max_days` and (0.109.5, planner_siege_hold) the odds are good
    (`ratio`: every squad together against the enemies `ids`; not given: the
    days end nothing); the shelter is short of drink or food (its last
    fill, with the alarm up); citizens died of thirst during it; the unhappy
    share rose `siege_unhappy_rise` since it began, to `siege_unhappy_min` at
    least. Then every able squad goes, militia and crossbows too."""
    rec = _siege(memory)
    since = rec.get("since")
    if not isinstance(since, int):
        return ""
    days = siege_days(s, memory)
    # (0.109.4) the days an army waited to talk and was let be (planner_parley) are no days of a siege nobody ends:
    # one goblin near a dwarf for one cycle in the second week sent every squad out at 0.5x
    from planner_core import TICKS_PER_DAY, abs_tick
    let = rec.get("let_be")
    if isinstance(let, int) and since <= let < abs_tick(s):
        days = (abs_tick(s) - let) / TICKS_PER_DAY
    wait = float(cfg.get("siege_wait_max_days", 4))
    from planner_siege_hold import days_count, worn_on
    from planner_lastout import dry_long, only_dry
    if only_dry(s, memory, cfg, ids):       # (0.119) a great beast, a destroyer or a flier at the shut gate: nothing else counts
        return dry_long(s, memory, cfg)
    why = worn_on(s, rec, cfg, _worn(s, memory, cfg, rec))
    if why:
        return why
    if days >= wait and days_count(s, rec, cfg, ratio, ids):
        return f"the siege has lasted {days:.1f} days ({wait:g} at most before the squads go out)"
    return ""


def _worn(s: dict, memory, cfg: dict, rec: dict) -> str:
    """The fort can't hold on ("" if it can): short of drink or food, dead of thirst, the mood."""
    from planner_siege_hold import fort_short
    since, short = rec["since"], fort_short(s, memory, cfg)
    if short:
        return short
    dead = [d for d in _l(_d(s.get("thirst")).get("deaths"))
            if isinstance(d, dict) and isinstance(d.get("tick"), int) and d["tick"] >= since
            and d.get("reason") != "insane"]       # (0.105.110) an insane dwarf never drinks: no word on the shelter
    if dead:
        return f"{len(dead)} citizen(s) died of thirst during the siege"
    try:
        from planner_society import unhappy_share
        now = unhappy_share(s)
    except Exception:  # noqa: BLE001
        return ""
    start = rec.get("unhappy")
    if (isinstance(start, (int, float)) and now >= float(cfg.get("siege_unhappy_min", 0.3))
            and now - start >= float(cfg.get("siege_unhappy_rise", 0.15))):
        return f"the unhappy share rose from {round(start * 100)}% to {round(now * 100)}% during the siege"
    return ""


def losses_turned(squads: list, start: dict, cfg: dict) -> str:
    """A fight turned bad for these squads ("" if not): a third of the
    soldiers they went with lost, or half of those left wounded (the bridge's
    power.wounded). `start`: {squad id (str): members when the order began}."""
    went = now = wounded = alive = 0
    for q in squads:
        if not isinstance(q, dict):
            continue
        n0 = start.get(str(q.get("id")))
        n = int(q.get("members") or 0)
        # (0.113) those without a weapon stayed inside: a third, or half, of the ones who went
        home = min(n, int(_num(q.get("stayed_in")) or 0))
        if isinstance(n0, int) and not isinstance(n0, bool):
            went += max(n0, n) - home
            now += n - home
        # (the report counts the whole squad's wounded: less those who were so before and stayed)
        wounded += max(0, int(_num(_d(q.get("power")).get("wounded")) or 0) - min(home, int(_num(q.get("stayed_hurt")) or 0)))
        alive += n - home
    if went and (went - now) >= went * float(cfg.get("fight_lost_share", 0.33)) and went - now > 0:
        return f"{went - now} of the {went} soldiers who went are lost"
    if alive and wounded >= alive * float(cfg.get("fight_wounded_share", 0.5)):
        return f"{min(wounded, alive)} of the {alive} soldiers out are wounded"
    return ""

# (0.105.54, the player: "fight back") A great beast is killed, not only hidden
# from. Its tactic, from what it brings (ai-threat-facts) and the squads:
#   melee   only when nothing it breathes or spins makes closing in suicidal,
#           and the squads are about even with it (fight_bar_of);
#   ranged  marksdwarves from behind fortifications (the crossbows' power
#           alone about even with it);
#   cage    a cage trap line (the lure pocket's cage traps): it doesn't avoid traps;
#   lure    the pocket's drawbridges shut it in (it avoids traps), then the crossbows.
# The fight tactics wait until the squads are ready; meanwhile the beast is
# kept sealed or lured, and what is missing is said.
TACTIC_WORDS = {"melee": "the squads close in", "ranged": "crossbows from behind fortifications",
                "cage": "a cage trap line (the lure pocket)", "lure": "lured into the pocket and shut in, then shot"}


def melee_bar(t: dict) -> str:
    """Why closing in on this threat is suicidal ("" if it isn't): a breath of
    fire or dragonfire, poison gas, dust (a syndrome) or a deadly cloud, a
    web spray or spun webs. Never melee such a beast (the player)."""
    t = _d(t)
    br = set(_breath(t))
    if br & {"fire", "dragonfire"} or t.get("fire_breather") is True:
        return "it breathes fire"
    if "poison_gas" in br or "deadly" in br:
        return "its breath is a cloud that lays out soldiers"
    if "dust" in br:
        return "it breathes dust (a syndrome)"
    if "web" in br or t.get("webs"):
        return "its webs hold soldiers who close in"
    if t.get("flame_body") is True:
        # (FB round, 29 Nov) FIREIMMUNE_SUPER: a body of flame burns whoever
        # strikes it, and it bursts into fire when it dies
        return "its body is flame: whoever strikes it burns"
    return ""


def shoots(q: dict) -> bool:
    """A squad that shoots: the AI's crossbow uniform, or more ranged power than melee."""
    from planner_core import is_ranged
    m, r = squad_split(_d(q))
    return is_ranged(_d(q)) or r > m


def ranged_only(squads: list) -> list:
    """The squads with only their ranged power counted (they shoot from a post)."""
    out = []
    for q in squads or []:
        if isinstance(q, dict):
            r = squad_split(q)[1]
            if r > 0:
                p = dict(_d(q.get("power")), power=r, melee_power=0.0, ranged_power=r)
                out.append(dict(q, power=p))
    return out


def fight_bar_of(s: dict, memory, cfg: dict) -> float:
    """The bar a matchup must reach: the general engagement bar's `fight_bar`
    (planner_military, when there is one), else `fight_ratio`."""
    try:
        import planner_military as PM
        fb = getattr(PM, "fight_bar", None)
        if callable(fb):
            for args in ((s, memory, cfg), (s, cfg), (cfg,)):
                try:
                    v = fb(*args)
                except TypeError:
                    continue
                if isinstance(v, tuple):
                    v = v[0]
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                    return float(v)
                break
    except Exception:  # noqa: BLE001  (the bar as before)
        pass
    return float((cfg or {}).get("fight_ratio", 2.0))


def beast_plan(t: dict, squads: list, bar: float, factor=None, trap_avoid=None) -> dict:
    """How to kill one great beast: {tactic, ready, goal, why, no_melee,
    melee: (army, need), ranged: (army, need), missing: [words]}.
    `tactic` is what is done now (a ready fight, else the trap or lure that
    holds it); `goal` the fight built toward (melee or ranged). `trap_avoid`:
    traps don't take it (True), do (False), unknown (None: as its facts say)."""
    t = _d(t)
    able = [q for q in squads or [] if isinstance(q, dict)]
    nm = melee_bar(t)
    full = judge(t, able, factor)
    rng_sq = ranged_only([q for q in able if shoots(q)])
    rng = judge(t, rng_sq, factor)
    need = float(full["need"] or 0.0)
    avoid = t.get("trap_avoid") if trap_avoid is None else trap_avoid
    out = {"no_melee": nm, "melee": (round(full["army"], 1), round(need, 1)),
           "ranged": (round(rng["army"], 1), round(need, 1)), "missing": [], "bar": bar}
    shooters = sum(int(_d(q.get("power")).get("ranged") or 0) for q in rng_sq)
    from planner_beast_posture import BEAST_MELEE_CLEAR, line_beast
    mbar = max(bar, BEAST_MELEE_CLEAR) if line_beast(t) else bar   # (FB round) no melee into its line at even odds
    out["mbar"] = mbar          # (item1) the melee bar, for the hunt's held verdict (planner_beast_commit)
    if not nm and full["ratio"] >= mbar:
        out.update(tactic="melee", goal="melee", ready=True,
                   why=f"the squads {full['army']:.0f} against its {need:.0f}: about even or better")
        return out
    if rng["ratio"] >= bar and shooters > 0:
        out.update(tactic="ranged", goal="ranged", ready=True,
                   why=f"the crossbows {rng['army']:.0f} against its {need:.0f}"
                       + (f" ({nm}: no melee)" if nm else ""))
        return out
    goal = "ranged" if nm else "melee"
    if not rng_sq:
        out["missing"].append("a crossbow squad")
    elif not shooters:
        out["missing"].append("bolts in the crossbow squad's quivers")
    else:
        out["missing"].append(f"more crossbows (ranged {rng['army']:.0f} of {bar * need:.0f} needed)")
    if not nm:
        out["missing"].append(f"stronger squads (all {full['army']:.0f} of {bar * need:.0f} needed)")
    tactic = "lure" if avoid else "cage"
    out.update(tactic=tactic, goal=goal, ready=False,
               why=(f"{nm}: no melee; " if nm else "") + f"the squads {full['army']:.0f}, the crossbows "
                   f"{rng['army']:.0f} against its {need:.0f}: not yet even")
    return out


class _Peek:
    """(r9, audit A6 #13) The memory as fight_or_hide reads it, with its own
    copies of what that writes (called_off, fight, fight_factor; 0.109.5 the
    siege's marks in holdfast, asked here with only some of the squads): the
    writes stay here. Everything else is read from the real memory."""

    def __init__(self, memory):
        import copy
        self._m = memory
        for k in ("called_off", "fight", "fight_factor", "holdfast"):
            object.__setattr__(self, k, copy.deepcopy(getattr(memory, k, None)))

    def __getattr__(self, k):
        return getattr(object.__getattribute__(self, "_m"), k)


def fight_judged(s: dict, memory, cfg: dict, great: list, able: list, info: dict | None = None,
                 inside: bool = False) -> tuple[bool, str]:
    """(r9, audit A6 #13) planner_military.fight_or_hide's verdict with no
    memory written: for the callers that only ask (the cavern beasts in
    planner_holdfast, the lure, planner_army.hiding). fight_or_hide books a
    fight called off, its lesson (fight_factor) and a fight begun again for
    whatever list it is given; asked first in a cycle about the cavern
    beasts, it flagged them called off and wrote the titan's lesson from
    their power. Only the military rules' own call (the great dangers in
    reach) books now."""
    if inside:
        return fight_or_hide(s, memory, cfg, great, able, info=info, inside=True)   # writes nothing
    from planner_military import fight_or_hide as _foh
    return _foh(s, _Peek(memory) if memory is not None else None, cfg, great, able, info=info)


def fight_or_hide(s: dict, memory, cfg: dict, great: list, able: list, info: dict | None = None,
                  inside: bool = False) -> tuple[bool, str]:
    """(0.105.138) planner_military.fight_or_hide with an `inside` keyword
    (the same call otherwise: inside=False is that function, unchanged).

    inside=True (the caller judged these great beasts inside the fort, among
    the dwarves: the player, 29 Nov, "fought"): the squads go at about even
    odds (fight_bar inside), their breath counted once (squad_weights
    inside); a fight going on (memory.fight, `fight_freeze_days`) or a
    wounded beast lowers the bar to inside_floor (~0.8) and no further; a
    fight called off for its losses goes again at the full even bar. No hold
    (planner_great_hold), no lesson booked: this writes nothing to memory.
    `info`, when given: {army, need, ratio, bar, held: False, inside: ids}."""
    if not inside:
        from planner_military import fight_or_hide as _foh
        return _foh(s, memory, cfg, great, able, info=info)
    from planner_core import TICKS_PER_DAY, abs_tick
    from planner_military import called_off_ids
    from planner_beast_factor import learned_factor
    from planner_holdfast import retreating_ids
    great = _rows(great)
    able = [q for q in able or [] if isinstance(q, dict)]
    if not sum(float(_num(_d(q.get("power")).get("power")) or 0) for q in able):
        return False, "the squads' strength isn't known (older bridge)" if able else "no squad to send"
    ff = _d(getattr(memory, "fight_factor", None)) if memory is not None else {}
    j = judge(great, able, lambda t: learned_factor(ff, t), inside=True)
    army, need, ratio = j["army"], j["need"], j["ratio"]
    full_bar, bar_why = strike_bar(great, cfg, retreating_ids(memory, cfg) if memory is not None else (),
                                   inside=True)
    even = float(cfg.get("fight_even_ratio", 1.0))
    f = getattr(memory, "fight", None) if memory is not None else None
    on = False
    if isinstance(f, dict) and f:
        try:
            on = 0 <= abs_tick(s) - int(f.get("tick") or 0) < float(cfg.get("fight_freeze_days", 7)) * TICKS_PER_DAY
        except (TypeError, ValueError):
            on = False
    off = called_off_ids(s, memory) & {t.get("id") for t in great} if memory is not None else set()
    if off:
        bar = max(full_bar, even)
        bar_why = f"{bar_why}; a fight with it was called off before: the full even bar"
    else:
        bar = max(full_bar * (0.75 if on else 1.0), inside_floor(cfg))
    if info is not None:
        info.update(army=army, need=need, ratio=ratio, bar=bar, held=False,
                    inside=sorted(t.get("id") for t in great if isinstance(t.get("id"), int)))
    words = (f"squads {army:.0f} against {need:.0f} ({ratio:.1f}x, {bar:.2g}x needed; {bar_why})"
             + ("; " + "; ".join(j["reasons"]) if j["reasons"] else ""))
    return ratio >= bar, words
