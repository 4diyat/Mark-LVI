"""Desktop routines: explicit scheduling on the existing local store."""
import threading
from uuid import uuid4

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QVBoxLayout, QWidget)

from ui.hud_icons import icon
from ui.hud_pages import heading, tr
from ui.qt_thread import run_on_qt_thread
from ui.tray_panel_model import _t


def schedule_text(schedule):
    from core.routines import validate_schedule
    if validate_schedule(schedule):
        return tr('Jadwal tidak valid', 'Invalid schedule')
    names = ([tr('Sen', 'Mon'), tr('Sel', 'Tue'), tr('Rab', 'Wed'), tr('Kam', 'Thu'),
              tr('Jum', 'Fri'), tr('Sab', 'Sat'), tr('Min', 'Sun')])
    days = ', '.join(names[day] for day in schedule.days) if schedule.days else tr('Setiap hari', 'Every day')
    return f'{days} · {schedule.time} ' + tr('(waktu lokal)', '(local time)')


class RoutineCard(QFrame):
    def __init__(self, page, routine):
        super().__init__()
        self.routine = routine
        self.setObjectName('routineCard')
        box = QHBoxLayout(self); box.setContentsMargins(18, 15, 18, 15); box.setSpacing(14)
        glyph = QLabel(); glyph.setObjectName('workspaceIcon'); glyph.setFixedSize(44, 44)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph.setPixmap(icon('calendar', '#72c0ff', 23).pixmap(QSize(23, 23))); box.addWidget(glyph)
        info = QVBoxLayout(); info.setSpacing(5)
        title = heading(routine.name or tr('Tanpa nama', 'Untitled'), 'desktopCardTitle')
        title.setWordWrap(True); info.addWidget(title)
        command = heading(routine.payload, 'desktopMuted'); command.setWordWrap(True); info.addWidget(command)
        timing = heading(schedule_text(routine.schedule), 'routineTime'); timing.setWordWrap(True); info.addWidget(timing)
        state = heading(tr('Aktif', 'Enabled') if routine.enabled else tr('Dijeda', 'Paused'), 'desktopHint')
        info.addWidget(state)
        box.addLayout(info, 1)
        buttons = QVBoxLayout()
        self.toggle = QPushButton(tr('Jeda', 'Pause') if routine.enabled else tr('Aktifkan', 'Enable'))
        self.toggle.setObjectName('workspaceButton')
        self.toggle.setAccessibleName((tr('Jeda: ', 'Pause: ') if routine.enabled else tr('Aktifkan: ', 'Enable: ')) + routine.name)
        self.toggle.clicked.connect(lambda: page.change_enabled(routine))
        buttons.addWidget(self.toggle)
        self.delete = QPushButton(tr('Hapus', 'Delete')); self.delete.setObjectName('danger')
        self.delete.setAccessibleName(tr('Hapus: ', 'Delete: ') + routine.name)
        self.delete.clicked.connect(lambda: page.confirm_delete(routine))
        buttons.addWidget(self.delete)
        box.addLayout(buttons)


class RoutinesPage(QWidget):
    def __init__(self, parent):
        super().__init__()
        self.setObjectName('desktopPage')
        self.dialog_parent = parent
        self.owner = threading.get_ident()
        self.loading = self.busy = self.reload_requested = False
        self.rows = None
        self.cards = []
        self._build()

    def _build(self):
        # R11: three-band frame — the title and the refresh stay fixed; the
        # schedule list, pagination, and the builder form scroll.
        from ui.components import desktop_frame, desktop_head
        head = desktop_head()
        title_box = QVBoxLayout()
        title_box.addWidget(heading(tr('Rutinitas', 'Routines'), 'desktopHeading'))
        subtitle = heading(tr('Jadwalkan perintah untuk sesi asisten.', 'Schedule commands for the assistant session.'), 'desktopMuted')
        subtitle.setWordWrap(True)
        title_box.addWidget(subtitle)
        head.addLayout(title_box)
        self.refresh_button = QPushButton(tr('Muat ulang', 'Refresh'))
        self.refresh_button.setObjectName('workspaceButton')
        self.refresh_button.clicked.connect(self.refresh)
        head.addWidget(self.refresh_button)
        body = QVBoxLayout()
        body.setSpacing(14)
        explain = heading(tr('Jadwal dibaca dari frasa sederhana (contoh: setiap hari jam 07 atau setiap Senin jam 19:30). Frasa yang tidak bisa dibaca ditolak, tidak ditebak. Jika waktunya sudah lewat saat sesi tersambung, perintah dapat segera dikirim. Kegagalan tidak dicoba lagi hari itu; jeda tidak membatalkan perintah yang sudah mulai diproses.',
                             'Schedules are read from a short phrase (e.g. every day at 07 or every Monday at 19:30). A phrase that cannot be read is refused, not guessed. If the time has passed when a session connects, the command may be sent immediately. Failures are not retried that day; pausing cannot cancel a command already being processed.'), 'desktopHint')
        explain.setWordWrap(True)
        body.addWidget(explain)
        self.status = heading('', 'workspaceStatus')
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        self.operation_status = heading('', 'workspaceStatus')
        self.operation_status.setWordWrap(True)
        body.addWidget(self.operation_status)
        self.status.hide()
        self.operation_status.hide()
        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(10)
        body.addLayout(self.list_layout)
        form = QFrame()
        form.setObjectName('routineBuilder')
        builder = QVBoxLayout(form)
        builder.setContentsMargins(20, 18, 20, 18)
        builder.setSpacing(9)
        builder.addWidget(heading(tr('Buat rutinitas', 'Create a routine'), 'desktopSubheading'))
        info = heading(tr('Perintah dikirim ke model sebagai pesan pengguna; hasilnya tidak dijamin. Konfirmasi dapat tetap diperlukan untuk tindakan berisiko.',
                          'The command is sent to the model as a user message; results are not guaranteed. Risky actions may still require confirmation.'), 'desktopMuted')
        info.setWordWrap(True)
        builder.addWidget(info)
        fields = QHBoxLayout()
        self.schedule_field = QLineEdit()
        self.schedule_field.setObjectName('routineInput')
        self.schedule_field.setPlaceholderText(tr('Jadwal: setiap hari jam 07', 'Schedule: every day at 07'))
        self.schedule_field.setAccessibleName(tr('Jadwal rutinitas', 'Routine schedule'))
        self.schedule_field.setMaxLength(80)
        self.schedule_field.setMaximumWidth(240)
        self.schedule_field.textChanged.connect(self._update_preview)
        fields.addWidget(self.schedule_field)
        self.command_field = QLineEdit()
        self.command_field.setObjectName('routineInput')
        self.command_field.setPlaceholderText(tr('Perintah untuk asisten', 'Command for the assistant'))
        self.command_field.setAccessibleName(tr('Perintah untuk asisten', 'Command for the assistant'))
        self.command_field.textChanged.connect(self._update_preview)
        fields.addWidget(self.command_field, 1)
        builder.addLayout(fields)
        self.preview_label = heading('', 'routineTime')
        self.preview_label.setWordWrap(True)
        builder.addWidget(self.preview_label)
        self.create_button = QPushButton(tr('Buat rutinitas', 'Create routine'))
        self.create_button.setObjectName('workspaceButton')
        self.create_button.clicked.connect(self.confirm_create)
        builder.addWidget(self.create_button, 0, Qt.AlignmentFlag.AlignLeft)
        body.addWidget(form)
        suggestions = QFrame()
        suggestions.setObjectName('routineBuilder')
        sb = QVBoxLayout(suggestions)
        sb.setContentsMargins(20, 18, 20, 18)
        sb.addWidget(heading(tr('Saran proaktif', 'Proactive suggestions'), 'desktopSubheading'))
        note = heading(tr('Saran berdasarkan kebiasaan belum tersedia di halaman ini. Tidak ada saran atau aktivitas yang direkayasa.',
                          'Habit-based suggestions are not available on this page. No suggestions or activity are fabricated.'), 'desktopMuted')
        note.setWordWrap(True)
        sb.addWidget(note)
        body.addWidget(suggestions)
        desktop_frame(self, head=head, body=body)
        self.render()

    def _set_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def _set_operation(self, text):
        self.operation_status.setText(text)
        self.operation_status.setVisible(bool(text))

    def refresh(self):
        if self.loading or self.busy:
            self.reload_requested = True
            return
        self.loading = True
        self._controls()
        self._set_status(tr('Memuat rutinitas…', 'Loading routines…'))
        def work():
            try:
                from memory.routine_store import default_store
                rows, error = default_store().all(), None
            except Exception as exc:  # noqa: BLE001
                rows, error = None, f'{type(exc).__name__}: {exc}'
            run_on_qt_thread(self.owner, lambda: self._loaded(rows, error))
        try:
            threading.Thread(target=work, name='desktop-routines-read', daemon=True).start()
        except RuntimeError as exc:
            self._loaded(None, str(exc))

    def _loaded(self, rows, error):
        self.loading = False; self.rows = rows
        if error:
            print(f'[JARVIS] Routine store unavailable: {error}')
            self._set_status(tr('Rutinitas tidak dapat dibaca; perubahan dinonaktifkan.',
                                   'Routines could not be read; changes are disabled.'))
        else:
            self._set_status(tr('Belum ada rutinitas.', 'No routines yet.') if not rows else '')
        self.render(); self._controls()
        if self.reload_requested:
            self.reload_requested = False; self.refresh()

    def _controls(self):
        idle = not self.loading and not self.busy
        self.refresh_button.setEnabled(idle)
        self.create_button.setEnabled(idle and self.rows is not None)
        for card in self.cards:
            card.toggle.setEnabled(idle); card.delete.setEnabled(idle)

    def render(self):
        while self.list_layout.count():
            widget = self.list_layout.takeAt(0).widget()
            if widget:
                widget.deleteLater()
        self.cards = []
        if self.rows is not None:
            for row in self.rows:
                card = RoutineCard(self, row); self.cards.append(card)
                self.list_layout.addWidget(card)
        self._controls()

    def _update_preview(self):
        """The composed preview R14 requires: what would be saved, before save.

        Shows the parsed schedule and the command, or an honest refusal when
        the schedule phrase cannot be read. The save confirms this exact
        composition, so the preview and the stored routine cannot disagree.
        """
        from core.routines import parse_schedule, validate_schedule
        phrase = self.schedule_field.text().strip()
        command = self.command_field.text().strip()
        if not phrase:
            self.preview_label.setText('')
            return
        schedule = parse_schedule(phrase)
        if validate_schedule(schedule):
            self.preview_label.setText(tr('Jadwal tidak valid: masukkan frasa seperti "setiap hari jam 07".',
                                          'Invalid schedule: enter a phrase like "every day at 07".'))
            return
        parts = [schedule_text(schedule)]
        if command:
            parts.append(command)
        self.preview_label.setText(' · '.join(parts))

    def _ask(self, title, message, yes):
        dialog = QMessageBox(self.dialog_parent); dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setTextFormat(Qt.TextFormat.PlainText); dialog.setWindowTitle(title); dialog.setText(message)
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        dialog.button(QMessageBox.StandardButton.Yes).setText(yes)
        dialog.button(QMessageBox.StandardButton.No).setText(tr('Batal', 'Cancel'))
        dialog.setDefaultButton(QMessageBox.StandardButton.No)
        return dialog.exec() == QMessageBox.StandardButton.Yes

    def confirm_create(self):
        if self.loading or self.busy or self.rows is None:
            return
        phrase = self.schedule_field.text().strip(); command = self.command_field.text().strip()
        if not phrase or not command:
            self._set_status(tr('Isi jadwal dan perintah.', 'Enter a schedule and a command.'))
            return
        try:
            from core.routines import parse_schedule_or_raise
            schedule = parse_schedule_or_raise(phrase)
        except ValueError:
            self._set_status(tr('Jadwal tidak valid: masukkan frasa seperti "setiap hari jam 07".',
                                'Invalid schedule: enter a phrase like "every day at 07".'))
            return
        message = tr(f'Buat rutinitas ini?\n\n{schedule_text(schedule)}\n{command}\n\nJika waktu telah lewat, perintah dapat segera dikirim saat sesi tersambung.',
                     f'Create this routine?\n\n{schedule_text(schedule)}\n{command}\n\nIf the time has passed, the command may be sent immediately when a session connects.')
        if not self._ask(tr('Buat rutinitas?', 'Create routine?'), message, tr('Buat', 'Create')):
            return
        from core.routines import Routine
        routine = Routine(uuid4().hex, command[:60], schedule, command, True)
        def work(store):
            if store.add(routine) != routine:
                raise RuntimeError('Duplicate id')
            return True
        self._start_write(work, 'create', (phrase, command))

    def change_enabled(self, routine):
        if self.loading or self.busy or self.rows is None:
            return
        enable = not routine.enabled
        if enable:
            from core.routines import validate_schedule
            if validate_schedule(routine.schedule) or not routine.payload.strip():
                self._set_operation(tr('Jadwal atau perintah tidak valid; rutinitas tidak dapat diaktifkan.', 'Invalid schedule or command; routine cannot be enabled.'))
                return
            message = tr(f'Aktifkan rutinitas ini? Jika waktunya sudah lewat, perintah dapat segera dikirim.\n\n{schedule_text(routine.schedule)}\n{routine.payload}',
                         f'Enable this routine? If its time has passed, the command may be sent immediately.\n\n{schedule_text(routine.schedule)}\n{routine.payload}')
            if not self._ask(tr('Aktifkan rutinitas?', 'Enable routine?'), message, tr('Aktifkan', 'Enable')):
                return
        self._start_write(lambda store: bool(store.set_enabled_if_unchanged(routine, enable)), 'toggle')

    def confirm_delete(self, routine):
        if self.loading or self.busy or self.rows is None:
            return
        message = tr(f'Hapus rutinitas ini?\n\n{routine.name}\n{schedule_text(routine.schedule)}\n{routine.payload}',
                     f'Delete this routine?\n\n{routine.name}\n{schedule_text(routine.schedule)}\n{routine.payload}')
        if self._ask(tr('Hapus rutinitas?', 'Delete routine?'), message, tr('Hapus', 'Delete')):
            self._start_write(lambda store: store.remove_if_unchanged(routine), 'delete')

    def _start_write(self, action, kind, fields=None):
        if self.loading or self.busy:
            return
        self.busy = True; self._controls()
        self._set_status(tr('Menyimpan…', 'Saving…'))
        def work():
            try:
                from memory.routine_store import default_store
                ok, error = action(default_store()), None
            except Exception as exc:  # noqa: BLE001
                ok, error = False, f'{type(exc).__name__}: {exc}'
            run_on_qt_thread(self.owner, lambda: self._written(kind, fields, ok, error))
        try:
            threading.Thread(target=work, name='desktop-routines-write', daemon=True).start()
        except RuntimeError as exc:
            self._written(kind, fields, False, str(exc))

    def _written(self, kind, fields, ok, error):
        self.busy = False
        if error:
            print(f'[JARVIS] Routine write failed: {error}')
            message = tr('Perubahan gagal disimpan; periksa data dan muat ulang.', 'Could not save the change; check the data and refresh.')
        elif not ok:
            message = tr('Rutinitas berubah atau sudah tidak ada; tidak ada perubahan.', 'Routine changed or no longer exists; no change was made.')
        else:
            message = tr('Perubahan tersimpan.', 'Change saved.')
            if kind == 'create' and fields == (self.schedule_field.text().strip(), self.command_field.text().strip()):
                self.schedule_field.clear(); self.command_field.clear()
        # Refresh from disk, retaining a truthful operation result even if that read fails.
        self.reload_requested = False
        self.refresh()
        self._set_operation(message)
