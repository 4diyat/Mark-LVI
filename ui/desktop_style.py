"""R21 — the workspace stylesheet, dark/light/high-contrast.

Split out of `ui/desktop_navigation.py` so the stylesheet (a big string, no
Qt) does not count against that module's 600-line ceiling, and so the
high-contrast sheet can be tested without importing the whole Qt surface.

The workspace and the tray panel read the SAME `PALETTES["high"]` source, so
"kontras tinggi" means the same thing on both surfaces.
"""
from __future__ import annotations

from ui import tokens
from ui.palette import PANEL as PALETTES


_STYLE_TEMPLATE = '''
QWidget#desktop { background:#050a12; color:#f1f6fd; }
QFrame#desktopSide, QFrame#desktopContent { background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #111c29,stop:1 #080e17); border:1px solid #344458; border-radius:18px; }
QWidget#navBody, QWidget#desktopPage, QWidget#securityList, QScrollArea { background:transparent; border:0; }
QLabel { color:#e9f3ff; background:transparent; }
QLabel#desktopBrand { color:#74c2ff; font-size:%BRAND%px; font-weight:700; letter-spacing:3px; }
QLabel#desktopEyebrow { color:#a9bbce; font-size:%LABEL%px; font-weight:600; letter-spacing:1px; }
QLabel#desktopHeading, QLabel#pageTitle { color:#f3f8ff; font-size:%HEADING%px; font-weight:700; }
QLabel#desktopHint { color:#a4b5c7; font-size:%META%px; }
QLabel#desktopMuted, QLabel#muted { color:#b9c8d9; font-size:%BODY%px; }
QLabel#desktopCardTitle, QLabel#cardTitle { color:#ecf6ff; font-size:%CARDTITLE%px; font-weight:600; }
QLabel#sideTitle { font-size:%BODY%px; font-weight:600; }
QLabel#sideStatus { color:#b5c7d8; font-size:%META%px; }
QLabel#accentIcon { color:#70bfff; font-size:%DISPLAY%px; }
QLabel#eyebrow { color:#aebfd0; font-size:%LABEL%px; }
QLabel#metricValue { color:#d5edff; font-size:%BODY%px; font-weight:600; }
QFrame#settingsCard, QFrame#toolPanel, QFrame#routineCard, QFrame#routineBuilder { background:#111f2e; border:1px solid #3b5065; border-radius:12px; }
QLabel#routineTime { color:#8ccfff; font-size:%BODY%px; }
QLineEdit#routineInput { background:#0b1623; color:#e9f3ff; border:1px solid #46627c; border-radius:8px; padding:10px; }
QFrame#securityPanel { background:#0d1824; border:1px solid #354a60; border-radius:14px; }
QFrame#securityRisk, QFrame#securityInfo, QFrame#securityEvent { background:#142231; border:1px solid #3c5267; border-radius:10px; }
QFrame#securityRisk[risk="safe"] { border-color:#386e5b; background:#132a29; }
QFrame#securityRisk[risk="medium"] { border-color:#776344; background:#29281f; }
QFrame#securityRisk[risk="risky"] { border-color:#754b51; background:#2a2027; }
QLabel#securityCount { font-size:%DISPLAY%px; font-weight:700; }
QLabel#desktopSubheading { font-size:%DISPLAY%px; font-weight:700; }
QComboBox#securityFilter { color:#deecf9; background:#162435; border:1px solid #405b75; border-radius:8px; padding:7px 12px; }
QFrame#historyCard, QFrame#memoryCard { background:#111e2c; border:1px solid #354a60; border-radius:12px; }
QLabel#memoryCategory, QLabel#workspaceCount { color:#88caff; border:1px solid #385f82; border-radius:10px; padding:7px 10px; }
QLabel#memoryValue { color:#ecf6ff; font-size:%BODY%px; }
QLabel#memoryDetails, QLabel#workspaceStatus { color:#c0d0e0; font-size:%BODY%px; }
QLabel#memoryDetails { background:#0b1723; border:1px solid #30485d; border-radius:10px; padding:14px; }
QLabel#workspaceIcon { background:#142b41; border:1px solid #2a4c6c; border-radius:10px; }
QPushButton#workspaceButton, QPushButton#expand, QPushButton#danger { color:#d3e8fa; background:#15283c; border:1px solid #456887; border-radius:9px; padding:9px 14px; }
QPushButton#workspaceButton:hover, QPushButton#expand:hover { border-color:#78bfff; }
QPushButton#workspaceButton:checked { color:#edf7ff; background:#1d4e7d; border-color:#69bfff; }
QCheckBox { color:#d1e5f6; font-size:%BODY%px; spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; border:1px solid #7392ae; border-radius:4px; background:#101b2b; }
QCheckBox::indicator:checked { background:#328ee9; border-color:#8dd0ff; }
QPushButton#danger { color:#ffb27d; border-color:#966244; background:#291e1a; }
QPushButton#workspaceButton:disabled, QPushButton#danger:disabled { color:#75889c; border-color:#344253; background:#121d29; }
QMessageBox { background:#101c2b; color:#edf6ff; }
QMessageBox QPushButton { color:#edf6ff; background:#1c344d; border:1px solid #587693; border-radius:8px; padding:8px 18px; }
QMessageBox QPushButton:hover { border-color:#81c9ff; }
QMessageBox QLabel { color:#cbd9e8; font-size:%BODY%px; }
QMessageBox QLabel#qt_msgbox_label { color:#edf5ff; font-size:%CARDTITLE%px; font-weight:700; }
QLineEdit#workspaceSearch { color:#edf6ff; background:#0c1724; border:1px solid #3a536d; border-radius:10px; padding:9px 14px; min-width:220px; }
QFrame#sessionCard { background:#101b29; border:1px solid #334b63; border-radius:12px; }
QPushButton#sideNav { background:transparent; border:1px solid transparent; border-radius:10px; color:#c3d1df; text-align:left; padding:8px 13px; font-size:%BODY%px; }
QPushButton#sideNav:hover { background:#14283e; }
QPushButton#sideNav:checked { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #16457b,stop:1 #112235); border:1px solid #3d8bd0; color:#e1f3ff; }
QPushButton#sideNav:disabled { color:#748498; }
QPushButton#desktopAction, QPushButton#moduleCard, QFrame#metric { background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #162536,stop:1 #0c1520); border:1px solid #354a60; border-radius:12px; text-align:left; }
QPushButton#desktopAction:hover, QPushButton#moduleCard:hover { border-color:#5ab5ff; background:#182f48; }
QPushButton#moduleCard:disabled { background:#0d1721; border-color:#293948; }
QProgressBar { background:#253d51; border:0; border-radius:3px; }
QProgressBar::chunk { background:#52b7ff; border-radius:3px; }
QScrollBar:vertical { background:#101b28; width:8px; margin:0; }
QScrollBar::handle:vertical { background:#526d88; border-radius:4px; min-height:30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
'''

# FONT SIZES ARE TOKENS, NOT LITERALS. The template above writes `%ROLE%` in
# place of every `font-size`, and this is where the numbers come from — one
# source (`ui.tokens`), so a page cannot invent a thirteenth desktop size. The
# placeholder-and-replace form is deliberate: an f-string would require escaping
# every CSS brace in the sheet, and a sheet this size is where that breaks.
_STYLE = (_STYLE_TEMPLATE
          .replace("%BRAND%", str(tokens.DESKTOP_BRAND))
          .replace("%LABEL%", str(tokens.DESKTOP_LABEL))
          .replace("%META%", str(tokens.DESKTOP_META))
          .replace("%BODY%", str(tokens.DESKTOP_BODY))
          .replace("%CARDTITLE%", str(tokens.DESKTOP_CARD_TITLE))
          .replace("%DISPLAY%", str(tokens.DESKTOP_DISPLAY))
          .replace("%HEADING%", str(tokens.DESKTOP_HEADING)))


# R21 — the workspace's high-contrast sheet, built from the SAME palette
# source the tray panel reads (`PALETTES["high"]`), not a second hardcoded
# set. Same geometry and object names as `_STYLE_TEMPLATE`; the colours come
# from the high-contrast tokens so the panel and the workspace cannot disagree
# about what "kontras tinggi" looks like.
_HIGH = PALETTES["high"]
_STYLE_HIGH = f"""
QWidget#desktop {{ background:{_HIGH['panel']}; color:{_HIGH['text']}; }}
QFrame#desktopSide, QFrame#desktopContent {{ background:{_HIGH['base']};
    border:2px solid {_HIGH['line']}; border-radius:18px; }}
QWidget#navBody, QWidget#desktopPage, QWidget#securityList, QScrollArea {{
    background:transparent; border:0; }}
QLabel {{ color:{_HIGH['text']}; background:transparent; }}
QLabel#desktopBrand {{ color:{_HIGH['line_accent']}; font-size:%BRAND%px;
    font-weight:700; letter-spacing:3px; }}
QLabel#desktopEyebrow {{ color:{_HIGH['muted']}; font-size:%LABEL%px;
    font-weight:600; letter-spacing:1px; }}
QLabel#desktopHeading, QLabel#pageTitle {{ color:{_HIGH['text']};
    font-size:%HEADING%px; font-weight:700; }}
QLabel#desktopHint {{ color:{_HIGH['muted']}; font-size:%META%px; }}
QLabel#desktopMuted, QLabel#muted {{ color:{_HIGH['muted']}; font-size:%BODY%px; }}
QLabel#desktopCardTitle, QLabel#cardTitle {{ color:{_HIGH['text']};
    font-size:%CARDTITLE%px; font-weight:600; }}
QLabel#sideTitle {{ font-size:%BODY%px; font-weight:600; }}
QLabel#sideStatus {{ color:{_HIGH['muted']}; font-size:%META%px; }}
QLabel#accentIcon {{ color:{_HIGH['line_accent']}; font-size:%DISPLAY%px; }}
QLabel#eyebrow {{ color:{_HIGH['muted']}; font-size:%LABEL%px; }}
QLabel#metricValue {{ color:{_HIGH['text']}; font-size:%BODY%px; font-weight:600; }}
QFrame#settingsCard, QFrame#toolPanel, QFrame#routineCard, QFrame#routineBuilder {{
    background:{_HIGH['card']}; border:2px solid {_HIGH['line']}; border-radius:12px; }}
QLabel#routineTime {{ color:{_HIGH['line_accent']}; font-size:%BODY%px; }}
QLineEdit#routineInput {{ background:{_HIGH['base']}; color:{_HIGH['text']};
    border:2px solid {_HIGH['line']}; border-radius:8px; padding:10px; }}
QFrame#securityPanel {{ background:{_HIGH['card']}; border:2px solid {_HIGH['line']};
    border-radius:14px; }}
QFrame#securityRisk, QFrame#securityInfo, QFrame#securityEvent {{
    background:{_HIGH['card']}; border:2px solid {_HIGH['line']}; border-radius:10px; }}
QComboBox#securityFilter {{ color:{_HIGH['text']}; background:{_HIGH['base']};
    border:2px solid {_HIGH['line']}; border-radius:8px; padding:7px 12px; }}
QFrame#historyCard, QFrame#memoryCard {{ background:{_HIGH['card']};
    border:2px solid {_HIGH['line']}; border-radius:12px; }}
QLabel#memoryCategory, QLabel#workspaceCount {{ color:{_HIGH['line_accent']};
    border:2px solid {_HIGH['line']}; border-radius:10px; padding:7px 10px; }}
QLabel#memoryValue {{ color:{_HIGH['text']}; font-size:%BODY%px; }}
QLabel#memoryDetails, QLabel#workspaceStatus {{ color:{_HIGH['muted']};
    font-size:%BODY%px; }}
QLabel#memoryDetails {{ background:{_HIGH['base']}; border:2px solid {_HIGH['line']};
    border-radius:10px; padding:14px; }}
QLabel#workspaceIcon {{ background:{_HIGH['card']}; border:2px solid {_HIGH['line']};
    border-radius:10px; }}
QPushButton#workspaceButton, QPushButton#expand, QPushButton#danger {{
    color:{_HIGH['text']}; background:{_HIGH['card']};
    border:2px solid {_HIGH['line']}; border-radius:9px; padding:9px 14px; }}
QPushButton#workspaceButton:hover, QPushButton#expand:hover {{
    border-color:{_HIGH['line_accent']}; }}
QPushButton#workspaceButton:checked {{ color:{_HIGH['on_accent']};
    background:{_HIGH['accent']}; border-color:{_HIGH['line_accent']}; }}
QCheckBox {{ color:{_HIGH['text']}; font-size:%BODY%px; spacing:8px; }}
QCheckBox::indicator {{ width:16px; height:16px; border:2px solid {_HIGH['line']};
    border-radius:4px; background:{_HIGH['base']}; }}
QCheckBox::indicator:checked {{ background:{_HIGH['accent']};
    border-color:{_HIGH['line_accent']}; }}
QPushButton#danger {{ color:{_HIGH['amber']}; border-color:{_HIGH['amber']};
    background:{_HIGH['card']}; }}
QPushButton#workspaceButton:disabled, QPushButton#danger:disabled {{
    color:{_HIGH['muted']}; border-color:{_HIGH['line']}; background:{_HIGH['card']}; }}
QMessageBox {{ background:{_HIGH['card']}; color:{_HIGH['text']}; }}
QMessageBox QPushButton {{ color:{_HIGH['text']}; background:{_HIGH['card']};
    border:2px solid {_HIGH['line']}; border-radius:8px; padding:8px 18px; }}
QMessageBox QPushButton:hover {{ border-color:{_HIGH['line_accent']}; }}
QMessageBox QLabel {{ color:{_HIGH['muted']}; font-size:%BODY%px; }}
QMessageBox QLabel#qt_msgbox_label {{ color:{_HIGH['text']};
    font-size:%CARDTITLE%px; font-weight:700; }}
QLineEdit#workspaceSearch {{ color:{_HIGH['text']}; background:{_HIGH['base']};
    border:2px solid {_HIGH['line']}; border-radius:10px; padding:9px 14px;
    min-width:220px; }}
QFrame#sessionCard {{ background:{_HIGH['card']}; border:2px solid {_HIGH['line']};
    border-radius:12px; }}
QPushButton#sideNav {{ background:transparent; border:2px solid transparent;
    border-radius:10px; color:{_HIGH['muted']}; text-align:left; padding:8px 13px;
    font-size:%BODY%px; }}
QPushButton#sideNav:hover {{ background:{_HIGH['card']}; }}
QPushButton#sideNav:checked {{ background:{_HIGH['card']};
    border:2px solid {_HIGH['line_accent']}; color:{_HIGH['text']}; }}
QPushButton#sideNav:disabled {{ color:{_HIGH['muted']}; }}
QPushButton#desktopAction, QPushButton#moduleCard, QFrame#metric {{
    background:{_HIGH['card']}; border:2px solid {_HIGH['line']};
    border-radius:12px; text-align:left; }}
QPushButton#desktopAction:hover, QPushButton#moduleCard:hover {{
    border-color:{_HIGH['line_accent']}; background:{_HIGH['card']}; }}
QPushButton#moduleCard:disabled {{ background:{_HIGH['base']};
    border-color:{_HIGH['line']}; }}
QProgressBar {{ background:{_HIGH['card']}; border:0; border-radius:3px; }}
QProgressBar::chunk {{ background:{_HIGH['line_accent']}; border-radius:3px; }}
QScrollBar:vertical {{ background:{_HIGH['base']}; width:8px; margin:0; }}
QScrollBar::handle:vertical {{ background:{_HIGH['line']}; border-radius:4px;
    min-height:30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
"""
_STYLE_HIGH = (_STYLE_HIGH
               .replace("%BRAND%", str(tokens.DESKTOP_BRAND))
               .replace("%LABEL%", str(tokens.DESKTOP_LABEL))
               .replace("%META%", str(tokens.DESKTOP_META))
               .replace("%BODY%", str(tokens.DESKTOP_BODY))
               .replace("%CARDTITLE%", str(tokens.DESKTOP_CARD_TITLE))
               .replace("%DISPLAY%", str(tokens.DESKTOP_DISPLAY))
               .replace("%HEADING%", str(tokens.DESKTOP_HEADING)))


def desktop_stylesheet(high: bool = False) -> str:
    """The workspace sheet: the high-contrast tokens when contrast is on.

    R21: the workspace and the tray panel read the SAME `PALETTES["high"]`
    source, so "kontras tinggi" means the same thing on both surfaces.
    """
    return _STYLE_HIGH if high else _STYLE


def _high_contrast_active() -> bool:
    """Read the stored high-contrast flag without importing config at startup."""
    try:
        from memory.config_manager import get_high_contrast
        return bool(get_high_contrast())
    except Exception:  # noqa: BLE001
        return False
