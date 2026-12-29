"""(0.115) The staging check: may these scenes be staged on the save that is loaded, asked before any is played.

Each is asked dry (lua/ai-feat-scenario.lua: every staging answers `dry` and touches nothing). A refuge or a second line is
looked for by the AI's own search, one way in after another (lua/ai-scenario-scenes.lua sites). What is found:

    can      it may be staged now
    never    it fits nowhere on this save, with the reason of each place: void, and not played
    refused  not now; it may be otherwise when its turn comes: played after the others
    looking, unknown   no word on it: played as if nothing had been asked

It decides when a scene is played and whether its time is spent, never how it is judged. The gauntlet asks for all its scenes
(scenario_gauntlet check), a single run for its own, and the first run of a batch for the rest of the batch too (scenario_bench).
"""

from __future__ import annotations

from scenario_defs import SCENARIOS

POLL_S = 3.0
QUICK_S, SITES_S = 6, 60        # real seconds: a single run's check; one with a refuge or a line to look for


def scene(name: str) -> str:
    return name.split(":")[0]


def sited(name: str) -> bool:
    return SCENARIOS[scene(name)]["when"].get("ready") in ("line", "refuge")


def words(r: dict) -> str:
    return str(r.get("error") or r.get("refused") or "no reason given")[:300]


def rows(r: dict, key: str) -> list:
    return [x for x in r.get(key) or [] if isinstance(x, dict)] if isinstance(r.get(key), list) else []


class Check:
    def __init__(self, slot, names, args: dict, clock, sleep, log):
        self.slot, self.names, self.args = slot, list(names), args
        self.clock, self.sleep, self.log = clock, sleep, log
        self.sites: dict = {}
        self.elsewhere: dict = {}                # {"line": "x,y,z"}: behind another way in than the AI's own rule takes
        self.said: dict = {}

    def one(self, name: str) -> tuple[str, str]:
        sc = SCENARIOS[scene(name)]
        kind = sc["when"].get("ready")
        if sited(name):
            return self.ask_sites(kind)
        if kind or not sc["stage"]:
            return "unknown", f"the {kind} has to be built first" if kind else "nothing is staged"
        op, args = sc["stage"]
        r = self.slot.ask(op, args={**args, **(self.args.get(name) or self.args.get(scene(name)) or {})}, dry=True)
        if r.get("ok") is True:
            return "can", ""
        if r.get("never"):                       # (0.119: the ground itself refuses)
            return "never", words(r)
        return ("refused" if r.get("rejected") and not r.get("unmarked") else "unknown"), words(r)

    def ask_sites(self, kind: str) -> tuple[str, str]:
        """Every place for a refuge or a line, one an asking. Its answer holds for every scene that needs one: asked again, the
        game would begin the whole search anew."""
        got = self.sites.setdefault(kind, {"no": {}})
        if "said" not in got:
            said = self.look_for(kind, got)
            if said[0] not in ("can", "never"):
                return said
            got["said"] = said
        return got["said"]

    def look_for(self, kind: str, got: dict) -> tuple[str, str]:
        if "all" not in got:
            r = self.slot.ask("sites", args={"what": kind}, dry=True)
            if r.get("ok") is not True:
                return "looking" if r.get("rejected") else "unknown", words(r)
            if r.get("stands"):
                return "can", "one stands already"
            if kind == "refuge":
                return self.row_says(kind, None, rows(r, "rows"))
            got["all"] = {w["at"]: w.get("ai") is True for w in rows(r, "ways")}
            got["ungated"] = r.get("ungated")
        if not got["all"]:                       # (gates are built in the days between: asked again, and played after the others)
            del got["all"]
            return "refused", "the fort has no gated way in from the surface yet"
        for at in got["all"]:
            if at in got["no"]:
                continue
            r = self.slot.ask("sites", args={"what": kind, "at": at}, dry=True)
            if r.get("ok") is not True:
                return "looking", words(r)
            if r.get("stands"):                      # (built while it was asked)
                return "can", "one stands already"
            return self.row_says(kind, at, rows(r, "rows"))
        words_ = "; ".join(f"at {at}: {why}" for at, why in got["no"].items())
        if got["ungated"] not in (0, None):      # (a way in with no gate yet may be the place: they are asked for again)
            del got["all"]
            return "refused", f"{words_}; {got['ungated']} way(s) in have no gate that shuts yet"
        return "never", words_

    def row_says(self, kind: str, at: str | None, found: list) -> tuple[str, str]:
        row = found[0] if found else {}
        if row.get("searching") or not row:
            return "looking", str(row.get("why") or "its place is still looked for")
        if row.get("ok") is True:
            if at and not self.sites[kind]["all"][at]:   # (behind a drawbridge: the AI's own rule never builds one there)
                self.elsewhere[kind] = at
            return "can", f"at {at}" if at else ""
        if at is None:
            # (0.117) a search that ran out of time says nothing of the ground
            return "looking" if "took too long" in str(row.get("why")) else "never", str(row.get("why"))
        self.sites[kind]["no"][at] = str(row.get("why"))
        return "looking", str(row.get("why"))

    def run(self, facts, most: float) -> "Check":
        """Asked till all have answered, `most` real seconds at most. facts(): the bench's own look, which ends a run whose
        game stands still or whose AI is gone, as anywhere."""
        began, wait = self.clock(), list(self.names)
        while wait:
            facts()
            for n in list(wait):
                try:
                    self.said[n] = self.one(n)
                except Exception as e:  # noqa: BLE001  (a slow frame: no word on the scene)
                    self.said[n] = ("looking", f"{type(e).__name__}: {str(e)[:160]}")
                if self.said[n][0] not in ("looking", "refused"):
                    wait.remove(n)
            if not wait or self.clock() - began >= most:
                break
            self.sleep(POLL_S)
        self.tell(self.clock() - began)
        return self

    def tell(self, took: float) -> None:
        self.log(f"The staging check ({took:.0f} s): {sum(how == 'can' for how, _ in self.said.values())} of {len(self.names)} can be staged now")
        for n, (how, why) in self.said.items():
            if how == "never":
                self.log(f"  {n}: cannot be staged on this save, not played: {why}")
            elif how != "can":
                self.log(f"  {n}: {'refused for now' if how == 'refused' else 'not known'}: {why}")
        for kind, at in self.elsewhere.items():
            self.log(f"  the {kind} is built at {at}: none fits where the AI would put it "
                     f"({'; '.join(self.sites[kind]['no'].values()) or 'no way in without a drawbridge'})")

    @property
    def never(self) -> dict:
        return {n: why for n, (how, why) in self.said.items() if how == "never"}

    @property
    def later(self) -> set:
        return {n for n, (how, _why) in self.said.items() if how == "refused"}

    @property
    def staging(self) -> dict:
        return {n: {"says": how, **({"why": why} if why else {})} for n, (how, why) in self.said.items()}
