"""(0.118f) A log of the bench's run read on, not from its beginning at every look (every 3 seconds, for hours, four games side by side).

A file that only grows and is now and then renamed to <name>.old<suffix> (memstore.cap_file): each look reads what came
since the last one, the end of the renamed file first, so nothing is lost or counted twice. Counted over again from the new
file alone, the cycles of a run went BELOW those at its start, and the errors before the renaming were forgotten.
Raises OSError where the file is there and can't be read; what was read stays counted."""

from __future__ import annotations

from pathlib import Path


class Tail:
    def __init__(self, path):
        self.path, self.at, self.head, self.before = Path(path), 0, None, False       # (before: the older file of the first look was read)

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
            head, size = self._id(self.path), self.path.stat().st_size
        except FileNotFoundError:
            return out
        if self.head is None and not self.before:        # the first look: an older file beside it was written before
            old = self.path.with_name(f"{self.path.stem}.old{self.path.suffix}")
            if old.is_file():
                out += self._read(old)
                self.at, self.before = 0, True           # (0.118p: beside an empty new file it was read again at every look)
        elif self.head is not None and head is not None and (size < self.at or not head.startswith(self.head) and not self.head.startswith(head)):
            # (0.118p: shorter than what was read of it: another file, though it begins with the same line)
            old = self.path.with_name(f"{self.path.stem}.old{self.path.suffix}")
            try:
                if (self._id(old) or b"").startswith(self.head):
                    out += self._read(old)
            except FileNotFoundError:
                pass
            self.at = 0
        self.head = head if head is not None else self.head
        return out + self._read(self.path)
