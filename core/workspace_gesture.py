"""Local camera tracking for the JARVIS workspace; never generates OS input.

WHERE THE HAND IS ALLOWED TO ACT — THE ONE RULE THAT IS ABOUT MODE
    OS control (`core/gesture_os.py`) and the workspace gestures both run from
    the SAME tracked samples, in the same frame. Before `os_owns_the_hand()` the
    workspace ran unconditionally, so a hand driving the desktop pointer was
    also dragging cards in the workspace underneath it — the user moved the
    cursor across the screen and their Documents window came with it.

    The rule this module holds: the workspace acts only when the desktop is not
    being driven. It is a function here rather than a condition in
    `ui/hand_gesture.py` because it is the kind of decision that gets lost in a
    refresh loop, and because it has to be testable without a camera, a display
    or a window.
"""
import itertools
import math
import platform
import threading
import time

from core import camera_lease

# The pinch threshold, as a ratio of palm size. The generation-2 settings page
# ("Status Tangan + Pengaturan") cycles it; the SAVED MODE is the store, this
# module's cache is what the per-frame measurement reads — a camera loop must
# not open a config file every frame. `reload_sensitivity()` invalidates the
# cache after a save.
_PINCH_RATIO = None
_DEFAULT_PINCH_RATIO = .38


def pinch_ratio() -> float:
    global _PINCH_RATIO
    if _PINCH_RATIO is None:
        try:
            from memory.config_manager import get_hand_pinch_ratio
            _PINCH_RATIO = float(get_hand_pinch_ratio())
        except Exception as exc:  # noqa: BLE001 — a config failure is the default
            print(f'[JARVIS] pinch sensitivity not read — {type(exc).__name__}: {exc}')
            _PINCH_RATIO = _DEFAULT_PINCH_RATIO
    return _PINCH_RATIO


def reload_sensitivity() -> None:
    """Drop the cached ratio so the next sample reads the saved one."""
    global _PINCH_RATIO
    _PINCH_RATIO = None


def _hand_measurement(points):
    """Convert landmarks to pointer, pose and pinch distance relative to the palm."""
    if len(points) != 21:
        return None
    palm = math.hypot(points[5].x - points[17].x, points[5].y - points[17].y)
    x, y = points[8].x, points[8].y
    distance = math.hypot(points[4].x - x, points[4].y - y)
    if not all(math.isfinite(v) for v in (palm, x, y, distance)) or palm < .025:
        return None
    pinch = distance < palm * pinch_ratio()
    scroll = (not pinch and points[8].y < points[6].y and points[12].y < points[10].y
              and points[16].y > points[14].y and points[20].y > points[18].y)
    # A bent-finger pose, deliberately distinct from pinch and two-finger scroll.
    # Compare each fingertip's distance to the wrist against its middle joint;
    # require three curled fingers and finite landmarks before recognising it.
    wrist = points[0]
    fingers = ((8, 6), (12, 10), (16, 14), (20, 18))
    coords = [(points[i].x, points[i].y) for pair in fingers for i in pair]
    valid = all(math.isfinite(v) for pt in coords + [(wrist.x, wrist.y)] for v in pt)
    curled = sum(math.hypot(points[tip].x - wrist.x, points[tip].y - wrist.y)
                 < math.hypot(points[joint].x - wrist.x, points[joint].y - wrist.y) * .92
                 for tip, joint in fingers) if valid else 0
    claw = valid and not pinch and not scroll and curled >= 3
    return (max(0., min(1., 1 - x)), max(0., min(1., y)), pinch, scroll, distance / palm, claw)


def preview_landmarks(points):
    """Return mirrored 21-point coordinates, or nothing for invalid input."""
    if len(points) != 21:
        return ()
    try:
        values = [(float(p.x), float(p.y)) for p in points]
        if not all(math.isfinite(v) for pair in values for v in pair):
            return ()
        return tuple((max(0., min(1., 1 - x)), max(0., min(1., y))) for x, y in values)
    except (TypeError, ValueError, AttributeError, OverflowError):
        return ()


def hand_sample(points):
    """Public four-field sample; the worker also uses the raw pinch ratio."""
    measured = _hand_measurement(points)
    return measured[:4] if measured is not None else None


class HandStabilizer:
    """Reduce pointer jitter and require two open frames before releasing a pinch.

    Tracks are matched only to nearby hands in the immediately previous frame.
    Missing or distant hands are discarded rather than extrapolated: this makes
    loss cancel an interaction instead of synthesizing a release/click.
    """
    def __init__(self):
        self._tracks = []

    def update(self, samples):
        samples = list(samples)
        if len(samples) > 2:
            self._tracks = []
            return ()
        previous = list(self._tracks)
        # A remaining hand must not inherit a disappeared pinching hand's
        # state. Cancel first; a fresh frame can establish new tracks.
        if len(samples) < len(previous) and any(track[2] for track in previous):
            self._tracks = []
            return ()
        # At most two hands: choose the globally closest one-to-one assignment.
        # Greedy matching can swap identities when the detector changes order.
        possibilities = []
        for assignment in itertools.product(range(-1, len(previous)), repeat=len(samples)):
            matched = [i for i in assignment if i >= 0]
            if len(set(matched)) != len(matched):
                continue
            distances = [math.hypot(sample[0] - previous[i][5], sample[1] - previous[i][6])
                         for sample, i in zip(samples, assignment) if i >= 0]
            if any(distance > .18 for distance in distances):
                continue
            possibilities.append((-len(matched), sum(distances), assignment))
        assignment = min(possibilities)[2]
        tracks = []
        for sample, index in zip(samples, assignment):
            x, y, pinch, scroll = sample[:4]
            ratio = sample[4] if len(sample) > 4 else None
            if index < 0:
                tracks.append((x, y, pinch, scroll and not pinch, 0, x, y,
                               bool(sample[5]) if len(sample) > 5 else None))
                continue
            old = previous[index]
            previous[index] = None
            # Adaptive smoothing: fine hand jitter is damped, deliberate fast
            # movement follows more closely than a fixed low-pass filter.
            delta = math.hypot(x - old[0], y - old[1])
            alpha = max(.30, min(.85, .30 + delta * 7))
            sx = old[0] + alpha * (x - old[0])
            sy = old[1] + alpha * (y - old[1])
            # A larger release threshold prevents a pinched gesture oscillating
            # at the boundary. It still needs two consecutive open frames.
            closed = ratio < .50 if old[2] and ratio is not None else pinch
            open_frames = old[4] + 1 if old[2] and not closed else 0
            held = closed or (old[2] and open_frames < 2)
            tracks.append((sx, sy, held, scroll and not held, open_frames, x, y,
                           bool(sample[5]) and not held if len(sample) > 5 else None))
        self._tracks = tracks
        # Tracking loss cancels rather than synthesizing a release/click.
        if any(track is not None and track[2] for track in previous):
            self._tracks = []
            return ()
        return tuple(track[:4] + ((track[7],) if track[7] is not None else ()) for track in tracks)


def dwell_matches(pending, count, identity, coords, radius=25):
    """Keep a dwell only while the same target and hand positions remain stable."""
    return bool(pending and pending[0] == count and pending[2] == identity
                and len(pending[3]) == len(coords)
                and all(abs(point[0] - start[0]) + abs(point[1] - start[1]) <= radius
                        for point, start in zip(coords, pending[3])))


class WorkspaceHandController:
    """Camera worker publishes only the newest hand sample for the Qt thread."""
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._sample = None
        self._landmarks = None
        self._preview = None
        self._preview_enabled = False
        self._cancel_pending = False
        self._unseen_transitions = 0
        self._await_open = False
        self.thread = None
        self.status = 'off'
        self.error = ''

    def start(self, camera_index=0, settings=None):
        del settings
        with self._lock:
            if self.thread and self.thread.is_alive():
                return False
            if platform.system() != 'Windows':
                self.status = 'windows_only'
                return False
            self._sample = None
            self._landmarks = None
            self._cancel_pending = False
            self._unseen_transitions = 0
            self._await_open = False
            self._stop.clear()
            self.status, self.error = 'starting', ''
            self.thread = threading.Thread(target=self._run, args=(camera_index,), daemon=True,
                                           name='workspace-hand-tracking')
            self.thread.start()
            return True

    def stop(self):
        self._stop.set()
        with self._lock:
            self._sample = None
            self._landmarks = None
            self._preview = None
            self._preview_enabled = False
            if self.status in ('active', 'starting'):
                self.status = 'off'

    def _publish(self, values, landmarks=None):
        """Preserve tracking interruptions even when newer frames arrive first."""
        with self._lock:
            if self._stop.is_set():
                return
            now = time.monotonic()
            if not values or (self._sample is not None and now - self._sample[0] > .35):
                self._cancel_pending = True
            if self._sample is not None:
                # Ignore detector ordering, but do not let multiple pose/count
                # changes disappear between UI reads. In particular an unseen
                # release/re-pinch/release must not act as the original release.
                signature = lambda hands: (len(hands), sum(bool(hand[2]) for hand in hands),
                                           sum(bool(hand[4]) for hand in hands if len(hand) > 4))
                if signature(values) != signature(self._sample[1]):
                    self._unseen_transitions += 1
                    if self._unseen_transitions > 1:
                        self._cancel_pending = True
            self._sample = (now, values)
            self._landmarks = (now, landmarks) if values and landmarks else None

    def set_preview_enabled(self, enabled):
        """Publish temporary camera frames only while the voice view is visible."""
        with self._lock:
            self._preview_enabled = bool(enabled)
            if not enabled:
                self._preview = None

    def preview(self):
        """Latest in-memory JPEG, or nothing if disabled, stopped or stale."""
        with self._lock:
            data = self._preview
            if not self._preview_enabled or self._stop.is_set() or not data or time.monotonic() - data[0] > .35:
                return b''
            return data[1]

    def _publish_preview(self, jpeg):
        with self._lock:
            if self._preview_enabled and not self._stop.is_set():
                self._preview = (time.monotonic(), bytes(jpeg))

    def landmarks(self):
        """Latest real landmark coordinates, never stale or retained after stop."""
        with self._lock:
            data = self._landmarks
            if self._stop.is_set() or not data or time.monotonic() - data[0] > .35:
                return ()
            return data[1]

    def sample(self):
        with self._lock:
            sample = self._sample
            self._unseen_transitions = 0
            if self._stop.is_set() or sample is None or time.monotonic() - sample[0] > .35:
                self._cancel_pending = False
                self._await_open = True
                return ()
            if self._cancel_pending:
                self._cancel_pending = False
                self._await_open = True
                return ()
            if self._await_open:
                # A re-detected closed hand must not start a new interaction
                # until all visible hands have been deliberately opened.
                if not sample[1] or any(hand[2] or (len(hand) > 4 and hand[4]) for hand in sample[1]):
                    return ()
                self._await_open = False
            return sample[1]

    def _run(self, camera_index):
        cap = hands = None
        leased = False
        try:
            import cv2
            import mediapipe as mp
            if not hasattr(mp, 'solutions'):
                raise RuntimeError('Install mediapipe==0.10.21 on Windows AMD64 / Python 3.10–3.12')
            if self._stop.is_set():
                return
            if not camera_lease.acquire():
                self.status = 'camera_busy'
                return
            leased = True
            cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                raise RuntimeError('Camera could not be opened')
            # Drivers may ignore these hints. A modest capture size and a
            # one-frame buffer reduce processing and stale frames when supported.
            for prop, value in (("CAP_PROP_FRAME_WIDTH", 640),
                                ("CAP_PROP_FRAME_HEIGHT", 480),
                                ("CAP_PROP_BUFFERSIZE", 1)):
                code = getattr(cv2, prop, None)
                if code is not None and hasattr(cap, "set"):
                    try:
                        cap.set(code, value)
                    except Exception:
                        # Some camera backends do not support property hints.
                        pass
            hands = mp.solutions.hands.Hands(max_num_hands=2, min_detection_confidence=.75,
                                            min_tracking_confidence=.75)
            if self._stop.is_set():
                return
            failures = 0
            last_preview = 0.0
            stabilizer = HandStabilizer()
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    self._publish(())
                    stabilizer.update(())
                    failures += 1
                    if failures >= 10:
                        raise RuntimeError('Camera stopped returning frames')
                    self._stop.wait(.05)
                    continue
                failures = 0
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                result = hands.process(rgb)
                # The camera image never leaves memory and is produced only for
                # a visible voice view. A failed preview must not stop tracking.
                now = time.monotonic()
                with self._lock:
                    wants_preview = self._preview_enabled
                if wants_preview and now - last_preview >= .10:
                    last_preview = now
                    try:
                        image = cv2.resize(cv2.flip(frame, 1), (224, 110))
                        ok, encoded = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 70])
                        if ok:
                            self._publish_preview(encoded.tobytes())
                    except Exception:  # noqa: BLE001, S110 — preview is optional
                        pass
                detected = result.multi_hand_landmarks or []
                values = [_hand_measurement(hand.landmark) for hand in detected]
                values = stabilizer.update(v for v in values if v is not None)
                # Show landmarks only when a single hand is unambiguous. No
                # camera frame is required for the landmark data itself.
                points = preview_landmarks(detected[0].landmark) if len(detected) == len(values) == 1 else ()
                with self._lock:
                    if self._stop.is_set():
                        break
                    self.status = 'active'
                self._publish(values, points)
        except Exception as exc:
            self.error, self.status = str(exc), 'error'
        finally:
            self.stop()
            try:
                if hands is not None:
                    hands.close()
            finally:
                try:
                    if cap is not None:
                        cap.release()
                finally:
                    if leased:
                        camera_lease.release()


class ClapTracker:
    """Recognize a deliberate two-hand approach, never a tracking disappearance.

    Both hands must be visible, open, and separated first. The index fingertips
    must approach quickly to a close but still observable distance. A loss,
    pinched hand, stale frame, or backward clock cancels the attempt.
    """
    def __init__(self):
        self.reset()

    def reset(self):
        self.start = None
        self.last_time = None
        self.fired = False

    def update(self, samples, timestamp):
        try:
            if (len(samples) != 2 or not math.isfinite(timestamp)
                    or any(len(s) < 4 or s[2] or s[3] or (len(s) > 4 and s[4]) for s in samples)):
                self.reset()
                return False
            x1, y1 = samples[0][:2]
            x2, y2 = samples[1][:2]
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in (x1, y1, x2, y2)):
                self.reset()
                return False
            if self.last_time is not None and not 0 <= timestamp - self.last_time <= .2:
                self.reset()
            self.last_time = timestamp
            distance = math.hypot(x1 - x2, y1 - y2)
            if distance >= .32:
                self.start = (timestamp, distance)
                self.fired = False
            elif (not self.fired and self.start is not None and distance <= .12
                  and .06 <= timestamp - self.start[0] <= .65
                  and self.start[1] - distance >= .20):
                self.start = None
                self.fired = True
                return True
            elif self.start and timestamp - self.start[0] > .65:
                self.start = None
            return False
        except (TypeError, ValueError, OverflowError):
            self.reset()
            return False


def os_owns_the_hand(os_mode_enabled, os_mode_actually_driving) -> bool:
    """Is the desktop, rather than this workspace, being driven right now?

    BOTH ARGUMENTS ARE NEEDED, and they are not the same question:

      * `os_mode_enabled` is the user's switch in `CONTROLS`. While it is on,
        the workspace must not act at all — moving a card and moving the
        desktop pointer from one pose is not a choice the user made.
      * `os_mode_actually_driving` is whether the pointer is FREE this frame.
        While JARVIS has focus, or a confirmation is up, `core/gesture_os.py`
        freezes the desktop pointer on purpose (rule 2), and during that freeze
        the workspace gestures are exactly what should still work — otherwise
        turning OS mode on would silently disable the workspace whenever the
        user came back to the window.

    So: enabled AND free means the workspace stands down. Enabled but frozen
    means the workspace carries on, because nothing else is happening.
    """
    return bool(os_mode_enabled) and bool(os_mode_actually_driving)
