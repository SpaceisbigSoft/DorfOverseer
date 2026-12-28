"""(0.119) What the AI told and counted wrongly in the night of 28 Dec, and the dead.

    python tests/test_119_ntelling_words.py

Armies (0797): six strangers' bodies of 112 to 698 days filled the list of our own dead; two dwarves dead of thirst in 255 told dead
again in 257 and 258; Datan told dead in a stretch of game that was loaded back. Garden fort (46ae): a pet 469 days beside three free
tombs; "Needs you" for a meeting the AI answered 7 seconds later. Monastery (bb17): a messenger whose missions never left; an ettin
"killed" by a man dead for five days. War-hold (7bb2): a war told twice, under the wrong mission.
"""
from __future__ import annotations

import copy
import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_locations as PL  # noqa: E402
import planner_mission_outcomes as OC  # noqa: E402
import planner_missions_way as WAY  # noqa: E402
import planner_office_swap as OS  # noqa: E402
import planner_syndromes as SY  # noqa: E402
import planner_thirst as TH  # noqa: E402
import saga  # noqa: E402
from features import f_health as FH  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_far_rescue import travellers_out  # noqa: E402
import test_110_health_bodies as TB  # noqa: E402
import test_112_errands_outcomes as TO  # noqa: E402
import test_118f_dead_whole as DW  # noqa: E402
import test_r11_n1 as TN  # noqa: E402

DAY, YEAR = 1200, 403200


@test("lua: ours first in the list, whole bodies before parts; six old strangers hide none of them; the parts are counted")
def _():
    env, w, add, _c, _b = DW.world()
    for i in range(6):
        add(87543 + i, "CORPSE", 150, own=True).side = "other"
    env.report()
    w.now += 112 * DAY
    add(20, "CORPSEPIECE", 151, own=True), add(21, "CORPSE", 151, own=True)
    env.report()
    o = env.report().own
    rows = list(o.list.values())
    assert [r.id for r in rows[:2]] == [21, 20] and len(rows) == 6, [(r.id, r.who) for r in rows]
    assert (o.n, o.parts, o.others) == (2, 1, 6), dict(o)


@test("lua: a pet that has lain two weeks gets one of the last three tombs; not while one of ours waits without a tomb, and one is always left")
def _():
    env, w, add, clear, _b = DW.world()
    goats = [add(i, "CORPSE", 5, own=True) for i in (27289, 40855, 3)]
    for g in goats:
        g.side, g.pet = "other", True
    zones = [w.tomb(i) for i in range(3)]
    env.report()
    w.now += 13 * DAY
    assert env.report().own.pets.want == 0
    w.now += 2 * DAY
    assert env.report().own.pets.want == 2, "three wait, three tombs: one stays the dwarves'"
    dead = add(50, "CORPSE", 5, own=True)
    assert env.report().own.pets.want == 0 and not clear(pets=True).pet_tombs, "ours first"
    dead.unit_id = 77                                    # (he has a tomb of his own)
    r = clear(pets=True)
    assert r.pet_tombs == 2 and sum(not z.zone_settings.tomb.flags.no_pets for z in zones) == 2, dict(r)
    assert env.report().own.pets.want == 0


@test("miasma: a pet is told as a pet, not as one of the fort's own dead; the unburied told with how many are parts")
def _():
    s = {"date": {"year": 253, "tick": 240000}, "miasma": {"tiles": 20, "indoor": 20, "living": 20, "sources": {"own_pet": 1}, "spots": [], "kept": {}}}
    notes = []
    SY._miasma_rule(s, {**PLANNER_CONFIG, "miasma_min_tiles": 1}, [], notes)
    assert any("1 dead pet(s) of the fort's rot" in n for n in notes) and not any("fort's own dead" in n for n in notes), notes
    own = {"n": 13, "parts": 9, "indoors3": 1, "oldest_days": 3, "on_job": 3, "taken": 0}
    st = {"date": s["date"], "bodies": {"own": own}}
    ctx = type("C", (), {"cfg": {**PLANNER_CONFIG, **FH.CONFIG}, "memory": Memory(), "now": 1})()
    notes = []
    FH.bodies_rule(st, ctx, [], notes)
    assert any("3 of 13 unburied, 9 of them severed parts, have a burial job" in n for n in notes), notes


@test("a death of thirst is told once for good, not again a year later")
def _():
    m, notes = Memory(), []
    for year in (255, 256, 257, 258):
        s = {"date": {"year": year, "tick": 300000}, "thirst": {"deaths": [{"id": 9, "name": "Sigun", "x": 1, "y": 2, "z": 3}], "list": []}}
        TH._thirst_rule(s, PLANNER_CONFIG, [], notes, m)
    assert sum("died of thirst" in n for n in notes) == 1, notes


@test("a meeting screen just opened is no Needs you; one open for two minutes is; the next one starts afresh")
def _():
    m = Memory()
    s = {"date": {"year": 254, "tick": 12000}, "wall_time": 1000.0, "unattended": True, "meetings": {"screen": "dwarfmode/Diplomacy/Default"},
         "world": {"meeting": {"open": True, "buttons": []}}}

    def look(at, st=s):
        notes = []
        PL._meeting_notes({**st, "wall_time": at}, notes, m)
        return notes
    assert "the AI reads its buttons" in look(1000.0)[0]
    assert "Needs you" not in str(look(1007.0)) and not any("can't press" in n for n in look(1007.0))
    assert any("can't press its buttons" in n for n in look(1121.0))
    look(1130.0, {"date": s["date"]})
    assert not any("can't press" in n for n in look(5000.0))
    look(5010.0, {"date": s["date"]})
    assert any("can't press" in n for n in look(5020.0, {**s, "unattended": False})), "somebody at the game: the AI doesn't answer it"
    assert any("can't press" in n for n in look(5021.0, {**s, "meeting_cant": True})), "it tried and can't: at once"


@test("a messenger out for 11 days who gets on from look to look is on his way; standing still, or never on a mission, he is lost")
def _():
    def at(x, day, mission=True):
        return {"date": {"year": 257, "tick": 250000 + int(day * DAY)}}, [{"id": 17400, "name": "Kel", "x": x, "y": 126, "z": 137,
                                                                          "out_days": 11, "in_cavern": True, "mission": mission}]
    m, notes = Memory(), []
    s, rows = at(124, 0)
    assert travellers_out(s, rows, notes, str, m) == rows, "the first look knows nothing yet"
    s, rows = at(93, 0.8)
    assert travellers_out(s, rows, notes, str, m) == [] and "on a mission" in notes[-1]
    s, rows = at(93, 3)
    assert travellers_out(s, rows, notes, str, m) == rows
    s, rows = at(60, 3.5, mission=False)
    assert travellers_out(s, rows, notes, str, m) == rows


@test("the Monastery, 24 residents of 25: its orders take nobody in until under 20, so the petitions are declined, not put to the player")
def _():
    import planner_visitors as V
    import test_111_openfort_years as TY
    pets = [{"id": i, "type": "Residency", "reason": "entertain_people", "days": 5, "applicant": {"unit": 900 + i, "on_map": True}} for i in range(13)]

    cfg = {**TY.CFG, "taverns_petitions_on": True}

    def verdicts(n, orders):
        s = TY.Abbey(visitors=5, residents=n).report()
        s["dwarves"].update(total=100, adults=100)
        s["petitions"].update(pending=pets, residents_n=n, orders=orders)
        return s, {V.residency_verdict(e, s, cfg, "accept")[0] for e in pets}
    off = {"performer": 1, "scholar": 1, "sanctuary": 1, "citizenship": 1, "mercenary": 1, "monster_hunter": 1}
    s, got = verdicts(24, off)
    assert got == {False}, V.residency_verdict(pets[0], s, cfg, "accept")
    assert "under 20" in V.residency_verdict(pets[0], s, cfg, "accept")[1]
    assert verdicts(24, {**off, "performer": 2})[1] == {True}, "while the orders take guests in, up to the cap"
    assert verdicts(10, off)[1] == {True}


def monastery(tick, stale=True, **more):
    s = TN.state({"position": True, "post": "fort", "held_by": "Stakud", "holder_unit": 16971}, TN.HELD)
    s["date"] = {**s.get("date", {}), "year": 252, "tick": tick}
    s["offices"]["swap"] = {"MESSENGER": {"holder": "Stakud", "holder_unit": 16971, "holder_score": 30, "cand": "Kib", "cand_unit": 18, "cand_score": 2}}
    s["missions"] = {"controllers": [{"id": 941529, "goal": "DIPLOMACY", "site": "Sheltertufts", "since": {"year": 252, "tick": 70587}, "epp": 1,
                                      "departed": False, "stale": stale, "way_blocked": 0,
                                      "waiting": [{"unit_id": 16971, "on_map": True, "path_goal": "MarauderMill", "x": 90, "y": 140, "z": 160}]}], **more}
    return s


@test("a messenger DF never sent in 84 days gives the post to another; once for each mission, not before, not with one on the road")
def _():
    def swap(s, m=None):
        props = []
        OS._office_swap_rule(s, TN.CFG, props, [], m or Memory())
        return props
    m = Memory()
    p, = swap(monastery(173000), m)
    assert p.action["office"] == "MESSENGER" and p.action["replace"] and "Sheltertufts" in p.reason and "never set out" in p.reason, p
    # what the bridge asks of the new one with these margins: nothing (lua/ai-nobles-swap.lua needed())
    assert max(30 + p.action["margin_add"], 30 * p.action["margin_factor"]) <= 0
    assert not swap(monastery(120000, stale=False))
    m.last_fired["office_swap:MESSENGER"] = 252 * YEAR + 173000
    late = monastery(400000)
    assert not swap(late, m), "the mission set up before the post changed hands is no proof against the new one"
    out = monastery(173000)
    out["missions"]["controllers"].append({"id": 5, "goal": "DIPLOMACY", "departed": True, "epp": 1})
    assert not swap(out)
    assert not swap(monastery(173000, send={"running": {"goal": "improve_trade"}}))


@test("where the waiting messenger is and what he does goes into the journal once a day, from the 14th day on")
def _():
    m = Memory()
    cid = {"send": {"last": {"sent_ac": 941529}}}
    for d in (5, 14, 14.4, 15):
        WAY.note_departures(monastery(70587 + int(d * DAY), stale=False, **cid), m)
    rows = [e for e in m.missions_seen["journal"] if e["event"] == "waits"]
    assert [(e["days"], e["x"], e["path_goal"], e["unit_id"]) for e in rows] == [(14, 90, "MarauderMill", 16971), (15, 90, "MarauderMill", 16971)], rows


@test("a war that breaks out while a squad raids that people is told under the raid, and once")
def _():
    m, s = TO.mem(), TO.fort([TO.A])
    trade = {"goal": "improve_trade", "site_id": 4, "site": '"Aquaowl"', "civ": 99, "stand": OC.standings(s), "since": 0}
    OC._watch(OC.book(m, True), trade, OC.abs_tick(s))
    civ, was = next((k, v) for k, v in OC.standings(s).items() if v != "TotalWar")
    raid = {"goal": "raid", "site": '"Braveknives"', "site_id": 7, "civ": int(civ), "stand": OC.standings(s), "since": OC.abs_tick(s)}
    m.missions_seen.setdefault("out", {})["1"] = raid
    war = TO.later(copy.deepcopy(s), 5)
    for r in war["missions"]["raid_sites"]["rows"]:
        if str(r.get("civ_id")) == civ:
            r["relation"] = "TotalWar"
    for c in (war.get("world") or {}).get("civs") or []:
        if str(c.get("id")) == civ:
            c["relation"] = "TotalWar"
    (line, e), = OC.note_watch(war, m)
    assert "while the fort's mission to" in line and "Braveknives" in line and "Aquaowl" not in line, line
    assert (e["goal"], e["out"], e["before"]) == ("raid", True, was), e
    del m.missions_seen["out"]["1"]                      # home ten days later, with the standing it set off with
    OC._watch(OC.book(m, True), raid, OC.abs_tick(war))
    assert OC.note_watch(TO.later(war, 10), m) == []


@test("the saga: who died five days before did not kill the ettin; it died of the wounds he had dealt")
def _():
    with tempfile.TemporaryDirectory() as d:
        g = saga.Saga(Path(d), st={}, tales=True)
        ettin = 'Shezpa Canioli "Smilepoems the True", Ettin'
        man = 'Mirding Adiscikul "Closedgaze", Scholar'
        g.death({"kind": "death", "name": man, "unit_id": 3655, "own_civ": False, "cause": "STRUCK_DOWN", "killer": ettin, "killer_id": 16468,
                 "killer_kind": "great beast", "year": 253, "tick": 93552}, 253 * YEAR + 93552)
        g.death({"kind": "death", "name": ettin, "unit_id": 16468, "own_civ": False, "hostile": True, "great": True, "cause": "SUFFOCATE", "killer": man,
                 "killer_id": 3655, "killer_dead": True, "killer_kind": "night creature", "year": 253, "tick": 100127}, 253 * YEAR + 100127)
        what = next(r["what"] for r in g.rows if r["id"].endswith(":16468"))
        assert "from wounds" in what and " killed " not in what, what
        import saga_words
        end = next(r for r in g.rows if r["id"].endswith(":16468"))
        told = " ".join(saga_words._beast(saga_words.Teller(g.rows, "x", 1012), [end]))
        assert " died" in told and "of the wounds" in told and " killed " not in told, told


def reader():
    spec = importlib.util.spec_from_file_location("read_game_119", ROOT / "tools" / "read_game.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "tools"))
    sys.modules["read_game_119"] = mod
    spec.loader.exec_module(mod)
    return mod


@test("the reader: a death of a stretch loaded back is gone, one just before the save is doubted, one told after it stands")
def _():
    def row(tick):
        return {"kind": "decision", "date": {"year": 259, "tick": tick}}

    def dead(i, tick):
        return {"kind": "event", "event": {"kind": "death", "own_civ": True, "unit_id": i, "name": f"n{i}", "tick": tick, "year": 259}}
    out: dict = {}
    reader()._deaths([dead(1, 252963), row(253055), dead(20596, 253274), dead(2, 253500), row(253506), row(253845),
                      dead(18891, 253306), row(253352), row(253590)], out)
    got = {d["id"]: d.get("undone") for d in out["deaths"]}
    assert got == {1: None, 20596: True, 18891: None}, got


@test("the reader: a battle staged at the end of a year keeps its dead of the next spring")
def _():
    R = reader()
    res = {"window": {"plays": [{"alone": False, "began": "2026-12-28T00:00:00", "name": "reserve_beasts"}]}, "runs": {"r": "armies"},
           "scenes": [{"name": "3 goblin", "run_id": "r", "staged": {"year": 257, "tick": 396000}, "days": 30, "deaths": [], "alone": None}]}
    d = {"id": 1, "name": "Dastot", "time": "2026-12-28T02:26:29", "tick": 4370, "year": 258}
    got = R.place_deaths(res, [{"id": "r", "deaths": [d]}])
    assert got[0]["scene"] == "3 goblin", got


if __name__ == "__main__":
    finish()
