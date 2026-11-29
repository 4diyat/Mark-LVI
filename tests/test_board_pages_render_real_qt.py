"""R23 — offscreen render: every board page, in all three themes.

WHAT THIS VERIFIES
    The same pages, in dark, light and high-contrast, draw the SAME ELEMENTS —
    the same labels and the same buttons. The comparison is over element text,
    not pixels: a theme changes colours, never which words a page shows or which
    controls it offers. A theme that hid a control, or dropped a label, would
    show up as a set difference here while a pixel diff would only say "it
    looks different".

WHAT THIS TEST CANNOT DO
    It runs only where PyQt6 and its system libraries are installed. Elsewhere
    it skips (exit 77), which is the honest limit of every `*_real_qt` test in
    this suite: the rendered pixels are a human step on a machine with a
    display, and the element-set comparison is the deterministic half that
    belongs in CI. It does NOT check that the colours are the right colours —
    that is `test_theme_contrast`'s WCAG math and `test_board_18_light_theme`.
"""
import os
import subprocess
import sys

import pytest


_RENDER_CODE = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from core import i18n
from ui import tray_paint
from ui.tray_panel import TrayPanel
from ui.page_registry import ALL_PAGES

i18n.set_locale('id')
app = QApplication([])
panel = TrayPanel({})
assert panel.open()


def _key(text: str) -> str:
    """The WORDS a page shows, minus the two texts that carry the theme.

    The status chip embeds the theme's accent hex inside a <span> (the dot
    changes colour with the theme — the artboard draws it that way), and the
    theme toggle names the side it is on ("D"/"L"). Both are theme STATE, not
    theme-dependent content, so the comparison reads through them.
    """
    import re

    if text in ("D", "L"):
        return "theme"
    if text.startswith(("Kontras tinggi", "Kontras standar",
                        "High contrast", "Standard contrast")):
        # The contrast note names the level that is ON — state, like the
        # theme letter. The high-contrast run flips it by design.
        return "contrast note"
    return re.sub(r"<[^>]+>", "", text).strip()


def elements():
    """Every label and button text the panel can show, across all pages."""
    texts = set()
    for name in ALL_PAGES:
        assert panel.set_page(name)
        tray_paint.paint(panel, panel.snapshot)
        app.processEvents()
        # The labels dict also holds CONTAINERS (the memory list's scroll
        # viewport) and FIELDS (the search QLineEdit) — shape-tolerant read,
        # because the comparison is over the words a page shows.
        for label in panel._labels.values():
            text = label.text().strip() if hasattr(label, "text") else ""
            if text:
                texts.add(_key(text))
        for button in panel._buttons.values():
            text = button.text().strip()
            if text:
                texts.add(_key(text))
    return texts


# The three themes. `high` is a modifier on the base theme, applied the way the
# access page applies it.
panel.set_theme('dark')
dark_sheet = panel._window.styleSheet()
dark = elements()
panel.set_theme('light')
light = elements()
panel.set_high_contrast(True)
high = elements()
high_sheet = panel._window.styleSheet()

# Same elements in all three themes — colours change, the page does not.
assert dark == light, (
    'light theme changed the elements: '
    f'only-dark={sorted(dark - light)} only-light={sorted(light - dark)}')
assert dark == high, (
    'high contrast changed the elements: '
    f'only-dark={sorted(dark - high)} only-high={sorted(high - dark)}')

# And the panel actually rendered something, or the comparison is vacuous.
assert len(dark) > 20, f'only {len(dark)} element texts rendered'

# The stylesheet really does differ between dark and high contrast — the
# elements are the same, the colours are not.
assert dark_sheet != high_sheet, 'dark and high-contrast sheets are identical'
'''


def test_board_pages_render_the_same_elements_in_all_three_themes():
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    result = subprocess.run([sys.executable, '-c', _RENDER_CODE], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
