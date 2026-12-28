"""(0.118) A fort's memory is never written over another world's: an old index that names both worlds' forts for one folder,
the next start, a folder called by the world's own name, two names that make one folder name; an unread part is not used.

    python tests/test_118p_work_memory.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import memstore as ms  # noqa: E402
from planner import Memory  # noqa: E402
from tokens import TokenBank  # noqa: E402

test = make_test()
A, B = "Otherworld#7", "Usnuspbuzong#7"


def fresh():
    ms.FORTS_DIR = Path(tempfile.mkdtemp(prefix="pw-"))
    ms.LEGACY_FILE = ms.FORTS_DIR / "none.json"
    ms.ALIASES.clear()


def texts(tick, key):
    m = Memory()
    m.last_fired["x"] = tick
    return ms.texts_of(m, TokenBank(), key)


def logs(folder, key, tick=7):
    d = ms.FORTS_DIR / folder
    d.mkdir(parents=True)
    (d / "memory.json").write_text(json.dumps({"fort": key, "kinds": texts(tick, key)}))


def play(key, save_dir):
    """A start of this fort and one save of its memory: the folder it went to."""
    ms.ALIASES.clear()
    f = ms.note_world(key, key.partition("#")[0], save_dir=save_dir)
    m, b = ms.load(key)
    m.last_fired[key] = 1
    ms.save(key, m, b)
    return f


def fort_of(folder):
    return json.loads((ms.FORTS_DIR / folder / "memory.json").read_text())["fort"]


@test("an old index and session that name both worlds' forts for one folder: the second goes to its own")
def _():
    for save in ("region4", "autosave 2"):
        fresh()
        logs("region4-7", A)
        for name in ("index.json", "session.json"):
            (ms.FORTS_DIR / name).write_text(json.dumps({A: "region4-7", B: "region4-7"}))
        assert play(B, save) == "Usnuspbuzong-7", save
        assert fort_of("region4-7") == A and fort_of("Usnuspbuzong-7") == B, save
        assert play(B, "autosave 3") == play(B, "region4") == "Usnuspbuzong-7", save
        assert play(A, "region4") == "region4-7" and "x" in ms.load(A)[0].last_fired, save


@test("the corrected folder holds at the next start for a key by the save folder's name")
def _():
    fresh()
    logs("region4-7", A)
    for _i in range(2):
        ms.ALIASES.clear()
        assert ms.note_world("region4#7", "Usnuspbuzong") == "Usnuspbuzong-7"
        assert ms.fort_dir("region4#7").name == "Usnuspbuzong-7", _i
        ms.fort_dir("region4#7").mkdir(exist_ok=True)


@test("a folder called by its world's own name is still that world's when the index is lost")
def _():
    fresh()
    logs("region4-7", "Thirdworld#7")
    assert play(A, "region4") == "Otherworld-7"
    (ms.FORTS_DIR / "index.json").unlink()
    (ms.FORTS_DIR / "session.json").unlink(missing_ok=True)
    assert play(B, "autosave 1") == "Usnuspbuzong-7"
    assert fort_of("Otherworld-7") == A


@test("two worlds whose names make one folder name keep a folder each")
def _():
    fresh()
    logs("region4-7", "Thirdworld#7")
    one, two = "Foo Bar#7", "Foo_Bar#7"
    assert play(one, "region4") == "Foo_Bar-7"
    for _i in range(2):
        assert play(two, "region4") == "Foo_Bar_2-7"
    assert play(one, "region4") == "Foo_Bar-7"


@test("a part marked unread is not used, whatever text came with it")
def _():
    class Save:
        def __init__(self, kinds):
            self.kinds, self.wrote = kinds, {}

        def load_memory(self):
            return {"kinds": self.kinds}

        def save_memory(self, p):
            self.wrote.update(p["kinds"])
            return True
    fresh()
    t = texts(5, B)
    s = Save({k: {"fort": B, "text": v, **({"unread": True} if k == "working" else {})} for k, v in t.items()})
    m, b = ms.load(B, s)
    assert not m.last_fired and "working" in m._texts["frozen"] and "working" not in m._texts["save"]
    s = Save({"working": {"fort": B, "text": t["working"], "unread": True}})
    m, b = ms.load(B, s)
    assert m._texts["save_unread"]
    ms.save(B, m, b, s)
    assert not s.wrote


finish()
