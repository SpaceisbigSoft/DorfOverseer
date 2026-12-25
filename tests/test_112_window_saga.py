"""(0.112, 4.5, 4.7) New kinds in the saga (brain/saga_news.py), one beast told once, and plainer words outside the game.

    python tests/test_112_window_saga.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import saga  # noqa: E402
import saga_tales  # noqa: E402

GONE = ('Inod Mebzuthkizest "Oarzeal", Tavern Keeper vampire has abandoned the settlement in search of a better life.')     # game2, 257


def date(month: int, day: int, y: int = 250) -> dict:
    return {"day": day, "month": saga.MONTHS[month], "season": saga.SEASONS[month // 3], "tick": (month * 28 + day - 1) * 1200 + 10, "year": y}


def fort(news: bool = True) -> saga.Saga:
    s = saga.Saga(rows=[], tales=True, news=news)
    s.st["seed"] = "f"
    for site, m in (('"Pantswordy"', 0), ('"Farhall"', 3), ('"Farhall"', 4)):
        s.take({"kind": "mission", "event": "back", "goal": "make_contact", "messenger": True, "site": site, "days": 13, "date": date(m, 24)})
    for tick in (209835, 210738):                      # the game's line twice: a save loaded back
        s.take({"kind": "event", "event": {"kind": "report", "year": 250, "tick": tick, "text": GONE, "topic": "curse", "type": "REACHED_PEAK"}})
    s.take({"kind": "siege", "what": "siege_breach", "ids": [1, 2, 3], "gates_shut": True, "tick": 250 * 403200 + 199 * 1200, "date": date(7, 5)})
    s.take({"kind": "heir", "step": "taught", "trade": "weaponsmith", "text": "the fort's weaponsmiths have an heir: Kib", "date": date(8, 5)})
    s.take({"kind": "heir", "step": "lost", "trade": "mason", "text": "the fort has no mason left", "date": date(9, 5)})
    s.add("level:1", "level", s.st["now"], [], "the suites level was finished", 9, level="suites")
    s.clock(251 * 403200 + 10)
    return s


@test("a vampire sent away, a breach, an heir, a lost trade and the peoples met are told, each once, and once in the year")
def _():
    s = fort()
    kinds = [r["kind"] for r in s.rows if r["kind"] != "story"]
    assert sorted(kinds) == ["breach", "contact", "contact", "exile", "heir", "heir", "level"], kinds
    t = {x: saga.story(s.rows, 250, x) for x in (None, *saga.SEASONS)}
    assert "Pantswordy after 13 days" in t["spring"] and "Farhall" in t["summer"], t
    assert "Inod" in t["autumn"] and "vampire" in t["autumn"] and "three enemies stood within our walls, though every gate was shut" in t["autumn"]
    assert "no mason left, and no pupil ready to follow" in t["winter"] and "rooms for the nobles" in t["winter"].lower()
    whole = t[None]
    for w in ("vampire", "within our walls", "Farhall", "no mason left"):
        assert whole.count(w) == 1, (w, whole)
    assert whole.startswith("250, the year of the enemy within the walls"), whole
    assert all(".." not in x and "  " not in x for x in t.values())


@test("switched off, none of them is a row and a level is named as before")
def _():
    s = fort(False)
    assert [r["kind"] for r in s.rows if r["kind"] != "story"] == ["level"]
    assert "suites level" in saga.story(s.rows, 250, "winter")
    from features import f_saga
    assert f_saga.FEATURE["config"]["saga_news_on"] is True


@test("one were-creature is told once: it came as 'Gospo Taramshasttol' and fell with its whole name (fort B, 256)")
def _():
    s = saga.Saga(rows=[], tales=True)
    t = 256 * 403200
    b = {"part": "beast", "name": "Gospo Taramshasttol", "call": "the weregiraffe Gospo", "role": "weregiraffe child", "side": "enemy", "known": []}
    s.add("curse:g", "curse", t + 155720, [b], "the weregiraffe Gospo came to the fort", 22, "curse:weregiraffe", tags=["curse"])
    k = {"part": "killer", "name": 'Mistêm Letmoskab "Cobaltnames"', "call": 'Mistêm "Cobaltnames"', "role": "axedwarf", "side": "ours", "unit": 1, "known": []}
    d = dict(b, part="dead", name='Gospo Taramshasttol Inspuzothla Oñir "Sellmobs"', call='the weregiraffe Gospo "Sellmobs"', unit=2)
    s.add("slaying:2", "slaying", t + 155917, [k, d], "Mistêm killed the weregiraffe Gospo", 52, "curse:weregiraffe", tags=["curse"])
    text = saga_tales.season_tale(s.rows, 256, "summer")
    assert text.count("Gospo") == 1 and "the same day" in text, text


@test("a work named 'The ...' stands in its sentence with a small letter, and an old debt is not paid 'as well'")
def _():
    s = saga.Saga(rows=[], tales=True)
    for i in range(4):
        s.add(f"work:{i}", "work", 250 * 403200 + (i + 1) * 1200, [], f"The Hall {'ABCD'[i]} was finished", 22)
    text = saga_tales.season_tale(s.rows, 250, "spring")
    assert " The Hall" not in text.replace(". The Hall", "") and "the Hall" in text, text


@test("the watch page tells a step held for nothing coming of it in plain words, without the planner's '#' and rule names")
def _():
    from thinking import hold_words
    kind, w = hold_words("held: trim gathering: # of the # plant-gathering jobs are fruit zones': nothing to cancel x6; asks again in 178 day(s), "
                         "sooner if the fort changes")
    assert kind == "hold" and "#" not in w and "trim gathering" not in w and "tried 6 times" in w and "178 days" in w, w


@test("a caption's reason ends after a word (0.111's game: '... 130 loose; fo')")
def _():
    import overseer_words
    m = SimpleNamespace(recent_actions=[{"action": {"type": "start_project", "kind": "storage"},
                                         "reason": "stockpiles full, things lying about: wood 102/102 tiles used, 130 loose; food 80/80 tiles used, 12 loose"}],
                        ext={}, culture={}, masterplan={})
    old = overseer_words.masterplan.camera_districts
    overseer_words.masterplan.camera_districts = lambda memory: []
    try:
        overseer_words._CAMERA_LEVELS.clear()
        news = overseer_words.camera_feed(m)["news"][0]
    finally:
        overseer_words.masterplan.camera_districts = old
        overseer_words._CAMERA_LEVELS.clear()
    assert len(news) <= 100 and "storage" in news and news.rstrip("…").split()[-1].strip(",;") in "stockpiles full things lying about: wood 102/102 tiles used, 130 loose", news


if __name__ == "__main__":
    sys.exit(finish())
