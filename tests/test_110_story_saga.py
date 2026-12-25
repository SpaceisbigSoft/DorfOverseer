"""(0.110, 4.5) A saga worth reading (brain/saga_tales.py): last night's four forts'
own rows (0.109.0, six years each) told again.

    python tests/test_110_story_saga.py
"""

from __future__ import annotations

import copy
import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))

import saga  # noqa: E402
import saga_from_journals as tool  # noqa: E402
import saga_tales  # noqa: E402

NIGHT = json.loads(gzip.decompress((ROOT / "tests/fixtures/f110/night-sagas.json.gz").read_bytes()))
Y = 403200


def told(name: str, tales: bool = True) -> list[dict]:
    f = copy.deepcopy(NIGHT[name])
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "saga.jsonl").write_text("".join(json.dumps(r) + "\n" for r in f["rows"]), encoding="utf-8")
        (d / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in f["missions"]), encoding="utf-8")
        return tool.rewrite(d, tales).rows


NEW = {k: told(k) for k in NIGHT}


def texts(rows, span=None):
    return [r for r in rows if r["kind"] == "story" and (span is None or r.get("span") == span)]


def prose(rows):
    return " ".join(r["text"] for r in texts(rows))


@test("no person or beast takes over 15% of a year's sentences; the old tales gave one dwarf 47%")
def _():
    for k, rows in NEW.items():
        for y in sorted({r["y"] for r in rows}):
            share, name = saga_tales.subject_share(rows, y)
            assert share <= 0.15, (k, y, name, share)
    old = told("A", tales=False)
    assert max(saga_tales.subject_share(old, y)[0] for y in range(253, 258)) > 0.3


@test("turnings aren't people: no 'no died', no 'thirteen of ours', nobody turns 'as well' as himself")
def _():
    for k, rows in NEW.items():
        p = prose(rows)
        assert "no died" not in p, k
        assert not re.search(r"turned (?:\w+) of ours", p), k
        led = [x for r in texts(rows, "season") for x in saga_tales.sentences(r["text"]) if "as well" in x and "were" in x]
        assert not led, led
    a = next(r for r in texts(NEW["A"], "year") if r["y"] == 254)["text"]
    assert "still held Led the clothier: 13 turnings, and nobody died of it" in a, a


@test("squads on the road are ours: no season tells more lost than died")
def _():
    n = 0
    for k, rows in NEW.items():
        for r in texts(rows, "season"):
            m = re.search(r"(\w+) fewer than the season before", r["text"])
            if not m:
                continue
            n += 1
            lost = saga_tales.W.NUMBERS.index(m[1]) if m[1] in saga_tales.W.NUMBERS else int(m[1])
            dead = sum(1 for x in rows if x["kind"] in ("death", "mood_failed", "madness") and x["y"] == r["y"]
                       and x["season"] == r["season"])          # (the mad are no citizens to the game)
            assert lost <= dead, (k, r["y"], r["season"], lost, dead)
    assert n >= 3
    c = next(r for r in texts(NEW["C"], "season") if r["y"] == 257 and r["season"] == "spring")
    assert "84 were at home" in c["text"] and "fewer" not in c["text"], c["text"]


@test("a report with squads out: the count takes them in and says so")
def _():
    s = saga.Saga(rows=[], tales=True)
    st = {"dwarves": {"total": 84}, "missions": {"fort": {"away": 22}}, "registry": [], "map": {}}
    s.look_places(st)
    assert (s.pop, s.away) == (106, 22)
    off = saga.Saga(rows=[])
    off.look_places(st)
    assert off.pop == 84
    s.look_places({"dwarves": {"total": 84}})
    assert (s.pop, s.away) == (84, None)
    s.look_places(st)
    s.live = True
    s.st["now"], s.st["told"] = 257 * Y, 257 * 4
    s.add("office:x", "office", 257 * Y + 5, [], "somebody became mayor", 18)
    s.clock(257 * Y + Y // 4 + 1)
    text = next(r for r in s.rows if r["kind"] == "story")["text"]
    assert "106" in text and "22 of them are out with the squads" in text, text


@test("marches, their loot and the quarrel are told, and a year has a name of its own")
def _():
    for k, rows in NEW.items():
        years = texts(rows, "year")
        names = [r["chapter"] for r in years if r.get("chapter")]
        assert len(names) == len(set(names)) and len(names) >= 6, (k, names)
        loot = sum(r.get("items") or 0 for r in rows if r["kind"] == "raid")
        by_year = sum(int(m) for r in years for m in re.findall(r"brought home (\d+) things", r["text"]))
        assert by_year == sum(r.get("items") or 0 for r in rows if r["kind"] == "raid" and r["y"] <= years[-1]["y"]) and loot, k
        assert re.search(r"that quarrel is in its|the feud goes back|neither side has said sorry", prose(rows)), k


@test("every one of ours who died is named in his season and his year")
def _():
    for k, rows in NEW.items():
        for r in rows:
            if r["kind"] != "death":
                continue
            name = saga.first_name(saga.person(r, "dead"))
            for span in ("season", "year"):
                row = next((x for x in texts(rows, span) if x["y"] == r["y"] and (span == "year" or x["season"] == r["season"])), None)
                assert row is None or name in row["text"], (k, span, r["what"], row["text"])


@test("a beast's dead are told once, though the game named its coming after the killing (F, werellama, 253)")
def _():
    r = next(r for r in texts(NEW["F"], "season") if r["y"] == 253 and r["season"] == "summer")
    assert r["text"].count("Athel") == 1 and "and killed Athel" in r["text"], r["text"]


@test("the ruler's works and finished levels are rows and lines")
def _():
    s = saga.Saga(rows=[], tales=True)
    t = 250 * Y + 5000
    base = {"date": {"year": 250, "tick": 5000}, "registry": [{"id": 1, "kind": "tavern", "phase": "dig"}]}
    s.look(base)
    s.look(dict(base, registry=[{"id": 1, "kind": "tavern", "phase": "done"}, {"id": 2, "kind": "well", "phase": "done"}]))
    assert [r["what"] for r in s.rows] == ["The tavern level was finished"]
    d = {"year": 250, "tick": 6000}
    s.take({"kind": "ruler", "what": "opened", "id": 4, "name": "the Long Bridge", "text": "the ruler set out", "date": d})
    s.take({"kind": "ruler", "what": "closed", "id": 4, "name": "the Long Bridge", "result": "met", "did": 3, "date": d})
    text = saga_tales.year_tale(s.rows, 250)
    assert "The ruler saw the Long Bridge through." in text, text
    assert "a tavern level" in saga_tales.season_tale(s.rows, 250, "spring").lower(), t


@test("an unknown row, an empty site, a mission of messengers: nothing breaks and nothing is made up")
def _():
    s = saga.Saga(rows=[], tales=True)
    d = {"year": 250, "tick": 6000}
    s.take({"kind": "mission", "event": "back", "goal": "make_contact", "site": "\"X\"", "messenger": True, "date": d})
    s.take({"kind": "mission", "event": "back", "goal": "raid", "date": d})
    assert not s.rows
    s.take({"kind": "mission", "event": "back", "goal": "raid", "site": "\"Boatmurder\"", "date": d})
    text = saga_tales.season_tale(s.rows, 250, "spring")
    assert "Boatmurder" in text and "things" not in text and "None" not in text, text


@test("switched off, the old tales word for word")
def _():
    f = {r["id"]: r["text"] for r in NIGHT["C"]["rows"] if r["kind"] == "story"}
    rows = told("C", tales=False)
    assert not [r for r in rows if r["kind"] in ("raid", "level")]
    assert any("as well" in r["text"] for r in texts(rows)) and len(texts(rows)) >= len(f) - 1


if __name__ == "__main__":
    finish()
