"""The ruler's slow side: everything that can wait on a file lock, a process or the network, each in
a thread of its own, so that the fort's cycle only ever looks at what is there.

    job = start("council", front, message, model, estimate, cfg)    # returns at once
    job.result            # None while it runs; then {"denied": why} or {"text", "used", "error", "limit"}
    job.stop()            # not wanted any more (another fort loaded, the ruler switched off)
    refresh(cfg, charter, tell)   # the spotlight and the sister forts, told through `tell` when known

One call goes: the purse asked (ruler_purse), the call started and waited for (ruler_call), the purse
told what it cost, and the PC's day file too, so that the other AI callers' cap holds the ruler's
tokens as well.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
import uuid
from datetime import date
from pathlib import Path

import ruler_call
import ruler_purse

CALL = ruler_call               # the tests put a fake here
COMMAND = None                  # the tests' own child program (ruler_call.start(command=...))
POLL_S = 0.25
HARD_CAP, WINDOW_H, SHARE = 150_000, 20, 0.9      # (0.117) what the owner allowed (25 Dec): tokens, in any so many hours; config.json can only ask for less
SHARED = "ruler-forts.json"     # beside the purse: {"day", "fort", "seen": {fort: s}, "charters": {fort: {...}}}
ALIVE_S = 3600                  # a fort that hasn't looked in this long doesn't hold the spotlight
FORGET_S = 14 * 86400
_SWEPT = False
MARK = "ruler:"                 # the ruler's own rows in the PC's day file
# the call never left this PC: its reservation goes back
UNSENT = {"api backend refused", "invalid request", "could not start call", "backend unavailable", "not signed in",
          ruler_call.PAID_KEY, ruler_call.NO_NET}      # (who pays is asked first: backends._signed_in)


def unsent(r: dict) -> bool:
    """Did this call never leave the PC? The child's own word first, else by its error."""
    return r["unsent"] if type(r.get("unsent")) is bool else r.get("error") in UNSENT


def label() -> str:
    """This fort folder's name (DF-AI-C)."""
    import tokens
    from dfhack import PROJECT_ROOT
    return tokens.FORT_LABEL or PROJECT_ROOT.name


def letter(name: str) -> str:
    m = re.search(r"-([A-Z])$", name)
    return m.group(1) if m else "A"


def _real(cfg) -> bool:
    """Would a call go to the real model? (Not to a test's, the bench's hanging or its dry one.)"""
    return COMMAND is None and CALL is ruler_call and cfg.get("ruler_mode") in ("live", "frozen")


def folder(cfg) -> Path:
    """Where the purse and the spotlight are: one folder for the whole PC. (0.117) `ruler_dir` is for calls that cost
    nothing: with one of its own a fort had a cap, a cooldown and a call at a time of its own beside the others'."""
    own = cfg.get("ruler_dir")
    if isinstance(own, (str, Path)) and str(own).strip() and not _real(cfg):
        return Path(own)
    import tokens
    if tokens.DAY_FILE is not None:
        return tokens.DAY_FILE.parent
    from dfhack import read_config
    return tokens.pc_file_from(read_config()).parent


def _least(v, least, default=None):
    """`v`, but no less than `least`; what is no number is the default."""
    good = type(v) in (int, float) and 0 <= v < float("inf")
    return max(v, least) if good else least if default is None else default


def purse_cfg(cfg, real: bool | None = None) -> dict:
    """The purse's settings: the PC's cap (0 there means "no cap" to the others; the ruler always
    has one) and what the other AI callers used today. real: the call costs tokens (None: by the settings);
    then the twenty hours hold with `ruler_hard_cap_on` off too: with it off a night over midnight had two days' worth."""
    real = _real(cfg) if real is None else real
    import tokens
    from dfhack import read_config
    cap = tokens.pc_cap_from(read_config()) or tokens.PC_CAP_DEFAULT
    panel = cfg.get("ruler_panel_cap")     # the cap on the panel's AI & tokens tab: the smaller one holds, as for the reviews
    cap = min(cap, panel, HARD_CAP) if type(panel) is int and panel > 0 else min(cap, HARD_CAP)
    day = tokens.pc_today(date.today())
    forts = day.get("forts") if isinstance(day.get("forts"), dict) else {}
    own = sum(v for k, v in forts.items() if str(k).startswith(MARK) and type(v) is int)
    used = day.get("used")
    # the reservation outlives the call it is for, or a second fort would start beside it
    flight, least = cfg.get("ruler_flight_s"), ruler_call.timeout_s(cfg) + 120
    flight = max(flight, least) if type(flight) in (int, float) and 0 < flight < float("inf") else max(600, least)
    return {"pc_token_cap": cap, "used_elsewhere": max(0, used - own) if type(used) is int else 0,
            # (0.117: a tenth is left for a last call dearer than reckoned, whatever config.json says)
            "ruler_day_share": min(share, SHARE) if type(share := cfg.get("ruler_day_share")) in (int, float) and 0 <= share <= 1 else SHARE,
            "ruler_flight_s": flight,
            # (0.111) the cap holds for a night too, midnight or not, and for what a call really costs
            # (0.117: twenty hours and once the estimate at least, whatever config.json says)
            **({"ruler_window_h": _least(cfg.get("ruler_window_h"), WINDOW_H), "ruler_margin": _least(cfg.get("ruler_margin"), 1, 3)}
               if cfg.get("ruler_hard_cap_on") is True or real else {})}


class Job:
    def __init__(self, kind: str):
        self.id, self.kind, self.result = uuid.uuid4().hex, kind, None
        self._stop = threading.Event()
        self.thread = None

    def stop(self) -> None:
        self._stop.set()


def start(kind, front, message, model, estimate, cfg) -> Job:
    job = Job(kind)
    job.thread = threading.Thread(target=_work, args=(job, front, message, model, estimate, dict(cfg)), daemon=True)
    try:
        job.thread.start()
    except RuntimeError:
        job.result = {"denied": "no thread"}
    return job


def _work(job: Job, front, message, model, estimate, cfg) -> None:
    result = {"denied": "the call could not be made"}
    try:
        result = _call(job, front, message, model, estimate, cfg)
    except Exception as e:  # noqa: BLE001  (a reservation left open is charged by the purse itself)
        result = {"denied": f"the call failed ({type(e).__name__})"}
    finally:
        job.result = result


def _sweep_once(cfg) -> None:
    """What a crash left in the queue folder, cleared away before this process's first call."""
    global _SWEPT
    if not _SWEPT:
        _SWEPT = True
        CALL.orphans(ruler_call.queue_dir(cfg))


def _allowed(kind, cfg) -> bool:
    """The last lock before a token: whoever asks, only a ruler switched on is answered (frozen: its founding alone).
    "off" written in config.json since the start stops the calls at once, and so does (0.117) your halt; the rest at the next start."""
    from dfhack import read_config
    for c, mode in ((cfg, cfg.get("ruler_mode")), (theirs := read_config(), theirs.get("ruler_mode", cfg.get("ruler_mode")))):
        if c.get("ruler_on", True) is not True or mode not in ("live", "frozen") or mode == "frozen" and kind != "founding":
            return False
    halt = getattr(getattr(sys.modules.get("overseer_cycle"), "_ov", None), "STOP_FILE", None)
    return not (isinstance(halt, Path) and halt.exists())


def _call(job, front, message, model, estimate, cfg) -> dict:
    if not _allowed(job.kind, cfg):
        return {"denied": "the ruler is switched off"}
    where, who = folder(cfg), label()
    got = ruler_purse.ask(where, who, job.kind, estimate, time.time(), purse_cfg(cfg))
    if not got["ok"]:
        return {"denied": got["why"], "day": ruler_purse.today(where, time.time())}
    if job._stop.is_set():
        ruler_purse.release(where, got["ticket"])
        return {"denied": "stopped"}
    _sweep_once(cfg)
    if job._stop.is_set() or not _allowed(job.kind, cfg):        # (0.117) the purse may have waited for its lock: asked again just before it goes
        ruler_purse.release(where, got["ticket"])
        return {"denied": "stopped" if job._stop.is_set() else "the ruler is switched off"}
    ticket = CALL.start(job.kind, front, message, model, cfg, command=COMMAND)
    deadline = time.monotonic() + ruler_call.timeout_s(cfg) + 60
    killed = False
    while (r := CALL.poll(ticket)) is None:
        if time.monotonic() > deadline:                # the call's own limit failed
            CALL.kill(ticket)
            r = {"text": "", "used": 0, "error": "timeout", "limit": False}
            break
        if job._stop.is_set() and not killed:
            killed = True
            CALL.kill(ticket)
        job._stop.wait(POLL_S) if not killed else time.sleep(POLL_S)
    error = r.get("error")
    if unsent(r):
        ruler_purse.release(where, got["ticket"])
        return r
    outcome = "ok" if not error else "overage" if error == "overage" else "limit" if r.get("limit") else "error"
    ruler_purse.done(where, got["ticket"], r.get("used"), time.time(), outcome)
    import tokens
    used = r.get("used")
    tokens.pc_add_today(date.today(), used if type(used) is int and used > 0 else int(estimate), MARK + who)
    return {**r, "day": ruler_purse.today(where, time.time())}


# --- the spotlight and the sister forts ---------------------------------------------------

TOLD = ("ambition", "obsession", "taboo", "danger", "grammar", "stance", "plan")


def sister_lines(charters: dict) -> list[str]:
    """The other forts' charters in a line each, for a founding that should not repeat them."""
    out = []
    for who, c in sorted(charters.items()):
        look = c.get("grammar") if isinstance(c.get("grammar"), dict) else {}
        plan = [str(x) for x in c["plan"][:3]] if isinstance(c.get("plan"), list) else []
        words = [str(x) for x in [*(c.get("ambition") or [])[:1], c.get("obsession"), c.get("taboo"), c.get("danger"),
                                  " ".join(str(v) for v in look.values()), c.get("stance"), ", ".join(plan)] if x]
        out.append(f"{who}: {'; '.join(words)}"[:240])
    return out


def spotlight(where: Path, who: str, now_s: float, charter: dict | None = None,
              live: bool = True) -> tuple[bool, dict]:
    """(is it this fort's day, the other forts' charters). The first fort to look in
    has the day, the next one in the row the day after; one that is gone passes it on at once.
    Only a fort that may hold councils (`live`) has a day; the others still tell and read the charters."""
    where.mkdir(parents=True, exist_ok=True)
    path = where / SHARED
    today = date.fromtimestamp(now_s).isoformat()
    with ruler_purse._lock(path.with_suffix(".lock")):
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        seen = {str(k): v for k, v in (d.get("seen") if isinstance(d.get("seen"), dict) else {}).items()
                if type(v) in (int, float) and now_s - FORGET_S < v <= now_s + 60}
        seen[who] = now_s
        may = {str(k) for k in (d.get("live") if isinstance(d.get("live"), list) else ())} - {who} | ({who} if live else set())
        lines = {str(k): v for k, v in (d.get("charters") if isinstance(d.get("charters"), dict) else {}).items()
                 if isinstance(v, dict) and k in seen}
        if charter:
            lines[who] = {k: charter[k] for k in TOLD if k in charter}
        alive = sorted(k for k, v in seen.items() if k in may and now_s - v <= ALIVE_S)
        fort, day = d.get("fort"), d.get("day")
        if alive and (day != today or fort not in alive):
            fort = next((k for k in alive if isinstance(fort, str) and k > fort), alive[0])
        ruler_purse._atomic_write(path, json.dumps({"day": today, "fort": fort, "seen": seen, "charters": lines,
                                                    "live": sorted(may & set(seen))},
                                                   ensure_ascii=False).encode("utf-8"))
    return live and fort == who, {k: v for k, v in lines.items() if k != who}


def refresh(cfg, charter: dict | None, tell, live: bool = True) -> None:
    """The spotlight looked up beside the cycle; tell(lit, sisters) when known (a failure: not lit)."""
    cfg = dict(cfg)

    def work():
        lit, sisters = False, {}
        try:
            lit, sisters = spotlight(folder(cfg), label(), time.time(), charter, live)
        except Exception:  # noqa: BLE001  (no folder, a locked file: another look later)
            pass
        tell(lit, sisters)
    try:
        threading.Thread(target=work, daemon=True).start()
    except RuntimeError:
        tell(False, {})


def named(want, key: str | None) -> bool | None:
    """Whether `ruler_spotlight` names this fort: its letter, folder or key; None for "auto"."""
    want = str(want or "auto").strip().casefold()
    if want == "auto":
        return None
    who = label()
    return want in {letter(who).casefold(), who.casefold(), str(key or "").casefold()}
