from pathlib import Path

from PyQt6.QtCore import (
    QElapsedTimer, QEasingCurve, QPointF, QRectF, QTimer, QVariantAnimation, Qt,
)
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class StudioBanner(QWidget):
    def __init__(self, root: Path, slides, slogan):
        super().__init__()
        self.setObjectName("studioBanner")
        self.setMinimumHeight(420)
        self.slides = slides or [{"title": "TriQuang Photography", "subtitle": slogan}]
        self.images = [QPixmap(str(root / slide["image"])) if slide.get("image")
                       else QPixmap() for slide in self.slides]
        self.index = self.previous = self.displayed = 0
        self.progress = 1.0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 28, 28, 22)
        layout.addStretch()
        self.title = QLabel(objectName="heroTitle")
        self.subtitle = QLabel(objectName="heroSubtitle")
        for label in (self.title, self.subtitle):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setMaximumWidth(470)
            layout.addWidget(label)
        layout.addStretch()

        self.controls = QHBoxLayout()
        self.dots = []
        for index in range(len(self.slides)):
            dot = QPushButton("●", objectName="bannerDot", checkable=True)
            dot.setAccessibleName(f"Hiện banner {index + 1}")
            dot.clicked.connect(lambda checked, target=index: self.select(target))
            self.controls.addWidget(dot)
            self.dots.append(dot)
        self.controls.addStretch()
        self.pause = QPushButton("Tạm dừng", objectName="bannerControl", checkable=True)
        self.pause.toggled.connect(self.set_paused)
        self.controls.addWidget(self.pause)
        for text, name, step in (("‹", "Banner trước", -1), ("›", "Banner tiếp theo", 1)):
            button = QPushButton(text, objectName="bannerArrow")
            button.setAccessibleName(name)
            button.clicked.connect(lambda checked, direction=step: self.select(self.index + direction))
            self.controls.addWidget(button)
        if len(self.slides) > 1:
            layout.addLayout(self.controls)
        else:
            for index in range(self.controls.count()):
                widget = self.controls.itemAt(index).widget()
                if widget:
                    widget.hide()

        self.clock = QTimer(self, interval=5500)
        self.clock.timeout.connect(lambda: self.select(self.index + 1))
        self.fade = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=650)
        self.fade.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.fade.valueChanged.connect(self.update_fade)
        self.refresh_text()

    def showEvent(self, event):
        super().showEvent(event)
        self.restart_clock()

    def hideEvent(self, event):
        self.clock.stop()
        super().hideEvent(event)

    def restart_clock(self):
        if len(self.slides) > 1 and self.isVisible() and not self.pause.isChecked():
            self.clock.start()

    def set_paused(self, paused):
        self.pause.setText("Tiếp tục" if paused else "Tạm dừng")
        if paused:
            self.clock.stop()
        else:
            self.restart_clock()

    def refresh_text(self):
        slide = self.slides[self.displayed]
        self.title.setText(slide["title"])
        self.subtitle.setText(slide.get("subtitle", ""))
        for index, dot in enumerate(self.dots):
            dot.setChecked(index == self.displayed)

    def select(self, target):
        target %= len(self.slides)
        if target != self.index:
            self.fade.stop()
            # If clicked rapidly, start from the slide actually on screen.
            self.previous, self.index = self.displayed, target
            if target == self.displayed:
                self.update_fade(1.0)
            else:
                self.update_fade(0.0)
                self.fade.start()
        self.restart_clock()

    def update_fade(self, value):
        self.progress = float(value)
        displayed = self.previous if self.progress < 0.5 else self.index
        if displayed != self.displayed:
            self.displayed = displayed
            self.refresh_text()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(bounds, 16, 16)
        painter.setClipPath(clip)
        painter.fillRect(bounds, QColor("#101010"))
        # Fade through the dark background instead of blending two photographs.
        # At the midpoint, the new title and new slide become active together.
        opacity = abs(2.0 * self.progress - 1.0)
        self.draw_photo(painter, bounds, self.images[self.displayed], opacity)
        tint = QLinearGradient(bounds.topLeft(), bounds.topRight())
        tint.setColorAt(0.33, QColor(16, 16, 16, 255))
        tint.setColorAt(0.46, QColor(16, 16, 16, 185))
        tint.setColorAt(0.80, QColor(16, 16, 16, 0))
        painter.fillRect(bounds, tint)
        painter.setPen(QColor("#363636"))
        painter.drawPath(clip)

    def draw_photo(self, painter, bounds, pixmap, opacity):
        if pixmap.isNull():
            return
        # Keep the right half of the slide visible beside the overlaid copy.
        target = bounds.adjusted(bounds.width() * 0.33, 0, 0, 0)
        scale = max(target.width() / pixmap.width(), target.height() / pixmap.height())
        width, height = target.width() / scale, target.height() / scale
        source = QRectF(pixmap.width() - width, (pixmap.height() - height) * 0.12, width, height)
        painter.setOpacity(opacity)
        painter.drawPixmap(target, pixmap, source)
        painter.setOpacity(1.0)


class ContactTicker(QWidget):
    def __init__(self, phone, email):
        super().__init__()
        self.parts = (
            ("TriQuang Photography", "#edab4b"),
            (" - Contact: ", "#c6c6c6"),
            (phone, "#edab4b"),
            (" | ", "#929292"),
            (email, "#edab4b"),
        )
        self.setAccessibleName("".join(text for text, _ in self.parts))
        self.setFixedHeight(35)
        font = QFont(self.font())
        font.setBold(True)
        self.setFont(font)
        self.offset = 0.0
        self.elapsed = QElapsedTimer()
        self.clock = QTimer(self, interval=30)
        self.clock.timeout.connect(self.advance)

    def showEvent(self, event):
        super().showEvent(event)
        self.elapsed.start()
        self.clock.start()

    def hideEvent(self, event):
        self.clock.stop()
        super().hideEvent(event)

    def advance(self):
        seconds = min(self.elapsed.restart(), 100) / 1000
        if not self.underMouse():
            self.offset = (self.offset + 38 * seconds) % self.repeat_width()
            self.update()

    def repeat_width(self):
        return sum(self.fontMetrics().horizontalAdvance(text) for text, _ in self.parts) + 85

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#171717"))
        painter.setFont(self.font())
        metrics = painter.fontMetrics()
        baseline = (self.height() + metrics.ascent() - metrics.descent()) / 2
        x = -self.offset
        while x < self.width():
            for text, color in self.parts:
                painter.setPen(QColor(color))
                painter.drawText(QPointF(x, baseline), text)
                x += metrics.horizontalAdvance(text)
            x += 85
