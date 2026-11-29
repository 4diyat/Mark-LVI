"""Capture the surfaces `main.py` actually boots, offscreen, synthetic state.

Run with QT_QPA_PLATFORM=offscreen. This drives the REAL `main.main()` —
single-instance claim, application shell, `lifecycle.start_interface`, the
keyless runner thread that opens the setup screen — with ONE substitution:
`main._run_event_loop` is replaced by a pump that lets the surfaces settle,
grabs every window the boot raised, opens the tray panel the way a left
click on the tray icon does, captures its pages, and quits.

The state is a throwaway (`JARVIS_STATE_DIR` + an empty config read): the
capture is keyless, touches neither the user's key nor their memory, and
sends nothing anywhere. The sounddevice binding is stubbed the way the app's
own test suite stubs it (`tests/test_no_microphone.py`); every other import
is the real package.

These are application screenshots of the real widgets. They are NOT proof of
native hotkeys, audio, camera, OS permissions, or a desktop compositor.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TEMP = tempfile.mkdtemp(prefix="jarvis-capture-")
os.environ["JARVIS_STATE_DIR"] = _TEMP

OUT = ROOT / "design" / "snapshots"

PAGE_KEYS = ("main", "more", "memory", "routines", "security", "plugins",
             "health")


def pump(app, ms):
    from PyQt6.QtTest import QTest

    QTest.qWait(ms)
    app.processEvents()


def repaint(panel, *, quiet=False):
    from ui import tray_paint

    try:
        tray_paint.paint(panel, panel.snapshot)
    except Exception as exc:                           # noqa: BLE001
        if not quiet:
            print(f"paint: {type(exc).__name__}: {exc}")


def grab(widget, name, manifest):
    path = OUT / f"sesi-{name}.png"
    if widget.grab().save(str(path)):
        manifest.append(str(path.relative_to(ROOT)))
    else:
        print(f"GAGAL: {path}")


def capture(app, shell, manifest):
    """Everything the boot raised, then the panel's pages, dark and light."""
    from PyQt6.QtWidgets import QApplication

    seen = set()
    for window in QApplication.topLevelWidgets():
        if not window.isVisible() or not window.windowTitle() \
                and not window.objectName():
            continue
        name = window.objectName() or "window"
        if name in seen:
            name = f"{name}-{len(seen)}"
        seen.add(name)
        grab(window, f"boot-{name}", manifest)

    from ui import tray_panel_wiring

    if not tray_panel_wiring.open_panel(shell):
        print("panel tidak bisa dibuka")
        return
    panel = shell._panel
    pump(app, 300)
    grab(panel._window, "panel-main", manifest)
    # THE PLUGINS PAGE NEEDS A REGISTRY TO HONESTLY DRAW. The capture boot has
    # no plugin directory, so the page would say "tidak tersedia" — true, and
    # useless for comparing against the artboard's cards. These rows are the
    # shape `list_for_ui()` returns, versions and levels included; nothing
    # here touches the real registry.
    panel._actions["plugins_list"] = lambda: [
        dict(name="code_editor", valid=True, enabled=True, permissions=[],
             error="", description="Penyunting kode", version="1.4.0",
             level="safe"),
        dict(name="image_editor", valid=True, enabled=False, permissions=["files"],
             error="", description="Penyunting gambar", version="2.1.0",
             level="medium"),
        dict(name="terminal-trading", valid=True, enabled=False,
             permissions=["network", "files", "shell"], error="",
             description="Papan perdagangan terminal", version="0.9.2",
             level="risky"),
        dict(name="ssh_manager", valid=True, enabled=False,
             permissions=["network", "shell"], error="",
             description="Manajer SSH", version="", level=""),
        dict(name="security_camera", valid=True, enabled=False,
             permissions=["input"], error="", description="Kamera keamanan",
             version="1.0.0", level="safe"),
        dict(name="visualize_data", valid=True, enabled=False,
             permissions=["files"], error="", description="Visual data",
             version="", level="safe"),
    ]
    for key in PAGE_KEYS[1:]:
        if not panel.set_page(key):
            print(f"set_page({key!r}) DITOLAK; notes:", panel.notes)
            continue
        pump(app, 120)
        repaint(panel, quiet=True)
        pump(app, 60)
        grab(panel._window, f"panel-{key}", manifest)
    panel.set_theme("light")
    for key in ("voice", "security"):
        if panel.set_page(key):
            pump(app, 120)
            repaint(panel, quiet=True)
            pump(app, 60)
            grab(panel._window, f"panel-{key}-light", manifest)
    panel.set_theme("dark")
    for note in getattr(panel, "notes", ()) or ():
        print("CATATAN PANEL:", note)

    # THE PERMISSION GATE (artboard-plugin-permission): the sheet is modal —
    # confirm_enable_widget blocks in its own nested loop — so the grab is
    # scheduled first and fires INSIDE that loop, then Cancel closes it and
    # the nested loop returns. The row is the risky plugin already placed in
    # the registry above (page 2), so the sheet shows the artboard's
    # "berisiko" pill and three permission cards.
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QFrame, QPushButton

    panel._plugin_page = 1
    panel.set_page("plugins")
    pump(app, 120)
    repaint(panel, quiet=True)

    def shoot_dialog():
        frame = panel._window.findChild(QFrame, "plugin_gate_frame")
        if frame is not None:
            grab(frame, "plugin-permission-dialog", manifest)
        cancel = panel._window.findChild(QPushButton, "plugin_gate_cancel")
        if cancel is not None:
            QTimer.singleShot(60, lambda: cancel.click())

    QTimer.singleShot(400, shoot_dialog)
    panel._buttons["pl_toggle:0"].click()
    pump(app, 120)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    import types as _types
    if "sounddevice" not in sys.modules:
        _sd = _types.ModuleType("sounddevice")
        _sd.query_devices = lambda *a, **k: []
        _sd.default = _types.SimpleNamespace(input=None, output=None)

        def _no_stream(*_a, **_k):
            raise OSError("no audio backend on this machine")

        _sd.RawInputStream = _no_stream
        _sd.play = _no_stream
        sys.modules["sounddevice"] = _sd

    import main as app_main

    # The redesign's labels are Indonesian; the capture shows the words the
    # user reads, not the default catalogue.
    from core import i18n
    i18n.set_locale("id")

    # KEYLESS, HONESTLY: the checkout may carry the user's real config and
    # memory. The capture reads neither — a new machine is what it shows.
    from memory import config_manager, memory_manager
    config_manager.load_api_keys = lambda: {}
    memory_manager.MEMORY_PATH = Path(_TEMP) / "long_term.json"
    memory_manager.load_memory()

    manifest = []

    # THE REDESIGNED COMMAND BAR (stage 3): opened directly — the boot's own
    # summon chord is unavailable offscreen — with synthetic typing so the
    # typed-text underline and the suggestion card are on screen. The audit
    # is the throwaway state's: empty, and the card says so honestly.
    def capture_command_bar(qt_app):
        from ui.command_bar import CommandBar

        bar = CommandBar(on_submit=lambda _text: None, asynchronous=True)
        if not bar.open():
            print("command bar tidak bisa dibuka:", bar.error)
            return
        try:
            bar._field.setText("Tampilkan status")
            box = getattr(bar, "_suggestions", None)
            if box is not None:
                box.show_matching(bar._field.text())
            bar.set_hint("Aktivitas audit terbaru · status bukan bukti hasil.")
            bar.set_rows(default_bar_rows())
            pump(qt_app, 250)
            grab(bar._window, "command-bar", manifest)
        finally:
            bar.close()

    # THE REDESIGNED VOICE OVERLAY (stage 4): synthetic listening state —
    # the transcript, the measured level and the handlers are stand-ins
    # ONLY for the screenshot; the app's real session supplies the truth.
    def capture_voice_mode(qt_app):
        from ui.voice_overlay import VoiceOverlay

        overlay = VoiceOverlay(on_close=lambda: None,
                               on_pause=lambda: True,
                               on_camera=lambda: None, state="listening")
        if not overlay.start(active=False):
            print("voice overlay tidak bisa dibangun:", overlay.error)
            return
        try:
            overlay.set_transcript("Halo JARVIS, ringkas dokumen rapat kemarin")
            overlay._audio_level = 0.4
            pump(qt_app, 250)
            grab(overlay._window, "voice-mode", manifest)
        finally:
            overlay.stop()

    def default_bar_rows():
        """Synthetic audit rows whose stamps are relative to the real clock."""
        import datetime as _dt

        from ui.command_paint import Row

        def stamp(seconds_ago: int) -> str:
            return (_dt.datetime.now()
                    - _dt.timedelta(seconds=seconds_ago)).isoformat(
                        timespec="seconds")

        return [
            Row("web_search", "Tercatat selesai", "done", "#3486fe", "",
                stamp(5 * 60)),
            Row("read_file", "Tercatat selesai", "done", "#3486fe", "",
                stamp(10 * 60)),
            Row("send_message", "Belum terverifikasi", "unverified", "#ff9a40",
                "", stamp(40)),
        ]

    def pumped_loop(app, *_a, **_k):
        pump(app, 1500)
        try:
            capture(app, app_main._SHELL_FOR_CAPTURE, manifest)
            capture_command_bar(app)
            capture_voice_mode(app)
        except Exception:                              # noqa: BLE001
            import traceback
            traceback.print_exc()
        finally:
            app.quit()

    app_main._run_event_loop = pumped_loop
    app_main._SHELL_FOR_CAPTURE = None

    import ui.shell as shell_mod

    _original_init = shell_mod.AmbientShell.__init__

    def _noting_init(self, *a, **k):
        _original_init(self, *a, **k)
        app_main._SHELL_FOR_CAPTURE = self

    shell_mod.AmbientShell.__init__ = _noting_init

    started = time.monotonic()
    app_main.main()
    sys.stdout.flush()
    print(f"boot + capture selesai dalam {time.monotonic() - started:.1f}s")
    for line in manifest:
        print(" ", line)
    os._exit(0)


if __name__ == "__main__":
    main()
