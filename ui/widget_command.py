"""The widget keyword parser — artboard-13's prototype behaviour, made real.

The prototype conversation specifies a LOCAL parser: show verbs
(`tampilkan / buka / nyalakan / munculkan`), hide verbs
(`sembunyikan / tutup / matikan / hilangkan / bersihkan`), the phrases
`tampilkan semua` and `sembunyikan semua`, and the phrase `mode fokus`.
This module is that parser — pure and total: `parse` returns an action
tuple or None, and None hands the line to the session unchanged, so
ordinary chat can NEVER become a widget call.

Honesty: a widget the artboard shows but `ui/widget_prefs.AVAILABLE` does
not carry (Email, Rumah pintar, Hologram, Dikte) comes back as a REFUSAL
naming it — the user's words are answered, not swallowed, and nothing is
invented behind them.
"""
from __future__ import annotations

SHOW_VERBS = ('tampilkan', 'buka', 'nyalakan', 'munculkan')
HIDE_VERBS = ('sembunyikan', 'tutup', 'matikan', 'hilangkan', 'bersihkan')

SHOW_ALL_PHRASES = ('tampilkan semua', 'munculkan semua')
HIDE_ALL_PHRASES = ('sembunyikan semua', 'bersihkan semua', 'hilangkan semua')

FOCUS_PHRASES = ('mode fokus',)

#: The artboard's widget names, mapped to the real reader ids. Extra words
#: the user may use (`jadwal`) land on the same widget.
SYNONYMS = {
    'briefing': 'briefing',
    'jadwal': 'agenda',
    'agenda': 'agenda',
    'sistem': 'diagnostik',
    'diagnostik': 'diagnostik',
    'perangkat': 'perangkat',
}

#: Named widgets that exist on the artboard but not in this build — the
#: refusal says their name instead of pretending.
UNAVAILABLE = {
    'email': 'email',
    'rumah': 'rumah',
    'hologram': 'hologram',
    'dikte': 'dikte',
}


def parse(text) -> tuple | None:
    """One line of user text → an action tuple, or None for ordinary chat.

    Actions:
        ('open_focus',)                — "mode fokus"
        ('show_all',) / ('hide_all',)  — the semua phrases
        ('show', ids, refused) / ('hide', ids, refused)
            `ids` are real widget ids in the order named; `refused` are the
            keys from UNAVAILABLE the sentence also named.
    """
    line = ' '.join(str(text or '').split()).lower().rstrip('.!?').strip()
    if not line:
        return None
    for prefix in ('jarvis,', 'jarvis '):
        if line.startswith(prefix):
            line = line[len(prefix):].strip()
            break
    if not line:
        return None

    if line in FOCUS_PHRASES:
        return ('open_focus',)
    for phrase in SHOW_ALL_PHRASES:
        if line.startswith(phrase):
            return ('show_all',)
    for phrase in HIDE_ALL_PHRASES:
        if line.startswith(phrase):
            return ('hide_all',)

    words = line.split()
    if not words or words[0] not in SHOW_VERBS + HIDE_VERBS:
        return None
    verb, targets = words[0], words[1:]
    if verb in SHOW_VERBS:
        kind = 'show'
    elif any(line.startswith(phrase) for phrase in HIDE_ALL_PHRASES):
        return ('hide_all',)
    else:
        kind = 'hide'

    ids, refused = [], []
    for word in targets:
        if word in SYNONYMS and SYNONYMS[word] not in ids:
            ids.append(SYNONYMS[word])
        elif word in UNAVAILABLE and word not in refused:
            refused.append(UNAVAILABLE[word])
    if not ids and not refused:
        return None   # a verb with nothing named is not a widget command
    return (kind, tuple(ids), tuple(refused))


def apply(shell, action) -> bool:
    """Hand a parsed action to the workspace, on the workspace's own thread.

    The command bar's send runs on a worker; Qt is touched only through
    `ui.qt_thread.run_on_qt_thread`. A workspace that was never opened has no
    truth to change — the skip is printed, not pretended.
    """
    from ui.qt_thread import run_on_qt_thread
    workspace = getattr(shell, '_desktop_workspace', None)
    if workspace is None:
        print('[JARVIS] perintah widget dilewati — ruang kerja belum pernah dibuka')
        return False
    run_on_qt_thread(workspace.owner, lambda: workspace.apply_widget_command(action))
    return True


def take(shell, bar, line) -> bool:
    """The command bar's widget branch. True = the line was a widget command.

    The bar closes and the workspace answers — the session never sees the
    line, and the focus page's own response line is the receipt. A workspace
    that was never opened has no truth to change: the bar stays open and the
    line is handed back, so the session answers instead of the command
    disappearing into a printed skip the user never sees.
    """
    action = parse(line)
    if action is None:
        return False
    if getattr(shell, "_desktop_workspace", None) is None:
        return False
    bar.close()
    apply(shell, action)
    return True


def intercept(shell, text) -> bool | None:
    """For the live bar's submit closure: True when the line was ours.

    None hands the line back to the session unchanged. A claimed line whose
    workspace was never opened is NOT ours to keep: `apply` prints the skip
    and changes nothing, so returning True here would make the bar drop the
    line with no answer from anywhere — the session gets it instead.
    """
    action = parse(text)
    if action is None:
        return None
    if not apply(shell, action):
        return None
    return True
