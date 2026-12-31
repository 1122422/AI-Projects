
import math
import sys

from PySide6.QtCore import (
    Qt,
    QTimer,
    QRectF,
    QPointF,
    QElapsedTimer,
)
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QRadialGradient,
    QFont,
    QFontMetricsF,
)
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QLabel,
)


class ReactorWidget(QWidget):
    """Een vloeiend geanimeerde J.A.R.V.I.S-reactor."""

    STATES = {
        "standby": ("STANDBY", QColor("#28bfff")),
        "listening": ("LISTENING", QColor("#45f5ff")),
        "thinking": ("PROCESSING", QColor("#a77aff")),
        "memory": ("MEMORY SEARCH", QColor("#39e6a1")),
        "tools": ("EXECUTING", QColor("#ffb347")),
        "speaking": ("SPEAKING", QColor("#35d9ff")),
        "error": ("SYSTEM ALERT", QColor("#ff4545")),
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self.state = "standby"

        self.clock = QElapsedTimer()
        self.clock.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(100)

        self.setMinimumSize(260, 260)
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

    def set_state(self, state: str):
        if state in self.STATES:
            self.state = state
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )
        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        w = self.width()
        h = self.height()

        cx = w / 2
        cy = h / 2

        radius = min(w, h) * 0.39

        t = self.clock.elapsed() / 1000.0
        label, color = self.STATES[self.state]

        speed = {
            "standby": 0.35,
            "listening": 1.15,
            "thinking": 1.8,
            "memory": 0.85,
            "tools": 1.35,
            "speaking": 1.5,
            "error": 2.4,
        }[self.state]

        pulse = math.sin(t * speed * 2.0) * 0.5 + 0.5
        center = QPointF(cx, cy)

        # Zachte achtergrondgloed
        glow = QRadialGradient(center, radius * 1.35)
        glow.setColorAt(
            0.0,
            QColor(color.red(), color.green(), color.blue(), 35)
        )
        glow.setColorAt(
            0.55,
            QColor(color.red(), color.green(), color.blue(), 12)
        )
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(
            center,
            radius * 1.35,
            radius * 1.35
        )

        # Buitenste HUD-ring
        pen = QPen(
            QColor(color.red(), color.green(), color.blue(), 65),
            1.2
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(
            center,
            radius * 1.18,
            radius * 1.18
        )

        # Schaalmarkeringen
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(t * speed * 8)

        for i in range(72):
            angle = math.radians(i * 5)

            outer = radius * 1.14
            inner = radius * (
                1.07 if i % 6 == 0 else 1.105
            )

            x1 = math.cos(angle) * inner
            y1 = math.sin(angle) * inner
            x2 = math.cos(angle) * outer
            y2 = math.sin(angle) * outer

            alpha = 150 if i % 6 == 0 else 48

            painter.setPen(
                QPen(
                    QColor(
                        color.red(),
                        color.green(),
                        color.blue(),
                        alpha
                    ),
                    1.5 if i % 6 == 0 else 0.8
                )
            )

            painter.drawLine(
                QPointF(x1, y1),
                QPointF(x2, y2)
            )

        painter.restore()

        # Drie roterende ringen
        ring_specs = [
            (radius * 0.98, 0.0, 105, 3.0),
            (radius * 0.82, 125.0, 75, 2.5),
            (radius * 0.67, -75.0, 145, 3.5),
        ]

        for index, (
            ring_radius,
            offset,
            arc_length,
            line_width
        ) in enumerate(ring_specs):

            direction = -1 if index == 1 else 1
            rotation = offset + t * speed * 32 * direction

            painter.save()
            painter.translate(cx, cy)
            painter.rotate(rotation)

            pen = QPen(color, line_width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)

            painter.setPen(pen)
            painter.drawArc(
                QRectF(
                    -ring_radius,
                    -ring_radius,
                    ring_radius * 2,
                    ring_radius * 2
                ),
                0,
                int(arc_length * 16)
            )

            painter.restore()

        # STATUSAFHANKELIJKE ANIMATIES

        if self.state == "listening":

            for i in range(3):
                progress = (t * 0.32 + i / 3) % 1

                wave_radius = radius * (
                    0.42 + progress * 0.48
                )

                alpha = int(125 * (1 - progress))

                painter.setPen(
                    QPen(
                        QColor(
                            color.red(),
                            color.green(),
                            color.blue(),
                            alpha
                        ),
                        1.6
                    )
                )

                painter.drawEllipse(
                    center,
                    wave_radius,
                    wave_radius
                )

        elif self.state == "thinking":

            for direction in (1, -1):
                painter.save()
                painter.translate(cx, cy)
                painter.rotate(t * 110 * direction)

                pen = QPen(color, 3.0)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)

                painter.setPen(pen)
                painter.drawArc(
                    QRectF(
                        -radius * 0.55,
                        -radius * 0.55,
                        radius * 1.1,
                        radius * 1.1
                    ),
                    0,
                    75 * 16
                )

                painter.restore()

        elif self.state == "memory":

            for i in range(16):
                angle = t * 0.8 + i * (math.tau / 16)

                orbit = radius * (
                    0.48 + 0.07 * math.sin(t + i)
                )

                x = cx + math.cos(angle) * orbit
                y = cy + math.sin(angle) * orbit

                dot_size = 2.0 + (i % 3)

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(
                    QPointF(x, y),
                    dot_size,
                    dot_size
                )

        elif self.state == "tools":

            painter.setPen(
                QPen(
                    QColor(
                        color.red(),
                        color.green(),
                        color.blue(),
                        45
                    ),
                    5
                )
            )

            painter.drawEllipse(
                center,
                radius * 0.48,
                radius * 0.48
            )

            pen = QPen(color, 5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)

            painter.setPen(pen)
            painter.drawArc(
                QRectF(
                    cx - radius * 0.48,
                    cy - radius * 0.48,
                    radius * 0.96,
                    radius * 0.96
                ),
                90 * 16,
                -int((0.25 + pulse * 0.65) * 360 * 16)
            )

        elif self.state == "speaking":

            for i in range(32):
                angle = math.tau * i / 32

                level = 0.035 + 0.13 * (
                    0.5 + 0.5 * math.sin(t * 7 + i * 0.8)
                )

                inner = radius * 0.48
                outer = inner + radius * level

                p1 = QPointF(
                    cx + math.cos(angle) * inner,
                    cy + math.sin(angle) * inner
                )

                p2 = QPointF(
                    cx + math.cos(angle) * outer,
                    cy + math.sin(angle) * outer
                )

                painter.setPen(
                    QPen(
                        color,
                        2.2,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap
                    )
                )

                painter.drawLine(p1, p2)

        elif self.state == "error":

            alert_radius = radius * (0.9 + pulse * 0.12)

            painter.setPen(QPen(color, 3))
            painter.drawEllipse(
                center,
                alert_radius,
                alert_radius
            )

        # CENTRALE HOLOGRAFISCHE KERN
        core_radius = radius * (0.39 + pulse * 0.025)

        core = QRadialGradient(
            center,
            core_radius * 1.5
        )

        core.setColorAt(
            0.0,
            QColor(225, 250, 255, 245)
        )
        core.setColorAt(
            0.18,
            QColor(color.red(), color.green(), color.blue(), 220)
        )
        core.setColorAt(
            0.58,
            QColor(color.red(), color.green(), color.blue(), 75)
        )
        core.setColorAt(
            1.0,
            QColor(color.red(), color.green(), color.blue(), 0)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(core)

        painter.drawEllipse(
            center,
            core_radius * 1.5,
            core_radius * 1.5
        )

        # Kernrand
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(QColor(210, 245, 255, 190), 1.3)
        )

        painter.drawEllipse(
            center,
            core_radius * 0.55,
            core_radius * 0.55
        )

        # RONDE J.A.R.V.I.S-NAAMPLAAT
        painter.save()

        badge_radius = radius * 0.43

        # Donkere ronde glazen achtergrond
        badge_gradient = QRadialGradient(
            center,
            badge_radius
        )

        badge_gradient.setColorAt(
            0.0,
            QColor(8, 48, 72, 250)
        )
        badge_gradient.setColorAt(
            0.75,
            QColor(4, 25, 45, 245)
        )
        badge_gradient.setColorAt(
            1.0,
            QColor(2, 12, 25, 235)
        )

        painter.setBrush(badge_gradient)
        painter.setPen(QPen(color, 2.2))

        painter.drawEllipse(
            center,
            badge_radius,
            badge_radius
        )

        # Binnenste cirkel
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor(
                    color.red(),
                    color.green(),
                    color.blue(),
                    110
                ),
                1.4
            )
        )

        painter.drawEllipse(
            center,
            badge_radius * 0.91,
            badge_radius * 0.91
        )

        # Roterende lichtboog
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(t * speed * 22)

        pen = QPen(color, 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        painter.setPen(pen)

        painter.drawArc(
            QRectF(
                -badge_radius * 1.07,
                -badge_radius * 1.07,
                badge_radius * 2.14,
                badge_radius * 2.14
            ),
            25 * 16,
            105 * 16
        )

        painter.restore()

        # Vier technische lichtpunten
        for angle_deg in (45, 135, 225, 315):
            angle = math.radians(angle_deg)

            dot_distance = badge_radius * 0.96

            x = cx + math.cos(angle) * dot_distance
            y = cy + math.sin(angle) * dot_distance

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)

            painter.drawEllipse(
                QPointF(x, y),
                2.5,
                2.5
            )

        # Tekstvak binnen de cirkel
        text_rect = QRectF(
            cx - badge_radius * 0.82,
            cy - badge_radius * 0.30,
            badge_radius * 1.64,
            badge_radius * 0.60
        )

        # Lettergrootte automatisch aanpassen
        text = "J.A.R.V.I.S"

        font = QFont("Segoe UI")
        font.setBold(True)
        font.setLetterSpacing(
            QFont.SpacingType.AbsoluteSpacing,
            0.5
        )

        font_size = max(
            8,
            int(badge_radius * 0.32)
        )

        font.setPixelSize(font_size)

        while (
            QFontMetricsF(font).horizontalAdvance(text)
            > text_rect.width() * 0.94
            and font_size > 7
        ):
            font_size -= 1
            font.setPixelSize(font_size)

        painter.setFont(font)

        # Tekstkleur volgt de actieve reactorstatus
        text_color = QColor(
            color.red(),
            color.green(),
            color.blue(),
            255
        )

        # Subtiele tekstgloed
        painter.setPen(
            QPen(
                QColor(
                    color.red(),
                    color.green(),
                    color.blue(),
                    100
                ),
                4
            )
        )

        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignCenter,
            text
        )

        # Scherpe hoofdtekst
        painter.setPen(text_color)

        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignCenter,
            text
        )

        painter.restore()

        # STATUSLABEL ONDER DE REACTOR
        painter.setPen(
            QColor(220, 240, 255, 220)
        )

        status_font = QFont("Segoe UI", 9)
        status_font.setBold(True)
        status_font.setLetterSpacing(
            QFont.SpacingType.AbsoluteSpacing,
            2
        )

        painter.setFont(status_font)

        painter.drawText(
            QRectF(
                0,
                cy + radius * 1.27,
                w,
                24
            ),
            Qt.AlignmentFlag.AlignHCenter,
            label
        )

        painter.end()


class ReactorTestWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "J.A.R.V.I.S | Reactor Interface"
        )

        self.resize(560, 600)

        self.setStyleSheet(
            "background-color: #050a13; color: #dcefff;"
        )

        layout = QVBoxLayout(self)
        layout.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.reactor = ReactorWidget()

        layout.addWidget(
            self.reactor,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        info = QLabel(
            "Druk op 1 t/m 7 om de verschillende reactorstanden te testen."
        )

        info.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(info)

    def keyPressEvent(self, event):

        states = {
            Qt.Key.Key_1: "standby",
            Qt.Key.Key_2: "listening",
            Qt.Key.Key_3: "thinking",
            Qt.Key.Key_4: "memory",
            Qt.Key.Key_5: "tools",
            Qt.Key.Key_6: "speaking",
            Qt.Key.Key_7: "error",
        }

        if event.key() in states:
            self.reactor.set_state(
                states[event.key()]
            )
        else:
            super().keyPressEvent(event)


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = ReactorTestWindow()
    window.show()

    sys.exit(app.exec())
