import sys
import json
import os
import tempfile
import io
import wave
import logging
import time
import random
from array import array
import queue
from collections import deque
from pathlib import Path

from PySide6.QtCore import (
    Qt,
    QUrl,
    QByteArray,
    QEvent,
    QTimer,
    QThread,
    Signal,
)

from PySide6.QtGui import (
    QColor,
    QTextCursor,
    QTextCharFormat,
)

from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkRequest,
    QNetworkReply,
)

from PySide6.QtMultimedia import (
    QMediaPlayer,
    QAudioOutput,
)

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QTextEdit,
    QLineEdit,
)

from reactor import ReactorWidget

sys.path.append(str(Path(__file__).resolve().parent.parent))

from config import ENGLISH_ONLY, GREETING


API = "http://127.0.0.1:8000"

# pythonw heeft geen console, dus meldingen gaan naar een logbestand.
log = logging.getLogger("jarvis.desktop")

# Seconden zonder audioblok voordat de opname als mislukt geldt.
AUDIO_TIMEOUT = 3.0
# Bluetooth kan traag openen: langer wachten op het eerste blok.
OPEN_TIMEOUT = 10.0


STYLE = """
QWidget {
    background-color: #070b14;
    color: #e7f2ff;
    font-family: Segoe UI;
    font-size: 10pt;
}

QFrame#Sidebar {
    background-color: #0b1321;
    border-right: 1px solid #1b3550;
}

QFrame#Panel {
    background-color: #0d1524;
    border: 1px solid #1b3550;
    border-radius: 12px;
}

QLabel#Title {
    font-size: 23pt;
    font-weight: bold;
    color: #45e5ff;
}

QLabel#Muted {
    color: #8195ad;
}

QPushButton {
    background-color: #111e32;
    border: 1px solid #24415f;
    border-radius: 8px;
    padding: 11px;
    text-align: left;
}

QPushButton:hover {
    background-color: #18304a;
    border-color: #249cff;
}

QPushButton#Send {
    background-color: #087eae;
    border: none;
    text-align: center;
    font-weight: bold;
}

QPushButton#Language {
    min-width: 42px;
    padding: 8px;
    text-align: center;
}

QPushButton#Language:checked {
    background-color: #087eae;
    border: 1px solid #45e5ff;
    color: white;
}

QLineEdit {
    background-color: #080f1c;
    border: 1px solid #24415f;
    border-radius: 8px;
    padding: 13px;
}

QTextEdit {
    background-color: #080f1c;
    border: none;
    padding: 12px;
}
"""


# =========================================================
# MICROFOON OPNEMEN
# =========================================================

class MicrophoneRecorder(QThread):
    """Wacht op spraak en levert één zin af zodra je stil bent."""

    recording_started = Signal()
    recording_ready = Signal(bytes)
    recording_error = Signal(str)

    def __init__(self, device=None):
        super().__init__()
        # None = de Windows-standaardmicrofoon.
        self.device = device
        self.stop_requested = False

    def stop_recording(self):
        self.stop_requested = True

    def run(self):

        try:
            import numpy as np
            import sounddevice as sd

            info = sd.query_devices(self.device, "input")
            sample_rate = int(info["default_samplerate"])
            blocks = queue.Queue()

            log.info("Microfoon openen: %s (%s Hz)", info["name"], sample_rate)

            def audio_callback(indata, frames, time_info, status):
                if status:
                    log.warning("Microfoonstatus: %s", status)
                blocks.put(indata.copy())

            pre_roll = deque(maxlen=12)   # 0,6 s vóór de eerste klank
            levels = deque(maxlen=100)    # 5 s, voor het ruisniveau
            speech = []
            loud = quiet = 0
            received = False

            with sd.InputStream(
                device=self.device,
                samplerate=sample_rate,
                blocksize=sample_rate // 20,   # blokken van 50 ms
                channels=1,
                dtype="int16",
                callback=audio_callback,
            ):
                last_block = time.monotonic()

                while not self.stop_requested:

                    try:
                        block = blocks.get(timeout=0.1)
                    except queue.Empty:
                        limit = AUDIO_TIMEOUT if received else OPEN_TIMEOUT
                        if time.monotonic() - last_block > limit:
                            raise RuntimeError(
                                "De microfoon levert geen audio. Controleer "
                                "de verbinding en de Windows-standaardmicrofoon."
                            )
                        continue

                    last_block = time.monotonic()

                    if not received:
                        received = True
                        self.recording_started.emit()

                    level = float(np.sqrt(np.mean(block.astype(np.float64) ** 2)))
                    levels.append(level)
                    noise = min(sorted(levels)[len(levels) // 10], 1000)
                    is_loud = level > max(200, noise * 3)

                    if not speech:
                        pre_roll.append(block)
                        loud = loud + 1 if is_loud else 0
                        if loud >= 3:
                            speech = list(pre_roll)
                    else:
                        speech.append(block)
                        quiet = 0 if is_loud else quiet + 1
                        # Klaar na 1,2 s stilte, of uiterlijk na 30 s.
                        if quiet >= 24 or len(speech) >= 600:
                            break

            if self.stop_requested:
                return

            data = b"".join(b.tobytes() for b in speech)
            log.info("Zin opgenomen: %.1f s", len(data) / 2 / sample_rate)

            audio_buffer = io.BytesIO()

            with wave.open(audio_buffer, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(sample_rate)
                wav.writeframes(data)

            self.recording_ready.emit(audio_buffer.getvalue())

        except Exception as error:
            log.exception("Opname mislukt")
            self.recording_error.emit(str(error))


# =========================================================
# FLOATING JARVIS ORB
# =========================================================

class FloatingOrb(QWidget):

    def __init__(self, main_window):

        super().__init__()

        self.main_window = main_window
        self.drag_position = None
        self.dragged = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setFixedSize(130, 130)

        self.reactor = ReactorWidget(self)

        self.reactor.setMinimumSize(0, 0)
        self.reactor.setGeometry(0, 0, 130, 130)

        self.reactor.setCursor(
            Qt.CursorShape.OpenHandCursor
        )

        self.reactor.installEventFilter(self)

    def set_state(self, state):

        self.reactor.set_state(state)

    def open_main(self):

        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def eventFilter(self, watched, event):

        if watched == self.reactor:

            if event.type() == QEvent.Type.MouseButtonPress:

                if event.button() == Qt.MouseButton.LeftButton:

                    self.drag_position = (
                        event.globalPosition().toPoint()
                        - self.frameGeometry().topLeft()
                    )

                    self.dragged = False

                    self.reactor.setCursor(
                        Qt.CursorShape.ClosedHandCursor
                    )

                    return True

            elif event.type() == QEvent.Type.MouseMove:

                if self.drag_position is not None:

                    new_position = (
                        event.globalPosition().toPoint()
                        - self.drag_position
                    )

                    if (
                        new_position - self.pos()
                    ).manhattanLength() > 3:

                        self.dragged = True

                    self.move(new_position)

                    return True

            elif event.type() == QEvent.Type.MouseButtonRelease:

                if event.button() == Qt.MouseButton.LeftButton:

                    if not self.dragged:
                        self.open_main()

                    self.drag_position = None

                    self.reactor.setCursor(
                        Qt.CursorShape.OpenHandCursor
                    )

                    return True

        return super().eventFilter(
            watched,
            event,
        )


# =========================================================
# JARVIS HOOFDVENSTER
# =========================================================

class JarvisWindow(QMainWindow):

    def __init__(self, orb):

        super().__init__()

        self.orb = orb

        self.voice_enabled = True
        self.mic_enabled = True
        self.waiting_for_reply = False
        self.current_language = "en"

        self.status_request_active = False
        self.recorder = None
        self.stt_request_active = False
        self.speech_reply = None
        self.greeted = False
        # Microfoon pas openen na de begroeting: anders schakelt een Bluetooth-
        # hoofdtelefoon net om en valt het eerste deel van de zin weg.
        self.greeting_pending = GREETING
        self.lead_seconds = 1.2

        self.network = QNetworkAccessManager(self)

        # AUDIO-UITVOER

        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(1.0)

        self.media_player = QMediaPlayer(self)
        self.media_player.setAudioOutput(
            self.audio_output
        )

        self.audio_file = None

        self.media_player.mediaStatusChanged.connect(
            self.on_media_status_changed
        )

        self.media_player.errorOccurred.connect(
            self.on_media_error
        )

        # VENSTER

        self.setWindowTitle("JARVIS Desktop")
        self.resize(1200, 760)
        self.setMinimumSize(900, 600)

        self.build_interface()

        # STATUSCONTROLE

        self.status_timer = QTimer(self)

        self.status_timer.timeout.connect(
            self.poll_backend_status
        )

        self.status_timer.start(400)

        self.listen_timer = QTimer(self)
        self.listen_timer.timeout.connect(self.ensure_listening)
        self.listen_timer.start(300)

        self.check_backend()

    # =====================================================
    # INTERFACE OPBOUWEN
    # =====================================================

    def build_interface(self):

        root = QWidget()
        self.setCentralWidget(root)

        main_layout = QHBoxLayout(root)

        main_layout.setContentsMargins(
            0, 0, 0, 0
        )

        main_layout.setSpacing(0)

        # SIDEBAR

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        side_layout = QVBoxLayout(sidebar)

        side_layout.setContentsMargins(
            18, 25, 18, 20
        )

        logo = QLabel("J.A.R.V.I.S.")

        logo.setStyleSheet(
            "font-size: 19pt; "
            "font-weight: bold; "
            "color: #45e5ff;"
        )

        side_layout.addWidget(logo)
        side_layout.addSpacing(35)

        for name in [
            "◈  Dashboard",
            "◉  Chat",
            "▤  Projecten",
            "▧  Geheugen",
            "⚙  Instellingen",
        ]:

            side_layout.addWidget(
                QPushButton(name)
            )

        side_layout.addStretch()

        version = QLabel("DESKTOP BUILD 0.4")
        version.setObjectName("Muted")

        side_layout.addWidget(version)

        main_layout.addWidget(sidebar)

        # HOOFDINHOUD

        content = QWidget()

        content_layout = QVBoxLayout(content)

        content_layout.setContentsMargins(
            25, 22, 25, 22
        )

        content_layout.setSpacing(33)

        # HEADER

        header = QHBoxLayout()

        title = QLabel("JARVIS")
        title.setObjectName("Title")

        subtitle = QLabel("PERSONAL AI SYSTEM")
        subtitle.setObjectName("Muted")

        header.addWidget(title)
        header.addSpacing(15)
        header.addWidget(subtitle)
        header.addStretch()

        self.connection = QLabel(
            "● VERBINDING CONTROLEREN"
        )

        self.connection.setStyleSheet(
            "color: #ffbd59;"
        )

        header.addWidget(self.connection)

        content_layout.addLayout(header)

        # WELKOMSTPANEEL

        welcome = QFrame()
        welcome.setObjectName("Panel")

        welcome_layout = QVBoxLayout(welcome)

        welcome_layout.setContentsMargins(
            20, 15, 20, 15
        )

        welcome_title = QLabel(
            "Goedendag, meneer."
        )

        welcome_title.setStyleSheet(
            "font-size: 17pt; "
            "font-weight: bold; "
            "color: #45e5ff;"
        )

        welcome_text = QLabel(
            "JARVIS staat tot uw dienst zodra de lokale "
            "AI-backend actief is."
        )

        welcome_text.setObjectName("Muted")
        welcome_text.setWordWrap(True)

        welcome_layout.addWidget(welcome_title)
        welcome_layout.addWidget(welcome_text)

        content_layout.addWidget(welcome)

        # CENTRALE WEERGAVE

        center_layout = QHBoxLayout()
        center_layout.setSpacing(15)

        # REACTORPANEEL

        reactor_panel = QFrame()
        reactor_panel.setObjectName("Panel")
        reactor_panel.setFixedWidth(330)

        reactor_layout = QVBoxLayout(reactor_panel)

        reactor_layout.setContentsMargins(
            10, 15, 10, 15
        )

        reactor_layout.setSpacing(5)

        reactor_title = QLabel("CORE SYSTEM")

        reactor_title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        reactor_title.setStyleSheet(
            "font-size: 11pt; "
            "font-weight: bold; "
            "color: #45e5ff;"
        )

        reactor_layout.addWidget(reactor_title)

        self.main_reactor = ReactorWidget()
        self.main_reactor.setFixedSize(300, 360)

        reactor_layout.addWidget(
            self.main_reactor,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )

        reactor_info = QLabel(
            "J.A.R.V.I.S  •  REACTOR ONLINE"
        )

        reactor_info.setObjectName("Muted")

        reactor_info.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        reactor_layout.addWidget(reactor_info)

        center_layout.addWidget(reactor_panel)

        # CHATPANEEL

        chat_panel = QFrame()
        chat_panel.setObjectName("Panel")

        chat_layout = QVBoxLayout(chat_panel)

        chat_layout.setContentsMargins(
            15, 15, 15, 15
        )

        chat_layout.setSpacing(12)

        chat_title = QLabel("COMMUNICATIE")

        chat_title.setStyleSheet(
            "font-size: 11pt; "
            "font-weight: bold; "
            "color: #45e5ff;"
        )

        chat_layout.addWidget(chat_title)

        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)

        self.chat_display.setPlaceholderText(
            "Je gesprekken verschijnen hier."
        )

        chat_layout.addWidget(
            self.chat_display,
            1,
        )

        # TAALKEUZE

        language_layout = QHBoxLayout()

        language_label = QLabel("TAAL:")
        language_label.setObjectName("Muted")

        language_layout.addWidget(language_label)

        self.nl_button = QPushButton("NL")
        self.nl_button.setObjectName("Language")
        self.nl_button.setCheckable(True)
        self.nl_button.setChecked(False)

        self.en_button = QPushButton("EN")
        self.en_button.setObjectName("Language")
        self.en_button.setCheckable(True)
        self.en_button.setChecked(True)

        self.nl_button.clicked.connect(
            lambda: self.set_language("nl")
        )

        self.en_button.clicked.connect(
            lambda: self.set_language("en")
        )

        language_layout.addWidget(self.nl_button)
        language_layout.addWidget(self.en_button)
        language_layout.addStretch()

        chat_layout.addLayout(language_layout)

        if ENGLISH_ONLY:
            for widget in (language_label, self.nl_button, self.en_button):
                widget.hide()

        # BERICHTINVOER

        input_layout = QHBoxLayout()

        self.message_input = QLineEdit()

        self.message_input.setPlaceholderText(
            "Type a message to JARVIS..."
        )

        self.message_input.returnPressed.connect(
            self.send_message
        )

        self.send_button = QPushButton("VERZENDEN")
        self.send_button.setObjectName("Send")

        self.send_button.clicked.connect(
            self.send_message
        )

        input_layout.addWidget(
            self.message_input,
            1,
        )

        input_layout.addWidget(self.send_button)

        chat_layout.addLayout(input_layout)

        # BEDIENING

        controls = QHBoxLayout()

        self.mic_button = QPushButton("MICROFOON: AAN")
        self.mic_button.clicked.connect(self.toggle_mic)

        self.voice_button = QPushButton("JARVIS STEM: AAN")

        self.voice_button.clicked.connect(
            self.toggle_voice
        )

        self.state_label = QLabel(
            "STATUS: STAND-BY"
        )

        self.state_label.setObjectName("Muted")

        controls.addWidget(self.mic_button)
        controls.addWidget(self.voice_button)
        controls.addStretch()
        controls.addWidget(self.state_label)

        chat_layout.addLayout(controls)

        # CENTRALE LAYOUT AFRONDEN

        center_layout.addWidget(
            chat_panel,
            1,
        )

        content_layout.addLayout(
            center_layout,
            1,
        )

        # FOOTER

        footer = QLabel(
            "OLLAMA  •  PIPER  •  OBSIDIAN  •  SQLITE"
        )

        footer.setObjectName("Muted")

        content_layout.addWidget(footer)

        main_layout.addWidget(
            content,
            1,
        )

    # =====================================================
    # TAAL
    # =====================================================

    def set_language(self, language):

        self.current_language = language

        self.nl_button.setChecked(
            language == "nl"
        )

        self.en_button.setChecked(
            language == "en"
        )

        if language == "nl":

            self.message_input.setPlaceholderText(
                "Typ een bericht aan JARVIS..."
            )

        else:

            self.message_input.setPlaceholderText(
                "Type a message to JARVIS..."
            )

    # =====================================================
    # CHATWEERGAVE
    # =====================================================

    def add_message(self, sender, message, color):

        cursor = self.chat_display.textCursor()

        cursor.movePosition(
            QTextCursor.MoveOperation.End
        )

        heading = QTextCharFormat()
        heading.setForeground(QColor(color))
        heading.setFontWeight(700)

        normal = QTextCharFormat()
        normal.setForeground(
            QColor("#e7f2ff")
        )

        cursor.insertText(
            sender + "\n",
            heading,
        )

        cursor.insertText(
            message + "\n\n",
            normal,
        )

        self.chat_display.setTextCursor(cursor)
        self.chat_display.ensureCursorVisible()

    # =====================================================
    # REACTORSTATUS
    # =====================================================

    def set_state(self, state, text=None):

        self.main_reactor.set_state(state)
        self.orb.set_state(state)

        if text is None:
            text = state.upper()

        self.state_label.setText(
            "STATUS: " + text
        )

    def poll_backend_status(self):

        if not self.waiting_for_reply:
            return

        if self.status_request_active:
            return

        self.status_request_active = True

        request = QNetworkRequest(
            QUrl(API + "/status")
        )

        reply = self.network.get(request)

        reply.finished.connect(
            lambda r=reply: self.handle_backend_status(r)
        )

    def handle_backend_status(self, reply):

        self.status_request_active = False

        if (
            reply.error()
            == QNetworkReply.NetworkError.NoError
        ):

            try:

                data = json.loads(
                    bytes(reply.readAll()).decode("utf-8")
                )

                if self.waiting_for_reply:

                    backend_state = data.get(
                        "state",
                        "thinking",
                    )

                    backend_message = data.get(
                        "message",
                        "Bezig",
                    )

                    allowed_states = {
                        "standby",
                        "listening",
                        "thinking",
                        "memory",
                        "tools",
                        "speaking",
                        "error",
                    }

                    if backend_state not in allowed_states:
                        backend_state = "thinking"

                    self.set_state(
                        backend_state,
                        backend_message.upper(),
                    )

            except Exception as error:

                print(
                    "JARVIS statusfout:",
                    error,
                )

        reply.deleteLater()

    # =====================================================
    # BACKENDVERBINDING
    # =====================================================

    def check_backend(self):

        request = QNetworkRequest(
            QUrl(API + "/health")
        )

        reply = self.network.get(request)

        reply.finished.connect(
            lambda r=reply: self.handle_health(r)
        )

    def handle_health(self, reply):

        if (
            reply.error()
            == QNetworkReply.NetworkError.NoError
        ):

            try:

                data = json.loads(
                    bytes(reply.readAll()).decode("utf-8")
                )

                self.connection.setText(
                    "● " + data.get(
                        "status",
                        "ONLINE",
                    )
                )

                self.connection.setStyleSheet(
                    "color: #39e6a1;"
                )

                self.request_greeting()

            except Exception:

                self.connection.setText(
                    "● ONBEKENDE STATUS"
                )

        else:

            self.connection.setText(
                "● BACKEND OFFLINE"
            )

            self.connection.setStyleSheet(
                "color: #ff6464;"
            )

            QTimer.singleShot(3000, self.check_backend)

        reply.deleteLater()

    # =====================================================
    # BEGROETING
    # =====================================================

    def request_greeting(self):

        if self.greeted:
            return

        self.greeted = True

        reply = self.network.get(
            QNetworkRequest(QUrl(API + "/greeting"))
        )

        reply.finished.connect(
            lambda r=reply: self.handle_greeting(r)
        )

    def handle_greeting(self, reply):

        ok = reply.error() == QNetworkReply.NetworkError.NoError
        raw = bytes(reply.readAll()) if ok else b""
        reply.deleteLater()
        self.greeting_pending = False

        # Niet door een lopende vraag heen praten.
        if not raw or self.waiting_for_reply or self.stt_request_active:
            return

        answer = json.loads(raw.decode("utf-8")).get("reply", "")

        if not answer:
            return

        self.add_message("JARVIS", answer, "#39e6a1")

        if self.voice_enabled:
            self.stop_listening()
            # Eerste geluid na het starten: Bluetooth meer tijd geven.
            self.lead_seconds = 3.0
            self.request_speech(answer)

    # =====================================================
    # BERICHT VERSTUREN
    # =====================================================

    def send_message(self):

        message = self.message_input.text().strip()

        if not message or self.waiting_for_reply:
            return

        if self.stt_request_active:
            return

        self.stop_listening()

        self.add_message(
            "JIJ",
            message,
            "#45e5ff",
        )

        self.message_input.clear()

        self.waiting_for_reply = True

        self.send_button.setEnabled(False)
        self.message_input.setEnabled(False)

        self.set_state(
            "thinking",
            "JARVIS DENKT",
        )

        if ENGLISH_ONLY:

            message_to_send = message

        elif self.current_language == "en":

            message_to_send = (
                "Answer in English. " + message
            )

        else:

            message_to_send = (
                "Antwoord in het Nederlands. " + message
            )

        request = QNetworkRequest(
            QUrl(API + "/chat")
        )

        request.setHeader(
            QNetworkRequest.KnownHeaders.ContentTypeHeader,
            "application/json",
        )

        body = json.dumps(
            {"message": message_to_send}
        ).encode("utf-8")

        reply = self.network.post(
            request,
            QByteArray(body),
        )

        reply.finished.connect(
            lambda r=reply: self.handle_chat(r)
        )

    # =====================================================
    # MICROFOON BEDIENING
    # =====================================================

    def ensure_listening(self):

        busy = (
            not self.mic_enabled
            or self.greeting_pending
            or self.waiting_for_reply
            or self.stt_request_active
            or self.speech_reply is not None   # spraak onderweg
            or self.audio_file is not None     # JARVIS spreekt
            or (self.recorder and self.recorder.isRunning())
        )

        if busy:
            return

        self.recorder = MicrophoneRecorder()
        self.recorder.recording_started.connect(self.handle_recording_started)
        self.recorder.recording_ready.connect(self.handle_recording)
        self.recorder.recording_error.connect(self.handle_recording_error)
        self.recorder.start()

    def stop_listening(self):

        if self.recorder:
            self.recorder.stop_recording()

    def is_current_recorder(self):

        return (
            self.sender() is self.recorder
            and not self.recorder.stop_requested
        )

    def handle_recording_started(self):

        if self.is_current_recorder():
            self.set_state("listening", "JARVIS LUISTERT")

    def handle_recording(self, audio_data):

        if not self.is_current_recorder():
            return

        self.stt_request_active = True

        self.set_state(
            "thinking",
            "SPRAAK HERKENNEN",
        )

        request = QNetworkRequest(
            QUrl(
                API + "/stt?language="
                + self.current_language
            )
        )

        request.setHeader(
            QNetworkRequest.KnownHeaders.ContentTypeHeader,
            "audio/wav",
        )

        reply = self.network.post(
            request,
            QByteArray(audio_data),
        )

        reply.finished.connect(
            lambda r=reply: self.handle_transcription(r)
        )

    def handle_transcription(self, reply):

        self.stt_request_active = False

        if (
            reply.error()
            != QNetworkReply.NetworkError.NoError
        ):

            self.add_message(
                "JARVIS",
                "Microfoonfout: " + reply.errorString(),
                "#ff6464",
            )

            self.set_state(
                "error",
                "MICROFOONFOUT",
            )

            reply.deleteLater()
            return

        try:

            data = json.loads(
                bytes(reply.readAll()).decode("utf-8")
            )

            recognized_text = data.get(
                "text",
                "",
            ).strip()

            if not recognized_text:

                self.set_state(
                    "standby",
                    "GEEN SPRAAK HERKEND",
                )

                reply.deleteLater()
                return

            # Wat je al getypt had, blijft bewaard.
            draft = self.message_input.text()

            self.message_input.setText(
                recognized_text
            )

            self.set_state(
                "standby",
                "SPRAAK HERKEND",
            )

            # Gebruik de bestaande chatfunctie.
            self.send_message()
            self.message_input.setText(draft)

        except Exception as error:

            print(
                "JARVIS transcriptiefout:",
                error,
            )

            self.set_state(
                "error",
                "VERWERKINGSFOUT",
            )

        finally:

            reply.deleteLater()

    def handle_recording_error(self, error):

        if not self.is_current_recorder():
            return

        # Uitzetten, anders blijft dezelfde fout terugkomen.
        self.toggle_mic()

        self.add_message(
            "JARVIS",
            "Microfoonfout: " + error,
            "#ff6464",
        )

        self.set_state(
            "error",
            "MICROFOONFOUT",
        )

    # =====================================================
    # CHATANTWOORD ONTVANGEN
    # =====================================================

    def handle_chat(self, reply):

        self.waiting_for_reply = False

        self.send_button.setEnabled(True)
        self.message_input.setEnabled(True)

        if (
            reply.error()
            != QNetworkReply.NetworkError.NoError
        ):

            error = reply.errorString()

            self.add_message(
                "JARVIS",
                "Verbindingsfout: " + error,
                "#ff6464",
            )

            self.set_state(
                "error",
                "VERBINDINGSFOUT",
            )

            reply.deleteLater()
            return

        try:

            data = json.loads(
                bytes(reply.readAll()).decode("utf-8")
            )

            answer = data.get(
                "reply",
                "Geen antwoord ontvangen.",
            )

            self.add_message(
                "JARVIS",
                answer,
                "#39e6a1",
            )

            if self.voice_enabled:

                self.request_speech(answer)

            else:

                self.set_state(
                    "standby",
                    "STAND-BY",
                )

        except Exception as error:

            self.add_message(
                "JARVIS",
                "Kon het antwoord niet verwerken: "
                + str(error),
                "#ff6464",
            )

            self.set_state(
                "error",
                "VERWERKINGSFOUT",
            )

        reply.deleteLater()

    # =====================================================
    # PIPER SPRAAK AANVRAGEN
    # =====================================================

    def request_speech(self, text):

        self.set_state(
            "thinking",
            "SPRAAK GENEREREN",
        )

        request = QNetworkRequest(
            QUrl(API + "/tts")
        )

        request.setHeader(
            QNetworkRequest.KnownHeaders.ContentTypeHeader,
            "application/json",
        )

        body = json.dumps(
            {"text": text}
        ).encode("utf-8")

        reply = self.network.post(
            request,
            QByteArray(body),
        )

        self.speech_reply = reply

        reply.finished.connect(
            lambda r=reply: self.handle_speech(r)
        )

    # =====================================================
    # PIPER AUDIO AFHANDELEN
    # =====================================================

    def handle_speech(self, reply):

        # Verouderde spraak (er is intussen een opname gestart) negeren.
        if reply is not self.speech_reply:
            reply.deleteLater()
            return

        self.speech_reply = None

        if (
            reply.error()
            != QNetworkReply.NetworkError.NoError
        ):

            self.add_message(
                "JARVIS",
                "Er ging iets mis met de spraak.",
                "#ff6464",
            )

            self.set_state(
                "error",
                "SPRAAKFOUT",
            )

            reply.deleteLater()
            return

        audio_data = bytes(reply.readAll())

        reply.deleteLater()

        try:

            if not audio_data:

                raise ValueError(
                    "Leeg audiobestand ontvangen."
                )

            self.stop_audio()

            # WAV inlezen en een korte aanloop vóór de spraak toevoegen.

            with wave.open(
                io.BytesIO(audio_data),
                "rb",
            ) as wav:

                params = wav.getparams()

                frames = wav.readframes(
                    wav.getnframes()
                )

                silence_frames = int(
                    wav.getframerate() * self.lead_seconds
                )
                self.lead_seconds = 1.2

                silence_size = (
                    silence_frames
                    * wav.getnchannels()
                    * wav.getsampwidth()
                )

                padded_audio = io.BytesIO()

                with wave.open(
                    padded_audio,
                    "wb",
                ) as output:

                    output.setparams(params)

                    output.writeframes(
                        # Nauwelijks hoorbare ruis in plaats van stilte,
                        # zodat de Bluetooth-verbinding al actief is.
                        array(
                            "h",
                            random.choices(range(-3, 4), k=silence_size // 2),
                        ).tobytes()
                        + frames
                    )

                audio_data = padded_audio.getvalue()

            temp_file = tempfile.NamedTemporaryFile(
                suffix=".wav",
                delete=False,
            )

            self.audio_file = temp_file.name

            with temp_file:
                temp_file.write(audio_data)

            self.media_player.setSource(
                QUrl.fromLocalFile(
                    os.path.abspath(
                        self.audio_file
                    )
                )
            )

            self.set_state(
                "thinking",
                "SPRAAK WORDT GELADEN",
            )

            print(
                "JARVIS: audiobestand geladen."
            )

        except Exception as error:

            print(
                "JARVIS audiofout:",
                error,
            )

            self.stop_audio()

            self.set_state(
                "error",
                "AUDIOFOUT",
            )

    # =====================================================
    # AUDIOSTATUS
    # =====================================================

    def on_media_status_changed(self, status):

        if (
            status
            == QMediaPlayer.MediaStatus.LoadedMedia
        ):

            if self.audio_file and self.voice_enabled:

                self.set_state(
                    "speaking",
                    "JARVIS SPREEKT",
                )

                self.media_player.play()

                print(
                    "JARVIS: audio gestart."
                )

        elif (
            status
            == QMediaPlayer.MediaStatus.EndOfMedia
        ):

            self.stop_audio()

            self.set_state(
                "standby",
                "STAND-BY",
            )

        elif (
            status
            == QMediaPlayer.MediaStatus.InvalidMedia
        ):

            print(
                "JARVIS audiofout: ongeldig audiobestand."
            )

            self.stop_audio()

            self.set_state(
                "error",
                "AUDIOFOUT",
            )

    def on_media_error(self, error, error_string):

        if error == QMediaPlayer.Error.NoError:
            return

        print(
            "JARVIS mediafout:",
            error,
            error_string,
        )

        self.stop_audio()

        self.set_state(
            "error",
            "AUDIOFOUT",
        )

    # =====================================================
    # AUDIO STOPPEN EN OPRUIMEN
    # =====================================================

    def cleanup_audio_file(self):

        old_file = self.audio_file
        self.audio_file = None

        # Qt eerst de bron laten loskoppelen.

        self.media_player.stop()
        self.media_player.setSource(QUrl())

        if old_file:

            QTimer.singleShot(
                1500,
                lambda path=old_file:
                    self.delete_audio_file(path),
            )

    @staticmethod
    def delete_audio_file(path):

        try:

            if os.path.exists(path):
                os.remove(path)

        except OSError as error:

            print(
                "Kon tijdelijk audiobestand niet verwijderen:",
                error,
            )

            # Windows kan het bestand nog kort vasthouden.

            QTimer.singleShot(
                1500,
                lambda p=path:
                    JarvisWindow.delete_audio_file(p),
            )

    def stop_audio(self):

        self.cleanup_audio_file()

    # =====================================================
    # SPRAAK AAN / UIT
    # =====================================================

    def toggle_mic(self):

        self.mic_enabled = not self.mic_enabled
        self.mic_button.setText(
            "MICROFOON: AAN" if self.mic_enabled else "MICROFOON: UIT"
        )

        if not self.mic_enabled:
            self.stop_listening()

            if not self.waiting_for_reply and self.audio_file is None:
                self.set_state("standby", "MICROFOON UIT")

    def toggle_voice(self):

        self.voice_enabled = not self.voice_enabled

        if self.voice_enabled:

            self.voice_button.setText(
                "JARVIS STEM: AAN"
            )

        else:

            self.voice_button.setText(
                "JARVIS STEM: UIT"
            )

            self.speech_reply = None
            self.stop_audio()

            self.set_state(
                "standby",
                "STAND-BY",
            )

    # =====================================================
    # AFSLUITEN
    # =====================================================

    def closeEvent(self, event):

        self.status_timer.stop()
        self.listen_timer.stop()

        if self.recorder and self.recorder.isRunning():

            self.recorder.stop_recording()
            self.recorder.wait(3000)

        self.stop_audio()

        event.accept()


# =========================================================
# START JARVIS DESKTOP
# =========================================================

def main():

    logging.basicConfig(
        filename=Path(__file__).with_name("jarvis_desktop.log"),
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    app = QApplication(sys.argv)

    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)

    orb = FloatingOrb(None)

    window = JarvisWindow(orb)

    orb.main_window = window

    window.show()

    screen = app.primaryScreen().availableGeometry()

    orb.move(
        screen.right() - orb.width() - 35,
        screen.bottom() - orb.height() - 65,
    )

    orb.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()