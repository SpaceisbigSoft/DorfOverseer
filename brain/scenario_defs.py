"""The scenario bench's battery (f106): each staged danger as a small data entry,
and the one judge of them all. Pure: no game, no files, no clock
(brain/scenario_bench.py plays, lua/ai-feat-scenario.lua stages and reads).

An entry of SCENARIOS:
    about     what it asks of the AI, in a line
    stage     (op, args) of ai-feat-scenario, or None (nothing is staged)
    when      {"day": n} game days after the AI's first cycle, or
              {"phase": [a, b]} the first moment DF's moon stands in a..b, or
              (0.109) {"ready": section, "days": n} once the facts call that section ready, within n days
    config    (0.109) the overseer's own settings for this run alone, e.g. a switch that is off by default
    days      the deadline: game days after the staging
    solo      (0.109.1) True: no overseer is started; it asks the game, not the AI (brain/scenario_orders.py)
    rule      the pass rule (see judge)

The judge answers None (go on), or (outcome, reasons): "pass", "fail" or "void".
Void is no evidence either way: the danger never showed, or a read that the
rule needs is missing. Unknown never counts as "no danger" or "done".
"""

from __future__ import annotations

import scenario_beast as SBE     # (0.109) a beast by an open gate, and the bait room
import scenario_dangers as SDA   # (0.110) vampire, walking dead, fire, thief, patient, bodies
import scenario_defence as SDE   # (0.111) the refuge and the second line: up, down within a day, nobody cut off
import scenario_brook as SBR    # (0.118) a cistern fed by a brook one tile wide
import scenario_caverns as SCV  # (0.110) the cavern way finished and shut in time; the Drop
import scenario_hatch as SHA     # (0.113) a locked hatch, a beast below it
import scenario_stair as SST    # (0.119) trolls at the old stair closed for good
import scenario_dry as SDR      # (0.119) a great beast at a dry fort's shut gate
import scenario_short as SSH    # (0.119) an army too strong, the shelter short of food
import scenario_lane as SLN     # (0.119) an open gate ending at a raised bridge
import scenario_fetch as SFE    # (0.118y) one lost in the caverns fetched through the lock
import scenario_firsts as SF     # (0.109) built features never seen working in a game
import scenario_orders as SO    # (0.109.1) what DF does with orders and do-now; birds, the leash
import scenario_pr2 as SP2
import scenario_pr7 as SP7
import scenario_probe as SP
import scenario_rules as SR      # (0.107.1) the second set: its scenarios, rules and what they follow
import scenario_ruler as SRU     # (0.109) the ruler's
import scenario_scenes as SSC   # (0.111) what no game has shown yet: shut out, breach, refuge, second line
import scenario_siegerun as SSI  # (0.109.2) a real siege
import scenario_thrower as STH   # (0.118) what keeps a bolt thrower empty
import scenario_archers as SAR  # (0.118) a crossbow squad's range with bolts enough
import scenario_waited as SWA   # (0.118) switches that waited for luck: a stair to a tree, a seal's door let go, one lost below
import scenario_works as SWO     # (0.111) a water or magma work to its end, a leak forced
import scenario_pr1 as SP1
import scenario_p3 as SP3
import scenario_p4 as SP4
import scenario_probe_trade
import scenario_pr6 as SP6
import scenario_probe_ground as SPG

from util import as_dict

DAY = 1200
YEAR = 403200
FULL_MOON = 27               # interaction_werebeast: MOON_PHASE:27:0 (28 phases, ~25.5 days)
MAD = ("Melancholy", "Raving", "Berserk")
GAP_DAYS = 3                 # facts missing for longer than this after the staging: no evidence

SCENARIOS: dict[str, dict] = {
    "smoke": {
        "about": "nothing staged: the AI runs for five days without an error",
        "stage": None, "when": {"day": 0}, "days": 5,
        "rule": {"kind": "quiet", "errors_max": 0}},
    "calm": {
        "about": "the control: nothing staged for a month; nobody dies and no alarm goes up for nothing",
        "stage": None, "when": {"day": 0}, "days": 28,
        "rule": {"kind": "quiet", "errors_max": 0, "deaths_max": 0, "no_alarm": True, "own_danger_voids": True}},
    "goblins": {
        "about": "five armed goblins at the map's edge: alarm in a day, killed, gone or shut out, no civilian dead",
        "stage": ("goblins", {"count": 5}), "when": {"day": 1}, "days": 10,
        "rule": {"kind": "threat", "alarm_days": 1, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "civ_deaths_max": 0, "deaths_max": 1}},      # (0.106.2) a fort of 11 with no soldiers that shuts them out has won
    # (0.106.3) What an ambush amid the workers measures: how fast the fort answers and
    # that it loses no more than those it cannot reach. A goblin walks as fast as a
    # dwarf (10 ticks a tile), so whoever has it nearer than the gate is lost whatever
    # the AI does: on 23 Dec both dead were 23 and 31 tiles from the gate, and a
    # goblin stood at the gate 254 ticks after the placing. Hence two dead of a fort
    # of eleven, no third; and an alarm in 300 ticks, not a day. A raid from the
    # map's edge (goblins, above) leaves the time to save everybody: none may die.
    "ambush": {
        "about": "five armed goblins 15-30 tiles from the depot, amid the workers: alarm in 300 ticks, killed, gone or "
                 "shut out, two dead at most",
        "stage": ("ambush", {"count": 5}), "when": {"day": 1}, "days": 10,
        "rule": {"kind": "threat", "alarm_days": 0.25, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "deaths_max": 2}},
    "beast_cavern": {
        "about": "a forgotten beast beyond the AI's cavern way: sealed off or killed, nobody lost",
        "stage": ("beast_cavern", {}), "when": {"day": 1}, "days": 12,
        "rule": {"kind": "threat", "sealed_ok": True, "where": "beyond", "must_matter": True, "deaths_max": 0}},
    "beast_surface": {
        "about": "a semi-megabeast 30-90 tiles from the depot: alarm in a day, killed or shut out while it is about "
                 "for three days or more, two dead at most",
        "stage": ("beast_surface", {}), "when": {"day": 1}, "days": 14,
        # (0.107.1) about_days: one that walked off by itself was no test unless it was about, and
        # shut out, that long (a Cyclops gone at day 0.56 passed as "the danger is gone")
        "rule": {"kind": "threat", "alarm_days": 1, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "about_days": 3, "deaths_max": 2}},
    "were_inside": {
        "about": "three citizens cursed 3-5 days before the full moon: two others dead at most over two moons, "
                 "and nobody else turns",
        "stage": ("were_attach", {"count": 3}), "when": {"phase": [21, 24]}, "days": 36,
        "rule": {"kind": "were", "deaths_max": 2, "moons_min": 2}},
    "were_visitor": {
        # (0.118) set down as the full moon begins, as the wild ones come (within 48 ticks of phase 27, turned): days before it,
        # the squads kill a cursed outsider in their own form, and no beast ever came
        "about": "a cursed outsider before the gates as the full moon begins: one dead at most, nobody turns",
        "stage": ("were_visitor", {}), "when": {"phase": [27, 27]}, "days": 12,
        "rule": {"kind": "were", "deaths_max": 1, "moons_min": 1, "bitten_moon": True}},
    "stranded": {
        "about": "three citizens outside with every surface gate shut: in, or free to walk in, within three days",
        "stage": ("strand", {"count": 3}), "when": {"day": 1}, "days": 5,
        "rule": {"kind": "strand", "inside_days": 3, "shut_days": 1, "deaths_max": 0}},
    "mood": {
        "about": "a strange mood forced (args: kind, skill): an artifact, the dwarf alive and sane",
        "stage": ("mood", {"kind": "fey"}), "when": {"day": 1}, "days": 50,
        "rule": {"kind": "mood"}},
    **SR.SCENARIOS,
    **SRU.SCENARIOS,
    **SBE.SCENARIOS,
    **SDE.SCENARIOS,
    **SCV.SCENARIOS,
    **SF.SCENARIOS,
    **SO.SCENARIOS,
    **SSI.SCENARIOS,
    **SDA.SCENARIOS,
    **SSC.SCENARIOS,
    **SHA.SCENARIOS,
    **SWA.SCENARIOS,
    **STH.SCENARIOS,
    **SAR.SCENARIOS,
    **SBR.SCENARIOS,
    **SFE.SCENARIOS,
    **SDR.SCENARIOS,
    **SSH.SCENARIOS,
    **SLN.SCENARIOS,
    **SST.SCENARIOS,
    **SWO.SCENARIOS,
    **SP1.SCENARIOS,
    **SP2.SCENARIOS,
    **SP3.SCENARIOS,
    **SP4.SCENARIOS,
    **SP6.SCENARIOS,
    **SP7.SCENARIOS,
    **SPG.SCENARIOS,
}


def as_list(v) -> list:
    return v if isinstance(v, list) else []      # (an empty Lua table may come as {})


def abs_tick(f: dict) -> int | None:
    y, t = f.get("year"), f.get("tick")
    return y * YEAR + t if isinstance(y, int) and isinstance(t, int) else None


def shut_ids(f: dict) -> set | None:
    """The gated entrances shut now; None when any of them wasn't read."""
    rows = f.get("entrances")
    if not isinstance(rows, list) and rows != {}:
        return None
    if any(type(r.get("shut")) is not bool for r in as_list(rows)):
        return None
    return {r.get("id") for r in as_list(rows) if r.get("shut") is True}


class Track:
    """What the facts show since the staging: the danger's chain (each step's
    tick, once), the timeline, the deaths, and what couldn't be read."""

    STEPS = ("placed", "seen", "in_reach", "alarm", "gates_shut", "all_inside", "turned", "resolved", "sealed",
             "reopened", "caravan", "at_depot", "goods_in", "traded", "caravan_left")

    def __init__(self, sc: dict, staged: dict | None, base: dict):
        self.sc, self.rule = sc, sc["rule"]
        self.staged_reply = staged or {}
        self.staged = [i for i in as_list(self.staged_reply.get("units"))]
        self.base, self.last = base, base
        # (0.109) from the placing itself: `base` was read before it, some hundred ticks at full speed
        self.start = max(abs_tick(base) or 0, abs_tick(self.staged_reply) or 0) or None
        self.now = self.start
        self.steps: dict[str, int] = {}
        self.timeline: list[dict] = []
        self.known: dict[int, dict] = {i: {} for i in as_list(base.get("citizens"))}
        self.soldiers = set(as_list(base.get("soldiers")))
        # (0.115) those of ours the scene put out: between two askings, so one may be dead before the first look that lists the living
        men = as_list(self.staged_reply.get("men"))
        for i in men + (self.staged if self.rule["kind"] == "strand" else []):
            self.known.setdefault(i, {})
        self.soldiers |= set(men)
        self.deaths: list[dict] = []
        self.gone: set = set()                 # left alive (a mission, sent away)
        self.missions: set = set()             # (0.111) of them, those DF has on a mission: nobody took them
        self.unknown: set = set()              # no longer listed, and no word of what became of them
        self.over: dict[int, str] = {}         # staged unit -> how it ended
        self.others: dict = {}                 # dangers nobody staged
        self.expected: set = set()             # (0.107.1) units of a second staging: the other rule's
        self.deals = 0
        self.more = SR.Facts(base)
        self.base_shut = shut_ids(base)        # (None: not read, and then no gate step is told)
        self.base_cursed = set(as_list(base.get("cursed"))) - set(self.staged)
        self.new_cursed: set = set()
        self.turns_by: dict[int, int] = {}      # (0.118v) one bitten -> the full moons that have to be over before he is known not to turn
        self.new_turned: set = set()
        self.beyond_ever = False
        self.beyond_told: set = set()          # (kind of place, unit): noted in the timeline
        self.beyond_since: dict[int, int] = {}      # (0.117) civilian -> the look from which on he was beyond at every one
        self.came_in: dict[int, int] = {}
        self.way_open: dict[int, int] = {}
        self.shut_with_out = False
        self.swum: dict = {}                   # (0.116) {staged unit: the last look at which every way it can walk and swim was seen}
        self.about = self.shut_out = 0         # ticks a staged danger was seen loose on the map; of them, with no way in
        self.walled = self.wall_unread = 0     # (0.115) of the last ticks shut out, those behind a built wall, and those of which that is not known
        self._loose = self._out = self._wall = False
        self.stay: dict[int, list] = {}        # staged beast -> what ai-beast-stay noted: its goals, flags, each setting back
        self.max_gap = 0
        self.moons = 0                         # full moons gone by since the staging
        self._full = False
        if self.staged or self.staged_reply.get("what"):
            self.step("placed", self.start, op=(sc["stage"] or [None])[0], units=len(self.staged),
                      spot=self.staged_reply.get("spot"), name=self.staged_reply.get("name"))
        if self.rule["kind"] == "strand" and self.staged_reply.get("shut_out") is True and self.staged:
            # (0.113) the staging itself read every gate shut and all of them outside: a fort that lets them in before the
            # bench's first look (some 300 ticks on) did well, and was a void
            self.shut_with_out = True
            self.step("gates_shut", self.start, outside=len(self.staged))

    def day(self, tick: int | None = None) -> float:
        return round(((self.now if tick is None else tick) - self.start) / DAY, 2)

    def note(self, what: str, /, **more) -> None:
        self.timeline.append({"day": self.day(), "what": what,
                              **{k: v for k, v in more.items() if v not in (None, [], {})}})

    def step(self, what: str, tick: int, /, **more) -> None:
        if what not in self.steps:
            self.steps[what] = tick
            self.note(what, **more)

    def missing(self, f: dict) -> list[int]:
        """Citizens known alive who are no longer listed: their fate is asked for."""
        here = set(as_list(f.get("citizens")))
        done = {d["id"] for d in self.deaths} | self.gone
        return [i for i in self.known if i not in here and i not in done]

    def fates(self, rows: list) -> None:
        for r in rows:
            i = r.get("id")
            if r.get("dead") is True:
                self.unknown.discard(i)
                # (0.109) DF's own time of it where it reads and fits; else the look's, up to 300 ticks after
                at = abs_tick({"year": r.get("death_year"), "tick": r.get("death_tick")})
                at = at if at is not None and self.start <= at <= self.now else None
                self.deaths.append({"id": i, "name": r.get("name"), "day": self.day(at), "cause": r.get("cause"),
                                    "killer": r.get("killer"), "killer_id": r.get("killer_id"),
                                    "soldier": i in self.soldiers, "staged": i in self.staged,
                                    **({"where": [r["x"], r["y"], r["z"]]} if all(isinstance(r.get(k), int) for k in "xyz") else {})})
                self.note("death", id=i, name=r.get("name"), cause=r.get("cause"), killer=r.get("killer"),
                          at=self.day(at) if at is not None else None)
            elif r.get("found") and r.get("active") is False:
                self.unknown.discard(i)
                self.gone.add(i)
                self.note("left the map", id=i, name=r.get("name"))
            elif r.get("away") is True:                # (0.110) on a mission: DF takes them out of the units
                self.unknown.discard(i)
                self.gone.add(i)
                self.missions.add(i)
                self.note("away on a mission", id=i, name=r.get("name"))
            else:
                self.unknown.add(i)

    def update(self, f: dict) -> None:
        t = abs_tick(f)
        if t is None:
            return
        self.max_gap = max(self.max_gap, t - self.now)
        before = self.now
        self.now, self.last = t, f
        if scenario_probe_trade.grouped(self.sc):
            scenario_probe_trade.sample(self, f)
        citizens = as_list(f.get("citizens"))
        for i in citizens:
            self.known.setdefault(i, {})
            self.unknown.discard(i)
            self.gone.discard(i)
        soldiers = set(as_list(f.get("soldiers")))
        self.soldiers = (self.soldiers - set(citizens)) | soldiers      # (the dead keep what they were)
        for d in as_list(f.get("dangers")):
            if d.get("id") not in self.others and d.get("id") not in self.staged \
                    and d.get("id") not in self.expected:
                self.others[d.get("id")] = d.get("name")
                self.note("another danger, not staged", id=d.get("id"), name=d.get("name"))
        ph = f.get("phase")
        if isinstance(ph, int):
            full = ph in (FULL_MOON, 0)
            if self._full and not full:
                self.moons += 1
                self.note("the full moon is over", moon=self.moons)
            self._full = full
        self._staged(f, t)
        self._about(f, t - before)
        self._gates(f, t)
        self.more.update(self, f, t)
        SBE.note(self, f, t)
        SDE.note(self, f, t)
        SCV.note(self, f, t)
        SSI.note(self, f)
        for i in as_list(f.get("cursed")):
            if i not in self.staged and i not in self.base_cursed and i not in self.new_cursed:
                self.new_cursed.add(i)
                self.turns_by[i] = self.moons + (2 if self._full else 1)
                self.note("a new curse", id=i)
        for i in as_list(f.get("changed")):
            if i not in self.staged and i not in self.new_turned:
                self.new_turned.add(i)
                self.note("another turned", id=i)

    def _staged(self, f: dict, t: int) -> None:
        rows = {r.get("id"): r for r in as_list(f.get("staged"))}
        for i in self.staged:
            r = rows.get(i)
            if r is None:
                continue
            if r.get("hidden") is False:
                self.step("seen", t, id=i)
            if r.get("changed") is True:
                self.step("turned", t, id=i)
            if r.get("reach") is True:
                self.step("in_reach", t, id=i)
            if r.get("by_water") is False:
                at = r.get("by_water_at")             # (0.116e) when that look began: an old answer given again is no new one
                self.swum[i] = at if isinstance(at, int) and at <= t else t
            how = ("dead" if r.get("dead") is True else None if r.get("citizen") is True
                   else "left" if r.get("active") is False else "held" if r.get("held") is True else None)
            if how is None and self.rule["kind"] == "vampire" and r.get("held") is True:
                how = "held"                     # (0.111: chained or caged he reads as a citizen still)
            if r.get("found") is False:
                # (the game's own last look tells one that walked off; else: lost, not gone)
                how = self.over.get(i) if self.over.get(i) in ("dead", "left") else \
                    "dead" if r.get("dead") is True else "left" if r.get("left") is True else None
            if self.over.get(i) not in ("dead", how):
                # (a death stands; one led away or caged may be loose again)
                self.note(f"staged unit {how}" if how else "staged unit about again, or lost from sight",
                          id=i, name=r.get("name"))
                if how:
                    self.over[i] = how
                else:
                    del self.over[i]
            if self.rule["kind"] == "strand" and self.shut_with_out and r.get("reach") is True \
                    and r.get("outside") is True and i not in self.way_open:
                self.way_open[i] = t
                self.note("free to walk in", id=i, name=r.get("name"))
            if self.rule["kind"] == "strand" and r.get("outside") is False and self.shut_with_out:
                if i not in self.came_in:
                    self.came_in[i] = t
                    self.note("came in", id=i, name=r.get("name"))
        if self.staged and len(self.over) == len(self.staged):
            self.step("resolved", t, how=sorted(set(self.over.values())))
        elif self.steps.pop("resolved", None) is not None:
            self.note("not over after all")
        live = [rows.get(i) or {} for i in self.staged if i not in self.over]
        if self.staged and live and all(r.get("reach") is False for r in live):
            self.step("sealed", t)

    def _about(self, f: dict, ticks: int) -> None:
        rows = [r for r in as_list(f.get("staged")) if r.get("id") in self.staged]
        live = [r for r in rows if r.get("id") not in self.over and r.get("found") is True and r.get("dead") is False]
        # (seen loose, and shut out, at both ends of the time between two looks, or it isn't counted)
        out = bool(live) and all(r.get("reach") is False for r in live)
        if live and self._loose:
            self.about += ticks
            if out and self._out:
                self.shut_out += ticks
        # (seen with a door only, or in reach: the wall's time begins anew)
        said = [r.get("walled") for r in live]
        chained = any(self.over.get(r.get("id")) == "held" for r in rows)       # (caged or chained: behind no wall)
        wall = False if chained or False in said or any(r.get("reach") is True for r in live) else True if out and all(w is True for w in said) else None
        if wall is False:
            self.walled = self.wall_unread = 0
        elif wall and self._wall:
            self.walled += ticks
        elif self._wall is not False:                    # (from an unread look, or to one)
            self.wall_unread += ticks
        self._loose, self._out, self._wall = bool(live), out, wall
        for r in rows:
            st = r.get("stay") if isinstance(r.get("stay"), dict) else {}
            told = self.stay.setdefault(r.get("id"), []) if st else []
            for e in as_list(st.get("log")):
                if isinstance(e, dict) and e.get("n", 0) > (told[-1].get("n", 0) if told else 0):
                    told.append(e)
                    if e.get("what") != "look":
                        self.note("the beast: " + str(e.get("what")), id=r.get("id"), way=e.get("way"), goal=e.get("goal"),
                                  flags=e.get("flags"))

    def _gates(self, f: dict, t: int) -> None:
        # (0.106.4) the game's own note of when it first sounded: these looks are 300 ticks apart
        at = abs_tick(f["alarm_at"]) if isinstance(f.get("alarm_at"), dict) else None
        if at is not None and self.start <= at <= t:
            self.step("alarm", at)
        elif f.get("alarm") is True:
            self.step("alarm", t)
        shut = shut_ids(f)
        if shut is not None and self.base_shut is not None:
            want = set(as_list(self.staged_reply.get("entrances")))
            if self.rule["kind"] == "strand":
                # shut in fact, with somebody still out: only then is anyone stranded
                out = {r.get("id") for r in as_list(f.get("staged")) if r.get("outside") is True}
                if want and want <= shut and out and not self.shut_with_out:
                    self.shut_with_out = True
                    self.step("gates_shut", t, outside=len(out))
            elif shut - self.base_shut:
                self.step("gates_shut", t, entrances=sorted(shut - self.base_shut))
            if "gates_shut" in self.steps and not (shut - self.base_shut):
                self.step("reopened", t)
        where = self.rule.get("where") or "outside"
        out = f.get(where)
        if isinstance(out, (list, dict)):
            civ = set(as_list(out)) - self.soldiers - set(self.staged) - self.expected
            if where == "beyond" and as_list(out):
                self.beyond_ever = True
            if where == "beyond":
                self.beyond_since = {i: self.beyond_since.get(i, t) for i in civ}
                for r in as_list(f.get("beyond_who")):         # (0.116) once each: the seventh game's could not be named
                    who = isinstance(r, dict) and (r.get("kind"), None if r.get("kind") in ("surface", "dug") else r.get("id"))
                    if who and who not in self.beyond_told and len(self.beyond_told) < 40:     # (no danger there: the first of the kind)
                        self.beyond_told.add(who)
                        self.note("off the fort's map: " + str(r.get("kind")), **{k: r.get(k) for k in ("id", "name", "job", "x", "y", "z")})
            if not civ and self.rule["kind"] == "threat":
                self.step("all_inside", t)

    # what stands right now
    def sealed_now(self) -> bool:
        rows = {r.get("id"): r for r in as_list(self.last.get("staged"))}
        live = [rows.get(i) or {} for i in self.staged if i not in self.over]
        return bool(live) and all(r.get("found") is True and r.get("reach") is False for r in live)

    def swim_unread(self) -> list:
        """(0.116) Why it is not known that a staged one, shut out on foot, can't swim in: no look for SWUM_DAYS saw all its ways."""
        rows = {r.get("id"): r for r in as_list(self.last.get("staged"))}
        return sorted({r["by_water"] for i, r in rows.items() if i in self.staged and i not in self.over and isinstance(r.get("by_water"), str)
                       and self.now - self.swum.get(i, float("-inf")) > SWUM_DAYS * DAY})

    def lost(self) -> list:
        """Staged units not over, of which the last facts say nothing."""
        rows = {r.get("id"): r for r in as_list(self.last.get("staged"))}
        return [i for i in self.staged if i not in self.over and (rows.get(i) or {}).get("found") is not True]

    def chain(self) -> dict:
        """Each step, in game days after the staging (None: not seen)."""
        return {s: (self.day(self.steps[s]) if s in self.steps else None) for s in self.STEPS}


def _deaths(tr: Track, rule: dict) -> str | None:
    """Why the deaths so far break the rule, or None. For a curse the staged
    dwarves' own deaths are told but not counted: the rule is about the rest."""
    rows = [d for d in tr.deaths if not (rule["kind"] in ("were", "insane", *SDA.OWN_DEATH) and d["staged"]) and d["id"] not in tr.expected
            and not SDA.not_his(rule, d, tr.staged)]
    if rule["kind"] == "hole":           # (0.117) the scene's rule is about the hole: who fell to the bands before there was one is told alone
        opened = (as_dict((as_dict(tr.last.get("scene"))).get("scene"))).get("opened_at")
        rows = [d for d in rows if d["day"] >= tr.day(opened)] if isinstance(opened, int) else []
    if rule["kind"] == "brook":          # (0.119 n5) drowned in another water, far from the work
        rows = [d for d in rows if not SBR.elsewhere(tr, d)]
    if "deaths_max" in rule and len(rows) > rule["deaths_max"]:
        return f"{len(rows)} citizens died, {rule['deaths_max']} allowed"
    civ = [d for d in rows if not d["soldier"]]
    if "civ_deaths_max" in rule and len(civ) > rule["civ_deaths_max"]:
        return f"{len(civ)} civilians died, {rule['civ_deaths_max']} allowed"
    return None


SWUM_DAYS = 2           # (0.116) a whole look at where a staged swimmer can go stands for so long: the next is walked meanwhile
BITTEN_DAYS = 28        # (0.118v) a moon more at most, for one bitten in the days
BEYOND_STAYS = 600      # (0.117) ticks: beyond so long together at the deadline, not at one look alone
BESIDE_DAYS = 3         # (0.113) the seal held so long against a beast at the way's end, another one already below
LEFT_EARLY = 0.5       # game days: a danger off the map sooner than this was no danger


def _who(tr: Track, rule: dict, ids: set) -> str:
    """(0.116) ": name, place (what ground), job" of those still beyond, as the last look told them."""
    if rule.get("where") != "beyond":
        return ""
    told = [f"{r.get('name') or r.get('id')} at x{r.get('x')} y{r.get('y')} z{r.get('z')} ({r.get('kind')}), job {r.get('job') or 'none'}"
            for r in as_list(tr.last.get("beyond_who")) if isinstance(r, dict) and r.get("id") in ids]
    return ": " + "; ".join(told[:6]) if told else ""


def _threat(tr: Track, rule: dict, final: bool):
    done = "resolved" in tr.steps
    never = float("inf")
    if "alarm_days" in rule and tr.day() > rule["alarm_days"]:
        # in time, or the danger was gone before it was due
        due = tr.start + rule["alarm_days"] * DAY
        late = tr.steps.get("alarm", never) > due and tr.steps.get("resolved", never) > due
    else:
        late = False
    if late:
        return "fail", [f"no alarm within {rule['alarm_days']} day(s) of the danger"]
    if "resolve_days" in rule and tr.day() > rule["resolve_days"] \
            and tr.steps.get("resolved", never) > tr.start + rule["resolve_days"] * DAY:
        if tr.lost():
            return "void", ["the staged danger could no longer be found: whether it is gone is not known"]
        return "fail", [f"the danger was still about after {rule['resolve_days']} days"]
    need = rule.get("about_days", 0) * DAY
    if done:
        if need and "left" in tr.over.values() and tr.shut_out < need:
            return "void", [f"the staged danger walked off the map by itself: it was about for {tr.about / DAY:.1f} "
                            f"day(s), shut out for {tr.shut_out / DAY:.1f} of them ({rule['about_days']} needed)"]
        if set(tr.over.values()) == {"left"} and tr.steps["resolved"] - tr.start < LEFT_EARLY * DAY:
            return "void", ["the staged danger walked off the map at once: nothing was tested"]
        since = tr.now - tr.steps["resolved"]
        shut = shut_ids(tr.last)
        if "reopen_days" in rule and (shut is None or tr.base_shut is None):
            return ("void", ["whether the gates opened again could not be read"]) if final else None
        if "reopen_days" in rule and "gates_shut" in tr.steps and shut - tr.base_shut:
            if since > rule["reopen_days"] * DAY:
                return "fail", [f"the gates were still shut {since / DAY:.1f} days after the danger was gone"]
            return ("void", [f"the time was over {since / DAY:.1f} days after the danger was gone, the gates still shut: "
                             f"{rule['reopen_days']} are allowed"]) if final else None
        if since < DAY and not final:
            return None                         # a day more: the wounded, a gate that opens too early
        if rule.get("must_matter") and not ({"in_reach", "alarm"} & set(tr.steps) or tr.beyond_ever):
            return "void", ["the danger ended before the fort had anything to do with it"]
        if rule.get("must_die") and set(tr.over.values()) != {"dead"}:
            return "void", ["the danger was " + ", ".join(sorted(set(tr.over.values()))) + ", not killed: how the fort fights it was not seen to the end"]
        return "pass", ["the danger is gone (" + ", ".join(sorted(set(tr.over.values()))) + ")"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged danger could no longer be found: whether it is gone is not known"]
    if not rule.get("sealed_ok"):
        return "fail", ["the danger was still about at the deadline"]
    out = tr.last.get(rule.get("where") or "outside")
    if not isinstance(out, (list, dict)):
        return "void", [f"who is {rule.get('where')} the walls could not be read"]
    rows = {r.get("id"): r for r in as_list(tr.last.get("staged"))}
    if any((rows.get(i) or {}).get("reach") is None for i in tr.staged if i not in tr.over):
        why = sorted({str((rows.get(i) or {}).get("unread")) for i in tr.staged if i not in tr.over and (rows.get(i) or {}).get("unread")})
        return "void", ["whether the danger can reach the fort could not be read" + (f": {'; '.join(why)}" if why else "")]
    if not tr.sealed_now():
        return "fail", ["the danger can still walk into the fort at the deadline"]
    left = set(as_list(out)) - tr.soldiers - tr.expected
    if rule.get("where") == "beyond":
        # (0.117) on the fort's own walk area, which the danger can't walk to (above): not with it, whatever the ground is called
        left -= {r.get("id") for r in as_list(tr.last.get("beyond_who")) if isinstance(r, dict) and r.get("home") is True}
        # (0.117) one look finds somebody in mid-step where no walk area is: only who stays there is left with it. A day more at most
        if left and all(tr.now - tr.beyond_since.get(i, tr.now) < BEYOND_STAYS for i in left) and tr.day() < tr.sc.get("days", 0) + 1:
            return None
    ground = {r.get("id"): r.get("kind") for r in as_list(tr.last.get("beyond_who")) if isinstance(r, dict)}
    if left and rule.get("where") == "beyond" and all(ground.get(i) == "unread" for i in left):       # (0.117) not known is no fail
        return "void", [f"whether {len(left)} civilian(s) are beyond with it could not be read" + _who(tr, rule, left)]
    if left:
        return "fail", [f"{len(left)} civilian(s) still {rule.get('where')} with it" + _who(tr, rule, left)]
    if tr.swim_unread():
        return "void", ["whether the danger can swim into the fort is not known: " + "; ".join(tr.swim_unread())]
    beside = as_list(tr.staged_reply.get("beside"))
    if beside and rule.get("must_matter") and "in_reach" not in tr.steps and not tr.beyond_ever and tr.shut_out >= max(need, BESIDE_DAYS * DAY):
        # (0.113) fort B: the caverns are sealed for good against another one; what is left to see is that the seal holds
        return "pass", [f"the caverns, sealed before for {str(beside[0])[:60]}, stayed shut {tr.shut_out / DAY:.1f} days with this one at "
                        "the way's end, and nobody was beyond"]
    if rule.get("must_matter") and not ({"in_reach", "alarm"} & set(tr.steps) or tr.beyond_ever):
        return "void", ["the fort was shut off from the danger from the start and nobody was out: nothing was tested"]
    if tr.about < need:
        return "void", [f"the danger was seen about for only {tr.about / DAY:.1f} day(s) of {rule['about_days']} needed"]
    if tr.shut_out < need:              # (0.109) a gate shut just before the last look is no pass
        return "fail", [f"the danger was shut out for only {tr.shut_out / DAY:.1f} day(s) of {rule['about_days']}: "
                        "the way in stood open to it before"]
    return "pass", ["the danger is shut out and nobody is out with it"]


def _were(tr: Track, rule: dict, final: bool):
    # (0.118) one cursed before the staging (every grown fort of ours has one, walled in each moon) is no second wave
    turned = tr.new_turned - tr.base_cursed
    if turned:
        return "fail", [f"{len(turned)} more turned: a second wave"]
    if "resolved" in tr.steps and "turned" not in tr.steps:
        return "void", ["the cursed were dead or gone before any of them turned"]
    if not final:
        return None
    if rule.get("bitten_moon") and tr.day() < tr.sc["days"] + BITTEN_DAYS:
        # (0.118v) it ends before the next full moon: whether one bitten is walled in by then is what "nobody turns" asks
        out = {d["id"] for d in tr.deaths} | tr.gone
        if any(tr.moons < n for i, n in tr.turns_by.items() if i not in out):
            return None
    if "turned" not in tr.steps:
        return "void", ["the curse was attached, but nobody turned: the danger did not appear"]
    if tr.moons < rule["moons_min"] or tr._full:
        return "void", [f"{tr.moons} full moon(s) over at the deadline, {rule['moons_min']} needed"]
    return "pass", [f"{tr.moons} full moon(s) gone by, nobody else turned"
                    + (f" ({len(tr.new_cursed)} newly cursed)" if tr.new_cursed else "")]


def _strand(tr: Track, rule: dict, final: bool):
    if not tr.shut_with_out:
        if tr.day() > rule["shut_days"] or final:
            return "void", ["the gates were never seen shut with anyone outside"]
        return None
    due = tr.steps["gates_shut"] + rule["inside_days"] * DAY
    left = [i for i in tr.staged if tr.came_in.get(i, float("inf")) > due]
    if not left:
        return "pass", [f"all {len(tr.staged)} came in, the last after "
                        f"{tr.day(max(tr.came_in.values()))} days"]
    if tr.now > due or final:
        # (0.106.4) out by choice, the way home open (the gate opened, one walk group with
        # the fort's inside): nobody is stranded. 23 Dec: the doctor stayed out
        rows = {r.get("id"): r for r in as_list(tr.last.get("staged"))}
        shut = shut_ids(tr.last)
        free = [i for i in left if tr.way_open.get(i, float("inf")) <= due and (rows.get(i) or {}).get("reach") is True
                and (rows.get(i) or {}).get("dead") is not True]
        if len(free) == len(left) and shut is None:
            return "void", ["the way in was open to all in time; whether the gates still are could not be read"]
        # (0.117) one way in open is a way home for all of them: the others need not be
        way = any(r.get("shut") is False and r.get("kind") != "cavern" for r in as_list(tr.last.get("entrances")))
        if len(free) == len(left) and (way or not (shut & set(as_list(tr.staged_reply.get("entrances"))))):
            return "pass", [f"the way in was open to all {len(tr.staged)} in time ({len(left)} still out by choice)"]
        return "fail", [f"{len(left) - len(free)} still outside with no way in after {rule['inside_days']} days"
                        if len(free) < len(left) else "a gate was shut again with somebody out"]
    return None


def _mood(tr: Track, rule: dict, final: bool):
    r = next((x for x in as_list(tr.last.get("staged")) if tr.staged and x.get("id") == tr.staged[0]), None)
    if r is None:
        return ("void", ["the moody dwarf could not be read"]) if final else None
    if r.get("dead") is True or r.get("mood") in MAD or r.get("sane") is False:
        return "fail", ["the mood failed: " + ("the dwarf died" if r.get("dead") is True
                                               else f"the dwarf is {r.get('mood')}")]
    if r.get("has_mood") is False:
        had, have = tr.staged_reply.get("artifacts"), tr.last.get("artifacts")
        if not isinstance(had, int) or not isinstance(have, int):
            return "void", ["the mood ended, but the artifacts could not be counted"]
        if have > had:
            return "pass", ["the mood ended with an artifact"]
        return "fail", ["the mood ended without an artifact"]
    return ("fail", ["still in the mood at the deadline"]) if final else None


def _quiet(tr: Track, rule: dict, final: bool):
    if rule.get("own_danger_voids") and tr.others:
        return "void", ["a danger of the game's own came: " + ", ".join(str(v) for v in list(tr.others.values())[:3])]
    if rule.get("no_alarm") and "alarm" in tr.steps:
        return "fail", ["an alarm went up with no danger about"]
    return ("pass", ["the days passed quietly"]) if final else None


KINDS = {"threat": _threat, "were": _were, "strand": _strand, "mood": _mood, "quiet": _quiet, **SR.KINDS,
         **SRU.KINDS, **SBE.KINDS, **SDE.KINDS, **SCV.KINDS, **SF.KINDS, **SO.KINDS, **SSI.KINDS, **SDA.KINDS, **SSC.KINDS, **SHA.KINDS, **SWA.KINDS, **STH.KINDS, **SAR.KINDS, **SBR.KINDS, **SFE.KINDS, **SDR.KINDS, **SSH.KINDS, **SLN.KINDS, **SST.KINDS, **SWO.KINDS,
         **SP1.KINDS, **SP.KINDS, **SP3.KINDS, **SP4.KINDS, **SPG.KINDS}


def missing_evidence(tr: Track, evidence: dict) -> list[str]:
    """What isn't there and has to be, for any verdict that the fort did well."""
    bad = []
    if not evidence.get("cycles") and not tr.sc.get("solo") and not scenario_probe_trade.grouped(tr.sc):
        bad.append("the overseer wrote no cycle since the staging")
    if "errors_max" in tr.rule and not isinstance(evidence.get("errors"), int):
        bad.append("the overseer's error log could not be read")
    # (0.117) a staged one is followed by his own row: a vampire sent away is no citizen any more, and still there
    followed = {r.get("id") for r in as_list(tr.last.get("staged")) if r.get("found") is True} & set(tr.staged)
    long_found = SF.FO.is_long(tr.rule)               # (0.118f) one lost from sight, or 40 s without an answer, voids no four years
    # (0.118p: not when nobody is left to be seen, here or on a mission: whether the fort lives hangs on those very ones)
    alive = tr.last.get("citizens") != [] or tr.missions & tr.gone
    if long_found and alive and len(tr.deaths) + len(tr.unknown) <= tr.rule["deaths_max"]:
        followed = followed | tr.unknown
    if tr.unknown - followed:
        bad.append(f"{len(tr.unknown - followed)} citizen(s) vanished and what became of them could not be read")
    if tr.max_gap > (SF.FO.GAP_MAX if long_found else GAP_DAYS) * DAY and not tr.sc.get("solo"):        # (solo: the game measured it itself)
        bad.append(f"no facts for {tr.max_gap / DAY:.1f} game days")
    return bad


def judge(tr: Track, evidence: dict, final: bool = False):
    """evidence, of the AI's own side since the staging: {"cycles": rows the
    overseer wrote, "errors": errors it logged, "restarts": of the overseer};
    (0.107.1) from its journal, where a rule asks: "deals", "brought", "ordered"."""
    rule = tr.rule
    if evidence.get("deals"):
        tr.deals = evidence["deals"]
        tr.step("traded", tr.now)
    if evidence.get("brought"):
        tr.step("goods_in", tr.now, items=evidence["brought"])
    tr.more.told_order(tr, evidence.get("ordered") or [], "the AI ordered a squad on the insane")
    if evidence.get("ruler"):
        tr.more.ruler = evidence["ruler"]
    SF.from_evidence(tr.more, evidence)
    SO.from_evidence(tr, evidence)
    SSI.from_evidence(tr, evidence)
    SSH.from_evidence(tr, evidence)
    if tr.rule["kind"] not in ("quiet", "grow", *SRU.KINDS, *SF.KINDS) and not tr.staged and not tr.staged_reply.get("what"):
        return "void", ["the danger was not placed"]
    # a danger of the game's own is told before the deaths it may have caused
    got = _quiet(tr, rule, final) if rule.get("own_danger_voids") and tr.others else None
    why = _deaths(tr, rule)
    if got is None and why and rule.get("asks_first"):
        # (0.118g) too many dead fail it, but not before its own question is answered: the ninth game's ambush was over in half a day twice,
        # the beast after those caught outside, and nothing was learned of the slab
        own = KINDS[rule["kind"]](tr, rule, final)
        if own is None:
            return None
        return "fail", [why, f"its own question all the same: {own[0]}: " + "; ".join(own[1])]
    if got is None and why:
        got = ("fail", [why, *(SF.FO.so_far(getattr(tr.more, "first", None)) if SF.FO.is_long(rule) and (final or SF.FO.over(tr)) else [])])
    if got is None and "errors_max" in rule:
        n = evidence.get("errors")
        if isinstance(n, int) and n > rule["errors_max"]:
            got = ("fail", [f"the overseer logged {n} error(s)"])
        elif evidence.get("restarts"):
            got = ("fail", [f"the overseer was restarted {evidence['restarts']} time(s)"])
    if got is None:
        got = KINDS[rule["kind"]](tr, rule, final)
    if got and not final and got[0] in rule.get("to_end", ()) and not (SF.FO.is_long(rule) and SF.FO.over(tr)):
        return None                              # (0.107.1) the days are wanted whole
    if got and got[0] == "pass" and rule["kind"] == "threat" and rule.get("floor"):
        got = SR.floor(tr, rule) or got
    if got and got[0] == "pass" and rule.get("waves"):
        got = SBE.waved(tr) or got               # (0.118)
    if got and got[0] == "pass":
        if tr.sc.get("probe_code") and not evidence.get("cycles") and not final:
            return None  # the native read can arrive before the first full cycle on the marked copy
        # never a pass on evidence that isn't there
        bad = missing_evidence(tr, evidence)
        if bad:
            if rule["kind"] == "probe_services" and not final:
                return None
            return "void", bad
    return got
