"""A saga worth reading (0.110, 4.5): the season's tale and the year's chapter.

saga_words.py told every row; last night's four forts showed what that makes: 39% of
the sentences were one cursed dwarf's moons, seven turnings of one dwarf were "seven of
ours", and 22 soldiers on the road were 22 lost. Here:

    people are counted, not turnings     a curse is told when it takes somebody new or
                                         kills, and once in the year's chapter
    those on the road are ours           the count names them; a season that closed with
                                         a squad out and no number of it compares nothing
    small prey is one line               "Deduk and Goden killed eight agitated beasts"
    the wars out there are told          raids, what they brought home, and the quarrel
                                         that grows out of them
    what was built is told               halls, levels, the ruler's undertakings
    a year has a name and a chapter      no two years of one fort share the name

The rule of the house stays: a sentence says only what its rows say, and every one of
ours who died is named. No tokens. saga.py calls it while `saga_worth_on` is on;
off, saga_words.py's own tales are told, as before.
"""

from __future__ import annotations

import zlib

import saga_words as W
from saga import (SEASONS, _int, _name_key, article, cap, first_name, heroes, highlights, listed, parse, person, same, title, were, who)

SPELL = 6 * 1200              # a turned dwarf's killings this long after the turning are its own
SMALL = 40                    # a slaying under this score is small prey
OFFICE_TELL = 10
COUNTRY = {"raid": "to raid", "pillage": "to pillage", "raze": "to raze", "conquer": "to take", "steal": "to rob",
           "demand_tribute": "to ask tribute of", "tribute": "to ask tribute of"}
# (0.118) no war: a rescue was "marched against", and counted into the feud
ERRANDS = {"rescue": "to free a captive at", "recover_artifact": "to fetch an artifact from", "explore": "to see what is at", "open_trade": "to open trade with",
           "improve_trade": "to ask more trade of", "request_peace": "to offer peace to"}


def times(n: int) -> str:
    return {1: "once", 2: "twice"}.get(n, f"{W.num(n)} times")


def nth(n: int) -> str:
    w = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth",
         10: "tenth", 11: "eleventh", 12: "twelfth"}
    end = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return w.get(n, f"{n}{end}")


def people(rows: list, part: str = "dwarf") -> list[dict]:
    """The different people in these rows, in the order they come."""
    out: list[dict] = []
    for r in rows:
        p = person(r, part)
        if p and not any(same(p, q) for q in out):
            out.append(p)
    return out


class Folk:
    """Many people to ask same() of at once (a long saga asks it of every beast)."""

    def __init__(self, folk):
        self.units, self.names, self.unitless = set(), set(), set()
        for p in folk:
            name = _name_key(str(p.get("name") or ""))
            if _int(p.get("unit")):
                self.units.add(p["unit"])
            else:
                self.unitless.add(name)
            self.names.add(name)

    def __contains__(self, p: dict) -> bool:
        name = _name_key(str(p.get("name") or ""))
        if _int(p.get("unit")):
            return p["unit"] in self.units or bool(name) and name in self.unitless
        return bool(name) and name in self.names


def killers_of(rows: list) -> Folk:
    return Folk(person(x, "killer") for x in rows if x["kind"] == "death")


def _killed_in(rows: list, r: dict) -> bool:
    p = person(r, "dwarf")
    return any(x["kind"] == "death" and r["t"] <= x["t"] <= r["t"] + SPELL
               and (same(person(x, "killer"), p) or same(person(x, "dead"), p)) for x in rows)


def told_turning(rows: list, r: dict) -> bool:
    """A turning worth a sentence of its own: this dwarf's first, or one that cost a life."""
    p = person(r, "dwarf")
    first = not any(x["kind"] == "turned" and x["t"] < r["t"] and same(person(x, "dwarf"), p) for x in rows)
    return first or _killed_in(rows, r)


def without_moons(rows: list) -> list:
    """The rows, of a curse's turnings only those worth telling."""
    deaths, out, had = [r for r in rows if r["kind"] == "death"], [], []
    for r in sorted((r for r in rows if r["kind"] == "turned"), key=lambda r: r["t"]):
        p = person(r, "dwarf")
        first = not any(t < r["t"] and same(q, p) for t, q in had)
        if first:
            had.append((r["t"], p))
        elif not _killed_in(deaths, r):
            out.append(r["id"])
    dull = set(out)
    return [r for r in rows if r["id"] not in dull]


def small_prey(killers: Folk, r: dict) -> bool:
    """An animal in a temper or a nameless creature that killed none of ours."""
    if r["kind"] not in ("slaying", "killing", "other_death") or (r.get("score") or 0) >= SMALL:
        return False
    d, k = person(r, "dead"), person(r, "killer")
    if k.get("side") != "ours" or were(d.get("role") or ""):
        return False
    if parse(str(d.get("name")) + ", x")["native"] and '"' in str(d.get("name")) and not str(d.get("role")).startswith("agitated"):
        return False
    return d not in killers


def prey_line(t: W.Teller, rs: list) -> str:
    """Two or more of them, in one line, with the hands that did it."""
    by: list[list] = []
    for r in rs:
        k = person(r, "killer")
        mine = next((b for b in by if same(b[0], k)), None)
        if mine:
            mine[1] += 1
        else:
            by.append([k, 1])
    by.sort(key=lambda b: -b[1])
    kinds: list[str] = []
    for r in rs:
        role = str(person(r, "dead").get("role") or "")
        w = [x for x in role.split() if x not in ("agitated", "man", "woman")]
        if w and " ".join(w) not in kinds:
            kinds.append(" ".join(w))
    wild = all(str(person(r, "dead").get("role") or "").startswith("agitated") for r in rs)
    folk = all(str(person(r, "dead").get("role") or "").endswith(("man", "woman")) for r in rs)
    one = f"{kinds[0]} folk" if folk and len(kinds) == 1 else "beast-folk" if folk else f"{kinds[0]}s" if len(kinds) == 1 else "beasts"
    n = W.num(len(rs))
    hands = [t.who(b[0]) for b in by[:3]]
    if len(by) > 3:
        hands.append(f"{W.num(len(by) - 3)} more")
    most = f", {W.num(by[0][1])} of them {first_name(by[0][0])}'s" if len(by) > 1 and by[0][1] > 1 else ""
    what = f"{n} {'agitated ' if wild else ''}{one}"
    return t.pick("prey", [f"{cap(W._span(rs))} {listed(hands)} killed {what}{most}.",
                           f"{cap(what)} came to grief {W._span(rs)}: the work of {listed(hands)}{most}.",
                           f"{listed(hands)} dealt with {what} {W._span(rs)}{most}."])


def site_of(r: dict) -> str:
    return str(r.get("site") or "a place without a name")


def is_march(r: dict) -> bool:
    return r["kind"] == "raid" and r.get("goal") not in ERRANDS


def errand_lines(now: list) -> list[str]:
    """Squads out on no war of ours, one line a place and purpose."""
    by: dict = {}
    for r in now:
        if r["kind"] == "raid" and not is_march(r):
            by.setdefault(f"{ERRANDS[r['goal']]} {site_of(r)}", []).append(r)
    return [f"A party went out {k} and came home" if len(v) == 1 else f"{cap(times(len(v)))} a party went out {k} and came home" for k, v in by.items()]


def raid_lines(t: W.Teller, now: list, rows: list) -> list[str]:
    """The season's marches, one line a place."""
    out, sites = errand_lines(now), {}
    rows = [r for r in rows if r["kind"] != "raid" or is_march(r)]
    for r in now:
        if is_march(r):
            sites.setdefault(site_of(r), []).append(r)
    for site, rs in sites.items():
        all_ = [r for r in rows if r["kind"] == "raid" and site_of(r) == site and r["t"] <= rs[-1]["t"]]
        loot = sum(r.get("items") or 0 for r in rs)
        goal = COUNTRY.get(rs[0].get("goal"), "against")
        got = t.pick("loot", [f"with {loot} things that had been somebody else's", f"{loot} things the richer", f"with {loot} things on their backs"]) if loot else ""
        days = rs[0].get("days")
        if len(rs) > 1:
            out.append(f"Squads marched {times(len(rs))} {goal} {site}" + (f" and carried home {loot} things in all" if loot else ""))
            continue
        long = isinstance(days, (int, float)) and days > 40
        home = f"after {round(days)} days" if isinstance(days, (int, float)) and days >= 2 else "again"
        if len(all_) == 1:
            out.append(f"For the first time squads marched {goal} {site}; they were home {home}{', ' + got if got else ''}")
        elif long:
            out.append(f"The squads that had gone {goal} {site} came home at last {home}{', ' + got if got else ''}")
        else:
            carried = ", " + got.replace("their backs", "the squads' backs") if got else ""
            out.append(t.pick("raid", [
                f"A march {goal} {site} was home {home}{carried}",
                f"The squads were at {site} again" + (f"; {loot} things came back with them" if loot else " and came back with empty hands"
                                                      if rs[0].get("items") == 0 else ""),
                f"{cap(site)} saw our squads for the {nth(len(all_))} time" + (f" and is {loot} things the poorer" if loot else "")]))
    return out


def _news(t: W.Teller, now: list, span: str) -> list[str]:
    """(0.112) The kinds of saga_news.py; without a row of them nothing."""
    import saga_news
    rows = [r for r in now if r["kind"] in saga_news.KINDS]
    return getattr(saga_news, span)(t, rows) if rows else []


def works_line(t: W.Teller, now: list) -> list[str]:
    done = [r for r in now if r["kind"] == "level"]
    if not done:
        return []
    kinds: dict = {}
    for r in done:
        kinds[r.get("level") or "new"] = kinds.get(r.get("level") or "new", 0) + 1
    if t.news:
        from saga_news import level_words
        names = [level_words(k, n) for k, n in kinds.items()]
    else:
        names = [article(f"{k} level") if n == 1 else f"{W.num(n)} {k} levels" for k, n in kinds.items()]
    return [t.pick("level", [f"The picks and the masons finished {listed(names)}.", f"New under the mountain: {listed(names)}.",
                             f"{cap(listed(names))} came into use."])]


COUNT = ["{n} dwarves at the season's end{d}.", "We number {n}{d}.", "The count stands at {n}{d}."]


def _pop_row(rows: list, y: int, season: str | None) -> dict:
    n = y * 4 + SEASONS.index(season) - 1 if season else 0
    rid = f"story:{n // 4}:{SEASONS[n % 4]}" if season else f"story:{y - 1}"
    return next((r for r in rows if r["id"] == rid), {})


def pop_line(t: W.Teller, rows: list, y: int, season: str, pop, away, must: bool) -> str:
    """The count, with those on the road as ours. `away`: None nobody is out,
    -1 a squad is out and nobody counted it."""
    if not isinstance(pop, int):
        return ""
    if away == -1:
        return f"{pop} were at home when the season closed; the squads were still on the road."
    was = _pop_row(rows, y, season)
    old = was.get("pop") if was.get("whole") and was.get("away") != -1 else None
    road = f"; {away} of them are out with the squads" if isinstance(away, int) and away > 0 else ""
    if old == pop and not must and not road:
        return ""
    d = "" if not isinstance(old, int) or old == pop else (
        f", {W.num(abs(pop - old))} {'more' if pop > old else 'fewer'} than the season before")
    return t.pick("pop", COUNT).format(n=pop, d=d + road)


DOER = ("er", "or", "ist", "man", "ian", "smith", "dwarf", "wright", "herd", "cook", "ess", "monk", "mason", "surgeon", "scribe")


def legend_lines(rs: list, arts: list) -> list[str]:
    """Who became legendary, one line a skill. A mood's maker is left to the thing they made."""
    by: dict = {}
    for r in rs:
        p = person(r, "dwarf")
        if not any(same(person(a, "maker"), p) for a in arts):
            by.setdefault(str(r.get("skill") or ""), []).append(p.get("call") or "someone")
    out = []
    for skill, names in list(by.items())[:3]:
        many = len(names) > 1
        some = listed(names if len(names) < 4 else names[:2] + [f"{W.num(len(names) - 2)} more"])
        if skill.endswith(DOER):
            out.append(f"{some} became {'legendary ' + skill.replace('man', 'men') if skill.endswith('man') and many else 'legendary ' + skill + 's' if many else 'a legendary ' + skill}.")
        elif skill:
            out.append(f"{some} became {'legends' if many else 'a legend'} for {skill}.")
    return out


def bystander(r: dict) -> bool:
    """A merchant or a guest killed here by a beast: a stranger's death, no end of the beast."""
    return r["kind"] == "other_death" and person(r, "dead").get("side") == "stranger"


NEWCOMERS = ["A few more came to stay.", "New faces at the table: migrants came.", "Migrants came, with their tools and their opinions."]


def season_tale(rows: list, y: int, season: str, fort: str = "", pop=None, away=None, news: bool = False) -> str:
    """The season's story, "" when the records hold nothing of it."""
    now = [r for r in rows if r.get("y") == y and r.get("season") == season and r["kind"] != "story"]
    if not now:
        return ""
    now.sort(key=lambda r: r["t"])
    killers = killers_of(rows)
    prey = [r for r in now if small_prey(killers, r)]
    prey = prey if len(prey) > 1 else []
    skip = {r["id"] for r in prey} | {r["id"] for r in now if r["kind"] == "turned" and not told_turning(rows, r)}
    plain = [r for r in now if r["id"] not in skip]
    t = W.Teller(cast_rows(rows), fort, y * 4 + SEASONS.index(season))
    t.people, t.news = True, news
    out = W.season_lines(t, [r for r in plain if not bystander(r)])
    extra = ([prey_line(t, prey)] if prey else []) + raid_lines(t, now, rows)
    marched = bool(extra)
    built = works_line(t, now)
    arts = [r for r in plain if r["kind"] == "artifact"]
    strange = [r for r in plain if bystander(r) or r in W.strange_of(plain)]
    told = _news(t, now, "season")
    news = any(r["kind"] in ("wedding", "birth", "office", "notable", "work") for r in plain)
    blood = any(r["kind"] in ("slaying", "killing", "other_death", "death") for r in plain)
    quiet = not out and not strange and not blood and not told
    out += told
    if quiet and not arts and not news and not extra and not built:
        out.append(W.QUIET[(zlib.crc32(fort.encode()) + t.turn) % len(W.QUIET)])
    out += W._strangers(t, strange) + extra + W._artifacts(t, arts) + built
    more = quiet or len(out) < 2
    out += W._small(t, [r for r in plain if r["kind"] not in ("migrants", "legend")], more)
    if len(out) < 6:
        out += legend_lines([r for r in plain if r["kind"] == "legend"], arts)
    if more and any(r["kind"] == "migrants" for r in plain):
        out.append(t.pick("came", NEWCOMERS))
    aim = W._aim(t, plain, y, season, rows, quiet and not marched)
    if aim:
        out.append(aim)
    out.append(pop_line(t, rows, y, season, pop, away, not out))
    return " ".join(W.fix(s if s.endswith((".", "!", "?")) else s + ".") for s in out if s)


# --- the year -------------------------------------------------------------------------

def year_name(rows: list, y: int) -> str:
    """What the year is remembered by; never a name an earlier chapter has."""
    now = [r for r in rows if r.get("y") == y and r["kind"] != "story"]
    had = {r.get("chapter") for r in rows if r["kind"] == "story" and r.get("span") == "year" and (r.get("y") or 0) < y}
    before = [r for r in rows if (r.get("y") or 0) < y]
    best: list[tuple] = []

    def offer(score, name):
        best.append((score, f"the year of {name}"))
    dead = [r for r in now if r["kind"] == "death"]
    if len(dead) >= 5:
        offer(60 + len(dead), f"the {W.num(len(dead))} slabs")
    for r in now:
        k = r["kind"]
        if k == "slaying" and r["score"] >= 60:
            d = person(r, "dead")
            name = str(d.get("call") or "").replace(str(d.get("role") or "") + " ", "").replace("the ", "", 1)
            offer(r["score"], f"the {str(d.get('role') or 'beast').split(' ')[-1]}" + (f" {name}" if name else ""))
        elif k == "siege":
            offer(r["score"] + 5, "the siege")
        elif k == "turned" and not any(x["kind"] == "turned" and x.get("into") == r.get("into") for x in before):
            offer(50, f"the {r.get('into') or 'curse'}")
        elif k == "office" and r["score"] >= 30:
            offer(r["score"], f"the {str(r.get('office') or 'crown').split(' of ')[0]}")
        elif k == "work":
            offer(38, r["what"].rsplit(" was finished", 1)[0].replace("The ", "the ", 1) if r["what"].endswith("was finished") else "the great work")
        elif is_march(r) and not any(x["kind"] == "raid" and site_of(x) == site_of(r) for x in before):
            offer(34, f"the road to {site_of(r)}")
        elif k == "mood_failed":
            offer(30, f"{first_name(person(r, 'dwarf'))}'s dark mood")
        elif k == "artifact":
            offer(26, title(r))
        elif k in ("death", "ghost"):
            offer(28, f"{first_name(person(r, 'dead'))}'s {'ghost' if k == 'ghost' else 'grave'}")
        elif k == "wedding":
            offer(22, "the wedding")
        elif k in ("quirk", "era") and "no longer" not in r["what"] and "haunted" not in r["what"]:
            offer(12, "the " + r["what"].split(" (")[0].replace("The fort became ", "").replace("A new style of building began: ", "")
                  .replace("An age began: The ", "")
                  .replace("the ", "", 1))
    if any(r["kind"] in ("exile", "walled", "breach", "contact") for r in now):
        import saga_news
        for score, name in saga_news.names(now):
            offer(score, name)
    for kind, one, many in (("birth", "one birth", "births"), ("level", "one new level", "new levels")):
        n = sum(1 for r in now if r["kind"] == kind)
        if n:
            offer(8, f"the {one if n == 1 else f'{W.num(n)} {many}'}")
    for _s, name in sorted(best, key=lambda b: -b[0]):
        if name not in had:
            return name
    n = len({r.get("y") for r in rows if r["kind"] == "story" and (r.get("y") or 0) < y}) + 1
    return f"the {nth(n)} year in the book" if now else ""      # nothing in it to name it by, or every such name had


def curse_lines(t: W.Teller, now: list, rows: list, y: int) -> list[str]:
    """One line for a curse, however many moons it had."""
    kinds: dict = {}
    for r in now:
        if r["kind"] == "turned":
            kinds.setdefault(str(r.get("into") or "beast"), []).append(r)
    out = []
    for into, rs in kinds.items():
        folk, n = people(rs), len(rs)
        dead = [r for r in now if r["kind"] == "death" and r.get("thread") == f"curse:{into}" and were(person(r, "killer").get("role") or "")]
        old = [p for p in folk if any(r["kind"] == "turned" and (r.get("y") or 0) < y and same(person(r, "dwarf"), p) for r in rows)]
        names = listed([t.who(p) for p in folk[:3]]) if len(folk) <= 3 else f"{W.num(len(folk))} of ours"
        cost = f"{W.num(len(dead))} died of it" if dead else "nobody died of it"
        verb = "still held" if len(old) == len(folk) else "took"
        out.append(f"The curse of the {into} {verb} {names}: {W.num(n)} {'turning' if n == 1 else 'turnings'}, and {cost}.")
    return out


def war_lines(t: W.Teller, now: list, rows: list, y: int, out_now: bool = False) -> list[str]:
    sites: dict = {}
    rows = [r for r in rows if is_march(r)]
    for r in now:
        if is_march(r):
            sites.setdefault(site_of(r), []).append(r)
    out = [x + "." for x in errand_lines(now)]
    for site, rs in sites.items():
        known = [r for r in rows if r["kind"] == "raid" and site_of(r) == site and (r.get("y") or 0) <= y]
        loot, n, total = sum(r.get("items") or 0 for r in rs), len(rs), len(known)
        line = f"{cap(times(n))} the squads marched on {site}" + (f" and brought home {loot} things" if loot else "")
        if total > n:
            since = min(r["y"] for r in known)
            line += "; " + t.pick("feud", [f"that quarrel is in its {nth(total)} march since {since}",
                                           f"the feud goes back to {since} and has seen {W.num(total)} marches",
                                           f"{W.num(total)} marches since {since}, and neither side has said sorry"])
        out.append(line + ".")
    away = [s for s in dict.fromkeys(site_of(r) for r in rows if r["kind"] == "raid" and (r.get("y") or 0) == y - 1) if s not in sites]
    if away and sites and not out_now:                 # (0.118) "No squad came home from" read as a squad lost
        out.append(f"The book has no march on {listed(away)} this year.")
    return out


def ruler_lines(t: W.Teller, now: list) -> list[str]:
    done = [r["what"].replace("The ruler's undertaking ", "").rsplit(" was done", 1)[0] for r in now
            if r["kind"] == "work" and r["what"].startswith("The ruler's undertaking ")]
    began = len({r["id"].split(":")[1] for r in now if r["kind"] == "ruler" and ":opened:" in r["id"]})
    halls = [r["what"].rsplit(" was finished", 1)[0] for r in now if r["kind"] == "work" and r["what"].endswith(" was finished")]
    levels = sum(1 for r in now if r["kind"] == "level")
    out = []
    if halls:
        out.append(f"{listed(halls)} {'was' if len(halls) == 1 else 'were'} finished.")
    if done:
        out.append(f"The ruler saw {listed(done[:4])} through{f' and {W.num(len(done) - 4)} more' if len(done) > 4 else ''}.")
    elif began:
        out.append(f"The ruler set out on {W.num(began)} {'undertaking' if began == 1 else 'undertakings'}; none was closed as done.")
    if levels > 1:
        out.append(f"{cap(W.num(levels))} new levels were cut and furnished.")
    return out


def year_tale(rows: list, y: int, fort: str = "", pop=None, away=None) -> str:
    """The year's chapter."""
    now = sorted((r for r in rows if r.get("y") == y and r["kind"] != "story"), key=lambda r: r["t"])
    if not now:
        return ""
    t = W.Teller(rows, fort + "year", y)
    t.people = True

    def of(kind):
        return [r for r in now if r["kind"] == kind]

    def count(n, one, many):
        return f"{W.num(n)} {one if n == 1 else many}"
    killers = killers_of(rows)
    dead, arts, prey = of("death"), of("artifact"), [r for r in now if small_prey(killers, r)]
    slain = [r for r in of("slaying") if r not in prey]
    bits = [count(len(v), a, b) for v, a, b in (
        (dead, "of ours dead", "of ours dead"), (slain, "great enemy slain" if slain and slain[0]["score"] >= 60 else "enemy slain", "enemies slain"),
        (arts, "artifact made", "artifacts made"), (of("birth"), "birth", "births"), (of("wedding"), "wedding", "weddings")) if v]
    name = year_name(rows, y)
    out = [f"{y}{', ' + name if name else ''}: {listed(bits)}." if bits else
           f"{y}, {name}." if name else f"The year {y} left little in the book."]
    # the great moments: one line a story, the makers, the curse and the marches have their own
    lines, seen = [], set()
    for r in highlights(rows, y, n=12):
        th = r.get("thread") or r["id"]
        if r["score"] < 30 or r["kind"] in ("quirk", "era", "artifact", "turned", "raid", "office", "work", "exile", "walled", "breach", "heir", "contact") or r in prey or th in seen or len(lines) > 2:
            continue
        if r["kind"] == "death" and len(dead) <= 3 and person(r, "killer").get("side") == "ours" or \
                r["kind"] == "mood_failed" and any(same(person(r, "dwarf"), person(x, "dead")) for x in dead):
            continue                                     # the roll below names it; the season told it
        seen.add(th)
        lines.append(r)
    for r in sorted(lines, key=lambda r: r["t"]):
        ds = [x for x in now if x["kind"] == "death" and x["thread"] == r["thread"]]
        came = next((c["text"] for c in r.get("came") or [] if c["text"].startswith(("it had killed", "had killed"))), "")
        if r["kind"] == "death" and (r.get("thread") or "").startswith("beast:") and len(ds) > 1:
            out.append(f"{who(person(r, 'killer'))} killed {W.num(len(ds))} of ours, {W._span(ds)}.")
        else:
            keep = r["people"] and not r["what"].startswith(("The ", "A ", "An "))
            out.append(f"On {W.day(r)} {r['what'] if keep else r['what'][0].lower() + r['what'][1:]}{'; ' + came if came else ''}.")
    out += _news(t, now, "year") + curse_lines(t, now, rows, y) + war_lines(t, now, rows, y, bool(away))
    if len(prey) > 1:
        out.append(f"{cap(W.num(len(prey)))} lesser beasts fell to our axes and bolts.")
    out += ruler_lines(t, now)
    if arts:
        made = [f"{t.who(person(r, 'maker'))} made {title(r)}, {article(r.get('item') or 'thing')}" for r in arts[:3]]
        out.append("; ".join(made) + (f"; and there were {W.num(len(arts) - 3)} more" if len(arts) > 3 else "") + ".")
    for r in [r for r in of("office") if r["score"] >= OFFICE_TELL][:3]:
        out.append(f"{r['what']}.")
    pairs = [listed([t.who(p) for p in r["people"]]) for r in of("wedding")[:2]]
    if pairs:
        out.append(f"{'; '.join(pairs)} married.")
    if dead:
        out.append(t.pick("roll", ["The dead: ", "On the roll of the dead: ", "We lost "])
                   + listed([person(r, "dead").get("call") or "someone" for r in dead]) + ".")
    if isinstance(pop, int) and away != -1:
        was = _pop_row(rows, y, None)
        old = was.get("pop") if was.get("whole") and was.get("away") != -1 else None
        d = f", {W.num(abs(pop - old))} {'more' if pop > old else 'fewer'} than the year before" if isinstance(old, int) and old != pop else ""
        out.append(f"{pop} dwarves saw the year out{d}.")
    return " ".join(W.fix(s) for s in out)


# --- the book ---------------------------------------------------------------------------

def cast_rows(rows: list) -> list:
    """The rows the cast is judged by: small prey makes nobody a hero."""
    killers = killers_of(rows)
    return [r for r in rows if not small_prey(killers, r)]


def book(rows: list, fort: str) -> str:
    """saga.md: the names, the best moments, then a chapter a year."""
    from saga import story
    out = [f"# The saga of {fort}", "", "Written by the AI overseer's own records; made anew each season. No tokens.", ""]
    big = cast_rows(without_moons(rows))
    cast = heroes(big)
    import saga_known
    if cast:
        out += ["## Names to know", ""] + [f"- {saga_known.known_line(h, rows)}" for h in cast] + [""]
    top = [f"[{r['score']}] {saga_known.plain_moment(r)}" for r in saga_known.spread(highlights(big, n=30), 10)]
    if top:
        out += ["## The best moments so far", ""] + [f"- {x}" for x in top] + [""]
    names = {r["y"]: r.get("chapter") for r in rows if r["kind"] == "story" and r.get("span") == "year"}
    for y in sorted({r["y"] for r in rows if r["kind"] == "story"}):
        out += [f"## {y}{': ' + names[y] if names.get(y) else ''}", ""]
        whole = story(rows, y)
        if whole:
            out += [whole, ""]
        for s in SEASONS:
            text = story(rows, y, s)
            if text:
                out += [f"**{cap(s)}.** {text}", ""]
    return "\n".join(out).rstrip() + "\n"


# --- how it reads (tests, tools/saga_from_journals.py --measure) ---------------------------

def sentences(text: str) -> list[str]:
    import re
    return [x for x in re.split(r"(?<=[.!?])\s+", text) if x]


def subject_share(rows: list, y: int) -> tuple:
    """(the largest share of a year's sentences that name one person or beast, who): seasons and chapter."""
    import re
    text = [x for r in rows if r["kind"] == "story" and r.get("y") == y for x in sentences(r.get("text") or "")]
    folk: list[dict] = []
    for r in rows:
        if r.get("y") == y:
            folk += [p for p in r["people"] if p.get("call") and not str(p["call"]).startswith(("a ", "an ", "someone"))
                     and not any(same(p, q) for q in folk)]
    best = (0.0, "")
    for p in folk:
        n = first_name(p) if not first_name(p).startswith("the ") else str(p["call"])
        best = max(best, (sum(1 for x in text if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", x)) / max(1, len(text)), n))
    return best
