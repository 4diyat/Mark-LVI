"""Memory page: the existing store and guarded single-entry deletion."""
import threading

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.detail_route import open_memory_detail
from ui.hud_icons import icon
from ui.hud_pages import heading, tr
from ui.tray_panel_model import _t
from ui import tokens


class MemoryCard(QFrame):
    def __init__(self, workspace, entry):
        super().__init__()
        self.workspace = workspace
        # `entry` is the shared `MemoryEntry` model (R1); `row` is its dict
        # form, kept for the forget/expand paths that compare by identity.
        self.entry = entry
        self.row = entry.row
        self.setObjectName('memoryCard')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        top = QHBoxLayout()
        kind = str(entry.category or '')
        symbols = {'identity': 'circle-dot', 'preferences': 'sparkles', 'projects': 'layout-grid',
                   'relationships': 'message-circle', 'wishes': 'zap', 'notes': 'file-text'}
        glyph = QLabel()
        glyph.setObjectName('workspaceIcon')
        glyph.setFixedSize(44, 44)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph.setPixmap(icon(symbols.get(kind, 'brain'), '#73c1ff', 23).pixmap(QSize(23, 23)))
        top.addWidget(glyph)
        names = {'identity': tr('Identitas', 'Identity'), 'preferences': tr('Preferensi', 'Preferences'),
                 'projects': tr('Proyek', 'Projects'), 'relationships': tr('Hubungan', 'Relationships'),
                 'wishes': tr('Keinginan', 'Wishes'), 'notes': tr('Catatan', 'Notes')}
        category = QLabel(names.get(kind, kind))
        category.setObjectName('memoryCategory')
        category.setTextFormat(Qt.TextFormat.PlainText)
        top.addWidget(category)
        self.value = QLabel(str(entry.value or ''))
        self.value.setTextFormat(Qt.TextFormat.PlainText)
        self.value.setWordWrap(True)
        self.value.setObjectName('memoryValue')
        top.addWidget(self.value, 1)
        date = QLabel(str(entry.updated or _t('ui.workspace.unknown')))
        date.setObjectName('muted')
        date.setTextFormat(Qt.TextFormat.PlainText)
        top.addWidget(date)
        self.expand = QPushButton()
        self.expand.setIcon(icon('chevron-down', '#a8d9ff', 20))
        self.expand.setIconSize(QSize(20, 20))
        self.expand.setObjectName('expand')
        self.expand.setAccessibleName(_t('ui.workspace.expand', field_name=str(entry.key or '')))
        self.expand.clicked.connect(self.toggle)
        top.addWidget(self.expand)
        layout.addLayout(top)
        self.details = QLabel('')
        self.details.setObjectName('memoryDetails')
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        # R13: the detail shows ONLY what the store records. Source and
        # confidence are not kept anywhere, so their rows are NOT drawn — a
        # "Sumber: —" line would fabricate a field the store does not have.
        self.details.setText(_t('ui.workspace.memory_details',
                                field_name=str(entry.key or ''),
                                value=str(entry.value or ''),
                                updated=str(entry.updated or _t('ui.workspace.unknown'))))
        self.details.hide()
        layout.addWidget(self.details)
        self.delete = QPushButton(_t('ui.workspace.forget_one'))
        self.delete.setObjectName('danger')
        self.delete.setAccessibleName(_t('ui.workspace.forget_named', field_name=str(entry.key or '')))
        self.delete.clicked.connect(lambda: workspace.confirm_forget(self.row))
        self.delete.hide()
        layout.addWidget(self.delete, 0, Qt.AlignmentFlag.AlignLeft)

    def toggle(self):
        # Opening a detail goes through the canonical route (R2) — the same
        # `open_memory_detail` the panel calls, so both surfaces end on the
        # same `MemoryTarget`. Collapsing stays local: there is no route to
        # take back, the card just closes.
        if self.details.isHidden():
            return open_memory_detail(self.row, self.workspace.expand_memory)
        self._collapse()
        return False

    def open_details(self) -> bool:
        """Open this card's details. Returns True if it was closed and opened.

        NAMED FOR THE ACTION, NOT THE WIDGET: the card's button is
        `self.expand`, so a method of the same name would shadow it and
        `card.expand.click()` — the real control — would call a method.
        The workspace's expand_memory routes through `open_details`.
        """
        if self.details.isHidden():
            self.details.setVisible(True)
            self.delete.setVisible(True)
            self.expand.setIcon(icon('chevron-up', '#a8d9ff', 20))
            return True
        return False

    def _collapse(self) -> None:
        self.details.setVisible(False)
        self.delete.setVisible(False)
        self.expand.setIcon(icon('chevron-down', '#a8d9ff', 20))


class MemoryPage(QWidget):
    def __init__(self, dialog_parent):
        super().__init__()
        self.setObjectName('desktopPage')
        self.dialog_parent = dialog_parent
        self.owner = threading.get_ident()
        self._loading = self._reload = self._busy = False
        self.memory_cards = []
        # R11: the three-band frame — the title and the action buttons stay put
        # while the list scrolls. `desktop_frame` owns the `QScrollArea`; the
        # page is the widget the navigation stack holds.
        from ui.components import desktop_frame, desktop_head
        self.memory_count = heading(_t('ui.workspace.unknown'), 'workspaceCount')
        header = desktop_head(heading(_t('ui.workspace.memory_title'), 'desktopHeading'))
        header.addWidget(self.memory_count)
        self.refresh_button = QPushButton(_t('ui.workspace.refresh'))
        self.refresh_button.setObjectName('workspaceButton')
        self.refresh_button.clicked.connect(self.refresh)
        header.addWidget(self.refresh_button)
        body = QVBoxLayout()
        body.setSpacing(tokens.S3)
        description = heading(_t('ui.workspace.memory_description'), 'desktopMuted')
        description.setWordWrap(True)
        body.addWidget(description)
        self.status = heading('', 'workspaceStatus')
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(tokens.S3)
        body.addLayout(self.list_layout)
        actions = QHBoxLayout()
        self.add_button = QPushButton(_t('ui.workspace.memory_add'))
        self.add_button.setObjectName('workspaceButton')
        self.add_button.clicked.connect(self.confirm_add)
        actions.addWidget(self.add_button)
        actions.addStretch()
        self.clear_button = QPushButton(_t('ui.workspace.clear_all'))
        self.clear_button.setObjectName('danger')
        self.clear_button.clicked.connect(self.confirm_clear_all)
        actions.addWidget(self.clear_button)
        desktop_frame(self, head=header, body=body, actions=actions)

    def _clear_rows(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.memory_cards = []

    def refresh(self):
        if self._loading:
            self._reload = True
            return
        if self._busy:
            return
        self._loading = True
        self.refresh_button.setEnabled(False)
        self._clear_rows()
        self.memory_count.setText(_t('ui.workspace.unknown'))
        self.status.setText(_t('ui.workspace.loading'))
        def read():
            try:
                from core.surface_model import load_memory_entries_with_error
                # The ONE load, shared with the panel (R1): the desktop holds the
                # same `MemoryEntry` model, not a second row shape. The
                # error-reporting twin keeps "unreadable" distinct from "empty"
                # — an unreadable store must not be drawn as "0 memories".
                rows, error = load_memory_entries_with_error(strict=True)
            except Exception as exc:  # noqa: BLE001
                rows, error = None, f'{type(exc).__name__}: {exc}'
            from ui.qt_thread import run_on_qt_thread
            run_on_qt_thread(self.owner, lambda: self._finish_read(rows, error))
        try:
            threading.Thread(target=read, name='workspace-memory-read', daemon=True).start()
        except RuntimeError as exc:
            self._finish_read(None, str(exc))

    def _finish_read(self, rows, error):
        self._loading = False
        self.refresh_button.setEnabled(True)
        # THE CLEAR-ALL GUARD, the history page's rule carried over: "Hapus
        # semua" lives only while there is something to clear and no delete
        # is in flight. An empty store has nothing for it to do; a page mid
        # delete must not offer a second destructive action.
        self.clear_button.setEnabled(bool(rows) and not self._busy)
        if error is not None:
            self.memory_count.setText(_t('ui.workspace.unknown'))
            self.status.setText(_t('ui.workspace.memory_unavailable'))
            print(f'[JARVIS] Memory unavailable: {error}')
        else:
            self.memory_count.setText(_t('ui.workspace.memory_count', count=len(rows)))
            self.status.setText(_t('ui.workspace.memory_empty') if not rows else '')
            for entry in rows:
                card = MemoryCard(self, entry)
                self.memory_cards.append(card)
                self.list_layout.addWidget(card)
        self.list_layout.addStretch(1)
        if self._reload:
            self._reload = False
            self.refresh()

    def expand_memory(self, target) -> bool:
        """The desktop's detail container: open the card matching `target`.

        `target` is the canonical `MemoryTarget` from `core.detail_route`; the
        identities are compared by `(category, key)`, never by position. This
        is the desktop half of the shared detail route (R2) — the panel mounts
        the same target with `set_page`, this mounts it by expanding a card.
        """
        category = getattr(target, "category", "")
        key = getattr(target, "key", "")
        for card in self.memory_cards:
            if (str(card.row.get("category") or ""), str(card.row.get("key") or "")) == (category, key):
                return card.open_details()
        return False

    def confirm_forget(self, row):
        if self._busy or self._loading:
            return
        from ui.desktop_confirm import confirm_twice
        key = str(row.get('key') or '')
        if not confirm_twice(
                self.dialog_parent, _t('ui.workspace.forget_title'),
                _t('ui.workspace.forget_confirm', field_name=key),
                tr('Konfirmasi terakhir', 'Final confirmation'),
                tr('Hapus memori ini sekarang? Tindakan ini tidak dapat diurungkan.\n',
                   'Delete this memory now? This cannot be undone.\n') + key,
                tr('Lupakan', 'Forget'), tr('Batal', 'Cancel')):
            return
        self._busy = True
        self.refresh_button.setEnabled(False)
        for card in self.memory_cards:
            card.delete.setEnabled(False)
        self.status.setText(_t('ui.workspace.forgetting'))
        def remove():
            try:
                from core.surface_model import forget_memory_entry
                # The ONE delete, shared with the panel (R1): the safe path that
                # refuses a fact whose value changed since it was read.
                result, error = forget_memory_entry(row), None
            except Exception as exc:  # noqa: BLE001
                result, error = False, f'{type(exc).__name__}: {exc}'
            from ui.qt_thread import run_on_qt_thread
            run_on_qt_thread(self.owner, lambda: self._finish_forget(result, error))
        try:
            threading.Thread(target=remove, name='workspace-memory-forget', daemon=True).start()
        except RuntimeError as exc:
            self._finish_forget(False, str(exc))

    def _finish_forget(self, result, error):
        self._busy = False
        self.refresh_button.setEnabled(True)
        for card in self.memory_cards:
            card.delete.setEnabled(True)
        if error:
            self.status.setText(_t('ui.workspace.forget_failed'))
            print(f'[JARVIS] Memory deletion failed: {error}')
        elif not result:
            # REFUSED, not failed: the fact changed since it was read. The
            # store is unchanged, so the clear-all guard is what the shown
            # cards say it is; a successful delete re-reads instead.
            self.clear_button.setEnabled(bool(self.memory_cards))
            self.status.setText(_t('ui.workspace.memory_changed'))
        else:
            self.refresh()

    def confirm_add(self):
        """R13's "Tambah memori": record one fact through the shared add.

        The dialog asks for category, key and value; the write goes through
        `remember_memory`, the ONE add both surfaces share, so the desktop
        cannot invent a second shape of "a new memory" (R1).
        """
        if self._busy or self._loading:
            return
        from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit

        dialog = QDialog(self.dialog_parent)
        dialog.setWindowTitle(_t('ui.workspace.memory_add_title'))
        form = QFormLayout(dialog)
        category = QLineEdit("notes")
        category.setObjectName('routineInput')
        category.setMaxLength(40)
        key = QLineEdit()
        key.setObjectName('routineInput')
        key.setMaxLength(80)
        value = QLineEdit()
        value.setObjectName('routineInput')
        value.setMaxLength(500)
        form.addRow(_t('ui.workspace.memory_add_category'), category)
        form.addRow(_t('ui.workspace.memory_add_key'), key)
        form.addRow(_t('ui.workspace.memory_add_value'), value)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr('Simpan', 'Save'))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr('Batal', 'Cancel'))
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        cat = category.text().strip() or "notes"
        k = key.text().strip()
        val = value.text().strip()
        if not k or not val:
            self.status.setText(_t('ui.workspace.memory_add_blank'))
            return
        self._busy = True
        self.refresh_button.setEnabled(False)
        self.status.setText(tr('Menyimpan…', 'Saving…'))
        def write():
            try:
                from core.surface_model import remember_memory

                result, error = remember_memory(cat, k, val), None
            except Exception as exc:  # noqa: BLE001
                result, error = False, f'{type(exc).__name__}: {exc}'
            from ui.qt_thread import run_on_qt_thread
            run_on_qt_thread(self.owner, lambda: self._finish_add(result, error))
        try:
            threading.Thread(target=write, name='workspace-memory-add', daemon=True).start()
        except RuntimeError as exc:
            self._finish_add(False, str(exc))

    def _finish_add(self, result, error):
        self._busy = False
        self.refresh_button.setEnabled(True)
        if error:
            self.status.setText(_t('ui.workspace.memory_add_failed', error=error))
            print(f'[JARVIS] Memory add failed: {error}')
        elif not result:
            self.status.setText(_t('ui.workspace.memory_add_failed',
                                   error=_t('ui.workspace.memory_add_blank')))
        else:
            self.status.setText(_t('ui.workspace.memory_added'))
            self.refresh()

    def confirm_clear_all(self):
        """R13's "Hapus semua": wipe the store behind a two-step confirm.

        The confirmation is two explicit dialogs, default Cancel (R13: a
        destructive action must not run on one click or one Enter). The wipe
        itself goes through `clear_memory_entries`, the ONE clear-all, so the
        panel and the desktop report the same honest count.
        """
        if self._busy or self._loading:
            return
        rows = self.memory_cards
        if not rows:
            self.status.setText(_t('ui.workspace.memory_empty'))
            return
        from ui.desktop_confirm import confirm_twice
        if not confirm_twice(
                self.dialog_parent, _t('ui.workspace.clear_title'),
                _t('ui.workspace.clear_confirm'),
                _t('ui.workspace.clear_final_title'),
                _t('ui.workspace.clear_confirm'),
                tr('Hapus semua', 'Delete all'), tr('Batal', 'Cancel')):
            return
        self._busy = True
        self.refresh_button.setEnabled(False)
        self.clear_button.setEnabled(False)
        for card in self.memory_cards:
            card.delete.setEnabled(False)
        self.status.setText(tr('Menghapus…', 'Deleting…'))
        def wipe():
            try:
                from core.surface_model import clear_memory_entries

                forgotten, total = clear_memory_entries()
                error = None
            except Exception as exc:  # noqa: BLE001
                forgotten, total, error = 0, 0, f'{type(exc).__name__}: {exc}'
            from ui.qt_thread import run_on_qt_thread
            run_on_qt_thread(self.owner, lambda: self._finish_clear(forgotten, total, error))
        try:
            threading.Thread(target=wipe, name='workspace-memory-clear', daemon=True).start()
        except RuntimeError as exc:
            self._finish_clear(0, 0, str(exc))

    def _finish_clear(self, forgotten, total, error):
        self._busy = False
        self.refresh_button.setEnabled(True)
        for card in self.memory_cards:
            card.delete.setEnabled(True)
        if error:
            self.status.setText(_t('ui.workspace.forget_failed'))
            print(f'[JARVIS] Memory clear failed: {error}')
        else:
            self.status.setText(_t('ui.workspace.clear_done',
                                   forgotten=forgotten, total=total))
            self.refresh()
