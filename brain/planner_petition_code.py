"""(0.118, 4.4) What DF's own petition orders say: 1 is "ask", not "accept"; the number for "accept" is found out.

DF 53.12 "added standing orders to automatically accept or reject citizen petitions and various residency petitions": with
"ask" three answers, one byte each; DFHack names the bytes, not their values. Read as 1 = accept, 0 = ask since 0.87.
Game 7 (26 Dec 2026), the Monastery, open to all:

  * all six read 1 in every new fort before the AI has touched them: what DF starts with, and it starts by asking;
  * performer stood at 1 from the first days to the last; from Timber on poets and bards asked to stay ten times: seven
    petitions waited their 28 days and were declined by the AI, three waited still at the end, and nobody was a resident;
  * 0 (the closed War-holds, 28 fort years) left no petition waiting and no resident either: "reject" or nobody asked.

So 1 is ask (ASK). "Accept" is 2 or 0: 2 is tried first, and what DF then does is read from its own agreements (section
petitions, `answered`: lua/ai-guests.lua) and from the residents:

  taken      an agreement of that kind asked for since, never seen waiting, with DF's "not approved" flag gone: this is
             it, for good. Only a resident more than when the number was set: it stands, till DF refuses with it;
  refused    the same with the flag still on; or a petition asked for since that waits all the same (two days on): not it,
             the other number next; both: back to ask for a year;
  nothing    taverns_petitions_days of neither: a silent "reject" looks like that, so the other number has its turn.

Which kinds are taken unseen: DF's order takes everyone of a kind, so only in a fort open to visitors, or a welcoming
one (Outsiders from residency_accept_outsiders on), and never with a vampire or a plotter for an artifact known among the guests; the others ask and
are weighed one by one as before. Citizenship is asked by those who live here for years: as petition_orders_wanted says.

State: memory.petition_orders["code"] = {yes, since, proof, bad: {"2": why}, n (residents then), seen: [ids seen waiting]}.
taverns_petitions_on off: 1 accepts and 0 asks, as before."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick
from util import int_or_none as _int

__all__ = ["ASK", "CONFIG", "accepts", "cap_kinds", "note", "on", "raw", "read", "said", "set_by_ai", "taking"]

CONFIG = {
    "taverns_petitions_on": True,         # DF's petition orders: 1 asks, the number that accepts is found out
    "taverns_petitions_days": 112,        # so long with neither a resident nor a refusal: the other number's turn
}
ASK, TRY = 1, (2, 0)
SEEN_KEEP = 80


def on(cfg) -> bool:
    return bool(_d(cfg).get("taverns_petitions_on"))


def _book(memory) -> dict:
    return _d(_d(getattr(memory, "petition_orders", None)).get("code"))


def _yes(memory):
    """The number that accepts, as far as is known; None: neither does."""
    b = _book(memory)
    return b.get("yes") if "yes" in b else TRY[0]


def raw(sem: int, memory, cfg) -> int:
    """The byte for the AI's own word (1 accept, 0 ask)."""
    if not on(cfg):
        return sem
    y = _yes(memory)
    return y if sem == 1 and y is not None else ASK


def accepts(v, memory, cfg) -> bool:
    return v == raw(1, memory, cfg) and (not on(cfg) or v != ASK)


def read(orders, memory, cfg) -> dict:
    """DF's bytes in the AI's words: 1 accept, 0 ask, -1 anything else (never what is wanted, so set anew)."""
    if not on(cfg):
        return _d(orders)
    return {k: 1 if accepts(v, memory, cfg) else 0 if v == ASK else -1 for k, v in _d(orders).items()}


def taking(orders, kinds, cfg) -> bool:
    """Are residents being taken by DF's orders now (planner_guests.full stops and begins at different lines)?"""
    return any(_d(orders).get(k) in ((1,) if not on(cfg) else TRY) for k in kinds)


def said(k: str, v: int, memory, cfg) -> str:
    return f"{'accept' if (accepts(v, memory, cfg) if on(cfg) else v) else 'ask about'} {k.replace('_', ' ')}"


def cap_kinds(want: dict, s: dict, memory, cfg) -> dict:
    """Accepting now really takes them in, all of a kind, unseen: only where strangers are welcome."""
    if not on(cfg) or not any(want.values()):
        return want
    if _yes(memory) is None:                      # (0.118b) no number accepts: asked for each cycle, it changed nothing
        return {k: 0 for k in want}
    from planner_openfort import _marked, _on
    from planner_petitions import open_fort
    o = _int(_d(_d(s.get("settings")).get("traits")).get("outsiders")) or 0
    if _on(cfg, "taverns_marked_on") and any({"vampire", "thief"} & set(_l(r.get("kinds"))) for r in _marked(s)):
        return {k: 0 for k in want}
    if open_fort(s, cfg, memory) or o >= int(cfg["residency_accept_outsiders"]):
        return want
    return {k: v if k == "citizenship" else 0 for k, v in want.items()}


def _kind(e: dict) -> str:
    from planner_visitors import petition_kind
    return petition_kind(e)


def _residents(s: dict):
    return _int(_d(s.get("petitions")).get("residents_n"))


def set_by_ai(s: dict, memory, wanted: dict, now: int, cfg) -> None:
    """An order set to accept: the watch on this number begins (once)."""
    po = getattr(memory, "petition_orders", None)
    if not on(cfg) or not isinstance(po, dict) or not any(accepts(v, memory, cfg) for v in wanted.values()):
        return
    b = po["code"] = _book(memory)
    b.setdefault("yes", TRY[0])
    if b.get("since") is None:
        b["since"], b["n"] = now, _residents(s)


def _turn(b: dict, now: int, why: str, bad: bool) -> None:
    """The other number's turn; a number DF was seen to refuse with is not tried again."""
    old = b["yes"]
    if bad:
        b["bad"] = dict(_d(b.get("bad")), **{str(old): why})
    left = [v for v in TRY if v != old and str(v) not in _d(b.get("bad"))]
    # (since: from the day the new number is set; with none left to try, from now)
    b.update(yes=left[0] if left else None if bad else old, since=None if left else now, proof=None)


def note(s: dict, memory, cfg) -> str | None:
    """Each cycle before planning: what DF did with the petitions of a kind it was told to accept. A line, when it is learnt."""
    po = getattr(memory, "petition_orders", None)
    pt, now = _d(s.get("petitions")), _int(abs_tick(s))
    if not on(cfg) or not isinstance(po, dict) or now is None or "error" in pt or "petitions" in _d(s.get("_errors")):
        return None
    pending = [e for e in _l(pt.get("pending")) if isinstance(e, dict) and _int(e.get("id")) is not None]
    b = _book(memory)
    if not b and not pending:
        return None
    po["code"] = b
    seen = _l(b.get("seen"))
    seen += [e["id"] for e in pending if e["id"] not in seen]
    b["seen"] = seen[-SEEN_KEEP:]
    if b.get("proof") == "taken":
        return None
    if _int(b.get("since")) is None:
        if any(accepts(v, memory, cfg) for v in _d(pt.get("orders")).values()):      # it stands so already
            b.update(yes=_yes(memory), since=now, n=_residents(s))
        return None
    since = b["since"]
    if b.get("yes") is None:
        if now - since >= TICKS_PER_YEAR:
            po["code"] = {"seen": b["seen"]}            # a year on: both once more (a new DF may differ)
        return None
    at, orders, yes = _d(po.get("at")), _d(pt.get("orders")), b["yes"]

    def told(kind):
        """Since when the order of this kind has stood at the number watched."""
        return max(_int(at.get(kind)) or 0, since) if accepts(orders.get(kind), memory, cfg) else None

    took = refused = False
    for e in _l(pt.get("answered")):
        e = _d(e)
        t, asked = told(_kind(e)), _int(e.get("tick"))
        if t is None or asked is None or asked <= t or e.get("id") in seen:
            continue
        took, refused = took or e.get("ok") is True, refused or e.get("ok") is False
    n, was = _residents(s), _int(b.get("n"))
    if took:
        b["proof"] = "taken"
        return f"DF's petition orders: {yes} accepts (a guest was made a resident by it)"
    # (its age is in whole days, rounded down; two days' grace for DF and for an old report)
    waits = [e for e in pending if told(_kind(e)) is not None and _int(e.get("days")) is not None and e["days"] >= 2
             and now - (e["days"] + 1) * TICKS_PER_DAY >= told(_kind(e))]
    if refused or waits:
        why = "refuses" if refused else "leaves them waiting"
        _turn(b, now, why, True)
        nxt = f"{b['yes']} is tried next" if b.get("yes") is not None else "every kind is asked about for a year"
        return f"DF's petition orders: {yes} {why}; {nxt}"
    if b.get("proof") == "more residents":
        return None
    if n is not None and was is not None and n > was and any(told(k) is not None for k in set(orders) - {"citizenship"}):
        # (0.118b) you may have let one in on DF's screen: it stands till DF is seen to refuse with this number
        b["proof"] = "more residents"
        return f"DF's petition orders: {yes} seems to accept (there is a resident more)"
    if now - since >= int(cfg["taverns_petitions_days"]) * TICKS_PER_DAY:
        _turn(b, now, "", False)
        if b["yes"] != yes:
            return f"DF's petition orders: {yes} brought nobody in {int(cfg['taverns_petitions_days'])} days; {b['yes']} is tried next"
    return None
