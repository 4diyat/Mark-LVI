"""ui/tray_paint_main.py — the main page's state painters.

The redesigned tray artboard (design/redesign/artboard-tray-panel.png)
draws the header and the main page as STATE: the mode pill's lit segment,
the nav pill that matches the page on screen, the quick cards or the
honest conversation slot, the permission card's truth-coloured LEDs, and
the theme control's surface. Everything here answers "what is true right
now" — the board-page painters stay in `tray_paint`, the dispatcher, and
`tray_panel._build_body` builds the widgets these painters move.

The split follows the 600-line ceiling: `tray_paint` reached 680 while
gaining this stage, and the ceiling is what forces a real boundary
instead of a longer file.
"""
from __future__ import annotations

from ui.tray_pages import GEOMETRY, PALETTES
from ui import tray_glyphs
from ui.tray_panel_model import (ALL_QUICK_KEYS, MODE_ORDER, NAV_ORDER,
                                 NAV_PAGES, _t, quick_actions_for)

def paint_quick(panel, snap) -> None:
    """The redesigned main page's quick cards and honest conversation slot.

    THE ROWS ARE SET HERE AND NOT AT BUILD TIME, because the list depends on the
    mode and the mode changes while the panel is open. Each widget is looked up
    by ACTION KEY from the union of both lists, so a row that does not exist in
    this mode is hidden rather than emptied — an empty 40 px button is a hole a
    user will click.

    THE HONEST SLOT: while the session transcript is empty the conversation
    view stays hidden and the quick cards own the middle of the page — an
    empty read-only field of nothing is a lie of presence. When there is a
    transcript, the conversation takes the cards' place; the permission card
    and the command line never move.
    """
    from ui import tray_glyphs

    rows = quick_actions_for(snap.mode)
    live = {key for key, _n, _c in rows}
    g = GEOMETRY
    pal = PALETTES[panel._theme]
    card_icons = {"chat": "chat", "summarize": "doc", "analyze": "chart",
                  "create": "create"}

    conversation = getattr(panel, "_conversation", None)
    # THE SLOT'S SOURCE OF TRUTH IS THE VIEW'S OWN CONTENT: `panel._messages`
    # is what `render_conversation` renders. `snap.transcript` is the voice
    # session's transcript — a different fact — and gating the chat box on it
    # would hide a conversation that exists and show one that does not.
    if getattr(panel, "_messages", ()):
        for key in ALL_QUICK_KEYS:
            button = panel._buttons.get(f"quick:{key}")
            if button is not None:
                button.hide()
            for name in (f"quick_icon:{key}", f"quick_chev:{key}"):
                label = panel._labels.get(name)
                if label is not None:
                    label.hide()
        if conversation is not None:
            conversation.setGeometry(
                g["quick_x"], g["quick_row_y"], g["quick_width"],
                g["perm_header"][1] - g["quick_row_y"] - 14)
            conversation.setStyleSheet(
                f"background:{pal['card']};border:1px solid {pal['line']};"
                f"border-radius:12px;padding:6px;")
            conversation.show()
        return
    if conversation is not None:
        conversation.hide()
    for key in ALL_QUICK_KEYS:
        button = panel._buttons.get(f"quick:{key}")
        if button is None:
            continue
        if key not in live:
            button.hide()
            for name in (f"quick_icon:{key}", f"quick_chev:{key}"):
                label = panel._labels.get(name)
                if label is not None:
                    label.hide()
            continue
        name, chord = "", ""
        for row_key, row_name, row_chord in rows:
            if row_key == key:
                name = _t(row_name)
                chord = (_t(row_chord) if row_chord.startswith("ui.")
                         else snap.quick_chord(row_chord))
                break
        # Cards use a label and description; focus actions use their count.
        button.setText(f"{name}\n{chord}" if chord else name)
        index = next(i for i, row in enumerate(rows) if row[0] == key)
        y = g["quick_row_y"] + index * g["quick_pitch"]
        button.setGeometry(g["quick_x"], y, g["quick_width"], g["quick_row_h"])
        # The icon gutter only exists when the card has an icon: a focus
        # action has no glyph yet, so its text starts where the card starts
        # instead of reserving an empty gutter.
        pad = 52 if card_icons.get(key) else 16
        button.setStyleSheet(
            f"background:{pal['card']};color:{pal['text']};"
            f"border:1px solid {pal['line']};border-radius:12px;"
            f"text-align:left;padding-left:{pad}px;padding-top:4px;")
        button.show()
        # The artboard's icon gutter and chevron, drawn as pixmaps so no font
        # gets to lie about glyph coverage.
        icon_label = panel._labels.get(f"quick_icon:{key}")
        glyph = card_icons.get(key)
        if icon_label is not None:
            if glyph:
                icon_label.setGeometry(g["quick_x"] + 16, y + 18, 20, 20)
                icon_label.setPixmap(tray_glyphs.pixmap(glyph, pal["accent"], 20))
                icon_label.show()
            else:
                icon_label.hide()
        chevron = panel._labels.get(f"quick_chev:{key}")
        if chevron is not None:
            chevron.setGeometry(g["quick_x"] + g["quick_width"] - 26, y + 20,
                                16, 16)
            chevron.setPixmap(tray_glyphs.pixmap("chevron", pal["muted"], 16))
            chevron.show()


def _permission_key(key: str, state: dict) -> str:
    """The raw status key before translation: the LED's colour source."""
    if not state:
        return "unknown"
    elif state.get("note") == "unavailable":
        return "not_available"
    elif key == "screen":
        return "on_request"
    elif key == "microphone":
        # input_available() is a hint: True includes enumeration failures.
        return "unknown" if state.get("on") else "not_detected"
    return "on" if state.get("on") else "off"


def _permission_status(key: str, state: dict) -> str:
    """A capability hint is not proof that OS permission was granted."""
    return _t("ui.panel.chat.status." + _permission_key(key, state))


def _paint_led(panel, key: str, state: dict) -> None:
    """The 12 px truth LED on the main permission card.

    IT IS A READOUT, NOT A CONTROL — the row's label is the click target, and
    a second control for one boolean would be two places to disagree. The
    colour is DERIVED FROM THE STATUS WORD the row itself says (`_permission_status`),
    so the LED and the words can never disagree: blue for on and for granted-
    on-request, amber for a capability this machine cannot detect, grey for
    anything the build does not know or does not have.
    """
    led = panel._labels.get(f"perm_led:{key}")
    if led is None:
        return
    pal = PALETTES[panel._theme]
    word_colour = {
        "on": pal["accent"],
        "on_request": pal["accent"],
        "not_detected": pal["amber"],
    }
    colour = word_colour.get(_permission_key(key, state), pal["line"])
    try:
        led.setStyleSheet(f"background:{colour};border-radius:6px;")
    except Exception as e:                       # noqa: BLE001
        panel._note(f"permission LED {key!r} refused — {type(e).__name__}: {e}")


def paint_theme(panel) -> None:
    """The header control says which SETTING is on, never which palette.

    "auto" on the button is the truth the user set; the palette it resolved
    to is what they see. A button reading "light" because `auto` happened to
    resolve light is a button that cannot be set back to auto.
    """
    button = panel._buttons.get("theme")
    if button is None:
        return
    mark = {"auto": "A", "dark": "D", "light": "L"}.get(panel._requested, "A")
    pal = PALETTES[panel._theme]
    try:
        button.setText(mark)
        button.setStyleSheet(
            f"background:transparent;color:{pal['muted']};"
            f"border:1px solid {pal['line']};"
            f"border-radius:6px;padding:0;")
    except Exception as e:                       # noqa: BLE001
        panel._note(f"theme control not painted — {type(e).__name__}: {e}")
    # The header's status chip and the mode pill's container and separators are
    # surfaces, not controls: their palette is set here so a theme switch
    # reaches them the same way it reaches every other card.
    labels = panel._labels
    chip = labels.get("status_chip")
    if chip is not None:
        try:
            chip.setStyleSheet(
                f"background:{pal['card']};color:{pal['text']};"
                f"border:1px solid {pal['line']};"
                "border-radius:13px;padding:0 10px;")
        except Exception as e:                   # noqa: BLE001
            panel._note(f"status chip not painted — {type(e).__name__}: {e}")
    pill = labels.get("mode_pill")
    if pill is not None:
        try:
            pill.setStyleSheet(
                f"background:transparent;border:1px solid {pal['line']};"
                "border-radius:21px;")
        except Exception as e:                   # noqa: BLE001
            panel._note(f"mode pill not painted — {type(e).__name__}: {e}")
    for index in range(len(MODE_ORDER) - 1):
        sep = labels.get(f"mode_sep:{index}")
        if sep is not None:
            try:
                sep.setStyleSheet(f"background:{pal['line']};border:none;")
            except Exception as e:               # noqa: BLE001
                panel._note(f"mode separator not painted — "
                            f"{type(e).__name__}: {e}")
    group_card = labels.get("perm_group_card")
    if group_card is not None:
        try:
            group_card.setStyleSheet(
                f"background:{pal['card']};border:1px solid {pal['line']};"
                "border-radius:12px;")
        except Exception as e:                   # noqa: BLE001
            panel._note(f"permission card not painted — "
                        f"{type(e).__name__}: {e}")



def mark_segments(panel, snap) -> None:
    """The lit segment is filled as an inner pill; the others stay clear.

    The redesigned pill is ONE container with a hairline border (built in
    `tray_panel._build_body`, styled here) and three transparent segments
    inside it. The active segment fills as an inset pill in the accent colour
    and carries the heavier weight, so the difference survives a grey-scale
    screenshot and the checked state survives a reader who cannot see the fill.
    """
    pal = PALETTES[panel._theme]
    for mode in MODE_ORDER:
        button = panel._buttons[f"mode:{mode}"]
        if mode == snap.mode:
            button.setStyleSheet(
                f"background:{pal['accent']};color:{pal['on_accent']};"
                f"border:none;border-radius:12px;font-weight:600;")
        else:
            button.setStyleSheet(
                f"background:transparent;color:{pal['muted']};border:none;")


def mark_nav(panel) -> None:
    """Lit the navigation segment that matches the page on screen.

    Board 5's header carries two segmented controls: the mode selector above
    and the page navigator below. The mode one is filled from the snapshot
    (`mark_segments`); this one is filled from `panel._page`, because the page
    is a panel-owned fact, not a snapshot fact — a navigation click changes the
    page without taking a new snapshot, so the active segment has to follow the
    page itself. Same fill-plus-weight convention, so the difference survives a
    grey-scale screenshot the same way the mode segments do.
    """
    pal = PALETTES[panel._theme]
    current = getattr(panel, "_page", "")
    for key in NAV_ORDER:
        try:
            button = panel._buttons[f"nav:{key}"]
        except KeyError:
            continue
        if NAV_PAGES.get(key) == current:
            button.setStyleSheet(
                f"background:{pal['accent']};color:{pal['on_accent']};"
                "border:none;border-radius:16px;font-weight:600;"
                "text-align:left;padding-left:24px;")
            colour = pal["on_accent"]   # the icon sits ON the accent fill
        else:
            button.setStyleSheet(
                f"background:{pal['panel']};color:{pal['muted']};"
                f"border:1px solid {pal['line']};border-radius:16px;"
                "text-align:left;padding-left:24px;")
            colour = pal["muted"]
        # The nav icon is a pixmap (`ui/tray_glyphs`), recoloured with the
        # segment it belongs to.
        icon_label = panel._labels.get(f"nav_icon:{key}")
        if icon_label is not None:
            try:
                icon_label.setPixmap(tray_glyphs.pixmap(key, colour, 16))
            except Exception as e:               # noqa: BLE001
                panel._note(f"nav icon {key!r} refused — "
                            f"{type(e).__name__}: {e}")
