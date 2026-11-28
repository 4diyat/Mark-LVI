"""The canonical detail route, as pure policy.

WHY THIS IS PURE
    Opening a memory's detail has always had two answers. From the tray panel
    a card click resolves an identity and pushes the `memory_one` page; from
    the desktop a card expands its details inline. The USER does not care which
    surface they are in — they clicked a memory and expect the same thing to
    happen (R2). The difference should be the CONTAINER, not the ROUTE.

    So the route is extracted here, without Qt, exactly as the navigation
    history was in `core/panel_nav`: the resolution of "which memory" and the
    decision of "open it here" are policy, and the widgets that paint the
    detail are the caller's job.

WHAT IT DECIDES
    - A memory is identified by `(category, key)` and NEVER by its position in
      a list. `resolve_memory` turns any surface's row — a panel row, a
      desktop card's row, or a bare `(category, key)` — into ONE model,
      `MemoryTarget`. Both surfaces therefore end on the same model.
    - `open_memory_detail(row, mount)` is the one route: resolve the row, then
      hand the target to `mount`, which is the surface's detail opener. The
      panel mounts it with `set_page("memory_one")`; the desktop mounts it by
      expanding the matching card. Same route, different container.

WHAT IT DOES NOT DECIDE
    How a detail is painted, or which page it appears on. That is the mount's
    business and stays where the widgets live.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class MemoryTarget:
    """The canonical identity of a memory: WHO it is, not WHERE it sits.

    A frozen value object, so two surfaces that resolve the same memory
    produce two targets that compare equal — the property R2 is tested on.
    """

    category: str
    key: str

    @property
    def identity(self) -> tuple[str, str]:
        return (self.category, self.key)

    @property
    def is_openable(self) -> bool:
        """A memory with no key cannot be opened — there is nothing to show."""
        return bool(self.key)


def resolve_memory(row) -> MemoryTarget:
    """Resolve any surface's memory row to the canonical `MemoryTarget`.

    Accepts the shapes both surfaces actually hold:
      - a `Mapping` with `category` / `key` (a panel row, a desktop card row);
      - a `(category, key)` pair (what the panel's view state stores);
      - an existing `MemoryTarget` (pass-through).

    Identity is `(category, key)` only — an index into a list is never kept,
    because the list is re-sorted newest-first on every read and an index
    would point at a different memory by the time the detail painted.
    """
    if isinstance(row, MemoryTarget):
        return row
    if isinstance(row, Mapping):
        category = row.get("category")
        key = row.get("key")
    elif isinstance(row, (tuple, list)) and len(row) == 2:
        category, key = row
    else:
        return MemoryTarget("", "")
    return MemoryTarget(str(category or ""), str(key or ""))


def open_memory_detail(row, mount) -> bool:
    """The one canonical detail route: resolve, then mount in this surface.

    `mount` is a callable taking the resolved `MemoryTarget` and returning
    whether it was opened. The panel passes its page opener; the desktop
    passes its card expander. The ROUTE and the MODEL are shared here; only
    the container differs (R2).
    """
    target = resolve_memory(row)
    if not target.is_openable:
        return False
    return bool(mount(target))


__all__ = ["MemoryTarget", "resolve_memory", "open_memory_detail"]
