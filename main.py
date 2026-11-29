import platform as _platform
import subprocess as _subprocess

# ── Nuclear: force CREATE_NO_WINDOW on EVERY subprocess call on Windows ───────
# This patches Popen itself, so no per-file flag is needed anywhere.
if _platform.system() == "Windows":
    _OrigPopen = _subprocess.Popen

    class _Popen(_OrigPopen):
        def __init__(self, args, **kw):
            kw["creationflags"] = kw.get("creationflags", 0) | _subprocess.CREATE_NO_WINDOW
            kw.pop("startupinfo", None)   # drop any stale/shared STARTUPINFO
            super().__init__(args, **                       kw)

    _subprocess.Popen = _Popen


# ── Console must survive non-UTF-8 code pages ────────────────────────────────
# Every status line in this file carries an emoji, and on a legacy Windows
# console the active code page is the system one — cp1254 in Turkey, cp1251 in
# Russia, cp932 in Japan. Printing an emoji there raises UnicodeEncodeError, and
# because most of these prints sit inside the receive loop it takes the session
# down on startup. Reconfiguring to UTF-8 with a replacement fallback costs
# nothing and makes the app launch the same way in every locale.
import sys as _sys

for _stream in ("stdout", "stderr"):
    try:
        _s = getattr(_sys, _stream, None)
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass          # pythonw / redirected pipes / anything exotic — never fatal

# ─────────────────────────────────────────────────────────────────────────────

import asyncio
import threading
import time
import sys
import traceback
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import sounddevice as sd
import numpy as np
from google import genai
from google.genai import types
from ui import AmbientShell
from core.history import keep_turn
from memory.memory_manager import (
    load_memory, update_memory, format_memory_for_prompt,
    save_session_summary, pop_last_session,
    set_trim_notifier,
)


# The file-backed tools (open_app, web_search, browser_control, …) are no longer
# imported or declared here — they self-describe via a TOOL dict in their own
# actions/*.py file and are auto-discovered by core.action_loader at startup.
# Only tools that are tied to live-session state stay inline in this file
# (screen_process, close_camera, save_memory, manage_monitor, shutdown_jarvis,
# system_status).
from core import deeplink as _deeplink
from core import outcome
from core import playback_buffer
from core import prompt_build as _prompt_build
from core import briefing as _briefing
from core import mic_status as _mic_status
from core import playback_timing as _timing
from core import transcript as _transcript
from core import session_policy as _session_policy
from core import speech_sync
from core.action_loader import strip_meta
from actions.screen_processor  import _capture_camera, _capture_pointed_screen, _capture_screen
from actions.system_monitor    import SystemMonitor
from actions.proactive         import ProactiveEngine
from actions.background_monitor import (
    list_monitors, check_all as monitor_check_all,
)
from actions.web_search        import _news as _fetch_news_sync
from memory.config_manager     import (
    get_brief_enabled, get_media_resolution, get_proactive_audio_enabled,
    get_push_to_talk_enabled, get_thinking_enabled, get_turn_tuning, get_voice,
    get_wake_sleep_timeout, save_wake_sleep_timeout,
    get_wake_word_enabled, save_wake_word_enabled,    get_input_device, get_output_device,
)
from core                     import gemini as _gemini
from core.plugin_loader        import discover_plugins
from core                      import tool_dispatch as _dispatch
from core                      import security_camera as _security_camera
from core                      import confirm as confirm_gate
from core                      import audio_devices
from core.action_loader        import discover_actions


# ── Which actions own their confirmation ─────────────────────────────────────
#
# Some operations already call `core.confirm.request` with specific details.
# A tool name alone is not sufficient: a confirmation nested inside one action
# does not protect its other actions. `core.self_gated` checks the arguments and
# permits only known internally confirmed operations to bypass the outer gate.
# The list is local bookkeeping, not part of the vendor's TOOL schema.
SELF_GATED_ACTIONS = frozenset({"computer_settings", "code_helper", "dev_agent",
                                "file_processor"})


def action_gate_self_gated(name: str, args: dict | None = None) -> bool:
    """Only skip the outer gate when this specific operation owns a gate."""
    from core.self_gated import owns_confirmation
    return name in SELF_GATED_ACTIONS and owns_confirmation(name, args)


def _presence_bound() -> str:
    """Bind `core.presence_mode` to the config file and return the saved mode.

    Small and module-level rather than inline in `run()`: the same four lines
    are needed at startup and by the tray's menu, and a second copy is how the
    read side and the write side start disagreeing.
    """
    from core import presence_mode
    from memory.config_manager import get_presence_mode, save_presence_mode

    try:
        presence_mode.bind(read=get_presence_mode, write=save_presence_mode)
    except Exception as e:                          # noqa: BLE001
        print(f"[Presence] could not bind the saved mode: {type(e).__name__}: {e}")
    return presence_mode.current()
from core.echo                 import EchoGuard
from core.viseme               import VisemeStream
from core.wake_word            import (
    WakeWordDetector, is_ready as wake_is_ready, install_and_download as wake_install,
)
from core.voice_auth           import (
    VoiceAuth, is_verifiable_speech, MIN_SPEECH_SECONDS, SAMPLES_TO_ENROLL,
    set_status as va_set_status,
)
from core.routine_scheduler    import RoutineScheduler
from core.routines             import Routine

# How long the assistant stays awake with no user speech before it auto-sleeps
# again (wake-word mode only).
WAKE_SLEEP_TIMEOUT = 300.0   # seconds (5 minutes)

# ── Keep what the console forgets ────────────────────────────────────────────
# Started before anything else imports and can fail, so the first failure is in
# the file too. `pythonw main.py` (what the desktop shortcut runs) has no
# console at all, which is why a bug report could describe a message nobody
# could ever produce. See core/logbook.py.
from core import logbook as _logbook
_LOG_PATH = _logbook.setup()
LOGBOOK = _logbook.get("main")

def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR        = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
PROMPT_PATH     = BASE_DIR / "core" / "prompt.txt"
# The conversation's model. A NAME, not a decision: the ladder lives in
# core/gemini.py and this is only whichever rung is currently in use, kept here
# as a module attribute because plugins read it (chat_takeover asks main for it
# so that upgrading the assistant upgrades the plugin too).
#
# It is reassigned on every connect, so a model that runs out of quota is
# stepped over and the assistant keeps talking instead of failing to start.
LIVE_MODEL          = "models/gemini-3.1-flash-live-preview"
CHANNELS            = 1
SEND_SAMPLE_RATE    = 16000 
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE          = 1024

# The loudness thresholds live in core/transcript.py, next to the mapping that
# uses them: a constant in one file and its only reader in another is how the
# two drift apart.


def _pcm_level(samples) -> float:
    """The HUD's loudness number; the mapping lives in core/transcript.py."""
    return _transcript.pcm_level(samples)


# ── Viseme extraction ─────────────────────────────────────────────────────────
# The avatar's mouth used to be driven by one RMS value per ~200 ms write batch,
# which is five updates a second averaged over a fifth of a second — it could
# only ever flap. These read the *shape* of each 20 ms slice straight from the
# spectrum of the audio being played, so no transcript, no forced alignment and
# no language assumption: it works the same for Turkish and English.
#
# Two numbers come out. Openness tracks the first formant — F1 climbs as the jaw
# drops, so /a/ reads open and /i/ or /u/ read closed. Width tracks the second —
# F2 is high for spread vowels (/i/, /e/) and low for rounded ones (/u/, /o/).
# Extra time beyond the device's reported output latency before the microphone
# is trusted again: covers room decay and the speaker's own settling.
_TAIL_MARGIN = 0.25

# How long a sent turn may go unanswered before the session is presumed dead.
#
# A Live session can go half-dead: the server stops answering but the socket is
# never closed, so send_client_content() still succeeds — it is a write into a
# buffer — and `session.receive()` simply awaits forever. Nothing raises. The
# user's message reaches the activity log, the HUD stays on LISTENING, the
# terminal prints nothing, and the assistant is gone until it is restarted.
# That was the single worst failure this app could have, because it looked
# exactly like the model choosing not to reply.
#
# The threshold is turn-scoped rather than idle-scoped, and measured rather than
# guessed. An idle session receives NOTHING: watched for 150 s after a reply,
# not one frame arrived unprompted, so "silence" cannot mean "dead". But an
# ANSWERED turn is fast — first audio at 1.2 s, turn_complete at 3.6 s. Thirty
# seconds is twenty-five times the measured first response, which leaves room
# for a slow tool call (those send their own traffic, which clears the deadline)
# while turning an unbounded hang into a blip.
_STALL_LIMIT = 30.0

_VIS_WIN = 1024        # ~43 ms analysis window at 24 kHz: enough for formants
_VIS_HOP = 480         # 20 ms between frames, i.e. 50 shapes a second

# Both timing constants — how long the first bytes take to sound, and how far
# the timeline may drift — now live in core/playback_timing.py beside the only
# function that reads them.

# Erring early is the safe direction. A viewer tolerates a mouth that moves
# slightly before the sound far better than one that moves after it — the
# broadcast limits are about 45 ms of lag against 125 ms of lead — so where
# this is uncertain it is biased to lead.


def _pcm_visemes(samples, sr: int = 24000):
    """Slice a PCM block into (level, openness, width) frames, one per 20 ms.

    Returns [] on anything unexpected — the mouth falls back to loudness-only
    articulation rather than the caller having to handle an error.
    """
    try:
        x = np.asarray(samples, dtype=np.float32)
        if x.size < _VIS_WIN:
            return []
        win = np.hanning(_VIS_WIN).astype(np.float32)
        freqs = np.fft.rfftfreq(_VIS_WIN, 1.0 / sr)
        b_f1_lo = (freqs >= 150) & (freqs < 450)     # F1 of close vowels
        b_f1_hi = (freqs >= 450) & (freqs < 1100)    # F1 of open vowels
        b_f2_bk = (freqs >= 600) & (freqs < 1300)    # F2 of rounded vowels
        b_f2_fr = (freqs >= 1700) & (freqs < 3200)   # F2 of spread vowels
        b_hiss = (freqs >= 3800) & (freqs < 8000)    # fricatives

        # One frame per hop across the *whole* block. Stepping only while a full
        # window fits stopped 1024 - 480 samples short of the end, so a 200 ms
        # batch yielded 160 ms of schedule: the mouth ran out of frames before
        # the audio ran out of sound, and each batch no longer lined up with the
        # end of the one before it. Losing 20 % of every batch is most of why
        # the mouth did not track the words.
        out = []
        for start in range(0, x.size, _VIS_HOP):
            # The level gates closures, so it is measured over exactly this
            # 20 ms and never looks ahead. The spectrum needs a longer window
            # to resolve formants and may be short-filled at the very end.
            level = _pcm_level(x[start:start + _VIS_HOP])
            seg = x[start:start + _VIS_WIN]
            if seg.size < _VIS_WIN:
                seg = np.concatenate([seg, np.zeros(_VIS_WIN - seg.size,
                                                    dtype=np.float32)])
            if level <= 0.0:
                out.append((0.0, 0.0, 0.0))
                continue
            mag = np.abs(np.fft.rfft((seg - seg.mean()) * win))
            f1l, f1h = float(mag[b_f1_lo].sum()), float(mag[b_f1_hi].sum())
            f2b, f2f = float(mag[b_f2_bk].sum()), float(mag[b_f2_fr].sum())
            hiss = float(mag[b_hiss].sum())

            openness = f1h / (f1l + f1h + 1e-6)
            width = (f2f - f2b) / (f2f + f2b + 1e-6)
            # A wide-open jaw physically cannot purse, so openness damps width.
            # /a/ has a low enough F2 to read as "rounded" on the bands alone;
            # letting openness suppress the width term is what keeps an open
            # vowel from pursing.
            width *= (1.0 - openness) ** 0.8
            # Fricatives are formed with a nearly closed mouth.
            h = hiss / (f1l + f1h + f2b + f2f + hiss + 1e-6)
            openness *= 1.0 - 0.65 * min(1.0, h * 2.5)
            out.append((level,
                        float(min(1.0, max(0.0, openness))),
                        float(min(1.0, max(-1.0, width)))))
        return out
    except Exception:
        return []


def _platform_limits() -> tuple:
    """What the platform forbids, for the prompt. The only machine-dependent bit.

    `core/platform_support` asks the host; `core/prompt_build` does not, so the
    wording can be tested anywhere. A probe that fails must cost the prompt a
    paragraph, not the startup of the app.
    """
    try:
        from core import platform_support
        return tuple(platform_support.describe_for_model(platform_support.detect()))
    except Exception as _e:
        print(f"[Limits] platform capabilities unavailable: {_e}")
        return ()


def _describe_tools(declarations) -> str:
    """Kept as a name for the prompt builder; the wording lives in core."""
    return _prompt_build.describe_tools(declarations)


def _render_prompt(template: str, values: dict) -> str:
    return _prompt_build.render(template, values)


def _get_api_key() -> str:
    """The one accessor, through the config manager.

    This used to read the file directly — and it is the copy the live session
    calls on every connect, so a key rotated in the panel could still be the old
    one on the wire. `core.gemini.api_key()` caches and invalidates; going
    around it is how the cache was bypassed with a stale value.
    """
    try:
        from core.gemini import api_key
        return api_key() or ""
    except Exception:
        return ""


def _load_system_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except Exception:
        return (
            "You are JARVIS, Tony Stark's AI assistant. "
            "Be concise, direct, and always use the provided tools to complete tasks. "
            "Never simulate or guess results — always call the appropriate tool."
        )

def _clean_transcript(text: str) -> str:
    """Kept as the name the receive loop calls; the cleaning lives in core."""
    return _transcript.clean_transcript(text)


def _is_repeat_chunk(txt: str, buf: list) -> bool:
    return _transcript.is_repeat_chunk(txt, buf)


TOOL_DECLARATIONS = [
    # ── Inline tools ─────────────────────────────────────────────────────────
    # These stay here (rather than in an actions/*.py TOOL dict) because their
    # handling is woven into live-session state — vision capture/injection,
    # camera stream, memory writes, the monitor engine, and shutdown. All other
    # tools live in their own action file and are auto-discovered by
    # core.action_loader (see JarvisLive.__init__).
    {
        "name": "system_status",
        "description": (
            "Returns real-time system metrics: CPU usage, RAM, GPU load, CPU temperature, "
            "uptime, and process count. Use when the user asks about computer performance, "
            "temperature, memory, or resource usage."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {},
        }
    },
    {
        "name": "screen_process",
        "description": (
            "Captures the screen or webcam image and lets you analyze it. "
            "MUST be called when user asks what is on screen, what you see, "
            "look at camera, analyze my screen, etc. "
            "You have NO visual ability without this tool. "
            "After the image is captured it is sent directly to you — describe what you see and answer the user's question. "
            "When using camera: the live view stays open until user says close it or calls close_camera. "
            "When the user explicitly asks about what they are pointing at, request screen angle and pointed=true; "
            "if no pointer or permission is available, ask them to enable it and point, do not guess."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "angle": {"type": "STRING", "description": "'screen' to capture display, 'camera' for webcam. Default: 'screen'"},
                "text":  {"type": "STRING", "description": "The question or instruction about the captured image"},
                "pointed": {"type": "BOOLEAN", "description": "True only when the user explicitly asks about a hand-pointed screen location; requires separate user opt-in."}
            },
            "required": ["text"]
        }
    },
    {
        "name": "close_camera",
        "description": (
            "Closes the live camera view shown on screen. "
            "Call when the user says (in ANY language): close camera, stop camera, "
            "turn off camera, that's creepy, etc."
        ),
        "parameters": {"type": "OBJECT", "properties": {}, "required": []}
    },
    {
        "name": "manage_monitor",
        "description": (
            "Add, remove, or list background monitoring topics. "
            "JARVIS checks these topics once a day and alerts the user when there is a new development. "
            "Use 'add' when the user says 'monitor X', 'track X', 'follow X'. "
            "Use 'remove' when the user says 'stop monitoring X'. "
            "Use 'list' when the user asks what is being monitored. "
            "Do NOT add crypto, financial, or trading topics."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type":        "STRING",
                    "description": "add | remove | list",
                },
                "topic": {
                    "type":        "STRING",
                    "description": "Topic to monitor or stop monitoring (e.g. 'space exploration', 'AI news')",
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "shutdown_jarvis",
        "description": (
            "Shuts down the assistant completely. "
            "Call this when the user expresses intent to end the conversation, "
            "close the assistant, say goodbye, or stop Jarvis. "
            "The user can say this in ANY language."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {},
        }
    },
    {
        "name": "save_memory",
        "description": (
            "Save an important personal fact about the user to long-term memory. "
            "Call this silently whenever the user reveals something worth remembering: "
            "name, age, city, job, preferences, hobbies, relationships, projects, or future plans. "
            "Do NOT call for: weather, reminders, searches, or one-time commands. "
            "Do NOT announce that you are saving — just call it silently. "
            "Values must be in English regardless of the conversation language."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "category": {
                    "type": "STRING",
                    "description": (
                        "identity — name, age, birthday, city, job, language, nationality | "
                        "preferences — favorite food/color/music/film/game/sport, hobbies | "
                        "projects — active projects, goals, things being built | "
                        "relationships — friends, family, partner, colleagues | "
                        "wishes — future plans, things to buy, travel dreams | "
                        "notes — habits, schedule, anything else worth remembering"
                    )
                },
                "key":   {"type": "STRING", "description": "Short snake_case key (e.g. name, favorite_food, sister_name)"},
                "value": {"type": "STRING", "description": "Concise value in English (e.g. Fatih, pizza, older sister)"},
            },
            "required": ["category", "key", "value"]
        }
    },
    {
        "name": "recall_memory",
        "description": (
            "Look up a fact you have stored about the user but which is NOT in "
            "the memory block of your system prompt. "
            "The prompt lists the keys it did not have room for under "
            "'[ALSO REMEMBERED]' — if the user asks about anything named there, "
            "call this FIRST. "
            "Also call it before saying you do not know something personal, and "
            "when the user asks what you remember about them (leave query empty "
            "for everything). "
            "This is a local file search: it is instant and costs nothing."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {
                    "type": "STRING",
                    "description": (
                        "Keyword to search for — a name, a topic, a category "
                        "(e.g. 'ayse', 'coffee', 'projects'). "
                        "Leave empty to list everything stored."
                    ),
                },
            },
            "required": [],
        },
    },
    {
        "name": "recall_history",
        "description": (
            "Read back what was actually said, recently — the transcript, not "
            "the memory. Call this when the user refers to something from "
            "earlier ('what did we talk about', 'the thing I asked before', "
            "'the file from yesterday') and it is not in this conversation. "
            "This is a local file read: instant, free, no network. "
            "It returns what was SAID, never stored facts — for those use "
            "recall_memory instead."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "turns": {
                    "type": "INTEGER",
                    "description": "How many recent turns to read back (default 20, max 200).",
                },
                "days": {
                    "type": "INTEGER",
                    "description": (
                        "How many days back to include (default 1 = today only). "
                        "Use 2-3 for 'yesterday' or 'the other day'."
                    ),
                },
            },
            "required": [],
        },
    },
    {
        "name": "undo",
        "description": (
            "Reverse the last change YOU made to this computer — a file you "
            "moved, renamed, created or wrote, or a setting you changed such as "
            "volume, brightness, dark mode or WiFi. "
            "Call this whenever the user says undo, revert, take it back, put it "
            "back, cancel that, or tells you that you did the wrong thing, in ANY "
            "language. "
            "Use action='list' when they ask what can be undone. "
            "This only covers your own actions — it is not the Ctrl+Z of whatever "
            "application is on screen (that is computer_settings with action 'undo')."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "undo (default) — reverse the last change | list — show what can be undone",
                },
            },
            "required": [],
        },
    },
]

class _ReconnectSignal(Exception):
    """Raised inside the session TaskGroup to force a clean, voluntary reconnect
    (e.g. the user picked a new voice — the voice is fixed at connect time, so
    the session must be rebuilt).

    Carries `keep_context`: True for an ordinary rebuild, where the stored
    resumption handle is replayed and the conversation continues; False when the
    new session must genuinely start clean (see the voice-change note in
    _on_voice_change)."""

    def __init__(self, keep_context: bool = True):
        super().__init__()
        self.keep_context = keep_context


def _is_reconnect_signal(exc: BaseException) -> bool:
    """True if `exc` is a _ReconnectSignal, or a(n) (Base)ExceptionGroup that
    wraps one — TaskGroup bundles child exceptions into a group."""
    if isinstance(exc, _ReconnectSignal):
        return True
    if isinstance(exc, BaseExceptionGroup):
        return any(_is_reconnect_signal(sub) for sub in exc.exceptions)
    return False


def _keep_context_of(exc: BaseException) -> bool:
    """Read `keep_context` off a reconnect signal, unwrapping the group the
    TaskGroup put it in. Defaults to True: an unexpected shape must not silently
    wipe the conversation."""
    if isinstance(exc, _ReconnectSignal):
        return getattr(exc, "keep_context", True)
    if isinstance(exc, BaseExceptionGroup):
        for sub in exc.exceptions:
            if _is_reconnect_signal(sub):
                return _keep_context_of(sub)
    return True


def _exception_details(exc: BaseException) -> str:
    """Include TaskGroup causes; str(ExceptionGroup) hides the real error."""
    parts = [f"{type(exc).__name__}: {exc}"]
    for child in getattr(exc, "exceptions", ()):
        parts.append(_exception_details(child))
    return " | ".join(parts)


def _is_invalid_api_key(message: str) -> bool:
    text = message.lower()
    return "api key not valid" in text or "api_key_invalid" in text


def _queue_mic_frame(queue, frame) -> None:
    """Drop a frame under backpressure instead of raising in the event loop."""
    try:
        queue.put_nowait(frame)
    except asyncio.QueueFull:
        pass


def _queue_audio_end(queue) -> None:
    """Queue a turn boundary even when audio backpressure filled the queue."""
    if queue.full():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            pass
    queue.put_nowait({"audio_stream_end": True})


class JarvisLive:
    def __init__(self, ui: AmbientShell):
        # Platform limits are announced once per run, not once per
        # reconnect: a dropped connection is not news about Wayland.
        self._platform_notes_shown = False
        self.ui             = ui
        self._asst_name     = "JARVIS"   # updated each session from config
        self.session              = None
        self.audio_in_queue       = None
        self.out_queue            = None
        self._loop                     = None
        self._conn_backoff             = 0
        from core.retry_control import RetryControl
        self._retry_control = RetryControl()
        self._is_speaking         = False
        self._speaking_lock       = threading.Lock()
        self._phone_active        = False   # True while phone mic is streaming; pauses PC mic
        self._pending_vision       = None    # (img_bytes, mime_type, question, angle) to inject after tool response
        self._vision_cam_active    = False   # True if camera was opened for vision → auto-close after response
        self._vision_close_pending = False   # True after vision injected; next turn_complete closes camera
        self._vision_last_time     = 0.0     # monotonic time of last screen_process call (cooldown guard)
        self._vision_busy          = False   # True while a vision capture/inject cycle is in flight
        self._interrupted          = False   # True while draining audio after user interrupt
        self._interrupt_local_token = None   # ordered pipeline barrier, if any
        # Which engine is holding the conversation, and what it can do.
        # None means Gemini Live — the default and, unless somebody has gone to
        # the providers settings and chosen otherwise, always the case. Every
        # branch below that reads it treats None as "everything is available",
        # so the Live path is exactly what it was.
        self._engine_caps          = None
        # Set only when a local pipeline is running, so push-to-talk can tell it
        # the turn is over. Live decides that on the server; nothing does here.
        self._engine               = None
        # Deadline for "we sent a turn and the server has said nothing since".
        # None means nothing is outstanding. Armed by the send sites, cleared by
        # the first frame of ANY response, watched by _watch_stall().
        self._rx_deadline          = None
        # Transcript-driven mouth shapes for the avatar. Fed from the receive
        # loop as words arrive, drained by the playback loop against the audio.
        self._visemes              = VisemeStream()
        self._last_out_logged      = ""      # de-dupes a re-sent transcript tail
        # Push-to-talk
        self._ptt_enabled          = False
        self._ptt_held             = False
        self._ptt                  = None    # core.hotkey.PushToTalk
        self._out_level            = 0.0     # level of the audio being played right now
        self._echo                 = EchoGuard()
        from core.voice_interrupt import VoiceInterrupt
        # Shares the echo guard: "is this the user" has one answer, not two.
        self._barge_in = VoiceInterrupt(self._echo)
        # `stream.write()` returns when the buffer accepts the audio, not when the
        # speaker has finished with it, so sound is still in the room after the
        # speaking flag drops. Streaming the microphone during that gap is how an
        # assistant ends up answering itself. Measured from the device rather than
        # guessed; see _play_audio.
        self._out_latency          = 0.20    # seconds, replaced with the real value
        self._tail_until           = 0.0     # monotonic time the echo tail expires
        # Wall-clock time at which the audio written next will begin to sound.
        # The mouth is scheduled against this, never against "now": batches are
        # handed to the device far faster than they play, so "now" ran the lips
        # ahead of the words and cut every schedule short. 0 = nothing playing.
        self._play_cursor          = 0.0
        self.ui.on_push_to_talk   = self.set_push_to_talk
        self.ui.ptt_hold          = self._on_ptt
        self.ui.on_text_command   = self._on_text_command
        self.ui.get_session_connected = lambda: self.session is not None
        self.ui.get_retry_state = self._retry_control.snapshot
        self.ui.on_retry_connection = self._retry_control.request
        self.ui.on_remote_clicked = self._make_remote_key
        self.ui.on_interrupt      = self.interrupt
        self.ui.on_voice_change   = self._on_voice_change     # voice picker → rebuild session
        self.ui.on_audio_device_change = self._on_audio_device_change
        self.ui.on_plugins_changed = lambda: self.request_reconnect(
            keep_context=False, reason="plugin permissions changed")
        # True while there is no working microphone. Read by _build_config so
        # the model is TOLD it cannot hear (see _describe_limits) instead of
        # waiting for speech that will never arrive. Reset by
        # _apply_listening_state when a device comes back.
        self._deaf: bool = False
        # Did the microphone ever open on this connection? A loop that never
        # opened it cannot "recover", it starts over.
        self._mic_recovered: bool = False
        # Has the "microphone found" sentence EVER been said? Separate from
        # `_mic_recovered`, which asks "did it come back just now". Conflating
        # them is why the second recovery was silent.
        self._mic_recovered_first: bool = True

        self._reconnect_event: asyncio.Event | None = None
        self._reconnect_keep = True   # False → next rebuild drops the resumption handle

        # ── Session resumption ─────────────────────────────────────────
        # The server issues a resumption handle every few seconds and reissues
        # it as the conversation moves on. Before this, session_resumption was
        # switched ON in the config and the update was never read, so the handle
        # was thrown away and EVERY reconnect — a dropped packet, a voice change,
        # switching microphone — started an empty session. "Unlimited sessions"
        # leaked through exactly this hole.
        #
        # Deliberately in RAM only, never written to disk. Persisting it would
        # make a fresh launch continue yesterday's conversation, which sounds
        # appealing but breaks the session-summary flow: _save_session_summary
        # runs at shutdown and the morning briefing pops it the next day. A
        # conversation that never ends never produces a summary, and the
        # "yesterday we talked about…" line silently disappears.
        self._resume_handle: str | None = None
        self._turn_done_event: asyncio.Event | None = None
        self._dashboard     = None
        self._briefing_sent    = False          # morning briefing fires once per process
        self._sys_monitor      = SystemMonitor()  # persistent cooldown state
        self._proactive        = ProactiveEngine()
        self._last_user_speech = time.monotonic()  # updated on every user utterance
        self._session_log: list[str] = []          # conversation turns for end-of-session summary

        self._enhanced_live = True  # proactive audio; auto-disabled if the server rejects it
        self._tuned_live    = True  # turn-taking / media / thinking knobs; same fallback

        _base_dir = Path(__file__).resolve().parent
        _inline_names = {t["name"] for t in TOOL_DECLARATIONS}

        # File-backed tools: every actions/*.py with a TOOL dict, discovered the
        # same way plugins are. Reserved names = the inline tools above, so an
        # action can never shadow one.
        self._action_registry = discover_actions(
            actions_dir=_base_dir / "actions",
            reserved_names=_inline_names,
            logger=lambda msg: print(f"[Actions] {msg}"),
        )
        # DECLARE WHAT WAS JUST FOUND, in the one place discovery happens.
        #
        # `core.tool_risk` classifies most of these from tables of its own, so
        # the gate never needed `risk_policy` and nothing noticed that seven
        # live tools were absent from it: `open_app` and `reminder` looked, to
        # any reader of the registry, exactly like tools nobody had thought
        # about. Registering them at `risky` changes no decision the gate makes
        # — that is already its answer for an unlisted tool — and it makes the
        # registry say what is true.
        #
        # Here rather than in a startup script because a registration step that
        # can be skipped is a registration step that will be.
        try:
            from core import tool_risk as _tool_risk

            _declared = _tool_risk.register_discovered(self._action_registry.names())
            if _declared:
                print(f"[Actions] declared with the risk registry: "
                      f"{', '.join(sorted(_declared))}")
        except Exception as e:                      # noqa: BLE001
            # A registry that could not be updated leaves every tool at the
            # safe default (`risky`), which is the strict answer. Said out loud
            # rather than swallowed: the next thing to break would be silent.
            print(f"[Actions] could not declare the risk levels — "
                  f"{type(e).__name__}: {e}")

        # Plugins must not collide with either an inline tool or a discovered action.
        _core_names = _inline_names | self._action_registry.names()
        self._plugin_registry = discover_plugins(
            plugins_dir=_base_dir / "plugins",
            core_tool_names=_core_names,
            # Console gets the full boot transcript; the activity log gets only
            # what the user has to know about. Every plugin loading correctly is
            # the expected case and does not belong in their conversation.
            logger=lambda msg: print(f"[Plugins] {msg}"),
            notify=lambda msg: self.ui.write_log(f"SYS: {msg}"),
        )
        self.ui.get_plugins = self._plugin_registry.list_for_ui
        self.ui.get_plugin_settings = self._plugin_registry.settings_schemas  # ⚙ settings tab
        self.ui.reload_plugins = self.reload_plugins  # the panel's "Muat ulang"
        self.ui.request_say = self.plugin_say   # plugins: mid-task speech channel

        # ── Wake word ────────────────────────────────────────────────────────
        # _awake gates the mic (see _listen_audio) and the background speakers.
        # It is True whenever wake word is OFF, so default behaviour is unchanged.
        self._wake_enabled     = get_wake_word_enabled()
        self._awake            = not self._wake_enabled
        self._wake_detector: WakeWordDetector | None = None
        # Tidur otomatis: baca dari config (disimpan di pengaturan) agar bisa
        # diubah tanpa restart. WAKE_SLEEP_TIMEOUT adalah default jika belum ada
        # simpanan.
        self._wake_sleep_timeout = get_wake_sleep_timeout()

        # Restore the saved push-to-talk preference. Doing it here rather than
        # in __init__ means the hotkey thread only exists once there is a
        # session to talk to.
        if get_push_to_talk_enabled():
            try:
                scope = self.set_push_to_talk(True)
                if scope != "global":
                    self.ui.write_log("SYS: Push-to-talk only works while JARVIS "
                                      "has focus — this desktop offers no global key hook.")
            except Exception as e:
                # Respect the saved privacy choice: keep the mic gated until
                # the user explicitly switches push-to-talk off.
                self._ptt_enabled = True
                self.ui.write_log(f"ERR: Push-to-talk unavailable ({e}); mic gated. Disable push-to-talk to listen.")
        # UI control surface for the Wake Word settings section.
        self.ui.wake_is_ready    = wake_is_ready          # () -> bool
        self.ui.wake_get_state   = self._wake_state       # () -> dict
        self.ui.on_wake_toggle   = self._ui_wake_toggle   # (enable: bool) -> str
        self.ui.on_wake_manual   = self._ui_wake_manual   # () -> toggle awake/asleep
        self.ui.on_wake_install  = self._ui_wake_install  # () -> (ok, msg)
        self.ui.on_wake_sleep_timeout = (  # (minutes: float) -> None
            self._ui_wake_sleep_timeout)

        # ── Voice verification ───────────────────────────────────────────────
        # A local voiceprint gate: while it is on and enrolled, nothing is
        # streamed to the model until the owner's voice is verified. Off by
        # default and zero-cost when off (the embedder is numpy-only and the
        # gate is a boolean until enrollment + enable happen). The voiceprint
        # never leaves the machine — see core/voice_auth.py.
        from memory.config_manager import (
            get_voice_auth_enabled,
        )
        from memory.voiceprint_store import default_store as _va_store

        self._voice_auth = VoiceAuth(
            store=_va_store, enabled_reader=get_voice_auth_enabled)
        self._va_mode = "off"        # off / gate / enroll
        self._va_state = "off"       # off / locked / verifying / verified
        self._va_buffer = bytearray()
        self._va_speech_s = 0.0
        self._va_last_speech = 0.0
        self._va_samples: list[bytes] = []
        self._va_busy = False

        # Scheduled routines (board 11). The store is local, gitignored user
        # data; the scheduler is a daemon thread that polls it and hands a due
        # routine to `_fire_routine`, which sends its payload to the session.
        # Off-cost when the list is empty: the tick reads an empty store.
        from memory.routine_store import default_store as _routine_store

        self._routine_store = _routine_store()
        self._routine_scheduler = RoutineScheduler(
            self._routine_store, on_fire=self._fire_routine)
        # UI control surface for the voice-verification card (board 14).
        self.ui.on_voice_auth_toggle = self._ui_voice_auth_toggle
        self.ui.on_voice_auth_enroll = self._ui_voice_auth_enroll
        self.ui.on_voice_auth_enroll_samples = self._ui_voice_auth_enroll_samples
        self.ui.on_voice_auth_delete = self._ui_voice_auth_delete
        self._ui_set_voice_auth_state(self._va_snapshot_state())

    # ── Wake word: state machine ─────────────────────────────────────────────

    def _wake_state(self) -> dict:
        # A loaded, running detector is definitively ready; otherwise fall back
        # to the cheap on-disk model-file check (no Model construction).
        ready = bool(self._wake_detector and self._wake_detector.ready) or wake_is_ready()
        return {"enabled": self._wake_enabled, "awake": self._awake, "ready": ready}

    def _ensure_wake_detector(self) -> bool:
        """Load the detector once (model loads on first start). Idempotent."""
        if self._wake_detector is None:
            self._wake_detector = WakeWordDetector(
                on_detect=self._on_wake_detected,
                logger=lambda m: print(f"[Wake] {m}"),
                notify=lambda m: self.ui.write_log(f"SYS: {m}"),
            )
        if not self._wake_detector.ready:
            return self._wake_detector.start()
        return True

    def _on_wake_detected(self) -> None:
        """Called from the detector thread when 'Hey Jarvis' is heard."""
        self.wake(reason="wake word")

    def wake(self, reason: str = "wake word") -> None:
        if self._awake:
            return
        self._awake = True
        self._last_user_speech = time.monotonic()   # start the auto-sleep clock now
        # A machine with no microphone cannot be woken by a voice — but it can
        # still be woken, by the wake button, and it must not then paint itself
        # LISTENING while deaf. The state says which of the two it is.
        if not self.ui.muted:
            self.ui.set_state("NO MIC" if self._deaf else "LISTENING")
        self.ui.write_log(f"SYS: Awake — {reason}.")

    def sleep(self, reason: str = "timeout") -> None:
        if not self._awake:
            return
        self._awake = False
        self.set_speaking(False)
        self.ui.set_state("SLEEPING")
        self.ui.write_log(f"SYS: Sleeping — {reason}. Say 'Hey Jarvis' to wake me.")

    def _ui_wake_sleep_timeout(self, minutes: float) -> None:
        """User changed the auto-sleep idle time from the settings panel.

        Saved to config and picked up live by the sleep watcher on its next
        tick — no restart needed.
        """
        save_wake_sleep_timeout(minutes)
        self._wake_sleep_timeout = get_wake_sleep_timeout()
        self.ui.write_log(
            f"SYS: Tidur otomatis setelah {int(minutes)} menit diam.")

    async def _run_sleep_watch(self) -> None:
        """Auto-sleep after the configured silence window (wake-word mode only)."""
        while True:
            await asyncio.sleep(5)
            if not self._wake_enabled or not self._awake:
                continue
            with self._speaking_lock:
                speaking = self._is_speaking
            if speaking:
                continue
            if (time.monotonic() - self._last_user_speech) > self._wake_sleep_timeout:
                self.sleep(reason="no speech for 5 minutes")

    # ── Wake word: UI callbacks (called from the Qt thread) ──────────────────

    def _ui_wake_toggle(self, enable: bool) -> str:
        """Enable/disable wake word from the settings UI. Returns a status token:
        'enabled' | 'disabled' | 'need_download'."""
        if enable:
            if not wake_is_ready():
                return "need_download"
            if not self._ensure_wake_detector():
                return "need_download"
            self._wake_enabled = True
            save_wake_word_enabled(True)
            self.sleep(reason="wake word enabled")
            return "enabled"
        else:
            self._wake_enabled = False
            save_wake_word_enabled(False)
            self.wake(reason="wake word disabled")
            return "disabled"

    def _ui_wake_manual(self) -> None:
        """Manual sleep/wake button in the UI."""
        if not self._wake_enabled:
            return
        if self._awake:
            self.sleep(reason="you tapped sleep")
        else:
            self.wake(reason="you tapped wake")

    def _ui_wake_install(self) -> tuple[bool, str]:
        """Download openwakeword + the model (runs in a UI worker thread)."""
        # Triggered by the user pressing the button, so its progress is exactly
        # what they are waiting to see.
        return wake_install(logger=lambda m: print(f"[Wake] {m}"),
                            notify=lambda m: self.ui.write_log(f"SYS: {m}"))

    # ── Voice verification ───────────────────────────────────────────────────
    # The gate lives here, in the session owner, because it sits on the audio
    # path: the mic callback buffers, a worker thread embeds and compares, and
    # the state decides whether anything streams to the model. The policy and
    # the voiceprint live in core/voice_auth.py and memory/voiceprint_store.py.

    def _va_snapshot_state(self) -> str:
        """The single status string the UI and the snapshot read."""
        if not self._voice_auth.is_enabled():
            return "off"
        if self._va_mode == "enroll":
            return "enrolling"
        if not self._voice_auth.is_enrolled():
            return "unenrolled"
        return self._va_state

    def _ui_set_voice_auth_state(self, state: str) -> None:
        """Publish the state to the module-level status (read by the panel)."""
        if state in ("locked", "verifying", "verified"):
            self._va_state = state
        try:
            va_set_status(self._va_snapshot_state())
        except Exception:
            pass
        try:
            self.ui.set_voice_auth_state(self._va_snapshot_state())
        except Exception:
            pass

    def _va_feed(self, indata, sr: int) -> None:
        """Mic callback entry when the gate is on: buffer speech, never
        stream. Splits into verification collection and enrollment collection."""
        if self._va_mode == "enroll":
            self._va_collect_enroll(indata, sr)
        else:
            self._va_collect(indata, sr)

    def _va_collect(self, indata, sr: int) -> None:
        """Accumulate verified speech; run a verification once enough is in.

        Echo is rejected first: while the assistant speaks, the microphone
        hears its own voice, and a gate that accepted that would authenticate
        JARVIS to itself. Only speech the echo guard calls a different voice
        enters the buffer.
        """
        level = _pcm_level(indata)
        try:
            if not is_verifiable_speech(self._echo, indata.tobytes(), sr, level):
                return
        except Exception:
            return
        now = time.monotonic()
        # A stale buffer (no speech for a while) is dropped, not carried
        # forward to be verified against audio that is no longer in the room.
        if now - self._va_last_speech > 5.0:
            self._va_buffer.clear()
            self._va_speech_s = 0.0
        self._va_last_speech = now
        self._va_buffer += indata.tobytes()
        self._va_speech_s += len(indata) / max(1, sr * 2)  # int16 = 2 bytes/sample
        if self._va_speech_s >= MIN_SPEECH_SECONDS and not self._va_busy:
            pcm = bytes(self._va_buffer)
            self._va_buffer.clear()
            self._va_speech_s = 0.0
            self._va_busy = True
            self._ui_set_voice_auth_state("verifying")
            threading.Thread(target=self._va_run_verify, args=(pcm, sr),
                             daemon=True).start()

    def _va_run_verify(self, pcm: bytes, sr: int) -> None:
        """Worker thread: embed + compare, then apply the result through the
        thread-safe UI surface."""
        try:
            result = self._voice_auth.verify(pcm, sr)
        except Exception as e:
            self._va_busy = False
            self._ui_set_voice_auth_state("locked")
            self.ui.write_log(f"ERR: voice verification failed ({e})")
            return
        try:
            if result.passed:
                self._va_state = "verified"
                self._ui_set_voice_auth_state("verified")
                self.ui.write_log("Voice verified — you may speak.")
            else:
                self._va_state = "locked"
                self._ui_set_voice_auth_state("locked")
                self.ui.write_log(f"Voice not verified: {result.reason}")
        finally:
            self._va_busy = False

    def _va_collect_enroll(self, indata, sr: int) -> None:
        """Collect enrollment samples: each chunk of speech becomes one sample."""
        level = _pcm_level(indata)
        try:
            if not is_verifiable_speech(self._echo, indata.tobytes(), sr, level):
                return
        except Exception:
            return
        now = time.monotonic()
        if now - self._va_last_speech > 5.0:
            self._va_buffer.clear()
            self._va_speech_s = 0.0
        self._va_last_speech = now
        self._va_buffer += indata.tobytes()
        self._va_speech_s += len(indata) / max(1, sr * 2)
        if self._va_speech_s >= MIN_SPEECH_SECONDS:
            self._va_samples.append(bytes(self._va_buffer))
            self._va_buffer.clear()
            self._va_speech_s = 0.0
            self.ui.write_log(
                f"Sample {len(self._va_samples)}/{SAMPLES_TO_ENROLL} recorded.")
            if len(self._va_samples) >= SAMPLES_TO_ENROLL:
                self._va_finish_enroll()

    def _va_finish_enroll(self) -> None:
        """Run the enrollment on a worker thread (embedding is not free)."""
        samples = list(self._va_samples)
        self._va_samples.clear()
        threading.Thread(target=self._va_run_enroll, args=(samples,),
                         daemon=True).start()

    def _va_run_enroll(self, samples: list[bytes]) -> None:
        try:
            result = self._voice_auth.enroll(samples, SEND_SAMPLE_RATE)
        except Exception as e:
            self.ui.write_log(f"ERR: enrollment failed ({e})")
            self._va_mode = "off"
            self._ui_set_voice_auth_state(self._va_snapshot_state())
            return
        if result.ok:
            self.ui.write_log(f"Voiceprint enrolled: {result.reason}")
        else:
            self.ui.write_log(f"Enrollment failed: {result.reason}")
        self._va_mode = "off"
        self._ui_set_voice_auth_state(self._va_snapshot_state())

    def _ui_voice_auth_toggle(self, enabled: bool) -> str:
        """Board 14's voice-verification switch. Returns a status sentence."""
        from memory.config_manager import save_voice_auth_enabled
        try:
            ok = save_voice_auth_enabled(bool(enabled))
        except Exception as e:
            return f"Voice verification could not be saved ({e})"
        if not ok:
            return "Voice verification could not be saved"
        if bool(enabled):
            if not self._voice_auth.is_enrolled():
                self.ui.write_log("Voice verification is on, but no voiceprint "
                                  "is enrolled yet — register your voice first.")
                return "Voice verification on (register your voice first)"
            self._va_mode = "gate"
            self._va_state = "locked"
            self._ui_set_voice_auth_state("locked")
            self.ui.write_log("Voice verification on — speak to verify.")
            return "Voice verification on"
        self._va_mode = "off"
        self._va_state = "off"
        self._ui_set_voice_auth_state("off")
        self.ui.write_log("Voice verification off.")
        return "Voice verification off"

    def _ui_voice_auth_enroll(self) -> str:
        """Start collecting enrollment samples from the microphone."""
        if self._va_mode == "enroll":
            return "Enrollment already in progress"
        if not self._voice_auth.is_enabled():
            return "Turn on voice verification before enrolling"
        self._va_mode = "enroll"
        self._va_samples = []
        self._va_buffer.clear()
        self._va_speech_s = 0.0
        self._ui_set_voice_auth_state("enrolling")
        self.ui.write_log("Speak naturally — recording samples for the voiceprint.")
        return "Enrollment started — speak naturally"

    def _ui_voice_auth_enroll_samples(self, samples: list[bytes]) -> str:
        """Enrol samples the security card captured itself (R16).

        The card owns the microphone for enrollment — it shows a level meter
        and plays each sample back so the owner hears what was recorded —
        then hands the finished PCM samples here. The engine embeds and
        stores them locally; nothing leaves the machine.
        """
        samples = [s for s in (samples or []) if s]
        if not samples:
            return "No samples to enrol"
        if not self._voice_auth.is_enabled():
            return "Turn on voice verification before enrolling"
        threading.Thread(target=self._va_run_enroll, args=(samples,),
                         daemon=True).start()
        return "Enrolling voiceprint"

    def _ui_voice_auth_delete(self) -> str:
        """Delete the voiceprint (owner-facing; confirm-gated by the UI)."""
        try:
            self._voice_auth.forget()
        except Exception as e:
            return f"Voiceprint could not be deleted ({e})"
        self._va_mode = "off"
        self._va_state = "off"
        self._ui_set_voice_auth_state("off")
        self.ui.write_log("Voiceprint deleted.")
        return "Voiceprint deleted"

    def plugin_say(self, instruction: str) -> None:
        """
        Thread-safe speech channel for plugins: lets a plugin ask JARVIS to
        say something short WHILE its run() is still executing (plugins block
        their executor thread, so they can't speak through the tool response
        until they finish). The instruction is injected into the Live session
        exactly like a proactive check-in; Gemini phrases it naturally in the
        user's language. Silently a no-op when no session is connected.
        """
        loop = getattr(self, "_loop", None)
        if not loop or not self.session:
            return

        async def _say():
            try:
                await self.session.send_client_content(
                    turns={"role": "user", "parts": [{"text": instruction}]},
                    turn_complete=True,
                )
            except Exception as e:
                print(f"[PluginSay] {e}")

        try:
            asyncio.run_coroutine_threadsafe(_say(), loop)
        except Exception as e:
            print(f"[PluginSay] {e}")

    def reload_plugins(self) -> None:
        """Re-scan the plugins directory and rebind the UI's providers.

        THE PANEL'S "MUAT ULANG" BUTTON LANDS HERE. Discovery ran once at boot;
        a plugin dropped into the folder afterwards was invisible until the
        next restart. This is the same `discover_plugins` call with the same
        arguments, so a reload is a boot for the plugins alone: validated
        manifests, hash checks and gate levels all run again. After the scan,
        the shell's providers point at the new registry and
        `on_plugins_changed` reconnects whatever held the old one.
        """
        from core.plugin_loader import discover_plugins

        _inline_names = {t["name"] for t in TOOL_DECLARATIONS}
        _core_names = (_inline_names | self._action_registry.names())
        self._plugin_registry = discover_plugins(
            plugins_dir=Path(__file__).resolve().parent / "plugins",
            core_tool_names=_core_names,
            logger=lambda msg: print(f"[Plugins] {msg}"),
            notify=lambda msg: self.ui.write_log(f"SYS: {msg}"),
        )
        self.ui.get_plugins = self._plugin_registry.list_for_ui
        self.ui.get_plugin_settings = self._plugin_registry.settings_schemas
        reconnect = getattr(self.ui, "on_plugins_changed", None)
        if callable(reconnect):
            reconnect()
        print("[Plugins] registry reloaded — %d plugin file(s)"
              % len(self._plugin_registry.list_for_ui()))

    def _fire_routine(self, routine: Routine) -> None:
        """Called BY the scheduler thread when a routine is due.

        Runs on the scheduler's thread, so the payload is marshalled onto the
        session's loop exactly like `plugin_say` — the same shape every other
        cross-thread "say this" uses. The payload is the command text the user
        stored; the session treats it as a user turn and Gemini answers it.
        """
        loop = getattr(self, "_loop", None)
        if not loop or not self.session:
            self.ui.write_log(f"[Routine] {routine.name} skipped (no session).")
            return
        text = str(routine.payload or "").strip()
        if not text:
            return

        async def _say():
            try:
                await self.session.send_client_content(
                    turns={"role": "user", "parts": [{"text": text}]},
                    turn_complete=True,
                )
                self.ui.write_log(f"[Routine] {routine.name} fired.")
            except Exception as e:
                print(f"[Routine] {routine.name} failed: {e}")

        try:
            asyncio.run_coroutine_threadsafe(_say(), loop)
        except Exception as e:
            print(f"[Routine] {routine.name}: {e}")

    async def _run_routine_scheduler(self) -> None:
        """Start the routine scheduler for the session and stop it on exit.

        The scheduler owns its own daemon thread; this task only brackets its
        life so it does not outlive the session. When the task is cancelled
        (the TaskGroup ends the session), the `finally` stops the thread.
        """
        self._routine_scheduler.start()
        try:
            while True:
                await asyncio.sleep(3600)
        finally:
            self._routine_scheduler.stop()

    # ── stall watchdog ───────────────────────────────────────────────────────

    def _arm_stall(self) -> None:
        """A user turn has gone out; start the clock if one is not already running.

        Deliberately does NOT push an existing deadline forward. The question is
        "how long since the server last said anything while we were waiting",
        not "how long since the most recent send" — otherwise a burst of sends
        into a dead socket would keep resetting the very timer meant to catch it.
        """
        if self._rx_deadline is None:
            self._rx_deadline = time.monotonic() + _STALL_LIMIT

    def _clear_stall(self) -> None:
        """The server spoke, so the return path is alive."""
        self._rx_deadline = None

    async def _watch_stall(self) -> None:
        """Rebuild the session when a sent turn goes unanswered past the limit.

        The reconnect keeps the resumption handle, so the conversation survives:
        this costs a couple of seconds and a line in the log, where before it
        cost the rest of the session with no indication anything was wrong.
        """
        while True:
            await asyncio.sleep(2)
            deadline = self._rx_deadline
            if deadline is None or time.monotonic() < deadline:
                continue
            self._clear_stall()
            print(f"[JARVIS] ⚠️  No response for {_STALL_LIMIT:.0f}s — "
                  f"the live session is not answering. Rebuilding it.")
            self.ui.write_log("SYS: The model stopped answering — reconnecting.")
            self.request_reconnect(keep_context=True, reason="no response")
            return          # this session is going away; the new one gets its own watcher

    def request_reconnect(self, keep_context: bool = True, reason: str = ""):
        """Thread-safe: ask the run loop to tear down and rebuild the Live
        session. Called from the Qt thread. No-op until the async loop and
        reconnect event exist.

        `keep_context=False` drops the resumption handle so the new session
        starts empty — only for changes the server cannot apply to a resumed
        session."""
        loop = getattr(self, "_loop", None)
        ev   = self._reconnect_event
        self._reconnect_keep   = keep_context
        self._reconnect_reason = reason
        if loop and ev is not None:
            loop.call_soon_threadsafe(ev.set)

    def _on_voice_change(self):
        """Voice picker applied.

        The voice is baked into the session at connect time, so a rebuild is
        required. It is rebuilt WITHOUT the resumption handle on purpose:
        resuming restores the server's own session state, and the safe reading
        is that it restores the voice with it — which would make the picker
        appear to do nothing. Losing context here is acceptable because changing
        voice is a deliberate, rare act; losing it on a dropped packet was not."""
        self.request_reconnect(keep_context=False, reason="new voice")

    def _on_audio_device_change(self):
        """Microphone or speaker changed. Both streams are opened inside the
        session TaskGroup, so they can only be re-opened by rebuilding it —
        but the conversation is kept, which is the whole reason resumption
        landed before this feature did."""
        self.request_reconnect(keep_context=True, reason="audio device")

    def _ensure_executor(self):
        """Give the loop a working thread pool before every connect.

        Reported: a reconnect died with "cannot schedule new futures after
        shutdown" while resolving Gemini's address — the loop's default pool
        had been shut down underneath a loop that was still running. Name
        resolution, every tool and every `to_thread` go through that pool, so
        once it is gone the assistant can never connect again and retries the
        same failure forever. Whatever shut it, a fresh pool here turns that
        into one lost attempt instead of a dead session.

        The loop owns a pool of our own rather than asyncio's default, sized so
        a long coding job or a slow tool cannot starve address lookups."""
        from concurrent.futures import ThreadPoolExecutor
        loop = asyncio.get_running_loop()
        ex = getattr(loop, "_default_executor", None)
        dead = ex is not None and (getattr(ex, "_shutdown", False)
                                   or getattr(ex, "_broken", False))
        if ex is None or dead or getattr(loop, "_executor_shutdown_called", False):
            if dead:
                print("[JARVIS] ⚠️  Thread pool was shut down — replacing it")
                self.ui.write_log("SYS: Recovered from a stopped worker pool.")
            # Without this flag reset, asyncio refuses the new pool as well.
            if getattr(loop, "_executor_shutdown_called", False):
                loop._executor_shutdown_called = False
            loop.set_default_executor(
                ThreadPoolExecutor(max_workers=32, thread_name_prefix="jarvis"))

    async def _watch_reconnect(self):
        """Session-scoped task: when a voluntary reconnect is requested, raise a
        signal that unwinds the TaskGroup so the run loop rebuilds the session."""
        assert self._reconnect_event is not None
        await self._reconnect_event.wait()
        self._reconnect_event.clear()
        keep   = self._reconnect_keep
        reason = getattr(self, "_reconnect_reason", "") or "settings"
        self.ui.write_log(
            f"SYS: Applying {reason} — reconnecting"
            + ("..." if keep else " (starting a fresh conversation)...")
        )
        raise _ReconnectSignal(keep_context=keep)

    def _make_remote_key(self):
        """Called from Qt main thread when user presses Remote Control."""
        if self._dashboard is None:
            self.ui.write_log(
                "SYS: Dashboard unavailable. "
                "Run: pip install fastapi \"uvicorn[standard]\" cryptography"
            )
            return None
        # The firewall is fixed HERE, not at startup: this is the moment the
        # user asked for the phone dashboard, so a Windows admin prompt now has
        # an obvious reason. Once per run, and a no-op when nothing is blocked.
        try:
            from dashboard.server import PORT, SECURE_PORT, fix_network_access
            threading.Thread(target=fix_network_access, args=(PORT, SECURE_PORT),
                             daemon=True, name="dashboard-firewall").start()
        except Exception as e:
            print(f"[Dashboard] Firewall check skipped: {e}")
        key    = self._dashboard.new_key()
        url    = self._dashboard.get_url()
        manual = self._dashboard.get_manual_url()
        # The bind error travels with the URL because the UI has no reference to
        # this object — it only ever sees what this callback returns.
        return (url, key, self._dashboard.get_pairing_url(key), manual,
                getattr(self._dashboard, "_bind_error", "") or "")

    def _on_text_command(self, text: str):
        if not self._loop or not self.session:
            self.ui.write_log("SYS: The session is not ready; your command was not sent.")
            return False
        from core import input_source
        input_source.mark("typed")
        if self._wake_enabled and not self._awake:
            self.ui.write_log("SYS: I'm asleep — say 'Hey Jarvis' or tap WAKE NOW first.")
            return False
        future = asyncio.run_coroutine_threadsafe(
            self.session.send_client_content(
                turns={"role": "user", "parts": [{"text": text}]},
                turn_complete=True
            ), self._loop)

        def report_failure(done):
            try:
                done.result()
            except Exception as exc:
                self.ui.write_log(f"ERR: The command could not be sent: {type(exc).__name__}: {exc}")

        future.add_done_callback(report_failure)
        return future  # completion means the send finished, not that the action succeeded

    def _tail_active(self) -> bool:
        """True while the speakers may still be finishing our last sentence."""
        return time.monotonic() < self._tail_until

    def set_speaking(self, value: bool):
        with self._speaking_lock:
            self._is_speaking = value
        from core.voice_interrupt import arm_for
        arm_for(getattr(self, "_barge_in", None), value)   # zeroed per answer
        if value:
            self._tail_until = 0.0
        else:
            # Hold the guard open across the device's own output latency plus a
            # margin for the room. The microphone is NOT muted during it — the
            # guard still lets a genuine reply through, so answering instantly
            # still works. Only our own echo is dropped.
            self._tail_until = time.monotonic() + self._out_latency + _TAIL_MARGIN
        if not value:
            # The echo history is deliberately NOT cleared here: the tail above
            # still needs it to recognise our own voice. It is dropped when the
            # tail expires. What the guard learned about the room always stays.
            self._out_level = 0.0
        if value:
            self.ui.set_state("SPEAKING")
        elif not self.ui.muted:
            self.ui.set_state("LISTENING")

    def set_push_to_talk(self, enabled: bool) -> str:
        """Turn hold-to-talk on or off. Returns the scope actually achieved."""
        from core.hotkey import PushToTalk

        if not enabled and self._ptt_held:
            self._on_ptt(False)
        self._ptt_enabled = bool(enabled)
        self._ptt_held = False
        if not enabled:
            if self._engine is not None and self._loop is not None:
                self._loop.call_soon_threadsafe(setattr, self._engine, "auto_turn", True)
            if self._ptt is not None:
                self._ptt.stop()
                self._ptt = None
            return "off"

        if self._ptt is None:
            self._ptt = PushToTalk(self._on_ptt)
        try:
            scope = self._ptt.start()
        except Exception:
            # Do not leave an invisible, permanently closed PTT gate after the
            # settings panel rolls back the failed activation.
            self._ptt_enabled = False
            self._ptt_held = False
            self._ptt = None
            raise
        if self._engine is not None and self._loop is not None:
            self._loop.call_soon_threadsafe(setattr, self._engine, "auto_turn", False)
        # A window-scoped chord is a real limitation, not a detail — say it once
        # in the log so nobody wonders why it does nothing while another app is
        # focused. Reporting it must never be able to undo the thing it reports.
        try:
            self.ui.write_log(
                f"SYS: Push-to-talk on — hold {self._ptt.label}"
                + ("." if scope == "global"
                   else " (works while this window is focused)."))
        except Exception:
            pass
        return scope

    def _on_ptt(self, held: bool) -> None:
        """Chord pressed or released — may arrive on the hotkey thread."""
        was_held = self._ptt_held
        self._ptt_held = held
        if held:
            # Holding the key is also a way to wake it, so push-to-talk works
            # without having to say the wake word first.
            if self._wake_enabled and not self._awake:
                self._awake = True
                self._last_user_speech = time.monotonic()
        # The gate stops PCM immediately on release. Without an explicit end
        # marker Gemini never receives silence and may wait forever for VAD.
        # Queue the marker behind the PCM so the local STT pipeline also flushes
        # only after the last captured frame has actually been consumed.
        if (not held and was_held and self._ptt_enabled
                and self._loop is not None and self.out_queue is not None):
            self._loop.call_soon_threadsafe(_queue_audio_end, self.out_queue)
        try:
            if held:
                state = "LISTENING"
            else:
                # Releasing the key does NOT mean the assistant went to sleep.
                #
                # This used to paint SLEEPING unconditionally, and SLEEPING in
                # this app means one specific thing — the wake-word gate is
                # closed, the lids are down, nothing is being listened to at all.
                # With push-to-talk on, every key release asserted that, so
                # tapping WAKE NOW appeared to do nothing: the assistant really
                # did wake, and the next release immediately painted it asleep
                # again. Two different ideas were sharing one state.
                state = ("SLEEPING" if (self._wake_enabled and not self._awake)
                         else "LISTENING")
            self.ui.set_state(state)
        except Exception:
            pass

    def interrupt(self) -> None:
        """Schedule interruption on the owner loop; called from the Qt thread."""
        loop, queue = self._loop, self.audio_in_queue
        if loop is None or queue is None or not loop.is_running():
            return
        try:
            loop.call_soon_threadsafe(self._interrupt_on_loop, queue)
        except RuntimeError:
            pass  # The session closed between is_running() and scheduling.

    def _interrupt_on_loop(self, queue) -> None:
        # An old GUI callback must not interrupt a replacement connection.
        if queue is not self.audio_in_queue:
            return
        self._interrupted = True
        speech_sync.reset(self)
        drained = playback_buffer.drain(queue)
        if drained:
            print(f"[JARVIS] ✋ Interrupted — {drained} audio chunks discarded")
        self.set_speaking(False)
        self._visemes.reset()
        self._play_cursor = 0.0
        if self._turn_done_event:
            self._turn_done_event.clear()
        self._interrupt_local_token = None
        if self._engine is not None:
            try:
                self._interrupt_local_token = self._engine.interrupt()
            except Exception:
                pass
        self.ui.write_log("SYS: Interrupted — listening...")

    def speak(self, text: str):
        if not self._loop or not self.session:
            return
        asyncio.run_coroutine_threadsafe(
            self.session.send_client_content(
                turns={"role": "user", "parts": [{"text": text}]},
                turn_complete=True
            ),
            self._loop
        )

    def speak_error(self, tool_name: str, error: str):
        short = str(error)[:120]
        self.ui.write_log(f"ERR: {tool_name} — {short}")
        self.speak(f"Sir, {tool_name} encountered an error. {short}")

    def _build_config(self) -> types.LiveConnectConfig:
        from datetime import datetime

        # Load customization from config — through the config manager, so a
        # mid-write file is read the same way everywhere
        # else. The inline `open(...).read()` also left the handle to the
        # garbage collector on every reconnect.
        try:
            from memory.config_manager import load_api_keys
            _cfg = load_api_keys()
            self._asst_name = (_cfg.get("assistant_name") or "JARVIS").strip() or "JARVIS"
            _user_name = (_cfg.get("user_name") or "").strip()
        except Exception:
            self._asst_name = "JARVIS"
            _user_name = ""

        # The UI parses speaker prefixes using the same name as this session.
        self.ui._assistant_name = self._asst_name

        memory     = load_memory()
        mem_str    = format_memory_for_prompt(memory)
        sys_prompt = _load_system_prompt()

        # The date and time block: `now` is read here, the wording is not.
        time_ctx = _prompt_build.time_block(datetime.now())

        # Identity injection — overrides any hardcoded name in prompt.txt.
        # The wording lives in core/prompt_build.py: address form is a property
        # of the language being spoken, stated as a principle rather than a
        # two-language lookup, and that argument belongs with the text it is
        # about rather than in the middle of a config builder.
        identity_ctx = _prompt_build.identity_block(self._asst_name, _user_name)

        # Everything the model is told about *itself* is derived here, not
        # written into prompt.txt: the name comes from config, the platform from
        # the host, the capability list from the registries that were just
        # discovered. Rename the assistant, add a plugin or move to another OS
        # and this follows without anyone editing a prompt.
        _all_decls = (TOOL_DECLARATIONS
                      + self._action_registry.get_tool_declarations()
                      + self._plugin_registry.get_tool_declarations())

        # An engine that cannot do something is not offered the tool for it.
        #
        # The filtering, the budget and the name list are in
        # `core/prompt_build.py` now, because they decide what the model is
        # TOLD about itself and none of it needs a live session to test.
        # `self._engine_caps is None` is Gemini Live and skips all of it, so
        # the declaration list is byte-for-byte what it has always been.
        _all_decls, _blocked_n = _prompt_build.withhold(_all_decls, self._engine_caps)
        if _blocked_n:
            print(f"[JARVIS] {_blocked_n} tool(s) withheld — "
                  f"this engine cannot serve them")

        # Apply the provider's budget before describing capabilities, and while
        # tier/brief metadata still exists. Otherwise the prompt promises tools
        # that the pipeline later drops and plugin priorities are lost.
        if self._engine_caps is not None:
            from providers import schema as _schema
            _offered = _schema.budget(_all_decls,
                                      max_tools=self._engine_caps.get("max_tools"),
                                      max_chars=self._engine_caps.get("max_tool_chars"),
                                      preferred_names=(_schema.VISUAL_TOOLS if self._engine_caps.get("prioritize_visual_tools") else ()))
            _kept_names = {_prompt_build.tool_name(d) for d in _offered}
            _omitted = [_prompt_build.tool_name(d) for d in _all_decls
                        if _prompt_build.tool_name(d) not in _kept_names]
            if _omitted:
                self.ui.write_log("Tool budget omitted: " + ", ".join(_omitted))
            _all_decls = _offered

        _names = {_prompt_build.tool_name(d) for d in _all_decls}
        sys_prompt = _render_prompt(sys_prompt, {
            "assistant_name": self._asst_name,
            "platform": f"{_platform.system()} {_platform.release()}".strip(),
            "capabilities": _describe_tools(_all_decls),
            "limits": _prompt_build.describe_limits(
                platform_lines=_platform_limits(),
                has_vision="screen_process" in _names,
                # A machine with no microphone must be told it cannot hear.
                # This was the constant `True`, so a deaf build was instructed
                # to listen and then sat silent while the user spoke into
                # nothing — and the user had no way to know which side of the
                # app was broken.
                has_mic=not self._deaf,
            ),
        })

        from core.visual_guidance import guidance as _visual_guidance
        _visual_notes = _visual_guidance(_names)
        if _visual_notes:
            sys_prompt += "\n\n[VISUAL EXPLANATIONS]\n" + _visual_notes

        parts = [time_ctx, identity_ctx]
        if mem_str:
            parts.append(mem_str)
        parts.append(sys_prompt)

        cfg = dict(
            response_modalities=["AUDIO"],
            output_audio_transcription={},
            input_audio_transcription={},
            system_instruction="\n".join(parts),
            # strip_meta drops this project's own `tier` / `brief` keys, which
            # exist for the local-engine tool budget and are not part of the
            # Gemini function-declaration schema — an unknown field there is a
            # validation error, not something the API ignores. A declaration
            # that carries neither comes back as the same object, so what
            # Gemini receives is unchanged from the previous release.
            tools=[{"function_declarations": strip_meta(_all_decls)}],
            # Asks the server to issue session-resumption handles. Enabled but
            # NOT yet used: no handle is captured from the resumption update and
            # none is passed back here, so a reconnect starts a fresh session
            # rather than continuing the old one. Left on because the handles
            # cost nothing and are the prerequisite for doing it properly.
            # Hand back the handle captured from the last session_resumption
            # update. `handle=None` is exactly the old behaviour (ask for
            # handles, start fresh), so the first connect of a run is unchanged.
            session_resumption=types.SessionResumptionConfig(
                handle=self._resume_handle
            ),
            # Sliding-window compression: session never dies from a full context
            # window — JARVIS can stay in one conversation for hours
            context_window_compression=types.ContextWindowCompressionConfig(
                sliding_window=types.SlidingWindow(),
            ),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=get_voice()
                    )
                )
            ),
        )
        if self._enhanced_live:
            # Proactive audio: JARVIS stays silent when speech isn't addressed
            # to it (background chatter, talking to someone else in the room).
            # (Affective dialog was dropped: gemini-3.1-flash-live does not
            #  support it, and it never reliably detected tone in practice.
            #  To restore it on a 2.5 native-audio model, add back:
            #  cfg["enable_affective_dialog"] = True )
            if get_proactive_audio_enabled():
                cfg["proactivity"] = types.ProactivityConfig(proactive_audio=True)

        if self._tuned_live:
            cfg.update(self._tuning_config())

        return types.LiveConnectConfig(**cfg)

    def _tuning_config(self) -> dict:
        """The optional knobs, kept apart so one bad field can be dropped wholesale.

        Every one of these is a preview-API field. If a future model release
        stops accepting any of them the connection fails at setup, so the run
        loop turns `_tuned_live` off and reconnects on the plain config rather
        than leaving the user with an assistant that will not start.
        """
        out: dict = {}

        # How long the server waits through a pause before deciding your turn is
        # over. This — not the size of the prompt — is what most of the delay
        # before a reply actually is, and the default has to suit everybody, so
        # it is necessarily cautious.
        turn = get_turn_tuning()
        if turn.get("enabled", True):
            detect = types.AutomaticActivityDetection(
                silence_duration_ms=turn["silence_ms"],
                prefix_padding_ms=turn["prefix_ms"],
            )
            if turn["end_sensitivity"] == "high":
                detect.end_of_speech_sensitivity = types.EndSensitivity.END_SENSITIVITY_HIGH
            elif turn["end_sensitivity"] == "low":
                detect.end_of_speech_sensitivity = types.EndSensitivity.END_SENSITIVITY_LOW
            if turn["start_sensitivity"] == "high":
                detect.start_of_speech_sensitivity = types.StartSensitivity.START_SENSITIVITY_HIGH
            elif turn["start_sensitivity"] == "low":
                detect.start_of_speech_sensitivity = types.StartSensitivity.START_SENSITIVITY_LOW
            out["realtime_input_config"] = types.RealtimeInputConfig(
                automatic_activity_detection=detect)

        # Screenshots and camera frames are tokenised at this resolution and then
        # stay in the session's context. 'medium' keeps on-screen text legible
        # for a fraction of a full-resolution frame.
        res = get_media_resolution()
        if res != "default":
            out["media_resolution"] = {
                "low":    types.MediaResolution.MEDIA_RESOLUTION_LOW,
                "medium": types.MediaResolution.MEDIA_RESOLUTION_MEDIUM,
                "high":   types.MediaResolution.MEDIA_RESOLUTION_HIGH,
            }[res]

        # Thinking is left at the server default deliberately. Forcing the budget
        # to zero was measured on gemini-3.1-flash-live over interleaved trials
        # and did not make the first word arrive sooner — this model does not
        # appear to deliberate on the Live path, so pinning the field only adds a
        # way for a future release to behave differently. Set "thinking_enabled"
        # in config/api_keys.json to true to let it reason instead.
        if get_thinking_enabled():
            out["thinking_config"] = types.ThinkingConfig(thinking_budget=-1)

        return out

    async def _execute_tool(self, fc) -> types.FunctionResponse:
        name = fc.name
        args = dict(fc.args or {})
        # No new model-initiated tools while a human reviews a live order.
        # This is not a sandbox and cannot stop already-running external apps.
        from core.trade_guard import active as trade_review_active
        if trade_review_active():
            return types.FunctionResponse(
                id=fc.id, name=name,
                response={"result": "An MT5 order is awaiting local review. No tool was run."})

        print(f"[JARVIS] 🔧 {name}  {args}")
        _t_tool = time.monotonic()
        self.ui.set_state("THINKING")


        if name == "save_memory":
            category = args.get("category", "notes")
            key      = args.get("key", "")
            value    = args.get("value", "")
            from core import guest_mode
            if guest_mode.active():
                result = {"result": "Guest mode is active; this memory was not saved."}
            elif not key or not value:
                result = {"result": "A key and value are required; memory was not saved."}
            else:
                from core import action_gate as _gate
                def _save():
                    update_memory({category: {key: {"value": value}}})
                    return "Memory saved."
                verdict = await asyncio.to_thread(_gate.check, name, _save, args)
                result = {"result": verdict.message}
            if not self.ui.muted:
                self.ui.set_state("LISTENING")
            return types.FunctionResponse(id=fc.id, name=name, response=result)

        loop   = asyncio.get_event_loop()
        result = "Done."

        try:
            if _dispatch.handles(name):
                # THE STATELESS TOOLS GO THROUGH THE GATE TOO, and they were the
                # quietest hole: `undo` and `manage_monitor` are classified
                # `risky` (a reversal that cannot be reversed, a display setting
                # that cannot be put back) and ran here with no banner and no
                # audit line at all. The other three are `safe`, so this costs
                # them one executor hop and gains them an audit record.
                #
                # `asyncio.run` inside the executor thread, not on this one: the
                # gate wants a plain callable and the tool is a coroutine. The
                # executor thread has no loop of its own, which is what makes
                # running one there legal — doing it here would raise.
                from core import action_gate as _gate

                def _run_dispatch():
                    return asyncio.run(_dispatch.dispatch(name, args))

                _verdict = await loop.run_in_executor(
                    None, lambda: _gate.check(name, _run_dispatch, args))
                # A parked or refused action has not run: preserve the gate's
                # message so the assistant cannot report a fabricated success.
                result = _verdict.message or "Done."

            elif name == "screen_process":
                import time as _t_mod
                _now = _t_mod.monotonic()
                _cooldown = 4.0  # seconds — covers echo window after speaking ends
                if self._vision_busy or (_now - self._vision_last_time) < _cooldown:
                    _wait = max(0, _cooldown - (_now - self._vision_last_time))
                    print(f"[Vision] ⏳ Cooldown active ({_wait:.1f}s remaining) — ignoring duplicate call")
                    result = "Vision is still processing the previous request. I will not call this again."
                else:
                    self._vision_busy      = True
                    self._vision_last_time = _now
                    angle     = args.get("angle", "screen").lower()
                    user_text = args.get("text", "What do you see?")
                    pointed = args.get("pointed") is True
                    if pointed and angle == "camera":
                        raise ValueError("Pointed analysis only supports the screen.")
                    from core import vision_gate
                    capture = (_capture_camera if angle == 'camera' else
                               _capture_pointed_screen if pointed else _capture_screen)
                    captured, gate_message = await loop.run_in_executor(
                        None, lambda: vision_gate.capture(args, capture))
                    if captured is None:
                        self._vision_busy = False
                        self._vision_last_time = 0.0
                        result = gate_message
                    else:
                        img_b, mime_t = captured
                        if angle == "camera":
                            self.ui.start_camera_stream()
                            self._vision_cam_active = True
                            _stall = "camera"
                        else:
                            if pointed:
                                user_text = ("The red ring marks the approximate location the user pointed at. "
                                             "Use it only as a guide and say if the target is unclear.\n" + user_text)
                                self.ui.write_log("SYS: Pointed screen captured for the current vision request.")
                            _stall = "screen"
                        self._pending_vision = (img_b, mime_t, user_text, angle)
                        result = (
                            f"[VISION_ACTIVE] {_stall.capitalize()} captured and attached to this "
                            f"same exchange. Do not acknowledge and do not answer yet — the image "
                            f"is arriving with this result. Reply once, from what you actually see "
                            f"in it."
                        )

            elif name == "close_camera":
                self.ui.stop_camera_stream()
                result = "Camera closed."

            elif name == "shutdown_jarvis":
                self.ui.write_log("SYS: Shutdown requested.")
                async def _do_shutdown():
                    await self._save_session_summary()
                    if self.session:
                        try:
                            await self.session.send_client_content(
                                turns={"role": "user", "parts": [{"text": "Say a brief natural goodbye to the user."}]},
                                turn_complete=True,
                            )
                        except Exception:
                            pass
                    await asyncio.sleep(1.5)
                    import os as _os
                    _os._exit(0)
                asyncio.create_task(_do_shutdown())

            elif self._action_registry.has(name):
                # file_processor: fall back to the currently-uploaded file when none is given
                if name == "file_processor" and not args.get("file_path") and self.ui.current_file:
                    args["file_path"] = self.ui.current_file
                # dev_agent: a folder in the upload box is where the work goes.
                #
                # Decided HERE, not left to the model. Told plainly in the tool
                # description, it still answered "create a quiz plugin" with
                # mode='build' — a brand-new project in Desktop/JarvisProjects,
                # nowhere near the folder the user had just handed it. Somebody
                # who loads a folder and asks for something means "in this
                # folder", so every coding request goes there; clearing the
                # upload box (✕) is how to ask for a separate new project.
                if (name == "dev_agent" and not args.get("folder")
                        and self.ui.current_file
                        and Path(self.ui.current_file).is_dir()
                        and str(args.get("mode") or "").lower() != "status"):
                    args["folder"] = self.ui.current_file
                    args["mode"] = "improve"
                _ctx = {"player": self.ui, "speak": self.speak,
                        "response": None, "session_memory": None}
                # ── The gate ────────────────────────────────────────────────
                # Classified HERE, on the call and its arguments, not on the
                # tool's name: `computer_settings` is `volume_up` or `shutdown`
                # depending on `args`, and those two must not share an answer.
                #
                # `self_gated` names the actions that already call
                # `core.confirm` with a sentence written for the specific
                # operation. Asking again would put two banners on screen for
                # one shutdown.
                from core import action_gate as _gate
                _verdict = await loop.run_in_executor(
                    None,
                    lambda: _gate.check(
                        name,
                        lambda: self._action_registry.run(name, args, _ctx),
                        args,
                        self_gated=action_gate_self_gated(name, args),
                    ))
                r = _verdict.message
                result = r or "Done."
                # A call that was PARKED did not run, so there is no content to
                # mirror and no state to correct. The banner is already up; the
                # model has been handed the sentence to say.
                if not _verdict.ran:
                    r = ""
                # web_search: mirror results to the on-screen content panel
                if (name == "web_search" and r
                        and not _briefing.news_failed(r)):
                    _mode  = args.get("mode", "search")
                    _query = args.get("query") or ", ".join(args.get("items", []))
                    _label = f"{_mode.upper()} — {_query[:38]}" if _query else _mode.upper()
                    # unwrap: the untrusted markers are for the MODEL. Showing
                    # them to the person who asked for the search is the
                    # machinery leaking into the interface.
                    self.ui.show_content(_label, outcome.unwrap(r))

            else:
                if self._plugin_registry.has(name):
                    # Imported HERE and not reused from the branch above: the
                    # action path binds `_gate` inside its own `elif`, so it is
                    # an unbound local on every other path. Cheap either way.
                    from core import action_gate as _gate
                    # A PLUGIN IS ASKED ABOUT BY ITS OWN MANIFEST, and through
                    # the same gate as an action — not by a second copy of the
                    # decision. `classify` would answer `risky` for every
                    # plugin forever (it has never heard the name), which is
                    # safe but teaches the user to dismiss banners: the honest
                    # ones read public exchange rates.
                    #
                    # Omission is still risky. A plugin with no manifest, or one
                    # whose manifest states no level, gets the banner and a
                    # reason that says so.
                    _verdict = await loop.run_in_executor(
                        None,
                        lambda: _gate.check(
                            name,
                            lambda: self._plugin_registry.run(
                                name, args, player=self.ui, session_memory=None),
                            args,
                            plugin_level=self._plugin_registry.declared_level(name),
                        ))
                    # Preserve pending/refusal messages; an empty result gives
                    # the model no way to distinguish a held call from success.
                    result = _verdict.message or "Done."
                else:
                    result = f"Unknown tool: {name}"

        except Exception as e:
            if name == "screen_process":
                self._vision_busy = False
                self._vision_cam_active = False
                self._vision_last_time = 0.0
            result = f"Tool '{name}' failed: {e}"
            traceback.print_exc()
            self.speak_error(name, e)

        if not self.ui.muted:
            self.ui.set_state("LISTENING")

        # How long the tool itself took. A long silence after a tool call is
        # either this number or the model's own time before and after it — and
        # without it the two look identical from the outside.
        # Untrusted results may contain private email or browser text. Do not
        # copy even a prefix into the persistent console/logbook.
        _result_log = "[untrusted content omitted]" if "<<<UNTRUSTED source=" in str(result) else str(result)[:80]
        print(f"[JARVIS] 📤 {name} ({(time.monotonic() - _t_tool) * 1000:.0f} ms) "
              f"→ {_result_log}")

        # A tool that declared itself NON_BLOCKING also says when its answer may
        # re-enter the conversation. Without this the model finishes whatever it
        # was saying and then reads the result out on top of it — which, for
        # something like a phone call already ringing, is exactly the noise the
        # non-blocking call was meant to avoid. Tools that declared nothing get
        # the API default and behave as they always have.
        _sched = (self._action_registry.scheduling(name)
                  or self._plugin_registry.scheduling(name))
        _extra = {"scheduling": _sched} if _sched else {}
        return types.FunctionResponse(
            id=fc.id, name=name,
            response={"result": result},
            **_extra
        )

    async def _send_realtime(self):
        while True:
            msg = await self.out_queue.get()
            if msg.get("audio_stream_end"):
                if self._engine is not None:
                    await self._engine.flush_microphone(SEND_SAMPLE_RATE)
                else:
                    await self.session.send_realtime_input(audio_stream_end=True)
                continue
            # Gemini 3.x Live rejects the old realtime_input.media_chunks field
            # (what `media=...` maps to) and closes the socket with a 1007. Send
            # mic / phone PCM through the new `audio` field instead. Queue items
            # are {"data": <bytes>, "mime_type": <str>} from _listen_audio and
            # the phone relay.
            await self.session.send_realtime_input(
                audio=types.Blob(
                    data=msg["data"],
                    mime_type=(f"audio/pcm;rate={SEND_SAMPLE_RATE}"
                               if msg.get("mime_type", "audio/pcm") == "audio/pcm"
                               else msg["mime_type"]),
                )
            )

    async def _listen_audio(self):
        print("[JARVIS] 🎤 Mic started")
        loop = asyncio.get_event_loop()
        from core.voice_idle import VoiceIdle
        idle = VoiceIdle()

        def callback(indata, frames, time_info, status):
            # ── Voice-verification gate ─────────────────────────────────────
            # When the voice gate is on and the session is locked (or
            # enrollment is collecting samples), the microphone listens ONLY
            # for the owner's voice: nothing is streamed to the model and the
            # wake detector is not fed until verification passes. The heavy
            # work (embedding + comparison) runs on a worker thread, so this
            # callback stays a cheap buffer push — the same discipline the
            # wake-word detector follows.
            if getattr(self, "_va_mode", "off") in ("gate", "enroll"):
                idle.reset()
                self._va_feed(indata, SEND_SAMPLE_RATE)
                return
            # ── Wake-word gate ───────────────────────────────────────────────
            # While asleep, the mic audio NEVER goes to Gemini (nothing is
            # streamed, so JARVIS can't respond to speech not addressed to it and
            # nothing leaves the machine). Frames are instead handed to the local
            # detector, which runs its model in ITS OWN thread — the cost here is
            # only a queue push, so the audio path is never slowed. When wake word
            # is off (default) or we're awake, this is a single boolean check.
            if self._wake_enabled and not self._awake:
                idle.reset()
                det = self._wake_detector
                if det is not None:
                    # First frame after a detection still belongs to the
                    # phrase that woke us. The detector needs it; dropping it
                    # here was harmless-looking and cost the model the start of
                    # every utterance. See _wake_ready_at.
                    det.feed(indata)
                return
            with self._speaking_lock:
                jarvis_speaking = self._is_speaking

            # ── Barge-in ─────────────────────────────────────────────────────
            # While JARVIS talks the mic is not streamed, but it is still worth
            # listening to locally: if the user starts speaking, cut the answer
            # short the way a person would stop when interrupted.
            #
            # The whole difficulty is echo — on speakers the mic hears JARVIS.
            # So the test is not "is the mic loud" but "is the mic louder than
            # the echo of what we are playing right now", sustained long enough
            # that a cough or a keystroke cannot trigger it.
            if jarvis_speaking:
                idle.reset()
                # Not streamed while talking, but still heard: talking over
                # the answer stops it. The decision is in voice_interrupt.py.
                from core.voice_interrupt import barge_in
                barge_in(self._barge_in, indata, SEND_SAMPLE_RATE,
                         _pcm_level(indata), self.interrupt)
                return

            # ── Echo tail ────────────────────────────────────────────────────
            # The speaking flag has dropped but the speakers have not finished.
            # Sending this to the model is how an assistant hears itself, decides
            # it was addressed, and answers its own last sentence. The microphone
            # stays OPEN — the guard only drops blocks that are our own voice, so
            # replying the instant it stops still works.
            if self._tail_active():
                try:
                    if not self._echo.is_user_speech(
                            indata, SEND_SAMPLE_RATE, _pcm_level(indata)):
                        return
                    self._tail_until = 0.0      # a real voice ends the tail early
                except Exception:
                    return
            elif self._echo._hist:
                self._echo.reset()

            # ── Push-to-talk ─────────────────────────────────────────────────
            # When it is on the microphone is closed by default and the chord
            # opens it, which is the whole point: nothing leaves the machine
            # unless you are holding the key.
            if self._ptt_enabled and not self._ptt_held:
                idle.reset()
                return

            if not self.ui.muted and not self._phone_active:
                level = _pcm_level(indata)
                state = getattr(self.ui, '_state', '')
                transition = idle.feed(level, state) if getattr(self.ui, '_voice_mode_active', False) else None
                if not getattr(self.ui, '_voice_mode_active', False):
                    idle.reset()
                compare_set = getattr(self.ui, 'compare_set_state', None)
                if transition and callable(compare_set):
                    compare_set(state, transition)
                data = indata.tobytes()
                loop.call_soon_threadsafe(
                    _queue_mic_frame, self.out_queue,
                    {"data": data, "mime_type": f"audio/pcm;rate={SEND_SAMPLE_RATE}"}
                )
                # Feed the live mic level to the HUD so the waveform reacts to
                # the user's actual voice while listening. Purely cosmetic — any
                # failure here must never disturb the mic.
                try:
                    self.ui.set_audio_level(level)
                except Exception:
                    pass
            else:
                idle.reset()

        def _open_mic(dev):
            return sd.InputStream(
                samplerate=SEND_SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=CHUNK_SIZE,
                device=dev,
                callback=callback,
            )

        # Kept on the instance so the recovery loop can rebuild a stream with
        # the same callback after the device comes back.
        self._mic_open = _open_mic

        # Which microphone. resolve() returns None for "system default" and for
        # a saved device that is no longer present — so a headset unplugged
        # since the last run falls back to the built-in mic.
        _mic_name = get_input_device()
        _mic_dev  = audio_devices.resolve(_mic_name, "input")
        if _mic_dev is not None:
            print(f"[JARVIS] 🎤 Input device: {_mic_name}")

        # ── No microphone must not end the session ───────────────────────────
        # This function used to be one try/except that re-raised, and it runs
        # inside the session TaskGroup: on a machine with no microphone (a
        # desktop with no mic, a disabled built-in one, a Windows profile with
        # microphone access off) that raised, the TaskGroup cancelled the
        # conversation, and the app could not be used AT ALL — even though
        # speaking, typing and every tool work without a microphone.
        #
        # So: no microphone is an outcome. Say it once, in the log, and stay
        # alive. The loop below then retries the device every few seconds, so a
        # headset plugged in later starts working without restarting the app.
        while True:
            _mic_stream, _mic_problem = audio_devices.open_input_stream(
                _open_mic, _mic_dev, say=None if self._mic_recovered else self.ui.write_log)
            if _mic_stream is None:
                # Only worth saying once: the recovery loop below repeats this
                # check every two seconds, and a log line every two seconds is
                # how a transcript becomes unreadable.
                if _mic_status.should_repeat_failure(self._deaf):
                    print(f"[JARVIS] 🎤 {_mic_problem}")
                    self.ui.set_state(_mic_status.NO_MIC)
                    from ui.mic_guidance import report_denial
                    report_denial(self.ui, _mic_problem)
                self._deaf = True
                await self._wait_for_microphone()
                continue

            try:
                with _mic_stream:
                    was_deaf = self._deaf
                    self._apply_listening_state()
                    # The sentence is decided in core/mic_status.py. It used to
                    # be gated on a flag that was set and never cleared, so the
                    # SECOND recovery resumed silently and the user was left
                    # waiting for a confirmation that never came.
                    log, line = _mic_status.messages(_mic_status.MicEvent(
                        opened=True, recovered=was_deaf,
                        recovered_first_time=self._mic_recovered_first))
                    if log:
                        self.ui.write_log(log)
                    if line:
                        print(line)
                    self._mic_recovered_first = False
                    while True:
                        await asyncio.sleep(0.1)
                        if not _mic_stream.active:
                            break
                log, _ = _mic_status.messages(_mic_status.MicEvent(stream_ended=True))
                self.ui.write_log(log)
                self._deaf = True
                self.ui.set_state(_mic_status.NO_MIC)
                await self._wait_for_microphone()
            except Exception as e:
                # The stream opened and then died — a USB microphone pulled
                # out mid-sentence, a Bluetooth headset whose battery went. The
                # old code re-raised here too, which killed the session at the
                # exact moment the user would most want it still to be there.
                print(f"[JARVIS] ❌ Mic stream ended: {e}")
                if _mic_status.should_repeat_failure(self._deaf):
                    log, _ = _mic_status.messages(_mic_status.MicEvent(
                        lost=True, problem=str(e)))
                    self.ui.write_log(log)
                self._deaf = True
                self.ui.set_state(_mic_status.NO_MIC)
                await self._wait_for_microphone()
                continue

    def _apply_listening_state(self) -> None:
        """Paint the state that "the microphone is open" means right now.

        NOT always LISTENING: with the wake word on the assistant comes up
        asleep and the mic is gated, so a recovered microphone must return it to
        SLEEPING, not claim it is listening to someone it is still ignoring.
        """
        self._deaf = False
        try:
            self.ui.set_state(_mic_status.state_for(self._awake))
        except Exception:
            pass

    async def _wait_for_microphone(self) -> None:
        """Stay alive while there is no microphone, and keep looking for one.

        WHY WAITING RATHER THAN RETURNING
            The alternative — return, and let the TaskGroup finish — tears the
            session down the moment there is no microphone, which is exactly the
            bug this was fixed for. Something has to keep the conversation open
            while the user types or plugs a device in.

        WHY IT POLLS RATHER THAN WAITING FOR A BUTTON
            A Bluetooth headset appears when it is switched on, a USB one when
            it is plugged in, and neither sends this app a message. A two-second
            poll is cheap — `input_available(refresh=True)` is one
            `query_devices()` call — and the alternative is telling the user to
            restart the assistant for something that fixed itself.

        The stream is NOT opened here: `_listen_audio` owns that loop, and
        duplicating it here is how two streams end up fighting over one device.
        """
        tries = 0
        while True:
            await asyncio.sleep(2.0)
            tries += 1
            if not audio_devices.input_available(refresh=True):
                continue
            print(f"[JARVIS] 🎤 Input device appeared after {tries * 2}s")
            self._mic_recovered = True
            return

    async def _flush_pending_vision(self) -> bool:
        """Send a captured frame immediately after its tool response.

        The frame is already in hand by the time `screen_process` returns — the
        capture happened inside the tool call. The old flow still made the model
        speak a turn first and only injected the image on that turn's
        turn_complete, which cost a whole extra round trip AND produced two
        spoken answers: one improvised without the picture, then the real one.
        Sending it here means the model has the tool result and the image before
        it generates anything, so the user gets one answer, sooner.
        """
        if not (self._pending_vision and self.session):
            return False

        import base64 as _b64
        img_b, mime_t, question, angle = self._pending_vision
        self._pending_vision = None
        b64 = _b64.b64encode(img_b).decode("ascii")
        print(f"[Vision] 📤 {len(img_b):,} bytes (angle={angle}) → main session")

        # Label the source. Without it the image arrives carrying nothing but
        # the user's own sentence, and a screenshot of this app — which has a
        # face in the middle of it — got read as a photo of the user. What the
        # label *means* is explained once, in the generated [SELF] block.
        src = ("[IMAGE SOURCE: WEBCAM]" if angle == "camera"
               else "[IMAGE SOURCE: SCREEN CAPTURE]")
        await self.session.send_client_content(
            turns={"role": "user", "parts": [
                {"inline_data": {"mime_type": mime_t, "data": b64}},
                {"text": f"{src}\n\n{question}"},
            ]},
            turn_complete=True,
        )

        if self._vision_cam_active:
            # Camera: stay busy until JARVIS has finished speaking the answer,
            # then close the preview.
            self._vision_cam_active    = False
            self._vision_close_pending = True
        else:
            self._vision_busy = False
        return True

    async def _receive_audio(self):
        print("[JARVIS] 👂 Recv started")
        out_buf, in_buf = [], []

        try:
            while True:
                async for response in self.session.receive():
                    # The local pipeline emits an ordered barrier after all
                    # pre-interrupt messages. Older barriers cannot finish a
                    # newer interrupt; ordinary turn ends cannot replace it.
                    _barrier = getattr(response, "interruption_id", None)
                    if _barrier is not None:
                        if _barrier == self._interrupt_local_token:
                            self._interrupt_local_token = None
                            self._interrupted = False
                            in_buf, out_buf = [], []
                            self._visemes.reset()
                        continue

                    # An internal barrier is not provider traffic and must not
                    # clear the deadline for a newly submitted request.
                    self._clear_stall()

                    # ── Session resumption ───────────────────────────────────
                    # The server sends this periodically. `resumable` goes false
                    # while a turn is mid-flight — replaying a handle from that
                    # moment is what the flag exists to prevent — so only
                    # resumable handles are kept. This is three lines and it is
                    # the entire fix for "every reconnect forgets everything".
                    _sru = getattr(response, "session_resumption_update", None)
                    if _sru is not None:
                        if getattr(_sru, "resumable", False) and getattr(_sru, "new_handle", None):
                            if self._resume_handle is None:
                                print("[JARVIS] 🔗 Session resumption armed")
                            self._resume_handle = _sru.new_handle

                    if response.data:
                        if self._interrupted:
                            pass  # discard: interrupted
                        else:
                            if self._turn_done_event and self._turn_done_event.is_set():
                                self._turn_done_event.clear()
                            # Backpressure keeps queued playback bounded without
                            # silently dropping or splicing a spoken response.
                            await playback_buffer.enqueue(
                                self.audio_in_queue, response.data,
                                lambda: self._interrupted,
                                caption=getattr(response, "speech_caption", None))

                    if response.server_content:
                        sc = response.server_content

                        if sc.output_transcription and sc.output_transcription.text:
                            txt = _clean_transcript(sc.output_transcription.text)
                            # A turn that involves a tool call passes through
                            # several turn_completes, and the API re-sends the
                            # tail of the transcript across them. Comparing only
                            # against the previous chunk missed that — once
                            # out_buf had been flushed and emptied, the repeat
                            # sailed straight back in, which logged the answer
                            # twice AND made the avatar mouth it twice.
                            if txt and not _is_repeat_chunk(txt, out_buf):
                                out_buf.append(txt)
                                # Hand the words to the mouth as they arrive, so
                                # the avatar can form the consonants the audio
                                # alone cannot show. Pure string work — it adds
                                # nothing measurable to the response path.
                                self._visemes.feed_text(txt)

                        if sc.input_transcription and sc.input_transcription.text:
                            # Board 14a's origin line. This event fires when the
                            # USER'S SPEECH was transcribed — i.e. a spoken
                            # command exists — rather than on every audio chunk,
                            # which would also fire from a room's background
                            # noise and would say "voice" for a request that
                            # came from a plugin.
                            from core import input_source
                            input_source.mark("voice")
                            txt = _clean_transcript(sc.input_transcription.text)
                            if txt:
                                in_buf.append(txt)
                                self._last_user_speech = time.monotonic()

                        if sc.turn_complete:
                            if self._interrupted:
                                # Gemini's turn end is its boundary. Local
                                # pipeline events may have an older turn end
                                # before the unique interruption barrier.
                                if self._interrupt_local_token is None:
                                    self._interrupted = False
                                in_buf, out_buf = [], []
                                self._visemes.reset()
                                continue
                            if self._turn_done_event:
                                self._turn_done_event.set()

                            full_in = " ".join(in_buf).strip()
                            if full_in:
                                self._last_out_logged = ""   # new exchange
                                self.ui.write_log(f"You: {full_in}")
                                from core.guest_mode import storage_guard
                                with storage_guard() as allowed:
                                    if allowed:
                                        self._session_log.append(f"User: {full_in}")
                                        keep_turn("user", full_in)
                                if self._dashboard:
                                    asyncio.create_task(self._dashboard.broadcast({
                                        "type": "log", "speaker": "user",
                                        "text": full_in,
                                        "ts": datetime.now().isoformat(),
                                    }))
                            in_buf = []

                            full_out = " ".join(out_buf).strip()
                            # Second line of defence: even if a repeat slips
                            # into a *fresh* buffer after a flush, never log the
                            # same answer (or a tail of it) twice in a row.
                            if full_out and len(full_out) >= _transcript.REPEAT_MIN and self._last_out_logged:
                                if full_out in self._last_out_logged:
                                    full_out = ""
                            if full_out:
                                self._last_out_logged = full_out
                                self.ui.write_log(f"{self._asst_name}: {full_out}")
                                from core.guest_mode import storage_guard
                                with storage_guard() as allowed:
                                    if allowed:
                                        self._session_log.append(f"{self._asst_name}: {full_out}")
                                        keep_turn("assistant", full_out)
                                if self._dashboard:
                                    asyncio.create_task(self._dashboard.broadcast({
                                        "type": "log", "speaker": "jarvis",
                                        "text": full_out,
                                        "ts": datetime.now().isoformat(),
                                    }))
                            out_buf = []

                            if self._vision_close_pending:
                                # This turn_complete IS the vision answer — close camera + release busy flag
                                self._vision_close_pending = False
                                self._vision_busy = False
                                async def _cam_close():
                                    await asyncio.sleep(2.0)
                                    self.ui.stop_camera_stream()
                                asyncio.create_task(_cam_close())

                    if response.tool_call:
                        fn_responses = []
                        for fc in response.tool_call.function_calls:
                            print(f"[JARVIS] 📞 {fc.name}")
                            fr = await self._execute_tool(fc)
                            fn_responses.append(fr)
                        await self.session.send_tool_response(
                            function_responses=fn_responses
                        )
                        await self._flush_pending_vision()
        except Exception as e:
            print(f"[JARVIS] ❌ Recv: {e}")
            traceback.print_exc()
            raise

    async def _play_audio(self):
        print("[JARVIS] 🔊 Play started")

        _spk_name = get_output_device()
        _spk_dev  = audio_devices.resolve(_spk_name, "output")
        if _spk_dev is not None:
            print(f"[JARVIS] 🔊 Output device: {_spk_name}")

        def _open_spk(dev):
            st = sd.RawOutputStream(
                samplerate=RECEIVE_SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=CHUNK_SIZE,
                device=dev,
            )
            try:
                st.start()
            except Exception:
                st.close()
                raise
            return st

        stream = None
        try:
            stream = _open_spk(_spk_dev)
        except Exception as first_error:
            if _spk_dev is not None:
                print(f"[JARVIS] ⚠️  Output device '{_spk_name}' failed: {first_error} — using default")
                self.ui.write_log(f"SYS: Speaker '{_spk_name}' unavailable — using system default.")
                try:
                    stream = _open_spk(None)
                except Exception as default_error:
                    first_error = default_error
            if stream is None:
                # A phone can play the answer even on a headless computer. Keep
                # consuming at audio rate so remote listeners are not flooded.
                print(f"[JARVIS] ⚠️  Local speaker unavailable: {first_error}")
                self.ui.write_log("SYS: Computer speaker unavailable — remote audio can still play.")

        # Ask the device how far behind the speakers actually are, rather than
        # assuming. This is what the echo tail is sized from, so a machine with a
        # large audio buffer gets a correspondingly longer guard — and one with a
        # tiny buffer is not penalised with a delay it does not need.
        try:
            lat = float(getattr(stream, "latency", 0.0) or 0.0)
            if 0.0 < lat < 1.0:
                self._out_latency = lat
            print(f"[JARVIS] 🔊 Output latency {self._out_latency*1000:.0f} ms "
                  f"→ echo tail {(self._out_latency + _TAIL_MARGIN)*1000:.0f} ms")
        except Exception:
            pass

        from core import playback_buffer as _playback, speech_sync as _speech_sync
        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(
                        self.audio_in_queue.get(),
                        timeout=0.1
                    )
                except asyncio.TimeoutError:
                    if (
                        self._turn_done_event
                        and self._turn_done_event.is_set()
                        and self.audio_in_queue.empty()
                    ):
                        self.set_speaking(False)
                        self._turn_done_event.clear()
                        if getattr(self, "_engine", None) is not None:
                            _speech_sync.schedule(self, "", max(time.time(), self._play_cursor))
                    continue

                caption = chunk.caption if isinstance(chunk, _playback.CaptionedChunk) else None
                if caption is not None:
                    chunk = chunk.data
                self.set_speaking(True)

                # Batch all immediately-available chunks into one write to reduce
                # thread-pool round-trips (was one asyncio.to_thread per 50ms slice).
                # Cap at ~200 ms so interrupt() still stops audio within ~200 ms.
                batch = bytearray(chunk)
                # A pipeline sentence boundary must not be batched into the
                # previous sentence. Live has no such PCM-aligned metadata.
                while len(batch) < 9600 and getattr(self, "_engine", None) is None:
                    try:
                        batch.extend(self.audio_in_queue.get_nowait())
                    except asyncio.QueueEmpty:
                        break

                # Playback subscribers explicitly opt in; publish at the same
                # pace as the desktop output, never await a slow phone here.
                if self._dashboard:
                    self._dashboard.publish_audio(bytes(batch))

                # Drive the HUD waveform and the avatar's mouth from JARVIS's
                # own voice. The batch is up to 200 ms long, so we hand over a
                # *schedule* of 20 ms viseme frames instead of a single averaged
                # level and let the HUD play it out in step with the audio.
                try:
                    pcm = np.frombuffer(bytes(batch), dtype=np.int16)
                    hop = _VIS_HOP / RECEIVE_SAMPLE_RATE
                    frames = _pcm_visemes(pcm, sr=RECEIVE_SAMPLE_RATE)
                    # When does this batch become audible, and where does the
                    # next one land? The rule — and the reason it does NOT use
                    # `stream.latency` — lives in core/playback_timing.py, where
                    # it has tests and the measurement is recorded.
                    at, self._play_cursor = _timing.schedule(
                        now=time.time(),
                        cursor=self._play_cursor,
                        out_latency=self._out_latency,
                        block_frames=CHUNK_SIZE,
                        n_samples=pcm.size,
                        rate=RECEIVE_SAMPLE_RATE,
                    )
                    if caption:
                        _speech_sync.schedule(self, caption, at)
                    if frames:
                        frames = self._visemes.frames(frames, hop)
                        self.ui.push_visemes(frames, hop, at)
                        # Barge-in needs to know what we are playing, not just
                        # how loud: the guard subtracts this from the microphone.
                        self._out_level = max(f[0] for f in frames)
                        self._echo.note_output(pcm, RECEIVE_SAMPLE_RATE,
                                               self._out_level)
                    else:
                        lvl = _pcm_level(pcm)
                        self.ui.set_audio_level(lvl)
                        self._out_level = lvl
                        self._echo.note_output(pcm, RECEIVE_SAMPLE_RATE, lvl)
                except Exception:
                    pass

                if stream is not None:
                    try:
                        await asyncio.to_thread(stream.write, bytes(batch))
                    except (RuntimeError, OSError) as error:
                        print(f"[JARVIS] ⚠️ Local speaker stopped: {error}")
                        self.ui.write_log("SYS: Computer speaker stopped — remote audio can still play.")
                        try:
                            stream.stop()
                            stream.close()
                        except Exception:
                            pass
                        stream = None
                if stream is None:
                    await asyncio.sleep(len(batch) / (RECEIVE_SAMPLE_RATE * 2 * CHANNELS))
        except Exception as e:
            print(f"[JARVIS] ❌ Play: {e}")
            raise
        finally:
            self.set_speaking(False)
            if stream is not None:
                stream.stop()
                stream.close()

    # ── Morning briefing ────────────────────────────────────────────────────────

    async def _send_startup_briefing(self) -> None:
        """
        Two-phase briefing optimized for speed:
          Phase 1 — instant greeting (no tools) → speech starts in <1s
          Phase 2 — news pre-fetched in a background thread while Phase 1 plays,
                    delivered as ready text (no Gemini tool-call round-trip) and
                    shown on the UI content panel. Waits for turn_complete event
                    instead of a fixed sleep so there is no unnecessary gap.
        """
        memory   = load_memory()
        identity = memory.get("identity", {})

        def _val(k: str) -> str:
            e = identity.get(k, {})
            return (e.get("value", "") if isinstance(e, dict) else str(e)).strip()

        lang = _val("language")
        name = _val("name")
        time_str = datetime.now().strftime("%H:%M")

        # Start fetching news immediately — runs in parallel while phase 1 plays
        loop = asyncio.get_event_loop()
        news_future = loop.run_in_executor(None, _fetch_news_sync, "top world news today")
        extra_future = None
        try:
            enabled = {row["name"] for row in self._plugin_registry.list_for_ui()
                       if row.get("valid") and row.get("enabled")}
            if "morning_brief" in enabled:
                from memory.config_manager import get_plugin_config
                from plugins import _morning_brief
                extra_future = loop.run_in_executor(
                    None, _morning_brief.collect, get_plugin_config("morning_brief"), enabled)
        except Exception as exc:
            self.ui.write_log(f"SYS: Morning Brief sources unavailable ({type(exc).__name__}).")

        await asyncio.sleep(0.3)
        if not self.session:
            return

        # ── Phase 1: instant greeting ─────────────────────────────────────────
        # The briefing fires before the user has said anything, so the
        # remembered language is the only signal there is. It is a starting
        # point, not a setting: the moment they reply, their language wins.
        # Inject last session context if available — pop removes it so it's never
        # repeated. The wording, including what to say about a summary dated in
        # the future, lives in core/briefing.py.
        last = await asyncio.to_thread(pop_last_session)
        p1 = _briefing.greeting_prompt(
            time_str, lang=lang, name=name,
            session_clause=_briefing.last_session_phrase(last, datetime.now()))

        # Clear the turn-done event so we can wait for Phase 1 to finish
        if self._turn_done_event:
            self._turn_done_event.clear()

        await self.session.send_client_content(
            turns={"role": "user", "parts": [{"text": p1}]},
            turn_complete=True,
        )
        print("[JARVIS] Briefing phase 1 (greeting) sent.")

        # ── Phase 2: fire as soon as Phase 1 audio is done ───────────────────
        async def _deliver_news():
            try:

                # Wait for news fetch (already running) and Phase 1 turn-complete
                # in parallel — whichever takes longer determines the wait time
                news_done   = asyncio.wrap_future(news_future)
                turn_waited = False
                if self._turn_done_event:
                    try:
                        await asyncio.wait_for(self._turn_done_event.wait(), timeout=6.0)
                        turn_waited = True
                    except asyncio.TimeoutError:
                        pass

                # Extra buffer: turn_complete fires when Gemini finishes *generating*
                # Phase 1, but audio may still be playing.  Waiting a beat here
                # prevents Phase 2 audio from arriving while Phase 1 is mid-sentence
                # (which sounds like a "repeated first response" to the user).
                if turn_waited:
                    await asyncio.sleep(0.8)
                else:
                    await asyncio.sleep(1.0)

                try:
                    news_text = await asyncio.wait_for(news_done, timeout=8.0)
                except Exception as e:
                    self.ui.write_log(f"SYS: News fetch timed out/failed: {e!r}")
                    news_text = ""

                if not self.session:
                    return

                failed = _briefing.news_failed(news_text)
                if not failed:
                    # Show on UI content panel immediately
                    self.ui.show_content("NEWS — top world news today", news_text)

                    p2 = _briefing.news_prompt(news_text, lang=lang)
                else:
                    self.ui.write_log(
                        f"SYS: News unavailable — backend returned: {news_text[:120]!r}"
                    )
                    p2 = _briefing.no_news_prompt(lang=lang)

                if extra_future is not None:
                    try:
                        extra = await asyncio.wait_for(asyncio.shield(extra_future), timeout=8.5)
                    except Exception:
                        extra = {"Additional sources": "Unavailable or timed out."}
                    if extra:
                        clean = outcome.unwrap(news_text) if not failed else news_text
                        content = _briefing.extra_sections(clean, extra, failed)
                        self.ui.show_content("MORNING BRIEF", content)
                        p2 = _briefing.briefing_prompt(
                            outcome.untrusted("morning_brief", content), lang=lang)

                await self.session.send_client_content(
                    turns={"role": "user", "parts": [{"text": p2}]},
                    turn_complete=True,
                )
                print("[JARVIS] Briefing phase 2 (news) sent.")
            except Exception as e:
                print(f"[Briefing] Phase 2 error: {e}")
                print(f"[JARVIS] Briefing phase 2 failed: {e}")
                self.ui.write_log("SYS: Could not fetch the news for the briefing.")

        asyncio.create_task(_deliver_news())

    # ── Session memory ──────────────────────────────────────────────────────────

    async def _save_session_summary(self) -> None:
        """Summarise the current session in 1-2 sentences and save to long_term.json."""
        from core import guest_mode
        if guest_mode.active():
            self._session_log = []
            return
        log = self._session_log
        if len(log) < 3:          # need at least one exchange to be worth saving
            return
        self._session_log = []    # reset immediately so the next session starts clean

        memory = load_memory()
        lang_entry = memory.get("identity", {}).get("language", {})
        lang = (lang_entry.get("value", "") if isinstance(lang_entry, dict) else str(lang_entry)).strip()
        lang = lang or "English"

        convo = "\n".join(log[-40:])   # cap at last 40 turns to stay within token budget
        prompt = (
            f"Summarize this conversation in 1-2 sentences in {lang}. "
            "Focus on what the user accomplished or discussed. "
            "Output ONLY the summary text, nothing else:\n\n" + convo
        )
        try:
            from core import gemini
            summary = await asyncio.to_thread(
                gemini.text, prompt, gemini.SMART, None, 30_000,
            )
            if summary:
                save_session_summary(summary, lang)
        except Exception as e:
            print(f"[Memory] ⚠️ Session summary failed: {e}")

    # ── System monitor ──────────────────────────────────────────────────────────

    async def _run_system_monitor(self) -> None:
        """Background task: voice alerts when metrics exceed thresholds."""
        while True:
            await asyncio.sleep(10)
            alert = await asyncio.to_thread(self._sys_monitor.check)
            if not alert or not self.session or not self._awake:
                continue
            # Don't interrupt an active conversation
            with self._speaking_lock:
                speaking = self._is_speaking
            if speaking or (time.monotonic() - self._last_user_speech) < 10:
                continue
            try:
                await self.session.send_client_content(
                    turns={"role": "user", "parts": [{"text": alert}]},
                    turn_complete=True,
                )
            except Exception as e:
                print(f"[Monitor] ⚠️ Could not send alert: {e}")

    # ── Background monitor ──────────────────────────────────────────────────────

    async def _run_background_monitor(self) -> None:
        """Check user-configured topics once per day; speak alerts when new headlines appear."""
        await asyncio.sleep(300)          # wait 5 min after startup before first check
        while True:
            if self.session and self._awake:
                # Don't interrupt if user spoke recently or JARVIS is mid-sentence
                with self._speaking_lock:
                    speaking = self._is_speaking
                recent_speech = (time.monotonic() - self._last_user_speech) < 30
                if not speaking and not recent_speech:
                    try:
                        alerts = await asyncio.to_thread(monitor_check_all)
                        memory = load_memory()
                        lang_e = memory.get("identity", {}).get("language", {})
                        lang   = (lang_e.get("value", "") if isinstance(lang_e, dict) else str(lang_e)).strip() or "English"
                        for alert in alerts:
                            msg = (
                                f"{alert}\n\n"
                                f"Inform the user about this development naturally in {lang}. "
                                "One brief sentence only."
                            )
                            await self.session.send_client_content(
                                turns={"role": "user", "parts": [{"text": msg}]},
                                turn_complete=True,
                            )
                            print("[JARVIS] Monitor alert sent.")
                            await asyncio.sleep(6)   # gap between consecutive alerts
                    except Exception as e:
                        print(f"[Monitor] ⚠️ Background check error: {e}")
            await asyncio.sleep(1800)     # check every 30 minutes

    # ── Proactive mode ──────────────────────────────────────────────────────────

    async def _run_proactive_mode(self) -> None:
        """
        Background task: periodically checks if the user has been silent long enough,
        then hands time + memory context to Gemini so it can decide what (if anything)
        to say proactively. No hardcoded rules — Gemini makes the call.
        """
        while True:
            await asyncio.sleep(60)   # evaluate once per minute

            if not self.session or not self._awake:
                continue

            with self._speaking_lock:
                speaking = self._is_speaking
            if speaking:
                continue

            if not self._proactive.should_trigger(self._last_user_speech):
                continue

            self._proactive.mark_triggered()

            try:
                memory       = await asyncio.to_thread(load_memory)
                monitors     = await asyncio.to_thread(list_monitors)
                recent_turns = self._session_log[-8:] if self._session_log else []
                prompt = self._proactive.build_prompt(
                    memory       = memory,
                    monitors     = monitors or None,
                    recent_turns = recent_turns or None,
                )
                await self.session.send_client_content(
                    turns={"role": "user", "parts": [{"text": prompt}]},
                    turn_complete=True,
                )
                print("[JARVIS] Proactive check-in.")
            except Exception as e:
                print(f"[Proactive] ⚠️ {e}")

    # ── Phone audio relay ────────────────────────────────────────────────────────

    async def _relay_phone_audio(self) -> None:
        """Forward phone mic PCM chunks from dashboard queue into the Gemini Live session."""
        q = self._dashboard._phone_audio_queue
        self._dashboard._phone_relay_ready = True
        forwarded = False
        muted_notified = False
        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(q.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    # A stalled/disconnected phone must return the PC microphone.
                    if forwarded:
                        _queue_audio_end(self.out_queue)
                        forwarded = False
                    self._phone_active = False
                    muted_notified = False
                    continue
                if chunk.get("phone_audio_end"):
                    if forwarded:
                        _queue_audio_end(self.out_queue)
                        forwarded = False
                    self._phone_active = False
                    muted_notified = False
                    continue
                # Do not replay stale speech from a previous session or backlog.
                if time.monotonic() - chunk.get("received_at", time.monotonic()) > 2:
                    continue
                self._phone_active = True
                with self._speaking_lock:
                    speaking = self._is_speaking
                if self.ui.muted:
                    if not muted_notified:
                        await self._dashboard.broadcast({"type": "sys", "text":
                            "Desktop microphone is muted; unmute JARVIS before using remote voice."})
                        muted_notified = True
                    continue
                if not speaking:
                    # Tapping the authenticated phone mic is deliberate, like a
                    # remote text command; it wakes even when local wake-word is on.
                    if self._wake_enabled and not self._awake:
                        self.wake(reason="remote microphone")
                    _queue_mic_frame(self.out_queue, {
                        "data": chunk["data"], "mime_type": chunk["mime_type"]})
                    forwarded = True
        finally:
            self._phone_active = False
            self._dashboard._phone_relay_ready = False

    def _on_phone_connected(self) -> None:
        self.ui.write_log("SYS: Phone connected via Remote Dashboard.")
        self.ui.notify_phone_connected()

    # ── dashboard command relay ─────────────────────────────────────────────

    async def _process_dashboard_commands(self) -> None:
        while True:
            try:
                text = await asyncio.wait_for(
                    self._dashboard._command_queue.get(), timeout=0.5
                )
                if not text:
                    continue
                # Wait up to 8s for session to become ready after a wake
                for _ in range(80):
                    if self.session:
                        break
                    await asyncio.sleep(0.1)
                if self.session:
                    # A remote command is deliberate control and the phone user
                    # has no desktop WAKE button — so it wakes JARVIS if asleep.
                    if self._wake_enabled and not self._awake:
                        self.wake(reason="remote command")
                    await self.session.send_client_content(
                        turns={"role": "user", "parts": [{"text": text}]},
                        turn_complete=True,
                    )
                    self.ui.write_log(f"[Web]: {text}")
                else:
                    print(f"[Dashboard] Dropped command (no session): {text}")
            except asyncio.TimeoutError:
                pass
            except Exception as e:
                print(f"[Dashboard] Command error: {e}")
                await asyncio.sleep(0.5)

    # ── main loop ───────────────────────────────────────────────────────────

    # ── Which engine holds the conversation ──────────────────────────────────
    # Everything in this section is inert on a default install: `_engine_mode()`
    # reads one key out of the config that is already loaded, gets "gemini", and
    # returns before the providers package is imported. Delete the folder and
    # the import below raises ImportError, which is caught and reported as
    # "providers are not installed" — the assistant then runs exactly as it did
    # before any of this existed.
    def _engine_mode(self) -> str:
        try:
            from memory.config_manager import get_provider_mode
            return get_provider_mode()
        except Exception:
            return "gemini"

    def _resolve_engine_caps(self):
        """What the chosen engine can do — or None for Gemini Live.

        Called BEFORE `_build_config()`, because the tool declarations depend on
        the answer. Building the providers here rather than later is deliberate:
        the registry caches them by configuration, so the objects made now are
        the same ones the engine gets a moment later, and a misconfiguration is
        reported while there is still a Gemini session to fall back to.
        """
        if self._engine_mode() != "pipeline":
            return None
        try:
            from memory.config_manager import get_pipeline, get_provider_config
            from providers import registry

            pipe = get_pipeline()
            llm_id = str(pipe.get("llm") or "").strip()
            if not llm_id:
                raise RuntimeError("no language model is chosen")
            missing = registry.missing_fields(llm_id, get_provider_config(llm_id))
            if missing:
                raise RuntimeError(f"{llm_id} needs: {', '.join(missing)}")
            llm = registry.build(llm_id, get_provider_config(llm_id))

            # Ask the model whether it can see, once, and remember the answer.
            #
            # This decides whether `screen_process` is declared at all, so it
            # has to be settled BEFORE the config is built. Leaving it to the
            # panel's TEST button meant that anybody who never pressed it ran a
            # vision model with its eyes switched off — silently, and for every
            # session. Measured once per model, in about a second, then read
            # from the settings for ever after.
            from memory.config_manager import save_provider_config
            ensure = getattr(llm, "ensure_vision_known", None)
            if ensure is not None:
                try:
                    seen = ensure(lambda v, _id=llm_id: save_provider_config(_id, v))
                    self.ui.write_log(
                        f"SYS: {llm_id} "
                        + ("can see images." if seen else "is text only."))
                except Exception as e:
                    print(f"[JARVIS] vision check skipped: {e}")

            caps = dict(getattr(llm, "caps", {}) or {})
            caps["audio_out"] = bool(str(pipe.get("tts") or "").strip())
            return caps
        except Exception as e:
            # A local engine that will not start must never mean no assistant.
            # Falling back to Live is the whole reason the ladder exists, and
            # the reason is said out loud rather than left in a console.
            self.ui.write_log(f"SYS: local engine unavailable ({e}) — "
                              f"using Gemini Live.")
            print(f"[JARVIS] Pipeline engine unavailable: {e}")
            return None

    @asynccontextmanager
    async def _open_session(self, live_model: str, config):
        """The conversation, from whichever engine is configured.

        Both branches yield an object with the same four methods and the same
        event shapes, which is the entire contract — see providers/base.py. The
        Live branch is unchanged from what it has always been, down to the
        client being rebuilt on every reconnect.
        """
        if self._engine_caps is None:
            client = genai.Client(
                api_key=_get_api_key(),
                http_options={"api_version":
                              "v1alpha" if self._enhanced_live else "v1beta"},
            )
            async with client.aio.live.connect(model=live_model,
                                               config=config) as session:
                yield session
            return

        from memory.config_manager import get_pipeline, get_provider_config
        from providers import registry
        from providers.engine_pipeline import PipelineEngine

        pipe = get_pipeline()

        def part(slot):
            pid = str(pipe.get(slot) or "").strip()
            if not pid:
                return None
            # `log` so a provider can say what it is doing — downloading a
            # voice, loading a model — in the activity log rather than only on a
            # console the user may not be watching.
            cfg = dict(get_provider_config(pid))
            cfg["log"] = self.ui.write_log
            return registry.build(pid, cfg)

        engine = PipelineEngine(part("llm"), part("stt"), part("tts"),
                                config=config, log=self.ui.write_log)
        # Without push-to-talk nothing else knows when a sentence ended, so the
        # engine finds it in the audio. With push-to-talk the key release is the
        # signal and the detector stays out of the way.
        engine.auto_turn = not self._ptt_enabled
        self._engine = engine
        try:
            yield engine
        finally:
            self._engine = None
            await engine.close()

    async def run(self):
        self._loop = asyncio.get_event_loop()
        self._reconnect_event = asyncio.Event()

        # ── Wire the shared core services to the interface ───────────────────
        # The confirmation gate is useless without a way to ask, and a memory
        # trim is invisible without a way to say so. Both are bound once here
        # rather than passed down through every action signature.
        confirm_gate.bind(
            show = self.ui.show_confirm,
            hide = self.ui.hide_confirm,
            log  = self.ui.write_log,
        )
        set_trim_notifier(self.ui.write_log)

        # ── The presence mode, read from the file ────────────────────────────
        # `core.presence_mode` holds Aktif / Fokus / Senyap for the scheduler
        # thread, which has no widget to ask. Without this bind it answers
        # "active" forever: the tray wrote the setting, the orb dimmed, and a
        # restart silently forgot both. Bound here, next to the confirm gate and
        # for the same reason — one wiring point, not one per caller.
        _presence_bound()
        self.ui.apply_presence(_presence_bound())

        # Tell the device picker the exact rates the streams open at, from the
        # constants that actually open them — so it can never list a device that
        # cannot be opened at them.
        audio_devices.configure(SEND_SAMPLE_RATE, RECEIVE_SAMPLE_RATE)

        # Enumerate audio devices off-thread. The settings drawer must never pay
        # for host-API enumeration on the Qt thread.
        audio_devices.prefetch()

        # Start dashboard (optional — needs: pip install fastapi "uvicorn[standard]" cryptography)
        try:
            from dashboard.server import DashboardServer
            self._dashboard = DashboardServer()
            self._dashboard.set_connect_callback(self._on_phone_connected)
            asyncio.create_task(self._dashboard.serve())
            # Runs for the whole lifetime, not just inside an active session
            asyncio.create_task(self._process_dashboard_commands())
        except Exception as e:
            print(f"[Dashboard] Disabled: {e}")
            self._dashboard = None

        while True:
            network_error = False
            try:
                self._ensure_executor()
                print("[JARVIS] Connecting...")
                self.ui.set_state("THINKING")
                # Pick the rung to open the conversation on. A model resting
                # off a quota limit is skipped; the name is published back to
                # LIVE_MODEL so plugins follow whatever is actually in use.
                global LIVE_MODEL
                LIVE_MODEL = _gemini.live_model()
                live_model = LIVE_MODEL
                print(f"[JARVIS] Live model: {live_model}")

                _resumed_with = self._resume_handle is not None

                # Decided BEFORE the config is built, because the tool
                # declarations depend on what the engine can serve. On a default
                # install this returns None in a few microseconds and nothing
                # below behaves any differently.
                self._engine_caps = self._resolve_engine_caps()
                config = self._build_config()

                # The conversation itself. `_open_session` gives back a Gemini
                # Live session or a local pipeline wearing the same interface —
                # the Live branch still builds a fresh client on every reconnect
                # to avoid stale HTTP state, and still asks for v1alpha when
                # proactive audio is on.
                async with (
                    self._open_session(live_model, config) as session,
                    asyncio.TaskGroup() as tg,
                ):
                    # Every user turn arms the stall watchdog. Wrapping the
                    # session once covers all eleven send sites — and every one
                    # added later — where instrumenting them by hand would work
                    # until somebody adds the twelfth and it silently is not
                    # covered. The wrapper is per-session, so it goes away with
                    # the session it belongs to.
                    _orig_send = session.send_client_content

                    async def _send_and_arm(*a, **kw):
                        result = await _orig_send(*a, **kw)
                        self._arm_stall()
                        return result

                    session.send_client_content = _send_and_arm

                    self.session          = session
                    self._conn_backoff    = 0
                    self.audio_in_queue   = asyncio.Queue(maxsize=playback_buffer.MAX_SLICES)
                    self.out_queue        = asyncio.Queue(maxsize=200)
                    self._turn_done_event = asyncio.Event()
                    self._rx_deadline     = None

                    # Reset transient state that must not carry over from a previous session
                    self._pending_vision       = None
                    self._vision_cam_active    = False
                    self._vision_close_pending = False
                    self._vision_busy          = False
                    self._vision_last_time     = 0.0
                    self._interrupted          = False
                    self._interrupt_local_token = None
                    speech_sync.reset(self)

                    print("[JARVIS] Connected.")
                    if _resumed_with:
                        # Say it plainly: the difference between "it reconnected"
                        # and "it reconnected and still knows what we were doing"
                        # is the whole point, and it is invisible otherwise.
                        self.ui.write_log("SYS: Reconnected — conversation restored.")

                    # Wake word: if enabled, come up ASLEEP (mic gated, silent)
                    # until the user says "Hey Jarvis" or taps wake in the UI.
                    if self._wake_enabled:
                        wake_ready = self._ensure_wake_detector()
                        self._awake = False
                        self.ui.set_state("SLEEPING")
                        if wake_ready:
                            self.ui.write_log("SYS: JARVIS online — sleeping. Say 'Hey Jarvis' to wake me.")
                        else:
                            self.ui.write_log("ERR: Wake word unavailable. Use WAKE NOW or disable wake word in settings.")
                    else:
                        self._awake = True
                        self.ui.set_state("LISTENING")
                        self.ui.write_log("SYS: JARVIS online.")

                    # What this machine will not permit, said once, on screen.
                    #
                    # A Wayland session or a macOS without Accessibility cannot
                    # be typed into, clicked or captured — and the APIs report
                    # success regardless. Telling the user at startup turns
                    # "the assistant is broken" into one sentence they can act
                    # on, and it is said once per session rather than on every
                    # attempt.
                    if not self._platform_notes_shown:
                        self._platform_notes_shown = True
                        try:
                            from core import platform_support
                            for _line in platform_support.describe_for_user(
                                    platform_support.detect()):
                                self.ui.write_log(_line)
                        except Exception as _e:
                            print(f"[Platform] capability notes unavailable: {_e}")

                    if self._dashboard:
                        await self._dashboard.broadcast({"type": "status", "state": "active"})

                    self._reconnect_event.clear()  # ignore requests from before this session
                    tg.create_task(self._watch_reconnect())
                    tg.create_task(self._watch_stall())
                    tg.create_task(self._send_realtime())
                    tg.create_task(self._listen_audio())
                    tg.create_task(self._receive_audio())
                    tg.create_task(self._play_audio())
                    tg.create_task(self._run_system_monitor())
                    tg.create_task(self._run_background_monitor())
                    tg.create_task(_security_camera.watch(self.ui))
                    tg.create_task(self._run_proactive_mode())
                    tg.create_task(self._run_routine_scheduler())
                    tg.create_task(self._run_sleep_watch())
                    if self._dashboard:
                        tg.create_task(self._relay_phone_audio())

                    # Bring a local engine's speech model up before anybody
                    # speaks. Measured: without it the FIRST sentence waits 8.9
                    # seconds and every one after it 1.2 — and eight seconds of
                    # nothing is how a working assistant gets reported broken.
                    if self._engine is not None:
                        tg.create_task(self._engine.warmup())

                    # Morning briefing — fires once per process launch (if enabled).
                    # Skipped in wake-word mode: it comes up asleep, and a briefing
                    # would mean talking while "asleep".
                    if not self._briefing_sent and get_brief_enabled() and self._awake:
                        self._briefing_sent = True
                        tg.create_task(self._send_startup_briefing())

            except KeyboardInterrupt:
                raise
            except SystemExit:
                raise
            except BaseException as e:
                # Catches both Exception and BaseExceptionGroup (Python 3.11+
                # TaskGroup raises BaseExceptionGroup when tasks are cancelled
                # externally, which `except Exception` would miss, letting the
                # exception escape the while-loop and causing asyncio.run() to
                # start shutdown — resulting in "executor after shutdown" errors).
                # Voluntary reconnect (voice change) — not an error. Rebuild the
                # session immediately with no backoff and no scary logs.
                if _is_reconnect_signal(e):
                    print("[JARVIS] Voluntary reconnect requested.")
                    if not _keep_context_of(e):
                        # A deliberate clean slate (voice change) — drop the
                        # handle so the next connect really does start empty.
                        self._resume_handle = None
                    self._conn_backoff = 0
                    continue

                # A resumption handle the server will not accept — expired, or
                # belonging to a session it has since dropped. Without this, the
                # same dead handle would be replayed on every retry and the
                # assistant would never come back at all: the feature meant to
                # survive a reconnect would be the thing preventing one. Drop it
                # once and let the next attempt start clean.
                if _resumed_with and (
                    "resum" in str(e).lower()
                    or "handle" in str(e).lower()
                    or "INVALID_ARGUMENT" in str(e)
                    or "NOT_FOUND" in str(e)
                ):
                    print("[JARVIS] 🔗 Resumption handle rejected — starting a fresh session")
                    self.ui.write_log("SYS: Could not restore the conversation — starting fresh.")
                    self._resume_handle = None
                    self._conn_backoff = 0
                    continue

                err_str = _exception_details(e)
                print(f"[JARVIS] Error ({type(e).__name__}): {e}")
                traceback.print_exc()

                # ── what to do about it ───────────────────────────────────
                # ONE decision, taken in `core/session_policy.py` and tested
                # there without a session, a network or a model. This block used
                # to be five stacked `if`s whose ORDER was load-bearing and
                # invisible: quota before network meant a transient timeout
                # could be read as an exhausted quota, step the model ladder
                # down, and leave the user on the last rung all day.
                quota_next = (
                    _gemini.live_model()
                    if _gemini.note_live_failure(live_model, err_str) else "")
                verdict = _session_policy.decide(_session_policy.Failure(
                    message=err_str,
                    tuned=self._tuned_live,
                    proactive=self._enhanced_live,
                    live_model=live_model,
                    previous_backoff=self._conn_backoff,
                    quota_laddered_by=("" if quota_next in ("", live_model)
                                       else quota_next),
                ))
                if verdict.note:
                    self.ui.write_log(verdict.note)

                if verdict.kind == _session_policy.LADDER_STEP:
                    self._conn_backoff = verdict.delay
                    if verdict.must_sleep:
                        await asyncio.sleep(verdict.delay)
                    continue

                if verdict.kind == _session_policy.DROP_TUNING:
                    self._tuned_live = False
                    print("[JARVIS] Live tuning rejected — reconnecting without it.")
                    continue

                if verdict.kind == _session_policy.DROP_PROACTIVE:
                    self._enhanced_live = False
                    continue

                if verdict.kind == _session_policy.NEEDS_KEY:
                    self.ui.set_state("SLEEPING")
                    self.ui.prompt_reconfig()
                    while not self.ui._ready:
                        await asyncio.sleep(1)
                    print("[JARVIS] New API key saved — reconnecting...")
                    self._conn_backoff = verdict.delay
                    continue

                # BACKOFF: transient, or an error nobody recognises. Never a
                # ladder step — one unknown error must not cost the user their
                # model for the day.
                self._conn_backoff = verdict.delay
                network_error = _session_policy.looks_like_network(err_str)
                if network_error:
                    from core import i18n
                    self.ui.write_log("NET: " + i18n.label(
                        "ui.main.network_retry", seconds=verdict.delay))
            finally:
                self.session = None
                # Only save if there was a real conversation (≥3 turns)
                if len(self._session_log) >= 3:
                    asyncio.create_task(self._save_session_summary())

            self.set_speaking(False)
            self.ui.set_state("SLEEPING")

            if self._dashboard:
                await self._dashboard.broadcast({"type": "status", "state": "sleeping"})

            delay = getattr(self, "_conn_backoff", 3)
            print(f"[JARVIS] Reconnecting in {delay}s...")
            await self._retry_control.wait(delay, allow_manual=network_error)

@dataclass
class LaunchOptions:
    """What the command line asked for, and what it deliberately cannot ask for.

    WHY THIS EXISTS AT ALL
        Everything in this release is something that starts the app: the tray's
        "Show JARVIS", a desktop shortcut, auto-start at login, a second
        double-click. Until now each of those produced the same launch, so a
        login entry that also opened a full-screen window (the default `hud`
        mode) covering the desktop was correct only because nobody had thought
        about the alternative.

        So: a launch can say `--hidden` — start in the tray, whatever `ui_mode`
        says — and `--show` — come to the front, for a shortcut that means "come
        and talk to me".

    WHAT IT CANNOT DO
        Nothing here can choose a mode the user has not got a surface for. A
        `--hidden` on a first run, with no API key, still gets the window: the
        setup screen is inside it, and a login entry that hides the only way to
        enter a key is an install that can never finish. `ui/lifecycle.py`
        already refuses that, and `start_hidden` is passed down to it rather
        than overriding it.
    """

    hidden: bool = False
    show: bool = False
    # A `jarvis://` link the operating system handed us, already parsed and
    # validated by `core/deeplink.py`, or "" for an ordinary launch. Kept as the
    # parsed object rather than the string so nothing downstream re-parses
    # untrusted text, and so an invalid link has already been refused before a
    # window exists.
    link: object = None
    link_error: str = ""

    @property
    def force_window(self) -> bool:
        """Whether the window must be on screen from the first frame."""
        return (self.show or self.link is not None) and not self.hidden


def _parse_args(argv: list[str] | None = None) -> tuple[LaunchOptions, list[str]]:
    """Split `argv` into this app's flags and what Qt should see.

    Returns `(options, qt_argv)`. Qt is given `argv` with our flags REMOVED,
    because `QApplication` documents that it may consume or refuse arguments it
    does not recognise, and an unrecognised flag in `sys.argv` is how a packaged
    build ends up not starting at all with no message.

    Unknown flags are not this function's business: they stay in `qt_argv` and
    Qt decides. Silently swallowing an argument the user typed is worse than
    passing it on to the component that owns it.
    """
    raw = list(sys.argv[1:] if argv is None else argv)
    options = LaunchOptions()
    keep: list[str] = []
    for arg in raw:
        # Both spellings, because Windows users type /hidden about as often as
        # --hidden and argparse-style tools accept both.
        flag = arg.replace("/", "--", 1) if arg[:1] == "/" and len(arg) > 1 else arg
        if flag in ("--hidden", "-H"):
            options.hidden = True
        elif flag in ("--show", "-S"):
            options.show = True
        elif arg.lower().startswith(("jarvis://", "jarvis:")):
            # The URL the OS appended. NOT passed to Qt: it is ours, and Qt has
            # no business seeing — or consuming — an address it cannot mean.
            try:
                options.link = _deeplink.parse(arg)
            except _deeplink.Rejected as e:
                # Recorded, not raised. A malformed link must not stop the app
                # from starting: the user may be clicking a bad shortcut while
                # the assistant is not running, and refusing to start would be
                # a worse outcome than saying "that link was wrong".
                options.link_error = str(e)
        else:
            keep.append(arg)
    if options.link is not None:
        # A link means "do this now"; a login-style hidden start would swallow
        # it into the tray. So a link implies the window, and `force_window`
        # below carries that decision rather than a second special case.
        options.hidden = False
    if options.hidden and options.show:
        # Contradiction. `--hidden` is the safer reading: ending up in the tray
        # is recoverable in one click, while a window that covers the screen at
        # login is not something the user asked to have to dismiss.
        options.show = False
    return options, keep


def _face_path() -> str:
    """Where the floating face image lives, or "" when this install has none.

    `ui.shell.default_face_path` answers the same question; this wraps it so
    `main()` reads as a list of the things it needs rather than of the modules
    it reaches into.
    """
    from ui.shell import default_face_path
    return default_face_path() or "face.png"


def _make_application(argv=None):
    """Build the one QApplication, after telling the OS who this program is.

    THE ORDER IS NOT COSMETIC ON WINDOWS. The taskbar group is decided when the
    window is created, and the AppUserModelID has to be set before the first
    window exists — set it afterwards and the button stays in `python.exe`'s
    group with Python's icon. `AA_ShareOpenGLContexts` has the same property:
    it must be set on the attribute BEFORE the application is constructed or
    Qt ignores it with a warning nobody reads.
    """
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication

    if QApplication.instance() is None:
        from core import app_identity
        app_identity.apply_os()
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication(list(sys.argv if argv is None else argv))
        app.setStyle("Fusion")
        app_identity.apply_qt(app)
        return app
    return QApplication.instance()


def _is_stall(quiet: float, silence: float, reported: bool) -> bool:
    """Whether a silence this long deserves a stack dump.

    A pure function rather than an `if` in the loop, for the reason
    `ui/face_canvas.should_repaint` is one: a decision buried in a background
    thread can only be tested by racing that thread, and the first version of
    this file lost that race on one CI runner. Two numbers and a flag can be
    tested exhaustively in microseconds, and a mutation that removes either
    half of the condition fails immediately.

    `reported` is what keeps a hang from writing a dump every fifteen seconds
    for as long as it lasts.
    """
    return quiet >= silence and not reported


def _install_hang_watchdog(silence: float = 15.0) -> None:
    """Arm the watchdog, and never let arming it be the reason a launch dies.

    THIS WRAPPER EXISTS BECAUSE OF A TEST. `test_startup_board7` runs the real
    `_run_event_loop` against a stub application and no PyQt6 installed, and
    the first version of this function took the whole launch down with
    `ModuleNotFoundError`. A diagnostic that can prevent the program from
    starting has the failure mode backwards.

    So the startup path can only ever lose the report, never the app: the
    arms, the imports and the file all live in `_arm_hang_watchdog`, and this
    call says so in the log when they do not work.
    """
    try:
        _arm_hang_watchdog(silence)
    except Exception as e:                          # noqa: BLE001
        print(f"[JARVIS] Hang watchdog unavailable — {type(e).__name__}: {e}",
              flush=True)


def _arm_hang_watchdog(silence: float = 15.0) -> None:
    """Log the whole stack if the Qt thread stops servicing events.

    WHY IN THE APPLICATION AND NOT IN A DIAGNOSTIC SCRIPT
        "It hangs" has been reported twice and fixed once, and the second report
        arrived with nothing attached to it. From inside a hung process there is
        exactly one useful artefact: the stack of every thread at the moment it
        stopped. A separate script can produce that only if the user knows to
        run it, remembers the flag, and captures the output — three chances to
        lose the evidence.

        So the app carries it. `faulthandler` writes the traceback of every
        thread to a file with no Qt cooperation at all, which is the one thing
        that still works when the event loop is blocked. The log then answers
        the question the last two reports could not.

    HOW IT IS DRIVEN
        A `QTimer` on the Qt thread stamps the time; a plain thread watches the
        stamp. A timer that stops firing IS the hang, so the watcher needs no
        theory about the cause — it reports the stacks and keeps the process
        running so the user can still quit it from the tray's existing handles.

    ONCE PER STALL, NOT ONCE PER INTERVAL
        The first version re-armed itself after every report, so one stall
        produced a dump of every thread every fifteen seconds for as long as
        the hang lasted — an unbounded file, written from a thread that cannot
        make progress, which is a hang making itself worse. `reported` is
        cleared only by a fresh pulse, so a stall is written once and a
        recovered application is watched again.
    """
    import faulthandler

    path = (_LOG_PATH.parent if _LOG_PATH else Path.cwd()) / "hang.txt"
    try:
        handle = open(path, "a", encoding="utf-8", buffering=1)
        handle.write(f"\n=== hang watchdog armed {time.strftime('%Y-%m-%d %H:%M:%S')} "
                     f"=== thread={threading.get_ident()}\n")
    except OSError:
        return                       # a read-only directory costs the report, not the app
    beat = {"at": time.monotonic(), "reported": False}

    def _pulse() -> None:
        beat["at"] = time.monotonic()
        beat["reported"] = False      # the Qt thread is alive again: watch on

    from PyQt6.QtCore import QTimer

    timer = QTimer()
    timer.setInterval(1000)
    timer.timeout.connect(_pulse)
    timer.start()
    # A reference: a QTimer with no live reference is collected and stops.
    globals()["_hang_pulse_timer"] = timer

    def _watch() -> None:
        while True:
            time.sleep(1.0)
            quiet = time.monotonic() - beat["at"]
            if not _is_stall(quiet, silence, beat["reported"]):
                continue
            handle.write(f"\n!!! the Qt thread has not run a timer for {quiet:.0f}s "
                         f"at {time.strftime('%Y-%m-%d %H:%M:%S')} "
                         f"— dumping every thread\n")
            try:
                faulthandler.dump_traceback(file=handle, all_threads=True)
            except Exception:                       # noqa: BLE001
                pass
            handle.write("!!! end of stacks\n")
            beat["reported"] = True
            print(f"[JARVIS] HANG: the Qt thread stopped for {quiet:.0f}s — "
                  f"stacks written to {path}", flush=True)

    threading.Thread(target=_watch, name="hang-watchdog", daemon=True).start()
    print(f"[JARVIS] Hang watchdog armed — stacks go to {path}", flush=True)


def _run_event_loop(app) -> None:
    """Hand the main thread to Qt until the user quits.

    `exec()` and not `exec_()`: PyQt6 renamed it, and the old spelling is what
    a port from PyQt5 gets wrong in a way that only fails at runtime.
    """
    _install_hang_watchdog()
    app.exec()


def _claim_single_instance(link=None):
    """One JARVIS per user, and a second launch means "come to the front".

    WHY THIS IS THE FIRST THING `main()` DOES
        Every surface this app now has is a way to start it twice: the tray's
        "Show JARVIS", the desktop shortcut, auto-start at login, and a user
        who does not see a window because the mode is ambient. Two copies is
        two Live sessions and two microphones answering the same question,
        twice, in two voices — and two tray icons, neither of which summons
        the other.

    WHAT A SECOND LAUNCH DOES INSTEAD
        Writes a request file and exits 0. The running copy polls for it
        (`ui/lifecycle.watch_for_another_launch`) and summons itself. Nothing
        here constructs a window: the cost of a duplicate start should not
        include paying for a QApplication before finding out you are not
        wanted.

    Returns the claim on success, or exits the process. Never returns None in
    the "somebody else is running" case, because continuing would be the bug.

    `link` is the parsed `jarvis://` request when this launch came from one.
    Its `ask` text travels WITH the request: a link opened while JARVIS is
    already running would otherwise be reduced to "bring the window forward"
    and the sentence would be lost.
    """
    from core import single_instance

    text = getattr(link, "text", "") if getattr(link, "verb", "") == "ask" else ""
    try:
        return single_instance.acquire(program=str(Path(__file__).resolve()))
    except single_instance.AlreadyRunning as e:
        holder = e.holder or {}
        if single_instance.request_foreground(text=text):
            print(f"[JARVIS] Already running (pid {holder.get('pid', '?')}) — "
                  "bringing it to the front.")
        else:
            # The running copy could not be told. Not a reason to start a
            # second one, and the user needs to know the two facts that let
            # them fix it: there is one already, and where its lock is.
            print(f"[JARVIS] Already running (pid {holder.get('pid', '?')}). "
                  f"If it is not visible, quit it from the tray icon, or "
                  f"delete {single_instance.lock_path()}")
        raise SystemExit(0)


def main():
    if _LOG_PATH:
        print(f"[JARVIS] Log: {_LOG_PATH}")
    # Before anything is built: the taskbar group on Windows is decided when
    # the process starts, and a process that never says who it is appears as
    # `python.exe` — same icon, same group as every other Python script. No-op
    # on Linux and macOS, where the launcher entry carries the identity.
    from core import app_identity
    app_identity.apply_os()
    options, qt_argv = _parse_args()
    # Before anything is built: a second copy must not open a microphone, a
    # window, or a Gemini session on its way to finding out it is redundant.
    _instance = _claim_single_instance(options.link)   # noqa: F841 — held for the process
    shell = _make_application(qt_argv)
    from memory.config_manager import get_assistant_name
    ui = AmbientShell(face_path=_face_path(), assistant_name=get_assistant_name(), app=shell)
    ui._launch = options
    # The file to launch at login, recorded here because this is the only place
    # that knows it. `ui/window.py` used to derive it from `__file__` and got
    # `ui/main.py` — a path that has never existed, registered silently by the
    # auto-start toggle on every platform and failing at the next login.
    ui._program_path = str(Path(__file__).resolve())

    # BUILD EVERY SURFACE, AND DO IT FROM THE QT THREAD, BEFORE `exec()`.
    #
    # THIS LINE WAS MISSING, and nothing noticed for the life of the ambient
    # shell: `ui/lifecycle.py` has held `start_interface` the whole time — the
    # tray icon, the face bubble, the orb, the command bar, the voice overlay
    # and the summon hotkey — and every path that reached it started at a test.
    # A launch ran `app.exec()` over an empty application: no tray, no orb, no
    # window, and no way to quit except the task manager.
    #
    # It has to be HERE and not inside the runner thread: QWidgets are created
    # on the thread that runs the event loop, and a tray icon built on the
    # Gemini thread is a crash waiting for the first paint. It is also after
    # `_launch` is attached, because `--hidden` and `jarvis://` links are read
    # by the surfaces this call builds.
    from ui import lifecycle as _lifecycle
    _lifecycle.start_interface(ui)

    def runner():
        ui.wait_for_api_key()
        jarvis = JarvisLive(ui)
        try:
            asyncio.run(jarvis.run())
        except KeyboardInterrupt:
            print("\n🔴 Shutting down...")

    threading.Thread(target=runner, daemon=True).start()
    _run_event_loop(shell)

if __name__ == "__main__":
    main()