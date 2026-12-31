"""Offline CLI checks for the Fortress Event Atlas."""

import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from harness import finish, test

ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "tools" / "event_atlas.py"
ARCHIVE = ROOT / "tests" / "fixtures" / "f110" / "night-sagas.json.gz"
EVENT = {"id": "first", "t": 10, "kind": "note", "what": "A dwarf arrived"}


def line(row):
    return json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def cli(source, destination):
    return subprocess.run([sys.executable, "-B", str(ATLAS), str(source), str(destination)],
                          capture_output=True, check=False)


def render(source, destination):
    result = cli(source, destination)
    assert result.returncode == 0, result.stderr
    return destination.read_bytes()


@test("atlas reads the immediate saga file of a fort folder and keeps its source bytes")
def _():
    with TemporaryDirectory() as tmp:
        fort = Path(tmp)
        source = fort / "saga.jsonl"
        data = line(EVENT)
        source.write_bytes(data)
        nested = fort / "old"
        nested.mkdir()
        (nested / "saga.jsonl").write_bytes(line({**EVENT, "id": "wrong"}))
        dest = fort / "atlas.html"
        dest.write_bytes(b"old output")
        explicit = render(source, dest)
        assert render(fort, dest) == explicit
        assert b"<code>saga.jsonl</code>" in explicit and sha256(data).hexdigest().encode() in explicit
        assert b'data-event-id="wrong"' not in explicit
        assert source.read_bytes() == data


@test("atlas rejects an absent or non-file immediate saga through its CLI error path")
def _():
    with TemporaryDirectory() as tmp:
        fort = Path(tmp)
        nested = fort / "old"
        nested.mkdir()
        (nested / "saga.jsonl").write_bytes(line(EVENT))
        dest = fort / "atlas.html"
        for make_child in (False, True):
            if make_child:
                (fort / "saga.jsonl").mkdir()
            result = cli(fort, dest)
            assert result.returncode == 1 and b"event_atlas:" in result.stderr
            assert b"saga.jsonl" in result.stderr and not dest.exists()


@test("atlas rejects its input as output through direct, folder, and hardlink aliases")
def _():
    with TemporaryDirectory() as tmp:
        fort = Path(tmp)
        source = fort / "saga.jsonl"
        data = line(EVENT)
        source.write_bytes(data)
        alias = fort / "alias.html"
        os.link(source, alias)
        for src, dest in ((source, source), (source, alias), (fort, alias)):
            result = cli(src, dest)
            assert result.returncode == 1 and b"Input and output must be different files." in result.stderr
            assert source.read_bytes() == alias.read_bytes() == data


@test("atlas keeps the last valid duplicate and accepts a complete final row without LF")
def _():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "notes & places.log"
        rows = (EVENT, {**EVENT, "id": "second", "t": 5, "place": {"x": False, "y": 0, "z": 0}},
                {**EVENT, "t": True}, b'{"id":', {**EVENT, "t": 5, "what": "last valid", "place": {"x": 0, "y": 0, "z": -2}})
        data = b"\n".join(row if isinstance(row, bytes) else line(row) for row in rows)
        source.write_bytes(data)
        out = render(source, folder / "atlas.html")
        assert re.findall(rb'data-event-id="([^"]+)"', out) == [b"first", b"second"]
        assert b"Malformed rows skipped: 2" in out and b"Duplicate rows replaced: 1" in out
        assert b"last valid" in out and out.count(b'class="pin"') == 1
        assert b'data-x="0" data-y="0" data-z="-2"' in out
        assert b"<code>notes &amp; places.log</code>" in out
        assert source.read_bytes() == data


@test("atlas escapes saga text and handles a genuinely torn tail")
def _():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "saga.jsonl"
        row = dict(EVENT, id='"><iframe>', kind="<script>", what='<img src="bad"> & Äse',
                   people=[{"name": "<b>Urist</b>"}], place={"x": 0, "y": 2, "z": 3})
        data = line(row) + b'\n{"t":'
        source.write_bytes(data)
        page = render(source, folder / "atlas.html").decode("utf-8")
        assert "&lt;img src=&quot;bad&quot;&gt; &amp; Äse" in page
        assert "&lt;b&gt;Urist&lt;/b&gt;" in page and "&quot;&gt;&lt;iframe&gt;" in page
        assert not any(tag in page for tag in ("<script", "<img", "<iframe"))
        assert all(target.startswith("#") for target in re.findall(r'href="([^"]+)"', page))
        assert "Malformed rows skipped: 1" in page and "Duplicate rows replaced: 0" in page
        assert source.read_bytes() == data


@test("atlas plots the 78 known positions in the 252 Fort C archive events")
def _():
    original = ARCHIVE.read_bytes()
    rows = json.loads(gzip.decompress(original))["C"]["rows"]
    data = b"\n".join(map(line, rows)) + b"\n"
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "saga.jsonl"
        source.write_bytes(data)
        page = render(source, folder / "atlas.html")
        events = dict(re.findall(rb'id="(event-\d+)" data-event-id="([^"]+)"', page))
        event_ids = {source_id: anchor for anchor, source_id in events.items()}
        pins = dict(re.findall(rb'class="pin" id="pin-\d+" href="#(event-\d+)" (data-x=.+?) aria-label=', page))
        assert len(events) == 252 and len(pins) == 78 and page.count(b'class="plot"') == 10
        assert event_ids[b"quirk:250:3407df4e"] not in pins
        assert pins[event_ids[b"migrants:84109"]] == b'data-x="0" data-y="79" data-z="169"'
        assert source.read_bytes() == data and ARCHIVE.read_bytes() == original


if __name__ == "__main__":
    finish()
