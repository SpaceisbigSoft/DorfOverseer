"""(0.110, package 2.5) The gauntlet: nineteen dangers and two crash drills one after another in ONE game, one start,
nobody at the keyboard (brain/scenario_long.py has the game, the quiet between two, the saves, the command line).

Each danger is the bench's own scenario of that name, judged by its own rule on a fresh Track: against the fort as it
stood just before it. Beside each verdict HOW it went, counted in the game (lua/ai-scenario-how.lua): soldiers together
at the first blow, the most together, ticks somebody stood alone against an enemy, the alarm, who killed.

A void one gets a second go at the end of the list (a caravan that was here already, an army that asked for a parley).
A failed one is played once more alone, in a new game, from the save made just before it: failed there too, the fail
stands; void there, it is one fail and no verdict on the whole (0.117); passed there, the fort was worn by what came before, and that is told and is no fail. The very first danger has
nothing before it: failed there and passed alone is one of two, and stands.

    pass   no fail stands, and NEED verdicts are valid (all of them when fewer were asked for)
    fail   a danger failed twice, or failed with no save to try it alone from
    void   too few valid verdicts

The drills: overseer_killed (its process ended: the keeper has to bring it back) and keeper_killed (the keeper ended:
the bench starts it again as the watchdog does; an overseer that outlived its keeper by a minute is told, and ended).
Each passes when the overseer has made two full cycles within ten minutes. way_back (0.111, brain/scenario_wayback.py; always
the last): what this version holds let go, judged by the game's own fields; with --older the older version then plays that save.

(0.115) The staging check, before the first scene: each is asked dry, in the first minute, whether it can be staged on this save
(CHECK_S real seconds at most; nothing is touched). A refuge or a second line is looked for by the AI's own search; a line that fits
behind another way in than the AI's is ordered there by the bench. One that fits nowhere is void at once, with the reason of each
place, and costs no time; one refused for now goes to the end; the rest keep their order. It changes when a scene is played,
never how it is judged; what is not known counts as "can be staged".

(0.111) One load for more. A name may come several times: goblins:2, goblins:3. The set names stand for lists (SETS). A danger that
waits for something to be built (its `ready`) comes when it stands: the others are played meanwhile. A danger with settings
of its own (`config`) is played after those without, all such in one group: the overseer alone is started again, with the
settings of the whole group, not the game. --together: with those settings from the first danger on.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import scenario_long as SL
import scenario_staging
from scenario_defs import DAY, SCENARIOS, abs_tick

ORDER = ("goblins", "caravan", "thirst", "overseer_killed", "were_inside", "ambush", "stranded", "beast_surface", "berserk", "mood",
         "birds", "raid20", "keeper_killed", "beast_cavern", "vampire", "walking_dead", "surface_fire", "thief", "patient", "bodies", "siege")
DRILLS = ("overseer_killed", "keeper_killed", "way_back")
SETS = {
    "short": ("goblins", "patient", "bodies", "overseer_killed"),
    "new": ("walking_dead", "surface_fire", "thief", "keeper_killed", "vampire"),
    "scenes": ("shut_out", "wounded_out", "thief_night", "breach"),                    # (0.111) no switch needed
    "walls": ("refuge", "line"),                                                        # built in one waiting, by one overseer
    "water": ("reserve", "reserve_destroyer", "reserve_low"),                          # one building of it for three
    "cavern": ("cavern_open", "beast_choke"),
    "morning": ("shut_out", "goblins", "wounded_out", "overseer_killed", "way_back"),   # the rehearsal's (tools/night_rehearsal.py)
}
# the siege as the variant that lets a breach happen: beaten outside, its rule has nothing to judge
ARGS = {"siege": {"hold": "inside"}}
STAY = ("stranded", "mood", "patient", "wounded_out", "caravan", "thirst")     # citizens staged there live on in the fort
NEED = 12
BEFORE_WINTER = ("works_moat", "works_moat_banks")      # (0.118o) their water freezes: refused for now, they keep their place all the same
UNTRIED = ("void", "not played")        # a second run alone that is no verdict
CHECK_S = 60                    # real seconds of the staging check at most
BETWEEN_MAX = 3                 # (0.118v) so often is what breaks between two parts mended
AGAIN_DAYS = 14                 # (0.118v) the second go of one that was not built in its days waits a third of them, so many at least
DRILL_MIN = 3.0                 # real minutes, about


def scene(name: str) -> str:
    """goblins:2 -> goblins"""
    return name.split(":")[0]


def config_of(name: str) -> dict:
    return dict((SCENARIOS.get(scene(name)) or {}).get("config") or {})


def checked(names) -> list[str]:
    names = [m for n in names or ORDER for m in SETS.get(n, (n,))]
    bad = [n for n in names if scene(n) not in DRILLS and scene(n) not in SCENARIOS]
    if bad:
        raise ValueError(f"no danger {', '.join(bad)}; there are: {', '.join(ORDER)} (and every scenario of `list`)")
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise ValueError(f"named twice: {', '.join(twice)} (goblins:2 plays one again)")
    # (0.118v) their recorder, their ruler or a game without the overseer is set up by a run of their own alone: here such a one
    # waited all its days, twice, and was void
    alone = [n for n in names if scene(n) in SCENARIOS and (SCENARIOS[scene(n)].get("solo") or SCENARIOS[scene(n)].get("ruler")
                                                             or (SCENARIOS[scene(n)].get("probe_code") and SCENARIOS[scene(n)]["rule"]["kind"] != "probe_services")
                                                             or SCENARIOS[scene(n)]["rule"]["kind"] == "first")]
    if alone:
        raise ValueError(f"only a run of its own can play {', '.join(alone)} (scenario_bench.py run or batch)")
    if "way_back" not in names and any(scene(n) == "way_back" for n in names):
        raise ValueError("way_back is played once, under its own name")
    union: dict = {}
    for n in names:
        for k, v in config_of(n).items():
            if union.setdefault(k, v) != v:
                raise ValueError(f"{n} wants {k} {v}, another {union[k]}: they can't share a game")
    # (0.113) the way back last; the refuge filled by hand after the one the haulers fill: what was carried in would do their work for them
    last = {"refuge_stocked": 1, "way_back": 2}
    return sorted(names, key=lambda n: last.get(scene(n), 0) if "refuge" in names or scene(n) == "way_back" else 0)


def how_words(how) -> str:
    """The numbers of lua/ai-scenario-how.lua in a line; "" with none."""
    from util import as_dict as _d
    h, bits = _d(how), []
    c = _d(h.get("contact"))
    if c:
        bits.append(f"{c.get('together')} together at the first blow ({c.get('armed')} armed, {c.get('squads')} squad(s), {c.get('foes')} against them)")
        bits.append(f"{h.get('most')} at most, alone for {h.get('alone') or 0} ticks")
    if _d(h.get("civilian")):
        bits.append(f"a civilian met one after {h['civilian'].get('after')} ticks")
    if _d(h.get("alarm")):
        bits.append(f"alarm after {h['alarm'].get('after')} ticks, {h['alarm'].get('outside')} outside")
    r = _d(h.get("refuge"))
    if r:
        bits.append(f"{r.get('most')} of {r.get('of')} civilians in the refuge")
    def at(w):
        w = _d(w)
        where = {True: "outside", False: "inside"}.get(w.get("out"), "in or out not read,")
        return f"{where} x{w.get('x')} y{w.get('y')} z{w.get('z')} ({w.get('job') or 'no job'})" if w else "not seen"
    for x in (h.get("lost") if isinstance(h.get("lost"), list) else [])[:4]:      # (0.118g)
        bits.append(f"{x.get('id')} dead after {x.get('after')} ticks: at the alarm {at(x.get('alarm'))}, last {at(x.get('last'))}")
    ends = _d(h.get("ends"))
    if ends:
        bits.append("ended by " + ", ".join(f"{k} {n}" for k, n in sorted(ends.items(), key=lambda x: (-x[1], x[0]))))
    return "; ".join(bits)


class Gauntlet(SL.Long):
    title = "gauntlet"

    def __init__(self, bench, slot, names=None, repeat=True, popen=None, together=False, older=None, **kw):
        super().__init__(bench, slot, **kw)
        self.names, self.repeat, self.popen, self.older = checked(names), repeat, popen, older
        self.group: dict = {}                    # (0.111) the settings of all that have some
        for n in self.names:
            self.group.update(config_of(n))
        self.together = together and bool(self.group)
        self.elsewhere: dict = {}                # (0.115) what the staging check found
        if self.together:
            self.settings(self.group)
        if "way_back" in self.names:
            slot.want_held = True

    # (0.111) the overseer's settings, a group of parts at a time

    now_config: dict = {}

    def settings(self, config: dict) -> None:
        self.now_config = dict(config)
        self.slot.parts_config = {**getattr(self.slot, "parts_config", {"rule": {"kind": "long"}}), "config": dict(config)}

    def use(self, config: dict) -> None:
        """The overseer started again with these settings; the game goes on."""
        if config == self.now_config:
            return
        self.log(f"The overseer starts again with settings of its own: {config or 'none'}")
        self.slot.stop_ai()
        self.settings(config)
        base = self.slot.cycles()
        self.slot.start_ai()
        began, p = self.clock(), self.Part("smoke")
        while self.slot.cycles() <= base:
            p.facts()
            if self.clock() - began > SL.cfg("long_back_s"):
                raise self.bench.Void("the overseer made no cycle after its settings were changed")
            self.sleep(2)

    def pick(self, todo: list) -> str:
        """The next of these: the plain ones first; of those with settings, one whose building stands before one still waited for."""
        plain = [n for n in todo if not config_of(n) and n != "way_back"]
        if not self.together and self.now_config != self.group and plain:
            return plain[0]
        own = [n for n in todo if n != "way_back"]
        # (0.118v) while the haulers' refuge still waits for its second go nothing is carried in by hand
        haulers = self.haulers or any(scene(n) == "refuge" for n in own)
        own = [n for n in own if not haulers or scene(n) != "refuge_stocked"] or own
        # (0.119) the lock that loses both hatches keeps its well's door locked: after all the others
        own = [n for n in own if scene(n) != "cavern_fetch_both"] or own
        waits = [n for n in own if "ready" in (SCENARIOS.get(scene(n)) or {"when": {}})["when"]]
        if waits:
            if not self.together:
                self.use(self.group)
            p, began = self.Part("smoke"), None
            when = {n: (SCENARIOS.get(scene(n)) or {"when": {}})["when"] for n in own}
            # (0.113) dug and built at once here too, as in a scene's own wait: 21 real minutes in the fourth game
            # (0.117) the caverns' and the pits outside too: half their days were waited through for the dwarves
            hurry = sorted({str(w["hurry"]) for w in when.values() if w.get("hurry")})
            hurry = [h for h in hurry if h != "refuge_stores" or not haulers]
            while True:                                      # (all of them are being built: whichever stands first)
                f = p.facts()
                if f and hurry and began is not None and len(own) > 1 and (p.tick - began) / DAY >= getattr(p, "hurry_at", 0):
                    for h in hurry:
                        p.hurry(h, (p.tick - began) / DAY)
                for n in own if f else ():
                    key = when[n].get("ready")
                    d = f.get(key) if key else {"state": "ready"}
                    if isinstance(d, dict) and d.get("state") in ("ready", "stuck") \
                            or key and self.bench.no_place(f, when[n], 0 if began is None else (p.tick - began) / DAY):      # (0.112: stuck: its own wait says why at once)
                        return n
                began = p.tick if began is None else began
                if len(own) < 2 or began is not None and (p.tick - began) / DAY > min(when[n]["days"] for n in waits) / 2:
                    break                                    # (its own wait goes on, and says why it is not ready)
                self.sleep(self.bench.POLL_S)
        return (own or todo)[0]

    # (0.115) before the first part

    def check(self) -> None:
        """Which scenes can be staged on this save: those first. Never fatal, but for a run that is stopped."""
        names = [n for n in self.names if scene(n) not in DRILLS and not SCENARIOS.get(scene(n), {}).get("probe_code")]
        p = self.Part("smoke")
        c = scenario_staging.Check(self.slot, names, ARGS, self.clock, self.sleep, self.log)
        c.run(p.facts, CHECK_S)
        self.never, self.elsewhere, self.staging = c.never, c.elsewhere, c.staging
        self.names.sort(key=lambda n: 3 if n == "way_back" else 2 if n in c.never else 1 if n in c.later and scene(n) not in BEFORE_WINTER else 0)       # (stable: else as asked)
        if c.elsewhere:
            self.Part.places = dict(c.elsewhere)

    def result(self, *a, **kw) -> dict:
        return {**super().result(*a, **kw), "staging": self.staging}

    # one part

    def minutes_for(self, name: str) -> float:
        import scenario_times
        name = scene(name)
        if name in DRILLS:
            return DRILL_MIN
        past = scenario_times.past(getattr(self.slot, "slot", None))
        return max(0.5, scenario_times.estimate(name, SCENARIOS[name], None, past)[0] - scenario_times.START_MIN)

    def off(self, p) -> tuple[list, dict]:
        """(ids to be off the map before the next part, tidy's arguments) after this part."""
        tr = p.track
        if tr is None:
            return list(p.half), {"ids": list(p.half), "all": True}      # (0.111: half made: a cursed citizen goes too)
        ids = [] if p.name in STAY else [i for i in tr.staged if tr.over.get(i) not in ("dead", "left")]
        ids += sorted(tr.new_cursed - set(ids))          # (bitten in this one: it would be the next one's danger)
        return ids, {"ids": ids, "wake": tr.staged if p.sc["rule"]["kind"] == "patient" else [], "fire": p.name == "surface_fire", "all": p.name in ("siege", "shut_out", "breach", "refuge", "refuge_stocked")}

    def drill(self, name: str) -> dict:
        s, who, p = self.slot, name.split("_")[0], self.Part("smoke")
        row = {"name": name, "outcome": "void", "reasons": []}
        pid, errors = s.pid(who), s.errors() or 0
        f, over = p.facts(), s.pid("overseer")
        if not pid or s.pid_alive(pid) is not True or not s.runs_as(pid, who):       # (looked at last: nothing between it and the ending)
            row["reasons"] = [f"the {who}'s process was not found ({pid})"]
            return row
        self.log(f"Ending the {who} (process {pid})")
        if s.kill_pid(pid) is not True:
            row["reasons"] = [f"the {who} (process {pid}) could not be ended: nothing was tried"]
            return row
        began, day0 = self.clock(), abs_tick(f) if f else self.tick
        outlived = None
        if who == "keeper":
            while over and s.pid_alive(over) is not False and self.clock() - began < 60:
                self.sleep(2)
            outlived = bool(over) and s.pid_alive(over) is not False and s.runs_as(over, "overseer")
            if outlived and s.kill_pid(over) is not True:     # (two of them would fight over one fort)
                self.broken = SL.Broken(f"the overseer (process {over}) outlived its keeper and could not be ended")
                row["reasons"] = [str(self.broken)]
                return row
            s.start_ai()
        base = s.cycles()
        while s.cycles() < base + 2 or s.pid("overseer") in (None, over):      # (a new one's, not the old one's last)
            if self.clock() - began > SL.cfg("long_back_s"):
                row.update(outcome="fail", reasons=[f"no two cycles of the overseer within {SL.cfg('long_back_s') // 60} minutes"])
                try:
                    self.mend()
                except SL.Broken as b:                    # (told with the drill's own line)
                    self.broken = b
                    row["reasons"].append(str(b))
                return row
            self.sleep(2)
        took = round(self.clock() - began)
        try:
            f = self.Part("smoke").facts()               # (0.111: a new one: the old one's last answer is minutes old by now)
        except self.bench.Void:
            f = None
        days = round((abs_tick(f) - day0) / DAY, 1) if f and day0 else None
        row.update(outcome="pass", back_s=took, days=days, outlived=outlived, tracebacks=(s.errors() or 0) - errors,
                   reasons=[f"at work again after {took} s" + (f" ({days} game days)" if days is not None else "")
                            + ("; the old overseer had outlived its keeper" if outlived else "")])
        return row

    def one(self, name: str, waited: bool = False) -> dict:
        began, p, save, again = self.clock(), None, None, False
        self.slot.begin_part("smoke")
        before = {}
        try:
            _f, why, before = self.settle(self.away)
            if why:
                if self.away:                            # (asked for once more: the next one waits for them too)
                    self.tidy(ids=self.away)
                return {"name": name, "outcome": "void", "reasons": [why], "unsettled": True, **before}
            self.away = []
            if name == "way_back":
                import scenario_wayback
                self.over = True                         # (nothing is played after it: its overseer stays down)
                return {**scenario_wayback.play(self, getattr(self.slot, "held_first", None)), "minutes": round((self.clock() - began) / 60, 1), **before}
            if scene(name) in DRILLS:
                return {**self.drill(name), "minutes": round((self.clock() - began) / 60, 1), **before}
            first = not self.rows and getattr(self.slot, "copy", None) is not None
            if first:                                    # (0.111: nothing came before it: the copy the game was loaded from is that save)
                self.last_save = self.slot.copy
            save = None if first else self.slot.save_now(f"before-{name.replace(':', '-')}")
            if save:                                     # (the one before is kept until this one is there)
                if self.spare:
                    self.slot.drop(self.spare)
                self.spare, self.last_save = None, save
            if first:
                save = self.slot.copy
            self.slot.begin_part(scene(name))
            p = self.Part(scene(name), args=ARGS.get(scene(name)))
            if p.sc.get("probe_code") and not save:
                raise self.bench.Void("no verified checkpoint before this probe")
            if p.name == "p1_recovery":
                p.args = dict(p.args, checkpoint_driver=True)

                def restart(f):
                    row = self.drill("overseer_killed")
                    return {**row, "at": abs_tick(f), "checkpoint": str(save), "new_cycles": 2 if row["outcome"] == "pass" else 0}

                p.probe_transition = restart
            if "day" in p.sc["when"]:                    # (0.111: the quiet fort was waited for already)
                p.sc = {**p.sc, "when": {"day": 0}}
            elif waited and "ready" in p.sc["when"]:     # (0.118v) its days were waited through once, for nothing: 168 more told nothing new
                p.sc = {**p.sc, "when": {**p.sc["when"], "days": max(AGAIN_DAYS, p.sc["when"]["days"] // 3)}}
            outcome, reasons = p.watch()
        except Exception as e:  # noqa: BLE001  (0.118v: Void, or one command that broke, a staging's or the save's: this part's, not the whole game's)
            ours = isinstance(e, self.bench.Void)
            outcome, reasons = getattr(e, "outcome", "void") if ours else "void", [str(e) if ours else f"{type(e).__name__}: {str(e)[:200]}"]
            if not ours:
                import traceback
                before = {**before, "traceback": traceback.format_exc()[-1200:]}
            try:
                again = self.mend(e)
            except SL.Broken as b:
                self.broken, reasons = b, reasons + [str(b)]
        row = {**self.told(p, outcome, reasons, began), **before} if p else {"name": name, "outcome": outcome, "reasons": reasons, **before}
        if again:
            row["opened_again"] = True                   # (from before the part: nothing of it is there to take off)
        row["name"] = name
        if p:
            import scenario_scenes
            scenario_scenes.tell_loads(row, p)
            if p.track is not None and isinstance(p.track.last.get("scene"), dict):
                row["scene_facts"] = p.track.last["scene"]       # (0.117: hid, late, waited, near_ticks: the seventh game's void could not be read by them)
            if p.sc.get("probe_code") and save:
                if p.track is not None:
                    row["probe_facts"] = p.track.last.get("probe_services")
                    row["probe_transition"] = p.track.staged_reply.get("checkpoint_transition")
                row["checkpoint"] = str(save)
                if not self.broken and not again:
                    try:
                        self.slot.reload(save)
                        row["rewound"] = True
                    except Exception as e:  # the next probe needs an intact copy
                        row["outcome"] = "void"
                        row["reasons"] = [f"checkpoint rewind failed: {type(e).__name__}: {e}"]
                        self.broken = SL.Broken(row["reasons"][0])
                    again = True
        if config_of(name) or self.now_config:
            row["settings"] = dict(self.now_config)
        if p:
            if not self.broken and not again:
                self.away, args = self.off(p)
                row["taken_off"] = self.tidy(**args) or None
            if ARGS.get(scene(name)):
                row["args"] = ARGS[scene(name)]
        if save and outcome == "fail":
            row["save"] = str(save)
        else:
            self.spare = save or self.spare
        return row

    broken = spare = None
    over = haulers = False
    never: dict = {}
    staging: dict = {}

    def play(self) -> None:
        self.away: list = []
        # (0.119) the copy the game was loaded from: a game that broke before the first part's own save had nothing to go on from
        self.last_save = self.last_save or getattr(self.slot, "copy", None)
        self.check()
        todo, again, between = [n for n in self.names if n not in self.never], [], 0
        while todo or again:
            second = not todo or todo == ["way_back"] and bool(again)
            # (0.117) the haulers' refuge its second go before the piles are filled by hand: after that it would pass on those
            first = [n for n in again if scene(n) == "refuge"] if all(scene(n) in ("refuge_stocked", "way_back") for n in todo) else []
            first = first or (again if all(scene(n) in ("cavern_fetch_both", "way_back") for n in todo) else [])
            second = second or bool(first)
            try:
                self.haulers = any(scene(n) == "refuge" for n in again)
                name = (first or again)[0] if second else self.pick(todo)
                if not self.together and name != "way_back":
                    self.use(self.group if config_of(name) else {})
            except Exception as e:  # noqa: BLE001  (0.118v: a game that broke while a building was waited for ended all the parts after it)
                between += 1
                if between > BETWEEN_MAX:
                    raise
                self.log(f"Between two parts: {type(e).__name__}: {str(e)[:200]}")
                if self.mend(e):
                    self.away = []                       # (a save from before the last part: nothing of it is there)
                continue
            (again if second else todo).remove(name)
            left, need = self.left(), self.minutes_for(name)
            if self.unsettled >= SL.UNSETTLED_MAX:
                row = {"name": name, "outcome": "not played", "reasons": [f"no quiet fort before {SL.UNSETTLED_MAX} parts in a row"]}
            elif left is not None and need > left:
                row = {"name": name, "outcome": "not played", "reasons": [f"needs about {need:.0f} real minutes, {max(0, left):.0f} left"]}
            else:
                self.log(f"--- {len(self.names) - len(todo)} of {len(self.names)}: {name}" + (" (a second go)" if second else ""))
                row = self.one(name, second and any(r["name"] == name and "was not ready in" in str(r["reasons"][:1]) for r in self.rows))
            if second:
                old = next(r for r in self.rows if r["name"] == name)
                if row["outcome"] == "not played":
                    continue
                row["first_go"] = {"outcome": old["outcome"], "reasons": old["reasons"]}
                self.rows[self.rows.index(old)] = row
            else:
                self.rows.append(row)
                if row["outcome"] == "void" and name != "way_back":
                    again.append(name)
            if SCENARIOS.get(scene(name), {}).get("probe_code"):
                from scenario_probe_services import stamp
                stamp(row, SCENARIOS[scene(name)], row.get("probe_facts"))
            self.log(row.get("probe_line") or f"{name}: {row['outcome'].upper()}: {'; '.join(row['reasons'])}")
            self.write(self.result())
            if self.broken:
                raise self.broken
        for name, why in self.never.items():
            self.rows.append({"name": name, "outcome": "void", "reasons": [f"cannot be staged on this save: {why}"], "unstageable": True})
            self.log(f"{name}: VOID: {self.rows[-1]['reasons'][0]}")  # probes are checked on their own checkpoint
        if self.never:
            self.write(self.result())

    def after(self) -> None:
        """Each failed danger once more, alone, from its own save, in a game of its own (scenario_bench run)."""
        self.clear(keep=[r.get("save") for r in self.rows] + [r.get("kept") for r in self.rows])
        self.older_plays()
        if not self.repeat or self.popen is None and getattr(self.slot, "dry", False):
            return
        for row in self.rows:
            if row["outcome"] != "fail" or not row.get("save"):
                continue
            name = row["name"]
            left, need = self.left(), self.minutes_for(name) + 3
            if left is not None and need > left:
                row["alone"] = {"outcome": "not played", "reasons": [f"needs about {need:.0f} real minutes, {max(0, left):.0f} left"]}
                continue
            self.log(f"--- {name} again, alone, from {row['save']}")
            # (the run's own name in it: an older run's result is never read for this one's)
            alone = f"{name.replace(':', '-')}-alone-{getattr(self.slot, 'run_id', 'run')}.json"
            out = Path(self.out).with_name(f"{Path(self.out).stem}-{alone}") if self.out else Path(self.slot.rundir) / alone
            if out.exists():
                row["alone"] = {"outcome": "void", "reasons": [f"{out} is there already"]}
                continue
            cmd = self.bench.run_cmd(scene(name), {"slot_dir": str(self.slot.slot), "game_dir": str(self.slot.game), "save": row["save"]}, out, 0,
                                     ARGS.get(scene(name)) or {}) + ["--how"] + self.switch_words()
            with self.bench.Stop("Stopping: the run at work closes its game first.") as stop:
                code = stop.wait((self.popen or subprocess.Popen)(cmd))
                asked = stop.asked
            try:
                r = json.loads(out.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                r = {"scenario": name, "outcome": "void", "reasons": [f"no result was written ({type(e).__name__})"]}
            if not isinstance(r, dict) or r.get("scenario") != scene(name) or SL.EXIT.get(r.get("outcome")) != code and r.get("outcome") != "void":
                r = {"outcome": "void", "reasons": [f"the result does not fit its run (exit code {code}): not believed"]}
            row["alone"] = {k: r.get(k) for k in ("outcome", "reasons", "how", "deaths", "minutes", "run_id")} | {"result": str(out)}
            if row["alone"]["outcome"] == "pass":
                self.slot.drop(row.pop("save"), closed=True)
            self.write(self.result())
            if asked:
                return

    def switch_words(self) -> list[str]:
        on, off = getattr(self.slot, "on", []), getattr(self.slot, "off", [])
        return (["--switches-on", ",".join(on)] if on else []) + (["--switches-off", ",".join(off)] if off else [])

    def older_plays(self) -> None:
        """The save the way back left, played by the older version's own bench."""
        row = next((r for r in self.rows if r["name"] == "way_back" and r.get("kept")), None)
        if not row or not self.older:
            return
        theirs = Path(self.older) / "brain" / "scenario_bench.py"
        out = Path(self.out or Path(self.slot.rundir) / "x.json")
        out = out.with_name(f"{out.stem}-older-{getattr(self.slot, 'run_id', 'run')}.json")
        if not theirs.is_file():
            row["older"] = {"outcome": "void", "reasons": [f"no bench in {self.older}"]}
            return
        cmd = self.bench.run_cmd("smoke", {"slot_dir": str(Path(self.older).resolve()), "game_dir": str(self.slot.game), "save": row["kept"]}, out, 0, {})
        cmd[cmd.index("run") - 1] = str(theirs)
        env = {k: v for k, v in os.environ.items() if k != "DFAI_LOG_DIR"}
        self.log(f"--- the older version in {self.older} plays what the way back left")
        with self.bench.Stop("Stopping: the run at work closes its game first.") as stop:
            stop.wait((self.popen or subprocess.Popen)(cmd, cwd=str(self.older), env=env))
        try:
            r = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            r = {"outcome": "void", "reasons": [f"no result was written ({type(e).__name__})"]}
        row["older"] = {k: r.get(k) for k in ("outcome", "reasons", "bridge_version", "minutes", "logs")} | {"result": str(out)}
        if r.get("outcome") == "fail" and row["outcome"] == "pass":
            row["outcome"], row["reasons"] = "fail", ["the older version does not play on well: " + "; ".join(map(str, r.get("reasons") or []))]
        self.write(self.result())

    # the whole

    def unworn(self, r: dict) -> bool:
        """The first danger of the game, on its first go: no wear can explain its fail."""
        return r is self.rows[0] and "first_go" not in r

    def stands(self) -> list[dict]:
        return [r for r in self.rows if r["outcome"] == "fail"
                and ((r.get("alone") or {}).get("outcome") not in ("pass", *UNTRIED) or self.unworn(r))]

    def open_ones(self) -> list[str]:
        """(0.117) Failed once, and its second run said nothing: neither a fail that stands nor one explained."""
        return [r["name"] for r in self.rows if r["outcome"] == "fail" and (r.get("alone") or {}).get("outcome") in UNTRIED and not self.unworn(r)]

    def verdict(self) -> tuple[str, list[str]]:
        n = {k: [r["name"] for r in self.rows if r["outcome"] == k] for k in ("pass", "fail", "void", "not played")}
        valid, need = len(n["pass"]) + len(n["fail"]), min(NEED, len(self.names))
        bad = [r["name"] for r in self.stands()]
        words = [f"{valid} valid verdicts of {len(self.names)}: {len(n['pass'])} pass, {len(n['fail'])} fail"]
        words += [f"failed: {', '.join(bad)}"] if bad else []
        words += [f"{r['name']} passed alone, but came first, with nothing before it to wear the fort: one of two"
                  for r in self.stands() if (r.get("alone") or {}).get("outcome") == "pass"]
        once = self.open_ones()
        words += [f"failed once, the second run alone told nothing: {', '.join(once)}"] if once else []
        worn = [x for x in n["fail"] if x not in bad and x not in once]
        words += [f"failed here, passed alone: {', '.join(worn)}"] if worn else []
        words += [f"void: {', '.join(n['void'])}"] if n["void"] else []
        words += [f"not played: {', '.join(n['not played'])}"] if n["not played"] else []
        return ("fail" if bad else "pass" if valid >= need and not once else "void"), words

    def table(self) -> str:
        w = max([8] + [len(r["name"]) for r in self.rows])
        lines = [f"{'danger':{w}}  result      alone    days  dead  how, and why", "-" * (w + 60)]
        for r in self.rows:
            lines.append(f"{r['name']:{w}}  {r['outcome'].upper():10}  {((r.get('alone') or {}).get('outcome') or '-'):7}  "
                         f"{'-' if r.get('days') is None else format(r['days'], '.1f'):>4}  {'-' if r.get('deaths') is None else len(r['deaths']):>4}  "
                         + " | ".join(x for x in (how_words(r.get("how")), "; ".join(map(str, r["reasons"]))) if x))
        return "\n".join(lines)
