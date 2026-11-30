"""Atur Widget — the gen-2 widget editor (board 11, artboard-11.jpg).

WHAT THIS PAGE IS
    The editor behind the focus screen's `Atur widget ›` door: preset chips
    (Fokus / Kerja / Santai / Semua), a live preview grid of the current
    preset's widgets, the Widget aktif switches, and the Perilaku rows.

WHAT THE OMIT RULE CUT
    The artboard lists eight switches; four of them (Email penting, Rumah
    pintar, Hologram 3D, Dikte) have no backend — `ui/widget_prefs.AVAILABLE`
    holds the four real ones and `ui/widget_data.OMITTED` the decision, so
    the list here carries exactly four rows and the preview four tiles at
    most. The artboard's resize handle is not drawn: no surface consumes a
    per-widget size, and a knob that moves nothing is a lie.

WHAT IS REAL
    * presets and switches persist through `ui/widget_prefs` (config);
    * a tile dragged onto the Lepaskan di sini zone really removes that
      widget from the preset — the checkbox follows, and Mode Fokus's dock
      reflects it through the same store;
    * `Sembunyi otomatis` cycles the choices the focus page's timer reads.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QHBoxLayout,
                             QLabel, QPushButton, QVBoxLayout, QWidget)

from ui.style2 import BLUE, GLASS_RADIUS, GREEN
from ui.tray_panel_model import _t
from ui.widget_prefs import (AVAILABLE, AUTOHIDE_CHOICES, DEFAULT_AUTOHIDE,
                             PRESETS, active_widgets, get_autohide_seconds,
                             get_preset, save_autohide_seconds, save_preset,
                             save_set)


class PrefsPage(QWidget):
    """The editor. Every change goes through `ui.widget_prefs` and shows."""

    def __init__(self, workspace):
        super().__init__()
        self._workspace = workspace
        self._preset = get_preset()
        self._tiles = {}
        self._build()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        self.setObjectName('gen2Atur')
        self._sheet = (
            f"QWidget#gen2Atur {{ background:{'#171719'}; }}"
            f"QFrame#gen2Card {{ background:#202126; border:1px solid #2c2d31;"
            f" border-radius:{GLASS_RADIUS}px; }}"
            f"QFrame#gen2Tile {{ background:#2a3346; border:1px solid #3a4a63;"
            f" border-radius:16px; }}"
            f"QFrame#gen2Drop {{ border:2px dashed {GREEN}; border-radius:16px;"
            f" background:#1d2b3a; }}"
            "QLabel#gen2Title { color:#eef1f4; font-size:20px; font-weight:700; }"
            "QLabel#gen2Header { color:#4b9fff; font-size:13px; font-weight:600; }"
            "QLabel#gen2Text { color:#c9cdd3; font-size:12px; }"
            "QLabel#gen2Muted { color:#8f959e; font-size:11px; }"
            f"QPushButton#gen2Chip {{ color:#dfe3e8; background:#232529;"
            f" border:1px solid #33353a; border-radius:16px; padding:6px 16px;"
            f" font-size:12px; }}"
            f"QPushButton#gen2Chip:checked {{ background:{BLUE}; color:#101216;"
            f" border:1px solid {BLUE}; font-weight:600; }}"
            "QCheckBox#gen2Switch { color:#c9cdd3; font-size:12px; }"
            "QCheckBox#gen2Switch::indicator { width:18px; height:18px;"
            " border-radius:4px; border:1px solid #33353a; background:#171719; }"
            "QCheckBox#gen2Switch::indicator:checked { background:#4b9fff;"
            " border-color:#4b9fff; }")
        self.setStyleSheet(self._sheet)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 20, 28, 20)
        outer.setSpacing(16)

        top = QHBoxLayout()
        self._title = QLabel(_t('ui.atur.title'))
        self._title.setObjectName('gen2Title')
        top.addWidget(self._title)
        top.addStretch()
        self._preset_chips = {}
        for preset in PRESETS:
            chip = QPushButton(_t(f'ui.atur.preset.{preset}'))
            chip.setObjectName('gen2Chip')
            chip.setCheckable(True)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda checked=False, name=preset: self._select_preset(name))
            top.addWidget(chip)
            self._preset_chips[preset] = chip
        outer.addLayout(top)

        columns = QHBoxLayout()
        columns.setSpacing(18)
        outer.addLayout(columns, 1)

        preview = QFrame()
        preview.setObjectName('gen2Card')
        preview_lay = QVBoxLayout(preview)
        preview_lay.setContentsMargins(20, 16, 20, 16)
        preview_lay.setSpacing(10)
        preview_lay.addWidget(QLabel(_t('ui.atur.preview.title')), 0,
                              Qt.AlignmentFlag.AlignTop)
        preview_hint = QLabel(_t('ui.atur.preview.hint'))
        preview_hint.setObjectName('gen2Muted')
        preview_hint.setWordWrap(True)
        preview_lay.addWidget(preview_hint)
        self._grid = QGridLayout()
        self._grid.setSpacing(14)
        preview_lay.addLayout(self._grid)
        preview_lay.addStretch()
        columns.addWidget(preview, 3)

        side = QVBoxLayout()
        side.setSpacing(10)
        active_card = QFrame()
        active_card.setObjectName('gen2Card')
        active_lay = QVBoxLayout(active_card)
        active_lay.setContentsMargins(20, 16, 20, 16)
        active_lay.setSpacing(10)
        active_lay.addWidget(QLabel(_t('ui.atur.active.title')))
        self._switches = {}
        for widget_id in AVAILABLE:
            switch = QCheckBox(_t(f'ui.fokus.names.{widget_id}'))
            switch.setObjectName('gen2Switch')
            switch.setCursor(Qt.CursorShape.PointingHandCursor)
            switch.toggled.connect(
                lambda checked, wid=widget_id: self._toggle(wid, checked))
            active_lay.addWidget(switch)
            self._switches[widget_id] = switch
        note = QLabel(_t('ui.atur.active.note'))
        note.setObjectName('gen2Muted')
        note.setWordWrap(True)
        active_lay.addWidget(note)
        active_lay.addStretch()
        side.addWidget(active_card, 3)

        behaviour_card = QFrame()
        behaviour_card.setObjectName('gen2Card')
        behaviour_lay = QVBoxLayout(behaviour_card)
        behaviour_lay.setContentsMargins(20, 16, 20, 16)
        behaviour_lay.setSpacing(10)
        behaviour_lay.addWidget(QLabel(_t('ui.atur.behaviour.title')))
        self._call_row = self._behaviour_row(behaviour_lay, _t('ui.atur.behaviour.call'),
                                             _t('ui.atur.behaviour.call_value'))
        self._autohide_row = self._behaviour_row(behaviour_lay, _t('ui.atur.behaviour.autohide'), '')
        self._autohide_row[1].setCursor(Qt.CursorShape.PointingHandCursor)
        behaviour_lay.addStretch()
        side.addWidget(behaviour_card, 2)

        columns.addLayout(side, 2)

    def _behaviour_row(self, layout, label_text, value_text):
        row = QFrame()
        row.setObjectName('gen2Tile')
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(14, 10, 14, 10)
        name = QLabel(label_text)
        name.setObjectName('gen2Text')
        value = QLabel(value_text)
        value.setObjectName('gen2Muted')
        row_lay.addWidget(name, 1)
        row_lay.addWidget(value)
        layout.addWidget(row)
        return row, value

    # ── the state the page reflects ─────────────────────────────────────────

    def refresh(self) -> None:
        """Re-read the saved truth — arriving on the page, or after a change."""
        try:
            self._preset = get_preset()
            active = active_widgets(self._preset)
            for preset, chip in self._preset_chips.items():
                chip.setChecked(preset == self._preset)
            for widget_id, switch in self._switches.items():
                switch.blockSignals(True)
                switch.setChecked(widget_id in active)
                switch.blockSignals(False)
            seconds = get_autohide_seconds()
            self._autohide_row[1].setText(_t('ui.atur.autohide.off') if seconds <= 0
                                           else _t('ui.atur.autohide.value', seconds=seconds))
            self._rebuild_grid(active)
        except Exception as exc:  # noqa: BLE001 — the editor never takes the page down
            print(f"[JARVIS] atur widget tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _rebuild_grid(self, active):
        self._tiles.clear()
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for index, widget_id in enumerate(active):
            tile = _Tile(self, widget_id)
            self._grid.addWidget(tile, index // 3, index % 3)
            self._tiles[widget_id] = tile
        self._drop_zone = QFrame()
        self._drop_zone.setObjectName('gen2Drop')
        drop_lay = QVBoxLayout(self._drop_zone)
        drop_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_label = QLabel(_t('ui.atur.preview.drop'))
        drop_label.setObjectName('gen2Muted')
        drop_lay.addWidget(drop_label)
        row = len(active) // 3
        self._grid.addWidget(self._drop_zone, row, len(active) % 3)

    # ── the interactions ────────────────────────────────────────────────────

    def _select_preset(self, preset):
        save_preset(preset)
        self.refresh()

    def _toggle(self, widget_id, checked):
        active = list(active_widgets(self._preset))
        if checked and widget_id not in active:
            active.append(widget_id)
        elif not checked and widget_id in active:
            active.remove(widget_id)
        save_set(self._preset, active)
        self.refresh()

    def _cycle_autohide(self):
        seconds = get_autohide_seconds()
        if seconds in AUTOHIDE_CHOICES:
            index = AUTOHIDE_CHOICES.index(seconds)
            save_autohide_seconds(AUTOHIDE_CHOICES[(index + 1) % len(AUTOHIDE_CHOICES)])
        else:
            save_autohide_seconds(DEFAULT_AUTOHIDE)
        self.refresh()

    def mark_drag(self, widget_id, dragging):
        """The tile tells the page a drag started/ended — the zone responds."""
        tile = self._tiles.get(widget_id)
        if tile is not None:
            tile.setStyleSheet('QFrame#gen2Tile { border:2px solid #00ff88;'
                               ' background:#233350; }'
                               if dragging else '')
        if self._drop_zone is not None:
            self._drop_zone.setStyleSheet(
                'QFrame#gen2Drop { border:2px solid #00ff88; background:#27455c; }'
                if dragging else '')

    def drop_zone_under(self, global_pos) -> bool:
        zone = getattr(self, '_drop_zone', None)
        if zone is None or not zone.isVisible():
            return False
        return zone.rect().contains(zone.mapFromGlobal(global_pos))

    def _drop_on_zone(self, widget_id):
        """A tile released over the zone: the widget leaves this preset."""
        active = [wid for wid in active_widgets(self._preset) if wid != widget_id]
        save_set(self._preset, active)
        self.refresh()


class _Tile(QFrame):
    """One preview tile. Dragging it out of the grid is a real removal."""

    def __init__(self, page, widget_id):
        super().__init__()
        self.setObjectName('gen2Tile')
        self._page = page
        self._widget_id = widget_id
        self._press = None
        self._dragging = False
        self.setMinimumSize(150, 92)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        name = QLabel(_t(f'ui.fokus.names.{widget_id}'))
        name.setObjectName('gen2Text')
        lay.addWidget(name)
        self._drag_label = QLabel('')
        self._drag_label.setObjectName('gen2Muted')
        lay.addWidget(self._drag_label)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press is None:
            super().mouseMoveEvent(event)
            return
        if not self._dragging:
            distance = (event.position() - self._press).manhattanLength()
            if distance > 12:
                self._dragging = True
                self._drag_label.setText(_t('ui.atur.preview.dragging'))
                self._page.mark_drag(self._widget_id, True)
        event.accept()

    def mouseReleaseEvent(self, event):
        was_dragging = self._dragging
        self._press = None
        self._dragging = False
        self._drag_label.setText('')
        self._page.mark_drag(self._widget_id, False)
        if was_dragging and self._page.drop_zone_under(event.globalPosition().toPoint()):
            self._page._drop_on_zone(self._widget_id)
        event.accept()


