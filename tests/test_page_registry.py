"""The page registry's group column (R3).

The groups are not a second list — they are a column on each registry row,
derived from the one list. These tests pin the structure: every page in
exactly one group, the groups in the documented order, and the grouped view
the more page renders.
"""
from ui.page_registry import (GROUPS, GROUP_ATUR, GROUP_INGAT, GROUP_KENALI,
                              PAGES, PAGE_GROUP, group_pages, grouped_pages)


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
    # The remember/do group is the one the mockup names first.
    assert ingat == ["memory", "memory_one", "routines", "tools", "help"]


def test_the_recognise_group_holds_gestures_hand_status_and_consent():
    assert group_pages(GROUP_KENALI) == ["gestures", "hand", "consent"]


def test_the_configure_group_holds_the_settings():
    atur = group_pages(GROUP_ATUR)
    assert atur == ["security", "access", "plugins", "health", "brand", "installer"]


def test_no_page_appears_in_two_groups():
    seen = []
    for _group, pages in grouped_pages():
        seen.extend(pages)
    assert len(seen) == len(set(seen))


def test_grouped_pages_covers_every_registry_page_once():
    covered = [key for _group, pages in grouped_pages() for key in pages]
    assert sorted(covered) == sorted(row[0] for row in PAGES)


def test_grouped_pages_is_in_the_documented_group_order():
    order = [group for group, _ in grouped_pages()]
    assert order == [GROUP_INGAT, GROUP_KENALI, GROUP_ATUR]


def test_page_group_maps_each_page_to_its_group():
    for row in PAGES:
        assert PAGE_GROUP[row[0]] == row[4]


def test_unknown_group_returns_an_empty_list():
    assert group_pages("nope") == []
