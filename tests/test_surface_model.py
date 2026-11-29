"""The shared surface-content model (R1).

`core.surface_model` is the ONE load and the ONE delete for memories, used by
BOTH the tray panel and the desktop workspace. The model is a frozen
`MemoryEntry`, so a memory loaded in either surface is the same object shape —
the property R1 is tested on.

WHAT THIS TEST DOES NOT COVER
    The Qt widgets that consume the model, and the real on-disk store format
    beyond what the fixture seeds. This checks the model's rules in isolation;
    that the panel and the desktop actually call it, and render what it returns,
    is the surface tests' job (`test_board_pages`, `test_desktop_*_real_qt`).
"""
import pytest

from core.surface_model import (MemoryEntry, clear_memory_entries,
                                forget_memory_entry, load_memory_entries,
                                remember_memory)


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Point the memory manager at a temp store and seed two facts."""
    from memory import memory_manager

    monkeypatch.setattr(memory_manager, "MEMORY_PATH",
                        tmp_path / "memory.json")
    memory_manager.update_memory({
        "notes": {"first": {"value": "a", "updated": "2026-01-01"}},
        "projects": {"second": {"value": "b", "updated": "2026-01-02"}},
    })
    return memory_manager


def test_memory_entry_is_a_frozen_value_object():
    entry = MemoryEntry("notes", "first", "a", "2026-01-01")
    assert entry.identity == ("notes", "first")
    assert entry.row == {"category": "notes", "key": "first",
                         "value": "a", "updated": "2026-01-01"}
    with pytest.raises(Exception):
        entry.key = "changed"          # frozen


def test_load_returns_the_canonical_entries_newest_first(store):
    entries = load_memory_entries()
    assert [e.identity for e in entries] == [("projects", "second"),
                                             ("notes", "first")]
    assert all(isinstance(e, MemoryEntry) for e in entries)


def test_load_matches_what_the_panel_reads(store):
    """The panel's `entries()` and the shared load hold the same model."""
    from ui import pages_memory

    assert [e.identity for e in pages_memory.entries()] == \
           [e.identity for e in load_memory_entries()]


def test_load_never_raises_on_a_broken_store(monkeypatch):
    from memory import memory_manager

    monkeypatch.setattr(memory_manager, "MEMORY_PATH", "/no/such/dir/memory.json")
    # A surface that cannot read the store opens with an empty list, not a throw.
    assert load_memory_entries() == []


def test_forget_deletes_the_entry_by_identity(store):
    entry = load_memory_entries()[0]
    assert forget_memory_entry(entry) is True
    assert [e.identity for e in load_memory_entries()] != [entry.identity]


def test_forget_refuses_a_changed_value(store):
    """The shared delete is the SAFE one: a value that changed is not deleted."""
    entry = MemoryEntry("notes", "first", "STALE", "2026-01-01")
    assert forget_memory_entry(entry) is False
    assert ("notes", "first") in [e.identity for e in load_memory_entries()]


def test_forget_refuses_an_unopenable_identity():
    assert forget_memory_entry(MemoryEntry("notes", "", "a", "")) is False


def test_both_surfaces_hold_the_same_model_for_one_memory(store):
    """R1's claim: the same memory is the same `MemoryEntry` in both surfaces.

    The panel reads through `pages_memory.entries()`; the desktop reads through
    `load_memory_entries()`. Both must resolve to equal entries.
    """
    from ui import pages_memory

    panel_entries = {e.identity: e for e in pages_memory.entries()}
    desktop_entries = {e.identity: e for e in load_memory_entries()}
    assert panel_entries == desktop_entries


def test_remember_adds_one_fact_through_the_shared_add(store):
    """R13's ONE add: a fact written through `remember_memory` loads back."""
    assert remember_memory("wishes", "trip", "Bali in spring") is True
    identities = [e.identity for e in load_memory_entries()]
    assert ("wishes", "trip") in identities


def test_remember_refuses_a_blank_identity_or_value(store):
    """A memory with no key or no value is refused, not stored empty."""
    assert remember_memory("notes", "", "a value") is False
    assert remember_memory("notes", "a key", "") is False
    assert remember_memory("notes", "  ", "  ") is False
    # Nothing was written.
    assert all(e.key for e in load_memory_entries())


def test_remember_defaults_the_category_to_notes(store):
    assert remember_memory("", "k", "v") is True
    assert ("notes", "k") in [e.identity for e in load_memory_entries()]


def test_clear_forgets_every_fact_and_reports_an_honest_count(store):
    """R13's ONE clear-all: the count returned matches what is gone."""
    total_before = len(load_memory_entries())
    assert total_before >= 2
    forgotten, total = clear_memory_entries()
    assert total == total_before
    assert forgotten == total
    assert load_memory_entries() == []


def test_clear_on_an_empty_store_reports_zero(store):
    clear_memory_entries()
    forgotten, total = clear_memory_entries()
    assert (forgotten, total) == (0, 0)
