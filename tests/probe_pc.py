"""(0.110) A made-up PC for tools/probe_copies.py: a Documents folder with fort A, B, ... each with its own made-up
game (tests/night_fakes.py), and a checkout with this code in it. POSIX only."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import night_fakes as NF

ROOT = Path(__file__).resolve().parent.parent


class Look:
    """A PC with nothing in the way."""

    def __init__(self):
        self.programs, self.gb, self.disk, self.obs = [], 50.0, 500.0, False

    def rows(self):
        return self.programs

    def memory(self):
        return self.gb

    def free(self, _p):
        return self.disk

    def recording(self):
        return self.obs


class Forts:
    def __init__(self, letters):
        self.dir = Path(tempfile.mkdtemp(prefix="dfai-probes-"))
        self.docs, self.work, self.look = self.dir / "Documents", self.dir / "Log folder" / "Work", Look()
        self.docs.mkdir()
        self.work.mkdir(parents=True)
        self.pcs = {x: NF.Pc() for x in letters}
        for x, pc in self.pcs.items():
            cfg = json.loads((pc.slot / "config.json").read_text())
            cfg.pop("bench_slot")
            (pc.fort / "config.json").write_text(json.dumps(cfg))
            (pc.fort / "logs" / "last-fort.json").write_text(json.dumps({"df_path": str(pc.game), "save_dir": "region4", "fort": "W@r#7", "world": "W"}))
            (self.docs / ("DF-AI" if x == "A" else f"DF-AI-{x}")).symlink_to(pc.fort)
        first = next(iter(self.pcs.values()))
        self.code, self.env = first.slot, first.env
        shutil.copytree(ROOT / "tools", self.code / "tools", ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)

    def saves(self) -> dict:
        """Every file of the save folders and each last-fort.json, with its time."""
        out = {}
        for x, pc in self.pcs.items():
            for p in [*(pc.game / "save").rglob("*"), pc.fort / "logs" / "last-fort.json"]:
                if p.is_file():
                    out[x, str(p)] = (p.read_bytes(), p.stat().st_mtime_ns)
        return out

    def mine(self) -> list:
        return [r for pc in self.pcs.values() for r in pc.mine() if "tail" not in r[1]]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        for pc in self.pcs.values():
            pc.__exit__(*a)
        shutil.rmtree(self.dir, True)
