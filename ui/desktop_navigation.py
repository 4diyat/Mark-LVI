"""Desktop navigation foundation, reusing the existing home and module surfaces.

Future sections are clearly disabled until their staged desktop implementations
exist. No tray page or memory operation is replaced by this navigation shell.
"""
from __future__ import annotations

import threading
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from ui.hud_icons import icon
from ui.hud_metrics import MetricsSampler
from ui.hud_orb import MiniOrb
from ui.hud_pages import Metric, ModulesPage, heading, tr
from ui import tokens
from ui.desktop_style import desktop_stylesheet, _high_contrast_active
from core.panel_nav import NavHistory


class DesktopWindow(QWidget):
    def __init__(self, on_user_close):
        super().__init__()
        self.on_user_close = on_user_close
        self.closing_for_shutdown = False

    def closeEvent(self, event):  # noqa: N802
        super().closeEvent(event)
        if not self.closing_for_shutdown:
            QTimer.singleShot(0, self.on_user_close)


class DesktopWorkspace:
    """One reusable Qt desktop window with working, explicit navigation."""

    def __init__(self, shell):
        self.shell = shell
        self.owner = threading.get_ident()
        self.window = DesktopWindow(self.return_home)
        self.window.setObjectName('desktop')
        self.window.setWindowTitle(tr('JARVIS — Ruang kerja', 'JARVIS — Workspace'))
        self.window.resize(1360, 850)
        self.window.setMinimumSize(900, 600)
        font_path = Path(__file__).resolve().parent.parent / 'assets/fonts/SpaceGrotesk-Variable.ttf'
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
        if families:
            self.window.setFont(QFont(families[0], tokens.DESKTOP_BASE))
        # ONE navigation history for both surfaces (R5): the desktop sidebar
        # and the tray panel share the same push/pop/truncate policy, so
        # "Kembali" means the same thing wherever the user is.
        self._nav = NavHistory("dashboard")
        self._build()
        self.sampler = MetricsSampler(self.owner, self._update_metrics)
        self.status_timer = QTimer(self.window)
        self.status_timer.setInterval(1000)
        self.status_timer.timeout.connect(self._update_session)
        self._update_session()
        self.navigate('dashboard')

    def apply_contrast(self, high: bool) -> None:
        """R21: re-apply the workspace sheet for the current contrast state."""
        self.window.setStyleSheet(desktop_stylesheet(high))

    def _build(self):
        root = QHBoxLayout(self.window)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(18)
        sidebar = QFrame()
        sidebar.setObjectName('desktopSide')
        sidebar.setFixedWidth(235)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 20, 16, 16)
        side.setSpacing(10)
        brand_row = QHBoxLayout()
        self.brand_avatar = MiniOrb()
        brand_row.addWidget(self.brand_avatar)
        brand = QVBoxLayout()
        name = heading(str(getattr(self.shell, '_assistant_name', '') or 'JARVIS'), 'desktopBrand')
        brand.addWidget(name)
        brand.addWidget(heading(tr('ASISTEN AI', 'AI ASSISTANT'), 'desktopEyebrow'))
        brand_row.addLayout(brand, 1)
        side.addLayout(brand_row)
        side.addSpacing(18)
        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_body = QWidget()
        nav_body.setObjectName('navBody')
        nav = QVBoxLayout(nav_body)
        nav.setContentsMargins(0, 0, 0, 0)
        nav.setSpacing(5)
        # The back button lives at the top of the list, above the destinations,
        # so the path is read top-to-bottom: where I am, where I came from.
        self._back_button = QPushButton(tr('Kembali', 'Back'))
        self._back_button.setObjectName('sideNav')
        self._back_button.setIcon(icon('rotate-ccw', '#9ebbd7', 20))
        self._back_button.setIconSize(QSize(20, 20))
        self._back_button.setMinimumHeight(45)
        self._back_button.setEnabled(False)
        self._back_button.clicked.connect(self.go_back)
        nav.addWidget(self._back_button)
        nav.addSpacing(6)
        self.buttons = {}
        specs = [
            ('dashboard', tr('Beranda', 'Home'), 'house', True),
            ('beranda', tr('Beranda Widget', 'Widget home'), 'sparkles', True),
            ('fokus', tr('Mode fokus', 'Focus mode'), 'circle-dot', True),
            ('briefing', tr('Briefing pagi', 'Morning brief'), 'sunrise', True),
            ('perangkat', tr('Perangkat', 'Devices'), 'smartphone', True),
            ('kendali', tr('Pusat kendali', 'Control centre'), 'gauge', True),
            ('dikte', tr('Dikte', 'Dictation'), 'mic', True),
            ('gestur', tr('Suara + Gestur', 'Voice & gesture'), 'hand', True),
            ('hologram', tr('Hologram 3D', '3D hologram'), 'box', True),
            ('chat', tr('Obrolan', 'Chat'), 'message-circle', True),
            ('modules', tr('Modul', 'Modules'), 'layout-grid', True),
            ('history', tr('Riwayat', 'History'), 'clock-3', True),
            ('memory', tr('Memori', 'Memory'), 'brain', True),
            ('routines', tr('Rutinitas', 'Routines'), 'calendar', True),
            ('tools', tr('Alat', 'Tools'), 'wrench', True),
            ('security', tr('Keamanan', 'Security'), 'shield', True),
            ('settings', tr('Pengaturan', 'Settings'), 'settings', True),
        ]
        for key, label, symbol, available in specs:
            button = QPushButton(label)
            button.setObjectName('sideNav')
            button.setCheckable(True)
            button.setIcon(icon(symbol, '#9ebbd7', 20))
            button.setIconSize(QSize(20, 20))
            button.setMinimumHeight(45)
            button.clicked.connect(lambda checked=False, page=key: self.navigate(page))
            if not available:
                button.setEnabled(False)
                button.setToolTip(tr('Halaman desktop tersedia pada tahap berikutnya.',
                                     'This desktop page is available in a later stage.'))
            self.buttons[key] = button
            nav.addWidget(button)
        hint = heading(tr('Fitur panel dan pengaturan lanjut tetap dapat dibuka dari baki.',
                          'Panel features and advanced settings remain available from the tray.'), 'desktopHint')
        hint.setWordWrap(True)
        nav.addSpacing(12)
        nav.addWidget(hint)
        nav.addStretch()
        nav_scroll.setWidget(nav_body)
        side.addWidget(nav_scroll, 1)
        session_card = QFrame()
        session_card.setObjectName('sessionCard')
        session = QHBoxLayout(session_card)
        session.setContentsMargins(10, 10, 10, 10)
        self.avatar = MiniOrb()
        session.addWidget(self.avatar)
        session_text = QVBoxLayout()
        session_text.addWidget(heading(str(getattr(self.shell, '_assistant_name', '') or 'JARVIS'), 'sideTitle'))
        self.status = heading('', 'sideStatus')
        self.status.setWordWrap(True)
        session_text.addWidget(self.status)
        session.addLayout(session_text, 1)
        side.addWidget(session_card)
        self.sidebar = sidebar
        root.addWidget(sidebar)

        frame = QFrame()
        frame.setObjectName('desktopContent')
        content = QVBoxLayout(frame)
        content.setContentsMargins(30, 26, 30, 26)
        self.stack = QStackedWidget()
        self.modules = ModulesPage(self._module_draft, lambda: self.navigate('memory'))
        self.modules.setObjectName('desktopPage')
        from ui.desktop_history import HistoryPage
        from ui.desktop_memory import MemoryPage
        from ui.desktop_security import SecurityPage
        from ui.desktop_routines import RoutinesPage
        from ui.desktop_tools import ToolsPage
        from ui.desktop_settings import SettingsPage
        from ui.desktop_welcome import WelcomePage
        self.history = HistoryPage(self.window)
        self.memory = MemoryPage(self.window)
        self.security = SecurityPage(self.shell, self.window)
        self.routines = RoutinesPage(self.window)
        self.tools = ToolsPage(self._tool_draft, self.open_chat)
        self.settings = SettingsPage(self.shell)
        self.welcome = WelcomePage(self.shell, lambda: self.navigate('dashboard'))
        from ui.widget_home import build as build_widget_home
        self.beranda = build_widget_home(self)
        from ui.widget_focus import FocusPage
        self.fokus = FocusPage(self)
        from ui.widget_prefs_page import PrefsPage
        self.atur = PrefsPage(self)
        from ui.desktop_briefing import BriefingPage
        self.briefing = BriefingPage(self.shell, self.window)
        from ui.desktop_devices import DevicesPage
        self.perangkat = DevicesPage(self.shell, self.window)
        from ui.desktop_control import ControlPage
        self.kendali = ControlPage(self.shell, self.window)
        from ui.desktop_dictation import DictationPage
        self.dikte = DictationPage(self.shell, self.window)
        from ui.desktop_gesture import GesturePage
        self.gestur = GesturePage(self.shell, self.window)
        from ui.desktop_hologram import HologramPage
        self.hologram = HologramPage(self.shell, self.window)
        self.pages = {'dashboard': self._dashboard(), 'beranda': self.beranda,
                      'fokus': self.fokus, 'atur': self.atur, 'briefing': self.briefing,
                      'perangkat': self.perangkat, 'kendali': self.kendali,
                      'dikte': self.dikte, 'gestur': self.gestur,
                      'hologram': self.hologram, 'modules': self.modules,
                      'history': self.history, 'memory': self.memory, 'security': self.security,
                      'routines': self.routines, 'tools': self.tools, 'settings': self.settings, 'welcome': self.welcome}
        # R11: each page assembles its own three-band frame (fixed head, scrolling
        # body, fixed actions) and owns its `QScrollArea` internally. The stack
        # mounts the page directly — wrapping it in another `QScrollArea` would
        # double the scroll and let the page's fixed head escape the frame.
        for page in self.pages.values():
            self.stack.addWidget(page)
        content.addWidget(self.stack)
        root.addWidget(frame, 1)
        self.window.setStyleSheet(desktop_stylesheet(_high_contrast_active()))

    def _dashboard(self):
        # R11: three-band frame — the heading stays fixed, the quick-access
        # cards and the device overview scroll, and there is no separate action
        # band (the dashboard's controls live inside the scrolling body).
        from ui.components import desktop_frame, desktop_head
        head = desktop_head()
        head.addWidget(heading(tr('Ruang kerja', 'Workspace'), 'desktopHeading'))
        description = heading(tr('Akses percakapan dan ringkasan perangkat dari satu tempat.',
                                 'Access your conversation and device overview in one place.'), 'desktopMuted')
        description.setWordWrap(True)
        head.addWidget(description)
        body = QVBoxLayout()
        body.setSpacing(18)
        body.addWidget(heading(tr('AKSES CEPAT', 'QUICK ACCESS'), 'desktopEyebrow'))
        cards = QHBoxLayout()
        cards.setSpacing(14)
        for title, description, glyph, callback in (
            (tr('Layar utama', 'Main screen'), tr('Kembali ke orb dan percakapan.', 'Return to the orb and conversation.'),
             'circle-dot', self.return_home),
            (tr('Obrolan', 'Chat'), tr('Buka percakapan sesi saat ini.', 'Open the current session conversation.'),
             'message-circle', self.open_chat),
            (tr('Modul', 'Modules'), tr('Lihat status perangkat dan modul inti.', 'View device status and core modules.'),
             'layout-grid', lambda: self.navigate('modules')),
        ):
            card = QPushButton()
            card.setObjectName('desktopAction')
            card.setAccessibleName(title)
            card.setMinimumHeight(150)
            card.clicked.connect(callback)
            layout = QVBoxLayout(card)
            layout.setContentsMargins(18, 18, 18, 18)
            glyph_label = QLabel()
            glyph_label.setPixmap(icon(glyph, '#70bdff', 26).pixmap(QSize(26, 26)))
            layout.addWidget(glyph_label)
            title_label = heading(title, 'desktopCardTitle')
            layout.addWidget(title_label)
            sub = heading(description, 'desktopMuted')
            sub.setWordWrap(True)
            layout.addWidget(sub)
            layout.addStretch()
            for widget in (glyph_label, title_label, sub):
                widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            cards.addWidget(card, 1)
        body.addLayout(cards)
        command = QPushButton(tr('Buka bar perintah', 'Open command bar'))
        command.setObjectName('workspaceButton')
        command.clicked.connect(self._open_command_bar)
        quick = QHBoxLayout(); quick.addWidget(command)
        guide = QPushButton(tr('Panduan awal', 'Getting started'))
        guide.setObjectName('workspaceButton'); guide.clicked.connect(lambda: self.navigate('welcome'))
        quick.addWidget(guide); quick.addStretch(); body.addLayout(quick)
        body.addWidget(heading(tr('RINGKASAN PERANGKAT', 'DEVICE OVERVIEW'), 'desktopEyebrow'))
        metrics = QHBoxLayout()
        self.cpu = Metric('CPU')
        self.ram = Metric('RAM')
        self.ping = Metric('PING')
        for metric in (self.cpu, self.ram, self.ping):
            metrics.addWidget(metric, 1)
        body.addLayout(metrics)
        info = heading(tr('CPU dan RAM dibaca dari perangkat ini. Ping tidak tersedia.',
                          'CPU and RAM are read from this device. Ping is unavailable.'), 'desktopMuted')
        info.setWordWrap(True)
        body.addWidget(info)
        return desktop_frame(QWidget(), head=head, body=body)

    def _update_session(self):
        connected = None
        getter = getattr(self.shell, 'get_session_connected', None)
        if callable(getter):
            try:
                value = getter()
                connected = None if value is None else bool(value)
            except Exception as exc:  # noqa: BLE001
                print(f'[JARVIS] Session status unavailable: {type(exc).__name__}: {exc}')
        self.avatar.set_connected(connected)
        self.brand_avatar.set_connected(connected)
        if connected is True:
            text = tr('Sesi aktif', 'Session active')
        elif connected is False:
            text = tr('Sesi tidak tersambung', 'Session disconnected')
        else:
            text = tr('Status sesi tidak diketahui', 'Session status unknown')
        self.status.setText(text)

    def _apply_chrome(self, page):
        """Mode fokus is the artboard's clean screen: the sidebar steps aside."""
        self.sidebar.setVisible(page != 'fokus')

    def apply_widget_command(self, action):
        """A parsed widget command, delivered on the Qt thread.

        The command bar's parser calls this through `ui.qt_thread`, so a
        command typed anywhere takes the workspace to the mode fokus page and
        hands the action to it. A hidden workspace is shown, not ignored.
        """
        if not self.window.isVisible():
            self.show()
        if self.current_page() != 'fokus':
            self.navigate('fokus')
        if action[0] != 'open_focus':
            self.fokus.apply_command(action)

    def _update_metrics(self, cpu, ram):
        self.cpu.set_value(cpu)
        self.ram.set_value(ram)
        self.modules.update_values(cpu, ram)
        beranda = getattr(self, 'beranda', None)
        if beranda is not None and hasattr(beranda, 'update_metrics'):
            beranda.update_metrics(cpu, ram)
        kendali = getattr(self, 'kendali', None)
        if kendali is not None and hasattr(kendali, 'update_metrics'):
            kendali.update_metrics(cpu, ram)

    def current_page(self):
        return tuple(self.pages)[self.stack.currentIndex()]

    def navigate(self, page):
        if self.current_page() == 'tools' and page != 'tools':
            self.tools.leave()
        if page == 'chat':
            self.open_chat()
            return
        if page not in self.pages:
            return
        # Record the move in the shared history BEFORE painting, so a later
        # Kembali returns to the page we are leaving (R5).
        self._nav.set_current(page)
        self.stack.setCurrentIndex(tuple(self.pages).index(page))
        if page in ('history', 'memory', 'security', 'routines', 'settings'):
            self.pages[page].refresh()
        if page == 'beranda':
            # The widget home's cards read their stores on arrival - an agenda
            # read only at build time would still be the truth of that moment.
            self.beranda.refresh()
        if page == 'atur':
            self.atur.refresh()
        if page == 'fokus':
            self.fokus.enter()
        if page == 'briefing':
            self.briefing.refresh()
        if page == 'perangkat':
            self.perangkat.refresh()
        if page == 'kendali':
            self.kendali.refresh()
        if page == 'dikte':
            self.dikte.refresh()
        if page == 'gestur':
            self.gestur.refresh()
        if page == 'hologram':
            self.hologram.refresh()
        self._apply_chrome(page)
        for key, button in self.buttons.items():
            button.setChecked(key == page)
        self._update_back_button()

    def go_back(self):
        if not self._nav.go_back():
            return False
        page = self._nav.current
        if page not in self.pages:
            return False
        self.stack.setCurrentIndex(tuple(self.pages).index(page))
        if page in ('history', 'memory', 'security', 'routines', 'settings'):
            self.pages[page].refresh()
        if page == 'beranda':
            self.beranda.refresh()
        if page == 'atur':
            self.atur.refresh()
        if page == 'fokus':
            self.fokus.enter()
        if page == 'briefing':
            self.briefing.refresh()
        if page == 'perangkat':
            self.perangkat.refresh()
        if page == 'kendali':
            self.kendali.refresh()
        if page == 'dikte':
            self.dikte.refresh()
        if page == 'gestur':
            self.gestur.refresh()
        if page == 'hologram':
            self.hologram.refresh()
        self._apply_chrome(page)
        for key, button in self.buttons.items():
            button.setChecked(key == page)
        self._update_back_button()
        return True

    def _update_back_button(self):
        if self._back_button is not None:
            self._back_button.setEnabled(self._nav.can_go_back())

    def mount_memory_detail(self, target) -> bool:
        """The desktop's half of the shared detail route (R2).

        The panel opens a memory detail by pushing `memory_one`; the desktop
        opens the same detail by expanding the matching card in the workspace.
        The route and the model (`MemoryTarget`) are shared; only the
        container differs.
        """
        page = self.pages.get("memory")
        if page is None:
            return False
        return page.expand_memory(target)

    def return_home(self):
        from ui.main_surface import open_main
        if open_main(self.shell):
            self.shell._main_surface.navigate('orb')
            self.hide()

    def open_chat(self):
        self.return_home()
        main = getattr(self.shell, '_main_surface', None)
        if main is not None and main.window.isVisible():
            main.field.setFocus()

    def _open_command_bar(self):
        from ui.ambient_shell import open_command_bar
        open_command_bar(self.shell)

    def _tool_draft(self, prompt):
        self.return_home()
        main = getattr(self.shell, '_main_surface', None)
        if main is not None and main.window.isVisible():
            main.navigate('orb')
            if not main.field.text().strip():
                main.field.setText(prompt)
            main.field.setFocus()

    def _module_draft(self, key):
        self.return_home()
        main = getattr(self.shell, '_main_surface', None)
        if main is not None and main.window.isVisible():
            main.module_draft(key)

    def show(self):
        self.window.closing_for_shutdown = False
        self.sampler.start()
        self._update_session()
        self.status_timer.start()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def hide(self):
        if self.current_page() == 'tools':
            self.tools.leave()
        self.sampler.stop()
        self.status_timer.stop()
        self.window.hide()

    def close(self):
        if self.current_page() == 'tools':
            self.tools.leave()
        self.window.closing_for_shutdown = True
        self.sampler.stop()
        self.status_timer.stop()
        self.window.close()


def open_desktop(shell, page=None):
    """Open the workspace, keeping the existing home alive and its draft intact."""
    if QApplication.instance() is None:
        return False
    try:
        from ui.qt_thread import init_dispatcher
        init_dispatcher()
        workspace = getattr(shell, '_desktop_workspace', None)
        if workspace is None:
            workspace = DesktopWorkspace(shell)
            shell._desktop_workspace = workspace
        workspace.show()
        workspace.apply_contrast(_high_contrast_active())
        if page is not None:
            workspace.navigate(page)
        home = getattr(shell, '_main_surface', None)
        if home is not None:
            home.sampler.stop()
            home.window.hide()
        return True
    except Exception as exc:  # noqa: BLE001
        print(f'[JARVIS] Workspace unavailable: {type(exc).__name__}: {exc}')
        return False
