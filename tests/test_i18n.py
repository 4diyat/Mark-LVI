"""The labels the window shows: complete, consistent, and actually used.

WHY THESE TESTS EXIST
    A translation layer fails quietly. A locale missing one key shows English
    in one corner of the window for months; a template that says {name} in two
    locales and {nmae} in the third raises only when a phone connects, on
    somebody else's machine. So the catalogue is checked here, without Qt:
    the parts that can rot are data, and data can be tested anywhere.

    The last test is the one that keeps this honest rather than decorative: it
    reads ui/window.py and fails if a user-visible string is still hardcoded
    there. Without it, the next button added in a hurry bypasses the catalogue
    and nothing notices.
"""
from __future__ import annotations

import ast
import json
import string
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "core"))

import i18n  # noqa: E402

WINDOW = ROOT / "ui" / "window.py"

# The window is no longer the only file that draws text: the panels that used to
# live inside it (ui/hud_panels.py, ui/audio_devices.py, ui/remote_keys.py,
# ui/providers_overlay.py, ui/confirm_banner.py, ui/hud_canvas.py) carry their
# own `_t(...)` calls now. Checking only window.py would have quietly narrowed
# these two tests to whatever was left behind — which, after the last
# extraction, was nothing at all: window.py stopped calling `label()` entirely
# and `test_every_key_the_window_asks_for_exists` failed on its own sanity
# assertion. That was the test working; this is the fix.
UI_FILES = sorted(p for p in WINDOW.parent.glob("*.py") if p.name != "__init__.py")


def catalogue(locale: str) -> dict[str, str]:
    raw = json.loads((ROOT / "assets" / "i18n" / f"{locale}.json")
                     .read_text(encoding="utf-8"))
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def fields(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template)
            if name}


# ── the catalogue as data ────────────────────────────────────────────────────

def test_every_promised_locale_has_a_file():
    missing = [loc for loc in i18n.LOCALES if not i18n.CATALOG_DIR.joinpath(
        f"{loc}.json").is_file()]
    assert missing == [], f"LOCALES promises {missing} but ships no file"


def test_every_locale_covers_every_key():
    reference = set(catalogue(i18n.DEFAULT_LOCALE))
    holes = {loc: sorted(reference - set(catalogue(loc)))
             for loc in i18n.available() if loc != i18n.DEFAULT_LOCALE}
    holes = {loc: keys for loc, keys in holes.items() if keys}
    assert holes == {}, f"untranslated keys: {holes}"


def test_no_locale_invents_keys_the_reference_lacks():
    reference = set(catalogue(i18n.DEFAULT_LOCALE))
    extras = {loc: sorted(set(catalogue(loc)) - reference)
              for loc in i18n.available() if loc != i18n.DEFAULT_LOCALE}
    extras = {loc: keys for loc, keys in extras.items() if keys}
    assert extras == {}, f"keys nobody reads (typos?): {extras}"


def test_placeholders_match_across_locales():
    """A translation may reorder {name} but not rename or drop it: a dropped
    placeholder is a sentence that silently changes meaning."""
    reference = catalogue(i18n.DEFAULT_LOCALE)
    for loc in i18n.available():
        if loc == i18n.DEFAULT_LOCALE:
            continue
        other = catalogue(loc)
        wrong = {key: (sorted(fields(reference[key])), sorted(fields(text)))
                 for key, text in other.items()
                 if key in reference and fields(text) != fields(reference[key])}
        assert wrong == {}, f"{loc} has mismatched placeholders: {wrong}"


def test_no_label_is_empty_or_left_english_by_accident():
    for loc in i18n.available():
        blank = [key for key, text in catalogue(loc).items() if not text.strip()]
        assert blank == [], f"{loc} has blank labels: {blank}"


def test_the_two_locales_are_not_the_same_file():
    """The specific failure this catches: a locale copied from English and
    never touched, which looks complete to every check above."""
    en, id_ = catalogue("en"), catalogue("id")
    shared = [key for key, text in id_.items() if en.get(key) == text]
    # Symbols and proper nouns legitimately survive untranslated.
    # Legitimately identical: a template that is only a name and a separator,
    # a command to paste, a key prefix, and "SETUP", which Indonesian borrows
    # whole. Everything else must have been looked at.
    identical_by_design = {
        "app.tagline",              # a backronym for JARVIS, in any language
        "ui.phone.no_qr_module",    # `pip install qrcode[pil]`
        "ui.placeholder.key",       # "AIza…" — the shape of a Google key
        "ui.setup.placeholder",     # the same prefix, on the setup screen
        "dialog.title",             # "{name} — {page}"
        # A SEPARATOR WITH NO WORDS IN IT. Board 16's row is the artboard's own
        # "1.4.0 · resmi": every part is a substituted value (the plugin's name,
        # its real version, and the catalogue's word for its trust level), so
        # there is nothing in the template to translate. Identical on purpose,
        # and the two substitutions inside it are NOT. Contrasted with
        # `creative.output` ("OUTPUT") and `ui.audio.heading` ("♪  AUDIO"),
        # which are English strings that happen to be acceptable in Indonesian
        # and are the reason the tolerance below is 2 and not 0.
        "ui.page.plugins.row",      # "{version} · {trust}" — see above
        "ui.page.plugins.row.version_only",   # "{version}" — one substitution, no words
        # Board 09's agenda heading. "Agenda" is a standard Indonesian word
        # (KBBI) spelled exactly like the English one — the card title is the
        # same word both locales show.
        "ui.beranda.agenda.title",
        # Board 05's agenda-row time. The substitution IS the text: a row's
        # "08.00" is a clock face, not a sentence, so both locales render the
        # bare "{when}".
        "ui.briefing.at",
        # Board 03's gauge caption. "CPU" is an acronym no locale translates.
        "ui.kendali.diag.cpu",
        # Board 08's parser sample. The parser matches Indonesian keywords in
        # every locale, so the sentence fed to it is the same string twice.
        "ui.hologram.command.sample",
        # Board 01's measured-rate token. "{fps} fps" — the unit has no
        # Indonesian spelling; the number is the substitution.
        "ui.gestur.pill.fps",
        # Boards 10 & 11's widget names. "Briefing" is an Indonesian loanword
        # (KBBI); "Email" and "Hologram" are loanwords the same way — the dock
        # chip and the refusal name the widget identically in both locales.
        "ui.fokus.names.briefing",
        "ui.fokus.omitted.email",
        "ui.fokus.omitted.hologram",
        # Board 15's second language slot. `b15()` draws "English" — the word
        # Indonesian uses for the language, and the same word English uses. The
        # sibling slot is NOT identical: id says "Indonesia", en says
        # "Indonesian", because those are what each catalogue calls it.
        "ui.page.access.language.en",
        "ui.video.title",           # "▶  {title}"
        "ui.video.heading",         # "▶  VIDEO"
        "ui.setup.panel",           # "◈ SETUP"
        "desktop.menu_edit",       # "Edit" is also standard Indonesian UI terminology
        "trading.quote",            # market notation and placeholders
        "trading.session_asia", "trading.session_london", "trading.session_new_york",  # proper names
        # The tray panel (boards 5/23/26/27/28). These are identical in both
        # locales BY THE ARTBOARD: the mockup draws "JARVIS", "Aktif / Fokus /
        # Senyap", "AUDIT LOG" and a "{t} · {risk} · {state}" template, and
        # translating them would make the panel disagree with the design it
        # was built from. The keys exist in both catalogues so a future locale
        # can translate them; today the user asked for the mockup's words.
        "ui.panel.title", "ui.panel.history.meta", "ui.panel.section.audit",
        "ui.panel.mode.active", "ui.panel.mode.focus", "ui.panel.mode.quiet",
        "ui.panel.page.main",
        # Board 5's navigation tab. "Orb" is the product's own name for the
        # ambient surface (the same word the artboard draws), so it is a proper
        # noun in any locale, not an untranslated copy.
        "ui.panel.nav.orb",
        # Board 22's three presence modes. "Ambient" is the product's own name
        # for the mode — the same word on the artboard, in the menu bar and in
        # `DESIGN-ambient.md` — so translating it would rename a mode the rest
        # of the program already calls Ambient. "Fokus" and "Senyap" are already
        # Indonesian and stay as they are.
        "ui.page.installer.ambient",
        # R18's health panel and R19's transcript role use a product name and
        # technical terms Indonesian keeps as-is: "JARVIS" is the assistant's
        # own name (the backronym `app.tagline` also refers to), and
        # "Provider", "Speaker", "Diagnostics" are borrowed unchanged.
        # Identical on purpose, not a locale copied from English.
        "ui.page.health.provider", "ui.page.health.speaker", "ui.page.health.diagnostics",
        "ui.panel.history.transcript_role_assistant",
        # Board 14's gate-activity fallback: the label is ONLY a substitution —
        # the outcome word the audit log itself wrote ("done", "failed"), in
        # the gate's own vocabulary. There is nothing in the template to
        # translate; the substituted word is deliberately not translated
        # because it names a value the log stores verbatim.
        "ui.page.security.gate.other",
        # Board 16's permission chips. "Audio" is a standard Indonesian
        # loanword (KBBI), the same word both locales show on the chip.
        "ui.page.plugins.chip.audio",
    }
    shared = [key for key in shared
              if any(ch.isalpha() for ch in en[key])
              and key not in identical_by_design]
    assert len(shared) <= 2, f"id.json looks copied from en: {shared}"


# ── label() behaviour ───────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_locale():
    i18n.reload()
    i18n.set_locale("en")
    yield
    i18n.set_locale("en")


def test_label_reads_the_active_locale():
    i18n.set_locale("en")
    en = i18n.label("ui.wake_word")
    i18n.set_locale("id")
    id_ = i18n.label("ui.wake_word")
    assert en != id_ and "KATA BANGUN" in id_


def test_label_substitutes_named_fields():
    i18n.set_locale("en")
    assert i18n.label("ui.phone.connected", name="JARVIS") == \
        "Phone connected — JARVIS ready"


def test_an_unknown_key_is_visible_not_silent():
    """A missing key must not fall back to the key name or to an empty string:
    ⟪…⟫ on screen is a bug report, 'ui.foo' is a mystery."""
    out = i18n.label("ui.does_not_exist")
    assert out == i18n.MARKER.format("ui.does_not_exist")


def test_missing_field_is_flagged_rather_than_raising():
    """Called from a Qt slot while a phone is connecting: a crash there leaves
    the window half-painted, so the label shows the problem instead."""
    out = i18n.label("ui.phone.connected")
    assert "bad-fields" in out and "{name}" in out


def test_a_missing_key_falls_back_to_english_before_the_marker(monkeypatch):
    data = {"ui.broken_key": "Only English has this"}
    monkeypatch.setitem(i18n._loaded, "id", dict(data))
    i18n.set_locale("id")
    assert i18n.label("ui.broken_key") == "Only English has this"


def test_every_call_site_passes_the_fields_its_template_asks_for():
    """The overlay caught this, not a test: board 16 printed the literal
    "… · {version} · {trust} (bad-fields:…)" in a 460 px panel because the
    template asked for `{name}` and the call passed only version and trust.

    `core/i18n.label` degrades to a marker instead of raising — the right
    choice at paint time, and exactly why nothing failed. The mismatch has to
    be caught statically, before the window is drawn.

    This walks every `label`/`_t`/`resolve` call whose key is a literal and
    compares the template's placeholders to the keyword arguments passed. It
    is deliberately blind to keys built at runtime: those can only be checked
    by running the page, which is what the Qt smoke tests do.
    """
    en = json.loads((ROOT / "assets" / "i18n" / "en.json").read_text(encoding="utf-8"))
    fmt = string.Formatter()
    missing = []
    for path in sorted(ROOT.glob("ui/*.py")) + sorted(ROOT.glob("core/*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:                      # generated or deliberately odd
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name not in ("label", "_t", "resolve"):
                continue
            first = node.args[0]
            if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                continue                         # a runtime key: not decidable here
            template = en.get(first.value)
            if template is None:
                continue                         # a missing key is the test above
            needs = {f for _, f, _, _ in fmt.parse(template) if f}
            has = {k.arg for k in node.keywords if k.arg}
            if needs - has:
                missing.append(f"{path.name}:{node.lineno} {first.value} "
                               f"needs {sorted(needs - has)}")
    assert missing == [], "call sites lose their template's fields: " + "; ".join(missing)


@pytest.fixture()
def clean_env(monkeypatch):
    """No locale variables, so a test about resolution is about the resolver.

    Every assertion below used to depend on the machine: the same test passed
    on Linux and failed on the macOS runner, whose LANG is en_US.UTF-8 and whose
    LC_ALL is set as well. `resolve()` consults both, which is the behaviour we
    want and the reason the test must own them.
    """
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)


def test_resolve_accepts_the_shapes_a_real_environment_uses(clean_env):
    assert i18n.resolve("id") == "id"
    assert i18n.resolve("id_ID.UTF-8") == "id"
    assert i18n.resolve("id-ID") == "id"


def test_resolve_prefers_the_caller_over_the_environment(monkeypatch):
    # The environment is CLEARED first. It was not, and this passed on Linux and
    # failed on the macOS runner, whose LANG is already en_US.UTF-8 while LC_ALL
    # is set too — so `resolve(None)` answered 'en' and the test read as a bug in
    # the resolver. A test about the environment has to own the environment.
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "id_ID.UTF-8")
    assert i18n.resolve("en") == "en"        # an explicit choice wins
    assert i18n.resolve(None) == "id"        # otherwise the environment speaks


def test_with_no_environment_at_all_it_is_english(monkeypatch):
    """The floor: a container with no locale variables must not resolve to a
    marker or to an arbitrary locale."""
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)
    assert i18n.resolve(None) == "en"


def test_a_broken_catalogue_file_does_not_stop_the_window(monkeypatch, tmp_path):
    monkeypatch.setattr(i18n, "CATALOG_DIR", tmp_path)
    (tmp_path / "en.json").write_text("{not json", encoding="utf-8")
    i18n.reload()
    assert i18n.label("ui.on") == i18n.MARKER.format("ui.on")


def test_missing_and_extra_report_the_difference(monkeypatch):
    monkeypatch.setitem(i18n._loaded, "xx", {"ui.on": "ON", "extra.key": "?"})
    assert "ui.wake_word" in i18n.missing("xx")
    assert i18n.extra("xx") == ["extra.key"]


# ── the window actually goes through it ─────────────────────────────────────

QT_LABEL_CALLS = {"setText", "setWindowTitle", "setPlaceholderText",
                  "setToolTip", "addItem", "setTitle", "setStatusTip"}

# Strings that are allowed to stay literal at a Qt call site, each for a reason
# that is not "we ran out of time".
LITERALS_OK = {
    "AIza…",                 # a key prefix, not a phrase
    "—", "✓", "▶  ", "»", "FINISH  →",  # punctuation and glyph scaffolding (below)
    "pip install\nqrcode[pil]",     # a command to paste, identical everywhere
}


def hardcoded_labels() -> list[str]:
    """Every user-visible string passed straight to a Qt setter.

    Deliberately conservative: it looks only at the arguments of the calls a
    label reaches the screen through, so log lines, dict values and
    strftime patterns are not mistaken for UI text.
    """
    found = []
    for path in UI_FILES:
        found.extend(_hardcoded_in(path))
    return found


def _hardcoded_in(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in QT_LABEL_CALLS):
            continue
        for arg in node.args:
            if isinstance(arg, ast.JoinedStr):        # f-string: cannot be a
                continue                              # catalogue key anyway
            if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                continue
            text = arg.value
            if not text.strip() or text in LITERALS_OK:
                continue
            if not any(ch.isalpha() for ch in text):
                continue                              # separators, arrows
            # The second argument of addItem is the VALUE a combo box stores,
            # not a label: "after"/"before"/"1" are config keys, and
            # translating them would break the setting they select. Skipped by
            # position, not by content, so a genuinely hardcoded label
            # ("no"/"yes" in a first argument) is still caught.
            if node.func.attr == "addItem" and len(node.args) > 1 and arg is node.args[1]:
                continue
            found.append(f"line {arg.lineno}: {node.func.attr}({text!r})")
    return sorted(found)


def test_the_window_has_no_hardcoded_user_visible_strings():
    remaining = hardcoded_labels()
    assert remaining == [], (
        "these strings never reach the translation catalogue — pass a key to "
        "i18n.label() instead:\n  " + "\n  ".join(remaining))


def test_every_key_the_ui_asks_for_exists():
    """The other direction: a key spelled wrong in a panel is a ⟪…⟫ the user
    sees and nobody tests.

    Over every module in `ui/`, not just the window — see UI_FILES. The aliases
    are `_t` in the newer modules and a bare `label` in the older ones, so both
    spellings are read.
    """
    asked = set()
    for path in UI_FILES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("label", "_t") and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                asked.add(node.args[0].value)
    assert asked, "no ui/ module calls label()/_t() — is the wiring missing?"
    missing = sorted(asked - set(catalogue(i18n.DEFAULT_LOCALE)))
    assert missing == [], f"ui/ asks for keys nobody wrote: {missing}"


def test_the_suite_passes_in_any_locale():
    """A guard against the class, not the instance.

    Two tests here were written on a machine with no locale variables and read
    as bugs in the resolver on a runner that sets both LANG and LC_ALL. The
    cheap way to keep that from recurring is to make the question explicit:
    this file is run once more with a non-English environment, in a subprocess,
    and it has to pass.
    """
    import os
    import subprocess
    import sys
    here = Path(__file__).resolve()
    env = dict(os.environ, LANG="id_ID.UTF-8", LANGUAGE="id:en",
               PYTHONPATH=os.pathsep.join(sys.path))
    env.pop("LC_ALL", None)
    # `-k not ...` is not decoration: without it this test spawns itself, which
    # spawns itself, and the first run of it did exactly that for 300 s.
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         "-k", "not test_the_suite_passes_in_any_locale", str(here)],
        capture_output=True, text=True, env=env, cwd=str(here.parent.parent),
        timeout=300)
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]
