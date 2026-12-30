import json
import math
import csv
from collections import defaultdict
import shutil
from pathlib import Path
from tempfile import mkdtemp

from PyQt6.QtCore import QEvent, QModelIndex, QVariantAnimation, QObject, QRect, QRunnable, QSize, QThreadPool, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QMessageBox, QListView, QListWidget, QListWidgetItem,
    QProgressBar, QPushButton, QStackedWidget, QStyledItemDelegate, QVBoxLayout, QWidget,
    QFrame, QGridLayout, QLineEdit, QLabel, QScrollArea, QSizePolicy,
)

from giao_dien.ho_so_studio import PhotoPreview
from giao_dien.thong_bao import show_toast
from giao_dien.tim_anh import SearchDialog, read_scaled
from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import STYLE, label, line_icon
from xu_ly import ho_so_studio, phan_tich_anh_dao as dao
from ai.sang_loc import eye_label
from xu_ly.ten_anh import available_name


class AnalysisSignals(QObject):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(str)
    exported = pyqtSignal(int, str)


def issues(result):
    flags = []
    if result.get("focus") == "Nghi mờ":
        flags.append("Nghi mờ")
    if result.get("dark", result.get("lighting") == "Nghi quá tối"):
        flags.append("Ảnh quá tối")
    if result.get("blown", result.get("lighting") == "Nghi cháy sáng"):
        flags.append("Nghi cháy sáng")
    if result.get("eye_status") == "closed":
        flags.append("Nghi nhắm mắt")
    if result.get("screening_error"):
        flags.append("Không đọc được ảnh")
    return flags


class ExportJob(QRunnable):
    def __init__(self, folder, rows):
        super().__init__()
        self.folder = folder
        self.rows = rows
        self.signals = AnalysisSignals()

    def run(self):
        try:
            destination = Path(mkdtemp(prefix="TriQuang_AnhLoc_", dir=self.folder))
        except OSError as exc:
            self.signals.exported.emit(0, f"Không tạo được thư mục xuất ảnh. {exc}")
            return
        copied = 0
        failed = []
        for _, name, path, _, _ in self.rows:
            source = Path(path) if path else None
            if source is None or not source.is_file():
                failed.append(name)
                continue
            target = destination / available_name(destination, name or source.name, source.suffix)
            try:
                shutil.copy2(source, target)
            except OSError:
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    pass
                failed.append(name)
            else:
                copied += 1
        message = f"Đã xuất {copied}/{len(self.rows)} ảnh vào:\n{destination}"
        if failed:
            message += "\n\nKhông sao chép được: " + ", ".join(failed[:8])
            if len(failed) > 8:
                message += f" và {len(failed) - 8} ảnh khác."
        self.signals.exported.emit(copied if not failed else 0, message)


class AnalysisJob(QRunnable):
    def __init__(self, account, album, photos, model):
        super().__init__()
        self.account, self.album, self.photos, self.model = account, album, photos, model
        self.signals = AnalysisSignals()

    def run(self):
        try:
            from ai.phan_tich_anh import LocalTagger, analyze
        except ImportError:
            self.signals.finished.emit("Cài numpy và Pillow trong môi trường Python của ứng dụng.")
            return
        from ai.anh_raw import open_rgb
        from ai.sang_loc import EyeChecker, fingerprint, group_results
        tagger, checker = None, None
        notes = []
        try:
            checker = EyeChecker()
        except Exception:
            notes.append("Chưa chạy kiểm tra mắt: cài MediaPipe và tải mô hình theo hướng dẫn V14.")
        if self.model:
            try:
                tagger = LocalTagger()
            except Exception:
                notes.append("CLIP chưa dùng được.")
        entries, failures, errors = [], [], []
        eye_errors = 0
        try:
            for index, (key, name, path, old) in enumerate(self.photos, 1):
                try:
                    result = analyze(path)
                    pic = open_rgb(path)
                    fp = fingerprint(path, pic)
                except Exception as exc:
                    errors.append(f"{name}: {exc}")
                    previous = decode_result(old)
                    if previous and all(k in previous for k in ("sharp","light","focus","lighting")):
                        for k in ("exact_group","exact_count","similar_group","similar_count","near_duplicate","preferred_photo"):
                            previous.pop(k, None)
                        previous.update(screening_error=True, eye_status="unknown", eyes_checked=0, eyes_closed=0,
                                        suggested_portfolio=False)
                        previous["regions"] = [r for r in previous.get("regions", []) if r[0] != "eyes"]
                        failures.append((key, previous))
                else:
                    result["eye_status"] = "unknown"
                    result["screening_version"] = 14
                    if checker:
                        try:
                            info, regions = checker.check(pic)
                            result.update(info)
                            result["regions"].extend(regions)
                        except Exception:
                            eye_errors += 1
                    if result["eye_status"] == "closed":
                        result["suggested_portfolio"] = False
                    if tagger:
                        try:
                            pic.thumbnail((650, 650))
                            result["tags"], result["style"] = tagger.classify(pic)
                        except Exception:
                            tagger = None
                            notes.append("CLIP gặp lỗi; vẫn lưu kết quả kỹ thuật.")
                    if not result["tags"] and old:
                        previous = decode_result(old)
                        result["tags"] = previous.get("tags", [])
                        result["style"] = previous.get("style", "")
                    entries.append((key, name, result, fp))
                self.signals.progress.emit(index, len(self.photos))
            group_results(entries)
            dao.save_results(self.account, self.album, [(key,r) for key,_,r,_ in entries] + failures)
        except Exception as exc:
            self.signals.finished.emit(f"Chưa lưu được kết quả: {exc}")
            return
        finally:
            if checker:
                try:
                    checker.close()
                except Exception:
                    pass
        if eye_errors:
            notes.append(f"{eye_errors} ảnh chưa kiểm tra được mắt do lỗi mô hình.")
        if errors:
            notes.append("Tệp lỗi đầu tiên: " + errors[0][:200])
        self.signals.finished.emit(f"Đã phân tích {len(entries)} ảnh · Bỏ qua {len(errors)} ảnh. " + " ".join(notes))


try:
    from PIL.Image import DecompressionBombError as ImageTooLarge
except ImportError:
    ImageTooLarge = OSError


class ThumbnailSignals(QObject):
    ready = pyqtSignal(int, object)


class ThumbnailJob(QRunnable):
    def __init__(self, generation, paths, bounds=QSize(240, 192)):
        super().__init__()
        self.generation, self.paths, self.bounds = generation, paths, bounds
        self.signals = ThumbnailSignals()

    def run(self):
        images = [(index, read_scaled(path, self.bounds))
                  for index, path in self.paths if path]
        self.signals.ready.emit(self.generation, images)


class DiagnosticPreview(PhotoPreview):
    LABELS = {
        "blown": ("Nghi cháy sáng", "#ffad38"),
        "dark": ("Vùng quá tối", "#80d7ff"),
        "blur": ("Nghi mờ", "#ffa4ba"),
        "eyes": ("Nghi nhắm mắt", "#ffad38"),
    }

    def __init__(self):
        super().__init__()
        self.regions = []
        self.show_regions = True

    def load(self, path):
        self.image = read_scaled(path, QSize(1800, 1800))
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.image.isNull() or not self.show_regions:
            return
        dpr = self.devicePixelRatioF()
        scale = min(1, self.width() * dpr / self.image.width(),
                    self.height() * dpr / self.image.height()) / dpr
        w, h = round(self.image.width() * scale), round(self.image.height() * scale)
        left, top = (self.width() - w) // 2, (self.height() - h) // 2
        painter = QPainter(self)
        painter.setClipRect(QRect(left, top, w, h))
        for kind, x, y, width, height in self.regions:
            caption, color = self.LABELS[kind]
            if kind == "blur" and width == 1:
                caption = "Nghi mờ toàn ảnh"
            box = QRect(left + round(x*w), top + round(y*h), round(width*w), round(height*h))
            painter.setPen(QPen(QColor(color), 2))
            painter.drawRect(box.adjusted(1, 1, -2, -2))
            label_width = painter.fontMetrics().horizontalAdvance(caption) + 12
            label_y = box.y() + (24 if kind == "blur" else 2)
            label_x = max(left, min(box.x() + 2, left + w - label_width))
            badge = QRect(label_x, label_y, label_width, 20)
            painter.fillRect(badge, QColor(color))
            painter.setPen(QColor("#171717"))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, caption)


class AlbumHover(QStyledItemDelegate):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.index = QModelIndex()
        self.offset = 0.0
        self.motion = QVariantAnimation(self, duration=145)
        self.motion.valueChanged.connect(self.repaint_card)
        view.setMouseTracking(True)
        view.entered.connect(self.hover)
        view.viewport().installEventFilter(self)
        view.model().modelAboutToBeReset.connect(self.reset)

    def reset(self):
        self.motion.stop()
        self.index = QModelIndex()
        self.offset = 0.0

    def hover(self, index):
        if index == self.index:
            return
        if self.index.isValid():
            self.view.viewport().update(self.view.visualRect(self.index))
        self.index = index
        self.offset = 0.0
        self.motion.stop()
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(3.0)
        self.motion.start()

    def repaint_card(self, value):
        self.offset = value
        if self.index.isValid():
            self.view.viewport().update(self.view.visualRect(self.index))

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Leave or (
            event.type() == QEvent.Type.MouseMove and not self.view.indexAt(event.position().toPoint()).isValid()
        ):
            old = self.index
            self.reset()
            if old.isValid():
                self.view.viewport().update(self.view.visualRect(old))
        return False

    def paint(self, painter, option, index):
        painter.save()
        if index == self.index:
            painter.translate(0, -self.offset)
        super().paint(painter, option, index)
        painter.restore()


AI_STYLE = """
QWidget#aiPage, QWidget#aiLibrary, QWidget#aiCards, QWidget#aiDetail {background:#121212;}
QFrame#aiCard {background:#1c1d21;border:1px solid #383a40;border-radius:12px;}
QLabel {background:transparent;}
QLabel#overviewSection {color:#f4f4f4;font-size:17px;}
QLabel#overviewMuted {color:#aeb0ba;}
QPushButton {background:#25262b;border:1px solid #3c3d43;border-radius:8px;padding:7px 10px;}
QPushButton#overviewPrimary {background:#ffb347;color:#17130d;}
QPushButton#overviewPrimary:disabled {background:#554535;color:#bba78d;}
QLineEdit,QComboBox {background:#24252a;border:1px solid #45464c;border-radius:7px;padding:7px;}
QScrollArea {border:none;background:#121212;}
QProgressBar {border:none;background:#34353b;border-radius:4px;text-align:center;color:#eee;}
QProgressBar::chunk {background:#55cfa0;border-radius:4px;}
"""


def decode_result(raw):
    try:
        result = json.loads(raw) if raw else {}
        if not isinstance(result, dict) or not math.isfinite(float(result["quality_score"])):
            return {}
        result["quality_score"] = float(result["quality_score"])
        return result
    except (ValueError, KeyError, TypeError, OverflowError):
        return {}


def make_metrics():
    row = QHBoxLayout()
    row.setSpacing(12)
    values = []
    for name, color, icon in (
        ("Tổng số ảnh", "#ffb347", "image"), ("Đã phân tích", "#82b7f5", "ai"),
        ("Đạt kỹ thuật", "#55cfa0", "file"), ("Cần kiểm tra", "#ff9966", "clock")):
        card = QFrame(objectName="aiCard")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(13, 10, 13, 10)
        glyph = QLabel()
        glyph.setPixmap(line_icon(icon, color).pixmap(25, 25))
        layout.addWidget(glyph)
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(label(name, "overviewMuted"))
        value = label("—", "overviewValue")
        value.setStyleSheet(f"color:{color}; font-size:25px; font-weight:bold;")
        text.addWidget(value)
        values.append(value)
        layout.addLayout(text, 1)
        row.addWidget(card, 1)
    return row, values


def set_metrics(values, counts):
    for widget, count in zip(values, counts):
        widget.setText(str(count) if count is not None else "—")


from xu_ly.phan_quyen import allows

class AnalysisPage(QWidget):
    def __init__(self, account):
        super().__init__()
        self.account = account
        self.admin = allows(account,"analysis")
        self.job = None
        self.export_job = None
        self.rows = []
        self.visible = []
        self.generation = 0
        self.page_size = 24
        self.setObjectName("aiPage")
        self.setStyleSheet(STYLE + AI_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.album_id = None
        self.album_generation = 0
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        library = QWidget(objectName="aiLibrary")
        library_layout = QVBoxLayout(library)
        library_layout.setContentsMargins(0, 0, 0, 0)
        library_layout.setSpacing(12)
        toolbar = QHBoxLayout()
        self.album_search = QLineEdit(placeholderText="Tìm tên album hoặc khách hàng…")
        toolbar.addWidget(self.album_search, 1)
        self.album_filter = QComboBox()
        self.album_filter.addItems(("Tất cả trạng thái", "Chưa phân tích", "Đang phân tích dở", "Đã phân tích", "Chưa có ảnh"))
        toolbar.addWidget(self.album_filter)
        refresh = QPushButton("Làm mới")
        refresh.clicked.connect(self.reload)
        toolbar.addWidget(refresh)
        library_layout.addLayout(toolbar)
        self.library_status = label("Album ảnh", "overviewMuted")
        library_layout.addWidget(self.library_status)
        self.album_scroll = QScrollArea()
        self.album_scroll.setWidgetResizable(True)
        self.album_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.album_panel = QWidget(objectName="aiCards")
        self.album_grid = QGridLayout(self.album_panel)
        self.album_grid.setContentsMargins(0, 0, 4, 0)
        self.album_grid.setSpacing(12)
        self.album_grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.album_scroll.setWidget(self.album_panel)
        library_layout.addWidget(self.album_scroll, 1)
        self.album_records = []
        self.album_stats = {}
        self.library_error = ""
        self.album_search.textChanged.connect(self.render_albums)
        self.album_filter.currentIndexChanged.connect(self.render_albums)
        self.stack.addWidget(library)
        detail = QWidget(objectName="aiDetail")
        self.stack.addWidget(detail)
        layout = QVBoxLayout(detail)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        controls = QHBoxLayout()
        self.back = QPushButton("‹ Tất cả album")
        self.back.clicked.connect(self.reload)
        controls.addWidget(self.back)
        self.album_title = label("", "overviewSection")
        self.album_title.setTextFormat(Qt.TextFormat.PlainText)
        controls.addWidget(self.album_title, 1)
        header = controls
        layout.addLayout(header)
        metrics, self.detail_values = make_metrics()
        layout.addLayout(metrics)
        controls = QHBoxLayout()
        self.search_button = QPushButton("Tìm ảnh trong album")
        self.search_button.clicked.connect(self.search_album)
        controls.addWidget(self.search_button)
        self.filter = QComboBox()
        self.filters = (
            ("Tất cả", lambda r: True),
            ("Nghi mờ", lambda r: "Nghi mờ" in issues(r)),
            ("Ảnh quá tối", lambda r: "Ảnh quá tối" in issues(r)),
            ("Nghi cháy sáng", lambda r: "Nghi cháy sáng" in issues(r)),
            ("Cần kiểm tra lại", lambda r: bool(issues(r))),
            ("Đạt kỹ thuật", lambda r: bool(r) and not issues(r)),
            ("Chưa phân tích", lambda r: not r),
            ("Gợi ý portfolio", lambda r: r.get("suggested_portfolio")),
            ("Có tag AI", lambda r: r.get("tags")),
            ("Trùng tệp", lambda r: r.get("exact_group")),
            ("Gần giống", lambda r: r.get("near_duplicate")),
            ("Nghi nhắm mắt", lambda r: r.get("eye_status") == "closed"),
            ("Chưa kiểm tra mắt", lambda r: bool(r) and r.get("eye_status") not in ("open","closed","no_face")),
        )
        self.filter.addItems([name for name, _ in self.filters])
        self.filter.currentIndexChanged.connect(self.render)
        controls.addWidget(self.filter)
        quick = QHBoxLayout()
        self.quick_buttons = {}
        for index, caption in ((0,"Tất cả"), (5,"Đạt kỹ thuật"), (4,"Cần kiểm tra lại"), (6,"Chưa phân tích")):
            button = QPushButton(caption)
            button.setCheckable(True)
            button.setStyleSheet("QPushButton:checked{background:#3b2c1c;color:#ffca78;border:1px solid #e7a745;}")
            button.clicked.connect(lambda checked, i=index: self.choose_quality(i))
            quick.addWidget(button)
            self.quick_buttons[index] = (button,caption)
        quick.addStretch()
        self.group_filter = QComboBox()
        self.group_filter.addItem("Tất cả nhóm", None)
        self.group_filter.currentIndexChanged.connect(self.render)
        quick.addWidget(self.group_filter)
        layout.addLayout(quick)
        self.model = QCheckBox("Gắn tag bằng CLIP")
        if self.admin:
            controls.addWidget(self.model)
            self.start = QPushButton("Phân tích ảnh", objectName="overviewPrimary")
            self.start.clicked.connect(self.start_analysis)
            controls.addWidget(self.start)
        self.export_button = QPushButton("Xuất ảnh đang lọc")
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export_photos)
        controls.addStretch()
        layout.addLayout(controls)
        self.report_button = QPushButton("Xuất báo cáo CSV")
        self.report_button.clicked.connect(self.export_report)
        header.addWidget(self.report_button)
        header.addWidget(self.export_button)
        self.status = label("", "overviewMuted")
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.hide()
        layout.addWidget(self.progress)
        split = QHBoxLayout()
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setStyleSheet("""QListWidget{background:#17181b;border:1px solid #36373d;border-radius:10px;padding:4px;} QListWidget::item{background:#202126;border:1px solid transparent;border-radius:7px;padding:4px;margin:2px;} QListWidget::item:selected{background:#3c3021;border-color:#ffb347;color:#fff;} QListWidget::item:hover{border-color:#70604b;}""")
        self.grid.setWordWrap(True)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setIconSize(QSize(120, 96))
        self.grid.setGridSize(QSize(165, 174))
        self.grid.currentRowChanged.connect(self.show_photo)
        split.addWidget(self.grid, 1)
        panel = QFrame(objectName="aiCard")
        right = QVBoxLayout(panel)
        right.setContentsMargins(13, 12, 13, 12)
        self.heading = label("Chọn ảnh để xem kết quả.", "overviewSection")
        right.addWidget(self.heading)
        self.preview = DiagnosticPreview()
        self.preview.setMinimumSize(255, 180)
        overlay = QCheckBox("Hiện vùng cảnh báo")
        overlay.setChecked(True)
        overlay.toggled.connect(self.toggle_regions)
        right.addWidget(overlay)
        right.addWidget(self.preview, 1)
        score_row = QHBoxLayout()
        score_row.addWidget(label("Điểm chất lượng", "overviewMuted"))
        score_row.addStretch()
        self.score = label("—", "overviewValue")
        self.score.setStyleSheet("color:#55cfa0;font-size:27px;font-weight:bold;")
        score_row.addWidget(self.score)
        right.addLayout(score_row)
        self.score_bar = QProgressBar()
        self.score_bar.setRange(0,100)
        self.score_bar.setTextVisible(False)
        self.score_bar.setFixedHeight(7)
        right.addWidget(self.score_bar)
        self.sharp_text = label("Chỉ số độ nét: —", "overviewMuted")
        right.addWidget(self.sharp_text)
        self.brightness_text = label("Độ sáng trung bình: —", "overviewMuted")
        right.addWidget(self.brightness_text)
        self.brightness_bar = QProgressBar()
        self.brightness_bar.setRange(0,255)
        self.brightness_bar.setTextVisible(False)
        self.brightness_bar.setFixedHeight(6)
        self.brightness_bar.setStyleSheet("QProgressBar::chunk{background:#82b7f5;border-radius:3px;}")
        right.addWidget(self.brightness_bar)
        self.details = label("", "overviewMuted")
        self.details.setWordWrap(True)
        right.addWidget(self.details)
        if self.admin:
            self.cover = QPushButton("Đặt làm ảnh bìa")
            self.cover.setEnabled(False)
            self.cover.clicked.connect(self.set_cover)
            right.addWidget(self.cover)
        split.addWidget(panel, 1)
        layout.addLayout(split, 1)
        self.more = QPushButton("Tải thêm ảnh")
        self.more.clicked.connect(self.append_page)
        self.more.hide()
        layout.addWidget(self.more)

    def reload(self):
        if self.job is not None:
            return
        self.stack.setCurrentIndex(0)
        self.album_id = None
        self.rows.clear()
        self.visible.clear()
        self.grid.clear()
        self.generation += 1
        self.album_records = []
        self.album_stats = {}
        self.library_error = ""
        try:
            self.album_records = ho_so_studio.album_rows(self.account)
            stats = defaultdict(lambda: [0, 0, 0])
            for album, raw in dao.library_results(self.account):
                result = decode_result(raw)
                if result:
                    stats[album][0] += 1
                    stats[album][2 if issues(result) else 1] += 1
            self.album_stats = dict(stats)
        except ERRORS as exc:
            self.library_error = error_message(exc)
        self.render_albums()

    def album_state(self, row):
        if self.library_error:
            return "Chưa tải được kết quả", "#b5b5bd"
        done = self.album_stats.get(row[0], (0,0,0))[0]
        if not row[4]:
            return "Chưa có ảnh", "#9fa0a7"
        if not done:
            return "Chưa phân tích", "#ffb347"
        if done >= row[4]:
            return "Đã phân tích", "#55cfa0"
        return "Đang phân tích dở", "#82b7f5"

    def render_albums(self, *_):
        self.album_generation += 1
        while self.album_grid.count():
            child = self.album_grid.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        term = self.album_search.text().strip().casefold()
        choice = self.album_filter.currentText()
        albums = [row for row in self.album_records if term in f"{row[1]} {row[2]} {row[0]}".casefold()
                  and (self.album_filter.currentIndex() == 0 or self.album_state(row)[0] == choice)]
        self.library_status.setText(self.library_error or (f"{len(albums)} album" if albums else "Không có album phù hợp."))
        columns = min(3, max(1, self.album_scroll.viewport().width() // 300))
        columns = min(columns, max(1, len(albums)))
        for i in range(3):
            self.album_grid.setColumnStretch(i, 1 if i < columns else 0)
        self.album_images = []
        paths = []
        for index, row in enumerate(albums):
            card = QFrame(objectName="aiCard")
            card.setMinimumWidth(220)
            card.setMaximumWidth(460)
            box = QVBoxLayout(card)
            box.setContentsMargins(11, 11, 11, 11)
            box.setSpacing(8)
            image = label("Chưa có ảnh bìa", "overviewMuted")
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image.setFixedHeight(208)
            image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            image.setStyleSheet("background:#111216;border-radius:7px;")
            box.addWidget(image)
            self.album_images.append(image)
            paths.append((index,row[9]))
            title = label(row[1], "overviewSection")
            title.setMinimumHeight(23)
            box.addWidget(title)
            box.addWidget(label(f"{row[2]} · {row[4]} ảnh", "overviewMuted"))
            state, color = self.album_state(row)
            badge = label(state)
            badge.setStyleSheet(f"color:{color};font-weight:bold;")
            box.addWidget(badge)
            done = self.album_stats.get(row[0], (0,0,0))[0]
            bar = QProgressBar()
            bar.setRange(0,max(1,row[4]))
            bar.setValue(min(row[4],done))
            bar.setTextVisible(False)
            bar.setFixedHeight(7)
            box.addWidget(bar)
            box.addWidget(label(f"{done}/{row[4]} ảnh đã phân tích" if not self.library_error else "Tiến độ chưa tải được", "overviewMuted"))
            action = QPushButton("Phân tích ngay" if self.admin and row[4] and done < row[4] and not self.library_error else "Xem kết quả",
                                 objectName="overviewPrimary" if self.admin and row[4] and done < row[4] and not self.library_error else "")
            action.setEnabled(bool(row[4]))
            action.clicked.connect(lambda checked, r=row: self.open_album(r))
            box.addWidget(action)
            self.album_grid.addWidget(card,index//columns,index%columns)
        self.album_columns = columns
        for start in range(0,len(paths),16):
            job = ThumbnailJob(self.album_generation, paths[start:start+16], QSize(1120,800))
            job.signals.ready.connect(self.apply_covers)
            QThreadPool.globalInstance().start(job)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self,"album_records") and self.stack.currentIndex() == 0:
            columns = min(3,max(1,self.album_scroll.viewport().width()//300),max(1,len(self.album_images)) if hasattr(self,"album_images") else 1)
            if getattr(self,"album_columns",0) != columns and self.album_records:
                self.render_albums()

    def apply_covers(self, generation, images):
        if generation != self.album_generation:
            return
        for index, image in images:
            if index < len(self.album_images) and not image.isNull():
                target = self.album_images[index]
                pixmap = QPixmap.fromImage(image)
                width, height = max(1,target.width())*2, target.height()*2
                # Fill the landscape banner with a dimmed backdrop, keeping the full portrait in front.
                expanded = pixmap.scaled(QSize(width,height), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                cover = QPixmap(width,height)
                cover.fill(QColor("#111216"))
                painter = QPainter(cover)
                painter.drawPixmap((width-expanded.width())//2,(height-expanded.height())//2,expanded)
                painter.fillRect(cover.rect(),QColor(16,17,20,205))
                foreground = pixmap.scaled(QSize(width,height),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                painter.drawPixmap((width-foreground.width())//2,(height-foreground.height())//2,foreground)
                painter.end()
                cover.setDevicePixelRatio(2)
                target.setPixmap(cover)

    def open_album(self, row):
        if self.stack.currentIndex() != 0 or self.job is not None:
            return
        self.album_id = row[0]
        self.album_title.setText(row[1])
        self.filter.blockSignals(True)
        self.filter.setCurrentIndex(0)
        self.filter.blockSignals(False)
        self.stack.setCurrentIndex(1)
        self.load_album()

    def load_album(self):
        album = self.album_id
        self.rows = []
        self.status.setText("" if album is not None else "Chọn một album để tải ảnh và kết quả phân tích.")
        if album is not None:
            try:
                for key, name, path, raw in dao.list_photos(self.account, album):
                    result = decode_result(raw)
                    self.rows.append((key, name, path, raw, result))
            except ERRORS as exc:
                self.status.setText(error_message(exc))
        groups = defaultdict(int)
        for row in self.rows:
            if row[4].get("similar_group"):
                groups[row[4]["similar_group"]] += 1
        self.group_filter.blockSignals(True)
        self.group_filter.clear()
        self.group_filter.addItem("Tất cả nhóm", None)
        for gid, count in sorted(groups.items()):
            if count > 1:
                self.group_filter.addItem(f"Nhóm #{gid} · {count} ảnh", gid)
        self.group_filter.blockSignals(False)
        self.update_start()
        self.search_button.setEnabled(bool(self.rows))
        self.report_button.setEnabled(bool(self.rows))
        done = [row[4] for row in self.rows if row[4]]
        flagged = sum(bool(issues(r)) for r in done)
        set_metrics(self.detail_values,(len(self.rows),len(done),len(done)-flagged,flagged))
        self.render()

    def choose_quality(self, index):
        if self.filter.currentIndex() == index:
            self.render()
        else:
            self.filter.setCurrentIndex(index)

    def render(self):
        index = self.filter.currentIndex()
        self.generation += 1
        self.grid.clear()
        for position, (name, matches) in enumerate(self.filters):
            count = sum(bool(matches(row[4])) for row in self.rows)
            self.filter.setItemText(position, f"{name} · {count}")
            if position in self.quick_buttons:
                button,caption = self.quick_buttons[position]
                button.setText(f"{caption} · {count}")
                button.setChecked(index == position)
        _, matches = self.filters[index]
        group = self.group_filter.currentData()
        self.visible = [row for row in self.rows if matches(row[4]) and
                        (group is None or row[4].get("similar_group") == group)]
        if index in (9,10) or group is not None:
            field = "exact_group" if index == 9 else "similar_group"
            self.visible.sort(key=lambda row: (row[4].get(field,0), -row[4].get("quality_score",0)))
        if index == 7:
            self.visible.sort(key=lambda row: row[4]["quality_score"], reverse=True)
        self.export_button.setEnabled(bool(self.visible) and self.export_job is None)
        self.append_page()
        if self.visible:
            self.grid.setCurrentRow(0)
        else:
            self.show_photo(-1)

    def append_page(self):
        first = self.grid.count()
        paths = []
        for index, (_, name, path, _, r) in enumerate(self.visible[first:first + self.page_size], first):
            score = f'{r["quality_score"]:.0f}/100' if r else "Chưa chấm"
            flags = issues(r)
            diagnosis = ", ".join(flags) if flags else ("Đạt kỹ thuật" if r else "")
            group = f" · Nhóm #{r['similar_group']}" if r.get("similar_group") else ""
            item = QListWidgetItem(f"{name}\n{score}\n{diagnosis}{group}")
            item.setToolTip(f"{name} · {score} · {diagnosis}")
            item.setSizeHint(QSize(150, 166))
            self.grid.addItem(item)
            paths.append((index, path))
        remaining = len(self.visible) - self.grid.count()
        self.more.setText(f"Tải thêm ảnh · Còn {remaining}")
        self.more.setVisible(remaining > 0)
        if paths:
            job = ThumbnailJob(self.generation, paths)
            job.signals.ready.connect(self.apply_thumbnails)
            QThreadPool.globalInstance().start(job)

    def apply_thumbnails(self, generation, images):
        if generation != self.generation:
            return
        for index, image in images:
            item = self.grid.item(index)
            if item is not None and not image.isNull():
                pixmap = QPixmap.fromImage(image)
                pixmap.setDevicePixelRatio(2)
                item.setIcon(QIcon(pixmap))

    def toggle_regions(self, checked):
        self.preview.show_regions = checked
        self.preview.update()

    def search_album(self):
        entries = [(name, path) for _, name, path, _, _ in self.rows if path]
        SearchDialog(self, entries, "Tìm ảnh trong album đang mở").exec()

    def show_photo(self, index):
        if self.admin:
            self.cover.setEnabled(0 <= index < len(self.visible))
        if not 0 <= index < len(self.visible):
            self.preview.image = type(self.preview.image)()
            self.preview.update()
            self.heading.setText("Chọn ảnh để xem kết quả." if self.visible else
                                 "Chưa có ảnh để hiển thị.")
            self.details.clear()
            self.score.setText("—")
            self.score_bar.setValue(0)
            self.sharp_text.setText("Chỉ số độ nét: —")
            self.brightness_text.setText("Độ sáng trung bình: —")
            self.brightness_bar.setValue(0)
            return
        _, name, path, _, r = self.visible[index]
        self.preview.regions = r.get("regions", [])
        if path:
            self.preview.load(path)
        else:
            self.preview.image = type(self.preview.image)()
            self.preview.update()
        if not r:
            self.heading.setText(name)
            self.details.setText("Chưa phân tích")
            self.score.setText("—")
            self.score_bar.setValue(0)
            self.sharp_text.setText("Chỉ số độ nét: —")
            self.brightness_text.setText("Độ sáng trung bình: —")
            self.brightness_bar.setValue(0)
            return
        self.heading.setText(name)
        self.score.setText(f'{r["quality_score"]:.0f}/100')
        self.score_bar.setValue(round(max(0,min(100,r["quality_score"]))))
        flags = issues(r)
        diagnosis = ", ".join(flags) if flags else "Đạt kỹ thuật"
        color = "#ffad3d" if flags else "#55cfa0"
        self.score.setStyleSheet(f"color:{color};font-size:27px;font-weight:bold;")
        self.details.setStyleSheet(f"font-size: 13px; color: {color}; padding: 3px 0;")
        self.sharp_text.setText(f'Chỉ số độ nét: {r["sharp"]:g}  ·  ngưỡng nghi mờ < 85' if "sharp" in r else "Chỉ số độ nét: —")
        brightness = r.get("mean_brightness")
        self.brightness_text.setText(f"Độ sáng trung bình: {brightness:g}/255" if brightness is not None else "Độ sáng trung bình: —")
        self.brightness_bar.setValue(round(max(0,min(255,brightness))) if brightness is not None else 0)
        measurement = ""
        if "highlight_pct" in r and "shadow_pct" in r:
            measurement = f'Vùng gần trắng {r["highlight_pct"]:g}% · Vùng gần đen {r["shadow_pct"]:g}%' 
        tags = ", ".join(r.get("tags", []))
        style = r.get("style")
        lines = [diagnosis, measurement, eye_label(r)]
        if r.get("exact_group"):
            lines.append(f"Trùng tệp #{r['exact_group']} · {r['exact_count']} ảnh")
        if r.get("similar_group"):
            lines.append(f"Nhóm #{r['similar_group']} · {r['similar_count']} ảnh · Gợi ý giữ: {r['preferred_photo']}")
        if r.get("screening_error"):
            lines.append("Kết quả kỹ thuật cũ; không đọc được tệp trong lần phân tích mới.")
        if flags and "regions" not in r:
            lines.append("Phân tích lại để hiện vùng cảnh báo.")
        if tags or style:
            lines.append(" · ".join(part for part in (tags, style) if part))
        self.details.setText("\n".join(line for line in lines if line))

    def export_photos(self):
        if not self.visible or self.export_job is not None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu ảnh đã lọc")
        if not folder:
            return
        self.export_job = ExportJob(folder, self.visible.copy())
        self.export_job.signals.exported.connect(self.finish_export)
        self.export_button.setText("Đang xuất ảnh…")
        self.export_button.setEnabled(False)
        QThreadPool.globalInstance().start(self.export_job)

    def finish_export(self, copied, message):
        self.export_job = None
        self.export_button.setText("Xuất ảnh đang lọc")
        self.export_button.setEnabled(bool(self.visible))
        if copied:
            self.status.setText(message)
            show_toast(self, f"Đã xuất {copied} ảnh")
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Xuất ảnh")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(message)
        dialog.exec()

    def export_report(self):
        if not self.rows:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Xuất báo cáo phân tích", "bao_cao_phan_tich.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            def literal(value):
                text = str(value or "")
                return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text
            with open(path,"w",encoding="utf-8-sig",newline="") as file:
                writer = csv.writer(file)
                writer.writerow(("Tên ảnh","Điểm chất lượng /100","Chỉ số nét","Ánh sáng","Kết quả","Tag","Kiểm tra mắt","Nhóm trùng tệp","Nhóm ảnh giống","Gợi ý giữ"))
                for _,name,_,_,r in self.rows:
                    writer.writerow((literal(name),r.get("quality_score",""),r.get("sharp",""),r.get("lighting",""),
                        ", ".join(issues(r)) or ("Đạt kỹ thuật" if r else "Chưa phân tích"),literal(", ".join(r.get("tags",[]))),eye_label(r) if r else "",r.get("exact_group",""),r.get("similar_group",""),literal(r.get("preferred_photo",""))))
        except (OSError,ValueError) as exc:
            self.status.setText(error_message(exc))
        else:
            self.status.setText("Đã xuất báo cáo CSV.")

    def update_start(self, *_):
        if not self.admin or not hasattr(self,"start"):
            return
        count = len(self.rows)
        self.start.setText(f"Quét album · {count} ảnh" if count else "Chưa có ảnh")
        self.start.setEnabled(bool(count) and self.job is None)

    def start_analysis(self):
        if not self.admin or not self.rows or self.job is not None:
            return
        photos = [r[:4] for r in self.rows]
        if not photos:
            return
        self.start.setEnabled(False)
        self.back.setEnabled(False)
        self.model.setEnabled(False)
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.status.setText("Đang phân tích toàn bộ album để đối chiếu ảnh trùng/gần giống…")
        self.job = AnalysisJob(self.account, self.album_id, photos, self.model.isChecked())
        self.job.signals.progress.connect(self.update_progress)
        self.job.signals.finished.connect(self.finish)
        QThreadPool.globalInstance().start(self.job)

    def update_progress(self, current, total):
        self.progress.setRange(0, total)
        self.progress.setValue(current)
        self.status.setText(f"Đã xử lý {current}/{total} ảnh" if current < total
                            else f"Đã xử lý {total}/{total} ảnh · Đang lưu kết quả…")

    def finish(self, message):
        self.job = None
        self.back.setEnabled(True)
        self.model.setEnabled(True)
        self.progress.hide()
        self.load_album()
        self.status.setText(message)

    def set_cover(self):
        index = self.grid.currentRow()
        if not self.admin or index < 0:
            return
        try:
            ho_so_studio.set_cover(self.account, self.album_id, self.visible[index][2])
        except ERRORS as exc:
            self.status.setText(error_message(exc))
        else:
            self.status.setText("Đã cập nhật ảnh bìa album.")
