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
Each passes when the overseer has made two full cycles within ten minutes.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import scenario_long as SL
from scenario_defs import DAY, SCENARIOS, abs_tick

ORDER = ("goblins", "caravan", "thirst", "overseer_killed", "were_inside", "ambush", "stranded", "beast_surface", "berserk", "mood",
         "birds", "raid20", "keeper_killed", "beast_cavern", "vampire", "walking_dead", "surface_fire", "thief", "patient", "bodies", "siege")
DRILLS = ("overseer_killed", "keeper_killed")
# the siege as the variant that lets a breach happen: beaten outside, its rule has nothing to judge
ARGS = {"siege": {"hold": "inside"}}
STAY = ("stranded", "mood", "patient", "caravan", "thirst")     # citizens staged there live on in the fort
NEED = 12
DRILL_MIN = 3.0                 # real minutes, about


def checked(names) -> list[str]:
    names = list(names or ORDER)
    bad = [n for n in names if n not in DRILLS and n not in SCENARIOS]
    if bad:
        raise ValueError(f"no danger {', '.join(bad)}; there are: {', '.join(ORDER)} (and every scenario of `list`)")
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise ValueError(f"named twice: {', '.join(twice)}")
    return names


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

    def __init__(self, bench, slot, names=None, repeat=True, popen=None, **kw):
        super().__init__(bench, slot, **kw)
        self.names, self.repeat, self.popen = checked(names), repeat, popen

    # one part

    def minutes_for(self, name: str) -> float:
        import scenario_times
        if name in DRILLS:
            return DRILL_MIN
        past = scenario_times.past(getattr(self.slot, "slot", None))
        return max(0.5, scenario_times.estimate(name, SCENARIOS[name], None, past)[0] - scenario_times.START_MIN)

    def off(self, p) -> tuple[list, dict]:
        """(ids to be off the map before the next part, tidy's arguments) after this part."""
        tr = p.track
        if tr is None:
            return [], {"ids": [], "all": True}
        ids = [] if p.name in STAY else [i for i in tr.staged if tr.over.get(i) not in ("dead", "left")]
        ids += sorted(tr.new_cursed - set(ids))          # (bitten in this one: it would be the next one's danger)
        return ids, {"ids": ids, "wake": tr.staged if p.name == "patient" else [], "all": p.name == "siege"}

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
        f = p.facts()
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
            if name in DRILLS:
                return {**self.drill(name), "minutes": round((self.clock() - began) / 60, 1), **before}
            save = self.slot.save_now(f"before-{name}")
            if save:                                     # (the one before is kept until this one is there)
                if self.spare:
                    self.slot.drop(self.spare)
                self.spare, self.last_save = None, save
            self.slot.begin_part(name)
            p = self.Part(name, args=ARGS.get(name))
            outcome, reasons = p.watch()
        except self.bench.Void as e:
            outcome, reasons = "void", [str(e)]
            try:
                again = self.mend()
            except SL.Broken as b:
                self.broken, reasons = b, reasons + [str(b)]
        row = {**self.told(p, outcome, reasons, began), **before} if p else {"name": name, "outcome": outcome, "reasons": reasons, **before}
        if again:
            row["opened_again"] = True                   # (from before the part: nothing of it is there to take off)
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

    def play(self) -> None:
        self.away: list = []
        todo, again = list(self.names), []
        while todo or again:
            second = not todo
            name = (again if second else todo).pop(0)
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
                if row["outcome"] == "void":
                    again.append(name)
            self.log(f"{name}: {row['outcome'].upper()}: {'; '.join(row['reasons'])}")
            self.write(self.result())
            if self.broken:
                raise self.broken

    def after(self) -> None:
        """Each failed danger once more, alone, from its own save, in a game of its own (scenario_bench run)."""
        self.clear(keep=[r.get("save") for r in self.rows])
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
            alone = f"{name}-alone-{getattr(self.slot, 'run_id', 'run')}.json"
            out = Path(self.out).with_name(f"{Path(self.out).stem}-{alone}") if self.out else Path(self.slot.rundir) / alone
            if out.exists():
                row["alone"] = {"outcome": "void", "reasons": [f"{out} is there already"]}
                continue
            cmd = self.bench.run_cmd(name, {"slot_dir": str(self.slot.slot), "game_dir": str(self.slot.game), "save": row["save"]}, out, 0,
                                     ARGS.get(name) or {}) + ["--how"]
            with self.bench.Stop("Stopping: the run at work closes its game first.") as stop:
                code = stop.wait((self.popen or subprocess.Popen)(cmd))
                asked = stop.asked
            try:
                r = json.loads(out.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                r = {"scenario": name, "outcome": "void", "reasons": [f"no result was written ({type(e).__name__})"]}
            if not isinstance(r, dict) or r.get("scenario") != name or SL.EXIT.get(r.get("outcome")) != code and r.get("outcome") != "void":
                r = {"outcome": "void", "reasons": [f"the result does not fit its run (exit code {code}): not believed"]}
            row["alone"] = {k: r.get(k) for k in ("outcome", "reasons", "how", "deaths", "minutes", "run_id")} | {"result": str(out)}
            if row["alone"]["outcome"] == "pass":
                self.slot.drop(row.pop("save"), closed=True)
            self.write(self.result())
            if asked:
                return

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
