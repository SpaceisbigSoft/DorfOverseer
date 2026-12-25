"""Three parts of the ruler's morning page (0.112, package 4.6; the page itself is ruler_night.after). Reads the ruler's log only.

    works(ended)      the works that ended, a line
    refused(log)      what of the AI's answers was not taken, in plain words, each with what it had asked for
    silence(log)      since when the AI has given no answer, and why; "" while the last call was answered
    councils(log)     each council in a line: when, what it chose, what came of the answer
"""

from __future__ import annotations

import json
import re
from collections import Counter

WHAT = {"agenda": "a work", "decrees": "a decree", "close": "closing a work", "stance": "a season's emphasis", "line": "its line", "wish": "its wish",
        "plan": "a step of its plan", "grammar": "the look of the halls", "taboo": "its taboo", "ambition": "an ambition", "danger": "its way with danger",
        "voice": "its voice", "obsession": "its obsession"}
STEP = re.compile(r"\.([A-Za-z_]+)|\[(\d+)\]")


def _short(v, size=48) -> str:
    text = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)
    text = "".join(c if c.isprintable() else " " for c in text).strip()
    return text if len(text) <= size else text[:size - 3].rstrip() + "..."


def _asked(problem: str, answer):
    """What the answer held at the place a problem names ("agenda[0].row requires ..."); None when it can't be found."""
    path = "." + problem.split(" ", 1)[0]
    at, end = answer, 0
    for m in STEP.finditer(path):
        if m.start() != end:
            return None
        end = m.end()
        try:
            at = at[m.group(1)] if m.group(1) else at[int(m.group(2))]
        except (KeyError, IndexError, TypeError):
            return None
    return at if end else None


def _why(problem: str) -> str:
    p = problem.partition(" ")[2] or problem
    for known, said in (("an offered parameter", "was not one of the choices of that work"), ("an offered value", "was not on offer"),
                        ("extra key", "is nothing it may set"), ("active days", "is too young to be closed"),
                        ("current integer lease", "is no work under way"), ("was shortened", "was too long: cut"),
                        ("exceeds the limit", "was one too many"), ("name of up to", "was no name the game takes"), ("game can't show", "has letters the game can't show"),
                        ("repeats a lease", "was said twice"), ("requires", "had the wrong form"), ("control or nonprinting", "held odd signs")):
        if known in p:
            return said
    return "could not be taken"


def refused(log: list[dict]) -> list[str]:
    from ruler_turn import _reply
    n, examples = Counter(), {}
    for r in log:
        if r.get("event") != "answer":
            continue
        words = str(r.get("words") or "")
        if r.get("used") is False:
            n["whole"] += 1                      # (an empty one too, or one whose words are not kept)
            if words.strip():
                examples.setdefault("whole", _short(words, 90))
            continue
        answer = _reply(words, "agenda" if r.get("of") == "council" else "ambition")[0] if words else None
        for p in r.get("problems") or []:
            p = str(p)
            head = re.split(r"[.\[ ]", p, maxsplit=1)[0]
            key = (WHAT.get(head, "a word it added" if "extra key" in p else "a part of it"), _why(p))
            n[key] += 1
            got = _asked(p, answer) if answer is not None and "extra key" not in p else None
            if "extra key" in p:
                got = p.split(" ", 1)[0].rpartition(".")[2].strip("'")
            if got is not None:
                examples.setdefault(key, _short(got))
    out = []
    for key, k in n.most_common(8):
        said = f' (it wrote: "{examples[key]}")' if key in examples else ""
        out.append(f"- {k} whole answer(s){said}" if key == "whole" else f"- {key[0]} {key[1]}: {k} time(s){said}")
    return out or ["Nothing: every word of its answers could be taken."]


def silence(log: list[dict]) -> str:
    import ruler_card
    from ruler_night import _sent
    calls = [r for r in log if r.get("event") in ("answer", "no_answer")]
    if not calls or calls[-1]["event"] == "answer":
        return ""
    last = next((i for i in range(len(calls) - 1, -1, -1) if calls[i]["event"] == "answer"), -1)
    since, quiet = calls[last] if last >= 0 else None, calls[last + 1:]
    whys = Counter(ruler_card.trouble_words(str(r.get("why"))) for r in quiet)
    whys.pop("", None)
    if not whys:
        return ""
    sent = sum(map(_sent, quiet))
    # (what stands behind the silence is the last word, not the commonest)
    final = next(w for w in (ruler_card.trouble_words(str(r.get("why"))) for r in reversed(quiet)) if w)
    return ((f"SILENT SINCE {str(since.get('time'))[11:16]}" if since else "NEVER HEARD") + f": {len(quiet)} tries after that, {sent} of them sent. "
            f"The last: {final}. The fort played on by its own rules.")


def councils(log: list[dict]) -> list[str]:
    out, close = [], {}
    for r in log:
        if r.get("event") == "answer":
            close = r
        elif r.get("event") == "council" and r.get("by") == "live":
            d = r.get("date") or {}
            picks = ", ".join(str(x) for x in r.get("next") or []) or "keeps its course"
            more = [f"{len(r['closed'])} work(s) let go"] if r.get("closed") else []
            more += [f"favours {r['stance']}"] if r.get("stance") else []
            more += [f"{close['tokens']:,} tokens"] if type(close.get("tokens")) is int else []
            out.append(f"- {d.get('day')} {d.get('month')} {d.get('year')}: {picks}" + (f" ({'; '.join(more)})" if more else "")
                       + (f' "{_short(r["line"], 100)}"' if r.get("line") else ""))
    return out if len(out) <= 12 else [*out[:3], f"- ... {len(out) - 11} more ...", *out[-8:]]


def works(ended) -> list[str]:
    """The works finished whole by his own steps, by name: what one can go and look at."""
    import ruler_card
    got = [ruler_card.full_name(r) for r in ended if r.get("result") == "met" and r.get("did")]
    return [f"Built or done by its own steps: {', '.join(got)}."] if got else []
