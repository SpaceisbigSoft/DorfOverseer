"""Words the in-game window can show whole (0.112, 7.5).

The bridge keeps the Culture tab's texts by its own rules (ai-bridge-actions act_set_culture, act_set_learned):
plain letters and a few marks, and so many letters a line. What it leaves out it leaves out without a word:
"east/south/west/north" stood as "eastsouthwestnorth", "bars < 65" as "bars  65", an accented letter of a name was
gone, and a long line ended in the middle of a word. Here the same texts are put in letters it keeps, and a line too
long ends after a whole word with "...". Pure; nothing but words is touched."""

from __future__ import annotations

import re
import unicodedata

_SAY = ((re.compile(r"\s*<=\s*"), " at most "), (re.compile(r"\s*>=\s*"), " at least "), (re.compile(r"\s*<\s*"), " under "),
        (re.compile(r"\s*->\s*"), " to "), (re.compile(r"\s*[—–]\s*"), " - "), (re.compile("[‘’`]"), "'"), (re.compile("[“”]"), '"'))
_PLAIN = str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "Ae", "đ": "d", "ł": "l", "ß": "ss", "×": "x", "…": "..."})
# (field, letters a line, are % / > " kept too): as the bridge has them; the sliders' two lines as wide as the window
CULTURE = {"phase": (120, False), "guide": (400, False), "plan": (160, False), "design": (160, False), "effects": (112, True),
           "leanings": (95, True)}
CHOICE = {"name": 30, "choice": 50, "why": 160, "later": 100}
QUIRK = {"name": 30, "why": 160, "does": 200, "fade": 160}
LEARNED = {"verdicts": 200, "waiting": 200, "lessons": 120, "log": 200, "trends": 160, "places": 160, "story": 160}
PREF = {"text": 60, "how": 240, "effect": 60}
TUNED = {"name": 50, "why": 160, "date": 30}


def plain(text, most: int, marks: bool = False):
    """`text` in letters the bridge keeps, at most `most` of them. marks: it keeps % and / there."""
    if not isinstance(text, str):
        return text
    from thinking import several
    text = several(text)
    for rx, word in _SAY:
        text = rx.sub(word, text)
    if not marks:
        text = re.sub(r"(?<=\d)%", " percent", text).replace("%", "percent").replace("/", "-").replace('"', "'")
        text = re.sub(r"\s*>\s*", " over ", text)
    text = "".join(c for c in unicodedata.normalize("NFKD", text.translate(_PLAIN)) if not unicodedata.combining(c)).strip()
    if len(text) <= most:
        return text
    cut = text[:most - 3]
    if text[len(cut)] != " " and " " in cut[most // 2:]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:") + "..."


def _rows(rows, limits: dict, marks: bool) -> list:
    return [{k: plain(v, limits[k], marks) if k in limits else v for k, v in r.items()} for r in rows or [] if isinstance(r, dict)]


def built(choices: list, profile: dict) -> list:
    """The choices as the levels are really built. The design language (Guided, Architect) has the last word on the
    halls, the finish, the statues and the stone: the page said "Square, practical halls, no statues" beside a style
    guide of cross-shaped halls with a statue in each. (`later` is left out: every choice is built by now.)"""
    from culture import HALL_GUIDE
    from weights import areas
    out = []
    for c in choices or []:
        a = areas().get(c.get("area")) or {}
        c = {**c, "later": None}
        value = (profile or {}).get(a.get("key"))
        if value is not None and a and not c.get("by_ai"):
            label = next((o["label"] for o in a["options"].values() if o["value"] == value), None) or HALL_GUIDE.get(value)
            if label and label != c.get("choice"):
                c.update(choice=label, why="the fort's design language")
        out.append(c)
    return out


def _parts(line, most: int) -> list:
    """A line of parts ("a; b; c") too long for one, over as many as it needs."""
    out = [""]
    for part in str(line).split("; "):
        if out[-1] and len(out[-1]) + len(part) + 3 > most:
            out[-1] += ";"
            out.append(part)
        else:
            out[-1] = f"{out[-1]}; {part}" if out[-1] else part
    return out


def culture(payload: dict) -> dict:
    out = dict(payload)
    for k, (most, marks) in CULTURE.items():
        v = out.get(k)
        if isinstance(v, str):
            out[k] = plain(v, most, marks)
        elif isinstance(v, dict):
            out[k] = {i: plain(x, most, marks) for i, x in v.items()}
        elif isinstance(v, list):
            lines = [x for row in v for x in (_parts(row, most) if k == "plan" else [row])]
            out[k] = [plain(x, most, marks) for x in lines]
    out["choices"] = _rows(out.get("choices"), CHOICE, False)
    out["quirks"] = _rows(out.get("quirks"), QUIRK, False)
    out["eras"] = [{**e, "title": plain(e.get("title"), 60)} for e in out.get("eras") or [] if isinstance(e, dict)]
    return out


def learned(payload: dict) -> dict:
    out = dict(payload)
    for k, most in LEARNED.items():
        out[k] = [plain(x, most, True) for x in out.get(k) or []]
    out["prefs"] = _rows(out.get("prefs"), PREF, True)
    out["tuned"] = _rows(out.get("tuned"), TUNED, True)
    return out
