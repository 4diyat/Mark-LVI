"""Board 23's ambient card: the visualize_data result, drawn where it lands.

The plugin (`plugins/visualize_data.py`) hands the shell validated numeric
data — supplied by the user or returned by a tool, never fetched — and this
module draws it as the artboard does: a chart frame (bar or line, the unit
chip at the title's side), the table of the same points, the source row with
the AMBER "sumber tidak diverifikasi" chip, the period line when the plugin
supplied one, and the honesty footer.

The honesty is structural, not decorative:
  * the chart and the table read ONE list of points, so they cannot disagree;
  * the source chip is amber because the source is an ATTRIBUTION the plugin
    was given, not provenance anyone verified — the plugin's own contract
    says so, and the card repeats it where the numbers are;
  * the footer states the plugin's limits in the plugin's own words: no
    invented numbers, sources or dates, and no executed actions or trades.

Everything passes through `core.visual_content.validate` again on arrival —
the plugin validated it already, but the card is a boundary and re-checking
a snapshot is cheaper than trusting a hand-off across a thread.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QPushButton, QScrollArea,
                             QVBoxLayout, QWidget)

from ui.hud_pages import heading, tr

_ACCENT, _AMBER, _LINE, _MUTED = '#3486fe', '#e8b45a', '#22344d', '#93a7bd'


class ChartCanvas(QWidget):
    """The bar/line chart, painted from `core.visual_content`'s own geometry."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(230)
        self._chart_type = 'bar'
        self._points: list[dict] = []
        self._unit = ''

    def set_data(self, chart_type: str, points: list[dict], unit: str) -> None:
        self._chart_type = 'line' if chart_type == 'line' else 'bar'
        self._points = list(points)
        self._unit = str(unit or '')
        self.update()

    def paintEvent(self, event):  # noqa: N802 — Qt's name
        from core.visual_content import bar_rectangles, positions

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        left, top = 16, 18
        width, height = rect.width() - 32, rect.height() - 58
        if not self._points or width <= 10 or height <= 10:
            return
        # Grid first, like the artboard's hairlines behind the bars.
        painter.setPen(QPen(QColor(_LINE), 1))
        for fraction in (0.0, 0.25, 0.5, 0.75):
            y = top + fraction * height
            painter.drawLine(left, int(y), left + width, int(y))
        accent = QColor(_ACCENT)
        if self._chart_type == 'bar':
            rects, baseline = bar_rectangles(self._points, left, top, width, height)
            for bar in rects:
                painter.setPen(QPen(accent, 1))
                painter.setBrush(accent)
                x, y, w, h = bar
                painter.drawRoundedRect(int(x), int(y), max(2, int(w)), max(1, int(h)), 3, 3)
            painter.setPen(QPen(QColor(_ACCENT), 2))
            painter.drawLine(left, int(baseline), left + width, int(baseline))
        else:
            dots = positions(self._points, left, top, width, height)
            painter.setPen(QPen(accent, 2))
            painter.setBrush(QColor(_ACCENT))
            for (x, y) in dots:
                painter.drawEllipse(int(x) - 4, int(y) - 4, 8, 8)
            pen = QPen(accent, 2)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for i in range(len(dots) - 1):
                painter.drawLine(int(dots[i][0]), int(dots[i][1]),
                                 int(dots[i + 1][0]), int(dots[i + 1][1]))
        # The x labels: as many as fit, evenly subsampled — the table carries
        # every point, so a crowded axis is never where the numbers live.
        labels = [str(p['label']) for p in self._points]
        step = max(1, (len(labels) + 3) // 4)
        painter.setPen(QColor(_MUTED))
        for i in range(0, len(labels), step):
            x = left + (i + 0.5) / len(labels) * width if self._chart_type == 'bar' \
                else left + i / max(1, len(labels) - 1) * width
            painter.drawText(int(x) - 40, top + height + 6, 80, 16,
                             Qt.AlignmentFlag.AlignHCenter, labels[i])


def install(surface) -> QWidget:
    """Build the page into the ambient column's stack; hidden until shown."""
    page = QWidget()
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(10)

    frame = QFrame()
    frame.setObjectName('visualFrame')
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)

    head = QHBoxLayout()
    surface.visual_title = heading('', 'visualTitle')
    head.addWidget(surface.visual_title)
    surface.visual_count = heading('', 'visualCountChip')
    head.addStretch()
    head.addWidget(surface.visual_count)
    close = QPushButton(tr('Tutup', 'Close'))
    close.setObjectName('secondary')
    close.setAccessibleName(tr('Tutup kartu data visual', 'Close the visual data card'))
    close.clicked.connect(lambda: surface.navigate('orb'))
    head.addWidget(close)
    lay.addLayout(head)

    chart_frame = QFrame()
    chart_frame.setObjectName('chartFrame')
    chart_lay = QVBoxLayout(chart_frame)
    chart_lay.setContentsMargins(12, 10, 12, 10)
    chart_lay.setSpacing(8)
    chart_head = QHBoxLayout()
    surface.visual_chart_title = heading('', 'cardTitle')
    chart_head.addWidget(surface.visual_chart_title)
    chart_head.addStretch()
    surface.visual_unit = heading('', 'unitChip')
    chart_head.addWidget(surface.visual_unit)
    chart_lay.addLayout(chart_head)
    surface.visual_canvas = ChartCanvas()
    chart_lay.addWidget(surface.visual_canvas, 1)
    lay.addWidget(chart_frame, 1)

    # The table: one row per point, the SAME points the chart paints.
    rows = QWidget()
    surface.visual_rows = QVBoxLayout(rows)
    surface.visual_rows.setContentsMargins(0, 0, 0, 0)
    surface.visual_rows.setSpacing(4)
    table_scroll = QScrollArea()
    table_scroll.setWidgetResizable(True)
    table_scroll.setFrameShape(QFrame.Shape.NoFrame)
    table_scroll.setMinimumHeight(120)
    table_scroll.setWidget(rows)
    lay.addWidget(table_scroll)

    source_row = QHBoxLayout()
    surface.visual_source = heading('', 'visualSource')
    surface.visual_source.setWordWrap(True)
    source_row.addWidget(surface.visual_source, 1)
    surface.visual_source_chip = heading('', 'unverifiedChip')
    source_row.addWidget(surface.visual_source_chip)
    lay.addLayout(source_row)
    surface.visual_observed = heading('', 'visualObserved')
    lay.addWidget(surface.visual_observed)

    footer = QFrame()
    footer.setObjectName('honestyCard')
    footer_lay = QVBoxLayout(footer)
    footer_lay.setContentsMargins(12, 8, 12, 8)
    surface.visual_footer = heading(
        tr('Plugin ini tidak mengarang angka, sumber, atau tanggal — dan tidak '
           'pernah mengeksekusi aksi atau trade.',
           'This plugin does not invent numbers, sources, or dates — and it '
           'never executes an action or a trade.'), 'visualFooter')
    surface.visual_footer.setWordWrap(True)
    footer_lay.addWidget(surface.visual_footer)
    lay.addWidget(footer)

    outer.addWidget(frame, 1)
    page.hide()
    surface.pages['visual'] = page   # the stack loop adds it
    return page


def prepare(data) -> dict | None:
    """Validate off the Qt thread; None means the honest rejection message."""
    from core.visual_content import validate

    try:
        return validate(data)
    except ValueError:
        return None


def show(surface, data: dict) -> None:
    """Paint one validated snapshot and bring the card forward. Qt thread only.

    `show` re-validates anyway — a boundary re-checks a snapshot it did not
    build — but the caller already decided the honest message via `prepare`.
    """
    from core.visual_content import validate

    try:
        snapshot = validate(data)
    except ValueError as exc:
        surface.show_feedback(tr(f'Kartu data menolak data itu: {exc}',
                                 f'The visual card rejected that data: {exc}'))
        return
    points = snapshot['points']
    surface.visual_title.setText(tr('Plugin · Data visual', 'Plugin · Visual data'))
    surface.visual_count.setText(tr('1 plugin', '1 plugin'))
    surface.visual_chart_title.setText(snapshot['title'])
    unit = snapshot.get('unit') or ''
    surface.visual_unit.setText(tr(f'satuan: {unit}', f'unit: {unit}') if unit else '')
    surface.visual_unit.setVisible(bool(unit))
    surface.visual_canvas.set_data(snapshot['chart_type'], points, unit)

    while surface.visual_rows.count():
        item = surface.visual_rows.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
    for point in points:
        row = QHBoxLayout()
        row.setSpacing(8)
        label = heading(str(point['label']), 'visualRowLabel')
        value = heading(f'{point["value"]:g}', 'visualRowValue')
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(label, 1)
        row.addWidget(value)
        holder = QWidget()
        holder.setObjectName('visualRow')
        holder.setLayout(row)
        surface.visual_rows.addWidget(holder)

    surface.visual_source.setText(tr(f'sumber: {snapshot["source"]}',
                                     f'source: {snapshot["source"]}'))
    surface.visual_source_chip.setText(tr('sumber tidak diverifikasi',
                                          'source not verified'))
    observed = snapshot.get('observed') or ''
    surface.visual_observed.setText(tr(f'periode: {observed}', f'period: {observed}')
                                    if observed else '')
    surface.visual_observed.setVisible(bool(observed))
    surface.navigate('visual')
