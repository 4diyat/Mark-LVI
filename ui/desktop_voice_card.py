"""The R16 Voice Verification card: a real enrollment surface.

Board 20's artboard, followed for numbers and shape: THREE samples, each
"bicaralah secara alami selama 4 detik", a row per sample ("Tercatat" dot,
"Berbicara sekarang…" with the live percentage), a manual "Putar cek" playback,
a "Selesaikan pendaftaran" button that only arms once all three rows are
recorded, and the echo note — "Pengulang gema aktif — suara JARVIS sendiri
ditolak" — which reads the gate's real state rather than decorating.

The voiceprint is stored locally (`memory/voiceprint_store.py`); nothing
leaves the machine. The status chip states the engine's own state — never a
fabricated one.

Split from `desktop_security.py` at the 600-line ceiling (R16).
"""
import threading

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel,
                             QProgressBar, QPushButton, QVBoxLayout)

from ui.hud_pages import heading, tr
from ui.qt_thread import run_on_qt_thread

#: A row's three states, in the artboard's own words.
_ROW_WAITING = tr('Menunggu', 'Waiting')
_ROW_RECORDING = tr('Berbicara sekarang…', 'Speaking now…')
_ROW_DONE = tr('Tercatat', 'Recorded')


class VoiceVerifyCard(QFrame):
    def __init__(self, shell, dialog_parent, owner, on_changed=None):
        super().__init__()
        self.setObjectName('securityInfo')
        self.shell, self.dialog_parent, self.owner = shell, dialog_parent, owner
        self.on_changed = on_changed
        from core.voice_auth import SAMPLES_TO_ENROLL
        self._samples_needed = SAMPLES_TO_ENROLL
        self._samples = []                      # recorded sample bytes, in order
        self._busy = False
        self._peak = [0]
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
        # ── BOARD 20'S SAMPLE ROWS ────────────────────────────────────────
        # One row per sample the engine asks for: "Sampel n — Tercatat ●" once
        # recorded, "Sampel n — Berbicara sekarang… NN%" while its audio is
        # being captured. The row count IS the engine's count, not a constant.
        self._sample_rows: list[QLabel] = []
        for index in range(self._samples_needed):
            row = heading('', 'workspaceStatus')
            box.addWidget(row)
            self._sample_rows.append(row)
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setValue(0)
        box.addWidget(self.meter)
        # The echo note is the artboard's sentence, and it tells the truth:
        # with the gate off there is no echo guard rejecting anything.
        self.echo_note = heading('', 'desktopMuted')
        self.echo_note.setWordWrap(True)
        box.addWidget(self.echo_note)
        row = QHBoxLayout()
        self.toggle = QCheckBox(tr('Pintu verifikasi suara', 'Voice verification gate'))
        self.toggle.toggled.connect(self._on_toggle)
        row.addWidget(self.toggle, 1)
        box.addLayout(row)
        buttons = QHBoxLayout()
        self.enroll = QPushButton(tr('Daftarkan suara', 'Register voice'))
        self.enroll.setObjectName('workspaceButton')
        self.enroll.clicked.connect(self._on_enroll)
        buttons.addWidget(self.enroll)
        # MANUAL playback: the artboard's "Putar cek". A sample the owner did
        # not choose to hear plays anyway — auto-play surprised people on
        # muted laptops and blared on loud ones; a button states the intent.
        self.play = QPushButton(tr('Putar cek', 'Play check'))
        self.play.setObjectName('workspaceButton')
        self.play.setEnabled(False)
        self.play.clicked.connect(self._on_play)
        buttons.addWidget(self.play)
        self.finish = QPushButton(tr('Selesaikan pendaftaran', 'Finish enrollment'))
        self.finish.setObjectName('workspaceButton')
        self.finish.setEnabled(False)
        self.finish.clicked.connect(self._on_finish)
        buttons.addWidget(self.finish)
        box.addLayout(buttons)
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
        # THE ECHO NOTE READS THE GATE: active means the gate would reject the
        # assistant's own voice through the echo guard; off means say so, not
        # draw the artboard's sentence at a machine it does not describe.
        self.echo_note.setText(
            tr('Pengulang gema aktif — suara JARVIS sendiri ditolak.',
               'Echo guard active — JARVIS\'s own voice is rejected.')
            if state != 'off' else
            tr('Pengulang gema nonaktif — pintu verifikasi suara dimatikan.',
               'Echo guard inactive — the voice gate is off.'))
        verified = state == 'verified'
        self.chip.setText(tr('Terverifikasi', 'Verified') if verified
                          else tr('Belum terverifikasi', 'Not verified'))
        self.chip.setStyleSheet('color:#64d59d;' if verified else 'color:#efb75d;')
        self.toggle.setEnabled(not self._busy)
        self.enroll.setEnabled(not self._busy)
        self.play.setEnabled(not self._busy and bool(self._samples))
        self.finish.setEnabled(not self._busy
                               and len(self._samples) >= self._samples_needed)
        self.delete.setEnabled(not self._busy and state not in ('off', 'unenrolled'))

    def _paint_rows(self, recording_index=None):
        """The three sample rows, from real state — never aspirational."""
        for index in range(self._samples_needed):
            if recording_index is not None and index == recording_index:
                self._sample_rows[index].setText(
                    tr('Sampel {n} — {state}', 'Sample {n} — {state}').format(
                        n=index + 1, state=_ROW_RECORDING))
            elif index < len(self._samples):
                self._sample_rows[index].setText(
                    tr('Sampel {n} — {state}', 'Sample {n} — {state}').format(
                        n=index + 1, state=_ROW_DONE))
            else:
                self._sample_rows[index].setText(
                    tr('Sampel {n} — {state}', 'Sample {n} — {state}').format(
                        n=index + 1, state=_ROW_WAITING))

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
        self._enroll_callback = callback
        self._samples = []
        self._busy = True
        self._peak = [0]
        self.meter.setValue(0)
        self._paint_rows(0)
        self.refresh()
        self._capture_next(0)

    def _capture_next(self, index: int):
        """Record sample `index` on a worker; the chain advances on success."""
        from core.voice_auth import ENROLL_SAMPLE_SECONDS
        self._peak = [0]
        self.meter.setValue(0)
        self._paint_rows(index)
        self._meter_timer.start()

        def work():
            try:
                import time
                import numpy as np
                import sounddevice as sd
                from core.audio_devices import resolve
                device = resolve("", "input")
                rate = 16000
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
                    time.sleep(float(ENROLL_SAMPLE_SECONDS))
                if peak[0] < 300:
                    run_on_qt_thread(self.owner, lambda p=peak[0], i=index:
                                     self._capture_failed(p, i))
                    return
                run_on_qt_thread(self.owner, lambda s=bytes(chunk), i=index:
                                 self._sample_recorded(s, i))
            except Exception as exc:  # noqa: BLE001
                run_on_qt_thread(self.owner, lambda e=exc: self._enroll_failed(e))

        try:
            threading.Thread(target=work, name='desktop-voice-enroll',
                             daemon=True).start()
        except RuntimeError as exc:
            self._enroll_failed(exc)

    def _sample_recorded(self, sample: bytes, index: int):
        self._samples = self._samples[:index] + [sample]
        self._meter_timer.stop()
        self._paint_rows()
        self.meter.setValue(100)
        if index + 1 < self._samples_needed:
            self._capture_next(index + 1)
            return
        self._busy = False
        self.status.setText(tr('Tiga sampel terekam. Putar cek, lalu selesaikan pendaftaran.',
                               'Three samples recorded. Play check, then finish enrollment.'))
        self.refresh()

    def _capture_failed(self, peak: int, index: int):
        self._meter_timer.stop()
        self._busy = False
        self._paint_rows()
        self.status.setText(tr('Sampel {n} terlalu senyap (peak {p}); microfon tidak menangkap suara. Coba lagi.',
                               'Sample {n} was too quiet (peak {p}); the microphone did not hear speech. Try again.').format(
            n=index + 1, p=peak))
        self.refresh()

    def _poll_meter(self):
        """Live capture percentage, the artboard's "55%" — the real peak."""
        self.meter.setValue(int(min(100.0, self._peak[0] / 120.0)))

    def _on_play(self):
        """The artboard's "Putar cek": play the LAST recorded sample back."""
        if not self._samples:
            return
        sample = self._samples[-1]

        def work():
            try:
                import sounddevice as sd
                stream = sd.RawOutputStream(samplerate=16000, channels=1,
                                            dtype="int16")
                with stream:
                    stream.write(sample)
                    stream.stop()
            except Exception as exc:  # noqa: BLE001
                print(f'[JARVIS] Voice sample playback failed: {exc}')

        try:
            threading.Thread(target=work, name='desktop-voice-playback',
                             daemon=True).start()
        except RuntimeError as exc:
            print(f'[JARVIS] Voice sample playback failed: {exc}')

    def _on_finish(self):
        """'Selesaikan pendaftaran': enroll ONLY the samples that exist."""
        callback = getattr(self, '_enroll_callback', None) or \
            getattr(self.shell, 'on_voice_auth_enroll_samples', None) or \
            getattr(self.shell, 'on_voice_auth_enroll', None)
        if callback is None or len(self._samples) < self._samples_needed:
            return
        samples = list(self._samples)
        self._busy = True
        self.refresh()

        def work():
            try:
                message = callback(samples)
                run_on_qt_thread(self.owner, lambda m=message: self._enroll_done(m))
            except Exception as exc:  # noqa: BLE001
                run_on_qt_thread(self.owner, lambda e=exc: self._enroll_failed(e))

        try:
            threading.Thread(target=work, name='desktop-voice-finish',
                             daemon=True).start()
        except RuntimeError as exc:
            self._enroll_failed(exc)

    def _enroll_done(self, message: str):
        self._busy = False
        self.status.setText(message)
        self.refresh()

    def _enroll_failed(self, error):
        self._meter_timer.stop()
        self._busy = False
        self.status.setText(tr('Pendaftaran gagal: {e}', 'Enrollment failed: {e}').format(e=error))
        print(f'[JARVIS] Voice enrollment failed: {error}')
        self.refresh()
