"""The R16 Voice Verification card: a real enrollment surface.

Records N samples through the microphone with a live level meter, plays
each sample back so the owner hears what was captured, then enrols them
through the engine. The voiceprint is stored locally
(`memory/voiceprint_store.py`); nothing leaves the machine. The status
chip states the engine's own state — never a fabricated one.

Split from `desktop_security.py` at the 600-line ceiling (R16).
"""
import threading

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QProgressBar,
                             QPushButton, QVBoxLayout)

from ui.hud_pages import heading, tr
from ui.qt_thread import run_on_qt_thread


class VoiceVerifyCard(QFrame):
    def __init__(self, shell, dialog_parent, owner, on_changed=None):
        super().__init__()
        self.setObjectName('securityInfo')
        self.shell, self.dialog_parent, self.owner = shell, dialog_parent, owner
        self.on_changed = on_changed
        from core.voice_auth import SAMPLES_TO_ENROLL
        self._samples_needed = SAMPLES_TO_ENROLL
        self._busy = False
        self._peak = [0]
        self._recording = 0
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)
        box.addWidget(heading(tr('Verifikasi suara', 'Voice verification'), 'desktopCardTitle'))
        note = heading(tr('Sampel disimpan di perangkat ini, tidak dikirim. Verifikasi membandingkan suara dengan voiceprint terekam lokal.',
                          'Samples are stored on this device and are not sent anywhere. Verification compares your voice against a locally recorded voiceprint.'), 'desktopMuted')
        note.setWordWrap(True)
        box.addWidget(note)
        self.status = heading('', 'workspaceStatus')
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        self.chip = heading('', 'securityCount')
        box.addWidget(self.chip)
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setValue(0)
        box.addWidget(self.meter)
        row = QHBoxLayout()
        self.toggle = QCheckBox(tr('Pintu verifikasi suara', 'Voice verification gate'))
        self.toggle.toggled.connect(self._on_toggle)
        row.addWidget(self.toggle, 1)
        box.addLayout(row)
        self.enroll = QPushButton(tr('Daftarkan suara', 'Register voice'))
        self.enroll.setObjectName('workspaceButton')
        self.enroll.clicked.connect(self._on_enroll)
        box.addWidget(self.enroll)
        self.delete = QPushButton(tr('Hapus voiceprint', 'Delete voiceprint'))
        self.delete.setObjectName('danger')
        self.delete.clicked.connect(self._on_delete)
        box.addWidget(self.delete)
        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(100)
        self._meter_timer.timeout.connect(self._poll_meter)
        self.refresh()

    def refresh(self):
        from core.voice_auth import status as va_status
        state = str(va_status() or 'off')
        labels = {
            'off': tr('Verifikasi suara nonaktif.', 'Voice verification is off.'),
            'unenrolled': tr('Verifikasi suara aktif, tetapi belum ada voiceprint. Daftarkan suara Anda untuk menggunakannya.',
                            'Voice verification is on, but no voiceprint is enrolled. Register your voice to use it.'),
            'enrolling': tr('Mendaftarkan suara Anda — bicaralah secara alami.',
                            'Registering your voice — speak naturally.'),
            'verifying': tr('Mendengarkan suara Anda…', 'Listening for your voice…'),
            'verified': tr('Suara terverifikasi. Anda dapat berbicara.', 'Voice verified. You may speak.'),
            'locked': tr('Verifikasi suara aktif dan terkunci — bicaralah untuk memverifikasi suara Anda.',
                        'Voice verification is on and locked — speak to verify your voice.'),
        }
        self.status.setText(labels.get(state, state))
        verified = state == 'verified'
        self.chip.setText(tr('Terverifikasi', 'Verified') if verified
                          else tr('Belum terverifikasi', 'Not verified'))
        self.chip.setStyleSheet('color:#64d59d;' if verified else 'color:#efb75d;')
        self.toggle.setEnabled(not self._busy)
        self.enroll.setEnabled(not self._busy and state != 'enrolling')
        self.delete.setEnabled(not self._busy and state not in ('off', 'unenrolled'))

    def _on_toggle(self, checked):
        callback = getattr(self.shell, 'on_voice_auth_toggle', None)
        if callback is not None:
            callback(bool(checked))
        self.refresh()
        if self.on_changed:
            self.on_changed()

    def _on_delete(self):
        if self._busy:
            return
        from ui.desktop_confirm import confirm_twice
        if not confirm_twice(
                self.dialog_parent, tr('Hapus voiceprint?', 'Delete voiceprint?'),
                tr('Hapus voiceprint lokal ini? Tindakan ini tidak dapat diurungkan.\n',
                   'Delete this local voiceprint? This cannot be undone.\n'),
                tr('Konfirmasi terakhir', 'Final confirmation'),
                tr('Hapus voiceprint sekarang?\n',
                   'Delete the voiceprint now?\n'),
                tr('Hapus', 'Delete'), tr('Batal', 'Cancel')):
            return
        callback = getattr(self.shell, 'on_voice_auth_delete', None)
        if callback is not None:
            callback()
        self.refresh()
        if self.on_changed:
            self.on_changed()

    def _on_enroll(self):
        callback = getattr(self.shell, 'on_voice_auth_enroll_samples', None)
        if callback is None:
            callback = getattr(self.shell, 'on_voice_auth_enroll', None)
        if callback is None:
            return
        from core.voice_auth import MIN_SPEECH_SECONDS
        self._busy = True
        self._recording = 0
        self._peak = [0]
        self.meter.setValue(0)
        self.refresh()
        self._meter_timer.start()

        def work():
            samples = []
            try:
                import time
                import numpy as np
                import sounddevice as sd
                from core.audio_devices import resolve
                device = resolve("", "input")
                rate = 16000
                for index in range(self._samples_needed):
                    chunk = bytearray()
                    peak = [0]

                    def _cb(indata, *_a):
                        block = int(np.abs(np.frombuffer(indata, dtype="int16")).max()) if len(indata) else 0
                        if block > peak[0]:
                            peak[0] = block
                        chunk.extend(indata.tobytes())

                    stream = sd.RawInputStream(samplerate=rate, channels=1,
                                               dtype="int16", blocksize=rate // 20,
                                               device=device, callback=_cb)
                    with stream:
                        time.sleep(max(0.5, float(MIN_SPEECH_SECONDS)))
                    if peak[0] < 300:
                        run_on_qt_thread(self.owner, lambda p=peak[0], i=index: self._capture_failed(p, i))
                        return
                    sample = bytes(chunk)
                    samples.append(sample)
                    run_on_qt_thread(self.owner, lambda s=sample: self._playback(s))
                    run_on_qt_thread(self.owner, lambda i=index: self._sample_done(i))
                message = callback(samples)
                run_on_qt_thread(self.owner, lambda m=message: self._enroll_done(m))
            except Exception as exc:  # noqa: BLE001
                run_on_qt_thread(self.owner, lambda e=exc: self._enroll_failed(e))

        try:
            threading.Thread(target=work, name='desktop-voice-enroll', daemon=True).start()
        except RuntimeError as exc:
            self._enroll_failed(exc)

    def _poll_meter(self):
        self.meter.setValue(int(min(100.0, self._peak[0] / 120.0)))

    def _playback(self, sample: bytes):
        """Play one recorded sample back so the owner hears what was captured."""
        try:
            import sounddevice as sd
            stream = sd.RawOutputStream(samplerate=16000, channels=1, dtype="int16")
            with stream:
                stream.write(sample)
                stream.stop()
        except Exception as exc:  # noqa: BLE001
            print(f'[JARVIS] Voice sample playback failed: {exc}')

    def _sample_done(self, index: int):
        self._recording = index + 1
        self.status.setText(tr('Sampel {n} dari {total} terekam — memutar ulang.',
                               'Sample {n} of {total} recorded — playing it back.').format(
            n=self._recording, total=self._samples_needed))

    def _capture_failed(self, peak: int, index: int):
        self._meter_timer.stop()
        self._busy = False
        self.status.setText(tr('Sampel {n} terlalu senyap (peak {p}); microfon tidak menangkap suara. Coba lagi.',
                               'Sample {n} was too quiet (peak {p}); the microphone did not hear speech. Try again.').format(
            n=index + 1, p=peak))
        self.refresh()

    def _enroll_done(self, message: str):
        self._meter_timer.stop()
        self._busy = False
        self.status.setText(message)
        self.refresh()

    def _enroll_failed(self, error):
        self._meter_timer.stop()
        self._busy = False
        self.status.setText(tr('Pendaftaran gagal: {e}', 'Enrollment failed: {e}').format(e=error))
        print(f'[JARVIS] Voice enrollment failed: {error}')
        self.refresh()
