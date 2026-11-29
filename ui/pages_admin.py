"""Boards 14, 15, 16, 18, 21 and 22 — security, accessibility, plugins, the
light-theme privacy page, the brand sheet, and the first-run mode choice.

WHAT EACH OF THESE CAN HONESTLY DO, IN ONE LINE

  14 Keamanan      three risk levels from `core/risk_policy` — real; guest mode and
                   the OS-control switch are not built and the page says so.
  15 Aksesibilitas the language switch is real (`core/i18n.set_locale`); text size
                   is real (a stored scale the panel applies); reduced motion is
                   real (the orb honours it). Custom gestures are not.
  16 Plugin        built and painted by `ui.plugin_panel` from the runtime
                   registry; phone sync is not connected to this page.
  18 Tema terang   the same permission content board 6 draws, in the light palette.
  21 Brand         read from the program's own palette and orb states, so the sheet
                   cannot describe colours the build does not use.
  22 Installer     the mode choice is real (`set_presence`, persisted); there is no
                   dependency-install UI, and the page does not pretend there is.

WHY THE PAGE NUMBERS ARE IN THE DOCSTRING
    The tests check this module against `ui/page_registry.py`, and a reader
    checking a page against the design sheet needs the number to hand.
"""
from __future__ import annotations

from ui.board_geometry import BOARDS
from ui.tray_pages import GEOMETRY, PALETTES, _at

from ui.page_kit import MARGIN, at, text_box


def _safe(call, default):
    try:
        return call()
    except Exception as e:                       # noqa: BLE001
        print(f"[JARVIS] halaman tidak bisa membaca — {type(e).__name__}: {e}")
        return default


# ── board 14: the three levels ──────────────────────────────────────────────

LEVEL_KEYS = (
    ("safe", "ui.page.security.level.safe", "ui.page.security.level.safe.note"),
    ("medium", "ui.page.security.level.medium", "ui.page.security.level.medium.note"),
    ("risky", "ui.page.security.level.risky", "ui.page.security.level.risky.note"),
)


def levels() -> tuple:
    """The three levels as the panel draws them, from `core.risk_policy`.

    THE NAMES COME FROM THE MODULE THAT DECIDES, not from this file: if a level
    were renamed there, a page with its own copy would go on drawing the old
    three and a user would see a level the gate never returns.
    """
    from core import risk_policy

    return tuple((str(level).lower(), name, note)
                 for (level, name, note), level in zip(LEVEL_KEYS, risk_policy.LEVELS))


def level_counts() -> dict:
    """How many registered actions sit at each level. Real, and it is a fact.

    `risk_policy.registered()` is the table the execution gate reads, so this
    count is the number of actions that would be treated that way if called
    now — not a description of the design.
    """
    from core import risk_policy

    counts = {level: 0 for level in risk_policy.LEVELS}
    for level in _safe(lambda: risk_policy.registered().values(), {}) or ():
        if level in counts:
            counts[level] += 1
    return counts


def gate_activity(limit: int = 3) -> list[dict]:
    """What the execution gate actually did, newest first.

    THE ARTBOARD'S AKTIVITAS GERBANG LISTS TOOLS WITH STATES — "screen_process
    — Diizinkan", "os_control — Menunggu konfirmasi". Those states exist: every
    classified call is recorded by `core.action_gate` into the audit log with
    tool, level and outcome. This reads that log — the same records the
    privacy page exports — and translates the outcome into one of three
    states the page can colour: allowed (requested/done/run/unverified),
    awaiting (awaiting/held — a person still has to press something), failed.
    An unreadable log is an empty list, not a fiction.
    """
    from core import audit_log

    allowed = {"requested", "done", "run", "unverified"}
    waiting = {"awaiting", "held"}
    rows: list[dict] = []
    try:
        entries = audit_log.shared().entries(limit * 8) or []
    except Exception:  # noqa: BLE001 - a broken log must not break the page
        return []
    for entry in reversed(entries):          # the log is oldest-first
        tool = str(entry.get("tool", "") or "")
        if not tool:
            continue
        outcome = str(entry.get("outcome", "") or "")
        if outcome in allowed:
            state = "allowed"
        elif outcome in waiting:
            state = "awaiting"
        elif outcome == "failed":
            state = "failed"
        else:
            state = "other"
        rows.append({"tool": tool, "outcome": outcome, "state": state})
        if len(rows) >= limit:
            break
    return rows


# ── board 15: accessibility ─────────────────────────────────────────────────

TEXT_SCALES = (1.0, 1.15, 1.3)
TEXT_SCALE_KEY = "ui_text_scale"


def text_scale() -> float:
    """The stored text scale, clamped to the three the page offers."""
    def read():
        from memory.config_manager import load_api_keys

        value = float(load_api_keys().get(TEXT_SCALE_KEY, 1.0))
        return min(TEXT_SCALES, key=lambda s: abs(s - value))

    return float(_safe(read, 1.0))


def set_text_scale(scale) -> bool:
    """Store a text scale. Unknown values snap to the nearest offered one.

    `"next"` CYCLES, because the artboard draws a SLIDER and this panel has no
    drag handling: pressing the track is the one gesture available, and a
    control that always set the same value would be a slider that only ever
    slides one way. The knob and the "Sedang · 14 px" line show where it
    landed, which is what a slider is for.
    """
    if str(scale).strip().lower() == "next":
        current = text_scale()
        index = min(range(len(TEXT_SCALES)),
                    key=lambda i: abs(TEXT_SCALES[i] - current))
        scale = TEXT_SCALES[(index + 1) % len(TEXT_SCALES)]
    nearest = min(TEXT_SCALES, key=lambda s: abs(s - float(scale)))
    return bool(_safe(lambda: _write({TEXT_SCALE_KEY: nearest}), False))


def _write(values: dict) -> bool:
    from memory.config_manager import set_config_values

    return bool(set_config_values(**values))


MOTION_KEY = "reduce_motion"


def reduced_motion() -> bool:
    """Whether the orb has been told to stop animating.

    A CONFIG FLAG, READ BY THE ORB. `ui/orb_paint` already draws a still orb
    (board 5b's "Senyap" state is a dotted, unglowing ring), so this is not a new
    visual: it is the same still frame, chosen by the user instead of by the
    mode. The flag lives in the config file so it survives a restart, and the
    orb reads the same key — a page with its own copy of the answer would let
    the orb pulse while the page said "dikurangi".
    """
    def read():
        from memory.config_manager import load_api_keys

        return bool(load_api_keys().get(MOTION_KEY, False))

    return bool(_safe(read, False))


def set_reduced_motion(on: bool) -> bool:
    """Store the preference. Returns whether the file accepted it."""
    return bool(_safe(lambda: _write({MOTION_KEY: bool(on)}), False))


def languages() -> list[str]:
    """Every locale the catalogues actually ship."""
    from core import i18n

    return list(_safe(i18n.available, ["en"]))


def active_language() -> str:
    from core import i18n

    return str(_safe(i18n.active_locale, "en"))


def set_language(code: str) -> str:
    """Switch the UI locale. Returns what is active afterwards.

    RETURNS THE ACTIVE LOCALE AND NOT A BOOL, because `set_locale` answers with
    the locale it resolved — which is not always the one asked for. A page that
    showed a checkmark on the requested code would be showing a choice the
    program did not take.
    """
    from core import i18n

    return str(_safe(lambda: i18n.set_locale(code), active_language()))


# ── board 16: plugins ───────────────────────────────────────────────────────

def _plugin_label(name: str) -> str:
    """The catalogue key for a plugin id. See `ui/plugin_labels.py`.

    The table moved out of this file when it took the page past its 600-line
    ceiling — a lookup is not page logic.
    """
    from ui.plugin_labels import label_for

    return label_for(name)


def plugin_rows() -> list[dict]:
    """Every plugin with a manifest, its description, and its real on/off.

    WHY THE MANIFESTS AND NOT `discover_plugins`: that function needs the set of
    core tool names to detect collisions, and it IMPORTS each plugin module to
    validate it. A settings page must not import and run thirteen plugin files
    to draw a list; it reads the declared name and description, which is what
    the row shows.

    THE DEFAULT MATCHES THE LOADER'S RULE: a plugin that declared permissions is
    off until asked (`default=False`), one without a manifest is on. A page that
    defaulted everything to on would invite a click on a plugin the loader is
    refusing.
    """
    from pathlib import Path

    def scan():
        from memory.config_manager import get_plugin_enabled

        root = Path(__file__).resolve().parent.parent / "plugins"
        rows = []
        for manifest in sorted(root.glob("*.json")):
            import json

            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            name = str(data.get("name") or manifest.stem)
            declared = bool(data.get("permissions"))
            rows.append({
                "name": name,
                # THE ROW SHOWS A NAME AND A VERSION PAIR, as board 16 does
                # ("Penjadwal" over "1.4.0 · resmi"). A manifest carries the
                # module id, the version and whether it declared permissions —
                # NOT a display name and NOT whether it is "resmi". So the pair
                # is built from those three facts: the catalogue's name for the
                # id where one exists (and the id where it does not, so nothing
                # is invented), the real version, and "resmi" only when the
                # plugin declares no permissions — the loader's own distinction
                # between a sandboxed plugin and one that asks for the machine.
                "label": _plugin_label(name),
                "version": str(data.get("version") or ""),
                # THE SECOND LINE IS THE VERSION AND THE SECURITY LEVEL, both
                # of which the manifest states. It is NOT "resmi · pihak
                # ketiga": this build has no notion of an official plugin —
                # all fifteen carry `author: MARK-LVI` and all fifteen declare
                # permissions, so a rule of "official when it declares none"
                # would print "third party" on every row, a claim about
                # provenance the manifest cannot support. `level` (safe /
                # medium / risky) is what `plugins/*.json` actually says about
                # how much a plugin is trusted, and it is what the loader acts
                # on. The artboard's layout holds; the word in it is real.
                "level": ("ui.page.plugins.level." + str(data.get("level") or "medium")
                          if str(data.get("level") or "medium")
                          in ("safe", "medium", "risky") else ""),
                "description": str(data.get("description") or ""),
                "on": bool(get_plugin_enabled(name, default=not declared)),
                "declared": declared,
            })
        return rows

    return list(_safe(scan, []))


def set_plugin(name: str, on: bool) -> bool:
    """Turn one plugin on or off, through the loader's own store."""
    def write():
        from memory.config_manager import save_plugin_enabled

        return bool(save_plugin_enabled(str(name), bool(on)))

    return bool(_safe(write, False))


# ── board 21: the brand sheet ───────────────────────────────────────────────

def palette_swatches() -> list[tuple[str, str]]:
    """The dark palette, from the table the panel paints with."""

    names = ("base", "panel", "card", "line_accent", "accent", "text", "muted",
             "warn")
    pal = PALETTES["dark"]
    return [(key, str(pal[key])) for key in names if key in pal]


def orb_states() -> list[tuple[str, str]]:
    """The four tray states, in the colours `ui/orb_paint` gives them.

    READ FROM THE PAINTER so the sheet cannot describe a colour the program does
    not use. Board 21 draws four states and calls them by name; this returns the
    same four with the palette entry behind each.
    """
    def read():

        pal = PALETTES["dark"]
        return [("ui.page.brand.state.idle", str(pal.get("muted", ""))),
                ("ui.page.brand.state.listening", str(pal.get("accent", ""))),
                ("ui.page.brand.state.working", str(pal.get("accent", ""))),
                ("ui.page.brand.state.attention", str(pal.get("warn", "")))]

    return list(_safe(read, []))


# ── board 22: the first-run mode choice ─────────────────────────────────────

INSTALL_MODES = (
    ("active", "ui.page.installer.ambient", "ui.page.installer.ambient.note"),
    ("focus", "ui.page.installer.focus", "ui.page.installer.focus.note"),
    ("quiet", "ui.page.installer.quiet", "ui.page.installer.quiet.note"),
)


def modes() -> tuple:
    """The three presence modes, as board 22 draws them."""
    return INSTALL_MODES


def apply_mode(mode: str) -> bool:
    """Set the presence mode the first-run page was asked for.

    THROUGH `presence_mode`, WHICH IS ALSO WHAT THE PANEL'S SEGMENT AND THE ORB
    MENU CALL — so choosing a mode here is the same act as choosing it anywhere
    else, and it persists the same way.
    """
    def write():
        from core import presence_mode

        return bool(presence_mode.set_mode(str(mode)))

    return bool(_safe(write, False))


# ── Qt ───────────────────────────────────────────────────────────────────────

def build_security(panel, page) -> None:
    """Board 14, transcribed from `b14()`.

    THE NUMBERS ARE THE DRAWING'S, AND THE FIRST VERSION'S WERE NOT. It used a
    66 px pitch where the artboard draws 76 — three rows of 64 px cards at
    y=302, 378, 454 — so the third level sat 30 px high and the OS-control card
    overlapped it. `tests/test_board_conformance.py` compares this page with the
    generated table.

    THE TWO ABSENCES STAY AND ARE NAMED IN PLACE. b14 draws "MODE TAMU" with a
    toggle and a "Kontrol OS dinonaktifkan" card. 06a's guest mode is deleted by
    ruling and no OS control exists, so the page draws the section header and
    one sentence saying both are absent — in the same band the artboard gives
    them, not dropped and not faked.
    """
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLabel, QPushButton

    from ui.tray_pages import _at

    page.hide()
    panel._pages["security"] = page
    geo = BOARDS["security"]

    # The three risk cards, read from the drawing: 412x64 at pitch 76. The
    # artboard puts an LED dot at each card's left edge and the count inside
    # the second line ("Aman — 12 aksi berjalan"), so the name and note move
    # right of the dot and the separate count label is folded into the note.
    cards = [r for r in geo["rects"] if r[2] == 412 and r[3] == 64]
    panel._labels["sec_levels_header"] = at(page, QLabel, text_box(24, 288, 10, width=240), "")
    for index, (x, y, w, h, _r) in enumerate(cards):
        panel._labels[f"sec_card:{index}"] = _at(page, QLabel, x, y, w, h, "")
        panel._labels[f"sec_led:{index}"] = _at(page, QLabel, x + 16, y + 27, 10, 10, "")
        panel._labels[f"sec_name:{index}"] = _at(page, QLabel, x + 36, y + 12, 300, 20, "")
        panel._labels[f"sec_note:{index}"] = _at(page, QLabel, x + 36, y + 34, 320, 18, "")
        # THE GLYPH b14 draws at the card's right edge (mx=404): a tick for
        # Aman, an undo arrow for Sedang, an exclamation for Berisiko. The
        # card had the name, note and count but never the marker that says
        # which level's policy the row carries. Drawn at the artboard's
        # coordinate, in the level's own colour.
        panel._labels[f"sec_glyph:{index}"] = _at(page, QLabel, x + 396, y + 22, 30, 28, "")

    # AKTIVITAS GERBANG: the artboard lists tools with their gate states —
    # "screen_process — Diizinkan ●", "os_control — Menunggu konfirmasi ●".
    # The states are real: `pages_admin.gate_activity()` reads the audit log
    # the execution gate writes for every classified call. Three rows, one
    # LED each; the painter fills names, states and colours.
    panel._labels["sec_gate_header"] = _at(page, QLabel, 24, 522, 240, 16, "")
    for index in range(3):
        y = 536 + index * 20
        panel._labels[f"sec_gate_led:{index}"] = _at(page, QLabel, 24, y + 4, 8, 8, "")
        panel._labels[f"sec_gate_name:{index}"] = _at(page, QLabel, 40, y, 200, 16, "")
        state = _at(page, QLabel, 234, y, 150, 16, "")
        state.setAlignment(Qt.AlignmentFlag.AlignRight)
        panel._labels[f"sec_gate_state:{index}"] = state

    # OS-CONTROL: the physical switch stays — gated by the policy, confirmed
    # by a keystroke — but as one compact row under the gate activity, the
    # band the artboard keeps for gate state. The row states the state; the
    # confirm button appears only while the switch is off.
    panel._labels["sec_os"] = _at(page, QLabel, 24, 594, 412, 36, "")
    os_toggle = QPushButton("", page)
    os_toggle.setGeometry(378, 601, 40, 22)
    os_toggle.setCheckable(True)
    os_toggle.setObjectName("sec_os_toggle")
    os_toggle.clicked.connect(
        lambda checked: panel._call("os_control_toggle"))
    panel._buttons["sec_os_toggle"] = os_toggle
    os_confirm = QPushButton("", page)
    os_confirm.setGeometry(236, 600, 130, 24)
    os_confirm.setObjectName("sec_os_confirm")
    os_confirm.clicked.connect(lambda: panel._call("os_control_confirm"))
    panel._buttons["sec_os_confirm"] = os_confirm

    # THE ARTBOARD'S CLOSING NOTE, word for word: guest mode is gone and the
    # voice gate replaced it. (The old note also claimed OS control had no
    # backend — it does now, the row above is it.)
    panel._labels["sec_note_bottom"] = _at(page, QLabel, 24, 634, 412, 26, "")
    panel._labels["sec_note_bottom"].setWordWrap(True)

    # VERIFIKASI SUARA takes the deleted guest-mode card at (24,190,412,66).
    # The guest-mode switch itself is deleted by ruling and its dot at
    # (378,216) is enforced absent by the conformance test; the voice switch
    # sits clear of that dot, inside the card the artboard already draws.
    panel._labels["va_card"] = _at(page, QLabel, 24, 190, 412, 66, "")
    panel._labels["va_header"] = at(page, QLabel, text_box(24, 198, 10, width=240), "")
    panel._labels["va_status"] = at(page, QLabel, text_box(24, 214, 10, width=340), "")
    # The artboard's status pill, hard against the card's top-right corner:
    # "Terverifikasi" when the voice gate is on and enrolled, "Nonaktif"
    # otherwise. The painter sets the word and the colours.
    pill = _at(page, QLabel, 320, 196, 98, 20, "")
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    panel._labels["va_pill"] = pill
    toggle = QPushButton("", page)
    toggle.setGeometry(378, 226, 40, 22)
    toggle.setCheckable(True)
    toggle.setObjectName("va_toggle")
    toggle.clicked.connect(
        lambda checked: panel._call("voice_auth_toggle", bool(checked)))
    panel._buttons["va_toggle"] = toggle
    enroll = QPushButton("", page)
    enroll.setGeometry(24, 242, 120, 22)
    enroll.setObjectName("va_enroll")
    enroll.clicked.connect(lambda: panel._call("voice_auth_enroll"))
    panel._buttons["va_enroll"] = enroll
    delete = QPushButton("", page)
    delete.setGeometry(156, 242, 120, 22)
    delete.setObjectName("va_delete")
    delete.clicked.connect(lambda: panel._call("voice_auth_delete"))
    panel._buttons["va_delete"] = delete


def build_plugins(panel, page) -> None:
    from ui.plugin_panel import build_plugins as build
    build(panel, page)


def build_health(panel, page) -> None:
    """Board 5.2: the Health / Status page (R18).

    Five cards read the application's own condition — the active provider
    (quota, latency), the audio devices (microphone, speaker), the camera,
    and the machine (CPU/memory) — and a Diagnostics button runs the existing
    diagnostic tool and states the result in one line. The verdicts come from
    `core.health` (pure policy) fed by `actions.health` (the real readers);
    this builder only lays out the cards. A card that cannot be read is
    reported as a warning, never as healthy: this page exists to stop the
    assistant claiming a condition it does not have.
    """
    from PyQt6.QtWidgets import QLabel, QPushButton

    page.hide()
    panel._pages["health"] = page
    g = GEOMETRY
    panel._labels["hl_head"] = at(page, QLabel, g["hl_head"], "")
    panel._labels["hl_sub"] = at(page, QLabel, g["hl_sub"], "")
    for index, key in enumerate(("provider", "microphone", "speaker",
                                 "camera", "system")):
        y = g["hl_rows_y"] + index * g["hl_pitch"]
        panel._labels[f"hl_{key}_card"] = _at(page, QLabel, 24, y, 412,
                                              g["hl_card_h"], "")
        panel._labels[f"hl_{key}_name"] = _at(page, QLabel, 44, y + 10, 200, 18, "")
        panel._labels[f"hl_{key}_detail"] = _at(page, QLabel, 44, y + 32, 340, 18, "")
        panel._labels[f"hl_{key}_status"] = _at(page, QLabel, 386, y + 23, 14, 14, "")
    panel._buttons["hl_diag"] = QPushButton("", page)
    panel._buttons["hl_diag"].setGeometry(*g["hl_diag"])
    panel._buttons["hl_diag"].clicked.connect(lambda: panel._call("health_diagnostics"))
    panel._labels["hl_diag_result"] = _at(page, QLabel, *g["hl_diag_result"], "")
    panel._labels["hl_diag_result"].setWordWrap(True)


def build_brand(panel, page) -> None:
    """Board 21: swatches and the four tray states, read from the program."""
    from PyQt6.QtWidgets import QLabel


    page.hide()
    panel._pages["brand"] = page
    g = GEOMETRY
    for index, (_key, colour) in enumerate(palette_swatches()):
        column, row = index % 4, index // 4
        swatch = _at(page, QLabel, 24 + column * 104, 100 + row * 76, 96, 48, "")
        swatch.setStyleSheet(f"background:{colour};border-radius:8px;")
        panel._labels[f"br_swatch:{index}"] = swatch
        panel._labels[f"br_hex:{index}"] = _at(
            page, QLabel, 24 + column * 104, 152 + row * 76, 96, 16, colour)
    panel._labels["br_icons_header"] = at(page, QLabel, g["br_icons_h"], "")
    for index, (name_key, colour) in enumerate(orb_states()):
        dot = _at(page, QLabel, 40 + index * 100, 300, 20, 20, "")
        dot.setStyleSheet(f"background:{colour};border-radius:10px;")
        panel._labels[f"br_state:{index}"] = dot
        label = _at(page, QLabel, 24 + index * 100, 326, 96, 32, "")
        label._key = name_key
        panel._labels[f"br_state_name:{index}"] = label
    panel._labels["br_app_note"] = at(page, QLabel, g["br_app"], "")
    panel._labels["br_spec"] = at(page, QLabel, g["br_spec"], "")


def build_installer(panel, page) -> None:
    """Board 22: three modes, one real choice, and a dependency installer.

    Below the three mode rows sits the installer strip: a status label and an
    "Install dependencies" button. The button builds an :class:`InstallPlan`
    from the live config, reviews it, and drives the approved plan through the
    real installer. The status label states how many packages are pending or
    that everything is already present — never a fake progress bar.
    """
    from PyQt6.QtWidgets import QLabel, QPushButton

    page.hide()
    panel._pages["installer"] = page
    g = GEOMETRY
    panel._labels["in_sub"] = at(page, QLabel, g["in_sub"], "")
    for index, (_mode, name_key, note_key) in enumerate(modes()):
        y = g["in_rows_y"] + index * 96
        panel._labels[f"in_name:{index}"] = _at(page, QLabel, MARGIN + 18, y + 12,
                                                300, 20, "")
        panel._labels[f"in_note:{index}"] = _at(page, QLabel, MARGIN + 18, y + 36,
                                                360, 32, "")
        panel._labels[f"in_name:{index}"]._key = name_key
        panel._labels[f"in_note:{index}"]._key = note_key
        button = QPushButton("", page)
        button.setGeometry(340, y + 20, 76, 30)
        button.clicked.connect(
            lambda _checked=False, i=index: panel._call("install_mode", i))
        panel._buttons[f"in_pick:{index}"] = button

    # THE INSTALLER STRIP, in the free band under the mode rows.
    panel._labels["in_status_header"] = at(page, QLabel, text_box(24, 404, 10, width=240), "")
    panel._labels["in_status"] = _at(page, QLabel, 24, 420, 412, 60, "")
    install_button = QPushButton("", page)
    install_button.setGeometry(24, 484, 200, 30)
    install_button.setObjectName("in_install")
    install_button.clicked.connect(lambda: panel._call("installer_run"))
    panel._buttons["in_install"] = install_button


__all__ = ["INSTALL_MODES", "LEVEL_KEYS", "MOTION_KEY", "TEXT_SCALES",
           "TEXT_SCALE_KEY",
           "active_language", "apply_mode", "build_brand",
           "build_health", "build_installer", "build_plugins", "build_security",
           "languages", "level_counts", "levels", "modes", "orb_states",
           "palette_swatches", "plugin_rows", "reduced_motion", "set_language",
           "set_plugin", "set_reduced_motion", "set_text_scale", "text_scale"]
