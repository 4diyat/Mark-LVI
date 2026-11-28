"""The memory surface actions (R13): add one fact, clear all of them.

These are the ONE add and the ONE clear behind both the tray panel's
"Tambah memori" / "Hapus semua" pills and the desktop page's same-named
buttons. The writes go through `core.surface_model.remember_memory` and
`core.surface_model.clear_memory_entries`, so a memory added or removed in
either surface is the same store. Split out of `ui/pages_actions.py` (R13)
to keep every `ui/` module under the 600-line ceiling.
"""


def _say(shell, text):
    shell.say(text)


def _ask_text(parent, label, default=""):
    """One prompt. Returns the text, or None when the user cancelled."""
    from PyQt6.QtWidgets import QInputDialog

    text, ok = QInputDialog.getText(
        parent, "Catat memori", label,
        QInputDialog.Option.EditableText, default)
    return text if ok else None


def memory_add(shell) -> bool:
    """Board 9's "Tambah memori": record one fact through the ONE add.

    The panel's pill has no field to read from, so it asks for category,
    key and value through three prompts and writes through
    `remember_memory` (R13), the shared add both surfaces use. A blank
    key or value is refused rather than stored as an empty fact.
    """
    from core.surface_model import remember_memory

    parent = getattr(shell, "_panel", None)
    if parent is None:
        _say(shell, "Memori tidak tersimpan: kunci dan konten harus tidak kosong.")
        return False
    category = _ask_text(parent, "Kategori:", "notes") or "notes"
    key = _ask_text(parent, "Kunci:")
    if not key:
        return False
    value = _ask_text(parent, "Konten:")
    if not value:
        return False
    if not remember_memory(str(category).strip() or "notes",
                          str(key).strip(), str(value).strip()):
        _say(shell, "Memori tidak tersimpan: kunci dan konten harus tidak kosong.")
        return False
    _say(shell, "Memori tersimpan.")
    return True


def memory_clear(shell) -> bool:
    """Board 9's "Hapus semua": every remembered fact, through the ONE clear.

    The wipe goes through `clear_memory_entries` (R13), which forgets each
    fact through the same safe path a single delete uses and reports an
    honest `(forgotten, total)`. A clear that lost some facts is not
    reported as a clean wipe.
    """
    from core.surface_model import clear_memory_entries

    forgotten, total = clear_memory_entries()
    if total == 0:
        _say(shell, "Tidak ada memori untuk dihapus.")
        return False
    _say(shell, f"{forgotten} dari {total} memori dihapus.")
    return forgotten == total
