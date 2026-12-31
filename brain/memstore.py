"""Where the overseer's memory is kept: five kinds, each stored its own way.

    memory, bank = memstore.load(key, bridge)      # the save first, then logs/
    memstore.save(key, memory, bank, bridge)       # only the kinds that changed

The kinds (the sixth, raw observations, is the snapshots and bridge.log in
logs/, kept for debugging only and never read back as memory):

  working    cooldowns, counters, pending questions and events, the token bank
  timeline   one row of numbers a day, rolled up into seasons and years (timeline.py)
  atlas      the site survey, the master plan's home, the registry of what the AI
             built, entrances and their gate history, located events (atlas.py)
  chronicle  the fort's story, and the culture history beside it (chronicle.py)
  knowledge  what the AI learned: your preferences and lessons, the self-tuned
             targets, the outcome log (learning.py, calibrate.py, outcomes.py)

Storage rules:
  - In the save, one key per kind (ai-overseer/mem/<kind>), each holding the
    kind as JSON text with a schema version. Text passes through Lua untouched,
    so an empty {} no longer comes back as [] (the old repairs are still there,
    for old saves).
  - Each kind is written only when its text changed since it was read.
  - Old saves and the old logs/overseer-memory.json are read once and migrated.
  - In logs/, one folder per fort (logs/forts/<fort>/): memory.json (every kind),
    timeline.csv (two years of days), seasons.csv (every season), and the
    journal of decisions, rotated by size.
  - Each kind has a size budget (BUDGETS), checked by tests/test_memory.py.
  - The save stays the source of truth for the fort that's loaded: reloading
    an older save brings back what the AI knew then.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import fields
from datetime import datetime
from pathlib import Path

from bridge import LOG_DIR, BridgeError
from dfhack import DFHackError
from planner import Memory
from tokens import TokenBank
from util import load_json

KINDS = ("working", "timeline", "atlas", "chronicle", "knowledge")
SCHEMA = {"working": 1, "timeline": 1, "atlas": 1, "chronicle": 1, "knowledge": 1}
# which of the Memory's fields live in which kind (everything else is working state)
KIND_FIELDS = {
    "timeline": ("timeline",),
    "atlas": ("atlas",),
    "chronicle": ("culture", "chronicle"),
    "knowledge": ("learning", "calibration", "outcomes"),
}
# bytes of text per kind, at most (a test plays a long fort against these)
# (the atlas is the biggest: up to 400 things the AI built, a year of located
# events and 80 clusters come to about 80 KB, small beside the save itself)
# (the chronicle at its cap, 300 entries of up to 140 characters, plus the
# culture history, stays under 64 KB)
BUDGETS = {"working": 32_000, "timeline": 40_000, "atlas": 96_000, "chronicle": 64_000, "knowledge": 40_000}
# Upgrades from one schema version to the next: kind -> {old version: fn(data) -> data}.
# Version 1 is the first; add a step here whenever a kind's shape changes.
MIGRATIONS: dict[str, dict] = {k: {} for k in KINDS}

FORTS_DIR = LOG_DIR / "forts"
LEGACY_FILE = LOG_DIR / "overseer-memory.json"     # all forts in one file, before 0.31
JOURNAL_MAX_BYTES = 2_000_000
JOURNAL_KEEP = 40                # ~82 MB. (0.118: 10 held some 20 h; 24 Dec wrote 1.0-1.7 MB a game year, a year in 1.3-1.9 h, and 72 h must be readable whole)
TIMELINE_LOG_DAYS = 20 * 336       # (0.100.1) twenty years of days (~1 MB)


def _field_kind() -> dict:
    out = {}
    for k, names in KIND_FIELDS.items():
        for n in names:
            out[n] = k
    return out


FIELD_KIND = _field_kind()
MEMORY_FIELDS = [f.name for f in fields(Memory)]
PERF_MEMORY_ENCODE_VIEW = True


# --- encoding -------------------------------------------------------------------

def split(memory: Memory, bank: TokenBank) -> dict:
    """The memory as {kind: data}."""
    return _split_fields(memory.to_dict(), memory, bank)


def _split_fields(d: dict, memory: Memory, bank: TokenBank) -> dict:
    out = {k: {} for k in KINDS}
    for name, value in d.items():
        out[FIELD_KIND.get(name, "working")][name] = value
    out["working"]["bank"] = bank.to_dict()
    # fields a newer version of the brain wrote: kept, not dropped
    for kind, extra in (getattr(memory, "_unknown", None) or {}).items():
        for name, value in extra.items():
            out.setdefault(kind, {}).setdefault(name, value)
    return out


def _builtin_json_tree(value) -> bool:
    kind = type(value)
    if kind is str or kind is int or kind is float or kind is bool or value is None:
        return True
    if kind is dict:
        for key, item in value.items():
            if type(key) is not str or not _builtin_json_tree(item):
                return False
        return True
    if kind is list:
        for item in value:
            if not _builtin_json_tree(item):
                return False
        return True
    return False


def _encoding_view(memory: Memory, bank: TokenBank) -> dict | None:
    if type(memory) is not Memory or type(bank) is not TokenBank:
        return None
    attrs = vars(memory)
    if type(attrs) is not dict or "to_dict" in attrs or "_encoding_fields" in attrs:
        return None
    data = memory._encoding_fields()
    try:
        # These other inputs are read after the old snapshot point. Only use
        # the view when none of them can run custom code during those reads.
        if (type(data["ext"]) is not dict or not _builtin_json_tree(data) or not _builtin_json_tree(vars(bank))
                or not _builtin_json_tree(attrs.get("_ext_good")) or not _builtin_json_tree(attrs.get("_unknown"))):
            return None
    except RecursionError:
        return None
    if data["ext"]:
        data["ext"] = __import__("features").saved_ext(memory)
    return data


def encode(kind: str, data: dict, fort: str) -> str:
    """One kind as text: sorted keys and ASCII, so the same memory always gives
    the same text (that's how 'changed' is decided) and nothing is lost in Lua."""
    return json.dumps({"v": SCHEMA[kind], "kind": kind, "fort": fort, "data": data},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def decode(kind: str, text) -> dict | None:
    """Text back to data, upgraded to the current schema. None if unreadable."""
    data, status = decode_status(kind, text)
    return data if status in ("ok", "newer") else None


def decode_status(kind: str, text) -> tuple[dict | None, str]:
    """(data, status): "ok"; "newer" (written by a newer brain: readable, but
    this brain must not write it back as its own older version); "bad"."""
    try:
        obj = json.loads(text) if isinstance(text, str) else None
    except ValueError:
        return None, "bad"
    if not isinstance(obj, dict) or not isinstance(obj.get("data"), dict):
        return None, "bad"
    v = obj.get("v") if isinstance(obj.get("v"), int) else 1
    data = obj["data"]
    if v > SCHEMA[kind]:
        return data, "newer"
    while v < SCHEMA[kind]:
        step = MIGRATIONS[kind].get(v)
        if step is None:
            return None, "bad"            # no way up from this version: don't guess
        data = step(data)
        v += 1
    return data, "ok"


def join(datas: dict) -> tuple[Memory, TokenBank]:
    """{kind: data} back into a Memory and a TokenBank."""
    flat, unknown = {}, {}
    bank = {}
    for kind, data in datas.items():
        if not isinstance(data, dict):
            continue
        for name, value in data.items():
            if kind == "working" and name == "bank":
                bank = value if isinstance(value, dict) else {}
            elif name in MEMORY_FIELDS:
                flat[name] = value
            else:
                unknown.setdefault(kind, {})[name] = value
    m = Memory.from_dict(flat)
    m._unknown = unknown
    return m, TokenBank.from_dict(bank)


def texts_of(memory: Memory, bank: TokenBank, fort: str) -> dict:
    view = _encoding_view(memory, bank) if PERF_MEMORY_ENCODE_VIEW and type(fort) is str else None
    kinds = split(memory, bank) if view is None else _split_fields(view, memory, bank)
    return {k: encode(k, v, fort) for k, v in kinds.items()}


def sizes(memory: Memory, bank: TokenBank, fort: str = "") -> dict:
    return {k: len(t) for k, t in texts_of(memory, bank, fort).items()}


def over_budget(memory: Memory, bank: TokenBank, fort: str = "") -> dict:
    return {k: n for k, n in sizes(memory, bank, fort).items() if n > BUDGETS[k]}


# --- loading ------------------------------------------------------------------------

ALIASES: dict[str, str] = {}          # fort key -> its logs folder, when the save was copied under a new name


TEST_SAVE_PREFIXES = ("ai run", "ai test")


def _remember_session(path: Path, wk: str, folder: str) -> None:
    """The folder of the named save last loaded for a world and site, for its
    autosaves (logs/forts/session.json). Never raises."""
    try:
        d = _read_json(path)
        if d.get(wk) == folder:
            return
        d[wk] = folder
        FORTS_DIR.mkdir(parents=True, exist_ok=True)
        from dfhack import write_atomic
        write_atomic(path, json.dumps(d, indent=1))
    except OSError:
        pass


def note_world(key: str, world: str | None, save_dir: str | None = None) -> str | None:
    """(r1g9) With `save_dir`: the fort key is the world's and the site's
    ("Usnuspbuzong#1430", overseer.fort_key), and its logs folder is the one
    the save folder's own key ("region4#1430", "autosave 2#1430") always
    had, kept as the key's alias: the folders are chosen exactly as before.
    Without it, the key is the save folder's own (as below)."""
    site = key.rpartition("#")[2]
    if isinstance(save_dir, str) and save_dir and site:
        head = key.rpartition("#")[0]
        run = head.rpartition("@")[2] if "@" in head else ""
        legacy = f"{save_dir}@{run}#{site}" if run else f"{save_dir}#{site}"
        if legacy != key:
            folder = _note_world(legacy, world)
            if folder is None and save_dir.lower().startswith("autosave") and key in ALIASES:
                folder = ALIASES[key]        # this fort's folder this session: its next autosave stays in it
            folder = folder or _site_folder(legacy, key, run)
            ALIASES[key] = folder
            if world:
                WORLD_KEYS.add(key)
            return folder
    return _note_world(key, world)


WORLD_KEYS: set = set()      # (0.118) fort keys whose name is the world's own (note_world), not a save folder's


def _slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")


def other_world(folder: str, key: str, log: dict | None = None) -> bool:
    """(0.118) Is this logs folder known to be ANOTHER world's fort? By the key its memory.json was written with
    (`log`, that file; read when not given), "<world>#<site>" since (r1g9); an older one ("region4#1430", the save
    folder's name) says nothing of the world, then index.json does. What can't be told is no other world's. A file that
    says its key is a world's (`by_world`) is believed, whatever the folder is called."""
    mine = key.rpartition("#")[0].partition("@")[0]
    site = key.rpartition("#")[2]
    own_name, save_name = folder.rpartition("-")[0], re.compile(r"(?i)(region|autosave|ai )")
    if not mine or not site or save_name.match(mine):
        return False                          # (a key of a report that named no world)
    if log is None:
        log = _read_json(FORTS_DIR / folder / "memory.json")
    logged = log.get("fort")
    head = logged.rpartition("#")[0].partition("@")[0] if isinstance(logged, str) else ""
    if head and log.get("by_world") is True:
        return head != mine.strip()             # (fort_key strips the name)
    if head == mine.strip() or _slug(mine) == own_name:
        return False
    if head and _slug(head) != own_name and not save_name.match(head):
        return True
    index = _read_json(FORTS_DIR / "index.json")
    if index.get(f"{mine}#{site}") == folder:
        return False
    return any(f == folder and w.rpartition("#")[2] == site for w, f in index.items() if isinstance(w, str))


def _world_folder(key: str) -> str:
    """(0.118) A folder by the world's own name, when the save folder's name is taken by another world's fort."""
    name, site = _slug(key.rpartition('#')[0]) or 'fort', key.rpartition('#')[2]
    folder, n = f"{name}-{site}", 2
    while other_world(folder, key):           # (two worlds' names may make the same folder name)
        folder, n = f"{name}_{n}-{site}", n + 1
    return folder


def _site_folder(legacy: str, key: str, run: str) -> str:
    """An autosave's folder when neither the index nor the session names one: the newest of its site (fort_dir), but
    (0.118) never one of another world: its memory was taken over, and saved, for this fort."""
    first = fort_dir(legacy).name
    if run or not other_world(first, key):
        return first
    site = key.rpartition("#")[2]
    try:
        own = sorted((d for d in FORTS_DIR.glob(f"*-{site}") if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
    except OSError:
        own = []
    folder = next((d.name for d in own if not d.name.lower().startswith(("autosave", "run-", "ai_run", "ai_test"))
                   and not other_world(d.name, key)), None) or _world_folder(key)
    _index_put(key, folder)
    return folder


def _index_put(wk: str, folder: str) -> None:
    index_path = FORTS_DIR / "index.json"
    index = _read_json(index_path)
    index[wk] = folder
    try:
        FORTS_DIR.mkdir(parents=True, exist_ok=True)
        from dfhack import write_atomic
        write_atomic(index_path, json.dumps(index, indent=1))   # (0.100) whole or not at all
    except OSError:
        pass


def _note_world(key: str, world: str | None) -> str | None:
    """The same fort loaded from a save copied under another folder name
    (region2 for AI Test Run 2) keeps its logs in one folder: the first
    folder used for that world and site is remembered in logs/forts/index.json.
    Returns the folder used, or None."""
    save_dir, _, site = key.rpartition("#")
    if not world or not site:
        return None
    if "@" in save_dir:
        # (0.105.0) a scenario copy marked with a run id: its own folder, always
        # (its autosaves carry the mark too), never the real fort's
        ALIASES.pop(key, None)
        return fort_dir(key).name
    index_path = FORTS_DIR / "index.json"
    index = _read_json(index_path)
    wk = f"{world}#{site}"
    session_path = FORTS_DIR / "session.json"
    if save_dir.lower().startswith(TEST_SAVE_PREFIXES):
        # (0.100.2) a test or scenario copy ("AI Run ...", "AI Test ...") keeps
        # its own folder: the second overnight run's logs went into the first
        # copy's folder, its timeline was cut back as if a save had been
        # reloaded, and its seasonal snapshots were skipped as already there
        ALIASES.pop(key, None)
        _remember_session(session_path, wk, fort_dir(key).name)
        return fort_dir(key).name
    if save_dir.lower().startswith("autosave"):
        # (0.100.2) DF's autosave of the save loaded last for this world and
        # site (a test copy's autosave stays with the test copy)
        sess = _read_json(session_path).get(wk)
        if isinstance(sess, str) and (FORTS_DIR / sess).is_dir() and not other_world(sess, wk):
            ALIASES[key] = sess
            return sess
        # (0.97.1, B5) an autosave goes to its own world's folder for that
        # site, never to whichever folder with that site id was used last
        # (another world's fort could have the same site id)
        folder = index.get(wk)
        if isinstance(folder, str) and (FORTS_DIR / folder).is_dir() and not other_world(folder, wk):
            ALIASES[key] = folder
            return folder
        ALIASES.pop(key, None)                 # (another world's mapping from earlier)
        return None
    default = fort_dir(key).name
    if other_world(default, wk):              # (0.118) the same save folder and site number, another world before
        default = _world_folder(wk)
    folder = index.get(wk)
    if isinstance(folder, str) and folder.lower().replace("_", " ").startswith(TEST_SAVE_PREFIXES):
        folder = None                          # (0.100.2) an old mapping to a test copy's folder: the fort's own instead
    if isinstance(folder, str) and other_world(folder, wk):
        folder = None                          # (0.118) a mapping from before worlds were told apart: load refused that memory, save wrote over it
    _remember_session(session_path, wk, folder if isinstance(folder, str) and (FORTS_DIR / folder).is_dir()
                      else default)
    if not isinstance(folder, str) or not (FORTS_DIR / folder).is_dir():
        _index_put(wk, default)
        if default != fort_dir(key).name:
            ALIASES[key] = default
        return default
    if folder != fort_dir(key).name:           # (0.118: not `default`, which may be the corrected one: no alias at the next start)
        ALIASES[key] = folder
    return folder


def fort_dir(key: str) -> Path:
    """logs/forts/<save folder>-<site id>/. DF's autosaves load as "autosave 1",
    "autosave 2"... in turn: those go to the fort's own folder (the newest
    folder with the same site id that isn't an autosave), so one fort's logs
    stay in one place over a long run."""
    if key in ALIASES:
        return FORTS_DIR / ALIASES[key]
    save_dir, _, site = key.rpartition("#")
    run = ""
    if "@" in save_dir:
        # (0.105.0) a marked scenario copy: "run-<id>-<site>", whatever the save
        # folder (an autosave of it included)
        save_dir, _, run = save_dir.rpartition("@")
        run = re.sub(r"[^A-Za-z0-9_-]+", "_", run).strip("_")
    if run:
        return FORTS_DIR / f"run-{run}-{site}"
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", save_dir or key).strip("_") or "fort"
    if site and slug.lower().startswith("autosave"):
        try:
            own = [d for d in FORTS_DIR.glob(f"*-{site}") if d.is_dir()
                   and not d.name.lower().startswith("autosave")]
            if own:
                return max(own, key=lambda d: d.stat().st_mtime)
        except OSError:
            pass
    return FORTS_DIR / (f"{slug}-{site}" if site else slug)


def _read_json(path: Path) -> dict:
    return load_json(path, {})


def _from_legacy(entry: dict) -> tuple[Memory, TokenBank]:
    """The memory as one blob (before 0.31): {"memory": {...}, "bank": {...}},
    or older still, the memory's fields alone."""
    if "memory" not in entry and "bank" not in entry:
        entry = {"memory": entry}
    mem = entry.get("memory") if isinstance(entry.get("memory"), dict) else {}
    bank = entry.get("bank") if isinstance(entry.get("bank"), dict) else {}
    m = Memory.from_dict(mem)
    m._unknown = {}
    return m, TokenBank.from_dict(bank)


def _from_texts(texts: dict, fallback: dict | None = None) -> tuple[Memory, TokenBank, set]:
    """Join the kinds back up. A kind that can't be read is taken from the
    fallback texts (the copy in logs/) when that one reads; otherwise it starts
    empty and is FROZEN: never written over, so nothing unreadable is lost to
    defaults. A kind from a newer brain is used but frozen too."""
    datas, frozen = {}, set()
    for k in KINDS:
        if k not in texts:
            continue
        d, status = decode_status(k, texts[k])
        if status == "bad" and fallback and k in fallback:
            d2, st2 = decode_status(k, fallback[k])
            if st2 == "ok":
                d, status = d2, "fallback"
        if status == "bad":
            frozen.add(k)
            continue
        if status == "newer":
            frozen.add(k)
        datas[k] = d
    m, bank = join(datas)
    return m, bank, frozen


def same_site(a: str | None, b: str | None) -> bool:
    """Two fort keys ("<save folder>#<site id>") for the same fort: the save's
    own data belongs to whatever folder the save was loaded from (an autosave,
    a copied or renamed folder), so the site id is what counts there."""
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    sa, sb = a.rpartition("#")[2], b.rpartition("#")[2]
    return a == b or (bool(sa) and sa == sb)


def load(key: str, bridge=None, prefer_logs: bool = False) -> tuple[Memory, TokenBank]:
    """The memory stored in the loaded save comes first: it matches the game
    exactly, even after reloading an older save. The copy in logs/ is the
    fallback (first run, a save made before this existed, a kind the save lacks
    or can't be read). prefer_logs: a dry run, which never writes into the
    save, carries on from its own copy in logs/ when there is one.

    If the save couldn't be read at all, nothing is written into it this
    cycle (memory._texts["save_unread"]): an unreadable answer is not an empty save."""
    save_texts, legacy, source, unread = {}, None, "new", False
    lost: set = set()                         # (0.118) kinds the save holds and that did not come across
    why = None
    if bridge is not None and hasattr(bridge, "load_memory"):
        try:
            data = bridge.load_memory()
        except (BridgeError, DFHackError, OSError, ValueError) as e:
            data, unread = None, True
            why = f"{type(e).__name__}: {str(e)[:200]}"   # (0.104.43) said in the log
        if isinstance(data, dict):
            kinds = data.get("kinds")
            if kinds not in (None, []) and not isinstance(kinds, dict):
                unread, why = True, "its parts could not be told apart"      # (0.118) no word of an empty save
            kinds = kinds if isinstance(kinds, dict) else {}
            for k, v in kinds.items():
                if k in KINDS and (not isinstance(v, dict) or v.get("unread")
                                   or same_site(v.get("fort"), key) and not isinstance(v.get("text"), str)):
                    lost.add(k)
                elif k in KINDS and same_site(v.get("fort"), key) \
                        and isinstance(v.get("text"), str):
                    save_texts[k] = v["text"]
            old = data.get("legacy") if isinstance(data.get("legacy"), dict) else None
            if old is None and data.get("fort") and ("memory" in data or "bank" in data):
                old = data                    # a bridge from before 0.31
            if isinstance(old, dict) and same_site(old.get("fort"), key):
                legacy = old
            if lost and not save_texts and legacy is None:
                unread, why = True, "not one of its parts could be read"
        elif data is not None:
            unread = True
            why = f"the answer was a {type(data).__name__}, not a table"
    log_file = _read_json(fort_dir(key) / "memory.json")
    # (0.105.48, K8) the logs copy by its site, as the save's: after a revive or
    # a restore the folder (alias) is the same but the key's save folder isn't
    # ("autosave 2#1430" for "region4#1430"), and one failed read of the save
    # gave a blank memory. Another run's copy is told apart by its run id
    # (brain/fort_run.py settle).
    log_texts = (log_file.get("kinds") if same_site(log_file.get("fort"), key)
                 and isinstance(log_file.get("kinds"), dict) else {})
    log_texts = {k: v for k, v in log_texts.items() if k in KINDS and isinstance(v, str)}
    if log_texts and other_world(fort_dir(key).name, key, log_file):
        log_texts = {}                        # (0.118) another world's fort with the same site number

    frozen: set = set()
    if prefer_logs and log_texts:
        m, bank, frozen = _from_texts(log_texts)
        source = "logs (dry run)"
    elif save_texts:
        texts = dict(save_texts)
        for k in KINDS:                       # a kind the save lacks (a write that failed)
            if k not in texts and k in log_texts:
                texts[k] = log_texts[k]
        m, bank, frozen = _from_texts(texts, log_texts)
        source = "save"
    elif legacy is not None:
        m, bank = _from_legacy(legacy)
        source = "save (migrated)"
    elif log_texts:
        m, bank, frozen = _from_texts(log_texts)
        source = "logs"
    else:
        entry = _read_json(LEGACY_FILE).get(key)
        if isinstance(entry, dict):
            m, bank = _from_legacy(entry)
            source = "logs (migrated)"
        else:
            m, bank = Memory(), TokenBank()
    frozen |= lost                            # (0.118) used from logs/ or begun afresh, never written over the save's
    m._texts = {"save": save_texts, "logs": log_texts, "legacy_in_save": legacy is not None,
                "source": source, "frozen": frozen, "save_unread": unread, "save_unread_why": why,
                # what each frozen kind holds, kept as it is
                "frozen_text": {k: save_texts.get(k, log_texts.get(k)) for k in frozen}}
    return m, bank


def _older_bridge(bridge) -> bool:
    """A bridge from before 0.31 keeps the memory as one piece (it would store
    the per-kind payload whole, where a 0.31 brain can't read it back)."""
    v = getattr(bridge, "version", None)
    bv = v.get("bridge_version") if isinstance(v, dict) else None
    if not isinstance(bv, str):
        return False
    try:
        return tuple(int(x) for x in bv.split(".")[:3]) < (0, 31, 0)
    except ValueError:
        return False


# --- saving ------------------------------------------------------------------------

def save(key: str, memory: Memory, bank: TokenBank, bridge=None, limit: int | None = None) -> dict:
    """Write the kinds that changed: into the save when a bridge is given,
    and always to logs/. Returns {"save": [kinds], "logs": [kinds]}.
    Frozen kinds (unreadable, or from a newer brain) are never written over."""
    texts = texts_of(memory, bank, key)
    known = getattr(memory, "_texts", None) or {}
    frozen = set(known.get("frozen") or ())
    out = {"save": [], "logs": []}
    if bridge is not None and hasattr(bridge, "save_memory") and not known.get("save_unread"):
        if _older_bridge(bridge):
            try:          # the one-piece memory, as that bridge expects
                if bridge.save_memory({"fort": key, "memory": memory.to_dict(), "bank": bank.to_dict()}):
                    out["save"] = ["legacy"]
            except (BridgeError, DFHackError, OSError):
                pass
        else:
            had = known.get("save") or {}
            changed = {k: t for k, t in texts.items() if had.get(k) != t and k not in frozen}
            if limit and len(changed) > limit:
                # a few kinds a call, the smallest first: each write freezes the
                # game while DFHack encodes it (Oct 23: all five took 1-3 s)
                # (0.104.0) the kind written longest ago first, then the smallest: a
                # kind that changes every cycle (working) could otherwise keep the
                # larger ones out of the save for good, and the throttle with them
                order = known.get("save_order") or {}
                keep = sorted(changed, key=lambda k: (order.get(k, -1), len(changed[k])))[:limit]
                out["save_left"] = len(changed) - len(keep)
                changed = {k: changed[k] for k in keep}
            if changed or known.get("legacy_in_save"):
                payload = {"fort": key, "kinds": changed}
                # the old one-piece copy goes once every kind is safely in its own key
                if known.get("legacy_in_save") and set(had) | set(changed) >= set(KINDS):
                    payload["drop_legacy"] = True
                try:
                    if (changed or payload.get("drop_legacy")) and bridge.save_memory(payload):
                        out["save"] = sorted(changed)
                        known.setdefault("save", {}).update(changed)
                        seq = known.setdefault("save_order", {})
                        top = max(seq.values(), default=0)
                        for i, k in enumerate(sorted(changed)):
                            seq[k] = top + 1 + i
                        if payload.get("drop_legacy"):
                            known["legacy_in_save"] = False
                except (BridgeError, DFHackError, OSError):
                    pass
                if changed and not out["save"]:       # (0.118) not written: still to go next cycle, not in a week
                    out["save_left"] = out.get("save_left", 0) + len(changed)
                    # (0.118f) ... but behind the others: the one that can't be written (too large, too slow) stayed the oldest,
                    # had the one write of every cycle, and no other kind reached the game's save any more
                    seq, tried = known.setdefault("save_order", {}), known.setdefault("save_failed", {})
                    top = max(seq.values(), default=0)
                    for i, k in enumerate(sorted(changed)):
                        seq[k] = top + 1 + i
                        tried[k] = tried.get(k, 0) + 1
                        if tried[k] % 20 == 5:
                            out["save_failed"] = f"'{k}' ({len(changed[k]) // 1000} kB) could not be written into the game's save " \
                                                 f"{tried[k]} times in a row; the copy in logs has it"
                for k in out["save"]:
                    (known.get("save_failed") or {}).pop(k, None)
    for k in frozen:                          # what can't be read stays exactly as it was
        if (known.get("frozen_text") or {}).get(k):
            texts[k] = known["frozen_text"][k]
    had_logs = known.get("logs") or {}
    changed_logs = [k for k, t in texts.items() if had_logs.get(k) != t]
    if changed_logs:
        d = fort_dir(key)
        d.mkdir(parents=True, exist_ok=True)
        try:
            # (0.100) a name per process (two overseers shared "memory.json.tmp"),
            # and a full or locked disk is said, not raised out of the cycle's
            # cleanup (where it hid the real error and failed every cycle)
            from dfhack import write_atomic
            write_atomic(d / "memory.json", json.dumps({"fort": key, **({"by_world": True} if key in WORLD_KEYS else {}),
                                                        "saved": datetime.now().isoformat(timespec="seconds"),
                                                        "kinds": texts}, indent=0), sure=True)
        except OSError as e:
            out["error"] = f"couldn't write {d / 'memory.json'}: {e}"
            memory._texts = known
            return out
        known.setdefault("logs", {}).update({k: texts[k] for k in changed_logs})
        out["logs"] = sorted(changed_logs)
    memory._texts = known
    return out


def read_logged(key: str) -> dict:
    """The copy in logs/ as {"memory": {...}, "bank": {...}} (for tests and tools)."""
    f = _read_json(fort_dir(key) / "memory.json")
    if f.get("fort") != key:
        return {}
    m, bank, _ = _from_texts(f.get("kinds") or {})
    return {"memory": m.to_dict(), "bank": bank.to_dict()}


# --- finding it again -----------------------------------------------------------------

def brief(memory) -> list[str]:
    """What the fort's memory adds to a review, in a few short lines (trends,
    notable places, the latest of the story): a few dozen tokens."""
    import atlas
    import chronicle
    import masterplan
    import phases
    import timeline
    out = [f"phase: {phases.line(memory)}"]
    plan = masterplan.brief(memory)
    if plan:
        out.append("plan: " + plan)
    tl = timeline.trend_lines(memory, 4)
    if tl:
        out.append("trends this season: " + "; ".join(tl))
    places = atlas.notable(memory, 2)
    if places:
        out.append("notable places: " + "; ".join(places))
    story = chronicle.lines(memory, 2, kinds=chronicle.MAJOR)
    if story:
        out.append("lately: " + "; ".join(story))
    return out


# --- the long copies in logs/ --------------------------------------------------------

def journal_path(key: str | None) -> Path:
    return (fort_dir(key) if key else LOG_DIR) / ("journal.jsonl" if key else "decisions.jsonl")


def keep_bridge_file(df_path, name: str, key: str | None) -> bool:
    """(0.107) A file the bridge keeps beside DF (dfhack-config/ai-overseer/<name>:
    the mission sender's screens) copied into the fort's own log folder when it
    changed, so a run's logs hold it. True when copied. Never raises."""
    try:
        if not df_path or not key:
            return False
        src = Path(df_path) / "dfhack-config" / "ai-overseer" / name
        dst = fort_dir(key) / name
        if not src.is_file() or (dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime):
            return False
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        return True
    except OSError:
        return False


def cap_file(path: Path, max_bytes: int) -> None:
    """A log that only grows (soak.jsonl, overseer-errors.log): past max_bytes
    it becomes <name>.old<suffix> (one old copy, the one before dropped), so a
    fort run for decades never fills the disk. Never raises."""
    try:
        if path.exists() and path.stat().st_size > max_bytes:
            path.replace(path.with_name(f"{path.stem}.old{path.suffix}"))
    except OSError:
        pass


def keep_newest(folder: Path, pattern: str, keep: int) -> None:
    """Only the newest `keep` files matching `pattern` stay. Never raises."""
    try:
        files = sorted(folder.glob(pattern), key=lambda p: p.stat().st_mtime)
        for old in files[:-keep] if keep > 0 else files:
            old.unlink(missing_ok=True)
    except OSError:
        pass


def append_journal(path: Path, entry: dict) -> None:
    """One line; the file is rotated when it passes JOURNAL_MAX_BYTES
    (journal.jsonl -> journal.1.jsonl -> ... -> journal.3.jsonl, the oldest dropped)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if path.exists() and path.stat().st_size > JOURNAL_MAX_BYTES:
            from util import rotate
            rotate(path, [path.with_name(f"{path.stem}.{i}{path.suffix}") for i in range(1, JOURNAL_KEEP + 1)])
    except OSError:
        pass
    try:
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass                                  # (0.100.1) a locked journal never ends the cycle


def _read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    try:
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
    except OSError:
        return [], []
    return (rows[0], rows[1:]) if rows else ([], [])


def _remap_rows(head: list[str], rows: list[list], new_head: list[str]) -> list[list] | None:
    """(r5 p2) Rows written under an older column list, re-mapped by name to
    the new one (a new column blank in them), or None when the old list has
    a column the new one lacks (then they are dropped, as before). A new
    column no longer wipes a fort's seasons.csv kept for ever."""
    if not head or not rows or any(h not in new_head for h in head) or head[:1] != new_head[:1]:
        return None
    return [[dict(zip(head, r)).get(f, "") for f in new_head] for r in rows if r]


def _write_csv(path: Path, head: list[str], rows: list[list]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    tmp.replace(path)


def log_day(key: str, row: dict, field_names: list[str]) -> None:
    """A finished day into logs/forts/<fort>/timeline.csv. Days after it (from a
    later save that was dropped by reloading) are removed; days older than two
    years leave this file (their seasons are in seasons.csv)."""
    path = fort_dir(key) / "timeline.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    head, rows = _read_csv(path)
    if head != field_names:
        rows = _remap_rows(head, rows, field_names) or []     # (r5 p2) a new column keeps the old days
    day = row.get("day")
    rewound = [r for r in rows if r and r[0].lstrip("-").isdigit() and int(r[0]) >= day]
    kept = [r for r in rows if r and r[0].lstrip("-").isdigit() and day - TIMELINE_LOG_DAYS < int(r[0]) < day]
    line = ["" if row.get(f) is None else row.get(f) for f in field_names]
    if head == field_names and not rewound and len(kept) == len(rows):
        with path.open("a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(line)
    else:
        _write_csv(path, field_names, kept + [line])


SEASON_FIELDS = ["season", "name", "days", "deaths", "threat_days", "avg_pop", "high_pop", "avg_drink_pd",
                 "low_drink_pd", "avg_meals_pd", "low_meals_pd", "avg_unhappy_pct", "high_unhappy_pct",
                 "avg_idle_pct", "avg_wealth",
                 "avg_idle_free_pct"]     # (r5 p2) the truly idle non-soldiers' share; avg_idle_pct is the old measure


def log_seasons(key: str, seasons: list[dict], season_name) -> None:
    """Every finished season into logs/forts/<fort>/seasons.csv (kept for ever).
    The memory's seasons are the truth: rows for the same season are replaced,
    and seasons after the newest one it has (a future dropped by reloading an
    older save) are removed."""
    path = fort_dir(key) / "seasons.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    mine = [x for x in seasons if isinstance(x, dict) and isinstance(x.get("season"), int)]
    if not mine:
        return
    head, rows = _read_csv(path)
    if head != SEASON_FIELDS:
        rows = _remap_rows(head, rows, SEASON_FIELDS) or []     # (r5 p2) old seasons kept, the new column blank
    newest = max(x["season"] for x in mine)
    by_season = {int(r[0]): r for r in rows if r and r[0].lstrip("-").isdigit() and int(r[0]) <= newest}
    for x in mine:
        a, lo, hi = x.get("avg") or {}, x.get("low") or {}, x.get("high") or {}
        by_season[x["season"]] = ["" if v is None else v for v in (
            x["season"], season_name(x["season"]), x.get("n"), x.get("deaths"), x.get("threat_days"),
            a.get("pop"), hi.get("pop"), a.get("drink_pd"), lo.get("drink_pd"), a.get("meals_pd"),
            lo.get("meals_pd"), a.get("unhappy_pct"), hi.get("unhappy_pct"), a.get("idle_pct"), a.get("wealth"),
            a.get("idle_free_pct"))]
    new = [by_season[k] for k in sorted(by_season)]
    if [[str(v) for v in r] for r in new] != rows or head != SEASON_FIELDS:
        _write_csv(path, SEASON_FIELDS, new)
