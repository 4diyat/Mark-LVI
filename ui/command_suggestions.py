"""Non-executing prompt suggestions; never call them tool-risk classifications.

Natural language is sent to the model and cannot predict which tools it will
choose. Selection only fills the editor; actual tool calls still go through
their own guards where wired. Suggestions are never coloured as approved.

THE REDESIGNED BAR draws suggestions as a CARD under the pill
(artboard-command-bar.png): the prompts that match the typed prefix, the
first one active with a keyboard chip on it. The chip says TAB, not Enter —
Enter sends the typed field (the bar's own contract), so a card that read
"Enter" over a suggestion would promise a send the bar does not perform.
Tab completes the draft with the active suggestion; Enter then sends what
the field now holds. The sparkles affordance keeps its menu (pointer users,
screen readers, and the real-QT test that drives it).
"""
from __future__ import annotations


def install(field, window):
    from PyQt6.QtCore import QSize
    from PyQt6.QtWidgets import QMenu, QPushButton, QToolButton, QWidget
    from ui.hud_icons import icon
    from ui.hud_pages import tr
    from ui.command_paint import GEOMETRY

    prompts = [
        tr('Tampilkan status sistem', 'Show system status'),
        tr('Jelaskan kemampuanmu', 'Explain what you can do'),
        tr('Bagaimana cara menjaga privasi?', 'How can I protect my privacy?'),
    ]
    g = GEOMETRY
    # ROW STYLES WITHOUT A SELECTOR: the rows are children of the card, and
    # Qt parses a `QPushButton { ... }` rule on them but NOT on the card's
    # other children — the ruleless property form is the one form that
    # applies to exactly the widget it is set on, in every Qt this runs on.
    ROW_FILL = 'background:#122239;color:#ffffff;border:none;' \
        'text-align:left;padding-left:14px;font-size:13px;border-radius:10px;'
    ROW_PLAIN = 'background:transparent;color:#e1effa;border:none;' \
        'text-align:left;padding-left:14px;font-size:13px;'
    ROW_HOVER = ROW_PLAIN

    button = QToolButton(window)
    button.setIcon(icon('sparkles', '#58aaff', 26))
    button.setIconSize(QSize(26, 26))
    button.setAccessibleName(tr('Saran perintah', 'Prompt suggestions'))
    button.setToolTip(tr('Pilih hanya mengisi draf, tidak mengirim.',
                         'Selecting only fills the draft; it does not send.'))
    button.setGeometry(*g["sugg_btn"])
    button.setStyleSheet('QToolButton { background:transparent; border:0; } '
                         'QToolButton:hover { background:#172a40; border-radius:9px; } '
                         'QToolButton::menu-indicator { image:none; }')
    menu = QMenu(button)
    menu.setStyleSheet('QMenu { background:#0b1526; color:#e1effa; '
                       'border:1px solid #243c66; padding:5px; } '
                       'QMenu::item { padding:7px 12px; } '
                       'QMenu::item:selected { background:#122239; }')

    # THE CARD: a quiet list of the prompts that match what is typed, the
    # first one active with the Tab chip. Hidden by default; `show_matching`
    # is what the field's textChanged and the bar's open() call.
    card = QWidget(window)
    card.setGeometry(*g["sugg_card"])
    card.setStyleSheet(
        'background:#0b1526;border:1px solid #243c66;border-radius:12px;')
    rows = []
    for prompt in prompts:
        row = QPushButton(prompt, card)
        row.setGeometry(g["sugg_row_x"], g["sugg_row_y"],
                        g["sugg_row_w"], g["sugg_row_h"])
        row.setStyleSheet(ROW_HOVER)
        rows.append(row)

    # The keyboard chip sits INSIDE the active row, right-aligned like the
    # artboard's badge. Its label is Tab because Tab is what completes.
    chip = QPushButton(tr('Tab', 'Tab'), card)
    chip.setGeometry(g["sugg_row_x"] + g["sugg_row_w"] - 92,
                     g["sugg_row_y"] + 12, 48, 24)
    chip.setStyleSheet('QPushButton { background:transparent; color:#8fa3bd; '
                       'border:1px solid #243c66; border-radius:6px; '
                       'font-size:11px; }')
    chip.hide()

    def select(text):
        if field.isEnabled():
            field.setText(text)
            field.setFocus()

    for prompt, row in zip(prompts, rows):
        row.clicked.connect(lambda _checked=False, text=prompt: select(text))
        action = menu.addAction(prompt)
        action.triggered.connect(lambda _checked=False, text=prompt: select(text))
    button.setMenu(menu)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

    def _active() -> str:
        """The first visible prompt, or "" when every row is filtered out."""
        for prompt, row in zip(prompts, rows):
            if row.isVisible():
                return prompt
        return ""

    def show_matching(text: str) -> None:
        """Match the typed prefix, place the rows, mark the active one.

        The rows are placed at the WINDOW'S CURRENT SCALE (`_layout_scale`,
        set by `command_layout.apply`) — a show_matching that re-typed the
        unscaled geometry would undo the layout every keystroke.
        """
        scale = max(.01, min(1.0, float(getattr(window, "_layout_scale", 1.0))))
        typed = str(text or "").strip().lower()
        base = _row_geometries(scale)[0]
        pitch = g["sugg_pitch"] * scale
        row_x, row_w, row_h = base[0], base[2], base[3]
        visible_y = base[1]
        count = 0
        for prompt, row in zip(prompts, rows):
            match = (not typed) or prompt.lower().startswith(typed)
            if match:
                row.setGeometry(int(row_x), int(visible_y),
                                int(row_w), int(row_h))
                row.show()
                visible_y += pitch
                count += 1
            else:
                row.hide()
        if count == 0:
            card.hide()
            chip.hide()
            return
        # THE CARD FITS ITS ROWS: a 164 px card holding one 48 px row is a
        # slot the artboard never drew. The height follows the visible rows.
        card_height = int((8 + count * g["sugg_pitch"] + 8) * scale)
        card.setFixedHeight(card_height)
        # The active row carries the fill; the chip appears only when the
        # chip's promise is TRUE: the active prompt strictly extends what is
        # typed. A fully typed prompt has nothing to complete and no chip.
        for index, row in enumerate(rows):
            row.setStyleSheet(ROW_FILL if row.isVisible() and index == 0
                              else ROW_HOVER)
        chip.setGeometry(int(row_x + row_w - 92 * scale),
                         int(g["sugg_row_y"] * scale + 12 * scale),
                         int(48 * scale), int(24 * scale))
        if active_completion(typed):
            chip.show()
        else:
            chip.hide()
        card.show()
        card.raise_()

    def active_completion(text: str) -> str:
        """The active suggestion when it strictly completes the typed text."""
        typed = str(text or "").strip().lower()
        prompt = _active()
        if not prompt or not typed:
            return ""
        if prompt.lower().startswith(typed) and len(prompt) > len(typed):
            return prompt
        return ""

    def hide_card() -> None:
        card.hide()
        chip.hide()

    button.card = card
    button.rows = rows
    button.chip = chip
    button.prompts = prompts
    button.show_matching = show_matching
    button.active_completion = active_completion
    button.hide_card = hide_card
    return button


def _row_geometries(scale: float = 1.0):
    """The card's rows, in the CARD's own coordinates, at `scale`.

    `command_layout.apply` scales the card as a widget; the rows inside it
    have to shrink the same way or they spill past the card's edge — the
    geometry lives here so the card and its rows cannot disagree.
    """
    from ui.command_paint import GEOMETRY as _GEOMETRY
    from ui.command_layout import rect as _rect

    g = _GEOMETRY

    return [_rect(scale, (g["sugg_row_x"], g["sugg_row_y"] + index * g["sugg_pitch"],
                          g["sugg_row_w"], g["sugg_row_h"]))
            for index in range(3)]
