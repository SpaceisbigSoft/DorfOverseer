"""(dev109) The ruler's charter: what it offers, what it changes and what it never touches
(brain/ruler_charter.py, its hooks in design, masterplan, leanings, planner_growth and the taboos).
States: the real reports of the 5 Dec run (tests/fixtures/f106/states).

    python tests/test_109_ruler_charter.py
"""

from __future__ import annotations

import copy
import gzip
import itertools
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "brain" / "tools")]
from harness import finish, make_test, need_lua  # noqa: E402

import culture  # noqa: E402
import customs  # noqa: E402
import design  # noqa: E402
import masterplan  # noqa: E402
import planner  # noqa: E402
import planner_growth  # noqa: E402
import ruler_charter as C  # noqa: E402
import ruler_lease  # noqa: E402
import ruler_turn as T  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

test = make_test(before=lambda: customs.set_taboo(None))
ON = dict(PLANNER_CONFIG, ruler_mode="scripted")
STATES = ROOT / "tests" / "fixtures" / "f106" / "states"


def state(name="e-y250-spring", **settings):
    s = json.loads(gzip.decompress((STATES / f"{name}.json.gz").read_bytes()))
    traits = settings.pop("traits", None)
    s["settings"].update(settings)
    if traits is not None:
        s["settings"]["traits"] = traits
    return s


def ruled(charter):
    m = Memory()
    m.ext = {"ruler": {"charter": copy.deepcopy(charter), "stance": None}}
    m.culture = dict(culture.new_history(), seed="fort")
    return m


def planned(s, m, cfg=ON):
    return planner.plan(copy.deepcopy(s), m, cfg)


def charter(**kw):
    c = copy.deepcopy(C.EXAMPLES["The Warden"])
    c["grammar"].update({k: kw.pop(k) for k in list(kw) if k in c["grammar"]})
    return dict(c, **kw)


@test("the founding's facts from a real founding report; a scripted charter passes the check an AI's must")
def _():
    s = state()
    f = C.facts(s)
    assert f["site"]["first_cavern_levels_down"] == 23 and "iron" in f["site"]["ore_seen"], f["site"]
    assert any(n["race"] == "goblin" and n["relation"] == "TotalWar" for n in f["neighbours"])
    assert f["founders"]["adults"] == 7 and "Miner" in f["founders"]["professions"]
    assert f["grammar"]["stone"] == list(C.STONES), "no stone known yet: every tone may be asked for"
    message = T.founding_message(f, C.seeds(f, "a"), [])
    assert len(message) <= 5500 and T._CUT not in message
    for i in range(40):
        c = C.scripted_charter(s, i)
        assert c == C.scripted_charter(s, i)
        assert T.check_founding(json.dumps(c), f, {}) == (c, [])
        assert ruler_lease.book({"ruler": {"charter": c}})["charter"] == c      # the save keeps all of it
    assert C.facts(None)["row_kinds"] and C.seeds(None, 1) and C.scripted_charter({}, 1)      # junk


@test("stone: only the tones on hand once two are known; motif: one name for each form the layouts draw")
def _():
    s = state()
    s["stone_types"] = [{"token": "A", "count": 5, "rgb": [0.96, 0.96, 0.96]}, {"token": "B", "count": 3, "rgb": [0, 0.2, 0.4]},
                        {"token": "C", "count": 0, "rgb": [1, 0, 0]}, "x", {"token": "D", "count": 2, "rgb": None}]
    assert C.grammar(s)["stone"] == ["dark", "light", "cool"]
    assert {design.MOTIF_FORM[m] for m in C.MOTIFS} == set(design.FORMS) and len(C.MOTIFS) == len(design.FORMS)


@test("the layouts draw every shape and every motif offered apart (temple, dining hall), in the real Lua")
def _():
    need_lua()
    import draw_level

    def drawn(kind, style):
        d = draw_level.layout_data(kind, {"style": style, "size": "grand"} if kind == "temple" else {"style": style})
        return tuple(d["cells"]), tuple(sorted((m["x"], m["y"], m["label"]) for m in d["marks"]))
    for kind in ("temple", "dining"):
        assert len({drawn(kind, dict(hall=s, statues=1)) for s in C.SHAPES}) >= len(C.SHAPES) - 2
    dining = {drawn("dining", dict(hall=C.language({"shape": s})["hall"], aspect=C.SHAPE_ASPECT[s], statues=1))
              for s in C.SHAPES}
    assert len(dining) == len(C.SHAPES)
    for s in C.SHAPES:
        assert len({drawn("temple", dict(hall=s, motif=design.MOTIF_FORM[m], statues=1)) for m in C.MOTIFS}) >= 5, s


@test("six example charters for one site: at least 3 fields apart, all offered there; sister forts drawn apart")
def _():
    s = state()
    f = C.facts(s)
    assert len(C.EXAMPLES) == 6
    for c in C.EXAMPLES.values():
        assert T.check_founding(json.dumps(c), f, {}) == (c, [])
    for a, b in itertools.combinations(C.EXAMPLES.values(), 2):
        assert C.distance(a, b) >= 3 and C.distance(a, a) == 0 and C.distance(a, b) == C.distance(b, a)
    six = []
    for i in range(6):
        six.append(C.scripted_charter(s, "the same save", six))
    assert min(C.distance(a, b) for a, b in itertools.combinations(six, 2)) >= 3
    assert C.distance(None, "x") == 0 and C.distance({"plan": 3, "grammar": []}, {}) == 0


@test("a charter changes the look of new levels through the design language, and taking it back leaves nothing")
def _():
    s, c = state("c-y253-summer"), charter(shape="round", stone="light", motif="spiral", spacing="wide")
    m = ruled(c)
    bare = ruled(None)
    planned(s, m), planned(s, bare)
    traits = s["settings"]["traits"]
    p, q = culture.profile_from(traits, m.culture), culture.profile_from(traits, bare.culture)
    assert (p["hall"], p["palette"], p["design"]["motif"], p["design"]["arms"], p["design"]["scale"]) == \
        ("round", "light", "spiral", "ring", 120), p
    assert q["hall"] == "cruciform" and p["design"]["signature"] is None and q["design"]["signature"], (p, q)
    assert (p["spacing"], q["spacing"]) == (0, -60)
    assert p["design"]["name"] == q["design"]["name"], "the rules' own words stay"
    planned(s, m, dict(ON, ruler_mode="off"))
    assert culture.profile_from(traits, m.culture) == q and "charter" not in m.culture
    planned(s, m), planned(s, m, dict(ON, charter_on=False))
    assert "charter" not in m.culture and customs.TABOO is None


@test("only new levels take the charter: a level already started keeps its style, and none is asked for again")
def _():
    s = state("c-y253-summer")
    m, bare = ruled(charter(shape="round")), ruled(None)
    a, _n = planned(s, m)
    b, _n = planned(s, bare)

    def steps(ps):
        return sorted(json.dumps([p.rule, p.action.get("type"), p.action.get("project_id")]) for p in ps
                      if "project_id" in p.action)
    assert steps(a) == steps(b) and steps(a)
    new = [p.action["style"] for p in a if p.action.get("type") == "start_project" and p.action.get("style")]
    assert new and all(st["hall"] == "round" for st in new), new


@test("the owner's Design switch at Scripts holds the look back, and says so; the rest of the charter goes on")
def _():
    s, m = state("c-y253-summer", design="scripts"), ruled(C.EXAMPLES["The Abbot"])
    out = C.apply(m.ext["ruler"]["charter"], m, s, ON)
    assert any(h["field"] == "grammar" for h in out["held"]) and not any(x.startswith("grammar") for x in out["applied"])
    bare = ruled(None)
    planned(s, m), planned(s, bare)
    traits = s["settings"]["traits"]
    p, q = culture.profile_from(traits, m.culture), culture.profile_from(traits, bare.culture)
    for k in ("hall", "palette", "smooth", "statues", "spacing"):
        assert p[k] == q[k], k
    planned(s, m)
    assert customs.TABOO == customs.TABOO_WOOD and m.culture["charter"]["order"][0] == "temple"


@test("the owner's sliders: Spacing is moved at most back to 0, a danger's lean never goes against a slider, "
      "Caution and Fortification are never lowered, Militarism never touched")
def _():
    h = {"design": {"mode": "guided"}, "charter": {"spacing": 60}}
    assert [design.spacing(v, h) for v in (-100, -60, -30, 0, 30, 80, 150)] == [-40, 0, 0, 60, 90, 100, 150]
    h["charter"]["spacing"] = -60
    assert [design.spacing(v, h) for v in (-150, -60, 0, 30, 80)] == [-150, -100, -60, 0, 20]
    assert design.spacing(30, {"design": {"mode": "scripts"}, "charter": {"spacing": 60}}) == 30
    for lean in C.LEANS.values():
        assert all(abs(v) <= 15 for v in lean.values()) and "militarism" not in lean
        assert lean.get("caution", 0) >= 0 and lean.get("fortification", 0) >= 0
    s = state(traits={"outsiders": 60, "caution": -40})
    m = ruled(charter(danger="hides"))
    out = C.apply(m.ext["ruler"]["charter"], m, s, ON)
    assert "lean" not in m.culture["charter"] and any(x["field"] == "danger" for x in out["held"])


@test("an attitude to danger settles the style of a neutral fort's gates (a lean in the weights engine)")
def _():
    gates = {}
    for d in C.DANGERS:
        m = ruled(charter(danger=d))
        C.apply(m.ext["ruler"]["charter"], m, state(traits={}), ON)
        m.culture["seed"] = None
        p = culture.profile_from({}, m.culture)
        gates[d] = (p["gate"], p["traps"])
    assert gates["hides"][0] == "narrow" and gates["holds"][0] == "fortified" and gates["baits"][1] == "cage", gates


@test("the order of halls is a bonus on the build ladder, by place; the ruler's agenda gets the same list")
def _():
    s, m = state("c-y253-summer"), ruled(charter(plan=["library", "craft", "temple"]))
    C.sync(m, s, ON)
    bare = ruled(None)
    for kind, more in (("library", 3.0), ("temple", 2.5), ("jail", 0.0)):
        a = {"type": "start_project", "kind": kind}
        t = s["settings"]["traits"]
        assert round(planner_growth.ladder_score(a, s, t, ON, m) - planner_growth.ladder_score(a, s, t, ON, bare), 2) == more
    assert C.order(m.ext["ruler"]["charter"]) == ["library", "craft", "temple"]


@test("a level the owner switched off is said, not built")
def _():
    s = state("c-y253-summer", levels={"library": False})
    m = ruled(charter(plan=["library", "temple"]))
    held = C.apply(m.ext["ruler"]["charter"], m, s, ON)["held"]
    assert any(h["field"] == "plan.library" and "Rules tab" in h["why"] for h in held), held
    ps, _n = planned(s, m)
    assert not any(p.action.get("kind") == "library" for p in ps)


@test("the starting stance is set once, for a season; a stance the ruler chose later is left alone")
def _():
    s, m = state(), ruled(charter(stance="craft"))
    c = m.ext["ruler"]["charter"]
    C.apply(c, m, s, ON)
    st = m.ext["ruler"]["stance"]
    assert st["name"] == "craft" and st["until"] - C._now(s) == C.SEASON
    m.ext["ruler"]["stance"] = None                       # its season over
    C.apply(c, m, s, ON)
    assert m.ext["ruler"]["stance"] is None


# --- the taboos -------------------------------------------------------------------------------------

def filtered(m, s, proposals, traits=None):
    C.sync(m, s, ON)
    notes = []
    ctx = SimpleNamespace(memory=m, cfg=ON, traits=traits or s["settings"]["traits"], now=C._now(s))
    C.taboo_filter(planner.normalize(s), ctx, proposals, notes)
    return proposals, notes


def order(recipe, n=5, rule="furniture"):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": n}, "why", 3, True)


@test("apart: a founding too like a sister's moves on in its look only, until three fields part them")
def _():
    may = C.grammar(state())
    others = [C.EXAMPLES[k] for k in ("The Warden", "The Abbot", "The Host")]
    for i, o in enumerate(others):
        c = copy.deepcopy(o)
        got, moved = C.apart(c, others, may)
        assert c == o and moved and min(C.distance(got, x) for x in others) >= 3, (got, moved)
        assert {k: got[k] for k in got if k != "grammar"} == {k: o[k] for k in o if k != "grammar"}
        assert all(v in may[k] for k, v in got["grammar"].items())
    free = C.EXAMPLES["The Maker"]
    assert C.apart(free, others, may) == (free, []) and C.apart(free, [], None) == (free, [])
    assert C.apart({"plan": []}, [3, {}], None)[1] == []


@test("one vocabulary: every plan of kinds the menu can offer")
def _():
    import ruler_turn
    assert C.ROW_KINDS is ruler_turn.ROW_KINDS
    for c in [*C.ARCHETYPES, *C.EXAMPLES.values()]:
        assert C.order(c) == c["plan"], c["plan"]
    assert C.order({"plan": ["temple", "lighthouse", "temple", "jail", 3]}) == ["temple", "jail"]


@test("every taboo named to the AI is one the plan keeps, with words and a unit for its cost")
def _():
    assert set(T.TABOOS) == set(C.TABOO_WORDS) == set(C.COST_UNIT)
    for t in T.TABOOS:
        customs.set_taboo(t)
        assert customs.TABOO == t
    customs.set_taboo("no trade in weapons")
    assert customs.TABOO is None


@test("a taboo that would cost this fort nothing isn't offered, and the check refuses it")
def _():
    s = state()
    assert C.NO_SURFACE not in C.taboos(s), "a War-hold builds nothing above ground anyway"
    assert C.NO_SURFACE in C.taboos(state(traits={"agriculture": 120, "surface": 80, "grandeur": 40}))
    assert C.NO_ARMS not in C.taboos(state(traits={"trade": -100}))
    got, problems = T.check_founding(json.dumps(charter(taboo=C.NO_SURFACE)), C.facts(s), {})
    assert got is None and any("taboo" in p for p in problems)


@test("no wood furniture: stone where there is some, else it waits and is counted once a month; beds, doors, tables, chairs, "
      "coffins, a mood's makings and a young fort go free; a stuck order never falls back to wood")
def _():
    s = state("c-y253-summer")
    m = ruled(charter(taboo=C.NO_WOOD))
    s["stone_use"] = {"usable": 0}
    s["orders"] = []
    keep = [order("wooden_bed"), order("wooden_door"), order("wooden_coffin"), order("wooden_table"),
            order("wooden_chair"), order("wooden_cabinet", rule="mood")]
    ps, _n = filtered(m, s, [order("wooden_cabinet"), *keep])
    assert len(ps) == 7 and C.cost(m)["n"] == 0, "no stone to be had: no hall waits for it"
    s["stone_use"] = {"usable": 200}
    s["buildings"]["workshops"]["Masons"] = 1
    s["orders"] = [{"recipe": "stone_cabinet", "amount_left": 12, "amount_total": 12, "by_ai": True}]
    ps, notes = filtered(m, s, [order("wooden_cabinet"), *keep])
    assert ps == keep and C.cost(m)["n"] == 5 and "5 cabinet(s) not made of wood" in notes[0], notes
    filtered(m, s, [order("wooden_cabinet")])
    assert C.cost(m)["n"] == 5, "the same wait isn't counted each cycle"
    s["orders"] = []
    ps, _n = filtered(m, s, [order("wooden_bookcase")])
    assert ps[0].action["recipe"] == "stone_bookcase" and C.cost(m)["n"] == 5
    for left, there in ((6, 1), (12, 0)):            # some on order in stone already: more of it; plenty: it waits
        s["orders"] = [{"recipe": "stone_cabinet", "amount_left": left, "amount_total": left, "by_ai": True}]
        ps, _n = filtered(m, s, [order("wooden_cabinet")])
        assert [p.action["recipe"] for p in ps] == ["stone_cabinet"] * there, (left, ps)
    s["orders"], s["stone_use"] = [], {"usable": 0}
    from planner_building_stores import stuck_fallback
    s["stocks"]["wood"] = 5000
    s["buildings"]["workshops"]["Carpenters"] = 1
    stuck = order("stone_cabinet")
    alt = stuck_fallback(stuck, s, m, ON, 0)
    assert alt is None or not alt["recipe"].startswith("wooden"), alt
    customs.set_taboo(None)
    assert stuck_fallback(stuck, s, m, ON, 0)["recipe"] == "wooden_cabinet"
    young, y = state(), ruled(charter(taboo=C.NO_WOOD))
    young["stone_use"] = {"usable": 0}
    ps, _n = filtered(y, young, [order("wooden_chest", 1)])
    assert len(ps) == 1 and C.cost(y)["n"] == 0, "the first rooms of a young fort"


@test("an order remade in wood under the taboo: the old order isn't taken off either")
def _():
    s, m = state("c-y253-summer"), ruled(charter(taboo=C.NO_WOOD))
    s["stone_use"] = {"usable": 200}
    s["buildings"]["workshops"]["Masons"] = 1
    s["orders"] = [{"recipe": "stone_cabinet", "amount_left": 12, "amount_total": 12, "by_ai": True}]
    cancel = Proposal("order_remake", {"type": "cancel_work_order", "order_id": 7}, "why", 3)
    ps, _n = filtered(m, s, [cancel, order("wooden_cabinet", rule="order_remake")])
    assert ps == []


@test("no arms sold: the caravan's terms carry none, and what stays home is counted; a real report with armour to spare")
def _():
    import planner_trade_terms as terms
    found = 0
    for f in sorted(STATES.glob("*.json.gz")):
        s = planner.normalize(json.loads(gzip.decompress(f.read_bytes())))
        customs.set_taboo(None)
        free = terms.surplus(s, ON, None)
        n = sum(free[k] for k in ("helms", "armor", "shields"))
        if not n:
            continue
        found += 1
        s["trade"]["caravans"] = [{"civ": "x", "state": "AtDepot"}]
        m = ruled(charter(taboo=C.NO_ARMS))
        filtered(m, s, [])
        kept = terms.surplus(s, ON, None)
        assert (kept["helms"], kept["armor"], kept["shields"]) == (0, 0, 0) and kept["meals"] == free["meals"]
        assert C.cost(m)["n"] == n
    assert found, "no report here has armour to sell"


@test("statues only for gods and the dead: none in new dining halls, no garden, none for rooms; a temple keeps its own")
def _():
    s, m = state("c-y253-summer"), ruled(charter(taboo=C.NO_STATUES))

    def hall(kind):
        return Proposal("build", {"type": "start_project", "kind": kind, "style": {"statues": 2, "hall": "round"}}, "w", 6)
    ps, _n = filtered(m, s, [hall("dining"), hall("temple"), hall("garden"), order("stone_statue", 3, "noble_value"),
                             order("stone_statue", 3, "furniture")])
    assert [(p.rule, p.action.get("kind"), (p.action.get("style") or {}).get("statues")) for p in ps] == [
        ("build", "dining", 0), ("build", "temple", 2), ("furniture", None, None)]
    assert C.cost(m)["n"] == 2 + 1 + 3


@test("no hall above ground: no field hall, court or tower, new levels under the surface; the second way out stays")
def _():
    import planner_construct
    import planner_design
    import planner_garden
    traits = {"agriculture": 120, "surface": 80, "grandeur": 40, "husbandry": 80}
    s, m = state("c-y253-summer", traits=traits), ruled(charter(taboo=C.NO_SURFACE))
    assert planner_construct.hall_kind(s, traits, ON) and planner_garden.court_wanted(traits, ON)
    assert not planner_design.no_surface(traits) and masterplan.ceiling(m, traits) is None
    ps, notes = filtered(m, s, [], traits)
    assert planner_construct.hall_kind(s, traits, ON) is None and planner_garden.court_wanted(traits, ON) is None
    assert planner_design.no_surface(traits) and not customs.has(traits, "hidden_hold")
    n = C.cost(m)["n"]
    assert n >= 2, notes
    filtered(m, s, [], traits)
    assert C.cost(m)["n"] == n, "each building is lost once"
    m.atlas = {"entrances": {"10,10,50": {"kind": "surface", "elevation": 40}}}
    assert masterplan.ceiling(m, traits) == 39


@test("another taboo starts its cost at nothing; junk charters and memories change nothing and raise nothing")
def _():
    s, m = state("c-y253-summer"), ruled(charter(taboo=C.NO_STATUES))
    filtered(m, s, [order("stone_statue", 3, "noble_value")])
    assert C.cost(m)["n"] == 3
    m.ext["ruler"]["charter"] = charter(taboo=C.NO_WOOD)
    C.sync(m, s, ON)
    assert C.cost(m) == {"taboo": C.NO_WOOD, "n": 0, "unit": C.COST_UNIT[C.NO_WOOD]}
    for bad in (None, 3, [], {"grammar": 3, "plan": "x", "taboo": []}, {"grammar": {"shape": ["round"]}, "danger": 1,
                                                                        "plan": [1, None, "x" * 99]}):
        x = ruled(None)
        assert C.apply(bad, x, {}, None) == {"applied": [], "held": []} and "charter" not in x.culture
    C.apply(C.EXAMPLES["The Maker"], ruled(None), {}, None)
    C.apply(C.EXAMPLES["The Maker"], None, {}, None)
    m = Memory()
    m.ext, m.culture = {"ruler": {"charter": charter()}, "charter": 4}, {}
    assert planned(s, m)[0]


@test("applying the same charter again changes nothing (the culture is saved only when it changes)")
def _():
    s, m = state(), ruled(charter())
    C.sync(m, s, ON)
    before = json.dumps([m.culture, m.ext])
    s["date"]["tick"] += 5000
    C.sync(m, s, ON)
    assert json.dumps([m.culture, m.ext]) == before and len(json.dumps(m.culture["charter"])) < 700


@test("no ruler, no change: the plan of a real fort is the same to the letter with the feature on or off")
def _():
    s = state("c-y253-summer")
    a, b = ruled(None), ruled(C.EXAMPLES["The Host"])
    pa, na = planned(s, a, dict(PLANNER_CONFIG))
    pb, nb = planned(s, b, dict(PLANNER_CONFIG, ruler_mode="off"))
    assert [(p.rule, p.action, p.reason, p.priority) for p in pa] == [(p.rule, p.action, p.reason, p.priority) for p in pb]
    assert na == nb and a.culture == b.culture



# --- the second review (Codex and Gemini, 23 Dec) -----------------------------------------------------

@test("review: a culture still marked Guided takes no look while the owner's switch is at Scripts")
def _():
    s, m = state(design="scripts"), ruled(charter(shape="round", spacing="wide"))
    m.culture["design"] = {"mode": "guided", "lang": {"hall": "plain"}}
    C.apply(m.ext["ruler"]["charter"], m, s, ON)
    assert design.current(m.culture)["hall"] == "plain" and design.spacing(0, m.culture) == 0


@test("review: a young fort's wooden chest goes ahead beside the stone ones queued")
def _():
    s, m = state(), ruled(charter(taboo=C.NO_WOOD))
    s["stone_use"] = {"usable": 200}
    s["buildings"]["workshops"] = {"Masons": 1}
    s["orders"] = [{"id": 1, "recipe": "stone_chest", "amount_left": 50, "by_ai": True}]
    ps, _n = filtered(m, s, [order("wooden_chest")])
    assert len(ps) == 1 and C.cost(m)["n"] == 0


@test("review: switched off and on again, the charter starts no second founding stance and keeps its taboo's count")
def _():
    s, m = state("c-y253-summer"), ruled(charter(stance="craft", taboo=C.NO_STATUES))
    filtered(m, s, [order("stone_statue", 3, "noble_value")])
    assert m.ext["ruler"]["stance"]["name"] == "craft"
    m.ext["ruler"]["stance"] = None
    C.sync(m, s, dict(ON, charter_on=False))
    C.sync(m, s, ON)
    assert m.ext["ruler"]["stance"] is None and C.cost(m)["n"] == 3
    m.ext["ruler"]["charter"] = charter(stance="grow", taboo=C.NO_STATUES)
    C.sync(m, s, ON)                # (0.110 7.4: "grow" goes on as "craft")
    assert m.ext["ruler"]["stance"]["name"] == "craft", "another charter has its own first stance"


@test("review: a charter's statues and a kind's emphasis together stay one step over the sliders")
def _():
    h = {"design": {"mode": "guided", "lang": {"emphasis": ["dining"]}}, "charter": {"look": C.language({"motif": "ring"})}}
    for base in (0, 1, 2):
        p = {"hall": "plain", "smooth": 1, "statues": base, "entry_doors": False, "palette": "any"}
        design.apply(p, h, {})
        assert culture.layout_style(p, "dining")["statues"] == base + 1


@test("review: a broken taboo in the save has no cost and raises nothing; half a step on a slider is the owner's too")
def _():
    m = Memory()
    m.culture = {"charter": {"taboo": []}}
    assert C.cost(m) is None
    assert "caution" not in C._lean("hides", {"caution": -0.5}) and "caution" in C._lean("hides", {"caution": 0.5})


@test("review: apart takes the move that reaches every sister, though the sum of the distances does not grow")
def _():
    a = charter(shape="plain", stone="dark", motif="cross", spacing="close", taboo=C.NO_WOOD)
    b = copy.deepcopy(a)
    b["grammar"].update(stone="light", spacing="even")
    c = dict(copy.deepcopy(a), taboo=C.NO_ARMS, danger="hides", stance="build")
    c["grammar"]["motif"] = "ring"
    may = {"motif": ["cross", "ring"], "shape": ["plain"], "stone": ["dark"], "spacing": ["close"]}
    out, changed = C.apart(a, [b, c], may)
    assert changed == ["motif"] and min(C.distance(out, b), C.distance(out, c)) == 3

if __name__ == "__main__":
    finish()
