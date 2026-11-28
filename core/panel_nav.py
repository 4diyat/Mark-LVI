"""The navigation history, as pure policy.

WHY THIS IS PURE
    The tray panel (`ui/page_registry.PanelNavigationMixin`) and the desktop
    workspace (`ui/desktop_navigation.DesktopWorkspace`) are two surfaces with
    ONE navigation job: move between pages, remember where you came from, and
    go back. The JOB is policy; the WIDGETS that paint a page are not.

    When the history logic lived inline in the panel mixin, the desktop could
    not reuse it and grew its own — a flat sidebar with no back stack. That is
    two answers to one question, and it is why the two surfaces navigate
    differently (R5). This class is the one answer, with no Qt, so the rules
    can be checked without a screen.

WHAT IT DECIDES
    - pushing a page records the previous one on the stack;
    - revisiting the root clears the stack (there is nowhere to go back to);
    - revisiting an ancestor truncates the stack after it, so going back to a
      page does not leave its former child on the stack;
    - `go_back` pops to the previous page, or reports it cannot at the root.

WHAT IT DOES NOT DECIDE
    Which pages exist (the caller owns the valid set and validates before
    calling) and how a page is painted (the caller owns the widgets). It only
    manages the stack of names.
"""
from __future__ import annotations


class NavHistory:
    """A stack of page names with the push/pop/replace rules both surfaces share."""

    def __init__(self, root: str = "main") -> None:
        self._root = str(root)
        self._current = self._root
        self._stack: list[str] = []

    @property
    def root(self) -> str:
        return self._root

    @property
    def current(self) -> str:
        """The page on screen now."""
        return self._current

    @property
    def stack(self) -> tuple[str, ...]:
        """The pages to return to, oldest first. Empty at the root."""
        return tuple(self._stack)

    def can_go_back(self) -> bool:
        return bool(self._stack)

    def set_current(self, page: str) -> bool:
        """Move to `page`, applying the stack rules. Returns True if it moved.

        The caller validates `page` against its own page set before calling;
        this method trusts it and only manages the stack. Staying on the
        current page is a no-op (returns False) — the caller still repaints,
        because a `set_page` to the same name may still need a refresh.
        """
        page = str(page)
        if page == self._current:
            return False
        if page == self._root:
            self._stack.clear()
        elif page in self._stack:
            # Revisiting an ancestor: drop everything above it so the former
            # child does not linger on the back path.
            index = len(self._stack) - 1 - self._stack[::-1].index(page)
            del self._stack[index:]
        else:
            self._stack.append(self._current)
        self._current = page
        return True

    def go_back(self) -> bool:
        """Pop to the previous page. Returns True if it moved, False at root."""
        if not self._stack:
            return False
        self._current = self._stack.pop()
        return True

    def reset(self) -> None:
        """Return to the root and forget the path."""
        self._current = self._root
        self._stack.clear()


__all__ = ["NavHistory"]
