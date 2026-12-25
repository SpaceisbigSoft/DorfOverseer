"""(0.110, 1.2) The morning report on last night's four forts, on made-up logs, and the switch plans.

    python tests/test_110_report_morning.py
"""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, test  # noqa: E402

import morning  # noqa: E402
import morning_report as R  # noqa: E402
import switch_sets as S  # noqa: E402

NIGHT = json.loads(gzip.decompress((ROOT / "tests/fixtures/morning_night_24dec.json.gz").read_bytes()))


@test("24 Dec, four forts of 0.109.0: the barracks, the wall tiles and B's cavern way are in the first ten")
def _():
    import effects
    top = R.findings(NIGHT, effects.load())[:10]
    said = [x["text"] for x in top]
    assert any("gear_barracks" in t and "would not leave its old barracks" in t for t in said), said
    assert any("fortify_post" in t and "same spot" in t for t in said), said
    cave = [x for x in top if "cavern_way" in x["text"] and "to and fro" in x["text"]]
    assert cave and set(cave[0]["forts"]) == {"B"}, said
    assert any(x["kind"] == "deaths" and x["n"] == 25 for x in top), said
    assert not any(w in t for t in said for w in ("survey_water", "dismiss_alerts", "scan_entrances")), said


def journal(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "journal.jsonl").open("w", encoding="utf-8") as fh:
        for i, r in enumerate(rows):
            fh.write(json.dumps({"time": f"2026-12-24T01:{i // 60 % 60:02d}:{i % 60:02d}", "date": {"year": 250 + i // 336, "tick": i % 336 * 1200}, **r}) + "\n")
        fh.write("{half a line")


def did(rule, action, result, **more):
    return {"kind": "decision", "rule": rule, "action": action, "result": result, "mode": "autopilot", **more}


@contextlib.contextmanager
def run_folder(name="A", effects_rows=(), off=()):
    """A DF-AI folder with one fort."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / name
        fort = root / "logs" / "forts" / "x#1"
        journal(fort, [did("nap", {"type": "nap_now", "spot": 1}, {"ok": True, "step": "a", "at": {"x": i}}) for i in range(20)]
                + [did("lock", {"type": "lock"}, {"ok": False, "error": f'door {i} of "Urist" is stuck'}) for i in range(6)]
                + [did("bins", {"type": "work_order", "recipe": "wooden_bin", "amount": 1}, {"ok": True, "order_id": i}) for i in range(8)]
                + [did("stuck_order", {"type": "cancel_work_order", "order_id": i}, {"ok": True},
                       reason=f"the AI's wooden_bin order ({i} left) hasn't moved in 14 days: cancel it") for i in range(8)])
        (root / "logs" / "unattended.log").write_text(
            "[2026-12-24 01:00:00] Connected: bridge 0.110.0 (x)\n" + "".join(
                f"[2026-12-24 01:0{i}:00]   Traceback (most recent call last):\n[2026-12-24 01:0{i}:00]     File \"a.py\", line {i}\n"
                f"[2026-12-24 01:0{i}:00]   KeyError: 'x{i}'\n" for i in range(3)) + "[2026-12-24 01:05:00] Traceback (most recent call last):\n", encoding="utf-8")
        (root / "config.json").write_text(json.dumps({"switches_off": list(off), "df_launch": "é"}, ensure_ascii=False), encoding="utf-8")
        if effects_rows:
            (fort / "effects.jsonl").write_text("".join(json.dumps(r) + "\n" for r in effects_rows), encoding="utf-8")
        yield root


@test("made-up logs: an unknown action that changes nothing, a refusal, orders given up, the errors counted by their last line")
def _():
    with run_folder() as root:
        got = morning.run([root])
        text = got["md"]
        for want in ("nap_now on the same spot 20 times", 'lock refused: door # of "..." is stuck; it was never once taken', "8 of 8 orders for wooden bin given up as stuck",
                     "KeyError: 'x#'", "whose last line is cut off", "0.110.0"):
            assert want in text, (want, text)
        assert sum(got["forts"][0]["errors"].values()) == 4 and "<table>" in got["html"] and "<script" not in got["html"]


def rows_of(on, value, verdicts):
    f = "p.py"
    return [{"time": "2026-12-24T01:00:00", "kind": "start", "day": 1, "packages": {f: {"n": "9.1", "title": "Naps", "on": on}}, "broken": {"q.py": "SyntaxError"}},
            {"time": "2026-12-24T01:00:01", "kind": "day", "day": 1, "m": {f: {"tired": 50}}},
            {"time": "2026-12-24T01:00:02", "kind": "day", "day": 10, "m": {f: {"tired": value}}}, {"time": "2026-12-24T01:00:02", "kind": "day", "day": 90, "m": {}},
            *({"time": "2026-12-24T01:00:03", "kind": "effect", "day": 9, "file": f, "package": "9.1", "action": "nap_now", "what": "he sleeps", "class": "survival",
               "asked": 2, "verdict": v} for v in verdicts)]


REG = [{"file": "p.py", "package": "9.1", "title": "Naps", "done": "Nobody tired.", "switches": ["nap_on"], "base": False, "survival": None, "needs": [], "effects": [
    {"action": "nap_now", "what": "he sleeps", "class": "survival"}], "measures": [{"name": "tired", "good": "<= 10", "over": "median"}]},
       {"file": "r.py", "package": "9.2", "title": "Rare", "done": "", "switches": [], "base": False, "survival": None, "needs": [], "effects": [], "measures": []}]


@test("an old night's findings stay the same whatever packages were written since; a package without a class of its own keeps the base's")
def _():
    import effects
    new = {**REG[0], "file": "new.py", "effects": [{"action": a, "what": "?", "class": "works"} for a in ("gear_barracks_move", "fortify_post", "arrivals_leash", "cavern_way")]}
    regs = effects.load()
    base = [q for q in regs if q["base"]]
    assert R.findings(NIGHT, base) == R.findings(NIGHT, regs) == R.findings(NIGHT, regs + [new])
    e = next(e for q in regs if not q["base"] for e in q["effects"] if e["action"] == "gear_barracks_move")
    assert e["class"] == "defence" == R.effect_classes(regs)["gear_barracks_move"], e
    # a fort whose ledger knew the package: its word counts
    knew = [{**f, "packages": {"new.py": {"on": True}}} for f in NIGHT]
    assert any(x["rule"] == "gear_barracks" and x["class"] == "works" for x in R.findings(knew, base + [new]))


@test("packages: met by the last season's numbers, not met by what never came true, no occasion; the fort without it beside the one with it")
def _():
    with run_folder("A", rows_of(True, 4, ["seen"] * 9)) as a, run_folder("B", rows_of(False, 30, ["never"] * 3)) as b:
        forts, said = morning.read_all([a, b])
        packs = {q["package"]: q for q in R.packages(forts, REG)}
        q = packs["9.1"]
        assert (q["verdict"], q["on"], q["off"], q["counts"]["seen"]) == ("met", ["A"], ["B"], 9), q
        assert q["measures"][0]["on"] == {"A": 4} and q["measures"][0]["off"] == {"B": 30} and packs["9.2"]["verdict"] == "no occasion"
        md = R.markdown(R.blocks(forts, R.findings(forts, REG), list(packs.values()), broken=forts[0]["broken_effects"]))
        assert "| 9.1 Naps | B | tired | 30 | 4 | <= 10 |" in md and "Nobody tired." in md and "q.py: SyntaxError" in md, md
        assert any(x["kind"] == "never" and x["forts"] == {"B": 3} for x in R.findings(forts, REG))
        forts[0]["effects"]["p.py"]["nap_now"].update(never=5)
        assert R.packages(forts, REG)[0]["verdict"] == "not met"


@test("old logs with a switch in config.json count as a fort without it; an action done with no ledger is \"no record\"")
def _():
    with run_folder("A") as a, run_folder("B", off=["nap_on"]) as b:
        q = R.packages(morning.read_all([a, b])[0], REG)[0]
        assert (q["verdict"], q["asked"], q["off"]) == ("no record", 20, ["B"]), q


@test("against an earlier run (folder or kept json), a time window, the inbox, folders with nothing in them")
def _():
    with run_folder() as root, tempfile.TemporaryDirectory() as d:
        with contextlib.redirect_stdout(io.StringIO()):
            assert morning.main([str(root), "--out", d]) == 0
        kept = Path(d) / "morning.json"
        got = morning.run([root, Path(d) / "none"], before=[kept])
        assert "Against the earlier run" in got["md"] and "Gone:" not in got["md"] and "no fort's journal there" in got["md"]
        assert morning.run([root], since=morning.datetime(2026, 12, 25))["forts"] == []
        box = Path(d) / "suggestions.json"
        box.write_text(json.dumps({"entries": {"k": {"id": "ab12", "rule": "lock", "state": "open", "title": "lock refused", "count": 6, "first_seen": "2026-12-20"},
                                               "l": {"id": "cd34", "rule": "other", "state": "open"}, "m": {"id": "ef56", "rule": "lock", "state": "built"}}}))
        text = morning.run([root], inbox=d)["md"]
        assert "[ab12] lock refused" in text and "1 more open entries" in text and "ef56" not in text


# --- the switch plans -----------------------------------------------------------------------------------------

def pack(n, needs=(), survival=False, switches=None):
    return {"package": n, "names": [n], "switches": switches or [f"s{n}_on"], "needs": set(needs), "survival": survival}


@test("every package off in exactly one fort, those that need each other together, no fort without all survival packages; even; moved on the next night")
def _():
    packs = [pack(f"1.{i}", survival=i in (2, 5)) for i in range(1, 10)] + [pack("2.1", ["1.3"]), pack("2.2", ["2.1"]), pack("2.3", switches=["s1.4_on"])]
    for n in range(2, 7):
        forts = list("ABCDEF")[:n]
        sets, said = S.share_out(packs, forts)
        where = {p["package"]: f for f, ps in sets.items() for p in ps}
        assert sorted(p["package"] for ps in sets.values() for p in ps) == sorted(p["package"] for p in packs) and not said
        assert where["1.3"] == where["2.1"] == where["2.2"] and where["1.4"] == where["2.3"] and where["1.2"] != where["1.5"]
        assert max(map(len, sets.values())) - min(map(len, sets.values())) <= 3, sets
        later, _ = S.share_out(packs, forts, night=2)
        assert all(later[forts[(i + 1) % n]] == sets[f] for i, f in enumerate(forts))


@test("one fort, or one survival group: these stay on")
def _():
    sets, said = S.share_out([pack("1.1")], ["A"])
    assert sets == {"A": []} and said
    sets, said = S.share_out([pack("1.1"), pack("1.2", survival=True)], ["A", "B"])
    assert [p["package"] for ps in sets.values() for p in ps] == ["1.1"] and "1.2" in said[0]


@test("only switches that config.json knows and that are on; the ledger's own stays")
def _():
    reg = [{**REG[0], "package": str(i), "switches": sw} for i, sw in enumerate((["a_on"], ["b_on"], ["c_on"], ["effect_ledger_on"], []))]
    packs, said = S.candidates(reg, known={"a_on": True, "b_on": False, "effect_ledger_on": True}.get)
    assert [p["package"] for p in packs] == ["0"] and len(said) == 2, (packs, said)


@test("written into config.json: the fort's own names stay, the last plan's go, the rest of the file as it was")
def _():
    with run_folder(off=["mine_on", "old_on"]) as root:
        said = S.write(root, [pack("1.1")], {"old_on", "s1.1_on"})
        cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
        assert cfg == {"switches_off": ["mine_on", "s1.1_on"], "df_launch": "é"} and "on again: old_on" in said, said
        assert "old_on" in (root / "config.json.before-switches").read_text(encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            assert S.main(["--forts", "A", "B"]) == 0
        assert out.getvalue().count('"switches_off": [') == 2


if __name__ == "__main__":
    finish()
