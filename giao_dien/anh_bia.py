from PyQt6.QtCore import QByteArray, QBuffer, QIODevice, QSize, Qt
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from giao_dien.tong_quan import label, line_icon

CARD_STYLE = """
QFrame#catalogCard {background:#1b1c20;border:1px solid #38393d;border-radius:10px;}
QFrame#catalogCard[selected="true"] {border:1px solid #f3ae48;background:#30261b;}
QLabel#catalogName {font-size:16px;font-weight:bold;color:#fafafa;}
QLabel#catalogPrice {font-size:18px;font-weight:bold;color:#f4b65a;}
QLabel#catalogActive {color:#84d9a6;font-weight:bold;}
QLabel#catalogInactive {color:#bdbdc4;}
QScrollArea {border:none;background:#121212;}
QWidget#catalogGrid {background:#121212;}
"""


class Cover(QLabel):
    def __init__(self, image=None, height=150):
        super().__init__()
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background:#141416;color:#92939a;border-radius:8px;")
        self.set_image(image)

    def set_image(self, image):
        self.original = QPixmap()
        if image:
            self.original.loadFromData(bytes(image))
        self.paint_cover()

    def paint_cover(self):
        if self.original.isNull():
            self.setText("Chưa có ảnh bìa")
        else:
            self.setPixmap(
                self.original.scaled(
                    self.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.paint_cover()


class CoverEditor(QWidget):
    def __init__(self, current=None, fallback=None):
        super().__init__()
        self.change = None
        self.current = current
        self.fallback = fallback
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.preview = Cover(current or fallback, 120)
        box.addWidget(self.preview)
        buttons = QHBoxLayout()
        choose = QPushButton("Chọn / thay ảnh…")
        choose.clicked.connect(self.choose)
        remove = QPushButton("Bỏ ảnh riêng")
        remove.clicked.connect(self.remove)
        buttons.addWidget(choose)
        buttons.addWidget(remove)
        box.addLayout(buttons)

    def choose(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "Chọn ảnh bìa", "", "Ảnh (*.jpg *.jpeg *.png *.webp *.bmp)"
        )
        if not file:
            return
        try:
            reader = QImageReader(file)
            reader.setAutoTransform(True)
            if reader.size().isValid():
                reader.setScaledSize(
                    reader.size().scaled(QSize(1000, 1000), Qt.AspectRatioMode.KeepAspectRatio)
                )
            image = reader.read()
            if image.isNull():
                raise ValueError("Không đọc được tệp ảnh.")
            arr = QByteArray()
            buffer = QBuffer(arr)
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            if not image.save(buffer, "JPEG", 85):
                raise ValueError("Không thể lưu ảnh.")
            self.change = bytes(arr)
            self.preview.set_image(self.change)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Ảnh bìa", str(exc))

    def remove(self):
        self.change = b""
        self.preview.set_image(self.fallback)


class CardGrid(QScrollArea):
    def __init__(self, max_columns=3):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body = QWidget(objectName="catalogGrid")
        self.body.setStyleSheet("QWidget#catalogGrid {background:#121212;}")
        self.grid = QGridLayout(self.body)
        self.grid.setContentsMargins(2, 2, 2, 2)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setWidget(self.body)
        self.cards = []
        self.max_columns = max_columns

    def reset(self, cards):
        for card in self.cards:
            self.grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.cards = cards
        self.reflow()

    def reflow(self):
        n = max(1, min(self.max_columns, self.viewport().width() // 245))
        for card in self.cards:
            self.grid.removeWidget(card)
        for i, card in enumerate(self.cards):
            self.grid.addWidget(card, i // n, i % n)
            card.show()
        for i in range(self.max_columns):
            self.grid.setColumnStretch(i, 1 if i < n else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "cards"):
            self.reflow()


def button(text, handler, primary=False):
    b = QPushButton(text, objectName="overviewPrimary" if primary else "")
    b.clicked.connect(handler)
    return b


def tile():
    frame = QFrame(objectName="catalogCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.setSpacing(7)
    return frame, layout


def metrics(layout, titles):
    row = QHBoxLayout()
    values = []
    for title, icon in titles:
        frame, box = tile()
        band = QHBoxLayout()
        mark = label("")
        mark.setPixmap(line_icon(icon, "#f4b65a").pixmap(23, 23))
        band.addWidget(mark)
        v = QVBoxLayout()
        v.addWidget(label(title, "overviewMuted"))
        count = label("—", "overviewTitle")
        v.addWidget(count)
        values.append(count)
        band.addLayout(v, 1)
        box.addLayout(band)
        row.addWidget(frame, 1)
    layout.addLayout(row)
    return values
