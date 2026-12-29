"""(0.109 v3-sixforts) The number a fort's own taste is drawn from.

Six forts from one save had one world and one site, so one seed ("Usnuspbuzong#1430"): the same leanings,
the same design language, the same names of districts, the same turn of every level. Now:

    <world>~<folder>.<port>~<run>#<site>        Usnuspbuzong~DF-AI-C.5002~202612231900-44ae#1430

folder and port part six forts begun in one minute, the run parts two forts begun in one folder. The site
stays last (brain/defence.py knows sister forts of one site by it). Drawn once, kept in the fort's culture
(saved with the fort), so a reload, a revive or another version changes nothing; a fort begun before this
keeps the seed it has.

config.json "fort_seed":  absent       its own, as above
                          0            the old one, by world and site: twins, for an A/A or an A/B run
                          another number or a word   forts with the same one are alike (<world>~<it>#<site>)
"""

from __future__ import annotations

import re

KEY = "fort_seed"


def _word(v) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(v)).strip("_")[:40]


def make(key: str, run, cfg: dict | None = None, folder: str | None = None, port: int | None = None) -> str:
    """The seed of fort `key` ("<world>#<site>")."""
    if cfg is None:
        from dfhack import read_config
        cfg = read_config()
    head, sep, site = str(key).rpartition("#")
    if not sep:
        head, site = str(key), ""
    want = cfg.get(KEY) if isinstance(cfg, dict) else None
    if sep and want is not None:
        # (0.119) a bench copy's key has its run in it ("<world>@<run>#<site>", overseer.fort_key): twins were none there
        head = head.partition("@")[0] or head
    if type(want) in (int, float) and want == 0:
        return f"{head}{sep}{site}" if sep else key
    if type(want) in (int, float, str) and _word(want):
        return f"{head}~{_word(want)}{sep}{site}"
    if folder is None:
        from ruler_ask import label
        folder = label()
    if port is None:
        from dfhack import configured_port
        port = configured_port()
    return f"{head}~{_word(folder) or 'DF-AI'}.{port or 5000}~{_word(run or '') or 'run'}{sep}{site}"


def share(seed) -> list[int] | None:
    """[i, 6]: which of the six forts of this PC a seed of make() is, by its port (5000-5005, as
    fresh_start.stagger_s); None for a twin's or an older seed."""
    m = re.search(r"\.(\d+)~[^~#]*(?:#[^#]*)?$", str(seed))
    return [(int(m.group(1)) - 5000) % 6, 6] if m else None


def settle(culture: dict, key: str, run) -> str:
    """The fort's seed: the one it has, else its own from now on."""
    from lots import configure
    from util import as_dict
    try:
        from dfhack import read_config
        cfg = as_dict(read_config())
        if not culture.get("seed"):
            culture["seed"] = make(key, run, cfg)
    except Exception:  # noqa: BLE001  (a config that can't be read never stops the fort)
        if not culture.get("seed"):
            culture["seed"] = key
        return culture["seed"]
    want = cfg.get(KEY)
    twin = type(want) in (int, float) and want == 0
    configure(culture, cfg.get("culture_lots_on", True) is True and not twin)
    return culture["seed"]
