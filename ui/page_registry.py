"""Which pages the panel has, and what each one is for. No Qt.

WHY THIS IS A MODULE AND NOT THREE LINES IN `tray_pages`
    Thirteen artboards became pages in one round. Written the obvious way, each
    one would be a constant in `tray_pages`, a branch in the builder, a branch
    in the painter and a line in the quick menu — four places to forget. The
    registry below is the ONE list: adding a page means adding a row here, and
    the tests that check the panel can reach every page read this list rather
    than a copy of it.

ORDER IS THE ORDER THE MENU SHOWS, and it is deliberate: what a user changes
most (memory, routines) before what they change once (language, plugins) before
the pages that only describe (brand, gesture map).
"""
from __future__ import annotations

from core.panel_nav import NavHistory

# key, i18n key for the menu label, i18n key for the page title, board number,
# group
#
# THE BOARD IS PART OF THE ROW. Every page is an artboard, and `NOT-IN-MOCKUP.md`
# is generated against board numbers; a page that lost its number would be a page
# nobody could check against the sheet.
#
# THE GROUP IS PART OF THE ROW TOO (R3). The panel's "more" list used to be a
# flat 2-column grid of all thirteen pages, so a page like Brand or Gestur was
# as discoverable as Memori — they were all one flat list. The three groups below
# are the ones `docs/design/02-screens.md` already names ("13 halaman, 3
# kelompok"): what JARVIS remembers and does, what it recognises, what the user
# configures. A group is a COLUMN on the more page, not a page, so the registry
# is still the one list and the grouping is derived from it, never copied.
GROUP_INGAT = "ingat"     # what JARVIS remembers and does
GROUP_KENALI = "kenali"   # what JARVIS recognises
GROUP_ATUR = "atur"       # what the user configures

PAGES = (
    ("memory",      "ui.page.memory.name",      "ui.page.memory.title",      9,  GROUP_INGAT),
    ("memory_one",  "ui.page.memory_one.name",  "ui.page.memory_one.title",  10, GROUP_INGAT),
    ("routines",    "ui.page.routines.name",    "ui.page.routines.title",    11, GROUP_INGAT),
    ("tools",       "ui.page.tools.name",       "ui.page.tools.title",       12, GROUP_INGAT),
    ("access",      "ui.page.access.name",      "ui.page.access.title",      15, GROUP_ATUR),
    ("plugins",     "ui.page.plugins.name",     "ui.page.plugins.title",    16, GROUP_ATUR),
    ("health",      "ui.page.health.name",      "ui.page.health.title",      5, GROUP_ATUR),
    ("gestures",    "ui.page.gestures.name",    "ui.page.gestures.title",    19, GROUP_KENALI),
    ("hand",        "ui.page.hand.name",        "ui.page.hand.title",       30, GROUP_KENALI),
    ("brand",       "ui.page.brand.name",       "ui.page.brand.title",       21, GROUP_ATUR),
    ("installer",   "ui.page.installer.name",   "ui.page.installer.title",   22, GROUP_ATUR),
    ("consent",     "ui.page.consent.name",     "ui.page.consent.title",      7, GROUP_KENALI),
    ("help",        "ui.page.help.name",        "ui.page.help.title",        13, GROUP_INGAT),
)

# ── the generation-2 routes ──────────────────────────────────────────────────
#
# The redesigned desktop (design/redesign2/, artboards 01-12) owns pages the
# panel does not need to copy — the omit rule and the one-reader rule both say
# a second surface over the same store is a lie waiting to drift. A ROUTE row
# is a more-list button that opens the desktop workspace at that page: the
# menu follows the new design, the store is still read in exactly one place.
#
# (key, i18n name key, artboard number, group, desktop page key)
#
# The routes lead their group: the menu now follows the new design first, the
# panel's own pages after. Hologram is NOT routed — the parser refuses the
# name and no model backend exists, so a menu row would promise a feature the
# build does not have. Security's route replaces the panel's board-14 page,
# which read the same stores the desktop page reads.
ROUTES = (
    ("r_briefing",  "ui.page.route.briefing.name",  5,  GROUP_INGAT,  "briefing"),
    ("r_kendali",   "ui.page.route.kendali.name",   3,  GROUP_INGAT,  "kendali"),
    ("r_dikte",     "ui.page.route.dikte.name",     6,  GROUP_INGAT,  "dikte"),
    ("r_perangkat", "ui.page.route.perangkat.name", 7,  GROUP_INGAT,  "perangkat"),
    ("r_beranda",   "ui.page.route.beranda.name",   9,  GROUP_INGAT,  "beranda"),
    ("r_fokus",     "ui.page.route.fokus.name",     10, GROUP_INGAT,  "fokus"),
    ("r_gestur",    "ui.page.route.gestur.name",    1,  GROUP_KENALI, "gestur"),
    ("r_atur",      "ui.page.route.atur.name",      11, GROUP_ATUR,   "atur"),
    ("r_security",  "ui.page.route.security.name",  4,  GROUP_ATUR,   "security"),
)

PAGE_KEYS = tuple(row[0] for row in PAGES)
PAGE_BOARD = {row[0]: row[3] for row in PAGES}
PAGE_LABEL = {row[0]: row[1] for row in PAGES}
PAGE_TITLE = {row[0]: row[2] for row in PAGES}
PAGE_GROUP = {row[0]: row[4] for row in PAGES}

ROUTE_TARGET = {row[0]: row[4] for row in ROUTES}
ROUTE_LABEL = {row[0]: row[1] for row in ROUTES}
ROUTE_BOARD = {row[0]: row[2] for row in ROUTES}


def is_route(key: str) -> bool:
    """Whether `key` is a route row (opens the desktop), not a panel page."""
    return key in ROUTE_TARGET


def route_target(key: str) -> str:
    """The desktop page a route row opens."""
    return ROUTE_TARGET.get(key, "")

# The groups, in the order the more page shows them. Each is a key into the
# i18n catalogue `ui.page.group.<key>`; the pages under a group are NOT listed
# here — they are `group_pages(key)`, derived from the registry so a page can
# never be in two groups or missing from all of them.
GROUPS = (
    (GROUP_INGAT, "ui.page.group.ingat"),
    (GROUP_KENALI, "ui.page.group.kenali"),
    (GROUP_ATUR, "ui.page.group.atur"),
)


def group_pages(group: str) -> list[str]:
    """One group's more-list keys, routes first, in registry order.

    The routes lead their group — the menu follows the new design first — and
    the panel's own pages follow. This is the ONE merged view: pages and
    routes can never drift apart between groups because both come from their
    own single list.
    """
    routes = [row[0] for row in ROUTES if row[3] == group]
    pages = [row[0] for row in PAGES if row[4] == group]
    return routes + pages


def grouped_pages() -> list[tuple[str, list[str]]]:
    """Every group with its pages, in `GROUPS` order. The one structured view."""
    return [(group, group_pages(group)) for group, _ in GROUPS]

# The three pages that existed before this registry, kept out of it on purpose:
# they are the panel's own front door, not entries in the more-list.
CORE_PAGES = ("main", "history", "privacy")

# `more` is the list itself. It is a page and `set_page` must accept it, but it
# is not an ENTRY in its own list — a row that opens the page you are on is a
# row that does nothing.
ALL_PAGES = CORE_PAGES + ("more",) + PAGE_KEYS


def board_page(board: int) -> str:
    """The page that implements one artboard, or "" when none does.

    Used by the docs test: every board in `NOT-IN-MOCKUP.md`'s built table must
    name a page that exists here, so a deleted page cannot leave a built claim
    behind.
    """
    for page, num in PAGE_BOARD.items():
        if num == int(board):
            return page
    return ""


class PanelNavigationMixin:
    """Remember the path through the single panel, not separate windows.

    The stack POLICY is not written here — it lives in the pure
    `core.panel_nav.NavHistory`, so the desktop workspace can reuse the exact
    same push/pop/truncate rules (R5). This mixin owns the history instance,
    the valid-page set (ALL_PAGES), and the widget side of a move
    (`_show_page` / `refresh`).
    """

    _PAGE_ROOT = "main"

    def _init_navigation(self) -> None:
        """Create the shared history. Called once by the panel's `__init__`."""
        self._nav = NavHistory(self._PAGE_ROOT)

    @property
    def _page(self) -> str:
        return self._nav.current

    @property
    def _page_history(self) -> list[str]:
        return list(self._nav.stack)

    def set_page(self, page: str) -> bool:
        name = str(page or "").strip().lower()
        if name not in ALL_PAGES:
            return False
        self._nav.set_current(name)
        self._show_page()
        self.refresh()
        return True

    def go_back(self) -> bool:
        if not self._nav.go_back():
            return False
        self._show_page()
        self.refresh()
        return True


__all__ = ["ALL_PAGES", "CORE_PAGES", "GROUPS", "PAGES", "PAGE_BOARD",
           "PAGE_GROUP", "PAGE_KEYS", "PAGE_LABEL", "PAGE_TITLE",
           "GROUP_INGAT", "GROUP_KENALI", "GROUP_ATUR",
           "ROUTES", "ROUTE_BOARD", "ROUTE_LABEL", "ROUTE_TARGET",
           "board_page", "group_pages", "grouped_pages", "is_route",
           "route_target"]
