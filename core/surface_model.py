"""The shared surface-content model: what both surfaces render, from ONE model.

WHY THIS IS PURE
    The tray panel and the desktop workspace both show memories, routines, tools
    and security — and until now each surface reached into the store its own way.
    The panel read `all_entries_for_ui()` and deleted with `forget(key, category)`;
    the desktop read the same function but deleted with the safer
    `forget_if_unchanged(row)`. Two delete paths, two shapes of row, two places
    to fix a bug (R1). The MODEL is not a widget and not a surface, so it belongs
    here, without Qt, exactly as the navigation history and the detail route do.

WHAT IT DECIDES
    - `MemoryEntry` is the canonical shape of a remembered fact: category, key,
      value, updated. It is a frozen value object, so the panel and the desktop
      that load the same memory hold two equal entries — the model is shared by
      construction, not by convention.
    - `load_memory_entries` is the ONE load. Both surfaces call it; neither reads
      the store directly.
    - `remember_memory` is the ONE add. A surface that lets a person record a
      fact (R13's "Tambah memori") writes through this, so the panel and the
      desktop cannot invent two shapes of "a new memory".
    - `forget_memory_entry` is the ONE delete. It routes to the safe
      `forget_if_unchanged` (which refuses to delete a fact whose value changed
      since it was read), so neither surface can delete the wrong thing by
      keeping an old delete path.
    - `clear_memory_entries` is the ONE clear-all. It forgets every fact through
      the same safe path, one at a time, and reports how many went (R13's
      "Hapus semua" with a two-step confirmation at the surface).

WHAT IT DOES NOT DECIDE
    How a surface paints an entry. The panel draws a compact 460 px card, the
    desktop a wide card; that layout difference is the surface's business.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class MemoryEntry:
    """One remembered fact: WHO it is, WHAT it says, and WHEN it was learned.

    A frozen value object. `identity` is the same `(category, key)` pair the
    detail route already uses, so opening, listing and deleting a memory all
    agree on what "this memory" means.
    """

    category: str
    key: str
    value: str
    updated: str

    @property
    def identity(self) -> tuple[str, str]:
        return (self.category, self.key)

    @property
    def row(self) -> dict:
        """The dict form, for callers that still want the raw shape."""
        return {"category": self.category, "key": self.key,
                "value": self.value, "updated": self.updated}


def _as_entries(rows) -> list[MemoryEntry]:
    """The one dict→MemoryEntry conversion both load variants share."""
    return [MemoryEntry(str(r.get("category") or ""), str(r.get("key") or ""),
                        str(r.get("value") or ""), str(r.get("updated") or ""))
            for r in rows]


def load_memory_entries(*, strict: bool = False) -> list[MemoryEntry]:
    """The ONE load: every remembered fact, newest first. Never raises.

    A surface that cannot read the store is a surface that opens with an empty
    list and a note, not one that throws — the panel has always held that line,
    and the desktop now holds the same one through this function.
    """
    try:
        from memory import memory_manager

        rows = list(memory_manager.all_entries_for_ui(strict=strict) or [])
    except Exception as e:                       # noqa: BLE001
        print(f"[JARVIS] Memori tidak terbaca — {type(e).__name__}: {e}")
        return []
    return _as_entries(rows)


def load_memory_entries_with_error(*, strict: bool = False):
    """The same ONE load, but a read failure comes back as a reported error.

    `load_memory_entries` owes the panel silence: a page that cannot read the
    store opens empty and lets the user move on. The desktop cannot take that
    deal — it draws "Not available" and refuses clear-all on an UNREADABLE
    store, because showing "0 memories" would claim a store that answered,
    and the honesty rule covers counts too. Same `MemoryEntry` rows either
    way, so both callers still hold the one row shape (R1).
    """
    try:
        from memory import memory_manager

        rows = list(memory_manager.all_entries_for_ui(strict=strict) or [])
        return _as_entries(rows), None
    except Exception as e:                       # noqa: BLE001
        print(f"[JARVIS] Memori tidak terbaca — {type(e).__name__}: {e}")
        return None, f"{type(e).__name__}: {e}"


def forget_memory_entry(entry) -> bool:
    """The ONE delete: forget a memory by its canonical identity. Never raises.

    Routes to `forget_if_unchanged`, the safe delete that refuses a fact whose
    value or timestamp changed since it was read. Both surfaces go through this
    one path, so neither can delete the wrong memory through a stale path.

    `entry` may be a `MemoryEntry` (the canonical model) or any row/pair the
    detail route accepts. A row that carries its own `value`/`updated` keeps
    them — the unchanged check is about what the caller READ, and
    `resolve_memory` collapses a row to bare identity. A bare pair or target
    deletes by identity against the store's current value.
    """
    if isinstance(entry, MemoryEntry):
        row = entry.row
    else:
        from core.detail_route import resolve_memory

        target = resolve_memory(entry)
        carried = getattr(entry, "get", None)
        if callable(carried) and entry.get("value") is not None:
            row = dict(entry)                # the row the caller actually read
        else:
            row = None
            for candidate in load_memory_entries():
                if candidate.identity == target.identity:
                    row = candidate.row
                    break
            if row is None:
                row = {"category": target.category, "key": target.key}
    if not row.get("key"):
        return False
    try:
        from memory import memory_manager

        return bool(memory_manager.forget_if_unchanged(row))
    except Exception as e:                       # noqa: BLE001
        print(f"[JARVIS] Gagal menghapus memori — {type(e).__name__}: {e}")
        return False


def remember_memory(category: str, key: str, value: str) -> bool:
    """The ONE add: record one fact through the store. Never raises.

    Both surfaces that let a person write a memory (R13's "Tambah memori")
    go through this, so the panel and the desktop cannot invent two shapes of
    "a new memory". A blank key or value is refused: a memory with no identity
    is the "delete the wrong row" bug in another form, because the list
    re-sorts on every read and an empty key cannot be matched back.
    """
    category = str(category or "").strip() or "notes"
    key = str(key or "").strip()
    value = str(value or "").strip()
    if not key or not value:
        return False
    try:
        from memory import memory_manager

        memory_manager.remember(key, value, category)
        return True
    except Exception as e:                       # noqa: BLE001
        print(f"[JARVIS] Gagal mencatat memori — {type(e).__name__}: {e}")
        return False


def clear_memory_entries() -> tuple[int, int]:
    """The ONE clear-all: forget every fact, safely, one at a time.

    Returns `(forgotten, total)`. The caller surfaces this honestly — a clear
    that lost some facts must not be reported as a clean wipe. Each forget
    goes through `forget_memory_entry`, the same safe path a single delete
    uses, so a fact that changed since it was read is refused rather than
    deleted by a stale path.
    """
    rows = load_memory_entries()
    total = len(rows)
    forgotten = 0
    for entry in rows:
        if forget_memory_entry(entry):
            forgotten += 1
    return forgotten, total


__all__ = ["MemoryEntry", "forget_memory_entry", "load_memory_entries",
           "remember_memory", "clear_memory_entries"]
