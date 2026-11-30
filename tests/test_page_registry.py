"""The page registry's group column (R3).

The groups are not a second list — they are a column on each registry row,
derived from the one list. These tests pin the structure: every page in
exactly one group, the groups in the documented order, and the grouped view
the more page renders.
"""
from ui.page_registry import (GROUPS, GROUP_ATUR, GROUP_INGAT, GROUP_KENALI,
                              PAGES, PAGE_GROUP, ROUTES, ROUTE_BOARD,
                              ROUTE_LABEL, ROUTE_TARGET, group_pages,
                              grouped_pages, is_route, route_target)


def test_every_page_has_exactly_one_group():
    groups = {group for group, _ in GROUPS}
    for row in PAGES:
        assert row[4] in groups, f"{row[0]} has group {row[4]!r}, not one of {groups}"


def test_the_group_column_is_the_fifth_element():
    for row in PAGES:
        assert len(row) == 5, f"row {row[0]} is {len(row)}-long, expected 5"


def test_group_pages_returns_the_pages_in_that_group():
    ingat = group_pages(GROUP_INGAT)
    assert "memory" in ingat and "memory_one" in ingat
    assert "routines" in ingat and "tools" in ingat and "help" in ingat
    # The routes lead the group — the menu follows the generation-2 design
    # first, in the approved order (05, 03, 06, 07, 09, 10) — and the
    # panel's own pages follow in registry order.
    assert ingat == ["r_briefing", "r_kendali", "r_dikte", "r_perangkat",
                     "r_beranda", "r_fokus",
                     "memory", "memory_one", "routines", "tools", "help"]


def test_the_recognise_group_holds_gestures_hand_status_and_consent():
    # Suara + Gestur (artboard 01) routes the group; the panel's own pages
    # follow.
    assert group_pages(GROUP_KENALI) == ["r_gestur", "gestures", "hand", "consent"]


def test_the_configure_group_holds_the_settings():
    # Atur Widget (11) and Verifikasi & Izin (04, the route that replaced the
    # board-14 page) lead; the panel's own settings pages follow.
    assert group_pages(GROUP_ATUR) == ["r_atur", "r_security",
                                       "access", "plugins", "health",
                                       "brand", "installer"]


def test_no_page_appears_in_two_groups():
    seen = []
    for _group, pages in grouped_pages():
        seen.extend(pages)
    assert len(seen) == len(set(seen))


def test_grouped_pages_covers_every_registry_page_and_route_once():
    covered = [key for _group, pages in grouped_pages() for key in pages]
    expected = sorted([row[0] for row in PAGES] + [row[0] for row in ROUTES])
    assert sorted(covered) == expected


def test_routes_are_not_pages_and_pages_are_not_routes():
    for row in ROUTES:
        assert row[0] not in PAGE_GROUP, f"{row[0]} is both route and page"
    for row in PAGES:
        assert not is_route(row[0]), f"{row[0]} is both page and route"


def test_every_route_targets_a_generation_2_desktop_page():
    # The exact desktop pages `open_desktop` accepts (desktop_navigation's
    # `self.pages` dict). A route to a key outside this set would open a
    # menu row that leads nowhere. Hologram is deliberately absent: the
    # parser refuses the name, so the menu must not promise it.
    desktop_pages = {"dashboard", "beranda", "fokus", "atur", "briefing",
                     "perangkat", "kendali", "dikte", "gestur", "hologram",
                     "modules", "history", "memory", "security", "routines",
                     "tools", "settings", "welcome"}
    for row in ROUTES:
        assert route_target(row[0]) == row[4]
        assert row[4] in desktop_pages, f"{row[0]} targets unknown {row[4]!r}"
    assert {"r_briefing", "r_kendali", "r_dikte", "r_perangkat", "r_beranda",
            "r_fokus", "r_gestur", "r_atur", "r_security"} == set(ROUTE_TARGET)
    assert route_target("memory") == ""      # a page row is not a route
    assert route_target("nope") == ""
    assert is_route("r_gestur") and not is_route("gestur")


def test_every_route_carries_a_label_and_the_artboard_number():
    for row in ROUTES:
        assert "ui.page.route." in ROUTE_LABEL[row[0]]
        assert 1 <= ROUTE_BOARD[row[0]] <= 12


def test_hologram_has_no_route():
    assert "r_hologram" not in ROUTE_TARGET
    assert all(row[4] != "hologram" for row in ROUTES)


def test_grouped_pages_is_in_the_documented_group_order():
    order = [group for group, _ in grouped_pages()]
    assert order == [GROUP_INGAT, GROUP_KENALI, GROUP_ATUR]


def test_page_group_maps_each_page_to_its_group():
    for row in PAGES:
        assert PAGE_GROUP[row[0]] == row[4]


def test_unknown_group_returns_an_empty_list():
    assert group_pages("nope") == []
