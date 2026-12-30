from PyQt6.QtCore import QObject, QRunnable, QSize, QThreadPool, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QImage, QImageReader, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout,
)


def read_scaled(path, bound):
    from ai.anh_raw import preview_path
    try:
        reader = QImageReader(preview_path(path))
    except (OSError, ValueError):
        return QImage()
    reader.setAutoTransform(True)
    size = reader.size()
    if reader.transformation().value & 4:
        bound = bound.transposed()
    if size.isValid() and (size.width() > bound.width() or size.height() > bound.height()):
        reader.setScaledSize(size.scaled(bound, Qt.AspectRatioMode.KeepAspectRatio))
    return reader.read()


class SearchSignals(QObject):
    done = pyqtSignal(object, str)


class SearchJob(QRunnable):
    def __init__(self, query, entries, relaxed):
        super().__init__()
        self.query, self.entries, self.relaxed = query, entries, relaxed
        self.signals = SearchSignals()

    def run(self):
        try:
            from ai.tim_anh import search

            results, skipped = search(self.query, self.entries, self.relaxed)
        except ImportError:
            self.signals.done.emit([], "Chưa cài thư viện tìm ảnh. Xem hướng dẫn cài đặt.")
        except Exception:
            self.signals.done.emit([], "Tìm ảnh chưa chạy được. Kiểm tra mô hình và quyền ghi thư mục cá nhân.")
        else:
            message = f"{len(results)} kết quả · Bỏ qua {skipped} tệp."
            if not results and not self.relaxed:
                message = "Chưa thấy ảnh đủ sát. Bật Hiện cả ảnh gần giống để mở rộng."
            self.signals.done.emit(results, message)


class SharpPreview(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(320, 300)
        from PyQt6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.path = None
        self.timer = QTimer(self, singleShot=True, interval=120)
        self.timer.timeout.connect(self.refresh)

    def set_path(self, path):
        self.path = path
        self.clear()
        self.timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.timer.start()

    def refresh(self):
        if not self.path:
            return
        dpr = self.devicePixelRatioF()
        bound = QSize(max(1, round(self.width() * dpr)), max(1, round(self.height() * dpr)))
        image = read_scaled(self.path, bound)
        if image.isNull():
            self.setText("Không mở được ảnh.")
            return
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(dpr)
        self.setPixmap(pixmap)


class SearchDialog(QDialog):
    def __init__(self, parent, entries, title="Tìm ảnh trong portfolio"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(880, 580)
        self.entries = entries
        self.job = None
        self.results = []
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.query = QLineEdit(placeholderText="Ví dụ cô dâu cầm hoa dưới ánh nắng", maxLength=250)
        self.button = QPushButton("Tìm ảnh")
        self.button.clicked.connect(self.start)
        self.query.returnPressed.connect(self.start)
        row.addWidget(self.query, 1)
        row.addWidget(self.button)
        layout.addLayout(row)
        self.relaxed = QCheckBox("Hiện cả ảnh gần giống")
        layout.addWidget(self.relaxed)
        self.status = QLabel(f"{len(entries)} ảnh có thể tìm.")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        body = QHBoxLayout()
        self.results_list = QListWidget()
        self.results_list.setIconSize(QSize(90, 68))
        self.results_list.currentRowChanged.connect(self.show_photo)
        body.addWidget(self.results_list, 1)
        self.preview = SharpPreview()
        body.addWidget(self.preview, 2)
        layout.addLayout(body, 1)

    def start(self):
        query = self.query.text().strip()
        if not query or self.job is not None:
            return
        self.results_list.clear()
        self.button.setEnabled(False)
        self.status.setText("Đang tìm ảnh… Lần đầu cần phân tích ảnh trong bộ.")
        self.job = SearchJob(query, self.entries, self.relaxed.isChecked())
        self.job.signals.done.connect(self.finish)
        QThreadPool.globalInstance().start(self.job)

    def finish(self, results, message):
        self.job = None
        self.button.setEnabled(True)
        self.status.setText(message)
        self.results = results
        for title, path in results:
            image = read_scaled(path, QSize(90, 68))
            self.results_list.addItem(QListWidgetItem(QIcon(QPixmap.fromImage(image)), title))
        if results:
            self.results_list.setCurrentRow(0)

    def show_photo(self, index):
        path = self.results[index][1] if 0 <= index < len(self.results) else None
        self.preview.set_path(path)
