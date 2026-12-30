from PyQt6.QtCore import QEvent, QPropertyAnimation, QTimer, Qt
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QLabel


class Toast(QLabel):
    def __init__(self, window, message):
        super().__init__(message, window)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("""
            QLabel { background: #28231c; color: #ffdfa7;
                     border: 1px solid #79613e; border-radius: 10px;
                     padding: 12px 18px; font-weight: 700; }
        """)
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.animation = QPropertyAnimation(self.effect, b"opacity", self)
        self.adjustSize()
        window.installEventFilter(self)
        self.place()
        self.show()
        self.raise_()
        self.animate(0.0, 1.0)
        self.timer = QTimer(self, singleShot=True, interval=2700)
        self.timer.timeout.connect(self.dismiss)
        self.timer.start()

    def place(self):
        window = self.parentWidget()
        self.move(max(0, window.width() - self.width() - 24),
                  max(0, window.height() - self.height() - 24))

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.place()
        return False

    def animate(self, start, end):
        self.animation.setDuration(160)
        self.animation.setStartValue(start)
        self.animation.setEndValue(end)
        self.animation.start()

    def dismiss(self):
        self.animation.finished.connect(self.deleteLater)
        self.animate(self.effect.opacity(), 0.0)


def show_toast(owner, message):
    window = owner.window()
    previous = window.findChild(Toast, "studioToast")
    if previous is not None:
        previous.hide()
        previous.deleteLater()
    toast = Toast(window, message)
    toast.setObjectName("studioToast")
