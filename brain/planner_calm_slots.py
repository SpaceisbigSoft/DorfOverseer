"""(0.109 calm slots) A quiet fort's extra action slots, for the steps that waited longest.

The limit (3 ordinary slots, 4 from 50 dwarves, 5 from 80) was one number for a siege and for a
peaceful summer. What it protects, measured over 11,019 game days of twelve forts (0.105.150,
perf.jsonl beside the journals): one more action a day costs 0.14 s of bridge time and 0.35 ticks a
second of 100; the report costs 0.5 to 1.2 s. DF's own FPS does not follow the job count (r 0.03
over 142 reports). So what is left to guard against is a flood of jobs the dwarves can't get
through, and noise beside a danger.

In a calm fort up to upkeep_calm_slots steps a cycle go beside the limit:
  * only steps the limit held last cycle (upkeep_calm_wait cycles in a row), the longest wait first (a
    survival or defence step before the others, one slot always left to the others), so nothing
    fresh goes past a step that waited, the ordinary slots are given exactly as before, and every
    step held gets its turn;
  * none that sends soldiers, opens a gate or a seal, hunts, kills or convicts, or goes to meet a danger (NOT_SPED, NOT_SPED_RULES);
  * never beside a danger, a siege, the alarm, shut gates, a tantrum, a crisis or a slow game;
    what the report does not say counts as not calm.
The brake: with upkeep_calm_jobs jobs a dwarf or more waiting only steps that make no job
(planner_slot_order.free and LIGHT) have these slots, and one new level a cycle at most.

upkeep_calm_on False: as before. The half-hourly "upkeep" journal line says `calm_slots` (given
since the last line) and `calm` (why none are given now)."""

from __future__ import annotations

import planner_slot_order as _so
from digest import _d

DEFAULTS = {
    "upkeep_calm_on": True,
    "upkeep_calm_slots": 3,     # steps a cycle beside the limit in a calm fort
    "upkeep_calm_wait": 1,      # cycles in a row the limit held a step before it may have one (3: 2.0 cycles' mean wait, 1: 1.4)
    "upkeep_calm_jobs": 25,     # jobs a dwarf in the job list: from here no more job-making steps beside the limit
}
# action kinds that are never sped up by a quiet spell: soldiers, gates and seals, blood, courts
NOT_SPED = frozenset({
    "squad_orders", "squad_station", "guard_gate", "archer_post", "hunt_send", "hunters", "send_mission", "mission_way",
    "mission_pets", "expel_dwarf", "squad_swap", "open_gates", "close_threatened_gates", "pull_gate", "clear_gate",
    "unstick_gate", "stair_wall", "arm_gates", "open_entrance", "cut_entrance", "way_out_open", "close_world", "slaughter_one",
    "convict", "release_prisoners", "pit_prisoners", "killer_cell", "cleanup_units", "lure_open", "build_lure",
    "build_killzone", "seal_cavern", "civ_alert", "cavern_way", "cross_cavern", "drop"})
# rules that go to meet a danger, whatever the step
NOT_SPED_RULES = frozenset({
    "hunt", "beast_hunt", "killzone", "killzone_parts", "lure_build", "lure_open", "lure_archer", "invite_siege",
    "invite_beast", "cavern_way_build", "cavern_way_open", "cavern_logging", "cavern_farm", "crossing", "deep_descent",
    "mission", "mission_pets", "mission_way", "contact", "tame_wild", "expel", "prisoner_pit", "soldier_swap"})
# beside planner_slot_order.FREE_ACTIONS: they set or look something up and make no job
LIGHT = frozenset({
    "paint_traffic", "restrict_water", "survey_water", "scan_entrances", "assign_labor", "appoint", "recreation",
    "social_places", "bench_caps", "idle_crafting", "sync_offices", "assign_room", "relieve_haulers", "add_haulers",
    "trim_labor", "narrow_detail", "squad_routine"})


def cfg_of(cfg, key):
    v = _d(cfg).get(key)
    return DEFAULTS[key] if v is None else v


def _n(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def why_not(state, memory, cfg) -> str | None:
    """Why the fort has no calm-time slots now (None: it has)."""
    s = _d(state)
    if not cfg_of(cfg, "upkeep_calm_on") or int(cfg_of(cfg, "upkeep_calm_slots")) <= 0:
        return "switched off"
    if s.get("civ_alert") is not False:
        return "the alarm is up" if s.get("civ_alert") else "the alarm was not read"
    o = s.get("others_on_map")
    if (not isinstance(o, dict) or _n(o.get("threats_that_can_reach_dwarves")) is None
            or {"others_on_map", "threats", "dwarves", "jobs", "military"} & set(_d(s.get("_errors")))):
        return "the threats were not read"
    if s.get("urgent_pace"):
        return "an urgent cycle"
    if s.get("fps_low"):
        return "the game runs slowly"
    if _d(getattr(memory, "crisis", None)).get("why"):
        return "a crisis"
    from fresh_start import calm_verdict
    why, _ = calm_verdict(s, memory)
    return why[0] if why else None


def flooded(state, cfg) -> bool:
    """The job list is longer than the dwarves get through (or was not read)."""
    jobs, n = _n(_d(_d(state).get("jobs")).get("total")), _n(_d(_d(state).get("dwarves")).get("total"))
    return jobs is None or not n or jobs >= n * float(cfg_of(cfg, "upkeep_calm_jobs"))


def light(p) -> bool:
    return _so.free(p) or _so._act(p).get("type") in LIGHT


def _level(p) -> bool:
    return _so._act(p).get("type") == "start_project"


class Calm:
    """One cycle's calm-time slots (planner_upkeep.Slots)."""

    def __init__(self, state, memory, cfg):
        self.why = why_not(state, memory, cfg)
        self.room = 0 if self.why else int(cfg_of(cfg, "upkeep_calm_slots"))
        self.flood = bool(self.room) and flooded(state, cfg)
        self.wait = max(1, int(cfg_of(cfg, "upkeep_calm_wait")))
        self.turn: set = set()
        self.line: dict = {}         # key -> (vital, a new level), the longest wait first
        self.given = 0
        self.other = False           # a step that is neither survival nor defence had one
        self.level = False           # a new level begun this cycle

    def may(self, p) -> bool:
        return (_so._act(p).get("type") not in NOT_SPED and getattr(p, "rule", None) not in NOT_SPED_RULES
                and (light(p) or not self.flood))

    def choose(self, steps: list) -> None:
        """Whose turn it is. `steps`: [(key, cycles held, seconds held, step)] of the steps the limit held last cycle."""
        if not self.room:
            return
        best: dict = {}
        for key, n, w, p in steps:
            if n >= self.wait and self.may(p) and (key not in best or (n, w) > best[key][:2]):
                best[key] = (n, w, _so.vital(p), _level(p))
        self.line = {k: best[k][2:] for k in sorted(best, key=lambda k: best[k][:2], reverse=True)}
        self._fill()

    def _fill(self) -> None:
        """The next in line for the places left (one that got an ordinary slot needs none): survival and
        defence first, one place kept for the others, one new level a cycle."""
        room, level, first, others = self.room - self.given, self.level, [], []
        for vital in (True, False):
            for k, (v, lv) in self.line.items():
                if v == vital and not (lv and level):
                    (first if v else others).append(k)
                    level = level or lv
        keep = int(bool(others) and not self.other and self.room > 1)
        self.turn = set((first[:max(0, room - keep)] + others)[:max(0, room)])

    def lets(self, key: str, p) -> bool:
        return key in self.turn and self.given < self.room and self.may(p) and not (_level(p) and self.level)

    def took(self, key: str) -> None:
        self.other = self.other or not self.line[key][0]
        self.given += 1

    def saw(self, p, key: str) -> None:
        """Any step allowed this cycle, whoever's slot it had (told once it has it)."""
        self.level = self.level or _level(p)
        self.line.pop(key, None)
        self._fill()


def note(book: dict, calm: Calm) -> None:
    """The count and the reason for the journal's line."""
    if calm.given:
        book["calm_n"] = int(book.get("calm_n") or 0) + calm.given
    book["calm_why"] = calm.why or ("many jobs waiting: only steps that make none" if calm.flood else "")
