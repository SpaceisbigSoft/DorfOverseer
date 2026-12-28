"""(0.118f) A log of the bench's run read on, not from its beginning at every look (every 3 seconds, for hours, four games side by side).

A file that only grows and is now and then renamed to <name>.old<suffix> (memstore.cap_file): each look reads what came
since the last one, the end of the renamed file first, so nothing is lost or counted twice. Counted over again from the new
file alone, the cycles of a run went BELOW those at its start, and the errors before the renaming were forgotten.
Raises OSError where the file is there and can't be read; what was read stays counted."""

from __future__ import annotations

from pathlib import Path


class Tail:
    def __init__(self, path):
        self.path, self.at, self.head = Path(path), 0, None

    def _read(self, path: Path) -> list[bytes]:
        with path.open("rb") as f:
            f.seek(self.at)
            data = f.read()
        data = data[:data.rfind(b"\n") + 1]              # (a line half written: at the next look)
        self.at += len(data)
        return data.splitlines()

    def _id(self, path: Path):
        """What names this file whatever its name: its first bytes."""
        with path.open("rb") as f:
            return f.readline(400) or None

    def lines(self) -> list[bytes]:
        """The whole lines written since the last look."""
        out: list[bytes] = []
        try:
            head = self._id(self.path)
        except FileNotFoundError:
            return out
        if self.head is None:                            # the first look: an older file beside it was written before
            old = self.path.with_name(f"{self.path.stem}.old{self.path.suffix}")
            if old.is_file():
                out += self._read(old)
                self.at = 0
        elif head is not None and not head.startswith(self.head) and not self.head.startswith(head):
            old = self.path.with_name(f"{self.path.stem}.old{self.path.suffix}")
            try:
                if (self._id(old) or b"").startswith(self.head):
                    out += self._read(old)
            except FileNotFoundError:
                pass
            self.at = 0
        self.head = head if head is not None else self.head
        return out + self._read(self.path)
