"""The Python end of the bridge: ask the game for a fort report, pause or resume it.

Talks to lua/ai-bridge.lua running inside DFHack. Every call is logged to
logs/bridge.log so a session can be replayed and debugged later.
"""

from __future__ import annotations

import itertools
import json
import logging
import logging.handlers
import os
import subprocess
import time
from pathlib import Path

from dfhack import PROJECT_ROOT, DFHack, DFHackError, GameNotRunning, NotStarted, logs_dir  # noqa: F401

# Must match PROTOCOL in lua/ai-bridge.lua.
EXPECTED_PROTOCOL = 1

LOG_DIR = logs_dir()   # (13c) DFAI_LOG_DIR in tests


class _KeepsWriting(logging.handlers.RotatingFileHandler):
    """(0.109.5) Another program holds bridge.log open (a backup, an indexer, a reader): Windows then refuses the
    rename. The plain handler lost every line from then on and printed a traceback for each (the bench of 24 Dec:
    629 in 11 minutes). This one writes on in the same file and tries again RETRY_S later."""
    RETRY_S = 60.0
    _next = 0.0

    def shouldRollover(self, record):
        return time.monotonic() >= self._next and super().shouldRollover(record)

    def _shift(self, newest):
        """`newest` becomes copy 1, the copies one number up as far as the first free one only: the plain handler
        moves them all, so an older copy held open cost the oldest one at each new try, the night's log in an hour."""
        name = [newest] + [f"{self.baseFilename}.{i}" for i in range(1, self.backupCount + 1)]
        free = next((i for i in range(1, len(name)) if not os.path.exists(name[i])), len(name) - 1)
        for i in range(free, 0, -1):
            os.replace(name[i - 1], name[i])

    def doRollover(self):
        if self.stream:
            self.stream.close()
            self.stream = None
        probe = self.baseFilename + ".turn"
        try:                                    # (first the file itself: the older copies are moved only if it can be)
            if os.path.exists(probe):           # (its way back was refused: lines of the log, and in the way of the next try)
                self._shift(probe)
            os.rename(self.baseFilename, probe)
            os.rename(probe, self.baseFilename)
            self._shift(self.baseFilename)
            self.stream = self._open()
        except OSError:
            self._next = time.monotonic() + self.RETRY_S
            if self.stream is None:
                self.stream = self._open()      # (appends)


def _setup_logger() -> logging.Logger:
    LOG_DIR.mkdir(exist_ok=True)
    log = logging.getLogger("bridge")
    if not log.handlers:
        # Capped: at most ~142 MB in total (bridge.log plus 70 older copies:
        # (0.100.1) a whole night's calls, for the morning's review;
        # (0.109.1) 24 h of them: 2 MB lasts 20-35 min, and 20 copies held 10 h).
        handler = _KeepsWriting(
            LOG_DIR / "bridge.log", maxBytes=2_000_000, backupCount=70, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
    return log


REPORT_TIMEOUT_S = 30.0      # (0.100.1) the full report's own time limit
# (0.105.40, 13e) every bridge call's time, summed for this process (across
# reconnects): brain/perf.py turns it into the AI's ms per game day. The
# reports, the actions and the batches count; (0.105.40 review) the `status`
# polls don't (every 2 s while the game runs or waits paused: the watch on
# the game, not the AI's work)
CALL_MS = {"ms": 0.0, "calls": 0}
CALL_MS_SKIP = frozenset({"status", "version"})     # (0.111) version: the first call after a save waits for DF to end it (2-6 s)
CALL_POLL = {"ms": 0.0, "calls": 0}     # (0.111) those polls, counted apart (perf.jsonl polls, poll_ms)


# (0.110, 2.7) of these, what the game itself says it worked (a report's build and writing, a batch's actions): the rest
# of such a call, 70-85 ms on 24 Dec, is dfhack-run starting and waiting its turn, while the game goes on.
# {"ms": in the game, "wait": the same calls' rest}. A single `act` does not say, and is in neither
CALL_GAME = {"ms": 0.0, "wait": 0.0}


def note_call_ms(ms: float, game=None) -> None:
    CALL_MS["ms"] += ms
    CALL_MS["calls"] += 1
    if isinstance(game, (int, float)) and not isinstance(game, bool) and 0 <= game <= ms:
        CALL_GAME["ms"] += game
        CALL_GAME["wait"] += ms - game

# (0.105.40, Phase 13e) `batch`: several actions in one dfhack-run call (each
# call costs ~35 ms before it does anything). The caps match lua/ai-bridge.lua
# (BATCH_MAX_ACTIONS); the size stays under Windows' 32,767-character command
# line: the JSON itself at most BATCH_MAX_CHARS, and (0.105.40 review) the
# argument as Windows quotes it (subprocess.list2cmdline: every '"' in the
# JSON escaped, so the text grows) at most BATCH_MAX_CMDLINE
BATCH_MAX_ACTIONS = 20
BATCH_MAX_CHARS = 24000
BATCH_MAX_CMDLINE = 30000


WARNED_STALE: set = set()      # (F4) each mismatch logged once a process


def version_mismatch(state: dict, expected: str | None = None) -> str | None:
    """(F4) Why a full report must not be acted on, or None: its
    bridge_version isn't brain/expected_bridge.py's EXPECTED_BRIDGE_VERSION,
    or it lists parts whose version mark isn't (`stale_parts`, when the
    report carries it). A report without bridge_version (an old fake) passes."""
    if expected is None:
        from expected_bridge import EXPECTED_BRIDGE_VERSION as expected
    have = state.get("bridge_version") if isinstance(state, dict) else None
    if isinstance(have, str) and have != expected:
        return (f"the game runs ai-bridge {have} but this Python expects {expected}: nothing is acted on "
                "until the keeper is restarted (S then R) so both sides are the same version")
    stale = state.get("stale_parts") if isinstance(state, dict) else None
    if isinstance(stale, list) and stale:
        return (f"{len(stale)} ai-bridge part(s) are not version {expected} ("
                + "; ".join(str(x) for x in stale[:4]) + "): nothing is acted on until the keeper "
                "is restarted (S then R) after the parts are copied and touched")
    return None


def _safe(name: str) -> bool:
    """(0.106) A switch of brain/bridge_safety.py (on when it can't be read)."""
    try:
        from bridge_safety import on
        return on(name)
    except ImportError:
        return True


def _names_nobody(action: dict) -> dict | None:
    """(0.106) The refusal of an expel_dwarf whose unit_id can't be read: null
    reaches Lua as "nobody named", and it would pick another dwarf."""
    if action.get("type") == "expel_dwarf" and "unit_id" in action and type(action["unit_id"]) is not int:
        return {"ok": False, "rejected": True, "error": "expel_dwarf: unit_id can't be read: nobody is sent away"}
    return None


def _nothing_ran(reply) -> bool:
    """(0.106) A batch refused before any of it ran (cmd_batch's own checks, an
    older bridge): only then may a real action in it be sent again."""
    return isinstance(reply, dict) and reply.get("ok") is False and "results" not in reply and (
        reply.get("rejected") is True or str(reply.get("error") or "").startswith("unknown command"))


def batch_text(payloads: list) -> str:
    """The batch command's argument: the actions' JSON as a list."""
    return "[" + ",".join(payloads) + "]"


def cmdline_len(text: str) -> int:
    """How long the argument is on a Windows command line (quoted, escaped)."""
    return len(subprocess.list2cmdline([text]))


def batch_fits(payloads: list) -> bool:
    text = batch_text(payloads)
    return len(text) <= BATCH_MAX_CHARS and cmdline_len(text) <= BATCH_MAX_CMDLINE
# Never sent in a batch (as BATCH_NEVER in lua/ai-bridge.lua): they drive a
# screen over later frames or run long; they go alone, as before
BATCH_NEVER = frozenset({
    "send_mission", "trade_deal", "open_trade", "close_trade", "call_trader",
    "answer_meeting", "close_meeting", "save_game", "unpause", "quiet_announcements",
    "found_fort", "survey_water", "scan_entrances", "place_well", "restrict_water",
    "cistern_step",
    "open_meeting",    # (0.105.47)
    "close_world",     # (0.105.48, K9)
    "send_envoy"})     # (0.106 missions) as send_mission
SURVEY_IN_BATCH_S = 0.5     # (0.111) a water survey's slice this short may go with the others (lua: the same number)


def never_batched(action: dict) -> bool:
    if action.get("type") == "survey_water":
        s = action.get("seconds")
        return not (isinstance(s, (int, float)) and not isinstance(s, bool) and 0 < s <= SURVEY_IN_BATCH_S)
    return action.get("type") in BATCH_NEVER


# (0.110 4.8) every write numbered, and marked with the bridge version this Python was made for
# (lua/ai-action-book.lua): a number seen before gets its kept answer, so one resend is safe
RUN_MARK = os.urandom(4).hex()
_NUMBERS = itertools.count(1)
RESEND_REST_S = 60.0            # a resend that got no answer either: none again for this long


def _plain(action: dict) -> dict:
    """The action without its number and version, as the log has always had it."""
    return {k: v for k, v in action.items() if k not in ("_n", "_v")}


# (0.111) events a report brought (None: none did, the game is asked): the reader may come a cycle later
EVENTS_KEPT: dict = {"list": None, "fort": None}
EVENTS_MAX = 2000


def _d_version(bridge) -> dict:
    v = getattr(bridge, "version", None)
    return v if isinstance(v, dict) else {}


# (0.111) the cycle's bookkeeping: it does nothing in the fort, so after no answer it may be sent again
BOOKKEEPING = frozenset({"report_status", "ledger_set", "set_learned", "set_culture", "save_memory"})


class BridgeError(DFHackError):
    """The bridge script answered, but with an error. (F2b) reply: that answer
    (its target: a site, a building), when there was one."""
    reply: dict | None = None


def _refused(reply: dict) -> "BridgeError":
    """(F2b) The error act() raises for a refusal, carrying the bridge's answer."""
    e = BridgeError(reply.get("error", "action failed"))
    e.reply = reply
    return e


class Bridge:
    def __init__(self, dfhack: DFHack | None = None) -> None:
        self.df = dfhack or DFHack.from_config()
        self.log = _setup_logger()
        self.version: dict | None = None
        self.out_dir: Path | None = None
        # (0.105.40) actions held for the next call (defer): [(action, on_result)]
        self.pending: list = []
        self.join_events = False    # (0.111) the overseer's: a report brings the events along
        self._resend_at = float("-inf")

    def _call(self, *args: str, timeout: float | None = None) -> dict:
        if getattr(self, "pending", None):
            self.flush()        # (0.105.40) what was held goes first: the game sees the same order
        start = time.perf_counter()
        try:
            reply = (self.df.run_json("ai-bridge", *args, timeout=timeout) if timeout
                     else self.df.run_json("ai-bridge", *args))
        except DFHackError as e:
            if self.log.isEnabledFor(logging.ERROR):
                self.log.error("%s -> %s", " ".join(args), e)
            raise
        ms = (time.perf_counter() - start) * 1000
        if args and args[0] in CALL_MS_SKIP:
            CALL_POLL["ms"] += ms
            CALL_POLL["calls"] += 1
        else:
            b, w = reply.get("build_ms"), reply.get("write_ms")
            note_call_ms(ms, b + w if isinstance(b, (int, float)) and isinstance(w, (int, float)) else None)
        # The overseer checks status every 2 s; logging each one would fill the
        # log with noise. Everything else (reports, actions, events) is logged.
        level = logging.DEBUG if args and args[0] == "status" and reply.get("ok") else logging.INFO
        if self.log.isEnabledFor(level):
            self.log.log(level, "%s -> %s (%.0f ms)", " ".join(args), json.dumps(reply), ms)
        if not reply.get("ok"):
            raise BridgeError(reply.get("error", "unknown error from ai-bridge"))
        return reply

    def handshake(self) -> dict:
        """Check versions. Call once before anything else."""
        info = self._call("version")
        if info.get("protocol") != EXPECTED_PROTOCOL:
            raise BridgeError(
                f"ai-bridge.lua speaks protocol {info.get('protocol')}, "
                f"but this Python code expects {EXPECTED_PROTOCOL}. "
                "Update both sides together."
            )
        self.version = info
        return info

    def state(self, include_units: bool = True, tier: str | None = None,
              sections: list[str] | None = None) -> dict:
        """Ask the game for a fort report and return it as a dict. tier="pulse"
        asks for the small one (date, threats, stocks, orders, projects, gates,
        moods, military, settings: no units); the default is the full daily report.
        (F3a) sections: more section names built with the pulse (a bridge that
        doesn't know --sections leaves them out: the caller checks)."""
        args = ["state"] if include_units else ["state", "--no-units"]
        if tier:
            args += ["--tier", tier]
        if sections:
            args += ["--sections", ",".join(sections)]
        from planner_config import PLANNER_CONFIG
        if not PLANNER_CONFIG.get("prayer_access_on", True):
            args.append("--no-prayer-access")
        if not PLANNER_CONFIG.get("showhalls_splendid_on", True):
            args.append("--no-splendid-room")
        if not PLANNER_CONFIG.get("wards_zone_reads_on", True):
            args.append("--no-ward-zone-reads")
        join = getattr(self, "join_events", False) and _d_version(self).get("state_events") is True
        if join:
            args.append("--events")
        # (0.100.1, review) the full report may take longer than a command at
        # a low frame rate (23 timeouts in one night's log): a day was skipped
        reply = self._call(*args, timeout=REPORT_TIMEOUT_S if tier != "pulse" or sections else None)
        path = Path(reply["file"])
        self.out_dir = path.parent          # where the game reads and writes our files
        got = self._keep_events(reply) if join and isinstance(reply.get("events_file"), str) else []      # (first: the game has forgotten them)
        state = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        if join:
            f = as_dict(state.get("fort"))
            here = (f.get("world"), f.get("site_id"))
            if EVENTS_KEPT["fort"] not in (None, here) and here != (None, None):       # (another fort's: not told here)
                EVENTS_KEPT["list"] = got           # (what came with this report is this fort's own)
            EVENTS_KEPT["fort"] = here if here != (None, None) else EVENTS_KEPT["fort"]
        state["_meta"] = {"build_ms": reply.get("build_ms"), "file": str(path)}
        if tier != "pulse" or _safe("safety_stale_on"):      # (0.106) a pulse too
            # (F4) Lua reloads at once, Python at the keeper's restart: a full
            # report from another bridge version (or with stale parts) is not acted on
            why = version_mismatch(state)
            if why:
                state["_bridge_stale"] = why
                if why not in WARNED_STALE:
                    WARNED_STALE.add(why)
                    self.log.warning("%s", why)
            else:
                state.pop("_bridge_stale", None)
        return state

    def load_memory(self) -> dict | None:
        """The overseer's memory as stored in the loaded save, or None. A kind that is in the save and could not be
        read comes as {"unread": true} (0.118: left out, it was taken for one the save lacks, and written over); one
        such answer is asked for a second time first."""
        data = self._load_memory()
        kinds = data.get("kinds") if isinstance(data, dict) else None
        if isinstance(kinds, dict) and any(isinstance(v, dict) and v.get("unread") for v in kinds.values()):
            again = self._load_memory()
            if not isinstance(again, dict):
                return data
            # (0.118p) what the first answer had and the second leaves out is not gone from the save
            got = again.get("kinds")
            if got in (None, []) or isinstance(got, dict):
                again["kinds"] = {**kinds, **{k: v for k, v in (got or {}).items()
                                              if k not in kinds or not (isinstance(v, dict) and v.get("unread"))}}
            if isinstance(data.get("legacy"), dict) and "legacy" not in again:       # (0.118u) nor is the old single table
                again["legacy"] = data["legacy"]
            data = again
        return data

    def _load_memory(self) -> dict | None:
        reply = self._call("memory", "raw", timeout=60)   # (0.104.62) long kinds undecoded
        if not reply.get("present"):
            return None
        data = json.loads(Path(reply["file"]).read_text(encoding="utf-8", errors="replace"))
        # (0.104.44) long texts come in files of their own
        kinds = data.get("kinds") if isinstance(data, dict) else None
        if isinstance(kinds, dict):
            for k, v in list(kinds.items()):
                # (0.104.62) a kind as the save keeps it, undecoded JSON ({fort, text})
                if isinstance(v, dict) and isinstance(v.get("raw"), str):
                    try:
                        got = json.loads(Path(v["raw"]).read_text(encoding="utf-8", errors="replace"))
                    except (OSError, ValueError):
                        got = None
                    if isinstance(got, dict) and isinstance(got.get("text"), str):
                        kinds[k] = {"fort": got.get("fort"), "text": got["text"]}
                    else:
                        kinds[k] = {"unread": True}
                    continue
                if isinstance(v, dict) and isinstance(v.get("file"), str) and "text" not in v:
                    try:
                        v["text"] = Path(v["file"]).read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        kinds[k] = {"unread": True}
        return data

    def save_memory(self, data: dict) -> bool:
        """Store the overseer's memory in the save (call state() first)."""
        if self.out_dir is None:
            return False
        tmp = self.out_dir / "memory-to-save.json"
        kinds = data.get("kinds") if isinstance(data, dict) else None
        if isinstance(kinds, dict) and all(isinstance(v, str) for v in kinds.values()):
            # (0.104.44) each text in a file of its own, read as it is in Lua
            files = {}
            for kind, text in kinds.items():
                name = f"memory-to-save.{kind}.txt"
                (self.out_dir / name).write_text(text, encoding="ascii", errors="replace")
                files[kind] = name
            data = {k: v for k, v in data.items() if k != "kinds"}
            data["kinds_files"] = files
        tmp.write_text(json.dumps(data), encoding="utf-8")
        return bool(self.act({"type": "save_memory"}).get("ok"))

    def _keep_events(self, reply: dict) -> list:
        """(0.111) The events a report brought: kept until events() is asked, by a new Bridge too (EVENTS_KEPT)."""
        got = []
        if reply.get("events_count") != 0:
            try:
                got = as_list(json.loads(Path(reply["events_file"]).read_text(encoding="utf-8", errors="replace")).get("events"))
            except (OSError, ValueError) as e:
                self.log.error("the events that came with a report could not be read: %s", e)
        EVENTS_KEPT["list"] = ((EVENTS_KEPT["list"] or []) + got)[-EVENTS_MAX:]
        return got

    def events(self) -> list[dict]:
        """Collect events queued in-game since the last call (deaths, arrivals,
        invasions), oldest first. The queue is cleared."""
        if EVENTS_KEPT["list"] is not None:         # (0.111) they came with the report: no call
            got, EVENTS_KEPT["list"] = EVENTS_KEPT["list"], None
            return got
        reply = self._call("events")
        data = json.loads(Path(reply["file"]).read_text(encoding="utf-8", errors="replace"))
        return as_list(data.get("events"))

    def survey(self) -> dict:
        """The site for the master plan: the main stairs, soil levels, the
        dwarves' busiest level (bridge 0.32+; read-only)."""
        return self._call("survey")

    def map_info(self) -> dict:
        """Cavern, magma sea and underworld layers with their depths."""
        return self._call("map")

    def pause(self) -> None:
        self._call("pause")

    def status(self, patience: float | None = None) -> dict:
        """Cheap check: is a fort loaded, is it paused, what's the date.
        (0.114) patience: DF is saving, so this one answer may take so many seconds (brain/save_wait.py counts it)."""
        if patience is None:
            return self._call("status")
        ms, n = CALL_POLL["ms"], CALL_POLL["calls"]
        try:
            return self._call("status", timeout=patience)
        finally:
            CALL_POLL.update(ms=ms, calls=n)

    def run_ticks(self, ticks: int) -> None:
        """Unpause; the game pauses itself again after `ticks` (1200 = one day)."""
        self._call("run", str(int(ticks)))

    def wait_for_run(
        self,
        ticks: int,
        poll_s: float = 0.5,
        on_stall=None,
        stall_after_s: float = 5.0,
        max_stall_s: float = 300.0,
        min_ticks_per_s: float = 5.0,
    ) -> dict:
        """Wait for a timed run (started with run_ticks) to finish.

        Returns the final status. status["interrupted"] is True if the game
        paused before the run was done (DF pauses itself for sieges, migrants
        and similar announcements, or the player paused it).

        "Stalled" means the game is unpaused but time isn't moving, which DF
        does while a popup or menu waits for a click. After `stall_after_s`
        seconds of that, on_stall() is called once (e.g. to tell the player).
        Stalled time doesn't count against the time limit, so the run carries
        on once the popup is closed. After `max_stall_s` the game is paused.

        The time limit scales with the run length: it only trips if the game
        runs slower than `min_ticks_per_s` (DF's speed is roughly its FPS; a
        big fort in a fight can drop to 20 or below, which is slow but fine).
        On any timeout the game is paused, so it is never left running untracked.
        """
        budget = ticks / min_ticks_per_s + 30  # seconds of actual running allowed
        last_tick, last_change, used, warned = None, time.monotonic(), 0.0, False
        while True:
            now = time.monotonic()
            st = self.status()
            if not st.get("in_fort"):
                raise BridgeError("the fort was unloaded while waiting")
            if st.get("paused"):
                st["interrupted"] = bool(st.get("run_ticks_remaining"))
                return st
            tick = (st["date"]["year"], st["date"]["tick"])
            if tick != last_tick:
                if last_tick is not None:
                    used += min(now - last_change, stall_after_s)     # (0.118y: a popup's minutes counted, and the run broke off as it closed)
                last_tick, last_change, warned = tick, now, False
            else:
                stalled = now - last_change
                if stalled > stall_after_s and not warned:
                    warned = True
                    self.log.warning("game not advancing for %.0fs (popup or menu open?)", stalled)
                    if on_stall:
                        on_stall()
                if stalled > max_stall_s:
                    self.pause()
                    raise BridgeError(f"game stuck for {stalled:.0f}s (a popup or menu?); paused it")
            if used > budget:
                self.pause()
                raise BridgeError(f"run of {ticks} ticks did not finish in time; game paused")
            time.sleep(poll_s)

    def act(self, action: dict) -> dict:
        """Perform one action. Returns the game's answer.

        A refused action (bad values, not allowed) comes back with ok=False and
        rejected=True instead of raising, because the AI is expected to read
        the reason and try something else.

        (0.105.40) Actions held by defer() go in the same call, before this
        one, when the bridge has `batch` (and this action may go in one);
        else they go first on their own.
        """
        no = _names_nobody(action)      # (0.106) before a batch could carry it
        if no:
            return no
        if getattr(self, "pending", None):
            if self.can_batch() and not never_batched(action):
                held, self.pending = self.pending, []
                return self._send(held, host=action)
            self.flush()
        return self._act_one(action)

    def _act_one(self, action: dict) -> dict:
        no = _names_nobody(action)
        if no:
            return no
        action = self._stamp(action)
        payload = json.dumps(_plain(action), separators=(",", ":")) if "_n" in action or "_v" in action else None
        start = time.perf_counter()
        text = json.dumps(action, separators=(",", ":"))
        reply = self._ask("act", text, "_n" in action)
        ms = (time.perf_counter() - start) * 1000
        note_call_ms(ms)
        self._log_act(text if payload is None else payload, reply, ms)
        if not reply.get("ok") and not reply.get("rejected"):
            raise _refused(reply)
        return reply

    def can_number(self) -> bool:
        """(0.110 4.8) The bridge's `version` says it keeps the numbers of what it ran."""
        v = getattr(self, "version", None)
        return isinstance(v, dict) and type(v.get("numbers")) is int and _safe("safety_honest_bridge_on")

    def _stamp(self, action: dict) -> dict:
        if "_n" in action or not self.can_number():
            return action
        from expected_bridge import EXPECTED_BRIDGE_VERSION
        return {**action, "_n": f"{RUN_MARK}-{next(_NUMBERS)}", "_v": EXPECTED_BRIDGE_VERSION}

    def _ask(self, cmd: str, text: str, numbered: bool, timeout: float | None = None):
        """One call; when it brought no readable answer and all in it is numbered, once more."""
        kw = {"timeout": timeout} if timeout else {}
        try:
            return self.df.run_json("ai-bridge", cmd, text, **kw)
        except (NotStarted, GameNotRunning):
            raise
        except (DFHackError, ValueError) as e:
            if not numbered or time.monotonic() < getattr(self, "_resend_at", float("-inf")):
                raise
            self.log.warning("%s %s -> %s; asked once more (numbered: it can't run twice)", cmd, text, e)
        try:
            return self.df.run_json("ai-bridge", cmd, text, **kw)
        except (DFHackError, ValueError):
            self._resend_at = time.monotonic() + RESEND_REST_S
            raise

    def _log_act(self, payload: str, reply: dict, ms: float) -> None:
        level = logging.INFO if reply.get("ok") else logging.WARNING
        if self.log.isEnabledFor(level):
            self.log.log(level, "act %s -> %s (%.0f ms)", payload, json.dumps(reply), ms)

    # --- (0.105.40, Phase 13e) several actions in one call -------------------

    def can_batch(self) -> bool:
        """The bridge's `version` lists the `batch` command (0.105.40 on)."""
        v = getattr(self, "version", None)
        cmds = v.get("commands") if isinstance(v, dict) else None
        return isinstance(cmds, list) and "batch" in cmds

    def defer(self, action: dict, on_result) -> None:
        """Hold an action for the next call to the game: it goes in one call
        with the next act() (or the end-of-cycle flush()). on_result(reply,
        error) gets the action's answer (error: the BridgeError or
        DFHackError act() would have raised, reply None). Without `batch`
        (an older bridge, or a never-batched action) it is sent now, alone."""
        if not self.can_batch() or never_batched(action) or _names_nobody(action):
            self.flush()                       # (none held without `batch`; kept in order all the same)
            self._deliver_one(action, on_result)
            return
        if not isinstance(getattr(self, "pending", None), list):
            self.pending = []
        self.pending.append((action, on_result))

    def flush(self) -> None:
        """Send the held actions now (one call per batch)."""
        while getattr(self, "pending", None):
            held, self.pending = self.pending, []
            self._send(held)

    @staticmethod
    def _notify(on_result, reply, error) -> None:
        if on_result is None:
            return
        try:
            on_result(reply, error)
        except Exception:  # noqa: BLE001  (one caller's bookkeeping never breaks another's call)
            logging.getLogger("bridge").exception("a held action's answer could not be handled")

    def _deliver_one(self, action: dict, on_result) -> None:
        try:
            reply = self._act_one(action)
        except (BridgeError, DFHackError) as e:
            self._notify(on_result, None, e)
            return
        self._notify(on_result, reply, None)

    def _chunks(self, held: list, host: dict | None) -> list:
        """The held actions (and the host, last) cut into calls under the caps;
        an action too long for any batch alone goes by act. Keep the sizing
        text only for a batch first in line, before any callbacks can run."""
        items = [(a, cb, False) for a, cb in held] + ([(host, None, True)] if host is not None else [])
        chunks, cur, texts = [], [], []
        for item in items:
            payload = json.dumps(item[0], separators=(",", ":"))
            if not batch_fits([payload]):
                if cur:
                    chunks.append((cur, texts if not chunks and len(cur) > 1 else None))
                chunks.append(([item], None))  # alone: by act
                cur, texts = [], []
                continue
            if cur and (len(cur) >= BATCH_MAX_ACTIONS or not batch_fits(texts + [payload])):
                chunks.append((cur, texts if not chunks and len(cur) > 1 else None))
                cur, texts = [], []
            cur.append(item)
            texts.append(payload)
        if cur:
            chunks.append((cur, texts if not chunks and len(cur) > 1 else None))
        return chunks

    def _send(self, held: list, host: dict | None = None):
        """Send held actions (and a host action last); return the host's reply
        as act() would (raising as it would)."""
        host_reply = None
        held = [(self._stamp(a), cb) for a, cb in held]         # (before the cut: the numbers count in the size)
        host = self._stamp(host) if host is not None else None
        for chunk, payloads in self._chunks(held, host):
            has_host = chunk[-1][2]
            if len(chunk) == 1:
                a, cb, is_host = chunk[0]
                if is_host:
                    host_reply = self._act_one(a)
                else:
                    self._deliver_one(a, cb)
                continue
            # (0.111) a cut-off first part holds real actions too, not the host's alone
            real = has_host or any(a.get("type") not in BOOKKEEPING for a, _, _ in chunk)
            replies = self._batch_call([a for a, _, _ in chunk], real, payloads=payloads)
            if replies is None:
                # the batch failed as a whole: each alone, as before (nothing ran)
                for a, cb, is_host in chunk:
                    if is_host:
                        host_reply = self._act_one(a)
                    else:
                        self._deliver_one(a, cb)
                continue
            if isinstance(replies, Exception):
                # no answer with a real action in it: it may have run, so
                # nothing is sent again; each gets the error act() would raise
                for a, cb, is_host in chunk:
                    if not is_host:
                        self._notify(cb, None, replies)
                raise replies
            for (a, cb, is_host), reply in zip(chunk, replies):
                err = None
                if not reply.get("ok") and not reply.get("rejected"):
                    err = _refused(reply)
                if is_host:
                    if err is not None:
                        raise err
                    host_reply = reply
                else:
                    self._notify(cb, None if err else reply, err)
        return host_reply

    def _batch_call(self, actions: list, has_host: bool, *, payloads: list[str] | None = None):
        """One `batch` call: the replies in order, or None when it failed as a
        whole and may be sent again action by action (refused; malformed or
        no answer while it held only bookkeeping), or the DFHackError when no
        answer or a malformed one came and a real action was in it."""
        if payloads is None:
            payloads = [json.dumps(a, separators=(",", ":")) for a in actions]
        text = batch_text(payloads)
        numbered = all("_n" in a for a in actions)
        start = time.perf_counter()
        limit = self.df.timeout_s + 2.0 * (len(actions) - 1)
        try:
            reply = self._ask("batch", text, numbered, limit)
        except (NotStarted, GameNotRunning) as e:
            # (0.105.40 review) dfhack-run never started (a command line too
            # long, the program gone) or nothing listened: nothing ran, so
            # each is sent again alone
            self.log.error("batch of %d %s -> %s; sent one by one", len(actions), text, e)
            return None
        except DFHackError as e:
            # started, and no answer (a timeout, a failed run): with a real
            # action in it, it may have run
            self.log.error("batch of %d %s -> %s", len(actions), text, e)
            return e if has_host else None
        except ValueError as e:
            self.log.error("batch of %d %s -> unreadable answer: %s", len(actions), text, e)
            return None if not has_host else DFHackError(f"unreadable answer to batch: {e}")
        ms = (time.perf_counter() - start) * 1000
        # (0.105.40) the batch's round trip counts as AI time too
        note_call_ms(ms, reply.get("ms") if isinstance(reply, dict) else None)
        results = reply.get("results") if isinstance(reply, dict) else None
        if not isinstance(reply, dict) or not reply.get("ok") or not isinstance(results, list) or len(results) != len(actions) \
                or not all(isinstance(r, dict) for r in results):
            if has_host and not numbered and not _nothing_ran(reply) and _safe("safety_batch_on"):
                if self.log.isEnabledFor(logging.ERROR):
                    self.log.error("batch of %d %s -> malformed answer %s (%.0f ms); not sent again", len(actions),
                                   text, json.dumps(reply), ms)
                return DFHackError("malformed answer to batch: it may have run, so nothing is sent again")
            if self.log.isEnabledFor(logging.WARNING):
                self.log.warning("batch of %d -> %s (%.0f ms); sent one by one", len(actions), json.dumps(reply), ms)
            return None
        times = reply.get("times") if isinstance(reply.get("times"), list) else []
        # each action's own line, as act writes it (its time in the game)
        for i, (a, r) in enumerate(zip(actions, results)):
            level = logging.INFO if r.get("ok") else logging.WARNING
            if self.log.isEnabledFor(level):
                t = times[i] if i < len(times) and isinstance(times[i], (int, float)) else 0
                self._log_act(json.dumps(_plain(a), separators=(",", ":")), r, t)
        self.log.info("batch of %d -> ok (%.0f ms, %s ms in the game)", len(actions), ms, reply.get("ms"))
        return results


def as_dict(value) -> dict:
    """Lua turns empty tables into [] in JSON; treat those as empty dicts."""
    return value if isinstance(value, dict) else {}


def as_list(value) -> list:
    return value if isinstance(value, list) else []
