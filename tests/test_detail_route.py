"""The canonical detail route, as pure policy.

`core.detail_route` is the one answer to "which memory, and how do I open
it?" (R2). The tray panel and the desktop workspace both call it, so opening
the same memory from either surface must resolve to the SAME `MemoryTarget`.

WHAT THIS TEST DOES NOT COVER
    The widget that actually opens the page. This checks that a row resolves to
    a canonical target and that the route agrees across surfaces; that the
    panel's card click and the desktop's inline expand both drive this route and
    show the right page is the surface tests' job.
"""
import pytest

from core.detail_route import MemoryTarget, open_memory_detail, resolve_memory


ROW = {"category": "projects", "key": "second", "value": "b", "updated": ""}


def test_a_row_resolves_to_the_canonical_identity():
    target = resolve_memory(ROW)
    assert target == MemoryTarget("projects", "second")
    assert target.identity == ("projects", "second")
    assert target.is_openable


def test_a_bare_pair_resolves_the_same_way():
    # The panel's view state stores a `(category, key)` pair; it must resolve
    # to the same model as the desktop's row dict.
    assert resolve_memory(("projects", "second")) == resolve_memory(ROW)


def test_a_target_passes_through_unchanged():
    target = MemoryTarget("notes", "first")
    assert resolve_memory(target) is target


def test_identity_is_by_category_and_key_not_position():
    # Two rows at different positions, same identity, same target.
    a = {"category": "projects", "key": "second"}
    b = {"category": "projects", "key": "second"}
    assert resolve_memory(a) == resolve_memory(b)


def test_a_missing_key_is_not_openable():
    target = resolve_memory({"category": "projects", "key": ""})
    assert not target.is_openable
    assert not target.key


def test_an_unrecognised_row_resolves_to_an_empty_target():
    target = resolve_memory(42)
    assert target == MemoryTarget("", "")
    assert not target.is_openable


def test_the_route_calls_the_mount_with_the_resolved_target():
    seen = {}

    def mount(target):
        seen["target"] = target
        return True

    assert open_memory_detail(ROW, mount) is True
    assert seen["target"] == MemoryTarget("projects", "second")


def test_the_route_refuses_to_mount_an_unopenable_memory():
    called = []

    def mount(target):
        called.append(target)
        return True

    assert open_memory_detail({"category": "projects", "key": ""}, mount) is False
    assert called == []


def test_the_route_reflects_the_mount_result():
    assert open_memory_detail(ROW, lambda target: False) is False
    assert open_memory_detail(ROW, lambda target: True) is True


def test_both_surfaces_end_on_the_same_model():
    # The R2 claim itself: whatever shape each surface holds, opening the same
    # memory from either surface resolves to one equal target.
    panel_row = ROW                      # the panel's list row
    desktop_row = dict(ROW)             # the desktop card's row
    panel_pair = ("projects", "second")  # the panel's view-state pair

    panel_target = open_memory_detail(panel_row, lambda t: True) and resolve_memory(panel_row)
    desktop_target = resolve_memory(desktop_row)
    state_target = resolve_memory(panel_pair)

    assert panel_target == desktop_target == state_target
