"""Verification & permission truth — what the Verifikasi & Izin page can say.

BOARD 04 (`design/redesign2/artboard-04.jpg`), UNDER THE OMIT RULE. The
artboard's sub-line scores the face ("Wajah cocok 97%") — there is NO face
backend, so no face row and no score is ever written; the only verification
this build has is the voice gate (`core.voice_auth`). The artboard's log
column shows a source (Suara/Gestur) — the audit log records no source, so
the rows carry the REAL outcome word instead of an invented source.

Everything here is pure, no Qt, safe to fail:
    * verification — `core.voice_auth.status()` and the saved user name;
    * permissions  — the gate's real session policy (`core.tool_permissions`
      over `core.risk_policy`'s three levels), the axis the page toggles;
    * activity     — `core.audit_log` entries: time, the recorded sentence,
      and the outcome word. A log that cannot be read comes back as None so
      the page can say "unavailable" instead of pretending it is empty.
"""
from __future__ import annotations


def _safe(call, default):
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 — a page read failure is an honest default
        print(f"[JARVIS] verifikasi tidak bisa membaca — {type(exc).__name__}: {exc}")
        return default


# ── verification: the voice gate, and only the voice gate ───────────────────

def verification_line() -> dict:
    from core.voice_auth import status
    from memory.config_manager import get_user_name
    state = str(_safe(status, 'off') or 'off')
    name = str(_safe(get_user_name, '') or '').strip() or 'Anda'
    return {'state': state, 'name': name,
            'verified': state == 'verified',
            'has_face': False}   # stated: this build has no face verifier


# ── permissions: the gate's three real levels ───────────────────────────────

PERMISSION_LEVELS = ('safe', 'medium', 'risky')

#: The value word per level when the gate lets it run — the artboard's
#: "Baca saja"/"Selalu tanya" column, filled with what the policy really does.
_ALLOWED_VALUES = {'safe': 'auto', 'medium': 'undoable', 'risky': 'ask'}


def permission_rows() -> list[tuple[str, bool]]:
    """(level, allowed) rows in the policy's own order, from the real gate."""
    from core import tool_permissions
    snapshot = _safe(tool_permissions.snapshot, {}) or {}
    return [(level, bool(snapshot.get(level, False))) for level in PERMISSION_LEVELS]


# ── activity: what the audit log really recorded ────────────────────────────

_LOG_LIMIT = 50
_ROW_LIMIT = 8

#: outcome word keys — resolved through i18n by the page (`ui.verif.out.*`).
_OUTCOMES = {'done': 'done', 'unverified': 'unverified', 'failed': 'failed',
             'cancelled': 'cancelled', 'requested': 'requested', 'changed': 'changed'}


def activity_rows(limit: int = _ROW_LIMIT) -> dict:
    """Newest first. Returns {'rows': [...], 'total': n} or {'rows': None}.

    A malformed log raises inside the strict read; that becomes rows=None —
    the page states the log is unreadable rather than showing a false empty.
    """
    from core.audit_log import shared

    def _read():
        records = shared().entries(_LOG_LIMIT, strict=True)
        rows = []
        for record in reversed(records):
            outcome = str(record.get('outcome') or '')
            rows.append({
                'time': str(record.get('at') or '')[-8:-3] or '—',   # the HH.MM face
                'text': str(record.get('detail') or record.get('tool') or '—'),
                'outcome': _OUTCOMES.get(outcome, outcome),          # unknown, verbatim
            })
        return {'rows': rows, 'total': len(records)}
    result = _safe(_read, None)
    if result is None:
        return {'rows': None, 'total': 0}
    result['rows'] = result['rows'][:max(0, int(limit))]
    return result
