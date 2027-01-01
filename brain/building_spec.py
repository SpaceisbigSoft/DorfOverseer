"""The building spec: what each slider asks of a fort's plan, and how several of them make one plan (the owner, 1 Jan 2027).

Night 8's forts grew like an ant colony: each room was placed where one fitted when it was needed; one level of the War-hold
held shops, tombs, homes, an archery range and a temple. `lua/ai-grandplan.lua` composes a fort whole; this says which fort.

SPEC   {slider: {"+": [(choice, values, words)..], "-": [..]}}: first what shows most. Choices: planner_grandplan.GENES.
merge  the sliders take turns, the stronger oftener (as seats are shared out): each claims the first choice on its list that is
       still free, so a mixed fort shows a feature of each and no average of both. Where a second slider wants the same choice
       and can agree with the first, the values both like are kept. What nobody claims follows BASE: a clear, even plan.
picks  the token AI's (or the owner's) own choices: {choice: value}. They stand over every slider.

Pure: no game, no tokens.
"""
from __future__ import annotations

__all__ = ["SPEC", "BASE", "LEAST", "claims", "lean", "clean_picks", "words"]

LEAST = 20            # a slider nearer the middle than this asks for nothing
FULL = 100            # from here on it asks as firmly as it can
# what nobody claims: even and straight; winding ways only for who wants them
BASE = {"symmetry": {"mirror": 2, "both": 2, "turned": 0.5, "free": 0.2},
        "ways": {"zigzag": 0.1, "spiral": 0.1, "bow": 0.2, "branch": 0.5}}
# hearts and ways that leave no room for the homes (the composer never found a place: 3 seeds each, 1 Jan)
AVOID = {"well": ("bow",), "grove": ("spiral", "zigzag", "bow"), "nave": ("spiral", "bow"), "street": ("fan",), "terraces": ("zigzag", "bow")}
EASE = 0.35           # the rock refused a plan: each time the spec asks that much less firmly

SPEC = {
    "militarism": {
        "+": [("ways", ("cross",), "four straight arms, seen from end to end"), ("symmetry", ("both",), "every side alike"),
              ("hall_shape", ("square", "cross"), "square halls"), ("width", ("3",), "ways a squad walks abreast")],
        "-": [("hall_shape", ("round", "octagon"), "round halls")]},
    "fortification": {
        "+": [("ways", ("spine", "comb"), "one spine, easy to shut"), ("heart", ("cloister",), "a walk round a solid core"),
              ("relation", ("stack",), "level over level"), ("width", ("2",), "narrow ways")],
        "-": [("ways", ("fan", "branch"), "open, spreading ways")]},
    "caution": {
        "+": [("order", ("commons_low",), "the common halls deepest"), ("stairs", ("two",), "a second stair to get away by")],
        "-": [("order", ("commons_high",), "the common halls on top")]},
    "justice": {
        "+": [("symmetry", ("both",), "every side alike"), ("hall_shape", ("square", "octagon"), "strict halls")],
        "-": [("symmetry", ("turned", "free"), "no strict order")]},
    "deference": {
        "+": [("symmetry", ("both", "mirror"), "halls that mirror each other"), ("relation", ("taper",), "levels narrowing downwards")],
        "-": [("relation", ("stack",), "all levels alike"), ("room", ("square",), "the same room for all")]},
    "outsiders": {
        "+": [("order", ("commons_high",), "halls for guests near the way in"), ("heart", ("street", "grove"), "an open street at the heart")],
        "-": [("ways", ("zigzag", "spiral"), "ways that turn, no long view in"), ("order", ("commons_low",), "the common halls hidden deepest"),
              ("symmetry", ("free", "turned"), "a plan no stranger can guess")]},
    "piety": {
        "+": [("heart", ("nave", "cloister"), "a nave or a cloister at the heart"), ("ways", ("loop",), "a walk all round it"),
              ("hall_shape", ("slot", "cross"), "long halls like chapels"), ("symmetry", ("mirror", "both"), "halls that mirror each other")],
        "-": [("heart", ("street",), "a plain street at the heart")]},
    "grandeur": {
        "+": [("heart", ("terraces", "well"), "a great hall open through the levels"), ("width", ("3",), "wide avenues"),
              ("relation", ("taper",), "levels narrowing downwards")],
        "-": [("heart", ("street",), "a plain street at the heart"), ("width", ("2",), "narrow ways")]},
    "verticality": {
        "+": [("heart", ("well", "terraces"), "a shaft open through the levels"), ("stairs", ("two",), "two stairs"),
              ("relation", ("turn",), "each level turned on the one above")],
        "-": [("heart", ("street", "cloister"), "a heart on one level"), ("relation", ("swell",), "levels widening downwards")]},
    "mining": {
        "+": [("ways", ("branch", "spine"), "a main drift with side ways"), ("works", ("facing",), "shops face their stores"),
              ("heart", ("well",), "a shaft at the heart"), ("hall_shape", ("slot",), "halls long as galleries")],
        "-": [("heart", ("grove", "cloister"), "a quiet heart")]},
    "engineering": {
        "+": [("hall_shape", ("hex", "octagon"), "halls of six and eight sides"), ("relation", ("turn", "mirror"), "levels turned on each other"),
              ("works", ("facing",), "shops face their stores")],
        "-": [("hall_shape", ("square",), "plain halls")]},
    "craftsmanship": {
        "+": [("works", ("woven",), "shops and stores side by side"), ("hall_shape", ("octagon", "hex"), "cut corners")],
        "-": [("hall_shape", ("square",), "plain halls")]},
    "industriousness": {
        "+": [("works", ("facing", "woven"), "short ways from store to shop"), ("ways", ("comb",), "rows of side ways")],
        "-": [("works", ("apart",), "the stores away from the shops")]},
    "trade": {
        "+": [("heart", ("street",), "a market street at the heart"), ("ways", ("cross", "fan"), "streets to every side"),
              ("width", ("3",), "wide streets"), ("order", ("commons_high",), "halls for guests near the way in")],
        "-": [("ways", ("loop", "spine"), "ways that stay at home")]},
    "greed": {"+": [("order", ("commons_low",), "the riches deepest")], "-": [("order", ("commons_high",), "nothing hidden")]},
    "stockpile": {"+": [("works", ("woven", "apart"), "room for stores beside each shop")], "-": [("works", ("facing",), "few stores")]},
    "growth": {
        "+": [("ways", ("comb", "fan"), "side ways that take ever more rooms"), ("stairs", ("two",), "two stairs")],
        "-": [("ways", ("loop",), "a closed ring, made to stay small")]},
    "welfare": {
        "+": [("room", ("wide",), "wide rooms"), ("heart", ("grove", "cloister"), "a pillared court to sit in"), ("works", ("apart",), "the noise kept away")],
        "-": [("room", ("square",), "the smallest rooms")]},
    "size": {"+": [("room", ("wide", "deep"), "long rooms")], "-": [("room", ("square",), "small square rooms")]},
    "spacing": {
        "+": [("width", ("3",), "wide ways"), ("room", ("wide",), "wide rooms")],
        "-": [("width", ("2",), "narrow ways"), ("room", ("deep",), "deep rooms close together")]},
    "surface": {
        "+": [("order", ("commons_high",), "the common halls near the sun"), ("relation", ("taper",), "levels narrowing downwards")],
        "-": [("order", ("commons_low",), "the common halls deepest"), ("relation", ("swell",), "levels widening downwards")]},
    "agriculture": {
        "+": [("heart", ("grove",), "a pillared court at the heart"), ("ways", ("fan",), "ways spreading like a field"), ("hall_shape", ("round",), "round halls")],
        "-": [("heart", ("street",), "a plain street at the heart")]},
    "husbandry": {"+": [("hall_shape", ("round", "slot"), "round halls"), ("order", ("commons_high",), "the common halls near the pastures")], "-": []},
    "wonder": {
        "+": [("hall_shape", ("diamond", "hex", "round"), "halls of strange shape"), ("ways", ("fan", "spiral", "bow"), "ways that sweep"),
              ("relation", ("mirror", "turn"), "levels turned on each other")],
        "-": [("hall_shape", ("square",), "plain halls"), ("ways", ("spine", "cross"), "straight ways")]},
}


def _wants(traits) -> list:
    """[(slider, 0-1, its list)], the strongest first."""
    out = []
    for name, sides in SPEC.items():
        v = (traits or {}).get(name) if isinstance(traits, dict) else None
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) < LEAST:
            continue
        rows = sides["+" if v > 0 else "-"]
        if rows:
            out.append((name, abs(v) / FULL, rows))
    return sorted(out, key=lambda t: (-t[1], t[0]))


def claims(traits) -> dict:
    """{choice: {by, values, force 0-1, words, with: [sliders that agree]}}: who decides what."""
    wants, out, won = _wants(traits), {}, {}
    while True:
        turn = None
        for name, s, rows in wants:
            row = next((r for r in rows if r[0] not in out), None)
            if row is not None and (turn is None or s / (won.get(name, 0) + 1) > turn[0]):
                turn = (s / (won.get(name, 0) + 1), name, s, row)
        if turn is None:
            break
        _, name, s, (gene, values, say) = turn
        won[name] = won.get(name, 0) + 1
        out[gene] = {"by": name, "values": tuple(values), "force": round(min(1.0, s), 2), "words": say, "with": [], "all": tuple(values)}
    for gene, c in out.items():
        for name, s, rows in wants:
            row = next((r for r in rows if r[0] == gene), None)
            if name != c["by"] and row is not None:
                both = tuple(v for v in c["values"] if v in row[1])
                if both:
                    c["values"], c["force"] = both, round(min(1.0, c["force"] + s / 2), 2)
                    c["with"].append(name)
    _fit(out)
    for c in out.values():
        del c["all"]
    return out


def _fit(out: dict) -> None:
    """A heart and ways that can't stand together: the weaker of the two gives way, to another of its own choices if it has one."""
    h, w = out.get("heart"), out.get("ways")
    if not h or not w:
        return
    weak = "heart" if w["force"] >= h["force"] else "ways"
    tries = [(h["values"], w["values"])]
    tries += [(h["all"], w["values"]), (h["values"], w["all"])][::1 if weak == "heart" else -1] + [(h["all"], w["all"])]
    for hearts, ways in tries:
        pairs = [(a, b) for a in hearts for b in ways if b not in AVOID.get(a, ())]
        if pairs:
            h["values"] = tuple(a for a in hearts if any(p[0] == a for p in pairs))
            w["values"] = tuple(b for b in ways if all((a, b) in pairs for a in h["values"]) or len(h["values"]) == 1 and (h["values"][0], b) in pairs)
            if not w["values"]:                     # (no way suits every heart left: the first heart's own)
                h["values"] = h["values"][:1]
                w["values"] = tuple(b for a, b in pairs if a == h["values"][0])
            return
    del out[weak]


def clean_picks(picks, genes) -> dict:
    """The AI's choices that are on the menu."""
    return {g: str(v) for g, v in (picks.items() if isinstance(picks, dict) else ()) if g in genes and str(v) in genes[g]}


def lean(traits, genes, picks=None, ease: int = 0) -> dict:
    """{choice: {value: weight}} for ai-grandplan's draw (0 to 9; 1: as likely as any). ease: how often the rock refused it."""
    out = {g: {v: float(w) for v, w in row.items()} for g, row in BASE.items()}
    for gene, c in claims(traits).items():
        f = c["force"] * max(0.0, 1 - EASE * ease)
        out[gene] = {v: round(1 + 8 * f, 2) if v in c["values"] else round(1 - 0.95 * f, 2) for v in genes[gene]}
    if "hall_shape" in out and "heart_shape" in genes:           # one shape for the heart and its halls
        out["heart_shape"] = {v: out["hall_shape"].get(v, 1.0) for v in genes["heart_shape"]}
    hole = sum(out.get("heart", {}).get(v, 1.0) for v in ("well", "terraces"))
    if "relation" in out and hole > 8:                           # a shaft takes room on every level: none may be smaller as well
        out["relation"].update({v: min(0.2, out["relation"].get(v, 1.0)) for v in ("taper", "swell")})
    for gene, v in clean_picks(picks, genes).items():
        out[gene] = {w: 9.0 if w == v else 0.0 for w in genes[gene]}
    return out


def words(traits, picks=None) -> list:
    """The spec in plain lines: what, and who asked for it."""
    rows = []
    for g, c in claims(traits).items():
        if not (isinstance(picks, dict) and g in picks):
            rows.append(f"{c['words']} ({' and '.join([c['by']] + c['with'])})")
    return rows + [f"{g}: {v} (the AI's choice)" for g, v in (picks or {}).items()]
