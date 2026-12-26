"""(0.110, package 2.5) The gauntlet: nineteen dangers and two crash drills one after another in ONE game, one start,
nobody at the keyboard (brain/scenario_long.py has the game, the quiet between two, the saves, the command line).

Each danger is the bench's own scenario of that name, judged by its own rule on a fresh Track: against the fort as it
stood just before it. Beside each verdict HOW it went, counted in the game (lua/ai-scenario-how.lua): soldiers together
at the first blow, the most together, ticks somebody stood alone against an enemy, the alarm, who killed.

A void one gets a second go at the end of the list (a caravan that was here already, an army that asked for a parley).
A failed one is played once more alone, in a new game, from the save made just before it: failed there too, the fail
stands; passed there, the fort was worn by what came before, and that is told and is no fail. The very first danger has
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
CHECK_S = 60                    # real seconds of the staging check at most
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
        self.sites, self.elsewhere = {}, {}      # (0.115) what the staging check found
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
        waits = [n for n in own if "ready" in (SCENARIOS.get(scene(n)) or {"when": {}})["when"]]
        if waits:
            if not self.together:
                self.use(self.group)
            p, began = self.Part("smoke"), None
            when = {n: (SCENARIOS.get(scene(n)) or {"when": {}})["when"] for n in own}
            # (0.113) dug and built at once here too, as in a scene's own wait: 21 real minutes in the fourth game
            hurry = sorted({str(w["hurry"]) for w in when.values() if str(w.get("hurry")) in ("refuge", "refuge_stores", "line")})
            hurry = [h for h in hurry if h != "refuge_stores" or "refuge" not in hurry]
            while True:                                      # (all of them are being built: whichever stands first)
                f = p.facts()
                if f and hurry and began is not None and len(own) > 1 and (p.tick - began) / DAY >= getattr(p, "hurry_at", 0):
                    for h in hurry:
                        p.hurry(h, (p.tick - began) / DAY)
                for n in own if f else ():
                    key = when[n].get("ready")
                    d = f.get(key) if key else {"state": "ready"}
                    if isinstance(d, dict) and d.get("state") in ("ready", "stuck"):      # (0.112: stuck: its own wait says why at once)
                        return n
                began = p.tick if began is None else began
                if len(own) < 2 or began is not None and (p.tick - began) / DAY > min(when[n]["days"] for n in waits) / 2:
                    break                                    # (its own wait goes on, and says why it is not ready)
                self.sleep(self.bench.POLL_S)
        return (own or todo)[0]

    # (0.115) before the first part

    def ask_dry(self, name: str) -> tuple[str, str]:
        """('can' | 'never' | 'refused' | 'looking' | 'unknown', why) for this scene, now."""
        sc = SCENARIOS[scene(name)]
        kind = sc["when"].get("ready")
        if kind in ("line", "refuge"):
            return self.ask_sites(kind)
        if kind or not sc["stage"]:
            return "unknown", f"the {kind} has to be built first" if kind else "nothing is staged"
        op, args = sc["stage"]
        r = self.slot.ask(op, args={**args, **(ARGS.get(name) or {})}, dry=True)
        if r.get("ok") is True:
            return "can", ""
        return ("refused" if r.get("rejected") and not r.get("unmarked") else "unknown"), str(r.get("error") or r.get("refused") or "no reason given")[:300]

    def ask_sites(self, kind: str) -> tuple[str, str]:
        """Every place for a refuge or a line, one an asking (lua/ai-scenario-scenes.lua sites)."""
        got = self.sites.setdefault(kind, {"no": {}})
        if "all" not in got:
            r = self.slot.ask("sites", args={"what": kind}, dry=True)
            if r.get("ok") is not True:
                return "looking" if r.get("rejected") else "unknown", str(r.get("error") or r.get("refused") or "no reason given")[:300]
            if r.get("stands"):
                return "can", "one stands already"
            if kind == "refuge":
                rows = r.get("rows") if isinstance(r.get("rows"), list) else []
                return self.row_says(kind, None, rows)
            got["all"] = {w["at"]: w.get("ai") is True for w in (r["ways"] if isinstance(r.get("ways"), list) else []) if isinstance(w, dict)}
        for at in got["all"]:
            if at in got["no"]:
                continue
            r = self.slot.ask("sites", args={"what": kind, "at": at}, dry=True)
            if r.get("ok") is not True:
                return "looking", str(r.get("error") or r.get("refused") or "no reason given")[:300]
            return self.row_says(kind, at, r.get("rows") if isinstance(r.get("rows"), list) else [])
        if not got["no"]:
            return "never", "the fort has no gated way in from the surface"
        return "never", "; ".join(f"at {at}: {why}" for at, why in got["no"].items())

    def row_says(self, kind: str, at: str | None, rows: list) -> tuple[str, str]:
        row = next((x for x in rows if isinstance(x, dict)), {})
        if row.get("searching") or not row:
            return "looking", str(row.get("why") or "its place is still looked for")
        if row.get("ok") is True:
            if at and not self.sites[kind]["all"][at]:   # (behind a drawbridge: the AI's own rule never builds one there)
                self.elsewhere[kind] = at
            return "can", f"at {at}" if at else ""
        if at is None:
            return "never", str(row.get("why"))
        self.sites[kind]["no"][at] = str(row.get("why"))
        return "looking", str(row.get("why"))

    def check(self) -> None:
        """Which scenes can be staged on this save: those first. Never fatal, but for a run that is stopped."""
        names = [n for n in self.names if scene(n) not in DRILLS]
        began, p, said = self.clock(), self.Part("smoke"), {}
        wait = list(names)
        while wait:
            p.facts()                                    # (a game that stands still or an AI that is gone ends the run here as anywhere)
            for n in list(wait):
                try:
                    said[n] = self.ask_dry(n)
                except Exception as e:  # noqa: BLE001  (a slow frame: no word on the scene)
                    said[n] = ("looking", f"{type(e).__name__}: {str(e)[:160]}")
                if said[n][0] not in ("looking", "refused"):
                    wait.remove(n)
            if not wait or self.clock() - began >= CHECK_S:
                break
            self.sleep(self.bench.POLL_S)
        self.never = {n: why for n, (how, why) in said.items() if how == "never"}
        later = {n for n, (how, _why) in said.items() if how == "refused"}
        self.names.sort(key=lambda n: 3 if n == "way_back" else 2 if n in self.never else 1 if n in later else 0)       # (stable: else as asked)
        if self.elsewhere:
            self.Part.places = dict(self.elsewhere)
        self.staging = {n: {"says": how, **({"why": why} if why else {})} for n, (how, why) in said.items()}
        self.log(f"The staging check ({self.clock() - began:.0f} s): {sum(how == 'can' for how, _ in said.values())} of {len(names)} can be staged now")
        for n, (how, why) in said.items():
            if how == "never":
                self.log(f"  {n}: cannot be staged on this save, not played: {why}")
            elif how != "can":
                self.log(f"  {n}: {'refused for now, played last' if how == 'refused' else 'not known'}: {why}")
        for kind, at in self.elsewhere.items():
            self.log(f"  the {kind} is built at {at}: none fits where the AI would put it ({'; '.join(self.sites[kind]['no'].values()) or 'no way in without a drawbridge'})")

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

    def one(self, name: str) -> dict:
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
            if name in DRILLS:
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
            p = self.Part(scene(name), args=ARGS.get(name))
            if "day" in p.sc["when"]:                    # (0.111: the quiet fort was waited for already)
                p.sc = {**p.sc, "when": {"day": 0}}
            outcome, reasons = p.watch()
        except self.bench.Void as e:
            outcome, reasons = getattr(e, "outcome", "void"), [str(e)]
            try:
                again = self.mend()
            except SL.Broken as b:
                self.broken, reasons = b, reasons + [str(b)]
        row = {**self.told(p, outcome, reasons, began), **before} if p else {"name": name, "outcome": outcome, "reasons": reasons, **before}
        if again:
            row["opened_again"] = True                   # (from before the part: nothing of it is there to take off)
        row["name"] = name
        if config_of(name) or self.now_config:
            row["settings"] = dict(self.now_config)
        if p:
            if not self.broken and not again:
                self.away, args = self.off(p)
                row["taken_off"] = self.tidy(**args) or None
            if ARGS.get(name):
                row["args"] = ARGS[name]
        if save and outcome == "fail":
            row["save"] = str(save)
        else:
            self.spare = save or self.spare
        return row

    broken = spare = None
    over = False
    never: dict = {}
    staging: dict = {}

    def play(self) -> None:
        self.away: list = []
        self.check()
        todo, again = [n for n in self.names if n not in self.never], []
        while todo or again:
            second = not todo or todo == ["way_back"] and bool(again)
            name = again[0] if second else self.pick(todo)
            (again if second else todo).remove(name)
            if not self.together and name != "way_back":
                self.use(self.group if config_of(name) else {})
            left, need = self.left(), self.minutes_for(name)
            if self.unsettled >= SL.UNSETTLED_MAX:
                row = {"name": name, "outcome": "not played", "reasons": [f"no quiet fort before {SL.UNSETTLED_MAX} parts in a row"]}
            elif left is not None and need > left:
                row = {"name": name, "outcome": "not played", "reasons": [f"needs about {need:.0f} real minutes, {max(0, left):.0f} left"]}
            else:
                self.log(f"--- {len(self.names) - len(todo)} of {len(self.names)}: {name}" + (" (a second go)" if second else ""))
                row = self.one(name)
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
            self.log(f"{name}: {row['outcome'].upper()}: {'; '.join(row['reasons'])}")
            self.write(self.result())
            if self.broken:
                raise self.broken
        for name, why in self.never.items():
            self.rows.append({"name": name, "outcome": "void", "reasons": [f"cannot be staged on this save: {why}"], "unstageable": True})
            self.log(f"{name}: VOID: {self.rows[-1]['reasons'][0]}")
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
                                     ARGS.get(name) or {}) + ["--how"] + self.switch_words()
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
                and ((r.get("alone") or {}).get("outcome") != "pass" or self.unworn(r))]

    def verdict(self) -> tuple[str, list[str]]:
        n = {k: [r["name"] for r in self.rows if r["outcome"] == k] for k in ("pass", "fail", "void", "not played")}
        valid, need = len(n["pass"]) + len(n["fail"]), min(NEED, len(self.names))
        bad = [r["name"] for r in self.stands()]
        words = [f"{valid} valid verdicts of {len(self.names)}: {len(n['pass'])} pass, {len(n['fail'])} fail"]
        words += [f"failed: {', '.join(bad)}"] if bad else []
        words += [f"{r['name']} passed alone, but came first, with nothing before it to wear the fort: one of two"
                  for r in self.stands() if (r.get("alone") or {}).get("outcome") == "pass"]
        worn = [x for x in n["fail"] if x not in bad]
        words += [f"failed here, passed alone: {', '.join(worn)}"] if worn else []
        words += [f"void: {', '.join(n['void'])}"] if n["void"] else []
        words += [f"not played: {', '.join(n['not played'])}"] if n["not played"] else []
        return ("fail" if bad else "pass" if valid >= need else "void"), words

    def table(self) -> str:
        w = max([8] + [len(r["name"]) for r in self.rows])
        lines = [f"{'danger':{w}}  result      alone    days  dead  how, and why", "-" * (w + 60)]
        for r in self.rows:
            lines.append(f"{r['name']:{w}}  {r['outcome'].upper():10}  {((r.get('alone') or {}).get('outcome') or '-'):7}  "
                         f"{'-' if r.get('days') is None else format(r['days'], '.1f'):>4}  {'-' if r.get('deaths') is None else len(r['deaths']):>4}  "
                         + " | ".join(x for x in (how_words(r.get("how")), "; ".join(map(str, r["reasons"]))) if x))
        return "\n".join(lines)
