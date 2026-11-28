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
    - `forget_memory_entry` is the ONE delete. It routes to the safe
      `forget_if_unchanged` (which refuses to delete a fact whose value changed
      since it was read), so neither surface can delete the wrong thing by
      keeping an old delete path.

WHAT IT DOES NOT DECIDE
    How a surface paints an entry. The panel draws a compact 460 px card, the
    desktop a wide card; that layout difference is the surface's business.
"""
from __future__ import annotations

from dataclasses import dataclass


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
    return [MemoryEntry(str(r.get("category") or ""), str(r.get("key") or ""),
                        str(r.get("value") or ""), str(r.get("updated") or ""))
            for r in rows]


def forget_memory_entry(entry) -> bool:
    """The ONE delete: forget a memory by its canonical identity. Never raises.

    Routes to `forget_if_unchanged`, the safe delete that refuses a fact whose
    value or timestamp changed since it was read. Both surfaces go through this
    one path, so neither can delete the wrong memory through a stale path.

    `entry` may be a `MemoryEntry` (the canonical model) or any row/pair the
    detail route accepts; both resolve to the same `(category, key)`.
    """
    if isinstance(entry, MemoryEntry):
        row = entry.row
    else:
        from core.detail_route import resolve_memory

        row = resolve_memory(entry).row
    if not row.get("key"):
        return False
    try:
        from memory import memory_manager

        return bool(memory_manager.forget_if_unchanged(row))
    except Exception as e:                       # noqa: BLE001
        print(f"[JARVIS] Gagal menghapus memori — {type(e).__name__}: {e}")
        return False


__all__ = ["MemoryEntry", "forget_memory_entry", "load_memory_entries"]
