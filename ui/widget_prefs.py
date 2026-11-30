"""Atur Widget preferences — which widgets exist, which preset shows which.

BOARD 11 (`design/redesign2/artboard-11.jpg`), UNDER THE OMIT RULE: the
artboard's checkbox list has eight widgets; four of them (Email penting,
Rumah pintar, Hologram 3D, Dikte) have no backend that measures what they
would show — `ui/widget_data.OMITTED` holds that recorded decision. Only the
four widgets with a real reader are configurable here, and the presets are
the artboard-13 prototype's sets with the omitted widgets dropped:

    Fokus  = Jadwal                (prototype: Agenda + Email)
    Kerja  = Briefing+Jadwal+Sistem+Perangkat   (prototype: + Email)
    Santai = Perangkat             (prototype: Rumah pintar+Hologram+Perangkat)
    Semua  = the four real ones

Everything persists through `memory.config_manager` (the `_save_flag`
pattern): one key per change, every read validated, unknown ids dropped
rather than carried. Pure module — no Qt — so the editor's truth is
testable without a display.
"""
from __future__ import annotations

from ui.widget_data import OMITTED  # noqa: F401 — re-exported: the recorded omit decision

AVAILABLE = ('briefing', 'agenda', 'diagnostik', 'perangkat')
PRESETS = ('fokus', 'kerja', 'santai', 'semua')
DEFAULT_PRESET = 'kerja'

DEFAULT_SETS = {
    'fokus': ('agenda',),
    'kerja': ('briefing', 'agenda', 'diagnostik', 'perangkat'),
    'santai': ('perangkat',),
    'semua': AVAILABLE,
}

#: Seconds before a shown widget hides itself — the Perilaku row's real
#: consumer is the focus page's timer. 0 means the row reads "Mati".
AUTOHIDE_CHOICES = (15, 30, 60, 0)
DEFAULT_AUTOHIDE = 30


def _safe(call, default):
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 — a preference read failure is an honest default
        print(f"[JARVIS] atur widget tidak bisa membaca — {type(exc).__name__}: {exc}")
        return default


def _normalise(ids) -> tuple:
    """Keep only known widget ids, in AVAILABLE order, without duplicates."""
    wanted = set(ids or ())
    return tuple(w for w in AVAILABLE if w in wanted)


# ── the preset selector ─────────────────────────────────────────────────────

def get_preset() -> str:
    from memory.config_manager import load_api_keys
    preset = str(_safe(lambda: load_api_keys().get('widget_preset', DEFAULT_PRESET),
                       DEFAULT_PRESET))
    return preset if preset in PRESETS else DEFAULT_PRESET


def save_preset(preset: str) -> None:
    from memory.config_manager import set_config_values
    set_config_values(widget_preset=preset if preset in PRESETS else DEFAULT_PRESET)


# ── which widgets each preset shows ─────────────────────────────────────────

def _read_sets(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    return {name: _normalise(ids) for name, ids in raw.items() if name in PRESETS}


def get_sets() -> dict:
    from memory.config_manager import load_api_keys
    raw = _safe(lambda: load_api_keys().get('widget_sets', {}), {})
    sets = _read_sets(raw)
    for preset in PRESETS:
        sets.setdefault(preset, DEFAULT_SETS[preset])
    return sets


def save_set(preset: str, ids) -> None:
    """Write one preset's widget set; the other presets stay untouched."""
    if preset not in PRESETS:
        return
    from memory.config_manager import load_api_keys, set_config_values

    def _write():
        sets = _read_sets(load_api_keys().get('widget_sets', {}))
        sets[preset] = _normalise(ids)
        for name in PRESETS:
            sets.setdefault(name, DEFAULT_SETS[name])
        set_config_values(widget_sets={name: list(ids) for name, ids in sets.items()})
    _safe(_write, None)


def active_widgets(preset: str | None = None) -> tuple:
    sets = get_sets()
    return sets.get(preset if preset in PRESETS else get_preset(), ())


# ── the auto-hide behaviour ─────────────────────────────────────────────────

def get_autohide_seconds() -> int:
    from memory.config_manager import load_api_keys
    seconds = _safe(lambda: load_api_keys().get('widget_autohide_seconds', DEFAULT_AUTOHIDE),
                    DEFAULT_AUTOHIDE)
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return DEFAULT_AUTOHIDE
    if seconds < 0 or seconds > 600:
        return DEFAULT_AUTOHIDE
    return seconds


def save_autohide_seconds(seconds: int) -> None:
    from memory.config_manager import set_config_values
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        seconds = DEFAULT_AUTOHIDE
    set_config_values(widget_autohide_seconds=max(0, min(seconds, 600)))
