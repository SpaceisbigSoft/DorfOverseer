"""(0.106 saga) The fort's story with its people in it (brain/saga.py, saga_words.py,
features f_saga and f_seasons, lua/ai-feat-saga.lua), W10.

Real data: the journals of forts C (autumn and winter 252: the werejackal, the
cyclops) and F (the weregiraffe curse) of the 5 December run, cut to the lines
the saga reads. The old code named none of these dead in the chronicle.

    python tests/test_106_saga.py
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import chronicle  # noqa: E402
import memstore  # noqa: E402
import overseer  # noqa: E402
import report  # noqa: E402
import saga  # noqa: E402
import saga_words  # noqa: E402
import season  # noqa: E402
import storyteller  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, note_cycle  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f106"
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
Y = 403200


def built(name: str) -> saga.Saga:
    s = saga.Saga(rows=[])
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(FIX / name, Path(tmp) / "journal.jsonl")
        for e in saga.new_lines(Path(tmp) / "journal.jsonl", s.st):
            s.take(e)
    return s


def state(t: int, **kw) -> dict:
    s = copy.deepcopy(BASE)
    d = saga.when(t)
    s["date"] = {"year": d["y"], "tick": d["tick"], "season": d["season"], "day": int(d["date"].split()[0]),
                 "month": d["date"].split()[1]}
    s.update(kw)
    return s


def event(t: int, **kw) -> dict:
    return {"kind": "event", "fort": "F#1", "event": {"kind": "death", "year": t // Y, "tick": t % Y, "x": 5, "y": 6, "z": 7, **kw}}


def report_line(t: int, text: str, typ: str, topic: str) -> dict:
    return event(t, kind="report", text=text, type=typ, topic=topic)


C, F = built("saga-journal-c.jsonl"), built("saga-journal-f.jsonl")


@test("C: every one of ours who died has a row and a name in the season's story; the cyclops' account is closed")
def _():
    raw = [json.loads(x) for x in (FIX / "saga-journal-c.jsonl").read_text(encoding="utf-8").splitlines()]
    dead = {r["event"]["unit_id"]: r["event"]["name"] for r in raw
            if r["kind"] == "event" and r["event"]["kind"] == "death" and r["event"].get("own_civ")}
    rows = [r for r in C.rows if r["kind"] == "death"]
    assert len(dead) == 4 and {saga.person(r, "dead")["unit"] for r in rows} == set(dead), dead
    told = " ".join(r["text"] for r in C.rows if r["kind"] == "story" and r["span"] == "season")
    for name in dead.values():
        assert name.split('"')[1] in told, (name, told)
    kill = next(r for r in C.rows if r["id"] == "slaying:16456")
    assert kill["date"] == "22 Moonstone 252" and kill["score"] >= 90 and saga.person(kill, "killer")["call"] == 'Mörul "Staticlabor"'
    assert kill["came"][0]["text"] == "it had killed Doren, Oddom, Tobul and Moldath", kill["came"]
    assert any("Mörul" in c["text"] and c["id"] == kill["id"] for c in rows[0]["came"]), rows[0]["came"]
    top = saga.highlights(C.rows, 252, "winter")
    assert top[0] is kill


@test("C: the hero comes back: a later deed says who she is; the dead hero keeps his place in the cast")
def _():
    s = saga.Saga(rows=copy.deepcopy(C.rows), st=copy.deepcopy(C.st))
    t = 254 * Y + 150000
    s.take(report_line(t, "Mörul Shagogèrith, militia commander has created Nonshutstumäm Idithkebul, a chalk earring!  "
                          "She offers it to The Anvil of Flashes.", "MADE_ARTIFACT", "artifact_made"))
    r = s.rows[-1]
    assert r["people"][0]["unit"] == 16786 and "cyclops" in r["people"][0]["known"][0], r
    assert r["given"] == "offered to The Anvil of Flashes" and r["people"][0]["sex"] == "she"
    text = saga_words.season_story(s.rows, 254, "summer")
    assert "who killed the cyclops Carminewandered the Prestigious in 252" in text, text
    cast = saga.heroes(s.rows)
    assert cast[0]["unit"] == 16786 and cast[0]["alive"] and len(cast[0]["deeds"]) == 2, cast[0]
    tobul = next(h for h in cast if h["unit"] == 17525)
    assert not tobul["alive"] and "werejackal" in tobul["line"], tobul
    assert saga.known_for(s.rows, 16786)[0].startswith("killed the cyclops")


@test("F: the curse goes from dwarf to dwarf; who killed whom before is said, who bit whom is not")
def _():
    turned = [r for r in F.rows if r["kind"] == "turned"]
    assert len(turned) == 7, [r["what"] for r in turned]
    stodir = next(r for r in turned if "Stodir" in r["what"])
    assert any(c["text"].startswith('had killed Vabôk "Pointceiling", weregiraffe, 25 days') for c in stodir["came"]), stodir["came"]
    assert any("put an end to it" in c["text"] for c in stodir["came"])
    text = saga.story(F.rows, 252, "winter")
    for name in ("Pointceiling", "Oarzeal", "Glazechances", "Brassjumps", "Bridgecomets", "Splashtomb", "Riddledbasement", "Summitboot"):
        assert name in text, (name, text)
    assert "bitten" not in text and "infected" not in text
    year = saga.story(F.rows, 252)
    assert "The curse of the weregiraffe turned five of ours" in year, year


@test("what is not known is left out: no killer, no name, no unit, a stranger's death, a date missing, a torn line")
def _():
    s = saga.Saga(rows=[])
    t = 300 * Y + 5000
    s.take(event(t, name='Urist Kol "Oakfist", Miner', own_civ=True, unit_id=1, cause=None))
    assert s.rows[-1]["what"] == 'Urist "Oakfist" the miner died' and "cause" not in s.rows[-1], s.rows[-1]
    s.take(event(t + 1, name="Bobcat Woman", unit_id=2, killer='Uthra Ral "Luck", Human Spearman', killer_kind="outsider"))
    s.take(event(t + 2, name="Turkey Hen (tame)", own_civ=True, animal=True, unit_id=3))
    s.take({"kind": "event", "event": {"kind": "death", "name": "X", "own_civ": True}})
    s.take({"kind": "event", "event": None})
    assert len(s.rows) == 1, s.rows
    s.take(event(t + 9, name='Urist Kol "Oakfist", Miner', own_civ=True, unit_id=1, cause="THIRST"))      # told again
    assert len(s.rows) == 1
    # a visitor killed by one of ours, not known as an enemy: not a slaying
    s.take(event(t + 10, name='Tuco Ath "Brass", Human Axeman', own_civ=False, hostile=False, unit_id=4, cause="BLEED",
                 killer='Alåth Ro "Mirror", Axedwarf', killer_kind="citizen", killer_id=5))
    assert s.rows[-1]["kind"] == "killing" and saga.person(s.rows[-1], "dead")["side"] == "stranger"
    # a beast that is killed later by nobody we know of
    text = saga_words.season_story(s.rows, 300, "spring")
    assert "Oakfist" in text and "killed Urist" not in text, text
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / saga.FILE).write_text(json.dumps(s.rows[0]) + '\n{"id": 5}\n[1]\n{"torn', encoding="utf-8")
        assert len(saga.read(d)) == 1 and saga.read(d / "none") == []


@test("an animal that killed one of ours and is killed itself closes the account; else it stays open")
def _():
    s = saga.Saga(rows=[])
    t = 300 * Y + 5000
    pet = dict(name='Mï "Speechless", Giant Chipmunk', animal=True, own_civ=False)
    s.take(event(t, name='Zon M "Rein", Wrestler', own_civ=True, unit_id=1, cause="BLEED", killer=pet["name"], killer_kind="animal",
                 killer_id=9, killer_mood="Enraged"))
    assert "Zon" in saga_words.season_story(s.rows, 300, "spring")
    s.take(event(t + 2400, unit_id=9, cause="STRUCK_DOWN", killer='Kol O "Early", Axedwarf', killer_kind="citizen", killer_id=2, **pet))
    r = s.rows[-1]
    assert r["kind"] == "slaying" and r["came"][0]["text"] == "it had killed Zon", r
    text = saga_words.season_story(s.rows, 300, "spring")
    assert 'Kol "Early"' in text and "stays open" not in text and "Nobody has answered" not in text, text


@test("a strange mood that ends in madness or death failed; one that made its artifact did not")
def _():
    s = saga.Saga(rows=[])
    t = 300 * Y + 5000
    s.take(report_line(t, "Zas Amas, Bowyer is taken by a fey mood!", "STRANGE_MOOD", "mood"))
    s.take(report_line(t + 1200 * 30, "Zas Amas, Bowyer has gone stark raving mad!", "CITIZEN_LOST_TO_STRESS", "stress"))
    assert s.rows[-1]["kind"] == "mood_failed" and s.rows[-1]["how"] == "went raving mad", s.rows[-1]
    s.take(report_line(t, "Ber Asr, Recruit withdraws from society...", "STRANGE_MOOD", "mood"))
    s.take(report_line(t + 9000, "Ber Asr, Recruit has created Mura, a hazel wood crossbow!  She claims it as a family heirloom.",
                       "MADE_ARTIFACT", "artifact_made"))
    s.take(report_line(t + 1200 * 40, "Ber Asr, Recruit is stricken by melancholy!", "CITIZEN_LOST_TO_STRESS", "stress"))
    assert [r["kind"] for r in s.rows[1:]] == ["artifact", "madness"], s.rows
    # DF's word of the madness can come after the death
    s.take(report_line(t, "Mis Ada, Glassmaker is taken by a fey mood!", "STRANGE_MOOD", "mood"))
    s.take(event(t + 90000, name='Mis Ada "Pass", Glassmaker', own_civ=True, unit_id=7, mood="Berserk", cause="BLEED",
                 killer='Reg U "Oil", Miner', killer_kind="citizen", killer_id=8))
    s.take(report_line(t + 90100, "Mis Ada, Glassmaker has gone berserk!", "BERSERK_CITIZEN", "insanity"))
    kinds = [r["kind"] for r in s.rows[3:]]
    assert kinds == ["death", "mood_failed"] and s.rows[-1]["how"] == "went berserk", s.rows[3:]


class Fort:
    """The overseer's cycle as far as the saga sees it: its journal, its fort, note_cycle.
    Everything it writes is in a temporary folder of its own; nothing else is ever deleted."""

    def __init__(self, key="Saga#77"):
        self.key, self.m = key, Memory()
        self.m.culture = {}
        self.tmp = tempfile.TemporaryDirectory(prefix="dfai-saga-")
        self.dir = Path(self.tmp.name)
        self.path = self.dir / "journal.jsonl"
        self.patches = [patch.object(memstore, "fort_dir", return_value=self.dir),
                        patch.object(memstore, "journal_path", return_value=self.path),
                        patch.object(overseer, "JOURNAL", self.path)]
        for p in self.patches:
            p.start()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        overseer.LAST_FORT.update(key=None, date=None)
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def state(self, t, **kw):
        world, _, site = self.key.partition("#")
        return state(t, fort={"name": "Sagafort", "world": world, "site_id": int(site), "save_dir": "region1"}, **kw)

    def cycle(self, t, events=(), cfg=None, **kw):
        s = self.state(t, **kw)
        overseer.LAST_FORT.update(key=self.key, date=s["date"])
        for e in events:
            overseer.journal(dict(e, fort=self.key))
        note_cycle(s, self.m, cfg or CFG)
        assert not [k for k in self.m.guard_fails if "saga" in k], self.m.guard_fails
        return s

    def rows(self):
        return saga.read(self.dir)

    def told(self, kind="death"):
        return [e for e in self.m.chronicle.get("entries") or [] if e["k"] == kind]


KILL = dict(name='Urist Kol "Oakfist", Miner', own_civ=True, unit_id=1, cause="STRUCK_DOWN",
            killer='èto Ven "Carmine the Red", Cyclops', killer_kind="outsider", killer_id=9)


@test("live: a death reaches the file and the chronicle once, under its own date (the old code: nowhere); off: nothing at all")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t)
        f.cycle(t + 1300, [event(t + 100, **KILL)])
        f.cycle(t + 1400)
        rows = saga.read(f.dir)
        assert [r["kind"] for r in rows] == ["death"], rows
        es = [e for e in f.m.chronicle["entries"] if e["k"] == "death"]
        assert len(es) == 1 and "Oakfist" in es[0]["t"] and es[0]["d"] == "5 Granite y300", es
        assert "Oakfist" in " ".join(chronicle.lines(f.m, 4)) and "Oakfist" in " ".join(storyteller.told_from(f.m))
    with Fort() as f:
        off = dict(CFG, saga_on=False)
        f.cycle(t, cfg=off)
        f.cycle(t + 1300, [event(t + 100, **KILL)], cfg=off)
        assert not (f.dir / saga.FILE).exists() and not (f.dir / saga.STATE_FILE).exists() and not f.m.chronicle.get("entries")


@test("live: the journal rotates between two looks and nothing is lost or told twice")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t, [event(t, name='A B "Cee", Miner', own_civ=True, unit_id=11)])
        overseer.journal(dict(event(t + 50, name='D E "Eff", Miner', own_civ=True, unit_id=12), fort=f.key))
        f.path.replace(f.path.with_name("journal.1.jsonl"))
        f.cycle(t + 1300, [event(t + 1250, name='G H "Eye", Miner', own_civ=True, unit_id=13)])
        f.cycle(t + 2600)
        assert [saga.person(r, "dead")["unit"] for r in saga.read(f.dir)] == [11, 12, 13]


@test("live: an older save loaded: what came after it goes, and what comes instead is told")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t)
        f.cycle(t + 9000, [event(t + 8000, **KILL)])
        f.cycle(t + 20000, [event(t + 19000, name=KILL["killer"], hostile=True, unit_id=9, cause="STRUCK_DOWN", kinds=["SemiMegabeast"],
                                  killer='Kol O "Early", Axedwarf', killer_kind="citizen", killer_id=2)])
        rows = saga.read(f.dir)
        assert len(rows) == 2 and any("Kol" in c["text"] for c in rows[0]["came"]), rows
        f.cycle(t + 9500)                                 # back to before the cyclops died
        rows = saga.read(f.dir)
        assert len(rows) == 1 and rows[0]["kind"] == "death" and not rows[0]["came"], rows
        f.cycle(t + 500, [event(t + 400, name='X Y "Zed", Miner', own_civ=True, unit_id=5)])
        rows = saga.read(f.dir)
        assert [saga.person(r, "dead")["unit"] for r in rows] == [5], rows


@test("live: the season turns: its story is in the file, the book, the chronicle's tale and report.md, before the keeper's lines")
def _():
    with Fort() as f:
        t = 300 * Y + 95000
        s = f.cycle(t)
        report.maybe_write(s, f.m, f.key, [])
        s = f.cycle(t + 1300, [event(t + 1200, **KILL)])
        s = f.cycle(t + 7000)
        assert report.maybe_write(s, f.m, f.key, ["look at this"])
        text = (f.dir / "report.md").read_text(encoding="utf-8")
        assert 0 < text.index("Oakfist") < text.index("**For the keeper:**") < text.index("**The fort:**"), text
        assert "Best moments" in text and "Needs you" in text
        assert "Oakfist" in (f.dir / saga.BOOK).read_text(encoding="utf-8")
        tale = [e for e in f.m.chronicle["entries"] if e["k"] == "tale"]
        assert len(tale) == 1 and tale[0]["d"] == "spring y300", tale
        # longer than an entry: not in the panel's lines, nor paid for by the AI chronicle
        assert not any(tale[0]["t"][:30] in x for x in chronicle.lines(f.m, 50) + storyteller.told_from(f.m))


def zed(t, unit=5, **kw):
    return event(t, **{**dict(name=f'X{unit} Y "Zed{unit}", Miner', own_civ=True, unit_id=unit, cause="BLEED"), **kw})


@test("review: one of ours killed an enemy and the game gives no name: a row without a killer, and the journal goes on")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t)
        f.cycle(t + 1300, [event(t + 100, name='Uthra C "Heavens", Cyclops', hostile=True, kinds=["SemiMegabeast"], unit_id=9,
                                 cause="STRUCK_DOWN", killer_kind="citizen"), zed(t + 200)])
        assert [r["kind"] for r in f.rows()] == ["other_death", "death"], f.rows()
        assert len(f.rows()[0]["people"]) == 1
        # whatever else a line may hold, the ones after it are read
        with patch.object(saga.Saga, "report", side_effect=RuntimeError("odd")):
            f.cycle(t + 2600, [report_line(t + 2500, "x", "Y", "z"), zed(t + 2550, 6)])
        assert len(f.rows()) == 3
        assert json.loads((f.dir / saga.STATE_FILE).read_text(encoding="utf-8"))["bad"][0] == 1


@test("review: back to an older save, and the same dwarf dies another way before the first look: the new death stands, in both books")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t)
        f.cycle(t + 9000, [zed(t + 8000, cause="THIRST")])
        f.cycle(t + 1500, [zed(t + 1400, cause="DROWN")])
        assert [(r["t"], r["cause"]) for r in f.rows()] == [(t + 1400, "drown")], f.rows()
        assert [("drowned" in e["t"]) for e in f.told()] == [True], f.told()
    with Fort() as f:          # the old line's last events journaled, never looked at, then the older save
        f.cycle(t)
        overseer.journal(dict(zed(t + 30000, 7), fort=f.key))
        f.cycle(t + 1500, [zed(t + 1400, 7, cause="DROWN")])
        f.cycle(t + 40000)
        assert [r["t"] for r in f.rows()] == [t + 1400], f.rows()


@test("review: the chronicle and the file agree after a reload within the year, and after a crash before the memory was saved")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t)
        before = copy.deepcopy((f.m.chronicle, f.m.ext))
        f.cycle(t + 1300, [zed(t + 1200)])
        assert len(f.told()) == 1
        f.m.chronicle, f.m.ext = before                    # the crash: the file has the row, the saved memory hasn't
        f.cycle(t + 2600)
        assert len(f.told()) == 1, f.m.chronicle
        f.cycle(t + 3900)
        assert len(f.told()) == 1
        f.cycle(t + 600)                                   # an older save, the memory not read again
        assert f.told() == [] and f.rows() == []


@test("review: a half-written line at the file's end costs nothing after it")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        f.cycle(t)
        f.cycle(t + 1300, [zed(t + 1200)])
        with (f.dir / saga.FILE).open("a", encoding="utf-8") as h:
            h.write('{"v": 1, "id": "death:6", "t"')
        f.cycle(t + 2600, [zed(t + 2500, 7)])
        assert [saga.person(r, "dead")["unit"] for r in f.rows()] == [5, 7]
        assert all(json.loads(x) for x in (f.dir / saga.FILE).read_text(encoding="utf-8").splitlines())


@test("review: a death told a day late, after the season's story: the story is told again with it, the year's too, once each")
def _():
    with Fort() as f:
        t = 300 * Y + 4 * 100800 - 3000                    # the end of winter
        f.cycle(t)
        f.cycle(t + 1300, [zed(t + 1200)])
        f.cycle(t + 3100)
        assert "Zed5" in saga.story(f.rows(), 300, "winter") and "Zed6" not in saga.story(f.rows(), 300)
        f.cycle(t + 4400, [zed(t + 2900, 6)])
        for sn in ("winter", None):
            text = saga.story(f.rows(), 300, sn)
            assert "Zed5" in text and "Zed6" in text, (sn, text)
        assert [r["id"] for r in f.rows() if r["kind"] == "story"].count("story:300") == 1
        tales = f.told("tale")
        assert len(tales) == 1 and "Zed6" in tales[0]["t"], tales


@test("review: another fort's report of the same date writes nothing into this one's files")
def _():
    with Fort() as f:
        t = 300 * Y + 5000
        s = f.cycle(t)
        size = (f.dir / saga.STATE_FILE).read_text(encoding="utf-8")
        other = dict(copy.deepcopy(s), fort=dict(s["fort"], site_id=78), nobles=[{"name": "A B, king", "position": "MONARCH", "unit_id": 1}])
        note_cycle(other, Memory(), CFG)
        assert (f.dir / saga.STATE_FILE).read_text(encoding="utf-8") == size and f.rows() == []


@test("the report's part: a wedding, a legend, an office; the first look and couples that came together tell nothing")
def _():
    s = saga.Saga(rows=[], st={"now": 300 * Y})
    p = {"ok": True, "ids": [1, 2, 3], "couples": [], "legends": [{"id": 3, "name": 'C D "Ee", Mason', "skill": "mason", "craft": True}]}
    n = [{"name": "A B, mayor", "position": "MAYOR", "unit_id": 1}]
    s.look(state(300 * Y + 100, saga_people=p, nobles=n))
    assert s.rows == []
    pair = lambda a, b: {"a": a, "b": b, "a_name": f'N{a} B "En", Miner', "b_name": f'N{b} C "Em", Cook'}  # noqa: E731
    q = dict(p, ids=[1, 2, 3, 4, 5], couples=[pair(1, 2), pair(4, 5)],
             legends=p["legends"] + [{"id": 1, "name": 'N1 B "En", Miner', "skill": "miner"}, {"id": 4, "name": 'N4 B "En", Miner', "skill": "bowyer"}])
    s.look(state(300 * Y + 2000, saga_people=dict(q, ok=False), nobles=n))
    assert s.rows == [], "half a list tells nothing"
    s.look(state(300 * Y + 3000, saga_people=q, nobles=[dict(n[0], unit_id=3, name="C D, mayor")]))
    kinds = sorted(r["kind"] for r in s.rows)
    assert kinds == ["legend", "notable", "office", "wedding"], s.rows
    assert next(r for r in s.rows if r["kind"] == "office")["what"] == 'C "Ee" became mayor'
    s.look(state(300 * Y + 4000, saga_people=q, nobles=[dict(n[0], unit_id=3, name="C D, mayor")]))
    assert len(s.rows) == 4


@test("two of one name: a name alone tells no one apart, so no unit is guessed")
def _():
    s = saga.Saga(rows=[])
    t = 300 * Y + 5000
    s.take(event(t, name='Zefon Kon "Jumps", Axedwarf', own_civ=True, unit_id=1))
    s.take(event(t + 1, name='Zefon Kon "Comets", Wrestler', own_civ=True, unit_id=2))
    s.take(report_line(t + 2, "Zefon Kon, Miner has created Um, a pig tail shoe!  She offers it to The Anvil.", "MADE_ARTIFACT", "artifact_made"))
    assert "unit" not in s.rows[-1]["people"][0] and '"' not in s.rows[-1]["people"][0]["call"], s.rows[-1]


@test("trouble is one entry from start to end with its worst numbers (E: 78 of 163 entries); off: a line each, as before")
def _():
    drink = [80, 60, 71, 12, 40]
    m = Memory()
    for i, n in enumerate(drink):
        chronicle.add(m, state(300 * Y + i * 1300), "trouble", f"less than one drink a dwarf ({n} for 87)")
    chronicle.add(m, state(300 * Y + 9000), "trouble", "out of trouble")
    chronicle.add(m, state(300 * Y + 12000), "trouble", "less than one drink a dwarf (70 for 87); 4 deaths in the last 28 days")
    es = m.chronicle["entries"]
    assert len(es) == 1 and "(12 for 87)" in es[0]["t"] and "4 deaths" in es[0]["t"], es
    chronicle.add(m, state(300 * Y + 14000), "trouble", "out of trouble")
    assert "over in" in es[0]["t"] and len(es) == 1
    chronicle.add(m, state(300 * Y + 90000), "trouble", "5 deaths in the last 28 days")
    assert len(m.chronicle["entries"]) == 2
    m, was = Memory(), CFG["saga_on"]
    CFG["saga_on"] = False
    try:
        for i, n in enumerate(drink):
            chronicle.add(m, state(300 * Y + i * 1300), "trouble", f"less than one drink a dwarf ({n} for 87)")
    finally:
        CFG["saga_on"] = was
    assert len(m.chronicle["entries"]) == 5 and set(m.chronicle["entries"][0]) == {"y", "d", "k", "t"}


@test("the chronicle stays inside its budget over thirty bloody years; the dead outlast the keeper's lines")
def _():
    m = Memory()
    for y in range(300, 330):
        for i in range(12):
            t = y * Y + i * 33000
            chronicle.add(m, state(t), "built", f"a level of a long and winding name number {y}-{i} was finished " + "x" * 60)
            chronicle.add(m, state(t), "death", f'Urist "Oak{y}{i}" the miner was killed by the cyclops Carmine ' + "y" * 60)
        for sn in saga.SEASONS:
            chronicle.add_tale(m, {"y": y, "season": sn, "span": "season", "text": "A long tale. " * 90})
        chronicle.add_tale(m, {"y": y, "season": "winter", "span": "year", "text": "A long tale. " * 90})
    es = m.chronicle["entries"]
    size = len(json.dumps(m.chronicle, ensure_ascii=False).encode())
    assert size <= chronicle.MAX_BYTES + 200 and len(es) <= chronicle.MAX_ENTRIES, (size, len(es))
    assert sum(1 for e in es if e["k"] == "death") > 100 > sum(1 for e in es if e["k"] == "built"), size
    assert sum(1 for e in es if e["k"] == "tale" and e["y"] == 329) == 1


def fort(year, sn, traits=None, needs=60):
    s = copy.deepcopy(BASE)
    s["dwarves"]["total"] = 100
    s["date"] = {"year": year, "tick": saga.SEASONS.index(sn) * 100800 + 1000, "season": sn, "day": 1, "month": "Granite"}
    s["needs"] = {"needs": {"MartialTraining": {"distracted": needs}, "LearnSomething": {"distracted": 55},
                            "PrayOrMeditate": {"distracted": 45}, "BeWithFriends": {"distracted": 40}}}
    s["stocks"] = {**(s.get("stocks") or {}), "drink": 2000, "prepared_meals": 2000, "wood": 2000, "blocks": 2000}
    s["settings"]["traits"], s["settings"]["levels"] = traits or {}, {}
    s["locations"], s["dead"] = {"count": {}}, {}
    (s["buildings"].get("zones") or {}).pop("Barracks", None)    # (0.109) the fixture's 7 are enough: no choice any more
    return s


def played(cfg=None, traits=None):
    m, out = Memory(), []
    m.culture = {}
    for i in range(20):
        s = fort(100 + i // 4, saga.SEASONS[i % 4], traits)
        c = season.pick(s, m, cfg)
        season.apply(c, s, m, m.adjust, cfg)
        out.append(c["choice"])
    return out, m, c


@test("the season's push varies: a War-hold raises barracks most, not always; off: always, as before")
def _():
    war = {"militarism": 150}
    off, m, _ = played(dict(CFG, seasons_on=False), war)
    assert off == ["raise:barracks"] * 20 and "season_past" not in m.culture, off
    on, m, last = played(None, war)
    n = on.count("raise:barracks")
    assert 6 <= n <= 11 and n == max(on.count(x) for x in set(on)) and len(set(on)) >= 3, on
    assert not re.search("(raise:barracks ){3}", " ".join(on) + " "), on
    assert len(m.culture["season_past"]) <= season.PAST_KEPT
    c = season.pick(fort(100, "summer", war), type("M", (), {"culture": {"season_past": [["100-spring", "raise:barracks"], ["99-winter", "raise:barracks"]]},
                                                              "crisis": None})())
    assert c["choice"] != "raise:barracks" and "came first 2 times of late" in c["why"], c


@test("the season's push: thirst still comes first however often; with nothing else pressing a repeat stands")
def _():
    s = fort(100, "summer")
    s["stocks"]["drink"] = 5
    past = [["100-spring", "focus:drink"], ["99-winter", "focus:drink"], ["99-autumn", "focus:drink"]]
    m = Memory()
    m.culture = {"season_past": past}
    assert season.pick(s, m)["choice"] == "focus:drink"
    s = fort(100, "summer")
    s["needs"] = {"needs": {"LearnSomething": {"distracted": 40}}}
    m.culture = {"season_past": [[k, "raise:library"] for k, _ in past]}
    assert season.pick(s, m)["choice"] == "raise:library"


@test("real journals: barracks 113 of 124 seasons before, under half with the repeat weighed in")
def _():
    rows = json.loads((FIX / "season-scores.json").read_text(encoding="utf-8"))
    before = after = total = 0
    for seq in rows["forts"]:
        m = Memory()
        m.culture = {}
        for r in seq:
            st = {"date": {"year": r["y"], "season": r["s"]}, "settings": {"traits": rows["traits"]}}
            total += 1
            before += r["was"] == "raise:barracks"
            ch = r["was"]
            if r["scores"]:
                v, _ = season.varied(st, m, {k: (x, []) for k, x in r["scores"].items()})
                ch = max(v, key=lambda o: v[o][0])
            after += ch == "raise:barracks"
            m.culture["season_past"] = (m.culture.get("season_past", []) + [[season.season_key(st), ch]])[-8:]
    assert (before, total) == (113, 124) and total * 0.3 < after < total * 0.45, (before, after, total)


@test("Lua: couples once, a legend by craft before arms; a dwarf that can't be read: ok is false")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    run = lua.eval(r"""function(src, broken)
      local function u(id, sp, skills) return {id = id, relationship_ids = {Spouse = sp}, status = {current_soul = {skills = skills}}} end
      local units = {u(1, 2, {{id = 1, rating = 20}, {id = 2, rating = 15}}), u(2, 1, {{id = 1, rating = 14}}), u(3, 99, {{id = 1, rating = 15}}), u(4, -1, {})}
      if broken == 1 then units[4].relationship_ids = nil elseif broken == 2 then units[4].relationship_ids = {} end
      local env = setmetatable({
        df = {job_skill = {[1] = 'AXE', [2] = 'MASONRY', attrs = {[1] = {type = 'MilitaryWeapon', caption_noun = 'Axedwarf'}, [2] = {type = 'Normal', caption_noun = 'Mason'}}}},
        dfhack = {df2utf = function(s) return s end, units = {getReadableName = function(x) return 'N' .. x.id end}},
        reqscript = function() return {report_citizens = function() return units end} end}, {__index = _G})
      assert(load(src, 'ai-feat-saga', 't', env))()
      local r = env.FEATURE.sections.saga_people({})
      return r.ok, #r.ids, #r.couples, r.couples[1].a .. '-' .. r.couples[1].b, #r.legends, r.legends[1].skill, r.legends[2].skill
    end""")
    src = (ROOT / "lua" / "ai-feat-saga.lua").read_text(encoding="utf-8")
    assert tuple(run(src, 0)) == (True, 4, 1, "1-2", 2, "mason", "axedwarf"), tuple(run(src, 0))
    assert run(src, 1)[0] is False and run(src, 2)[0] is False      # no container; a container without a spouse


if __name__ == "__main__":
    finish()
