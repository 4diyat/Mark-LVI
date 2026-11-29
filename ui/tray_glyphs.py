"""ui/tray_glyphs.py — the small vector icons the tray panel draws.

The redesigned tray artboard (design/redesign/artboard-tray-panel.png)
puts a small line icon in every mode segment, nav pill, quick card and
permission row. Fonts lie about glyph coverage — a missing code point
renders as a box on exactly the machine you demoed on — so the icons are
drawn here as QPainter primitives on transparent pixmaps and placed on
QLabels, never typed as text.

One function answers for one icon: `pixmap(key, color, size)`. The
painters call it with the palette's own colours, so a theme switch
recolors the icons the same way it recolors everything else. A key that
is not in the table returns an empty pixmap and the caller's label just
stays clear — a missing decoration must never take the page down.
"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF, QPixmap

_SIZE = 16.0


def _pen(painter: QPainter, color: str, width: float = 1.6) -> None:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)


def _path(painter: QPainter, color: str, build) -> None:
    """Fill one closed shape built by `build(path)`."""
    path = QPainterPath()
    build(path)
    painter.fillPath(path, QColor(color))


def _paint(key: str, painter: QPainter, color: str) -> None:
    if key == "active":                       # the lightning bolt
        _path(painter, color, lambda p: p.addPolygon(QPolygonF([
            QPointF(9.2, 1.5), QPointF(4.2, 9.0), QPointF(7.4, 9.0),
            QPointF(6.6, 14.5), QPointF(11.8, 7.0), QPointF(8.4, 7.0)])))
    elif key == "focus":                      # target: two rings and a dot
        _pen(painter, color)
        painter.drawEllipse(QRectF(2.5, 2.5, 11, 11))
        painter.drawEllipse(QRectF(6.0, 6.0, 4, 4))
    elif key == "silent":                     # crossed-out bell
        _pen(painter, color)
        painter.drawArc(QRectF(3.0, 3.5, 10, 9), 180 * 16, 180 * 16)
        painter.drawLine(QPointF(3.0, 8.0), QPointF(3.0, 11.5))
        painter.drawLine(QPointF(13.0, 8.0), QPointF(13.0, 11.5))
        painter.drawLine(QPointF(2.0, 13.5), QPointF(14.0, 3.5))
    elif key == "orb":                        # the presence orb
        _pen(painter, color)
        painter.drawEllipse(QRectF(2.0, 2.0, 12, 12))
        painter.drawEllipse(QRectF(6.0, 6.0, 4, 4))
    elif key == "history":                    # clock with a swept arc
        _pen(painter, color)
        painter.drawArc(QRectF(2.5, 2.5, 11, 11), 300 * 16, 250 * 16)
        painter.drawLine(QPointF(8.0, 8.0), QPointF(8.0, 4.6))
        painter.drawLine(QPointF(8.0, 8.0), QPointF(10.6, 9.6))
    elif key == "memory":                     # a bound book
        _pen(painter, color)
        painter.drawRoundedRect(QRectF(2.5, 3.0, 11, 10), 2, 2)
        painter.drawLine(QPointF(6.2, 3.0), QPointF(6.2, 13.0))
        painter.drawLine(QPointF(8.4, 6.0), QPointF(11.4, 6.0))
        painter.drawLine(QPointF(8.4, 8.4), QPointF(11.4, 8.4))
    elif key == "tools":                      # a wrench
        _pen(painter, color, 2.0)
        painter.drawLine(QPointF(4.4, 11.6), QPointF(10.0, 6.0))
        painter.drawArc(QRectF(8.6, 2.6, 5.0, 5.0), 30 * 16, 300 * 16)
    elif key == "settings":                   # a gear
        _pen(painter, color)
        painter.drawEllipse(QRectF(4.4, 4.4, 7.2, 7.2))
        import math
        for angle in range(0, 360, 45):
            rad = math.radians(angle)
            inner = QPointF(8 + 4.4 * math.cos(rad), 8 + 4.4 * math.sin(rad))
            outer = QPointF(8 + 6.4 * math.cos(rad), 8 + 6.4 * math.sin(rad))
            painter.drawLine(inner, outer)
    elif key == "chevron":                    # the card's "›"
        _pen(painter, color, 2.0)
        painter.drawPolyline([QPointF(6.0, 3.0), QPointF(11.0, 8.0),
                              QPointF(6.0, 13.0)])
    elif key == "chat":                       # a speech bubble
        _pen(painter, color)
        painter.drawRoundedRect(QRectF(2.0, 2.5, 12, 8.5), 3, 3)
        painter.drawLine(QPointF(5.0, 11.0), QPointF(5.0, 13.8))
        painter.drawLine(QPointF(5.0, 13.8), QPointF(8.4, 11.0))
        painter.drawLine(QPointF(4.8, 5.6), QPointF(11.2, 5.6))
        painter.drawLine(QPointF(4.8, 8.0), QPointF(9.4, 8.0))
    elif key == "doc":                        # a document with lines
        _pen(painter, color)
        painter.drawRoundedRect(QRectF(3.0, 2.0, 10, 12), 2, 2)
        painter.drawLine(QPointF(5.4, 5.6), QPointF(10.6, 5.6))
        painter.drawLine(QPointF(5.4, 8.0), QPointF(10.6, 8.0))
        painter.drawLine(QPointF(5.4, 10.4), QPointF(8.6, 10.4))
    elif key == "chart":                      # three bars
        _pen(painter, color, 2.4)
        painter.drawLine(QPointF(4.0, 13.0), QPointF(4.0, 8.6))
        painter.drawLine(QPointF(8.0, 13.0), QPointF(8.0, 4.6))
        painter.drawLine(QPointF(12.0, 13.0), QPointF(12.0, 10.0))
    elif key == "create":                     # a pen
        _pen(painter, color)
        painter.drawLine(QPointF(3.4, 12.6), QPointF(11.6, 4.4))
        _path(painter, color, lambda p: p.addPolygon(QPolygonF([
            QPointF(2.2, 13.8), QPointF(3.4, 12.6), QPointF(2.0, 12.2)])))
    elif key == "pause":                      # two bars
        _path(painter, color, lambda p: p.addRoundedRect(
            QRectF(4.0, 3.0, 3.0, 10.0), 1.2, 1.2))
        _path(painter, color, lambda p: p.addRoundedRect(
            QRectF(9.0, 3.0, 3.0, 10.0), 1.2, 1.2))
    elif key == "camera":                     # a video camera
        _pen(painter, color)
        painter.drawRoundedRect(QRectF(2.0, 4.4, 7.6, 7.2), 2, 2)
        _path(painter, color, lambda p: p.addPolygon(QPolygonF([
            QPointF(9.6, 6.6), QPointF(14.0, 4.4), QPointF(14.0, 11.6),
            QPointF(9.6, 9.4)])))
    elif key == "close":                      # a cross
        _pen(painter, color, 2.0)
        painter.drawLine(QPointF(3.6, 3.6), QPointF(12.4, 12.4))
        painter.drawLine(QPointF(12.4, 3.6), QPointF(3.6, 12.4))
    elif key == "network":                    # a signal arc
        _pen(painter, color)
        painter.drawArc(QRectF(2.4, 2.4, 11.2, 11.2), 40 * 16, 100 * 16)
        painter.drawArc(QRectF(4.8, 4.8, 6.4, 6.4), 40 * 16, 100 * 16)
        painter.drawEllipse(QRectF(6.6, 11.0, 2.8, 2.8))
    elif key == "folder":                     # a folder
        _pen(painter, color)
        _path(painter, color, lambda p: p.addRoundedRect(
            QRectF(2.0, 4.4, 12.0, 8.4), 2, 2))
        painter.drawLine(QPointF(2.0, 4.4), QPointF(6.4, 4.4))
        painter.drawLine(QPointF(6.4, 4.4), QPointF(8.0, 6.2))
    elif key == "shell":                      # a terminal prompt
        _pen(painter, color)
        painter.drawRoundedRect(QRectF(2.0, 2.8, 12.0, 10.4), 2, 2)
        painter.drawPolyline([QPointF(4.6, 6.4), QPointF(7.0, 8.0),
                              QPointF(4.6, 9.6)])
        painter.drawLine(QPointF(8.4, 9.8), QPointF(11.4, 9.8))
    elif key == "audio":                      # a speaker
        _path(painter, color, lambda p: p.addPolygon(QPolygonF([
            QPointF(2.6, 6.4), QPointF(5.4, 6.4), QPointF(9.0, 3.2),
            QPointF(9.0, 12.8), QPointF(5.4, 9.6), QPointF(2.6, 9.6)])))
        _pen(painter, color)
        painter.drawArc(QRectF(8.4, 5.4, 5.4, 5.4), -50 * 16, 100 * 16)
    else:                                     # unknown key: draw nothing
        return


def pixmap(key: str, color: str, size: int = 16) -> QPixmap:
    """One icon, drawn with `color`, on a transparent `size`x`size` pixmap."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    if not painter.isActive():                   # pragma: no cover
        return pm
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        scale = size / _SIZE
        painter.scale(scale, scale)
        _paint(str(key), painter, color)
    finally:
        painter.end()
    return pm


__all__ = ["pixmap"]
