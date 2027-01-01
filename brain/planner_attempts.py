"""(F2b) One attempt ledger for every action (see the comment below).

Kept out of planner_core_refusals: planner_core's names and each part's names
are pinned (tests/test_r7_d3.py); planner_core_refusals.note_refusal books
here through a local import, and planner_refusal_streak.wait consults it."""

from __future__ import annotations

import hashlib
import json
import re

from digest import _d, _l
from planner_core_base import EMERGENCY, TICKS_PER_DAY
from planner_core_refusals import OWN_PACE, is_release

# --- (F2b) One attempt ledger for every action ---------------------------------------------
# The back-offs above are keyed by rule plus a whitelist of parameters
# (REFUSAL_KEYS): a site the bridge chose in Lua is invisible, a refusal under a
# new bridge version is tried again at once, and the waits are in game days,
# which pass in about one cycle in a fast fort (D, 26 Nov: a butcher's shop
# refused about 19 times in 7 h, its waits already doubled to 64 then 84 game
# days). This ledger is one record per attempt key:
#   * the key: the action's type and its parameters (fix148 B1: quantities aside), canonicalised
#     (attempt_key); the record holds the target the bridge answered with
#     (reply_target: a building, project, zone, site or x/y/z) and the reason
#     normalised (norm_reason: counts and bracketed lists aside);
#   * the outcomes: "ok" (done), "refused", "error" (a Lua error, or no answer),
#     "none" (done, nothing changed: record_no_effect, from a caller that can tell);
#   * the hold: a refusal or a Lua error holds the key 1 game day, then 2, 4 ...
#     (LEDGER_MAX_DAYS), and at least LEDGER_FIRST_MINUTES real minutes, doubling;
#     the same outcome for the same target with the same reason LEDGER_STREAK
#     times in a row holds it for the backstop (LEDGER_BACKSTOP_DAYS game days and
#     LEDGER_BACKSTOP_MINUTES real minutes, the longer, doubling each time after,
#     capped), said once ("held: <action> at <target>: <reason> x3"). An unsure
#     failure ("none", no answer) holds only from the streak on.
#   * a hold ends early when what the action depends on changes (fingerprint:
#     NOT the bridge's version; the levels finished when the reason is about
#     room (fix148 B2: not for a step tied to one entrance, zone or spot), the wells for water, the farm plots for farms, the dwarves when it is
#     about people); a changed parameter is another key; a changed target or
#     reason begins the streak again.
# Kept in Memory.repeat_book["attempts"] (old saves: empty), at most LEDGER_KEEP
# records (the working memory's budget). Consulted in select() through
# planner_refusal_streak.wait (the same exemptions: emergencies, critical
# defence, releases, transient survival steps). The module constants may be
# overridden by a cfg key of the same name in lower case (kept out of
# PLANNER_CONFIG, whose keys are pinned by test_r7_d6).
LEDGER_BOOK = "attempts"
LEDGER_FIRST_DAYS = 1
LEDGER_MAX_DAYS = 28
LEDGER_FIRST_MINUTES = 2
LEDGER_MAX_MINUTES = 60
LEDGER_STREAK = 3
LEDGER_BACKSTOP_DAYS = 28
LEDGER_BACKSTOP_MAX_DAYS = 336
LEDGER_BACKSTOP_MINUTES = 60
LEDGER_BACKSTOP_MAX_MINUTES = 720
LEDGER_KEEP = 32          # (0.106 upkeep) was 24: with more steps sent a cycle a failing one was pushed out and began again
LEDGER_KEEP_OLD = 24      # ...and still is with upkeep_on off
LEDGER_WHY_MAX = 80
LEDGER_FORGET_DAYS = 2 * 336
# (item7) bounded by design, not by luck: the ledger's own text at most LEDGER_BYTES
# (the working memory's 32 KB holds it beside the refusal streaks and the dead); each
# record's strings capped (_fit), so LEDGER_KEEP records of the longest kind fit (0.106: 32 of the ordinary kind; the text cap decides); one
# rule's settled records (done, or a hold over) at most LEDGER_RULE_SETTLED, so a
# chatty rule doesn't push out the others' history. Pruned oldest first, settled
# before open (a hold running, a streak counting); an open record goes only when the
# open ones alone pass the caps, the one ending first first.
LEDGER_BYTES = 6000
LEDGER_RULE_SETTLED = 4
LEDGER_LABEL_MAX = 48
LEDGER_TARGET_MAX = 32
LEDGER_TYPE_MAX = 32
LEDGER_RULE_MAX = 24
NO_EFFECT_WORDS = "done, nothing changed"
NOT_SEEN_WORDS = "ordered, but never seen done"      # (0.110 r3) the effect ledger's words for the same thing
TARGET_KEYS = ("building_id", "project_id", "zone_id", "entrance_id", "site_id", "pile_id", "location_id",
               "squad_id", "unit_id", "item_id", "workshop")
# (r3) what the effect ledger (effect_ledger.NOT_SEEN) and planner_repeat_holds say of a step that was done and changed
# nothing for long: its rest doubles, a defence step's too (planner_refusal_streak.cap_ticks)
NOT_SEEN = "ordered, but never seen done"
KIT_BACK, KIT_NONE = "the armour handed out did not stay", "nothing assigned"
NO_CHANGE = (NOT_SEEN, KIT_BACK, KIT_NONE)
# ...and the facts that end such a rest early: the squads there are, their rooms, what the owner asks for
SQUAD_STEPS = {"squad_trim": "militarism", "squad_fill": "militarism", "make_squad": "militarism", "gear_barracks_move": "rooms",
               "squad_barracks": "rooms", "gear_bow_barracks": "rooms", "fix_gear_gaps": "", "assign_kit": "", "assign_bolts": "", "gear_bolts_sort": "", "assign_quivers": "", "gear_flasks": "", "gear_now": ""}
_LUA_ERROR = re.compile(r"\.lua:\d+:|attempt to (index|call|compare|perform|concatenate)|stack traceback")
_COORD = re.compile(r"\(?\b(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\b\)?")
# (0.116c) "no free #x# of roofed floor" is no word about people: every newcomer ended that hold
_PEOPLE = re.compile(r"\b(nobody|no one|dwarf|dwarves|citizens?|free(?! (?:floor|tile|spot|soil|roofed|#x#))|worker|workers|soldiers?)\b", re.I)


def _lc(cfg, name: str):
    """A ledger constant, or its cfg override (the name in lower case)."""
    v = _d(cfg).get(name.lower())
    default = globals()[name]
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else default


def _canon(v):
    """A parameter's value in a stable form: dicts by key, lists of plain values sorted."""
    if isinstance(v, dict):
        return {str(k): _canon(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, (list, tuple)):
        items = [_canon(x) for x in v]
        if all(isinstance(x, (int, float, str, bool)) or x is None for x in items):
            try:
                return sorted(items, key=lambda x: (str(type(x)), x))
            except TypeError:
                return sorted(items, key=str)
        return items
    return v


# (fix148 B1) parameters that are a quantity, not a target: they move each cycle (the
# farm's tiles, a pasture's size, the dead to unforbid, an order's amount), so with them
# in the key every attempt was a new one and the streak never reached LEDGER_STREAK
# (farms, new_pasture, burial, cavern_farm). Left out of the key when a plain number; a
# spot (an `at` x/y/z) or a list stays.
QUANTITY_KEYS = frozenset({"tiles", "count", "amount", "max", "min", "limit", "quantity", "beds", "tables", "at",
                           "miners"})      # (0.110 r3) with miners to keep or without: the same raise


def _quantity(k, v) -> bool:
    return k in QUANTITY_KEYS and isinstance(v, (int, float)) and not isinstance(v, bool)


def attempt_text(action) -> str:
    """The action's type and its parameters, canonicalised (dry_run and
    (fix148 B1) the quantities aside: QUANTITY_KEYS; (0.109) a work order's
    `approve` too: booked with it and looked up without, no order's hold ever held)."""
    a = {k: v for k, v in _d(action).items() if k != "dry_run" and not _quantity(k, v)}
    if isinstance(a.get("entrance_spot"), str):          # (0.105.148 B3) the spot, not the renumbered id
        a.pop("entrance_id", None)
    if a.get("type") == "work_order":                    # (0.109) select() adds it after the hold was looked up
        a.pop("approve", None)
        a.pop("magma", None)                             # (0.118y) nor these (at_magma): no hold of an order at a magma smelter held
        a.pop("share", None)
    return json.dumps(_canon(a), sort_keys=True, default=str, separators=(",", ":"))


def attempt_key(p) -> str:
    """The ledger's key of a proposal (or a bare action): short, stable."""
    a = getattr(p, "action", p)
    return hashlib.sha1(attempt_text(a).encode("utf-8")).hexdigest()[:12]


def _label(a: dict) -> str:
    a = _d(a)
    bits = [str(a.get("type") or "action").replace("_", " ")]
    for k in ("kind", "recipe", "name", "job", "what", "post", "office"):
        if isinstance(a.get(k), (str, int)) and not isinstance(a.get(k), bool):
            bits.append(str(a[k]))
            break
    return " ".join(bits)[:48]


def reply_target(r) -> str:
    """The target the bridge answered with: a building, project, zone, site ...
    or a tile (x/y/z, `at`, `pos`, or "x, y, z" in its words). "" if none."""
    r = _d(r)
    if isinstance(r.get("_target"), str) and r["_target"]:
        return r["_target"][:32]
    for k in TARGET_KEYS:
        v = r.get(k)
        if isinstance(v, (int, str)) and not isinstance(v, bool) and str(v) != "":
            return f"{k.replace('_id', '')} {v}"[:32]
    for src in (r, _d(r.get("at")), _d(r.get("pos")), _d(r.get("site"))):
        if all(isinstance(src.get(c), (int, float)) for c in ("x", "y", "z")):
            return f"({src['x']},{src['y']},{src['z']})"
    for k in ("at", "pos"):
        v = r.get(k)
        if isinstance(v, (list, tuple)) and 2 <= len(v) <= 3 and all(isinstance(c, (int, float)) for c in v):
            return "(" + ",".join(str(c) for c in v) + ")"
    m = _COORD.search(str(r.get("error") or ""))
    return f"({m.group(1)},{m.group(2)},{m.group(3)})" if m else ""


def refusal_target(reply) -> dict:
    """(F2b) {"_target": ...} from a refusal the bridge raised (BridgeError.reply),
    to go in the answer the planner records (its other fields are left out:
    they were never read for a refusal raised so); {} when it named none.
    (0.118h) Nor may `searching` be lost: a search that goes on from call to
    call (the gallery to the cavern water) was booked as the well's failure,
    asked again 28 days on, and the bridge drops a search after 14: Monastery
    and Hermit hold, 27 Dec, 16 asks, each begun afresh, never an answer."""
    if not isinstance(reply, dict):
        return {}
    t = reply_target(reply)
    return {**({"_target": t} if t else {}), **({"searching": True} if reply.get("searching") is True else {})}


_BRACKETS_RE = re.compile(r"\s*\([^()]*\)")


def norm_reason(text) -> str:
    """A reason without its counts: numbers and what is in brackets aside (the
    bridge's counts and lists), spaces folded."""
    t = str(text or "").strip()
    for _ in range(4):
        u = _BRACKETS_RE.sub("", t)
        if u == t:
            break
        t = u
    t = re.sub(r"\d+", "#", t)
    return re.sub(r"\s+", " ", t).strip()[:LEDGER_WHY_MAX]


def other_fault(old, new) -> bool:
    """(0.111) Two refusals that speak of different things."""
    a, b = norm_reason(old), norm_reason(new)
    return bool(a and b) and a[:40] != b[:40]


def fingerprint(p, state, why: str = "") -> dict:
    """What a held attempt depends on: when it changes, the hold ends. Never
    the bridge's version."""
    s = _d(state)
    if not s:
        return {}
    fp = {}
    try:
        import planner_refusal_streak as _rs      # (local: it imports this module)
        from planner_core_fort import levels_done
        why = str(why or "")
        # (fix148 B2) not for a step tied to one entrance, zone or spot: a level finished
        # elsewhere gives no room just inside that gate (C's traps)
        if (_rs.SPACE_WORDS.search(why) or _rs._water(p) or _rs._farm(p)) and not _rs.placed(p):
            fp["levels"] = levels_done(s)
        if _rs._water(p):
            fp["wells"] = _d(_d(s.get("buildings")).get("other")).get("Well", 0)
        if _rs._farm(p):
            f = _d(s.get("farms"))
            fp["plots"] = f.get("plots") if isinstance(f.get("plots"), int) else len(f.get("plot_list") or [])
        what = SQUAD_STEPS.get(_d(getattr(p, "action", None)).get("type"))
        if what is not None and why.startswith(NO_CHANGE):
            mil = _d(s.get("military"))
            fp["squads"] = sum(1 for q in _l(mil.get("squads")) if _d(q).get("members"))
            if what == "rooms":
                fp["rooms"] = len(_l(mil.get("barracks")))
            elif what:
                fp[what] = _d(_d(s.get("settings")).get("traits")).get(what)
        adults = _d(s.get("dwarves")).get("adults")
        if _PEOPLE.search(why) and isinstance(adults, int):
            fp["dwarves"] = adults
    except Exception:  # noqa: BLE001  (unknown: no fingerprint, the time backstop only)
        return {}
    return fp


def ledger_book(memory) -> dict:
    """Memory.repeat_book["attempts"]: {attempt_key: record}."""
    from planner_backoff import repeat_book
    return repeat_book(memory, LEDGER_BOOK)


def outcome_of(r) -> str | None:
    """"ok", "refused", "error", or None (not counted: the in-game halt, an
    answer to wait, a search cut short: their own back-offs)."""
    r = _d(r)
    ok = r.get("ok")
    if ok is True:
        return "ok"
    if r.get("halted") or r.get("waiting") or r.get("timed_out") or r.get("searching"):   # (B6) a search going on
        return None
    if ok is None:
        return "error"            # no answer: may have gone through (held only from the streak on)
    if ok is False:
        return "error" if _LUA_ERROR.search(str(r.get("error") or "")) else "refused"
    return None


def _skip(p) -> bool:
    a = _d(getattr(p, "action", None))
    return (not a or bool(a.get("dry_run")) or getattr(p, "rule", None) in EMERGENCY
            or a.get("type") in OWN_PACE or is_release(a))


def record_attempt(memory, p, r, now: int, state=None, cfg=None) -> dict | None:
    """(F2b) One attempt answered: the ledger's record for its key updated.
    Returns the record (None when not counted).
    (0.106) An ok answer that says it changed nothing is booked in planner_upkeep's
    own memory (real time, keyed without amounts), read by select()."""
    if memory is None or not isinstance(now, int):
        return None
    try:
        from planner_upkeep import note_answer
        note_answer(memory, p, r, now, state, cfg)
    except Exception:  # noqa: BLE001  (never stops the ledger)
        pass
    if _skip(p):
        return None
    out = outcome_of(r)
    if out is None:
        return None
    r = _d(r)
    why = "" if out == "ok" else norm_reason(r.get("error") or r.get("note") or out)
    from planner_ready_bolts import is_readiness_wait
    if is_readiness_wait(p.action, why):
        return None
    return _book_outcome(memory, p, out, reply_target(r), why, now, state, cfg)


def record_no_effect(memory, key, now: int, state=None, cfg=None, why: str = NO_EFFECT_WORDS,
                     p=None) -> dict | None:
    """(F2b) The hook for "done, nothing changed": an attempt answered ok whose
    effect the caller could not see. key: attempt_key(p) (or the proposal). Its
    target is the one its last ok carried. Held from LEDGER_STREAK in a row."""
    if memory is None or not isinstance(now, int):
        return None
    if not isinstance(key, str):
        p, key = key, attempt_key(key)
    book = ledger_book(memory)
    old = _d(book.get(key))
    if p is None:
        p = _Bare(old.get("type"))
    return _book_outcome(memory, p, "none", str(old.get("t") or ""), norm_reason(why), now, state, cfg, key=key)


def record_effect(memory, key: str) -> None:
    """(0.109.1) An attempt answered ok did change something: its streak of "done, nothing changed" is over. (The streak
    was carried through every ok, so three such ever, with good ones between, held it.)"""
    if memory is None:
        return
    rec = _d(ledger_book(memory).get(key))
    if rec.get("o") == "none":
        ledger_book(memory).pop(key, None)
    elif rec.get("o") == "ok":
        rec.pop("ns", None)
        rec.pop("nw", None)
        rec.pop("nf", None)


class _Bare:
    """A proposal-like stand-in for record_no_effect called with a key only."""
    rule = ""

    def __init__(self, t):
        self.action = {"type": t} if t else {}


def _book_outcome(memory, p, out: str, target: str, why: str, now: int, state, cfg, key=None) -> dict:
    book = ledger_book(memory)
    from planner_upkeep import switched_on
    if not switched_on(memory, cfg):               # (0.106) upkeep_on off: the ledger's old size
        cfg = dict({"ledger_keep": LEDGER_KEEP_OLD}, **_d(cfg))
    key = key or attempt_key(p)
    a = _d(getattr(p, "action", None))
    old = _d(book.get(key))
    if isinstance(old.get("at"), int) and old["at"] > now:
        old = {}                               # the game's time went back (an older save)
    if out == "none" and old.get("o") == "ok" and old.get("ns"):
        old = dict(old, o="none", s=old["ns"], n=old["ns"], w=old.get("nw"), f=_d(old.get("nf")))
    fp = fingerprint(p, state, why)
    rule = str(getattr(p, "rule", "") or old.get("r") or "")[:LEDGER_RULE_MAX]
    rec = {"type": _cut(a.get("type") or old.get("type"), LEDGER_TYPE_MAX),
           "l": _cut(_label(a) if a else old.get("l", ""), LEDGER_LABEL_MAX),
           "o": out, "t": _cut(target, LEDGER_TARGET_MAX), "at": now}
    if rule:
        rec["r"] = rule
    if out == "ok" and old.get("o") == "none" and old["at"] == now and _holding(old, now):
        return old                             # (0.110 r3) this very answer, just booked as "nothing changed": its hold stands
    if out == "ok":
        rec.update(n=0, s=0)
        if old.get("o") == "none" or (old.get("o") == "ok" and old.get("ns")):
            # a "none" streak goes on through the ok its caller books first (record_no_effect)
            rec.update(ns=old.get("s") if old.get("o") == "none" else old.get("ns"),
                       nw=old.get("w") if old.get("o") == "none" else old.get("nw"))
            facts = old.get("f") if old.get("o") == "none" else old.get("nf")
            if facts:
                rec["nf"] = facts          # (r3) without them no streak that hangs on facts ever reached three
        book[key] = rec
        _ledger_prune(book, now, cfg)
        return rec
    alike = old.get("w") == why or {old.get("w"), why} == {NO_EFFECT_WORDS, NOT_SEEN_WORDS}      # (one streak, whoever saw it)
    same = (old.get("o") == out and old.get("t") == target and alike
            and old.get("f", {}) == fp)
    s = int(old.get("s") or 0) + 1 if same else 1
    n = int(old.get("n") or 0) + 1 if old.get("o") not in (None, "ok") else 1
    rec.update(w=_cut(why, LEDGER_WHY_MAX), n=n, s=s)
    if fp:
        rec["f"] = fp
    sure = out in ("refused", "error") and not (out == "error" and why.startswith("no reply"))
    streak = int(_lc(cfg, "LEDGER_STREAK"))
    ticks = 0
    if s >= streak:
        b = min(s - streak, 20)
        days = min(_lc(cfg, "LEDGER_BACKSTOP_MAX_DAYS"), _lc(cfg, "LEDGER_BACKSTOP_DAYS") * 2 ** b)
        mins = min(_lc(cfg, "LEDGER_BACKSTOP_MAX_MINUTES"), _lc(cfg, "LEDGER_BACKSTOP_MINUTES") * 2 ** b)
        ticks = max(int(days * TICKS_PER_DAY), _real(state, mins))
        rec["x"] = s
        if s == streak:
            rec["say"] = True                  # said once: "held: ... x3"
    elif sure:
        b = min(n - 1, 20)
        days = min(_lc(cfg, "LEDGER_MAX_DAYS"), _lc(cfg, "LEDGER_FIRST_DAYS") * 2 ** b)
        mins = min(_lc(cfg, "LEDGER_MAX_MINUTES"), _lc(cfg, "LEDGER_FIRST_MINUTES") * 2 ** b)
        ticks = max(int(days * TICKS_PER_DAY), _real(state, mins))
    if ticks > 0:
        rec["u"] = now + ticks
    book[key] = rec
    _ledger_prune(book, now, cfg)
    return rec


def _real(state, minutes) -> int:
    from planner_backoff import real_ticks
    return real_ticks(state, minutes)


def _cut(v, most: int):
    """A record's string capped (None stays None; other values as text)."""
    if v is None:
        return None
    return v[:most] if isinstance(v, str) else str(v)[:most]


def _holding(v: dict, now: int) -> bool:
    return isinstance(v.get("u"), int) and now < v["u"]


def ledger_open(v, now: int) -> bool:
    """(item7) An open attempt: a hold still running, or a failure streak still
    counting (a "none" streak carried through an ok too). The rest is settled:
    done, or a hold that is over."""
    v = _d(v)
    if _holding(v, now):
        return True
    if v.get("o") == "ok":
        return bool(v.get("ns"))
    # an unsure failure counting its streak (no hold yet): open while it was tried lately
    return (v.get("o") in ("refused", "error", "none") and int(v.get("s") or 0) > 0
            and not isinstance(v.get("u"), int) and isinstance(v.get("at"), int)
            and now - v["at"] <= LEDGER_MAX_DAYS * TICKS_PER_DAY)


def ledger_bytes(book) -> int:
    """The ledger's size as the save writes it (memstore.encode: sorted, compact, ASCII)."""
    return len(json.dumps(book, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str))


def _ledger_prune(book: dict, now: int, cfg) -> None:
    """(item7) The ledger kept within its caps by design: records past
    LEDGER_FORGET_DAYS (or from a later time: an older save) forgotten; each
    rule's settled records at most LEDGER_RULE_SETTLED (its oldest go); then,
    while over LEDGER_KEEP records or LEDGER_BYTES of text, the settled ones
    first (done before a hold that is over, oldest first), and only then the
    open ones, the one ending first first (a streak's backstop is kept longest)."""
    forget = int(_lc(cfg, "LEDGER_FORGET_DAYS")) * TICKS_PER_DAY
    for k in [k for k, v in book.items()
              if not isinstance(v, dict) or not isinstance(v.get("at"), int) or not 0 <= now - v["at"] <= forget]:
        book.pop(k, None)

    def rank(k):
        v = book[k]
        if ledger_open(v, now):
            return (2, v["u"] if _holding(v, now) else v["at"], k)
        return (0 if v.get("o") == "ok" else 1, v["at"], k)

    per_rule = int(_lc(cfg, "LEDGER_RULE_SETTLED"))
    settled: dict = {}
    for k in sorted(book, key=lambda k: (-book[k]["at"], k)):        # newest first
        v = book[k]
        if not ledger_open(v, now):
            settled.setdefault(str(v.get("r") or v.get("type") or ""), []).append(k)
    for keys in settled.values():
        for k in keys[per_rule:]:
            book.pop(k, None)
    most = int(_lc(cfg, "LEDGER_KEEP"))
    cap = int(_lc(cfg, "LEDGER_BYTES"))
    order = sorted(book, key=rank)
    while order and len(book) > most:
        book.pop(order.pop(0), None)
    while order and ledger_bytes(book) > cap:      # at most LEDGER_KEEP records: cheap
        book.pop(order.pop(0), None)


def ledger_wait(memory, p, state, now: int, cfg=None):
    """(F2b) (days left, record) while the ledger holds this attempt, else None.
    The hold ends when its time is over or what it depends on changed
    (fingerprint); the bridge's version is not such a change."""
    if memory is None or not isinstance(now, int) or _skip(p):
        return None
    rec = _d(_d(_d(getattr(memory, "repeat_book", None)).get(LEDGER_BOOK)).get(attempt_key(p)))
    from planner_ready_bolts import is_readiness_wait
    if is_readiness_wait(p.action, rec.get("w")):
        return None
    until, at = rec.get("u"), rec.get("at")
    if not isinstance(until, int) or not isinstance(at, int) or at > now or not now < until:
        return None
    if state is not None and rec.get("f", {}) != fingerprint(p, state, str(rec.get("w") or "")):
        return None
    from order_effect import input_grown
    if input_grown(rec, p.action, state, cfg):
        return None                                     # (0.113) more to make it of than when it came to nothing
    return max(1, -(-(until - now) // TICKS_PER_DAY)), rec


def ledger_held_line(p, days: int, rec: dict) -> str:
    rec = _d(rec)
    where = f" at {rec['t']}" if rec.get("t") else ""
    what = {"refused": "refused", "error": "failed", "none": "done and nothing changed"}.get(rec.get("o"), "failed")
    if rec.get("x"):
        return (f"{p.rule}: held: {rec.get('l') or 'its step'}{where}: {rec.get('w') or what} x{rec['x']}; "
                f"asks again in {days} day(s), sooner if the fort changes")
    return (f"{p.rule}: {rec.get('l') or 'its step'}{where} {what} ({str(rec.get('w') or '')[:80]}); "
            f"tries again in {days} day(s), sooner if the fort changes")


def ledger_notes(memory) -> list[str]:
    """The streak holds begun since the last cycle, each said once."""
    out = []
    book = _d(_d(getattr(memory, "repeat_book", None)).get(LEDGER_BOOK))
    for _k, v in sorted(book.items(), key=lambda kv: str(kv[0])):
        if isinstance(v, dict) and v.get("say"):
            where = f" at {v['t']}" if v.get("t") else ""
            out.append(f"held: {v.get('l') or v.get('type') or 'an action'}{where}: {v.get('w') or v.get('o')} "
                       f"x{v.get('x') or LEDGER_STREAK}")
    return out


def ledger_said(memory) -> None:
    book = _d(_d(getattr(memory, "repeat_book", None)).get(LEDGER_BOOK))
    for v in book.values():
        if isinstance(v, dict) and v.get("say"):
            v["say"] = False
