"""(0.110, package 5.1) The siege proving ground: army after army of DF's own through the years on one copy of a grown
fort (brain/scenario_long.py has the game, the quiet between two, the saves, the command line).

    python brain\\scenario_bench.py ground --slot-dir ... --game-dir ... --save (a grown fort's) --out ... [--armies 8] [--gap 84]

Each army is DF's own event (lua/ai-scenario-siege.lua), a season after the last, the civilisations that can walk here in
turn (goblins, humans, elves ...); digging allowed, and from the first day. The variants in turn:
    plain    nothing is held back
    inside   no squad out and no surface gate shut until an invader is inside: the breach is tried
    reload   plain, and once a gate is seen shut with the army here: saved, closed, opened again; is it still shut, does the
             siege go on. Needs a game folder of the bench's own (make-game)

One line an army: who, how many, killed, lost, days shut, breaches, the kills by trap and by archer, civilians in the refuge.
    held       it came and went, nobody ever got in; or it still sat outside after ARMY_DAYS, nobody ever in
    breached   somebody got in, and the fort dealt with it (brain/scenario_siegerun.py's rule)
    fail       a quarter dead, no alarm in a day, a breach not seen or not answered, a gate that did not outlast the save
    parley, no army, raid, void    no line that counts: the next army is asked for at once
The ground passes with `--armies` lines that count and no fail (0.118y: or ENOUGH of them when its --minutes are over). A fort with half its people gone ends it.

(0.112) One command of the bench that breaks, or one army that can't be asked for, costs that army and not the night
(tests/test_112_siege_ground.py breaks every command at every call): any error is that army's void line; a fort worn
down under 60 people is still sent armies (MIN_CITIZENS); ambushers still in hiding are taken off before the next; a
civilisation that failed to send is asked again after one that came, and all of them once more a season later; a variant
void twice gives way to the plain one; a game that broke is opened again RELOADS_MAX times an army, not a night.

(0.118h) Only the fort's foes are asked: goblins, and who is at war with it in the save (`foes`). The night of 27 Dec
asked four civilisations in turn; the three human ones were at peace (relation NoContact, Peace) until the staging
declared the war itself: 12 of their armies asked for a parley, 2 never came, 62 of 193 minutes and 15 of 20 turns gone.
"""

from __future__ import annotations

import scenario_long as SL
from scenario_defs import DAY, as_list, missing_evidence, shut_ids
from scenario_siegerun import breaches, not_known
from util import as_dict as _d, is_int

VARIANTS = ("plain", "inside", "plain", "reload")
PARLEY_DAYS = 2
ARMY_DAYS = 90                  # from the asking to the end of it
SAT_DAYS = 28                   # an army outside so long at the end of that, nobody ever in: held
UNREAD_TICKS = 600              # so long without knowing the inside, the army here: "nobody got in" is not known
NO_ARMY_MAX = 2                 # a civilisation that sent none twice together is not asked again...
NO_ARMY_ROUNDS = 2              # ...but all of them once more, a season later
MIN_CITIZENS = 20               # (0.112) the staging's own floor is 60: a fort worn down to 58 was refused every army after
CIVS_TRIES = 4
SAME_VOID_MAX = 2               # a variant that gave no line so often together: the plain one
ERRORS_MAX = 5                  # armies in a row that broke off by an error of the bench itself: the night ends
ENOUGH = 5                      # (0.118y) its time over with so many lines that count and no fail: they stand. Since an army over 50 is judged whole,
                                # the gate is held at bad odds and a siege can last its 90 days: some 50 minutes an army, not 10
COUNTS = ("held", "breached", "fail")
AT_PEACE = ("Peace", "NoContact", "Alliance")   # (0.118h) DF's words for who is no enemy; a word not told is no peace


def merge_how(a, b) -> dict:
    """The counts before a save and after its load as one: sums, the first of the firsts, the best of the bests."""
    a, b = _d(a), _d(b)
    if not a or not b:
        return a or b
    # (0.118o) the second record counts its ticks from the load: moved on by those of the first
    dt = a.get("ticks") or 0

    def on(x):
        return {**x, "after": x["after"] + dt} if isinstance(x, dict) and is_int(x.get("after")) else x
    b = {k: on(v) if k in ("contact", "civilian", "alarm", "sent") else [on(x) for x in v] if k in ("lost", "gates") and isinstance(v, list) else v for k, v in b.items()}
    out = {**b, **{k: a[k] for k in ("contact", "civilian", "alarm", "sent") if a.get(k)}}
    if out.get("sent"):
        out["sent"] = {**out["sent"], "most": max(_d(x.get("sent")).get("most") or 0 for x in (a, b))}
    # (who died between the save and the closing lives again: his second death is the one that stands; a gate's first closing)
    for k, first, then in (("lost", b, a), ("gates", a, b)):
        rows = [x for x in as_list(first.get(k)) if isinstance(x, dict)]
        rows += [x for x in as_list(then.get(k)) if isinstance(x, dict) and x.get("id") not in {y.get("id") for y in rows}]
        if rows:
            out[k] = sorted(rows, key=lambda x: x.get("after") or 0)
    for k in ("ticks", "alone", "shut", "opened"):
        out[k] = (a.get(k) or 0) + (b.get(k) or 0)
    out["most"] = max(a.get("most") or 0, b.get("most") or 0)
    if a.get("nearest") is not None:
        out["nearest"] = min(a["nearest"], b.get("nearest") if b.get("nearest") is not None else a["nearest"])
    for k in ("ends", "causes", "credit"):
        x, y = _d(a.get(k)), _d(b.get(k))
        out[k] = {w: (x.get(w) or 0) + (y.get(w) or 0) for w in {**x, **y}}
    r = [x for x in (_d(a.get("refuge")), _d(b.get("refuge"))) if x]
    if r:
        out["refuge"] = max(r, key=lambda x: x.get("most") or 0)
    return out


CREDIT = {"trap": "trap", "cage": "cage", "bridge": "under a bridge", "post": "from a post", "gate": "at a gate", "inside": "inside", "field": "in the field",
          "not_read": "place not read"}


def foes(civs: list) -> list:
    """(0.118h) Goblins first, then who is at war with the fort; those at peace only where nobody else can walk here."""
    foe = [c for c in civs if c.get("race") == "GOBLIN" or c.get("relation") not in AT_PEACE]
    return sorted(foe or civs, key=lambda c: c.get("race") != "GOBLIN")


def credited(c) -> str:
    """(0.118) "trap 3, at a gate 5": which part of the defence had them (lua/ai-scenario-how.lua, credit)."""
    return ", ".join(f"{w} {_d(c)[k]}" for k, w in CREDIT.items() if _d(c).get(k)) or "-"


class Ground(SL.Long):
    title = "siege_ground"

    def __init__(self, bench, slot, armies: int = 8, gap: float = 84, variants=VARIANTS, **kw):
        super().__init__(bench, slot, **kw)
        self.armies, self.gap, self.variants = armies, gap, tuple(variants)
        ground = self

        class Army(self.Part):
            """One army: the siege's own rule, a parley waited out no longer than PARLEY_DAYS, the gate over a save."""

            variant, how_before, gate, parley = "plain", None, None, None
            broke = False                                 # (0.118v) its watching ended before its days or the army did

            def verdict(self):
                tr = self.track
                g = _d(getattr(tr, "siege", None))
                if is_int(g.get("parley")) and tr.now > g["parley"] + PARLEY_DAYS * DAY and not g.get("breach"):
                    self.parley = f"the army asks for a parley and has waited {(tr.now - g['parley']) / DAY:.1f} days"
                    return "void", [self.parley]
                if self.variant == "reload" and self.gate is None and g.get("state") == "here":
                    ground.gate_over_save(self, g)
                if self.gate and self.gate.get("lost"):
                    return "void", [f"after the load: {self.gate['siege']}"]
                return super().verdict()
        self.Army = Army

    def gate_over_save(self, p, g: dict) -> None:
        """A gate shut and an army before it: saved, closed, opened again."""
        tr = p.track
        shut = shut_ids(tr.last)
        mine = (shut or set()) - (tr.base_shut or set())
        if not mine:
            return
        save = self.saved("gate-shut")
        if not save:
            p.gate = {"tried": False, "why": self.slot.info.get("not_saved")}
            return
        # (the game ran on while it was saved: only a gate shut before and after it was shut in the save)
        try:
            mine &= shut_ids(self.slot.ask("watch", units=[])) or set()
        except Exception as e:  # noqa: BLE001
            self.log(f"The gates after the save: {type(e).__name__}: {str(e)[:120]}")
            mine = set()
        if not mine:
            p.gate = {"tried": False, "why": "no gate stood shut before and after the save"}
            self.drop(save)
            return
        p.gate = {"tried": True, "shut": sorted(mine), "day": tr.day(), "after": None}
        p.how_before = merge_how(p.how_before, tr.last.get("how"))

        def loaded():                                     # (the fort loaded, no overseer yet)
            f = self.slot.ask("watch", units=[], siege=True)
            now = shut_ids(f) if f.get("ok") is True else None
            p.gate["after"] = None if now is None else sorted(now & mine)
            r = self.slot.ask("siege_resume", args={"siege": g, "counted": as_list(_d(tr.last.get("how")).get("counted"))}, how=True)
            on = r.get("ok") is True and is_int(r.get("alive")) and r["alive"] > 0
            p.gate["siege"] = "goes on" if on else str(r.get("error") or "whether the army is still there was not told")
            p.gate["alive"], p.gate["lost"] = r.get("alive"), not on
            here = set(as_list(f.get("citizens")))        # (who died between the save and the closing lives again)
            tr.deaths[:] = [d for d in tr.deaths if d["id"] not in here]
            if p.how_before.get("lost"):                    # (0.118o)
                p.how_before["lost"] = [x for x in p.how_before["lost"] if x.get("id") not in here]
        self.last_save = save
        self.slot.reload(save, loaded)
        p.tick = p.moved_at = p.good_at = None            # (the date stands a little before the closing)
        tr.note("saved, closed and opened again", shut=p.gate["shut"], after=p.gate["after"], siege=p.gate["siege"])

    def saved(self, label: str):
        """A copy of the game now, or None: a save that breaks (the disk, a slow answer) is no end of the army."""
        try:
            return self.slot.save_now(label)
        except self.bench.Void:
            raise
        except Exception as e:  # noqa: BLE001
            self.slot.info["not_saved"] = f"{type(e).__name__}: {str(e)[:160]}"
            self.log(f"Not saved: {self.slot.info['not_saved']}")
            return None

    # one army

    def line(self, p, civ: dict, outcome: str, reasons: list, began: float) -> dict:
        row = self.told(p, outcome, reasons, began)
        row.update(name=f"{len(self.rows) + 1} {str(civ.get('race') or '?').lower()}", civ=civ.get("name"), race=civ.get("race"), variant=p.variant)
        tr = p.track
        if tr is None:
            return {**row, "kind": "void"}
        g = _d(getattr(tr, "siege", None))
        how = row["how"] = merge_how(p.how_before, tr.last.get("how"))
        how.pop("counted", None)
        ends = _d(how.get("ends"))
        killed = sum(n for k, n in ends.items() if k != "caged")
        soldiers = sum(1 for d in tr.deaths if d.get("soldier"))
        row.update(army=g.get("total") or 0, killed=killed, caged=ends.get("caged") or 0, lost=len(tr.deaths), lost_soldiers=soldiers,
                   lost_civilians=len(tr.deaths) - soldiers, days_shut=round((how.get("shut") or 0) / DAY, 1),
                   breaches=g.get("breaches") or int(bool(g.get("breach"))), trap_kills=(ends.get("trap") or 0) + (ends.get("caged") or 0),
                   archer_kills=ends.get("archer") or 0, refuge=how.get("refuge"), digs=g.get("digs"), races=g.get("races"), roles=g.get("roles"),
                   on_map_days=round((g["last_seen"] - g["arrived"]) / DAY, 1) if is_int(g.get("arrived")) and is_int(g.get("last_seen")) else None,
                   credit=how.get("credit"), gate=p.gate, siege_at_day=tr.day(g["arrived"]) if is_int(g.get("arrived")) else None, parley=p.parley or None)
        row["kind"] = self.kind(p, g, outcome)
        if row["kind"] == "void":
            row["reasons"] += [x for x in self.unseen(p, g) if x not in row["reasons"]]
        if p.gate and p.gate.get("tried") and p.gate["after"] is None and row["kind"] in ("held", "breached"):
            row["kind"] = "void"
            row["reasons"] = ["whether the gates stood shut after the load could not be read"] + row["reasons"]
        elif p.gate and p.gate.get("tried") and p.gate["after"] not in (None, p.gate["shut"]) and row["kind"] != "fail":
            row["kind"] = "fail"
            row["reasons"] = [f"the gates {p.gate['shut']} were shut at the save and {p.gate['after']} of them after the load"] + row["reasons"]
        return row

    @staticmethod
    def kind(p, g: dict, outcome: str) -> str:
        """What the siege's verdict means here: the fort that held is a line that counts, not a void one.
        But never on evidence that isn't there."""
        if outcome == "fail":
            return "fail"
        if p.gate and p.gate.get("lost"):
            return "void"
        if p.parley or outcome == "void" and is_int(g.get("parley")) and not g.get("breach"):
            return "parley"
        if is_int(g.get("errors")) and g["errors"] >= 20:
            return "void"                                # (0.112: the look broke: not the civilisation's doing)
        if g.get("state") == "no_army" or not is_int(g.get("arrived")):
            return "no army"
        if not g.get("sieges"):
            return "raid"
        if outcome == "pass":
            return "breached"
        if Ground.unseen(p, g) or getattr(p, "broke", False) and g.get("state") != "over":
            return "void"                                # (0.118v: 28 days before the gate and then the game broke: no siege sat out)
        # (0.112: still outside at the end of its days, and nobody ever in: a siege sat out is a siege held)
        sat = g.get("state") == "here" and not g.get("inside") and g["last_seen"] - g["arrived"] >= SAT_DAYS * DAY
        if g.get("state") != "over" and not sat or g["last_seen"] - g["arrived"] < DAY / 2:
            return "void"
        # (cleared between two reports of the AI's: whether it answers is untested there, but the fort did deal with it)
        return "held" if not g.get("breach") else "breached" if is_int(_d(g["breach"]).get("cleared")) else "void"

    @staticmethod
    def unseen(p, g: dict) -> list:
        """What is missing to say that the fort held, or dealt with them."""
        bad = missing_evidence(p.track, getattr(p, "ai", None) or {})
        if is_int(g.get("errors")) and g["errors"] >= 20:
            bad.append("the look at the siege broke")
        if not g.get("breach") and (g.get("unread_for") or 0) >= UNREAD_TICKS:
            bad.append(f"where the inside is was not read for {g['unread_for']} ticks with the army here")
        dark = not_known(p.track, g) if g.get("unread") or any(b.get("unread") for b in breaches(g)) else None      # (0.119)
        return bad + ([dark] if dark else [])

    def army(self, civ: dict, variant: str) -> dict:
        began, p, again, hid = self.clock(), None, False, []
        self.slot.begin_part("smoke")
        try:
            _f, why, before = self.settle()
            if why:
                return {"name": f"{len(self.rows) + 1} {str(civ.get('race')).lower()}", "variant": variant, "kind": "void", "reasons": [why], **before}
            hid = self.tidy(ids=[], all=True, invaders=True)      # (0.112: an ambusher in hiding is an attack under way)
            save = self.saved("ground")
            if save:
                if self.spare:
                    self.drop(self.spare)
                self.spare = self.last_save = save
            self.slot.begin_part("siege")
            args = {"way": "event", "civ": civ["id"], "dig_days": 0, "min_citizens": MIN_CITIZENS, **({"hold": "inside"} if variant == "inside" else {})}
            p = self.Army("siege", days=ARMY_DAYS, args=args)
            p.variant = variant
            outcome, reasons = p.watch()
        except Exception as e:  # noqa: BLE001  (0.112: Void, or any fault of the bench's own: this army's, not the night's)
            ours = isinstance(e, self.bench.Void)
            outcome, reasons = "void", [str(e) if ours else f"{type(e).__name__}: {str(e)[:200]}"]
            if p is not None:
                p.broke = True
            self.errors_run = 0 if ours else self.errors_run + 1
            if not ours:
                import traceback
                self.slot.info.setdefault("errors_told", []).append(traceback.format_exc()[-1200:])
                del self.slot.info["errors_told"][:-ERRORS_MAX]
            try:
                again = self.mend(e)
            except SL.Broken as b:
                self.broken, reasons = b, reasons + [str(b)]
            except Exception as b:  # noqa: BLE001
                reasons.append(f"not mended: {type(b).__name__}: {str(b)[:160]}")
        else:
            self.errors_run = 0
        bare = {"name": f"{len(self.rows) + 1} {str(civ.get('race')).lower()}", "variant": variant, "kind": "void", "reasons": reasons}
        if p is None:
            return bare
        try:
            row = self.line(p, civ, outcome, reasons, began)
        except Exception as e:  # noqa: BLE001
            row = {**bare, "reasons": reasons + [f"its line could not be written: {type(e).__name__}: {str(e)[:160]}"]}
        if hid:
            row["hid_before"] = len(hid)
        if again:                                         # (from before this army was asked for, or the gate's own save)
            row["opened_again"] = True
        if not self.broken:
            row["taken_off"] = len(self.tidy(ids=[], all=True, invaders=True))
        return row

    def drop(self, save) -> None:
        try:
            self.slot.drop(save)
        except Exception as e:  # noqa: BLE001  (a file held open: it stays till the end)
            self.log(f"A copy is not deleted yet: {type(e).__name__}: {str(e)[:120]}")

    broken = spare = None
    errors_run = 0

    def wait(self, days: float) -> None:
        p, start = self.Part("smoke"), None
        while True:
            f = p.facts()
            if f:
                start = self.tick if start is None else start
                if self.tick - start >= days * DAY:
                    return
            left = self.left()
            if left is not None and left <= 0:
                return                                    # (play() tells it before the next army)
            self.sleep(self.bench.POLL_S)

    def play(self) -> None:
        every = self.civs()
        civs = foes(every)
        if len(civs) < len(every):
            self.log("Not asked, at peace with the fort (they come to talk): "
                     + ", ".join(f"{c.get('name')} ({c.get('race')})" for c in every if c not in civs))
        had, none, turn, civ, rounds, voids = None, {}, 0, None, 1, {}
        while self.counted() < self.armies:
            if turn >= 2 * self.armies + 4:
                self.stopped = f"{turn} armies asked for"
                return
            left_civs = [c for c in civs if none.get(c["id"], 0) < NO_ARMY_MAX]
            if not left_civs:
                if rounds >= NO_ARMY_ROUNDS or not self.counted():
                    self.stopped = "no civilisation sends an army any more"
                    return
                rounds, none = rounds + 1, {}
                self.log("No civilisation sent an army: all are asked once more, a season later")
                self.rest()
                continue
            if self.unsettled >= SL.UNSETTLED_MAX:
                self.stopped = f"no quiet fort before {SL.UNSETTLED_MAX} armies in a row"
                return
            left, need = self.left(), self.minutes_for()
            if left is not None and need > left:
                self.stopped, self.timed = f"another army needs about {need:.0f} real minutes, {max(0, left):.0f} left", True
                return
            civ, variant = left_civs[turn % len(left_civs)], self.variants[self.counted() % len(self.variants)]
            if voids.get(self.counted(), 0) >= SAME_VOID_MAX:
                variant = "plain"
            turn += 1
            self.log(f"--- army {len(self.rows) + 1}: {civ.get('name')} ({civ.get('race')}), {variant}")
            row = self.army(civ, variant)
            self.rows.append(row)
            if row["kind"] == "no army":
                none[civ["id"]] = none.get(civ["id"], 0) + 1
            elif row["kind"] != "void":
                none.pop(civ["id"], None)
            if row["kind"] == "void":
                voids[self.counted()] = voids.get(self.counted(), 0) + 1
            elif row["kind"] in COUNTS:
                self.reloads = 0
            self.log(f"{row['name']}: {row['kind'].upper()}: {'; '.join(map(str, row['reasons']))}")
            try:
                self.write(self.result())
            except OSError as e:                              # (looked at just then: written after the next army)
                self.log(f"The result is not written yet: {e}")
            if self.broken:
                raise self.broken
            if self.errors_run >= ERRORS_MAX:
                self.stopped = f"{ERRORS_MAX} armies in a row broke off by an error of the bench: {row['reasons'][0]}"
                return
            if row.get("citizens"):
                had = had or row["citizens"]
                if row["citizens"] - row.get("lost", 0) < had / 2:
                    self.stopped = f"half the fort is gone ({row['citizens'] - row['lost']} of {had} left)"
                    return
            if row["kind"] in COUNTS and self.counted() < self.armies:
                self.rest()

    def rest(self) -> None:
        """The season between two armies; what breaks in it is mended, and the next army asked for."""
        try:
            self.wait(self.gap)
        except Exception as e:  # noqa: BLE001  (Void, or a fault of the bench's own)
            self.log(f"Between two armies: {type(e).__name__}: {str(e)[:200]}")
            self.mend(e)

    def civs(self) -> list:
        """Who can walk here, asked CIVS_TRIES times (a slow frame right after the load was the whole night's end)."""
        why = None
        for i in range(CIVS_TRIES):
            if i:
                self.sleep(10)
            try:
                r = self.slot.ask("siege", args={"way": "event", "min_citizens": MIN_CITIZENS}, dry=True)
            except Exception as e:  # noqa: BLE001
                why = f"{type(e).__name__}: {str(e)[:160]}"
                continue
            civs = [c for c in as_list(r.get("civs")) if isinstance(c, dict) and c.get("id") is not None]
            if r.get("ok") is True and civs:
                return civs
            why = r.get("error") or r.get("refused") or "no civilisation can walk here"
            if r.get("rejected"):        # (0.118: something about in the save's first minute was the night's end after 40 seconds)
                _f, not_quiet, _told = self.settle()
                why = not_quiet or why
        raise self.bench.Void(f"no army can be asked for: {why}")

    stopped, timed = None, False

    def minutes_for(self) -> float:
        """An army and the season before the next, by what the last ones took (else 0.2 minutes a day)."""
        days = [r["days"] + (r.get("waited_days") or 0) for r in self.rows if r.get("days")]
        if days and self.tick and self.first_tick and self.tick > self.first_tick:
            return (self.clock() - self.began) / 60 / ((self.tick - self.first_tick) / DAY) * (sum(days) / len(days) + self.gap / 2)
        return 0.2 * (30 + self.gap / 2)

    def after(self) -> None:
        self.clear()

    # the whole

    def counted(self) -> int:
        return sum(1 for r in self.rows if r["kind"] in COUNTS)

    def verdict(self) -> tuple[str, list[str]]:
        n, bad = self.counted(), [r["name"] for r in self.rows if r["kind"] == "fail"]
        other = [r["name"] + " (" + r["kind"] + ")" for r in self.rows if r["kind"] not in COUNTS]
        words = [f"{n} armies fought of {self.armies} wanted: {sum(r.get('killed') or 0 for r in self.rows)} killed, "
                 f"{sum(r.get('lost') or 0 for r in self.rows)} lost"]
        sums: dict = {}
        for r in self.rows:
            for k, v in _d(r.get("credit")).items():
                sums[k] = sums.get(k, 0) + v
        words += [f"they ended: {credited(sums)}"] if sums else []
        words += [f"failed: {', '.join(bad)}"] if bad else []
        words += [f"not counted: {', '.join(other)}"] if other else []
        words += [self.stopped] if self.stopped else []
        return ("fail" if bad else "pass" if n >= self.armies or self.timed and n >= ENOUGH else "void"), words

    def table(self) -> str:
        head = ("army", "variant", "result", "size", "killed", "lost", "shut", "breaches", "traps", "archers", "refuge", "ended")
        rows = [head]
        for r in self.rows:
            ref = _d(r.get("refuge"))
            rows.append((r["name"], r.get("variant") or "-", r["kind"], *(str(r[k]) if r.get(k) is not None else "-" for k in
                         ("army", "killed", "lost", "days_shut", "breaches", "trap_kills", "archer_kills")),
                         f"{ref.get('most')} of {ref.get('of')}" if ref else "-", credited(r.get("credit"))))
        w = [max(len(x[i]) for x in rows) for i in range(len(head))]
        lines = ["  ".join(f"{v:{w[i]}}" for i, v in enumerate(x)).rstrip() for x in rows]
        why = [f"{r['name']}: {'; '.join(map(str, r['reasons']))}" for r in self.rows if r["kind"] not in ("held", "breached")]
        return "\n".join([lines[0], "-" * len(lines[0]), *lines[1:], *([""] + why if why else [])])
