"""Widget-page data — what each generation-2 page's cards can truthfully say.

ONE READER PER STORE, SHARED BY THE GEN-2 PAGES: the Beranda dashboard, Mode
Fokus, Briefing Pagi and Perangkat Terhubung all read through here, so two
pages cannot disagree about the same store and a new reader cannot quietly
duplicate an existing one.

BOARD 09 (`design/redesign2/artboard-09.jpg`), UNDER THE AGREED OMIT RULE:
    a widget without a backend is not drawn. The artboard's Rumah pintar,
    Hologram, Email penting, Dikte and the proactive suggestion have no
    backend that measures or stores what they show — none of them has a
    reader here, so none of them is built. What remains reads only stores
    that exist, and every reader is pure, no Qt, safe to fail:

    * briefing   — whether the scheduled morning brief is enabled
                   (`memory.config_manager.get_brief_enabled`);
    * agenda     — the next routines from the real routine store, ordered by
                   `core.routines.next_fire`, `humanize_when` for the label;
    * devices    — the pairing truth the build itself states (board 16's
                   sentence: a local policy object is not a network device —
                   nothing tracks paired devices here, so the card says
                   "Belum ada perangkat terhubung");
    * diagnostics— CPU and RAM from psutil, battery ONLY when
                   `psutil.sensors_battery()` measures one (a machine
                   without a battery shows no battery row);
    * security   — `core.voice_auth.status()` mapped to the user's words,
                   and payments, which truthfully do not exist in this build;
    * chips      — the saved desktop mode (dual-mode), the gesture feed's
                   published triple, and the real clock.

    There is deliberately NO suggestion reader: `tray_panel_model._suggestion`
    already decided that inventing a line would be worse than saying nothing.
"""
from __future__ import annotations

# Widgets the artboard shows that this build deliberately does not draw —
# no backend measures what they would show (the agreed omit rule, held by
# tests/test_widget_home.py).
OMITTED = ('smart_home', 'email', 'hologram', 'dictation',
           'proactive', 'face_verification')


def _safe(call, default):
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 — a widget read failure is an honest default
        print(f"[JARVIS] beranda tidak bisa membaca — {type(exc).__name__}: {exc}")
        return default


# ── briefing ────────────────────────────────────────────────────────────────

def briefing_line() -> dict:
    """Whether the morning brief is on. The summary itself is spoken by the
    scheduled plugin — the widget states the schedule, it does not fake one."""
    from memory.config_manager import get_brief_enabled
    enabled = bool(_safe(get_brief_enabled, True))
    return {'enabled': enabled}


# ── agenda: the real routines, soonest first ────────────────────────────────

def agenda_rows(limit: int = 3, now=None) -> list[tuple[str, str, str]]:
    """Up to `limit` upcoming routines as (when, command, fire ISO) rows.

    Read through the one store that writes `memory/routines.json`. A routine
    whose schedule cannot be parsed is skipped, not invented around.
    """
    from core import routines as routine_policy
    from memory.routine_store import default_store

    def _read():
        if now is not None:
            moment = now
        elif hasattr(routine_policy, 'now'):
            moment = routine_policy.now()
        else:
            moment = _local_now()
        rows = []
        for routine in default_store().all():
            when = _safe(lambda schedule=routine.schedule:
                         routine_policy.next_fire(schedule, moment), None)
            if when is None:
                continue
            rows.append((when, str(routine.payload or '')))
        rows.sort(key=lambda row: row[0])
        return rows[:max(0, int(limit))]

    rows = _safe(_read, [])
    return [(routine_policy.humanize_when_from(_when) if hasattr(routine_policy, 'humanize_when_from')
             else _humanize(routine_policy, _when), text, _when.isoformat(timespec='minutes'))
            for _when, text in rows]


def _local_now():
    from datetime import datetime
    return datetime.now()


def _humanize(routine_policy, when) -> str:
    """`humanize_when` takes a SCHEDULE; for a fire moment the clock face is
    the honest label — the artboard's '10.00 Stand-up' row."""
    return when.strftime('%H.%M')


# ── devices: the pairing truth board 16 already states ──────────────────────

def devices_state() -> dict:
    return {'paired': [], 'code': None}


# ── diagnostics: what psutil really measures ────────────────────────────────

def diagnostics_sample(cpu: float | None = None, ram: float | None = None) -> dict:
    """CPU/RAM from the workspace's sampler when pushed, else psutil itself.

    Battery is a ROW THAT EXISTS ONLY WHEN MEASURED — the agreed omit rule
    applied to a single row, not just a widget.
    """
    import psutil

    def _percent(value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return value if value == value and 0 <= value <= 100 else None

    cpu_value = _percent(cpu)
    if cpu_value is None:
        cpu_value = _percent(_safe(psutil.cpu_percent, None))
    ram_value = _percent(ram)
    if ram_value is None:
        try:
            ram_value = _percent(psutil.virtual_memory().percent)
        except Exception:  # noqa: BLE001
            ram_value = None
    battery = None
    if hasattr(psutil, 'sensors_battery'):
        reading = _safe(psutil.sensors_battery, None)
        if reading is not None and _percent(getattr(reading, 'percent', None)) is not None:
            battery = round(_percent(reading.percent), 0)
    return {'cpu': cpu_value, 'ram': ram_value, 'battery': battery}


# ── security: the voice gate, and a payment truth ───────────────────────────

_VOICE_AUTH_WORDS = {
    'off': ('Mati', False),
    'unenrolled': ('Belum terdaftar', False),
    'locked': ('Terkunci', False),
    'verifying': ('Memverifikasi…', True),
    'verified': ('Terverifikasi', True),
    'enrolling': ('Mendaftar…', True),
}


def security_rows() -> list[tuple[str, str, bool]]:
    """(label, value, lit) rows. Payments are stated, not offered: this build
    has no payment backend, so the row reads Nonaktif and no switch exists."""
    from core import voice_auth
    state = str(_safe(voice_auth.status, 'off') or 'off')
    word, lit = _VOICE_AUTH_WORDS.get(state, (state, False))
    return [('ui.beranda.security.voice', word, lit),
            ('ui.beranda.security.payments', 'Nonaktif', False)]


# ── the status chips ────────────────────────────────────────────────────────

def mode_chip() -> dict:
    """The saved dual-mode desktop mode, worded."""
    from memory.config_manager import get_desktop_mode
    mode = str(_safe(get_desktop_mode, 'chat'))
    return {'mode': mode, 'label': 'Suara' if mode == 'voice' else 'Chat'}


def gesture_chip() -> dict:
    """The gesture feed's published triple as one chip: which camera state."""
    from ui import hand_display
    live = _safe(hand_display.live, {}) or {}
    if not live.get('tracking'):
        return {'lit': False, 'label': 'Gestur: mati'}
    if live.get('pinch'):
        return {'lit': True, 'label': 'Gestur: cubit'}
    if live.get('hand'):
        return {'lit': True, 'label': 'Gestur: tangan terdeteksi'}
    return {'lit': True, 'label': 'Gestur: kamera aktif'}


def clock_text() -> str:
    """The artboard's 'Selasa · 09.41' chip, from the real clock."""
    now = _local_now()
    days = ('Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu')
    return f"{days[now.weekday()]} · {now.strftime('%H.%M')}"


def verified_chip() -> dict | None:
    """The 'Terverifikasi: <name>' chip ONLY when the voice gate verified.

    The artboard shows it always; the truth shows it when it is true.
    """
    from core import voice_auth
    state = str(_safe(voice_auth.status, 'off') or 'off')
    if state != 'verified':
        return None
    from memory.config_manager import get_user_name
    name = str(_safe(get_user_name, '') or 'Anda')
    return {'label': f'Terverifikasi: {name}'}

# ── briefing page (board 05): the greeting, and today's routines ────────────

def greeting(now=None) -> dict:
    """The artboard's "Selamat pagi, Adi" — the real clock's period + name."""
    from memory.config_manager import get_user_name
    moment = now or _local_now()
    hour = moment.hour
    if hour < 11:
        period = 'pagi'
    elif hour < 15:
        period = 'siang'
    elif hour < 19:
        period = 'sore'
    else:
        period = 'malam'
    name = str(_safe(get_user_name, '') or '').strip()
    return {'period': period, 'name': name or 'Anda'}


def today_agenda(limit: int = 3, now=None) -> list[tuple[str, str, str]]:
    """Today's routines as (HH.MM, name, payload), soonest first.

    The same ONE routine store `agenda_rows` reads; today's fire moments only.
    The NAME travels with the payload: the artboard rows label a routine by
    what the user called it, and the payload stays available as the detail.
    """
    from core import routines as routine_policy
    from memory.routine_store import default_store

    def _read():
        moment = now or _local_now()
        rows = []
        for routine in default_store().all():
            when = _safe(lambda schedule=routine.schedule:
                         routine_policy.next_fire(schedule, moment), None)
            if when is None or when.date() != moment.date():
                continue
            rows.append((when, str(routine.name or ''),
                         str(routine.payload or '')))
        rows.sort(key=lambda row: row[0])
        return [(when.strftime('%H.%M'), name, payload)
                for when, name, payload in rows[:max(0, int(limit))]]
    return _safe(_read, [])


# ── devices page (board 07): the pairing truth the dashboard server holds ───

def pairing_state(shell) -> dict:
    """What the dashboard server REALLY holds, or its honest absence.

    The server (started at boot when its dependencies exist) owns the one-time
    pairing keys (`new_key`) and the device sessions phones actually open.
    There are no named devices to show — the sessions are tokens — so a page
    shows a COUNT, and no server means exactly that sentence.
    """
    dash = getattr(shell, '_dashboard', None)
    if dash is None:
        return {'dashboard': False, 'sessions': 0, 'code': None}
    sessions = getattr(dash, '_device_sessions', {}) or {}
    return {'dashboard': True, 'sessions': len(sessions), 'code': None}


def mint_pairing_code(shell) -> str | None:
    """A REAL one-time pairing code from the server, or None when it is off.

    The code this returns is consumable by the dashboard's /login — minting a
    local one the server would reject would be a fake.
    """
    dash = getattr(shell, '_dashboard', None)
    if dash is None:
        return None
    return _safe(dash.new_key, None)
