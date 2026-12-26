"""The ruler, joined to the fort's cycle (docs/ruler-catalog.md; the lease book is ruler_lease.py).

    cycle(s, memory, cfg)       # once a cycle, before planning: the whole turn of the wheel
    push(s, ctx, proposals, notes)   # in the plan: the catalogue adds the open lease's one step
    record(action, reply, memory, now)
    drain()                     # the journal's lines since the last look

A cycle, in this order: an older save's clock; danger suspends the lease, a calm day resumes it; the
lease judged on this report's numbers; a finished call's answer checked again on this report; the
agenda's next item opened as a lease; then, when it is time, a new council (or the founding, once).

Three arms choose, the rest is the same code: `scripted` and `frozen` (ruler_arms.py) answer at
once and for nothing; `live` asks the model beside the cycle (ruler_ask.py) and goes on meanwhile.
Nothing here waits for a file lock, a process or the network.

What must live in the save is in memory.ext["ruler"] (the book). LIVE holds what may be lost at a
restart: the call under way, how long each need has stood, the last line spoken.
"""

from __future__ import annotations

import inspect
import json
import sys
import threading
import time
from copy import deepcopy
from types import SimpleNamespace

import ruler_arms as arms
import ruler_ask as ask
import ruler_call
import ruler_card as cards
import ruler_charter as charter
import ruler_honest as honest
import ruler_lease as lease
import ruler_stance
import ruler_turn as turn

DAY, YEAR = lease.DAY, lease.YEAR
SEASON = 84 * DAY
MODES = ("off", "scripted", "frozen", "live")
CONFIG = {
    "ruler_on": True,
    "ruler_mode": "off",               # off | scripted | frozen | live (config.json, or here)
    "ruler_charter": "",               # scripted: one of ruler_charter.EXAMPLES ("The Warden"); "": drawn from the seed
    "ruler_charter_given": {},         # (0.112) frozen: the charter to play by, found elsewhere (the bench's pairs): then no founding is asked
    "ruler_spotlight": "auto",         # the fort with a council each season: its letter, folder or key; auto: another each day
    "ruler_model_founding": "opus",    # names as in backends.py (the subscription's)
    "ruler_model_council": "sonnet",
    "ruler_answer_tokens": 700,        # what an answer is reckoned at before the call
    "ruler_council_days": 60,          # the spotlight fort: at least this far apart
    "ruler_quiet_days": 672,           # the others: at least two years apart...
    "ruler_stuck_days": 45,            # ...with an empty agenda, or one where nothing could open for so long
    "ruler_arm_days": 14,              # the free arms: a new choice at most this often
    "ruler_founding_wait_days": 28,    # no founding by then: a plain charter meanwhile
    "ruler_answer_days": 20,           # an answer older than this is dropped
    "ruler_stance_days": 84,
    "ruler_calm_days": 1,              # calm this long before a suspended lease goes on
    "ruler_gap_days": 10,              # the ruler away for longer (switched off): its lease ends as yours
    "ruler_max_open": 1,
    "ruler_beside_on": True,           # (0.111) one work of building and one of orders or missions at a time; off: one in all
    "ruler_min_age_days": 30,
    "ruler_suspend_max_days": 120,
    "ruler_push_max": 4,               # steps offered to one plan (select() lets one go)
    "ruler_decree_days": 60,           # a decree is tried this long
    "ruler_dir": "",                   # the purse's folder; "": beside the PC's token file
    "ruler_day_share": 0.9,
    "ruler_hard_cap_on": True,         # (0.111) the cap holds in any ruler_window_h hours, and a call reserves what calls really cost
    "ruler_window_h": 20,
    "ruler_margin": 3,                 # ...so many times its estimate until the first one has told
    "ruler_flight_s": 600,
    "ruler_call_s": 180,
    "ruler_patient_on": True,          # (0.112) a failed call and a bad answer are counted apart; the sign-in is looked at every half hour;
                                       # a model the plan refuses is not asked again, the other one is
    "ruler_net_look_on": True,         # (0.114) before a call the child looks whether the service can be reached; if not, nothing is charged
    "ruler_keep_answers_on": True,     # (0.112) the AI's own words are kept in ruler-log.jsonl, for the morning and for tests
}
# real seconds before the purse is asked again, by what it said
AGAIN_S = {"call in flight": 60, "daily budget": 1800, "night budget": 1800, "provider cooldown": 3600, ruler_call.PAID_KEY: 86400,
           ruler_call.NO_NET: 600,     # (0.114) nothing was sent: every ten minutes, all night if need be
           ruler_call.SIGN_LOST: 7200,  # (0.117) this one is charged
           "not signed in": 1800}      # (0.112) costs nothing to ask, and may be renewed: no longer and longer wait
AGAIN_OTHER_S = 600
SPOT_S = 600
REFUSED = "the model was refused"      # ruler_call._kind_of's words
KEPT_WORDS = 2500                      # characters of an answer kept
BAD_ANSWERS = 3                        # answers in a row that couldn't be used: the turn counts as held

CALLS = None                           # the tests: True/False in place of may_call()'s own look
LIVE: dict = {}


def reset() -> None:
    LIVE.clear()
    LIVE.update(run=None, job=None, lit=None, sisters={}, spot_at=None, again_at=0.0, bad=0, needs={}, menu_at=None,
                calm_since=None, first=None, out=[], line="", pushed=[], waiting="", said=set(),
                # why the last call gave nothing, the one told of, the PC's tokens that day, a founding's model that failed
                trouble="", told="", spent=None, second=False, useless=0, refused=[], panel_cap=0, late=[], honest=False, cfg={})


reset()


# --- small readings ---------------------------------------------------------------------

def mode_of(cfg) -> str:
    v = cfg.get("ruler_mode") if isinstance(cfg, dict) else None
    return v if isinstance(v, str) and v in MODES and cfg.get("ruler_on", True) else "off"


def live() -> bool:
    """Whether the AI ruler has the word: the old strategist's reviews then wait (review.py)."""
    try:
        from planner_core import PLANNER_CONFIG
        return mode_of(PLANNER_CONFIG) == "live" and catalogue() is not None
    except Exception:  # noqa: BLE001
        return False


def _days(cfg, key) -> int:
    v = cfg.get(key)
    return int((v if type(v) in (int, float) and 0 <= v < 1e6 else CONFIG[key]) * DAY)      # (a tick is a whole number)


def catalogue():
    """The catalogue module, or None while there is none."""
    try:
        import ruler_catalog
        return ruler_catalog
    except ImportError as e:
        if getattr(e, "name", None) == "ruler_catalog":
            return None
        raise


def danger(s: dict, memory=None) -> bool:
    """The one reading of danger the book, the push and select() share (ruler_place.danger: a threat about,
    the alarm, a siege, the gates shut, a crisis; not known counts as danger). While the ruler's steps
    may not go, its lease waits too."""
    from ruler_place import danger as why
    return bool(why(s, memory))


def _tick(s) -> int | None:
    d = s.get("date") if isinstance(s, dict) else None
    if not isinstance(d, dict):
        return None
    errors = s.get("_errors")
    if isinstance(errors, (dict, list, tuple, set)) and "date" in errors:
        return None
    y, t = d.get("year"), d.get("tick")
    return y * YEAR + t if type(y) is int and type(t) is int and y > 0 else None


def run_of(s, memory) -> str:
    f = s.get("fort") if isinstance(s.get("fort"), dict) else {}
    for v in (getattr(memory, "fort_run", None), f.get("fort_run"), f.get("world")):
        if isinstance(v, str) and v.strip():
            run = "".join(c for c in v if c.isprintable())[:40]
            return run.encode("utf-8")[:80].decode("utf-8", "ignore") or "fort"      # (80 bytes: the book's keys)
    return "fort"


def own_cycle(s):
    """(the overseer, the fort's folder) in the overseer's own cycle of this fort; else None: a plan
    made for a test, a replay or another fort writes no file and makes no call (as f_saga does)."""
    ov = getattr(sys.modules.get("overseer_cycle"), "_ov", None)
    last = getattr(ov, "LAST_FORT", None)
    if not isinstance(last, dict) or not last.get("key") or last.get("date") != s.get("date") \
            or ov.fort_key(s) != last["key"]:
        return None
    import memstore
    path = getattr(ov, "JOURNAL", None)
    return ov, (path if path is not None else memstore.journal_path(last["key"])).parent


def may_call(s) -> bool:
    """Tokens go only from the fort's own autopilot, acting: not from a dry run beside it, not while
    you have it halted or only advising."""
    if CALLS is not None:
        return CALLS
    at, settings = own_cycle(s), s.get("settings")
    return bool(at and at[0].LAST_FORT.get("acting") is True and not at[0].STOP_FILE.exists()
                and isinstance(settings, dict) and settings.get("mode") != "advisor")


# --- what is told -------------------------------------------------------------------------

def _tell(s, memory, events) -> None:
    """Events to the journal's queue and the ruler's own log; a lease opened or closed also said in
    the log and the fort's chronicle (the in-game panel and the season's report show it)."""
    at = own_cycle(s) if events else None
    for e in events:
        words = cards.said(e)
        if words:
            import chronicle
            chronicle.add(memory, s, "plan", words if len(words) <= 140 else words[:137].rsplit(" ", 1)[0] + "...")
            if at:
                at[0].say(words)
        if e["event"] != "archived":
            LIVE["out"].append(_brief(e, words))
        if at:
            import memstore
            from datetime import datetime
            memstore.append_journal(at[1] / "ruler-log.jsonl", {
                "time": datetime.now().isoformat(timespec="seconds"), "date": s.get("date"), **e})
    if LIVE["trouble"] != LIVE["told"]:
        LIVE["told"], words = LIVE["trouble"], cards.trouble_words(LIVE["trouble"])
        if at and words:
            at[0].say(f"The ruler: no word from the AI: {words}. The fort goes on without it")
    del LIVE["out"][:-60]


def _brief(e: dict, words) -> dict:
    """An event as a journal line (kind "ruler", what happened in "what")."""
    out = {"kind": "ruler", "what": e["event"]}
    x = e.get("lease") or e.get("row")
    if isinstance(x, dict):
        out.update({k: x[k] for k in ("id", "row", "name", "why", "result", "got", "did", "by", "target") if k in x})
        if "to" in x:
            out["target"] = x["to"]
    out.update({k: v for k, v in e.items() if k not in ("event", "lease", "row", "words") or k == "words" and e["event"] != "answer"})
    return {**out, "text": words} if words else out


def _drain(book) -> list[dict]:
    """The events the book holds from calls that couldn't return them."""
    rows = book["ledger"]
    got = [e for e in getattr(rows, "events", ()) if e.get("event") != "archived"]
    if got:
        rows.events[:] = [e for e in rows.events if e.get("event") == "archived"]
    return got


def drain() -> list[dict]:
    out, LIVE["out"] = LIVE["out"], []
    return out


def by_name(fn, **have):
    """fn called with what its own parameters ask for, by name (state is s), in whatever order they
    stand; one it needs and we don't have is a TypeError, as in any call."""
    have["state"] = have["s"]
    return fn(**{k: have[k] for k in inspect.signature(fn).parameters if k in have})


def _safe(notes, what, default, fn, *args, **have):
    """A part of the catalogue failing is a note, never the end of the cycle."""
    try:
        return by_name(fn, **have) if have else fn(*args)
    except Exception as e:  # noqa: BLE001
        notes.append(f"ruler: the catalogue's {what} failed ({type(e).__name__}: {str(e)[:100]})")
        return default


# --- the cycle ------------------------------------------------------------------------------

def cycle(s, memory, cfg) -> list[str]:
    notes: list[str] = []
    mode, now = mode_of(cfg), _tick(s)
    if mode == "off":
        if LIVE["job"] is not None:
            LIVE["job"].stop()
            LIVE["job"] = None
        return notes
    if now is None:
        return notes
    cat = _safe(notes, "file", None, catalogue)
    if cat is None:
        return notes or ["ruler: no catalogue in this version; nothing is chosen"]
    run = run_of(s, memory)
    if LIVE["run"] != run:
        if LIVE["job"] is not None:
            LIVE["job"].stop()
        out = LIVE["out"]
        reset()
        LIVE.update(run=run, out=out)
        _recall(s, run, now)
    settings = s.get("settings") if isinstance(s.get("settings"), dict) else {}
    if type(settings.get("real_day_token_cap")) is int:            # (not read this time: the last one holds)
        LIVE["panel_cap"] = settings["real_day_token_cap"]

    events, LIVE["late"], LIVE["cfg"] = list(LIVE["late"]), [], cfg
    ext = memory.ext
    raw = ext.get("ruler")
    pending = raw.get("pending") if isinstance(raw, dict) else None
    before = raw.get("_tick") if isinstance(raw, dict) else None
    if isinstance(pending, dict) and type(pending.get("asked")) is int and pending["asked"] > now:
        raw["pending"] = None              # asked in a future an older save has undone
        if LIVE["job"] is not None:
            LIVE["job"].stop()
            LIVE["job"] = None
        events.append({"event": "dropped", "why": "an older save was loaded"})
    book = lease.book(ext)
    lease.clock_back(book, now)
    if type(before) is int and now - before > _days(cfg, "ruler_gap_days"):
        for x in list(book["leases"]):
            lease.close(book, x["id"], "owner", "the ruler was away", now, cfg)
    if book["stance"] and book["stance"]["until"] <= now:
        book["stance"] = None

    # (0.110 2.8) dwarves dying: his work rests with the fort, and is given up when they are many
    peril = bool(_safe(notes, "count of the dead", "", honest.note_deaths, s, memory, cfg, now)) or danger(s, memory)
    if peril:
        LIVE["calm_since"] = None
        lease.suspend(book, now)
    else:
        since = LIVE["calm_since"]
        if since is None or since > now:
            since = LIVE["calm_since"] = now
        if any(x["state"] == "suspended" for x in book["leases"]) and now - since >= _days(cfg, "ruler_calm_days"):
            lease.resume(book, now)

    have = dict(s=s, memory=memory, cfg=cfg, now=now, book=book)
    values = {x["measure"]: _safe(notes, "measure", None, cat.value, measure=x["measure"], **have) for x in book["leases"]}
    flags = _safe(notes, "stop flags", {}, cat.flags, **have) if book["leases"] else {}
    events += _drain(book) + lease.step(book, values, flags, now, cfg)
    for fn, args in ((honest.begun, (s, memory, book, cfg, now)), (honest.closed, (events, s, memory, cfg, now)),
                     (honest.named, (s, memory, cfg, now)), (honest.look, (s, memory, book, cfg, now)),
                     (ruler_stance.look, (s, memory, now))):
        events += _safe(notes, "look at what stands", [], fn, *args)
    for e in events:
        if e.get("event") == "closed":
            LIVE["needs"].pop(e["row"]["row"], None)

    menu = None

    def the_menu():
        nonlocal menu
        if menu is None:
            rows = _safe(notes, "menu", [], cat.menu, **have)
            menu = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
            _note_needs(menu, now)
        return menu

    at = LIVE["menu_at"]
    if at is None or not 0 <= now - at < 7 * DAY:
        the_menu()
    events += _harvest(book, the_menu, cat, s, memory, cfg, now, run, mode, notes)
    if not peril:
        events += _open(book, the_menu, now, mode, cfg)
    events += _turn(book, the_menu, cat, s, memory, cfg, now, run, mode, peril, notes)
    if not peril:
        events += _open(book, the_menu, now, mode, cfg)      # a free arm's choice begins the same day
    events += lease.trim(book)
    _tell(s, memory, events)
    _write_card(book, s, run, mode, now, memory)
    return notes


def _note_needs(menu, now) -> None:
    """Since when each row's promise stands unmet; a row off the menu has no need."""
    LIVE["menu_at"], had = now, LIVE["needs"]
    LIVE["needs"] = {r["id"]: had[r["id"]] if type(had.get(r["id"])) is int and had[r["id"]] <= now else now
                     for r in menu if isinstance(r.get("id"), str) and r.get("now_value") != r.get("target")}


def _open(book, the_menu, now, mode, cfg) -> list[dict]:
    """The agenda's next item that can open becomes the lease."""
    if not book["agenda"] or not lease.seat_free(book, cfg):
        return []
    for _try in range(3):
        got = lease.next_agenda(book, the_menu(), now, cfg)
        if got is None:
            break
        item, row = got
        row_id = item["row"]
        try:
            lease.open_lease(book, row, item, now, mode, cfg)
            opened = True
        except ValueError:
            opened = False
        i = next((i for i, x in enumerate(book["agenda"]) if x["row"] == row_id), None)
        if i is not None:
            del book["agenda"][i]
        if opened:
            break
    return _drain(book)


# --- the turns --------------------------------------------------------------------------------

def _since(tick, now) -> int:
    return now - tick if type(tick) is int and tick <= now else 1 << 60


def council_due(book, mode, now, cfg, lit) -> bool:
    last = book["turns"].get("council")
    gone = _since(last, now)
    idle = not book["agenda"] and not book["leases"]
    if mode != "live":
        idle = idle or lease.beside_on(cfg) and not book["agenda"] and lease.seat_free(book, cfg)
        return idle and gone >= _days(cfg, "ruler_arm_days")
    closed = max([r["closed"] for r in book["ledger"]], default=None)
    if lit:
        fresh = last is None or now // SEASON != last // SEASON or (closed is not None and closed > last)
        return gone >= _days(cfg, "ruler_council_days") and fresh
    waits = [x for x in (last, closed) if x is not None]
    stuck = bool(book["agenda"]) and not book["leases"] and (
        not waits or now - max(waits) >= _days(cfg, "ruler_stuck_days"))
    return (idle or stuck) and gone >= _days(cfg, "ruler_quiet_days")


def _kinds(cat, cfg) -> list:
    """The kinds a plan may hold: the catalogue's, without those switched off its menu."""
    offered = getattr(cat, "offered_kinds", None)
    return list(offered(cfg) if callable(offered) else getattr(cat, "ROW_KINDS", None) or turn.ROW_KINDS)


def _facts(cat, s, cfg, notes) -> dict:
    """What a founding is told and may choose from: the plan's kinds are the catalogue's."""
    return _safe(notes, "charter facts", {}, charter.facts, s=s, kinds=_kinds(cat, cfg))


def _set_charter(book, chosen, now, done: bool) -> list[dict]:
    book["charter"] = chosen           # (the arms read its plan there, ruler_charter.sync puts it to work)
    if done:
        book["turns"]["founding"] = now
    return [{"event": "founded", "charter": chosen, "by": "live" if done else "script"}]


def _turn(book, the_menu, cat, s, memory, cfg, now, run, mode, peril, notes) -> list[dict]:
    events: list[dict] = []
    LIVE["waiting"] = "" if not peril else "rests while the fort mourns its dead" if honest.honest(cfg) and honest.grief(memory) \
        else "waits until the danger is over"
    calls = mode in ("live", "frozen") and may_call(s)
    if calls or own_cycle(s):
        _look_up(s, book, cfg, mode)
        if book["charter"] is None and LIVE["lit"] is None:       # the sister forts first: a cycle or two
            LIVE["waiting"] = LIVE["waiting"] or "waits for word of the other forts"
            return events
    if mode == "frozen" and "founding" not in book["turns"] and cfg.get("ruler_charter_given") and charter.clean(cfg["ruler_charter_given"]).get("plan"):
        events += [{**e, "by": "given"} for e in _set_charter(book, deepcopy(cfg["ruler_charter_given"]), now, True)]
    if mode != "scripted" and "founding" not in book["turns"]:
        if calls and LIVE["lit"] is not None and _ready(book):
            _ask_founding(book, _facts(cat, s, cfg, notes), cfg, now, run)
        if book["charter"] is None:
            first = LIVE["first"]
            if first is None or first > now:
                first = LIVE["first"] = now
            if now - first < _days(cfg, "ruler_founding_wait_days"):
                LIVE["waiting"] = LIVE["waiting"] or "waits for its charter"
                return events
    if book["charter"] is None:
        given = charter.EXAMPLES.get(cfg.get("ruler_charter")) if mode == "scripted" else None
        chosen, may = deepcopy(given) if given else charter.scripted_charter(
            s, _seed(run), list(LIVE["sisters"].values())), _kinds(cat, cfg)
        chosen["plan"] = [k for k in chosen["plan"] if k in may]
        events += _set_charter(book, chosen, now, False)
        LIVE["spot_at"] = None         # told to the sisters at the next cycle: forts begun together part from it
    if peril or book["pending"] is not None:
        return events
    have, state = dict(s=s, memory=memory, cfg=cfg, now=now, book=book), None
    dead = False
    if mode == "scripted" and any(turn.may_close(x, now, cfg) for x in book["leases"]) and \
            _since(book["turns"].get("council"), now) >= _days(cfg, "ruler_arm_days"):
        state = _safe(notes, "slice", {}, cat.slice_, **have)
        dead = bool(arms.dead(book, state, now, cfg))      # (the free chooser lets go of one that stands still)
    if not dead and not council_due(book, mode, now, cfg, LIVE["lit"]):
        return events
    menu = the_menu()
    if mode == "live" and not (calls and LIVE["lit"] is not None and _ready(book)):
        LIVE["waiting"] = LIVE["waiting"] or "waits for its council"
        return events
    # (a hall under way blocks the other halls: a live council still looks at a lease old enough to be closed)
    review = mode == "live" and any(turn.may_close(x, now, cfg) for x in book["leases"])
    beside = mode != "live" and lease.beside_on(cfg) and bool(book["leases"])
    if not review and not dead and not arms.feasible(book, menu, now, cfg, beside):
        LIVE["waiting"] = "nothing on its menu can begin now"
        if mode != "live":
            book["turns"]["council"] = now
        return events
    offers = _offers(cat, book, s, memory, cfg, now, notes)
    if state is None:
        state = _safe(notes, "slice", {}, cat.slice_, **have)
    if mode == "live":
        text = turn.council_message(book["charter"], book, state, menu, offers, cfg, now)
        _start(book, "council", turn.front(ruler_stance.names(cfg), lease.beside_on(cfg)), text, cfg.get("ruler_model_council"), cfg, now, run, _shown(text))
        return events
    answer = getattr(arms, mode)(book, menu, offers, now, cfg, LIVE["needs"], state)
    book["turns"]["council"] = now
    return events + _apply(book, answer, offers, now, mode, cfg)


def _shown(text) -> list[str]:
    """The rows the council really saw, and (0.117) the small orders: a long message is cut by whole lines (ruler_turn._message)."""
    lines = text.split("\n")
    out = []
    for part in ("MENU", "DECREES"):
        for line in lines[lines.index(part) + 1:] if part in lines else ():
            if not line.startswith("{"):
                break               # the next part: NOT NOW, the ledger (its rows are objects too)
            row = json.loads(line)
            if isinstance(row.get("id"), str):
                out.append(row["id"])
    return out


def _offers(cat, book, s, memory, cfg, now, notes) -> list[dict]:
    rows = _safe(notes, "decrees", [], cat.decrees, s=s, memory=memory, cfg=cfg, now=now, book=book,
                 actions=_naming())
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _naming() -> tuple:
    """The naming actions, when this version has them (bridge and brain are always of one version:
    bridge_safety.stale_stop)."""
    from dfhack import PROJECT_ROOT
    return ("name_hall", "name_squad") if (PROJECT_ROOT / "lua" / "ai-feat-naming.lua").is_file() else ()


def _ready(book) -> bool:
    return LIVE["job"] is None and book["pending"] is None and time.monotonic() >= LIVE["again_at"]


def _look_up(s, book, cfg, mode) -> None:
    """The spotlight and the sister forts' charters, looked up beside the cycle now and then."""
    at, clock = LIVE["spot_at"], time.monotonic()
    if at is not None and clock - at < (SPOT_S if book["charter"] else 60):
        return
    LIVE["spot_at"], mine = clock, LIVE["run"]
    own = own_cycle(s)
    fixed = ask.named(cfg.get("ruler_spotlight"), own[0].LAST_FORT.get("key") if own else None)
    # (a stand-in until the founding's call comes through is no word on this fort)
    mine_ = book["charter"] if mode == "scripted" or "founding" in book["turns"] else None

    def tell(lit, sisters):
        if LIVE["run"] == mine:
            LIVE["sisters"], LIVE["lit"] = sisters, lit if fixed is None else fixed
    ask.refresh(cfg, mine_, tell, mode == "live" and may_call(s))


def _seed(run) -> str:
    """The same for this fort's whole run, another for each sister (six forts begun in one minute too)."""
    return f"{run}/{ask.label()}"


def _ask_founding(book, facts, cfg, now, run) -> None:
    LIVE["facts"] = facts
    _start(book, "founding", turn.founding_front(ruler_stance.names(cfg)), turn.founding_message(facts, charter.seeds(facts, _seed(run)), ask.sister_lines(LIVE["sisters"])),
           cfg.get("ruler_model_council" if LIVE["second"] else "ruler_model_founding"), cfg, now, run, [])


def _start(book, kind, front, message, model, cfg, now, run, rows) -> None:
    model = _model(model, cfg)
    from dfhack import read_config
    tokens = cfg.get("ruler_answer_tokens")
    estimate = turn.estimate(front, message, tokens if type(tokens) is int and tokens > 0 else 700)
    how = dict(cfg, strategist_backend=read_config().get("strategist_backend"),      # "api": refused there
               ruler_panel_cap=LIVE["panel_cap"])
    job = LIVE["job"] = ask.start(kind, front, message, model, estimate, how)
    job.model = str(model or "")[:40]
    book["pending"] = {"ticket": job.id, "kind": kind, "asked": now, "run": run, "rows": rows}


def _patient(cfg) -> bool:
    return cfg.get("ruler_patient_on", True) is True


def _wait_s(why, job, cfg) -> float:
    """How long till the next call after this failure."""
    if _patient(cfg):
        name = getattr(job, "model", "")
        if why == REFUSED and name and name not in LIVE["refused"]:
            LIVE["refused"].append(name)
            if _model(name, cfg) != name:
                return AGAIN_S.get("call in flight", 60)       # (the other one, at once)
    elif why == "not signed in":
        why = ""                       # (as before 0.112)
    return AGAIN_S.get(why, AGAIN_OTHER_S * 2 ** min(LIVE["bad"], 5))


def _model(name, cfg):
    """(0.112) The model to ask: `name`, or his other one when the plan has refused it since the start (a council's model
    that was gone was asked again all night, each time for its estimate). Both refused: `name`, later and later."""
    if not _patient(cfg) or name not in LIVE["refused"]:
        return name
    others = [cfg.get("ruler_model_council"), cfg.get("ruler_model_founding")]
    return next((x for x in others if isinstance(x, str) and x and x not in LIVE["refused"]), name)


def _harvest(book, the_menu, cat, s, memory, cfg, now, run, mode, notes) -> list[dict]:
    """A finished call: is the answer still this fort's, still fresh, and does it hold today?"""
    p, job = book["pending"], LIVE["job"]
    if p is None:
        if job is not None:                    # an older save that never asked: the answer isn't its own
            job.stop()
            LIVE["job"] = None
        return []
    if job is None or p["ticket"] != job.id or p["run"] != run:
        book["pending"] = None                 # asked before a restart: nobody is waiting for it any more
        if job is not None:
            job.stop()
            LIVE["job"] = None
        return [{"event": "dropped", "why": "the call was lost at a restart"}]
    if mode == "scripted" or mode == "frozen" and p["kind"] == "council":
        job.stop()
        LIVE["job"], book["pending"] = None, None
        return [{"event": "dropped", "why": "the ruler's mode was changed"}]
    if now - p["asked"] > _days(cfg, "ruler_answer_days"):
        job.stop()
        LIVE["job"], book["pending"], LIVE["again_at"] = None, None, time.monotonic() + AGAIN_OTHER_S
        LIVE["trouble"] = "the answer came too late"
        return [{"event": "dropped", "why": "the answer came too late"}]
    r = job.result
    if r is None:
        return []
    LIVE["job"], book["pending"] = None, None
    if isinstance(r.get("day"), dict):
        LIVE["spent"] = {"used": r["day"].get("used"), "left": r["day"].get("left"), "at": time.strftime("%d %b").lstrip("0")}
    kind = p["kind"]
    if "denied" in r or r.get("error"):
        why = r.get("denied") or r["error"]
        unsent = _patient(cfg) and (why in ask.UNSENT or ask.unsent(r))       # (0.114) it never left this PC: no failure of the AI's, or of its model
        LIVE["bad"] += 0 if "denied" in r or unsent else 1
        if why not in cards.QUIET and not (why == "provider cooldown" and LIVE["trouble"] in ("rate limit", "overage")):
            LIVE["trouble"] = str(why)[:120]
        # (the council's model founds the next time: one the plan does not offer would else keep every council waiting)
        LIVE["second"] = LIVE["second"] or kind == "founding" and "denied" not in r and not r.get("limit") and not unsent
        LIVE["again_at"] = time.monotonic() + _wait_s(why, job, cfg)
        return [{"event": "no_answer", "of": kind, "why": str(why)[:120]}]
    if kind == "founding":
        answer, problems = turn.check_founding(r["text"], LIVE.get("facts") or {}, cfg)
    else:
        offers = [x for x in _offers(cat, book, s, memory, cfg, now, notes) if x.get("id") in p["rows"]]
        menu = [x for x in the_menu() if x.get("id") in p["rows"]]
        answer, problems = turn.check_council(r["text"], menu, offers, book, now, cfg)
    if kind != "founding" and answer is not None and problems and LIVE["honest"] \
            and not (answer["agenda"] or answer["stance"] or answer["decrees"] or answer["close"]):
        answer = None                          # (0.111) all he said was refused: that is no "keep the course"
    events = [{"event": "answer", "of": kind, "model": getattr(job, "model", ""), "used": answer is not None, "tokens": r.get("used"), "problems": [str(x)[:120] for x in problems[:8]]}]
    if cfg.get("ruler_keep_answers_on", True) is True:
        events[0]["words"] = str(r.get("text") or "")[:KEPT_WORDS]
    LIVE["trouble"] = "unusable" if answer is None else ""
    if answer is None:
        count = "useless" if _patient(cfg) else "bad"      # (0.112: two calls that never came through and one bad answer were "three")
        LIVE[count] += 1
        LIVE["again_at"] = time.monotonic() + AGAIN_OTHER_S
        if LIVE[count] >= BAD_ANSWERS:         # the tokens went; it waits like a turn that was held
            LIVE["bad"] = LIVE["useless"] = 0
            book["turns"][kind] = now
        return events
    LIVE["bad"] = LIVE["useless"] = 0
    if kind == "founding":
        answer, moved = charter.apart(answer, list(LIVE["sisters"].values()), (LIVE.get("facts") or {}).get("grammar"))
        if moved:                              # too near a sister fort: its look, not its mind, steps aside
            events.append({"event": "apart", "fields": moved})
        return events + _set_charter(book, answer, now, True)
    book["turns"]["council"] = p["asked"]
    return events + _apply(book, answer, offers, now, "live", cfg)


def _apply(book, answer, offers, now, by, cfg) -> list[dict]:
    """A checked answer into the book. An empty agenda keeps the one that stands."""
    for x in list(book["leases"]):
        if x["id"] in answer["close"]:
            v, half = x["last"], (x["start"] + x["target"]) / 2
            part = v is not None and (v >= half if x["target"] > x["start"] else v <= half)
            lease.close(book, x["id"], "part" if part else "missed", "the ruler let it go", now, cfg)
    if answer["agenda"]:
        book["agenda"] = [dict(x) for x in answer["agenda"]]
        book.pop("_wait", None)
    if answer["stance"]:
        book["stance"] = {"name": ruler_stance.of(answer["stance"], cfg), "until": now + _days(cfg, "ruler_stance_days")}
    # (0.109.4) an order's id comes again (the slabs, a second room, another name): only the very same one still to be
    # carried out is not given twice. It was dropped without a word while the old one stood among the last four
    rows = {r.get("id"): r for r in offers}
    had = {d["id"]: d["what"] for d in book["decrees"] if d.get("seen") is None and d.get("gone") is None
           and 0 <= now - d["at"] <= _days(cfg, "ruler_decree_days")}
    new = [{"id": d["id"], "kind": str(rows[d["id"]].get("kind") or "decree"), "what": d["param"], "at": now, "seen": None}
           for d in answer["decrees"] if d["id"] in rows and (d["id"] not in had or had[d["id"]] != d["param"])]
    given = {d["id"] for d in new}
    book["decrees"] = ([d for d in book["decrees"] if d["id"] not in given] + new)[-4:]
    if answer["wish"]:
        book["wish"] = answer["wish"]
    if answer["line"]:
        LIVE["line"] = answer["line"]
    return _drain(book) + [{"event": "council", "by": by, "agenda": [x["row"] for x in answer["agenda"]],
                            "next": [cards.full_name(x) for x in answer["agenda"]],
                            "orders": [str(rows[d["id"]].get("title") or "").strip() + (f": {d['what']}" if isinstance(d["what"], str) else "")
                                       for d in new],
                            "stance": answer["stance"], "decrees": [[d["id"], d["what"]] for d in new],
                            "closed": answer["close"], "line": answer["line"], "wish": answer["wish"]}]


# --- in the plan --------------------------------------------------------------------------------

def _decree_steps(cat, book, s, cfg, now) -> list:
    """The decrees not yet carried out, the oldest first, as the catalogue's steps: [(its id, the proposal)]. All of
    them (0.109.4): one the game refuses for good kept the other of its council waiting until both were too old."""
    if not callable(getattr(cat, "decree_step", None)):
        return []                          # the catalogue's push reads the book itself
    out = []
    for d in book["decrees"]:
        if d.get("seen") is None and d.get("did") is None and d.get("gone") is None and 0 <= now - d["at"] <= _days(cfg, "ruler_decree_days"):
            open_ = getattr(cat, "decree_open", None)      # (0.117) offered weeks ago: is the room still one to spare today?
            if callable(open_) and not open_(s, d["id"], d["what"], cfg):
                continue
            p = by_name(cat.decree_step, decree={"id": d["id"], "param": d["what"]}, s=s, cfg=cfg)
            if p is not None:
                out.append((d["id"], p))
    return out


def push(s, ctx, proposals, notes) -> None:
    """The steps of the open lease (none: a stance may still use the slot) and of a decree. It can only
    add, and only so many; what the fort's own rules planned stays as it is, in its order."""
    LIVE["pushed"], LIVE["honest"] = [], honest.honest(ctx.cfg)
    if mode_of(ctx.cfg) == "off" or danger(s, ctx.memory) or honest.honest(ctx.cfg) and honest.grief(ctx.memory):
        return
    cat = catalogue()
    book = ctx.memory.ext.get("ruler")
    if cat is None or not isinstance(book, dict) or not isinstance(book.get("leases"), list):
        return
    held = [x for x in book["leases"] if x.get("state") == "open"]
    if not held and any(x.get("state") == "suspended" for x in book["leases"]):
        return
    kept, whose, keep = list(proposals), {}, []

    def ask(entry, stance) -> list:
        copies = deepcopy(proposals)                       # it gets copies: the fort's own can't be changed
        given, ids = list(copies), {id(p) for p in copies}
        got = by_name(cat.push, lease=entry, s=s, ctx=SimpleNamespace(**vars(ctx)), memory=ctx.memory,
                      cfg=ctx.cfg, now=ctx.now, book=book, proposals=given, notes=notes, stance=stance)
        out = [p for p in (got if isinstance(got, list) else given) if id(p) not in ids]
        keep.append((copies, out))                         # (they stay: an id is one's own only while it lives)
        whose.update({id(p): entry["id"] if entry and not getattr(p, "stance", False) else None for p in out})
        return out
    if len(held) > 1:                                      # (0.111) two works share the slot by turns; the stance has what they leave
        first = ctx.now // DAY // 4 % 2
        steps = [(None, p) for e in (held if not first else held[::-1]) for p in ask(e, None)]
        steps = steps or [(None, p) for p in ask(held[0], book.get("stance"))]
    else:
        steps = [(None, p) for p in ask(held[0] if held else None, book.get("stance"))]
    most = ctx.cfg.get("ruler_push_max")
    steps = steps[:most if type(most) is int else CONFIG["ruler_push_max"]]
    small = _decree_steps(cat, book, s, ctx.cfg, ctx.now)
    if honest.honest(ctx.cfg):
        honest.note_asked(s, ctx.memory, [d for d in book["decrees"] if d.get("seen") is None and d.get("gone") is None])
    small += [(None, p) for p in honest.name_steps(s, ctx.memory, ctx.cfg, ctx.now)]
    # one slot for both: they lead it by turns, so a decree refused for ever never holds the lease up
    steps = small + steps if ctx.now // DAY // 2 % 2 == 0 else steps + small
    proposals[:] = kept + [p for _d, p in steps]
    # (a stance's step is not the lease's: it must not turn "the rules did it" into the ruler's own work)
    LIVE["pushed"] = [(whose.get(id(p), held[0]["id"] if held and not getattr(p, "stance", False) else None), d, p) for d, p in steps]      # (the step itself: its action may still change)


def record(action, reply, memory, now) -> None:
    """A step the game took: counted on its lease (a promise met without one is not the ruler's), or
    its decree is done."""
    book = memory.ext.get("ruler")
    if not isinstance(book, dict) or not isinstance(action, dict):
        return
    # known by the step, not by its first wording: the taboo, or select(), may have changed the action since
    # (a hall without its statues, a smaller order): it went uncounted, and its lease never knew its building
    of = next((x for x in LIVE["pushed"] if x[2].action is action or x[2].action == action), None)
    if of is None:
        return
    cat, ok = catalogue(), reply.get("ok") is True
    decree = of[1] if of[1] is not None else action.get("decree")
    if callable(getattr(cat, "dispatched", None)):         # the catalogue keeps its own account too
        theirs = dict(book, leases=[]) if getattr(of[2], "stance", False) else book
        if theirs is book and of[0] is not None and len(book.get("leases") or []) > 1:      # (0.111) counted on the work it was for
            theirs = dict(book, leases=[x for x in book["leases"] if x.get("id") == of[0]])
        by_name(cat.dispatched, s=None, action=action, reply=reply, memory=memory, now=now, book=theirs)
    elif ok and decree is None:
        for x in book.get("leases") or []:
            if x.get("id") == of[0]:
                x["did"] = (x["did"] if type(x.get("did")) is int else 0) + 1
    honest.note_named(action, reply, memory, now)
    if decree is not None:
        for d in book.get("decrees") or []:
            if d.get("id") == decree and d.get("seen") is None and d.get("gone") is None:
                if not LIVE["honest"]:
                    d["seen"] = now if ok else None      # (as before 0.110)
                elif ok:                       # (0.110 2.8) its yes; carried out only when a report shows it (honest.look)
                    d["did"] = now
                else:
                    LIVE["late"] += honest.refused(d, reply, now)


def taboo_word(action, reply, memory) -> None:
    """(0.110 2.8) The taboo's exceptions, said the first time each."""
    try:
        words = charter.note_sent(action, reply, memory)
    except Exception:  # noqa: BLE001  (a count, no more)
        return
    if words:
        LIVE["late"].append({"event": "taboo", "words": words})


def planned(plan, s, memory, cfg):
    """plan(s, memory, cfg), a season's stance moving the sliders for this one plan only (the
    catalogue's ruler_stance_sliders, off: in replay they cost safety steps): the report,
    the panel and every other reader keep the owner's own."""
    settings, traits = s.get("settings") if isinstance(s, dict) else None, None
    if mode_of(cfg) != "off" and isinstance(settings, dict):
        try:
            cat, book = catalogue(), memory.ext.get("ruler")
            stance = book.get("stance") if isinstance(book, dict) else None
            if stance and callable(getattr(cat, "stance_traits", None)) and not danger(s, memory):
                traits = by_name(cat.stance_traits, s=s, stance=stance, cfg=cfg)
        except Exception:  # noqa: BLE001  (the owner's sliders, then)
            traits = None
    if not isinstance(traits, dict):
        return with_works(plan, s, memory, cfg)
    s["settings"] = dict(settings, traits=traits)
    try:
        return with_works(plan, s, memory, cfg)
    finally:
        s["settings"] = settings


def with_works(plan, s, memory, cfg):
    """The plan with the ruler's great works switched on (ruler_works). In every mode: what a lease began is brought
    to its end, or called off, with the ruler switched off too."""
    import ruler_works
    said, own = [], cfg
    try:
        own = ruler_works.apply(s, memory, cfg)
    except Exception as e:  # noqa: BLE001
        said.append(f"ruler: the great works' switches failed ({type(e).__name__}: {str(e)[:100]})")
    out = plan(s, memory, own)
    try:
        more = ruler_works.closers(s, memory, cfg)
        if more:
            out[0].extend(more)
    except Exception as e:  # noqa: BLE001
        said.append(f"ruler: calling a great work off failed ({type(e).__name__}: {str(e)[:100]})")
    if said and isinstance(out, tuple):
        out[1].extend(said)
    return out


# --- the card -------------------------------------------------------------------------------------

def _card_path():
    from dfhack import logs_dir
    return logs_dir() / cards.FILE


_CARD = {"next": None, "thread": None}     # the newest card not yet on the disk, and who writes it
_CARD_LOCK = threading.Lock()


def _card_writer() -> None:
    """Beside the cycle: a slow disk, or the page holding the file open, keeps no fort waiting."""
    from dfhack import write_atomic
    while True:
        with _CARD_LOCK:
            job, _CARD["next"] = _CARD["next"], None
            if job is None:
                _CARD["thread"] = None
                return
        path, text = job
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(path, text)
        except OSError:
            pass                   # a locked file: the next cycle writes it


def _work_words(book, s, memory, now) -> str:
    """How the open lease's building or order stands: a hall's own number moves only on its last day."""
    try:
        from ruler_facts import lease_work
        return str(lease_work(s, memory, min(book["leases"], key=lambda e: e.get("kind") in lease.SMALL), now).get("work") or "") if book["leases"] else ""
    except Exception:  # noqa: BLE001  (an odd report: nothing said)
        return ""


def _write_card(book, s, run, mode, now, memory=None) -> None:
    if own_cycle(s) is None:
        return
    data = cards.build(book, mode, now, LIVE["line"], LIVE["lit"] if mode == "live" else None, LIVE["waiting"],
                       _work_words(book, s, memory, now), LIVE["trouble"] if mode != "scripted" else "",
                       book["pending"] is not None, LIVE["spent"])
    data.update(written=time.time(), run=run, needs=LIVE["needs"])
    if honest.honest(LIVE["cfg"]) and memory is not None:       # (0.110 2.8)
        gave = charter.exceptions(memory)
        data.update(({"exceptions": gave["words"]} if gave else {}), **({"grief": True} if honest.grief(memory) else {}))
    job = (_card_path(), json.dumps(data, ensure_ascii=False))
    with _CARD_LOCK:
        _CARD["next"] = job                    # one still waiting is out of date
        if _CARD["thread"] is not None:
            return
        _CARD["thread"] = threading.Thread(target=_card_writer)      # (no daemon: the last card is still written at the end)
        try:
            _CARD["thread"].start()
        except RuntimeError:
            _CARD["thread"] = None


def _recall(s, run, now) -> None:
    """After a restart: how long the needs have stood and the last line, from the card's own file."""
    if own_cycle(s) is None:
        return
    try:
        d = json.loads(_card_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(d, dict) and d.get("run") == run:
        needs = d.get("needs")
        LIVE["needs"] = {k: v for k, v in (needs if isinstance(needs, dict) else {}).items() if type(v) is int and v <= now}
        LIVE["line"] = d["line"] if isinstance(d.get("line"), str) else ""
        LIVE["spent"] = d["spent"] if isinstance(d.get("spent"), dict) else None
