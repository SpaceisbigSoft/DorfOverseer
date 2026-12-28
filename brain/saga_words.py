"""The saga in prose (brain/saga.py): the season's story, the year's story and the
book, from templates. Short, dry, dwarven, and never false: a sentence says only
what its rows say, and every one of ours who died is named. No tokens.

    season_story(rows, 252, "winter", fort, pop) -> one paragraph
    year_story(rows, 252, fort, pop)             -> one paragraph
    book(rows, fort)                             -> saga.md

Variety: each kind of sentence has several wordings, taken in turn by the
season's number, so two seasons running do not sound alike; the same rows
always give the same text.
"""

from __future__ import annotations

import zlib

from saga import (SEASONS, _name_key, article, cap, first_name, heroes, highlights, listed, person, same, title, were, when, who,
                  known_for, story)

ORDER = {"beast": 1, "curse": 1, "slaying": 2, "death": 2}
NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
LINES_MAX = 8                 # threads told in a season; the rest in a closing line (the dead always named)


def num(n: int) -> str:
    return NUMBERS[n] if 0 <= n < len(NUMBERS) else str(n)


def day(r: dict) -> str:
    return r["date"].rsplit(" ", 1)[0]


class Teller:
    """The wordings of one text: each choice moves on by one, starting at the season's own place."""

    def __init__(self, rows: list, seed: str, turn: int):
        self.rows, self.turn, self.seed, self.used = rows, turn, seed, {}
        self.named: list[dict] = []
        self.news = False                     # (0.112) levels said by what they are for (saga_news.py)
        self.people = False                   # (0.110) people counted, not turnings (saga_tales.py)
        self.start = turn * 100800            # deeds from before this season make a dwarf's name

    def pick(self, slot: str, options: list) -> str:
        n = self.used.get(slot, 0)
        self.used[slot] = n + 1
        return options[(zlib.crc32(f"{self.seed}|{slot}".encode()) + self.turn + n) % len(options)]

    def who(self, p: dict, deeds: bool = False) -> str:
        """A person: in full the first time (with `deeds`, what they were known
        for before this season, closed by a comma), then by first name."""
        for q in self.named:
            if same(p, q):
                short = first_name(p)
                twins = [x for x in self.named if first_name(x) == short and not same(x, p)]
                return p.get("call") or short if twins else short
        self.named.append(p)
        if p.get("side") != "ours":
            return who(p)
        full = who(dict(p, role=p.get("was") or p.get("role")))
        old = [k for k in known_for(self.rows, p, self.start, n=6) if not k.startswith("became ")] if deeds else []
        if not old:
            return full
        words, year = old[-1].rstrip(")").rsplit(" (", 1)
        return f"{full}, who {words}{',' if ', ' in words else ''} in {year},"

    def all(self, people: list) -> str:
        return listed([self.who(p) for p in people])

    def where(self, r: dict) -> str:
        w = (r.get("place") or {}).get("in")
        return f" {w}" if w else ""


def fix(s: str) -> str:
    s = " ".join(s.split()).replace(",.", ".").replace(",,", ",").replace(",;", ";").replace(",:", ":").replace(" ,", ",")
    return cap(s)


# --- the threads ----------------------------------------------------------------------

def _threads(rows: list) -> list[list]:
    """The season's rows by story, each story's rows in time."""
    out: dict = {}
    for r in rows:
        if r["kind"] in ("story", "aim", "migrants", "caravan", "rest", "birth", "wedding", "artifact", "legend", "notable",
                         "other_death", "killing", "thief", "quirk", "era", "work", "office", "ruler", "raid", "level",
                         "exile", "walled", "breach", "heir", "contact"):
            continue
        out.setdefault(r.get("thread") or r["id"], []).append(r)
    return list(out.values())


def _span(rs: list) -> str:
    a, b = rs[0], rs[-1]
    if a["date"] == b["date"]:
        return f"on {day(a)}"
    if day(a).split()[1] == day(b).split()[1]:
        return f"between {day(a).split()[0]} and {day(b)}"
    return f"between {day(a)} and {day(b)}"


def _beast(t: Teller, rs: list) -> list[str]:
    """A beast, its dead and its end."""
    dead = [r for r in rs if r["kind"] == "death"]
    end = next((r for r in rs if r["kind"] in ("slaying", "other_death") and (not dead or same(person(r, "dead"), person(dead[0], "killer")))), None)
    seen = next((r for r in rs if r["kind"] == "beast"), None)
    b = person(dead[0], "killer") if dead else person(end, "dead") if end else person(seen, "beast")
    out = []
    if dead:
        name = t.who(b)
        mad = f", {b['state']}," if b.get("state") else ""
        names = listed([t.who(person(r, "dead")) for r in dead])
        if len(dead) == 1:
            out.append(t.pick("beast1", [
                f"{name}{mad} killed {names}{t.where(dead[0])} on {day(dead[0])}.",
                f"On {day(dead[0])} {name}{mad} killed {names}{t.where(dead[0])}.",
                f"{names} died on {day(dead[0])}{t.where(dead[0])}, killed by {name}{mad}"]).rstrip(",") + "")
        else:
            out.append(t.pick("beastn", [
                f"{name}{mad} killed {names}, {_span(dead)}.",
                f"{cap(num(len(dead)))} died to {name}{mad} {_span(dead)}: {names}.",
                f"{cap(_span(dead))} {name}{mad} killed {names}."]))
    if end:
        s = person(end, "killer")
        if not s:
            out.append(f"On {day(end)} {t.who(b)} died; nobody claims it.")
        elif s.get("side") == "ours":
            k, bb = t.who(s, True), t.who(b)
            at = "the same day" if dead and day(dead[-1]) == day(end) else f"on {day(end)}"
            before = [r for r in t.rows if r["kind"] == "death" and r["t"] < end["t"] and r not in dead
                      and same(person(r, "killer"), person(end, "dead"))]
            verb = "shot" if " shot " in end["what"] else "killed"
            out.append(f"{bb} died {at}{t.where(end)} of the wounds {k} had dealt." if "from wounds" in end["what"] else t.pick("slain", [
                f"{cap(at)} {k} {verb} {bb}{t.where(end)}.",
                f"{k} {verb} {bb} {at}{t.where(end)}.",
                f"{bb} met {k} {at}{t.where(end)}, and that was the end of it."]))
            if before:
                names = listed([person(r, "dead").get("call") for r in before])
                out.append(t.pick("paid", [f"That answers for {names}{'' if t.people and not dead else ' as well'}.", f"It had also killed {names}."]))
            elif len(dead) > 1:
                out.append(t.pick("closed", [f"That closed an account of {num(len(dead))}.", "The debt is struck from the book."]))
        elif "from wounds" in end["what"]:             # (0.119) he may be dead himself for days
            out.append(f"On {day(end)} {t.who(b)} died{t.where(end)} of the wounds {t.who(s)} had dealt.")
        else:
            out.append(f"On {day(end)} {t.who(s)} killed {t.who(b)}{t.where(end)}. "
                       + t.pick("others", ["The last blow was not ours.", "It saved us a blow."]))
    elif dead:
        out.append(t.pick("unpaid", ["Nobody has answered it for that yet.", "That account stays open.",
                                     "When the season closed it had not been killed."]))
    elif seen:
        name = t.who(b)
        out.append(t.pick("seen", [f"{name} was seen{t.where(seen)} on {day(seen)}.",
                                   f"On {day(seen)} {name} first came into the book, seen{t.where(seen)}.",
                                   f"Word came on {day(seen)} of {name}{t.where(seen)}."]))
    return out


def _longer(a: dict, b: dict) -> bool:
    """(0.112) One name and more of it: "Gospo Taramshasttol" came, and "Gospo Taramshasttol Inspuzothla Oñir" was
    killed: one were-creature, told as two."""
    x, y = sorted((_name_key(str(p.get("name"))) for p in (a, b)), key=len)
    return " " in x and y.startswith(x + " ")


def _curse(t: Teller, rs: list, full: list) -> list[str]:
    """A were-creature and what came of it, one dwarf at a time (`full`: the season's whole curse)."""
    out, done = [], set()
    into = (rs[0].get("thread") or "").split(":", 1)[-1]

    def mark(r):
        done.add(r["id"])
    # (0.110) the game's word of a coming can stand after the killing: the beast first, or its dead are told three times
    for r in sorted(rs, key=lambda r: r["kind"] not in ("curse", "slaying")) if t.people else rs:
        if r["id"] in done:
            continue
        mark(r)
        if r["kind"] in ("curse", "slaying"):
            b = person(r, "beast") or person(r, "dead")
            one = (lambda q: same(q, b) or _longer(q, b)) if t.people else (lambda q: same(q, b))
            end = r if r["kind"] == "slaying" else next((x for x in rs if x["kind"] == "slaying" and one(person(x, "dead"))), None)
            dead = [x for x in rs if x["kind"] == "death" and one(person(x, "killer"))]
            come = next((x for x in rs if x["kind"] == "curse" and one(person(x, "beast"))), None)
            called = [x for x in rs if x["kind"] == "curse" and one(person(x, "beast"))]
            if end:
                b = person(end, "dead")
            if come is None or (end and end["t"] < come["t"]):     # the game's word can come after the kill
                come = min((x for x in dead + [end] if x), key=lambda x: x["t"])
            line = f"{t.who(b)} came on {day(come)}"
            if dead:
                line += f"{' and' if t.people and not end else ','} killed {listed([t.who(person(x, 'dead')) for x in dead])}"
            for x in dead + [x for x in (end,) if x] + called:
                mark(x)
            if end:
                same_day = day(end) == day(come)
                k = t.who(person(end, "killer"), True)
                line += t.pick("wereend", [f"{',' if dead else ''} and was killed by {k}{' the same day' if same_day else ' on ' + day(end)}",
                                           f"; {k} killed it {'the same day' if same_day else 'on ' + day(end)}"])
            out.append(line + ".")
        elif r["kind"] == "turned":
            p = person(r, "dwarf")
            others = [x for x in rs if x["kind"] == "turned" and x is not r and x["id"] not in done and day(x) == day(r)]
            for x in others:
                mark(x)
            all_ = [r] + others
            names = listed([t.who(person(x, "dwarf")) for x in all_])
            also = " as well" if any(x["kind"] == "turned" and x["t"] < r["t"] and not (
                t.people and same(person(x, "dwarf"), person(r, "dwarf"))) for x in full) else ""
            each = article(into) if len(all_) == 1 else into + "s"
            out.append(t.pick("turned", [f"On {day(r)} {names} turned into {each}{also}.",
                                         f"{names} turned into {each}{also} on {day(r)}.",
                                         f"{'Then, on' if also else 'On'} {day(r)}{',' if also else ''} {names} became {each}{also}."]))
            for x in all_:
                q = person(x, "dwarf")
                hits = [y for y in rs if y["kind"] == "death" and same(person(y, "killer"), q) and y["t"] >= x["t"]]
                end = next((y for y in rs if y["kind"] == "death" and same(person(y, "dead"), q) and y["t"] >= x["t"]), None)
                out += _spree(t, q, hits, end)
                for y in hits + [z for z in (end,) if z]:
                    mark(y)
        elif r["kind"] == "death":
            hits = [r] if were(person(r, "killer").get("role") or "") else []
            if hits:
                out += _spree(t, person(r, "killer"), hits, None)
            else:
                out += _spree(t, person(r, "dead"), [], r)
    turned = [r for r in full if r["kind"] == "turned"]
    if full[-1] in rs and len(turned) >= 2 and not (t.people and all(same(person(r, "dwarf"), person(turned[0], "dwarf")) for r in turned)):
        out.append(t.pick("curse", ["Who bit whom, nobody wrote down.", "The moon keeps its own rolls.",
                                    "The curse does not ask what a dwarf's trade is."]))
    return out


def _spree(t: Teller, q: dict, hits: list, end: dict | None) -> list[str]:
    """What a turned dwarf did, and how it ended."""
    line = t.who(q)
    if hits:
        line += f" killed {listed([t.who(person(y, 'dead')) for y in hits])}"
    if end:
        k = person(end, "killer")
        if "old wound" in end["what"] or "from wounds" in end["what"]:
            line += f"{' and' if hits else ''} bled to death from wounds {t.who(k)} had dealt" if k else " died of old wounds"
        elif k:
            by = t.who(k, True)
            still = ", still turned," if not hits and were(end["people"][0].get("role") or "") else ""
            line = f"{line}; {by} put an end to it" if hits else f"{by} killed {line}{still}"
            if day(end) and not hits:
                line += f" on {day(end)}"
        else:
            line += f"{' and' if hits else ''} died on {day(end)}"
    return [line + "."] if hits or end else []


def _life(t: Teller, rs: list) -> list[str]:
    """One dwarf's own misfortune: a failed mood, madness, an end, a ghost."""
    out = []
    mood = next((r for r in rs if r["kind"] == "mood_failed"), None)
    mad = next((r for r in rs if r["kind"] == "madness"), None)
    end = next((r for r in rs if r["kind"] == "death"), None)
    ghost = next((r for r in rs if r["kind"] == "ghost"), None)
    if mood:
        p = person(mood, "dwarf")
        out.append(f"{t.who(p, True)} was taken by a strange mood on {str(mood.get('began')).rsplit(' ', 1)[0]} and never "
                   f"finished the work; " + (f"on {day(mood)} the dwarf {mood['how']}." if mood.get("how") else "death came first."))
    elif mad:
        out.append(f"{t.who(person(mad, 'dwarf'), True)} {mad.get('how')} on {day(mad)}.")
    if end:
        p, k = person(end, "dead"), person(end, "killer")
        name = t.who(p, True)
        why = next((c["text"] for c in end.get("came") or [] if c["text"].startswith("cut off")), "")
        if k and "from wounds" not in end["what"]:
            a = t.who(k, True)
            if k.get("state"):
                a = f"{a.rstrip(',')}, {k['state']},"
            mads = " " + t.pick("mercy", ["There was no talking to the dwarf by then.", "Berserk is berserk."]) \
                if "mad" in (end.get("tags") or []) and "berserk" in str((mad or mood or {}).get("how")) else ""
            out.append(t.pick("own", [f"{a} killed {name} on {day(end)}{t.where(end)}.",
                                      f"On {day(end)} {name} was killed by {a}{t.where(end)}."]).replace(",.", ".") + mads)
        else:
            what = end["what"].split(p.get("role") or "\0", 1)[-1].strip() if p.get("role") else "died"
            out.append(t.pick("end", [f"{name} {what} on {day(end)}{t.where(end)}{', ' + why if why else ''}.",
                                      f"On {day(end)} {name} {what}{t.where(end)}{', ' + why if why else ''}."]))
    if ghost and ghost["thread"] and (not end or ghost["t"] >= end["t"]):
        p = person(ghost, "dead")
        name = t.who(p)
        out.append(t.pick("ghost", [f"{name} was seen on {day(ghost)}, dead and walking.",
                                    f"On {day(ghost)} the ghost of {name} was about.",
                                    f"The ghost of {name} was seen on {day(ghost)}."]))
    return out


def _strangers(t: Teller, rs: list) -> list[str]:
    """Guests and passers-by who died here."""
    if not rs:
        return []
    ours = [r for r in rs if person(r, "killer").get("side") == "ours"]
    names = [person(r, "dead").get("call") for r in rs]
    if len(rs) == 1:
        return [f"{rs[0]['what']} on {day(rs[0])}."]
    line = f"{cap(num(len(rs)))} strangers died here {_span(rs)}: {listed(names)}."
    if ours:
        by: dict = {}
        for r in ours:
            by.setdefault(person(r, "killer").get("call"), []).append(r)
        ks = [f"{t.who(person(v[0], 'killer'), v[0]['t']).rstrip(',')} killed {num(len(v)) if len(v) > 1 else 'one'} of them"
              for v in by.values()]
        line += f" {cap(listed(ks))}."
    return [line]


def _artifacts(t: Teller, rs: list) -> list[str]:
    out = []
    for r in rs[:3]:
        p = person(r, "maker")
        name, thing = title(r), article(r.get("item") or "thing")
        to = str(r.get("given") or "")
        gift = f" and {to.replace('offered to', 'offered it to')}" if to.startswith("offered") else (
            ", kept for the family" if "heirloom" in to else "")
        m = t.who(p, True)
        out.append(t.pick("made", [f"{m} made {name}, {thing}{',' if gift.startswith(' and') else ''}{gift}.",
                                   f"On {day(r)} {m} finished {thing} and called it {name}"
                                   f"{'; ' + to.replace('kept as a family heirloom', 'it stays in the family') + '' if to and len(to) < 60 else ''}.",
                                   f"{name}, {thing}, is the work of {m}, finished on {day(r)}.",
                                   f"The mood that took {m} ended on {day(r)} in {name}, {thing}."]))
    if len(rs) > 3:
        out.append(f"{cap(num(len(rs) - 3))} more artifacts were made.")
    return out


def _small(t: Teller, rows: list, quiet: bool) -> list[str]:
    """What a season has besides its dramas."""
    out = []
    for r in rows:
        if r["kind"] in ("wedding", "birth", "office", "notable", "work"):
            if r["kind"] == "birth":
                p = t.who(person(r, "mother"))
                c = r.get("child") or "a child"
                out.append(t.pick("birth", [f"{p} bore {article(c) if c in ('boy', 'girl') else c} on {day(r)}.",
                                            f"A {c} was born to {p} on {day(r)}." if c in ("boy", "girl")
                                            else f"{p} bore {c} on {day(r)}."]))
            elif r["kind"] == "work":
                what = r["what"]
                out.append(t.pick("work", [f"{what} on {day(r)}.", f"On {day(r)} {what[:1].lower() + what[1:] if what.startswith('The ') else what}."]))
            else:
                out.append(f"{r['what']}." if r["kind"] == "office" else f"{r['what']} on {day(r)}.")
    if quiet:
        for r in [r for r in rows if r["kind"] in ("thief", "era", "quirk", "legend")][:2]:
            what = r["what"].split(" (")[0].replace("The fort became ", "The fort earned a quirk: ").replace(
                "The fort is no longer ", "The fort lost a quirk: ")
            out.append(f"{what}." if r["kind"] in ("era", "quirk") else f"{r['what']} on {day(r)}.")
        came = [r for r in rows if r["kind"] == "caravan"]
        mig = [r for r in rows if r["kind"] == "migrants"]
        if came:
            out.append(f"{came[0]['what']}." if len(came) == 1 else f"{num(len(came))} caravans came.")
        if mig:
            out.append("A few more came to stay." if len(mig) == 1 and mig[0]["what"].startswith("Migrants") else
                       "One more came to stay." if len(mig) == 1 else "New hands came more than once.")
    return out


def _aim(t: Teller, rows: list, y: int, season: str, all_rows: list, quiet: bool) -> str:
    a = next((r for r in rows if r["kind"] == "aim"), None)
    if not a:
        return ""
    before = [r for r in all_rows if r["kind"] == "aim" and r["t"] < a["t"]]
    if before and before[-1].get("choice") == a.get("choice"):
        return ""
    return f"{cap(a['what'])}."


QUIET = ["A quiet season. The records know of nobody killed and nothing slain.", "Nothing died that anyone wrote down.",
         "No blood in the book this season.", "The book is nearly empty for this one, which is how a mason likes it.",
         "A season of plain work.", "The roll of the dead grew no longer.", "There is little to tell of it.",
         "No name was added to the slabs.", "The scribe had an easy season."]


def _pop_before(rows: list, y: int, season: str) -> int | None:
    """The count told at the end of the season before."""
    n = y * 4 + SEASONS.index(season) - 1
    r = next((r for r in rows if r["id"] == f"story:{n // 4}:{SEASONS[n % 4]}"), None)
    v = None if (r or {}).get("whole") else (r or {}).get("pop")      # (0.110) counted another way: nothing to compare
    return v if isinstance(v, int) else None


def strange_of(now: list) -> list:
    """The strangers who died here, no part of a beast's story."""
    return [r for r in now if r["kind"] == "killing" or r["kind"] == "other_death"
            and not (r.get("thread") or "").startswith("beast:")]


def season_lines(t: Teller, now: list) -> list[str]:
    """The season's threads, told in time: beasts, curses, sieges, lives."""
    strange = strange_of(now)
    threads = _threads(now)
    for r in [r for r in now if r["kind"] == "other_death" and r not in strange]:
        th = next((x for x in threads if x[0].get("thread") == r.get("thread")), None)
        th.append(r) if th else threads.append([r])
    parts: list[tuple] = []
    for rs in threads:
        rs.sort(key=lambda r: r["t"])
        w = max(r["score"] for r in rs) + 3 * len(rs)
        chunk = [rs[0]]
        for r in rs[1:]:                       # a curse goes by moons: each told in its place
            if (rs[0].get("thread") or "").startswith("curse:") and r["t"] - chunk[-1]["t"] > 10 * 1200:
                parts.append((w, chunk[0]["t"], chunk, rs))
                chunk = []
            chunk.append(r)
        parts.append((w, chunk[0]["t"], chunk, rs))
    # every one of ours who died is told, whatever else has to go
    must = [p for p in parts if any(r["kind"] == "death" for r in p[2])]
    rest = sorted((p for p in parts if p not in must), key=lambda p: -p[0])[:max(0, LINES_MAX - len(must))]
    seen_only = [p for p in rest if all(r["kind"] == "beast" for r in p[2])]
    if len(must) + len(rest) > 4:
        rest = [p for p in rest if p not in seen_only]
    out: list[str] = []
    for _w, _t, rs, full in sorted(must + rest, key=lambda p: p[1]):
        th = rs[0].get("thread") or ""
        if rs[0]["kind"] == "siege":
            out.append(f"{rs[0]['what']} on {day(rs[0])}.")
        elif th.startswith("curse:"):
            out += _curse(t, rs, full)
        elif th.startswith("beast:"):
            out += _beast(t, rs)
        else:
            out += _life(t, rs)
    return out


def season_story(rows: list, y: int, season: str, fort: str = "", pop: int | None = None) -> str:
    """The season's story, "" when the records hold nothing of it."""
    now = [r for r in rows if r.get("y") == y and r.get("season") == season and r["kind"] != "story"]
    if not now:
        return ""
    now.sort(key=lambda r: r["t"])
    t = Teller(rows, fort, y * 4 + SEASONS.index(season))
    strange = strange_of(now)
    arts = [r for r in now if r["kind"] == "artifact"]
    out = season_lines(t, now)
    blood = any(r["kind"] in ("slaying", "killing", "other_death", "death") for r in now)
    quiet = not out and not strange and not blood
    # (0.108.1) said only when there is nothing better to say: it stood before every second season's own news
    if quiet and not arts and not any(r["kind"] in ("wedding", "birth", "office", "notable", "work") for r in now):
        out.append(QUIET[(zlib.crc32(fort.encode()) + t.turn) % len(QUIET)])
    out += _strangers(t, strange)
    out += _artifacts(t, arts)
    out += _small(t, now, quiet or len(out) < 2)
    aim = _aim(t, now, y, season, rows, quiet)
    if aim:
        out.append(aim)
    if pop is not None:
        was = _pop_before(rows, y, season)
        if was != pop or not out:                     # the same count again is no news
            d = "" if was is None or was == pop else f", {num(abs(pop - was))} {'more' if pop > was else 'fewer'} than the season before"
            out.append(t.pick("pop", [f"{pop} dwarves at the season's end{d}.", f"We number {pop}{d}.", f"The count stands at {pop}{d}."]))
    return " ".join(fix(s if s.endswith((".", "!", "?")) else s + ".") for s in out)


def year_story(rows: list, y: int, fort: str = "", pop: int | None = None) -> str:
    now = sorted((r for r in rows if r.get("y") == y and r["kind"] != "story"), key=lambda r: r["t"])
    if not now:
        return ""
    t = Teller(rows, fort + "year", y)
    dead = [r for r in now if r["kind"] == "death"]
    slain = [r for r in now if r["kind"] == "slaying"]
    arts = [r for r in now if r["kind"] == "artifact"]
    born = [r for r in now if r["kind"] == "birth"]
    wed = [r for r in now if r["kind"] == "wedding"]

    def count(n, one, many):
        return f"{num(n)} {one if n == 1 else many}"
    bits = [count(len(dead), "dead", "dead")] if dead else []
    bits += [count(len(slain), "enemy slain", "enemies slain")] if slain else []
    bits += [count(len(arts), "artifact made", "artifacts made")] if arts else []
    bits += [count(len(born), "birth", "births")] if born else []
    bits += [count(len(wed), "wedding", "weddings")] if wed else []
    out = [f"The year {y}: {listed(bits)}." if bits else f"The year {y} left little in the book."]
    top = [r for r in highlights(rows, y, n=9) if r["score"] >= 30 and r["kind"] not in ("quirk", "era")]
    if any(r["kind"] != "artifact" for r in top):        # (0.108.1) the makers are named below, with what they made
        top = [r for r in top if r["kind"] != "artifact"]
    else:
        top = []
    told = {p.get("name") for r in top[:3] for p in r["people"]}
    seen, lines = set(), []
    for r in top:
        th = r.get("thread") or r["id"]
        if th in seen or len(lines) >= 3:
            continue
        seen.add(th)
        lines.append(r)
    for r in sorted(lines, key=lambda r: r["t"]):
        came = next((c["text"] for c in r.get("came") or [] if c["text"].startswith(("it had killed", "had killed"))), "")
        n = sum(1 for x in now if x["kind"] == "turned" and x.get("thread") == r.get("thread"))
        tail = f"; {came}" if came else ""
        if r["kind"] in ("turned", "death", "slaying") and n >= 2:
            c = (r.get("thread") or "").split(":", 1)[-1]
            d = sum(1 for x in now if x["kind"] == "death" and x.get("thread") == r.get("thread"))
            out.append(f"The curse of the {c} turned {num(n)} of ours, and {num(d)} died by it.")
        elif r["kind"] == "death" and (r.get("thread") or "").startswith("beast:") and sum(
                1 for x in now if x["kind"] == "death" and x["thread"] == r["thread"]) > 1:
            d = [x for x in now if x["kind"] == "death" and x["thread"] == r["thread"]]
            out.append(f"{who(person(r, 'killer'))} killed {num(len(d))} of ours, {_span(d)}.")
        else:
            out.append(f"On {day(r)} {r['what'] if r['people'] and not r['what'].startswith(('The ', 'A ', 'An ')) else r['what'][0].lower() + r['what'][1:]}{tail}.")
    cast = [h for h in heroes([r for r in now], n=3) if h["score"] >= 30]
    if cast:
        def why(h):
            made = next((d.rsplit(" (", 1)[0] for d in h["deeds"] if d.startswith("made ")), "")
            return f", who {made}" if made and h["name"] not in told else ""
        names = [who(h) + why(h) + ("" if h["alive"] else ", now dead") for h in cast]
        out.append(t.pick("heroes", ["To be remembered: ", "The names of the year: ", "The year belonged to "]) + "; ".join(names) + ".")
    if dead:
        out.append(t.pick("roll", ["The dead: ", "Carved this year: ", "We lost "]).replace("Carved this year: ", "On the roll of the dead: ")
                   + listed([person(r, "dead").get("call") or "someone" for r in dead]) + ".")
    if pop is not None:
        out.append(f"{pop} dwarves saw the year out.")
    return " ".join(fix(s) for s in out)


# --- the book and the lists --------------------------------------------------------------

def moment(r: dict) -> str:
    """A row as a line of a list: '22 Moonstone 252: ...; it had killed ...'."""
    came = [c["text"] for c in r.get("came") or []][:2]
    return f"{r['date']}: {r['what']}" + (f" ({'; '.join(came)})" if came else "")


def highlight_lines(rows: list, year=None, season=None, n: int = 5) -> list[str]:
    return [f"[{r['score']}] {moment(r)}" for r in highlights(rows, year, season, n)]


def book(rows: list, fort: str) -> str:
    out = [f"# The saga of {fort}", "", "Written by the AI overseer's own records; made anew each season. No tokens.", ""]
    cast = heroes(rows)
    if cast:
        out += ["## Names to know", ""] + [f"- {h['line']}" for h in cast] + [""]
    top = highlight_lines(rows, n=10)
    if top:
        out += ["## The best moments so far", ""] + [f"- {x}" for x in top] + [""]
    years = sorted({r["y"] for r in rows if r["kind"] == "story"})
    for y in years:
        out += [f"## The year {y}", ""]
        whole = story(rows, y)
        if whole:
            out += [whole, ""]
        for s in SEASONS:
            text = story(rows, y, s)
            if text:
                out += [f"**{cap(s)}.** {text}", ""]
    return "\n".join(out).rstrip() + "\n"
