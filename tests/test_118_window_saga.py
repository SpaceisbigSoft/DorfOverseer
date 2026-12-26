"""(0.118, 4.5) The saga, the chronicle, the watch page's story and the notes read as a player reads them: four forts of
24 December, the seventh game's six types.

    python tests/test_118_window_saga.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import quiet_notes as Q  # noqa: E402
import saga  # noqa: E402
import saga_tales  # noqa: E402

Y = 403200


def date(month: int, day: int, y: int = 257) -> dict:
    return {"day": day, "month": saga.MONTHS[month], "season": saga.SEASONS[month // 3], "tick": (month * 28 + day - 1) * 1200 + 10, "year": y}


def ev(tick, y=257, **kw):
    return {"kind": "event", "event": {"year": y, "tick": tick, **kw}}


def came(text, tick, y=257):
    return ev(tick, y, kind="report", type="WEREBEAST_ARRIVAL", text=text)


def killed(name, tick, y=257, **kw):
    return ev(tick, y, **{"kind": "death", "name": name, "unit_id": 3309, "own_civ": False, "hostile": True, "animal": False, "cause": "STRUCK_DOWN",
                          "killer": 'Mörul Shagogèrith "Staticlabor", militia commander', "killer_kind": "citizen", "killer_id": 5, **kw})


@test("a were-creature killed in its other shape is no 'human child' (A, 257) and no 'baroness consort' (C, 253)")
def _():
    s = saga.Saga(rows=[], tales=True)
    s.take(came("The Weregiraffe Child Astan Inipena has come!  Its eyes glow red.", 155755))
    s.take(killed('Astan Inipena "Strapglitters", Human Child', 157145))
    r = next(r for r in s.rows if r["kind"] == "slaying")
    assert r["what"].endswith('killed the weregiraffe Astan "Strapglitters"') and r["thread"] == "curse:weregiraffe", r
    text = saga_tales.season_tale(s.rows, 257, "summer")
    assert text.count("Astan") == 1 and "human child" not in text, text
    s = saga.Saga(rows=[], tales=True)
    s.take(came("The Weremole Baroness consort Rimtar Nangêskeskal of Speechgilds has come!", 247935, 253))
    s.take(killed('Rimtar Nangêskeskal "Beanshot", Baroness Consort of Speechgilds', 248008, 253))
    text = saga_tales.season_tale(s.rows, 253, "autumn")
    assert "the weremole Rimtar" in text.replace("The", "the") and "aroness" not in text, text
    s = saga.Saga(rows=[], tales=True)                    # another stranger, or the same name a season later: as it stands
    s.take(came("The Weregiraffe Astan Inipena has come!", 1000))
    s.take(killed('Astan Inipena "Strapglitters", Human Child', 60 * 1200))
    s.take(killed('Vutok Inipena, Human Child', 2000, unit_id=7))
    assert all("weregiraffe" not in r["what"] for r in s.rows if r["kind"] == "slaying")


@test("a vampire who did not go is walled in, not 'sent away'; a scene's beast taken off the map did not die")
def _():
    s = saga.Saga(rows=[], tales=True, news=True)
    s.take(ev(166226, kind="report", topic="curse", type="REACHED_PEAK",
              text='Kol Letmosisul "Cobaltfaith", Surgeon vampire has abandoned the settlement in search of a better life.'))
    s.take({"kind": "weres", "what": "in", "date": date(5, 3), "text": 'Kol Letmosisul "Cobaltfaith", Planter vampire, a vampire, for good into vault:108,152,167'})
    s.take({"kind": "weres", "what": "in", "date": date(5, 9), "text": 'Led Likottomêm, Clothier, over the full moon into cell:1,2,3'})
    s.take(ev(173764, kind="death", name='Kol Letmosisul "Cobaltfaith", Planter vampire', unit_id=16964, own_civ=True, animal=False, cause="VANISH"))
    assert [r["kind"] for r in s.rows] == ["exile", "walled"], s.rows
    text = saga_tales.season_tale(s.rows, 257, "summer", news=True)
    assert "did not go when sent away, and was walled in on 3 Galena" in text and text.count("vampire") == 1, text
    year = saga_tales.year_tale(s.rows, 257)
    assert "walled in for good" in year and "sent away" not in year and "weres" in saga.LINE_KINDS, year
    assert any("weres" in w for w in saga.WANTED)


def row(i, kind, what, score, people=(), **kw):
    t = 250 * Y + i * 1200
    d = saga.when(t)
    return {"v": 1, "id": f"{kind}:{i}", "t": t, "y": 250, "date": d["date"], "season": d["season"], "kind": kind, "score": score,
            "thread": f"{kind}:{i}", "people": list(people), "what": what, "came": [], **kw}


def dwarf(call, role, unit):
    return {"part": "dwarf", "name": call + " Abc", "call": call, "role": role, "side": "ours", "unit": unit, "known": []}


@test("the names to know: an office is held once, and only by its holder; five homecomings aren't five best moments")
def _():
    cm = "chief medical dwarf"
    rows = [row(1, "office", "Udil became " + cm, 10, [dwarf("Udil", cm, 1)], office=cm),
            row(2, "office", "Olin became " + cm, 10, [dwarf("Olin", cm, 2)], office=cm)]
    rows += [row(10 + i, "contact", f"Our messenger came home from Site{i}", 12, site=f"Site{i}") for i in range(5)]
    rows += [row(20, "quirk", "The fort became Mead Hall (12.7 drinks a dwarf last season, Welfare +80)", 12)]
    text = saga_tales.book(rows, "x")
    assert "- Olin the chief medical dwarf: in that office since 250" in text and "- Udil: chief medical dwarf for a time (250)" in text, text
    assert text.count("Our messenger came home") == 1 and "The fort became Mead Hall\n" in text and "Welfare" not in text, text


@test("levels in plain words, numbers as words, a quiet road is no lost squad")
def _():
    from saga_news import level_words
    assert [level_words(*x) for x in (("workshops", 2), ("bedrooms", 1), ("dining", 2), ("library", 2), ("tombs", 2), ("jail", 1))] == [
        "two levels of workshops", "a level of bedrooms", "two dining halls", "two libraries", "tombs", "a jail"]
    a = dict(row(5, "raid", "home", 14, site="Farhall", goal="raid", items=3), y=249)
    b = row(9, "raid", "home", 14, site="Amusedtalk", goal="raid", items=3)
    assert "The book has no march on Farhall this year." in saga_tales.year_tale([a, b], 250)
    assert "Farhall" not in saga_tales.year_tale([a, b], 250, pop=20, away=-1)        # squads are out: nobody knows


@test("one cursed dwarf's every moon is no story of the fort: first turning only, in the save's chronicle and on the page")
def _():
    import chronicle
    import planner  # noqa: F401  (the features' settings are read with it)
    from features import f_saga
    led = dict(dwarf("Led", "clothier", 9))
    rows = [row(i * 26, "turned", "Led the clothier turned into a weregiraffe", 40, [led], into="weregiraffe") for i in range(5)]
    said = []
    old, chronicle.add = chronicle.add, lambda m, s, k, text, when=None: said.append(text)
    try:
        now = rows[2]["t"] + 10
        m = SimpleNamespace(ext={"saga": {"from": rows[0]["t"], "told": []}}, chronicle={})
        f_saga.tell(m, {"date": saga.when(now) | {"year": 250, "tick": now - 250 * Y}}, rows[:3])
    finally:
        chronicle.add = old
    assert said == [], said                                  # the first is older than the window, the others are its moons
    import dashboard_data as D
    with tempfile.TemporaryDirectory() as tmp:
        r = D.FortReader("A", Path(tmp))
        r.fort = Path(tmp)
        (r.fort / "saga.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
        r._saga()
        assert len(r.saga) == 1, r.saga
    assert D.story_of({"kind": "death", "cause": "VANISH", "name": "Forgotten Beast", "great": True, "year": 257, "tick": 5}) is None


@test("notes: one miasma one line, one vampire one line, the AI's own book-keeping to notes.log alone")
def _():
    seen: dict = {}
    three = ["miasma in 77 places, 77 of them where the dwarves live: rot lying indoors (a refuse pile outside takes it)",
             "miasma on 77 tile(s) indoors, 77 where the dwarves live; worst at x72 y200 z170: rotting there 1 rotten food",
             "miasma: 77 clouds, the worst at x72 y200 z170 (Workshop), rotting near it: 3 food"]
    assert len(Q.fresh("k", three, 5, seen)) == 1
    assert Q.fresh("k", ["miasma in 117 places, none where the dwarves live (the caverns' own dead): left alone"], 6, seen)
    v = 'Ducim Koshalåth "Slaughtersbolted" is a vampire'
    assert len(Q.fresh("k", [v + " (certain: curse: NO_EAT): the AI sends them away", v + ": the AI sends them away (Rules tab)"], 7, seen)) == 1
    assert Q.fresh("k", ['Kol Letmosisul "Cobaltfaith" is a vampire: the AI sends them away'], 7, seen)
    own = ['the cavern wells\' watcher: Erib Zuntîrbekar "Anvildipped", Hunter stands beside cavern well 74\'s open shaft',
           "care judged: lavish met: EatGoodMeal badly missed by 0.0% of the citizens before", "2 planned building(s) wait for parts; Door at x81 y182",
           "the farms level (project 2: 0 of 79 tiles dug, none for 7 days): the miners are digging another level", "Giant Hoary Marmot: 192 goes (2.9x; about even odds (1x))"]
    assert all(Q.OWN_WORK.search(x) for x in own), [x for x in own if not Q.OWN_WORK.search(x)]
    his = ["1 citizen(s) stranded outside for 4 day(s) with no way back in", "a siege is on: the 15 forbidden items wait until it is over",
           "mandate for TOY has no approved recipe yet", "soldiers lack helms: waiting for 3 bars of weapon-grade metal", "3 prisoner(s) in cages: 3 a wild creature",
           "the fort is under its floor of 20 dwarves", 'the mission to pillage "Amusedtalk" came back; its report: "x"']
    assert not any(Q.OWN_WORK.search(x) for x in his), [x for x in his if Q.OWN_WORK.search(x)]


@test("read whole (review): a file begun by a long line, a book that can't be read, a rewound clock, errands that are no war, soldiers home again")
def _():
    st = {"date": {"day": 1, "month": "Hematite", "season": "summer", "tick": 100800, "year": 257}, "_errors": {}}
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        j = d / "journal.jsonl"
        death = {"kind": "event", "event": {"kind": "death", "year": 257, "tick": 100000, "name": 'Urist Abc "Def", Miner', "unit_id": 4, "own_civ": True, "cause": "THIRST"}}
        j.write_text(json.dumps({"kind": "perf", "x": "y" * 9000}) + "\n" + json.dumps(death) + "\n", encoding="utf-8")
        assert saga._mark(j)
        saga.note(st, d, j, tales=True, news=True)
        book = (d / saga.FILE).read_bytes()
        assert b"died of thirst" in book
        # an earlier save loaded; the unread line lies 600 ticks ahead of it
        back = {"date": dict(st["date"], tick=90000, day=20, month="Felsite", season="spring"), "_errors": {}}
        with j.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": "event", "event": dict(death["event"], tick=90600, unit_id=5, name='Kol Abc "Ghi", Miner')}) + "\n")
        saga.note(back, d, j, tales=True, news=True)
        assert not [r for r in saga.read(d) if r["kind"] == "death"], saga.read(d)
        (d / saga.FILE).unlink()
        (d / saga.FILE).mkdir()                           # there, and not to be read: nothing written, the place kept
        state = (d / saga.STATE_FILE).read_bytes()
        assert saga.note(st, d, j, tales=True, news=True) == [] and (d / saga.STATE_FILE).read_bytes() == state
    assert not saga.same({}, {}) and {} not in saga_tales.Folk([{}])
    rows = [row(5, "raid", "home", 14, site="Farhall", goal="rescue"), row(9, "raid", "home", 14, site="Farhall", goal="raid", items=3)]
    text = saga_tales.season_tale(rows, 250, "spring")
    assert "to free a captive at Farhall" in text and "For the first time squads marched to raid Farhall" in text, text
    assert "Once the squads marched on Farhall" in saga_tales.year_tale(rows, 250)
    s, base = saga.Saga(rows=[], tales=True), {}
    leg = {"id": 2, "name": 'Urist Abc "Def", Axedwarf', "skill": "axedwarf"}
    for ids, legends in (([1, 2], []), ([1], []), ([1, 2], [leg])):
        s.people({"ok": True, "ids": ids, "couples": [], "legends": legends}, base, 257 * Y)
    assert [r["kind"] for r in s.rows] == ["legend"], s.rows


if __name__ == "__main__":
    sys.exit(finish())
