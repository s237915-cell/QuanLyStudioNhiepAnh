import json
from pathlib import Path
from threading import Event

from PyQt6.QtCore import QDate, QRect, QObject, QRunnable, QSize, QThreadPool, Qt, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QDesktopServices, QIcon, QImage, QImageReader, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog, QFormLayout, QFrame,
    QGridLayout, QHBoxLayout, QLineEdit, QLabel, QProgressBar, QRadioButton, QButtonGroup, QTextBrowser, QListView, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from giao_dien.anh_bia import CARD_STYLE, metrics, tile
from giao_dien.goi_chup import PACKAGE_STYLE, format_price, parse_price
from giao_dien.mau_hop_dong import ContractFields, contract_html, preview_contract, print_contract
from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import STYLE, label, populate, table, line_icon
from xu_ly import ho_so_studio as dao
from xu_ly.drive_import import download_photos, ProgressiveImport


def date_text(value):
    return value.strftime("%d/%m/%Y") if value else "—"


from xu_ly.phan_quyen import allows

class RecordPage(QWidget):
    def __init__(self, actor, headers, filters, action, finance=False, permission=None, create_permission=None):
        super().__init__()
        self.actor = actor
        self.admin = actor.get("Quyen") == "Admin"
        self.allowed = allows(actor,permission) if permission else self.admin or not finance
        self.can_create = allows(actor,create_permission) if create_permission else self.admin
        self.records, self.filtered = [], []
        self.error = ""
        self.setStyleSheet(STYLE + PACKAGE_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if not self.allowed:
            layout.addWidget(label("Trang này dành cho Admin.", "overviewMuted"))
            layout.addStretch()
            return
        toolbar = QFrame(objectName="overviewHero")
        bar = QHBoxLayout(toolbar)
        self.toolbar = bar
        self.search = QLineEdit(placeholderText="Tìm theo mã hoặc tên khách hàng…")
        bar.addWidget(self.search, 1)
        self.filter = QComboBox()
        self.filter.addItems(filters)
        bar.addWidget(self.filter)
        refresh = QPushButton("Làm mới")
        refresh.clicked.connect(self.reload)
        bar.addWidget(refresh)
        if self.can_create:
            self.action = QPushButton(action, objectName="overviewPrimary")
            self.action.clicked.connect(self.create)
            bar.addWidget(self.action)
        layout.addWidget(toolbar)
        self.feedback = label("", "overviewMuted")
        layout.addWidget(self.feedback)
        content = QHBoxLayout()
        self.content = content
        self.listing = table(headers)
        content.addWidget(self.listing, 3)
        card = QFrame(objectName="overviewCard")
        card.setMinimumWidth(255)
        self.detail_card = card
        self.side = QVBoxLayout(card)
        self.side.setContentsMargins(15, 15, 15, 15)
        self.side.addWidget(label("Chi tiết", "overviewSection"))
        self.detail = label("")
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.side.addWidget(self.detail)
        self.side.addStretch()
        content.addWidget(card, 1)
        layout.addLayout(content, 1)
        self.search.textChanged.connect(lambda: self.render())
        self.filter.currentIndexChanged.connect(lambda: self.render())
        self.listing.itemSelectionChanged.connect(self.show_details)

    def reload(self):
        if not self.allowed:
            return
        try:
            self.records = self.load(self.actor)
        except ERRORS as exc:
            self.records = []
            self.error = error_message(exc)
        else:
            self.error = ""
        if self.can_create:
            self.action.setEnabled(not self.error)
        self.render()

    def render(self):
        selected = getattr(self, "selected_row", None)
        term = self.search.text().strip().casefold()
        category = self.filter.currentText()
        self.filtered = [
            row for row in self.records if (self.filter.currentIndex() == 0 or self.matches(row, category))
            and any(term in str(value or "").casefold() for value in self.search_values(row))
        ]
        self.listing.blockSignals(True)
        try:
            self.listing.clearSelection()
            self.listing.setCurrentCell(-1, -1)
            populate(self.listing, [self.cells(row) for row in self.filtered])
            for i, row in enumerate(self.filtered):
                if selected and row[0] == selected[0]:
                    self.listing.selectRow(i)
        finally:
            self.listing.blockSignals(False)
        self.feedback.setText(self.error or (self.summary() if self.filtered else "Không có dữ liệu phù hợp."))
        self.show_details()

    def search_values(self, row):
        return row[:4]

    def summary(self):
        return f"{len(self.filtered)} kết quả"

    def selected(self):
        index = self.listing.currentRow()
        return self.filtered[index] if 0 <= index < len(self.filtered) else None

    def show_details(self):
        row = self.selected()
        self.selected_row = row
        self.detail.setText(self.details(row) if row else "Chọn một dòng để xem thông tin.")
        for button in getattr(self, "selection_buttons", ()):
            button.setEnabled(row is not None)

    def dialog(self, title, form, submit, *, parent=None):
        dialog = QDialog(parent or self, objectName="overviewDialog")
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(480)
        dialog.setStyleSheet(STYLE + PACKAGE_STYLE)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label(title, "overviewSection"))
        fields = QFormLayout()
        for name, field in form:
            fields.addRow(name, field)
        layout.addLayout(fields)
        feedback = label("", "overviewMuted")
        layout.addWidget(feedback)
        result = None
        actions = QHBoxLayout()
        actions.addStretch()
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.reject)
        save = QPushButton("Lưu", objectName="overviewPrimary")
        actions.addWidget(close)
        actions.addWidget(save)
        layout.addLayout(actions)

        def save_record():
            nonlocal result
            try:
                result = submit()
            except ERRORS as exc:
                feedback.setText(error_message(exc))
            else:
                dialog.accept()

        save.clicked.connect(save_record)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload()
            return result
        return None

    def selection_action(self, title, handler):
        button = QPushButton(title)
        button.setEnabled(False)
        button.clicked.connect(handler)
        self.side.addWidget(button)
        self.selection_buttons = [*getattr(self, "selection_buttons", ()), button]


class ContractPage(RecordPage):
    load = staticmethod(dao.contract_rows)

    def __init__(self, actor):
        super().__init__(actor, ("Số hợp đồng", "Khách hàng", "Trạng thái"),
                         ("Tất cả trạng thái", *dao.CONTRACT_STATES), "+ Tạo hợp đồng", finance=True, permission="contracts", create_permission="contracts")
        if self.allowed:
            self.setStyleSheet(self.styleSheet()+CARD_STYLE)
            template_button=QPushButton("Mẫu studio")
            template_button.clicked.connect(self.open_template)
            if self.admin: self.toolbar.insertWidget(self.toolbar.count()-1,template_button)
            else: template_button.hide()
            self.metrics = metrics(self.layout(), (("Tổng hợp đồng","file"),("Chờ ký","clock"),
                                                   ("Đã ký","file"),("Công nợ đã ký","wallet")))
            item = self.layout().takeAt(self.layout().count()-1)
            self.layout().insertLayout(0,item.layout())
            self.content.setStretch(0,5)
            self.content.setStretch(1,6)
            self.side.removeItem(self.side.itemAt(self.side.count()-1))
            self.detail_card.setMinimumWidth(330)
            self.balance = label("","catalogPrice")
            self.side.addWidget(self.balance)
            self.progress = QProgressBar()
            self.progress.setRange(0,100)
            self.progress.setStyleSheet("QProgressBar {background:#292a2d;color:#fff;border:1px solid #444;border-radius:5px;text-align:center;} QProgressBar::chunk {background:#e7a431;border-radius:4px;}")
            payment_label=label("Tiến độ thanh toán","overviewMuted")
            self.side.addWidget(payment_label)
            payment_label.setVisible(self.admin)
            self.progress.setVisible(self.admin)
            self.side.addWidget(self.progress)
            actions = QGridLayout()
            self.selection_buttons = []
            for i,(title,handler) in enumerate((("Xem / In",self.preview_saved),("Xuất PDF",self.export_pdf),
                    ("Sửa hợp đồng",lambda:self.edit(self.selected())),("Ghi nhận thanh toán",self.pay_selected))):
                button=QPushButton(title)
                button.clicked.connect(handler)
                button.setEnabled(False)
                self.selection_buttons.append(button)
                actions.addWidget(button,i//2,i%2)
                if i==3 and not self.admin: button.hide()
            self.side.addLayout(actions)
            self.document_preview = QTextBrowser()
            self.document_preview.setStyleSheet("background:white;color:#181818;border-radius:8px;")
            self.side.addWidget(self.document_preview,1)

    def render(self):
        super().render()
        counts=(len(self.records),sum(r[6]=="Chưa ký" for r in self.records),
                sum(r[6]=="Đã ký" for r in self.records),
                format_price(sum(max(0,r[4]-r[5]) for r in self.records if r[6]=="Đã ký")))
        for v,count in zip(self.metrics,counts):
            v.setText("—" if self.error else str(count))
        if not self.admin: self.metrics[-1].parentWidget().hide()
        if self.filtered and self.selected() is None:
            self.listing.selectRow(0)

    def show_details(self):
        super().show_details()
        if not hasattr(self,"document_preview"):
            return
        row=self.selected()
        self.document_preview.clear()
        self.balance.clear()
        self.progress.setValue(0)
        if not row:
            return
        paid, total = row[5], row[4]
        due=max(0,total-paid)
        balance_name="Còn phải thu" if row[6]=="Đã ký" else "Còn phải thu nếu ký" if row[6]=="Chưa ký" else "Đã hủy"
        self.balance.setText(f"{format_price(total)}  ·  Đã thu {format_price(paid)}\n{balance_name}"+
                             (f" {format_price(due)}" if row[6]!="Đã hủy" else ""))
        if not self.admin: self.balance.setText(f"Giá trị hợp đồng: {format_price(total)}")
        self.progress.setValue(min(100,int(100*paid/total)) if total>0 else 0)
        self.selection_buttons[-1].setEnabled(self.admin and row[6]=="Đã ký" and due>0)
        self.selection_buttons[-2].setEnabled(self.admin or row[6]=="Chưa ký")
        try:
            self.document_preview.setHtml(contract_html(row[1] or f"#{row[0]}",row[7],total,row[8] or "",
                                                       row[6] or "Chưa ký",self.document_values(row)))
        except ERRORS:
            self.document_preview.setPlainText("Chưa tải được nội dung hợp đồng. Bấm Làm mới để thử lại.")

    def export_pdf(self):
        row=self.selected()
        if not row:
            return
        try:
            html=contract_html(row[1] or f"#{row[0]}",row[7],row[4],row[8] or "",
                               row[6] or "Chưa ký",self.document_values(row))
            viewer=QTextBrowser()
            viewer.setHtml(html)
            print_contract(self,viewer,True)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))

    def pay_selected(self):
        row=self.selected()
        if not self.admin or not row or row[6]!="Đã ký" or row[4]<=row[5]:
            return
        lookup = getattr(self.window(),"trang_theo_ten",None)
        if callable(lookup):
            _,page=lookup("Thanh toán")
            page.create(booking_id=row[9],contract_id=row[0],dialog_parent=self)
            self.reload()

    @staticmethod
    def matches(row, choice):
        return row[6] == choice

    @staticmethod
    def cells(row):
        return row[1] or f"#{row[0]}", row[2], row[6]

    @staticmethod
    def details(row):
        return (f"{row[1] or f'#{row[0]}'} · {row[2]}\nLịch chụp #{row[9]} · {row[3]}\n"
                f"Ngày ký: {date_text(row[7])} · {row[6]}")

    def document_values(self, row):
        raw = dao.contract_document(self.actor,row[0])
        if raw:
            values=json.loads(raw)
            if not isinstance(values,dict):
                raise ValueError("Nội dung hợp đồng không hợp lệ.")
            return values
        # Older documents without a stored snapshot cannot safely be reconstructed from today's prices.
        return {"studio":"TRIQUANG PHOTOGRAPHY","_missing_snapshot":True}

    def open_template(self):
        from giao_dien.tao_hop_dong import template_dialog
        template_dialog(self,self.actor)

    def preview_saved(self):
        row = self.selected()
        if row is None:
            return
        try:
            values = self.document_values(row)
            html = contract_html(row[1] or f"#{row[0]}", row[7], row[4], row[8] or "",
                                 row[6] or "Chưa ký", values)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
        else:
            preview_contract(self, html)

    def create(self):
        self.edit()

    def edit(self,row=None):
        if not self.allowed or (row and not self.admin and row[6]!="Chưa ký"):
            return
        from giao_dien.tao_hop_dong import ContractWizard
        try:
            dialog=ContractWizard(self,self.actor,row)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self.reload()


class PaymentPage(RecordPage):
    load = staticmethod(dao.payments)
    METHODS = ("Tiền mặt", "Chuyển khoản", "Thẻ", "Khác")
    CATEGORIES = ("Tiền đặt cọc", "Thanh toán còn lại", "Phí dịch vụ phát sinh", "Khoản thu khác")

    def __init__(self, actor):
        super().__init__(actor, ("Mã thu", "Hợp đồng / Lịch chụp", "Khách", "Ngày thu", "Số tiền", "Phương thức"),
                         ("Tất cả phương thức", *self.METHODS), "+ Ghi nhận khoản thu", finance=True)

    def matches(self, row, choice):
        return row[5] == choice or (choice == "Khác" and row[5] not in self.METHODS)

    @staticmethod
    def cells(row):
        return f"#{row[0]}", row[1] or "Thu trực tiếp", row[2], date_text(row[3]), format_price(row[4]), row[5]

    def summary(self):
        return f"{len(self.filtered)} khoản thu · Tổng {format_price(sum(row[4] for row in self.filtered))}"

    @staticmethod
    def details(row):
        return (f"Khoản thu #{row[0]} · {format_price(row[4])}\\n{row[2]} · {row[1] or 'Không có hợp đồng'}\\n"
                f"{date_text(row[3])} · {row[5] or '—'}\\n\\n{row[6] or 'Chưa có ghi chú.'}")

    def create(self, *, booking_id=None, dialog_parent=None, contract_id=None):
        if not self.admin:
            return None
        try:
            targets = dao.payment_targets(self.actor)
            contracts = [r for r in dao.contract_rows(self.actor)
                         if r[6] == "Đã ký" and r[4] > r[5]]
        except ERRORS as exc:
            if dialog_parent is not None:
                QMessageBox.warning(dialog_parent, "Thanh toán", error_message(exc))
            else:
                self.feedback.setText(error_message(exc))
            return

        target = QComboBox()
        target.addItem("Chọn lịch chụp hoặc khách hàng…", None)
        for kind, booking_key, customer_key, display in targets:
            if booking_id is not None and booking_key != booking_id:
                continue
            target.addItem(display, (booking_key, customer_key))

        if booking_id is not None:
            if target.count() < 2:
                QMessageBox.information(dialog_parent or self, "Thanh toán",
                                        "Lịch này hiện không nhận khoản thu.")
                return
            target.setCurrentIndex(1)
            target.setEnabled(False)

        contract = QComboBox()
        contract.addItem("Không gắn hợp đồng", None)
        for row in contracts:
            if booking_id is not None and row[9] != booking_id:
                continue
            contract.addItem(
                f"{row[1] or f'#{row[0]}'} · {row[2]} · còn {format_price(row[4] - row[5])}",
                row[0]
            )

        def match_contract(*_):
            key=contract.currentData()
            selected=next((r for r in contracts if r[0]==key),None)
            if selected:
                for i in range(1,target.count()):
                    data=target.itemData(i)
                    if data and data[0]==selected[9]:
                        target.setCurrentIndex(i);break
                else:
                    target.setCurrentIndex(0)
            target.setEnabled(key is None and booking_id is None)
        contract.currentIndexChanged.connect(match_contract)

        def match_target(*_):
            selected=target.currentData()
            if contract.currentData() is not None or not selected or selected[0] is None:
                return
            matches=[r for r in contracts if r[9]==selected[0]]
            if len(matches)==1:
                index=contract.findData(matches[0][0])
                if index>=0:
                    contract.setCurrentIndex(index)
        target.currentIndexChanged.connect(match_target)
        if contract_id is not None:
            index=contract.findData(contract_id)
            if index < 0:
                QMessageBox.warning(dialog_parent or self,"Thanh toán","Hợp đồng không còn đủ điều kiện ghi nhận khoản thu.")
                return
            contract.setCurrentIndex(index)
            contract.setEnabled(False)
        elif booking_id is not None and contract.count()==2:
            # Prefer the unique outstanding signed contract for this booking.
            contract.setCurrentIndex(1)
        contract.setToolTip("Khoản thu chỉ giảm công nợ khi được gắn vào hợp đồng đã ký.")
        category = QComboBox()
        category.addItems(self.CATEGORIES)
        amount = QLineEdit(placeholderText="Nhập số tiền thực thu", maxLength=25)
        method = QComboBox()
        method.addItems(self.METHODS)
        note = QLineEdit(maxLength=200, placeholderText="Mã giao dịch hoặc ghi chú (không bắt buộc)")

        def submit():
            selected = target.currentData()
            booking_key, customer_key = selected if selected else (None, None)
            if contract.currentData() is None and booking_key is not None and any(r[9]==booking_key for r in contracts):
                if QMessageBox.question(dialog_parent or self,"Khoản thu ngoài hợp đồng",
                    "Lịch này có hợp đồng đã ký còn phải thu. Khoản thu không gắn hợp đồng sẽ không giảm công nợ. Tiếp tục?") != QMessageBox.StandardButton.Yes:
                    raise ValueError("Chọn hợp đồng trước khi lưu.")
            dao.record_payment(
                self.actor, contract.currentData(), booking_key, customer_key,
                parse_price(amount.text()), method.currentText(), note.text(), category.currentText()
            )
            return True

        return self.dialog("Ghi nhận khoản thu", (
            ("Khách hàng / Lịch chụp", target),
            ("Hợp đồng (không bắt buộc)", contract),
            ("Loại khoản thu", category),
            ("Số tiền (₫)", amount),
            ("Phương thức", method),
            ("Ghi chú", note),
        ), submit, parent=dialog_parent)


class ImportSignals(QObject):
    progress = pyqtSignal(int)
    phase = pyqtSignal(str)
    saved = pyqtSignal(int, int)
    finished = pyqtSignal(int, int, int, str)


from ai.anh_raw import RAW_EXTENSIONS, preview_path

PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"} | RAW_EXTENSIONS
PHOTO_FILTER = "Ảnh JPEG/RAW (" + " ".join("*"+ext for ext in sorted(PHOTO_EXTENSIONS | {x.upper() for x in RAW_EXTENSIONS})) + ")"

class LocalImport(QRunnable):
    def __init__(self, actor, album, paths, folder=None):
        super().__init__()
        self.actor, self.album = actor, album
        self.paths, self.folder = paths, folder
        self.signals = ImportSignals()

    def run(self):
        try:
            candidates = self.paths if self.folder is None else sorted(
                p for p in Path(self.folder).rglob("*")
                if p.is_file() and p.suffix.lower() in PHOTO_EXTENSIONS)
            files, seen, skipped = [], set(), 0
            first_error = None
            for candidate in candidates:
                try:
                    path = str(Path(candidate).resolve())
                    if path in seen:
                        continue
                    seen.add(path)
                    info = Path(path)
                    reader = QImageReader(preview_path(path))
                    if not reader.canRead() or len(path) > 1000 or len(info.name) > 255:
                        skipped += 1
                        continue
                    files.append((info.name, path, (info.suffix.lower()[1:] if info.suffix.lower() in RAW_EXTENSIONS else bytes(reader.format()).decode("ascii")), info.stat().st_size))
                    self.signals.progress.emit(len(files))
                except (OSError, ValueError) as exc:
                    first_error = first_error or exc
                    skipped += 1
            if not files:
                raise first_error or ValueError("Không có ảnh hợp lệ trong lựa chọn.")
            count = dao.add_photos(self.actor, self.album, files)
        except ERRORS + (OSError,) as exc:
            self.signals.finished.emit(0, 0, 0, error_message(exc))
        else:
            self.signals.finished.emit(count, len(files) - count, skipped, "")


class DriveImport(QRunnable):
    def __init__(self, actor, album):
        super().__init__()
        self.actor, self.album = actor, album
        self.signals = ImportSignals()

    def run(self):
        state = None
        skipped = 0
        message = ""
        try:
            self.signals.phase.emit("Đang kết nối Google Drive và đọc danh sách ảnh…")
            link = dao.album_drive_for_import(self.actor, self.album)
            def validate(file):
                return QImageReader(preview_path(file[1])).canRead()
            state = ProgressiveImport(
                validate,
                lambda files: dao.add_photos(self.actor, self.album, files, expected_link=link),
                self.signals.saved.emit,
            )
            def skipped_file(reason):
                nonlocal skipped
                skipped += 1
                state.issue(reason)
                self.signals.phase.emit("Đang tiếp tục nhập · " + reason)
            def activity(name, received, total):
                size = f"{received / 1048576:.1f} MB"
                if total is not None:
                    size += f" / {total / 1048576:.1f} MB"
                self.signals.phase.emit(f"Đang tải {name} · {size}")
            _, skipped = download_photos(self.album, link, self.signals.progress.emit,
                                         on_file=state.accept, on_error=skipped_file, on_activity=activity,
                                         on_idle=state.flush_due)
            state.flush()
            if not state.added + state.existing:
                raise ValueError(state.first_issue or "Không tìm thấy ảnh tải được. Kiểm tra quyền tải, định dạng ảnh và link thư mục chứa ảnh trực tiếp.")
            if state.first_issue:
                message = "Lưu ý: " + state.first_issue
        except ERRORS + (OSError,) as exc:
            message = "Nhập chưa hoàn tất: " + error_message(exc)
        except Exception:
            # A worker failure must always unlock the UI. Keep diagnostics local.
            import traceback
            traceback.print_exc()
            message = "Nhập chưa hoàn tất: lỗi không dự kiến. Kiểm tra cửa sổ Run của PyCharm."
        finally:
            self.signals.finished.emit(state.added if state else 0, state.existing if state else 0,
                                       skipped + (state.invalid if state else 0), message)


def thumbnail(path, width, height, dpr=1):
    try:
        reader = QImageReader(preview_path(path))
    except (OSError, ValueError):
        return QPixmap()
    reader.setAutoTransform(True)
    size = reader.size()
    bound = QSize(round(width * dpr), round(height * dpr))
    if size.isValid():
        reader.setScaledSize(size.scaled(bound, Qt.AspectRatioMode.KeepAspectRatio))
    pixmap = QPixmap.fromImage(reader.read())
    if not pixmap.isNull():
        pixmap = pixmap.scaled(bound, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pixmap.setDevicePixelRatio(dpr)
    return pixmap


class PhotoPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.image = QImage()
        self.setMinimumSize(410, 330)
        self.setStyleSheet("background: #101010;")

    def load(self, path):
        from giao_dien.tim_anh import read_scaled
        self.image = read_scaled(path, QSize(2400, 2400))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if self.image.isNull():
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Chưa có ảnh để xem.")
            return
        scale = min(1, self.width() * self.devicePixelRatioF() / self.image.width(),
                    self.height() * self.devicePixelRatioF() / self.image.height())
        w = round(self.image.width() * scale / self.devicePixelRatioF())
        h = round(self.image.height() * scale / self.devicePixelRatioF())
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h), self.image)


class GallerySignals(QObject):
    image = pyqtSignal(int, object)
    done = pyqtSignal()


class GalleryImages(QRunnable):
    """Decode QImages off the GUI thread; never construct QPixmaps here."""
    def __init__(self, entries, bound, cancel):
        super().__init__()
        self.entries, self.bound, self.cancel = entries, bound, cancel
        self.signals = GallerySignals()

    def run(self):
        try:
            from giao_dien.tim_anh import read_scaled
            for index, path in self.entries:
                if self.cancel.is_set():
                    break
                try:
                    image = read_scaled(path, self.bound)
                except (OSError, ValueError):
                    image = QImage()
                self.signals.image.emit(index, image)
        finally:
            self.signals.done.emit()


class GalleryLoader(QObject):
    PAGE_SIZE = 36

    def __init__(self, dialog, names, photos, preview, more, dpr):
        super().__init__(dialog)
        self.names, self.photos, self.preview, self.more = names, photos, preview, more
        self.dpr, self.cancel = dpr, Event()
        self.requested = self.running = -1
        self.thumb_job = self.preview_job = None
        names.currentRowChanged.connect(self.select)
        more.clicked.connect(self.load_more)
        dialog.finished.connect(self.stop)

    @pyqtSlot()
    def load_more(self):
        if self.cancel.is_set() or self.thumb_job is not None:
            return
        start = self.names.count()
        end = min(self.PAGE_SIZE if start < self.PAGE_SIZE else start + self.PAGE_SIZE, len(self.photos))
        if start == end:
            self.more.hide()
            return
        entries = []
        for index in range(start, end):
            name, path = self.photos[index]
            item = QListWidgetItem(name)
            item.setToolTip(name)
            self.names.addItem(item)
            entries.append((index, path))
        self.more.setEnabled(False)
        self.more.setText("Đang tải ảnh xem trước…")
        self.thumb_job = GalleryImages(entries, QSize(round(110*self.dpr), round(92*self.dpr)), self.cancel)
        self.thumb_job.signals.image.connect(self.show_thumb)
        self.thumb_job.signals.done.connect(self.thumbs_done)
        QThreadPool.globalInstance().start(self.thumb_job)
        if self.names.currentRow() < 0 and self.names.count():
            self.names.setCurrentRow(0)

    @pyqtSlot(int, object)
    def show_thumb(self, index, image):
        if self.cancel.is_set() or image.isNull():
            return
        item = self.names.item(index)
        if item is not None:
            pixmap = QPixmap.fromImage(image)
            pixmap.setDevicePixelRatio(self.dpr)
            item.setIcon(QIcon(pixmap))

    @pyqtSlot()
    def thumbs_done(self):
        self.thumb_job = None
        if self.cancel.is_set():
            return
        remaining = len(self.photos) - self.names.count()
        if remaining and self.names.count() < self.PAGE_SIZE:
            self.load_more()
            return
        self.more.setVisible(remaining > 0)
        self.more.setEnabled(remaining > 0)
        self.more.setText(f"Tải thêm ảnh · Còn {remaining}")

    def refresh_photos(self, new_photos):
        if self.cancel.is_set() or new_photos[:len(self.photos)] != self.photos:
            return
        self.photos.extend(new_photos[len(self.photos):])
        remaining = len(self.photos) - self.names.count()
        if remaining and self.names.count() < self.PAGE_SIZE:
            self.load_more()
        elif self.thumb_job is None:
            self.more.setVisible(remaining > 0)
            self.more.setEnabled(remaining > 0)
            self.more.setText(f"Tải thêm ảnh · Còn {remaining}")

    @pyqtSlot(int)
    def select(self, index):
        if self.cancel.is_set():
            return
        self.requested = index
        self.preview.image = QImage()
        self.preview.update()
        if self.preview_job is None and index >= 0:
            self.start_preview()

    def start_preview(self):
        self.running = self.requested
        self.preview_job = GalleryImages([(self.running, self.photos[self.running][1])], QSize(2400, 2400), self.cancel)
        self.preview_job.signals.image.connect(self.show_preview)
        self.preview_job.signals.done.connect(self.preview_done)
        QThreadPool.globalInstance().start(self.preview_job)

    @pyqtSlot(int, object)
    def show_preview(self, index, image):
        if not self.cancel.is_set() and index == self.requested:
            self.preview.image = image
            self.preview.update()

    @pyqtSlot()
    def preview_done(self):
        self.preview_job = None
        if not self.cancel.is_set() and self.requested >= 0 and self.requested != self.running:
            self.start_preview()

    @pyqtSlot(int)
    def stop(self, _result):
        self.cancel.set()


class AlbumPage(RecordPage):
    album_updated = pyqtSignal(int)
    load = staticmethod(dao.album_rows)

    def __init__(self, actor):
        super().__init__(actor, ("Mã", "Album", "Khách", "Tiến độ", "Số ảnh", "Ngày tạo"),
                         ("Tất cả tiến độ", *dao.ALBUM_STATES), "+ Tạo album")
        self.import_job = None
        self.saved_count = self.existing_count = 0
        self.can_photos = allows(actor,"photos")
        self.search.setPlaceholderText("Tìm tên album, mã hoặc tên khách hàng…")
        self.cover = label("Ảnh bìa", "overviewMuted")
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setFixedHeight(160)
        self.cover.setStyleSheet("background: #101010; border: 1px solid #363636;")
        self.side.insertWidget(1, self.cover)
        self.cover.setVisible(self.can_photos)
        self.selection_action("Xem bộ ảnh", self.gallery)
        self.selection_buttons[-1].setVisible(self.can_photos)
        self.selection_action("Mở Google Drive", self.open_drive)
        self.drive_button = self.selection_buttons[-1]
        self.selection_action("Sao chép link Drive", self.copy_drive)
        self.copy_button = self.selection_buttons[-1]
        self.drive_button.setVisible(self.can_photos)
        self.copy_button.setVisible(self.can_photos)
        if self.can_photos:
            self.selection_action("Nhập ảnh từ Drive", self.import_drive)
            self.import_button = self.selection_buttons[-1]
            self.selection_action("Thêm ảnh từ máy", self.import_photos)
            self.local_button = self.selection_buttons[-1]
        if self.admin:
            self.selection_action("Sửa album / tiến độ", lambda: self.edit(self.selected()))
            self.selection_action("Xóa album", self.remove_album)
            self.remove_button = self.selection_buttons[-1]
            self.remove_button.setStyleSheet("color:#ff9393;")
        self.setup_library()

    def remove_album(self):
        row = self.selected()
        if not self.admin or not row:
            return
        if self.import_job is not None:
            QMessageBox.information(self, "Không thể xóa", "Hãy đợi nhập ảnh hoàn tất rồi xóa.")
            return
        confirm = QMessageBox(self)
        confirm.setWindowTitle("Xóa album")
        confirm.setTextFormat(Qt.TextFormat.PlainText)
        confirm.setText(f'Xóa album “{row[1]}” của {row[2]} ({row[4]} ảnh, lịch #{row[7]})?')
        confirm.setInformativeText("Xóa thông tin album, danh sách ảnh và kết quả AI liên quan khỏi hệ thống. Không hoàn tác được. Tệp ảnh trên máy, Google Drive và lịch chụp vẫn được giữ.")
        confirm.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        confirm.setDefaultButton(QMessageBox.StandardButton.No)
        if confirm.exec() != QMessageBox.StandardButton.Yes:
            return
        try:
            dao.delete_album(self.actor, row[0], row[1], row[7], row[4])
        except ERRORS as exc:
            QMessageBox.warning(self, "Chưa xóa được", error_message(exc))
        self.reload()

    def setup_library(self):
        self.cover_cache = {}
        self.transfer_status = label("", "overviewMuted")
        self.transfer_status.setWordWrap(True)
        self.transfer_status.setTextFormat(Qt.TextFormat.PlainText)
        self.transfer_status.hide()
        self.layout().insertWidget(2, self.transfer_status)
        self.cards_scroll = QScrollArea()
        self.cards_scroll.setWidgetResizable(True)
        self.cards_scroll.setFrameShape(QFrame.Shape.NoFrame)
        panel = QWidget()
        stack = QVBoxLayout(panel)
        self.cards = QGridLayout()
        self.cards.setSpacing(14)
        self.cards.setContentsMargins(2, 2, 2, 2)
        for column in range(3):
            self.cards.setColumnStretch(column, 1)
        stack.addLayout(self.cards)
        stack.addStretch()
        self.cards_scroll.setWidget(panel)
        self.content.insertWidget(0, self.cards_scroll, 1)
        modes = QComboBox()
        modes.addItems(("Thư viện", "Danh sách"))
        modes.currentIndexChanged.connect(self.change_mode)
        self.toolbar.insertWidget(2, modes)
        self.change_mode(0)

    def reload(self):
        self.cover_cache.clear()
        super().reload()

    def change_mode(self, index):
        self.cards_scroll.setVisible(index == 0)
        self.listing.setVisible(index == 1)
        self.detail_card.setVisible(index == 1)

    def render(self):
        super().render()
        if self.admin:
            self.action.setEnabled(not self.error and self.import_job is None)
        while self.cards.count():
            self.cards.takeAt(0).widget().deleteLater()
        for index, row in enumerate(self.filtered):
            card = QFrame(objectName="overviewCard")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(12, 12, 12, 12)
            cover = label("Chưa có ảnh bìa" if self.can_photos else "Chỉ xem tiến độ", "overviewMuted")
            cover.setFixedHeight(180)
            cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cover.setStyleSheet("background: #101010; border-radius: 6px;")
            if row[9]:
                if row[9] not in self.cover_cache:
                    self.cover_cache[row[9]] = thumbnail(row[9], 228, 174, self.devicePixelRatioF())
                if not self.cover_cache[row[9]].isNull():
                    cover.setPixmap(self.cover_cache[row[9]])
            if self.can_photos: layout.addWidget(cover)
            else: cover.hide(); cover.deleteLater()
            layout.addWidget(label(row[1], "overviewSection"))
            layout.addWidget(label(f"{row[2]} · {row[4]} ảnh · {dao.album_status(row[3])}", "overviewMuted"))
            buttons = QGridLayout()
            actions = [("Xem ảnh", self.gallery)] if self.can_photos else []
            if self.can_photos and dao.google_drive_url(row[8]):
                actions.append(("Nhập Drive", self.import_drive))
            if self.can_photos:
                actions.append(("Thêm ảnh", self.import_photos))
            if self.admin:
                actions.append(("Sửa", lambda: self.edit(self.selected())))
                actions.append(("Xóa", self.remove_album))
            columns = 2 if len(actions) > 2 else len(actions)
            for j, (title, action) in enumerate(actions):
                button = QPushButton(title)
                button.clicked.connect(lambda checked, i=index, handler=action: self.open_card(i, handler))
                if title in ("Xóa", "Thêm ảnh", "Nhập Drive", "Sửa"):
                    button.setEnabled(self.import_job is None)
                if title == "Nhập Drive" and isinstance(self.import_job, DriveImport) and row[0] == self.import_job.album:
                    button.setText("Đang nhập Drive…")
                if title == "Xóa":
                    button.setStyleSheet("color:#ff9393; padding:5px;")
                buttons.addWidget(button, j // columns, j % columns)
            layout.addLayout(buttons)
            self.cards.addWidget(card, index // 3, index % 3)

    def open_card(self, index, action):
        self.listing.selectRow(index)
        action()

    @staticmethod
    def matches(row, choice):
        return dao.album_status(row[3]) == choice

    @staticmethod
    def cells(row):
        return f"#{row[0]}", row[1], row[2], dao.album_status(row[3]), row[4], date_text(row[5])

    @staticmethod
    def details(row):
        drive = "\nĐã gắn Google Drive" if dao.google_drive_url(row[8]) else ""
        return (f"{row[1]}\n{row[2]} · Lịch #{row[7]}\n{dao.album_status(row[3])} · {row[4]} ảnh đã thêm"
                f"{drive}\n\n{row[6] or 'Chưa có mô tả.'}")

    def selected_drive(self):
        row = self.selected()
        return dao.google_drive_url(row[8]) if row else None

    def show_details(self):
        super().show_details()
        has_drive = bool(self.selected_drive())
        self.drive_button.setEnabled(has_drive)
        self.copy_button.setEnabled(has_drive)
        if self.admin:
            self.remove_button.setEnabled(bool(self.selected() and self.import_job is None))
        if self.can_photos:
            self.import_button.setEnabled(has_drive and self.import_job is None)
            self.local_button.setEnabled(bool(self.selected() and self.import_job is None))
        self.cover.setText("Chưa có ảnh bìa" if self.can_photos else "Chỉ xem tiến độ")
        row = self.selected()
        if row and row[9]:
            image = thumbnail(row[9], 235, 150, self.devicePixelRatioF())
            if not image.isNull():
                self.cover.setPixmap(image)

    def open_drive(self):
        link = self.selected_drive()
        if link and not QDesktopServices.openUrl(QUrl(link)):
            self.feedback.setText("Chưa mở được trình duyệt. Bạn có thể sao chép link Drive.")

    def copy_drive(self):
        link = self.selected_drive()
        if link:
            QApplication.clipboard().setText(link)
            self.feedback.setText("Đã sao chép link Drive.")

    def create(self):
        self.edit()

    def edit(self, row=None):
        if not self.admin or self.import_job is not None:
            return
        dialog = QDialog(self, objectName="overviewDialog")
        dialog.setWindowTitle("Sửa album" if row else "Tạo album")
        dialog.setMinimumWidth(520)
        dialog.setStyleSheet(STYLE + """
            QDialog#overviewDialog {background:#1b1c20;}
            QLabel {background:transparent;}
            QLineEdit, QComboBox, QPlainTextEdit {
                border:1px solid #48494f; border-radius:8px; background:#222328;
                color:#f2f2f2; padding:8px;
            }
            QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {border-color:#e9a64b;}
            QRadioButton {color:#f2f2f2; background:transparent; spacing:8px; padding:3px;}
            QRadioButton::indicator {width:14px;height:14px;}
            QRadioButton::indicator:unchecked {border:1px solid #85858c;border-radius:8px;background:#222328;}
            QRadioButton::indicator:checked {border:3px solid #ffb347;border-radius:9px;background:#252525;}
            QFrame#uploadBox {background:#17181b;border:1px dashed #66605a;border-radius:10px;}
            QPushButton#overviewPrimary {background:#ffb347;color:#17130d;}
        """)
        outer = QVBoxLayout(dialog)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(9)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;} QWidget#albumForm{background:#1b1c20;}")
        content = QWidget(objectName="albumForm")
        form = QVBoxLayout(content)
        form.setContentsMargins(0, 0, 3, 0)
        form.setSpacing(7)
        outer.addWidget(label("Sửa album" if row else "Tạo album", "overviewTitle"))
        outer.addWidget(scroll, 1)
        scroll.setWidget(content)
        def field(caption, widget):
            form.addWidget(label(caption))
            form.addWidget(widget)
        booking = QComboBox()
        title = QLineEdit(maxLength=150, placeholderText="Ví dụ: Ảnh kỷ yếu")
        status = QComboBox()
        status.addItems(dao.ALBUM_STATES)
        status.setCurrentText("Chưa bàn giao")
        previous_link = dao.google_drive_url(row[8]) if row else None
        drive = QLineEdit(placeholderText="Dán link chia sẻ thư mục hoặc ảnh trên Drive", maxLength=500)
        drive.setText(previous_link or "")
        description = QPlainTextEdit(placeholderText="Ghi chú về album…")
        description.setFixedHeight(66)
        if row:
            booking.addItem(f"#{row[7]} · {row[2]}", row[7])
            booking.setEnabled(False)
            title.setText(row[1])
            status.setCurrentText(dao.album_status(row[3]))
            description.setPlainText(row[6] or "")
        else:
            try:
                options = dao.album_options(self.actor)
            except ERRORS as exc:
                self.feedback.setText(error_message(exc))
                return
            if not options:
                self.feedback.setText("Cần lịch chụp để tạo album.")
                return
            for key, name, day in options:
                booking.addItem(f"#{key} · {name} · {date_text(day)}", key)
        field("Lịch chụp", booking)
        field("Tên album", title)
        field("Tiến độ", status)
        local_paths, folder = [], None
        source = QButtonGroup(dialog)
        if not row:
            form.addWidget(label("Nguồn ảnh"))
            for number, text in enumerate(("Từ máy tính", "Google Drive", "Thêm ảnh sau")):
                radio = QRadioButton(text)
                source.addButton(radio, number)
                form.addWidget(radio)
            upload = QFrame(objectName="uploadBox")
            area = QVBoxLayout(upload)
            area.setContentsMargins(14, 12, 14, 12)
            glyph = QLabel()
            glyph.setPixmap(line_icon("image", "#ffb347").pixmap(30, 30))
            glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            area.addWidget(glyph)
            headline = label("Chọn ảnh hoặc thư mục ảnh")
            headline.setAlignment(Qt.AlignmentFlag.AlignCenter)
            headline.setStyleSheet("font-weight:bold;font-size:15px;")
            area.addWidget(headline)
            selected = label("Cho phép chọn nhiều ảnh cùng lúc", "overviewMuted")
            selected.setAlignment(Qt.AlignmentFlag.AlignCenter)
            area.addWidget(selected)
            buttons = QHBoxLayout()
            choose_files = QPushButton("Chọn ảnh")
            choose_folder = QPushButton("Chọn thư mục")
            buttons.addWidget(choose_files)
            buttons.addWidget(choose_folder)
            area.addLayout(buttons)
            def pick_files():
                nonlocal local_paths, folder
                paths, _ = QFileDialog.getOpenFileNames(dialog, "Chọn ảnh cho album", "", PHOTO_FILTER)
                if paths:
                    local_paths, folder = paths, None
                    selected.setText(f"Đã chọn {len(paths)} ảnh")
            def pick_folder():
                nonlocal local_paths, folder
                path = QFileDialog.getExistingDirectory(dialog, "Chọn thư mục ảnh (gồm thư mục con)")
                if path:
                    local_paths, folder = [], path
                    selected.setText(f"Thư mục: {Path(path).name}")
            choose_files.clicked.connect(pick_files)
            choose_folder.clicked.connect(pick_folder)
            form.addWidget(upload)
            drive_panel = QWidget()
            drive_layout = QVBoxLayout(drive_panel)
            drive_layout.setContentsMargins(0, 0, 0, 0)
            drive_layout.addWidget(label("Liên kết Google Drive"))
            drive_layout.addWidget(drive)
            form.addWidget(drive_panel)
            def change_source():
                upload.setVisible(source.checkedId() == 0)
                drive_panel.setVisible(source.checkedId() == 1)
            source.idToggled.connect(lambda *_: change_source())
            source.button(0).setChecked(True)
            change_source()
        else:
            field("Google Drive", drive)
        field("Mô tả (không bắt buộc)", description)
        form.addStretch()
        feedback = label("", "overviewMuted")
        feedback.setStyleSheet("color:#ff9999;")
        outer.addWidget(feedback)
        actions = QHBoxLayout()
        actions.addStretch()
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.reject)
        save = QPushButton("Lưu album", objectName="overviewPrimary")
        actions.addWidget(close)
        actions.addWidget(save)
        outer.addLayout(actions)
        key = None
        def submit():
            nonlocal key
            mode = source.checkedId()
            if not row and mode == 0 and not (local_paths or folder):
                feedback.setText("Chọn ảnh, thư mục hoặc chọn Thêm ảnh sau.")
                return
            if not row and mode == 1 and not dao.google_drive_url(drive.text().strip()):
                feedback.setText("Vui lòng nhập link Google Drive hợp lệ.")
                return
            try:
                link = drive.text().strip() if row or mode == 1 else ""
                key = dao.save_album(self.actor, row[0] if row else None, booking.currentData(),
                    title.text(), description.toPlainText(), status.currentText(),
                    drive_link=link if link != (previous_link or "") else None)
            except ERRORS as exc:
                feedback.setText(error_message(exc))
                return
            dialog.accept()
        save.clicked.connect(submit)
        screen = dialog.screen().availableGeometry()
        dialog.resize(min(570, screen.width()-40), min(705, screen.height()-65))
        title.setFocus()
        if dialog.exec() != QDialog.DialogCode.Accepted or key is None:
            return
        self.reload()
        if not row and source.checkedId() == 0:
            self.start_local_import(key, local_paths, folder)
        elif (row or source.checkedId() == 1) and drive.text().strip() and drive.text().strip() != (previous_link or ""):
            self.import_drive(album=key)

    def import_drive(self, checked=False, *, album=None):
        if not self.can_photos or self.import_job is not None:
            return
        if album is None:
            row = self.selected()
            if not row or not self.selected_drive():
                return
            album = row[0]
        self.import_job = DriveImport(self.actor, album)
        self.saved_count = self.existing_count = 0
        self.render()
        self.set_transfer_status("Đang đọc danh sách và tải ảnh từ Google Drive…")
        self.import_job.signals.progress.connect(self.import_progress)
        self.import_job.signals.phase.connect(self.set_transfer_status)
        self.import_job.signals.saved.connect(self.import_saved)
        self.import_job.signals.finished.connect(self.finish_import)
        QThreadPool.globalInstance().start(self.import_job)

    @pyqtSlot(str)
    def set_transfer_status(self, message):
        self.transfer_status.setText(message)
        self.transfer_status.setVisible(bool(message))

    @pyqtSlot(int)
    def import_progress(self, count):
        if isinstance(self.import_job, DriveImport):
            self.set_transfer_status(f"Đang nhập Drive · {count} tệp đã nhận · {self.saved_count} ảnh mới đã lưu · {self.existing_count} ảnh đã có")
        else:
            self.set_transfer_status(f"Đang nhập ảnh · {count} ảnh đã kiểm tra…")

    @pyqtSlot(int, int)
    def import_saved(self, count, existing):
        self.saved_count, self.existing_count = count, existing
        if self.import_job is not None:
            # Retain cover cache between batches; this also refreshes the SQL count.
            self.set_transfer_status(f"Đang nhập Drive · {count} ảnh mới đã lưu · {existing} ảnh đã có")
            RecordPage.reload(self)
            self.album_updated.emit(self.import_job.album)

    @pyqtSlot(int, int, int, str)
    def finish_import(self, count, existing, skipped, error):
        album = self.import_job.album if self.import_job is not None else None
        self.import_job = None
        self.reload()
        summary = f"Đã nhập {count} ảnh · {existing} ảnh đã có · {skipped} ảnh bỏ qua."
        self.set_transfer_status(summary + (" " + error if error else ""))
        if album is not None:
            self.album_updated.emit(album)

    def import_photos(self, checked=False, *, album=None, folder_mode=None):
        if not self.can_photos or self.import_job is not None:
            return
        if album is None:
            row = self.selected()
            if not row:
                return
            album = row[0]
        if folder_mode is None:
            choice = QMessageBox(self)
            choice.setWindowTitle("Thêm ảnh")
            choice.setText("Chọn nguồn ảnh trên máy. Ảnh được liên kết theo đường dẫn; hãy giữ tệp ở vị trí ổn định.")
            files_button = choice.addButton("Chọn ảnh", QMessageBox.ButtonRole.ActionRole)
            folder_button = choice.addButton("Chọn thư mục", QMessageBox.ButtonRole.ActionRole)
            choice.addButton("Hủy", QMessageBox.ButtonRole.RejectRole)
            choice.exec()
            if choice.clickedButton() not in (files_button, folder_button):
                return
            folder_mode = choice.clickedButton() == folder_button
        paths, folder = [], None
        if folder_mode:
            folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục ảnh (gồm thư mục con)")
            if not folder:
                return
        else:
            paths, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh cho album", "", PHOTO_FILTER)
            if not paths:
                return
        self.start_local_import(album, paths, folder)

    def start_local_import(self, album, paths, folder):
        if not self.can_photos or self.import_job is not None:
            return
        self.import_job = LocalImport(self.actor, album, paths, folder)
        self.render()
        self.set_transfer_status("Đang nhập ảnh từ máy…")
        self.import_job.signals.progress.connect(self.import_progress)
        self.import_job.signals.finished.connect(self.finish_import)
        QThreadPool.globalInstance().start(self.import_job)

    def gallery(self, *, album_row=None):
        if not self.can_photos: return
        row = album_row if album_row is not None else self.selected()
        if not row:
            return
        while self._gallery_once(row) == 2:
            self.reload()
            self.album_updated.emit(row[0])

    def _gallery_once(self, row):
        try:
            photos = dao.photos(self.actor, row[0])
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        dialog = QDialog(self, objectName="overviewDialog")
        dialog.setWindowTitle(row[1])
        dialog.setStyleSheet(STYLE)
        layout = QHBoxLayout(dialog)
        names = QListWidget()
        names.setViewMode(QListView.ViewMode.IconMode)
        names.setMovement(QListView.Movement.Static)
        names.setResizeMode(QListView.ResizeMode.Adjust)
        names.setIconSize(QSize(110, 92))
        names.setGridSize(QSize(128, 120))
        names.setMinimumWidth(275)
        if self.admin:
            names.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        left = QVBoxLayout()
        layout.addLayout(left, 1)
        left.addWidget(names, 1)
        more = QPushButton("Tải thêm ảnh")
        left.addWidget(more)
        preview = PhotoPreview()
        loader = GalleryLoader(dialog, names, photos, preview, more, self.devicePixelRatioF())
        dialog.resize(1080, 730)
        dialog.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        right = QVBoxLayout()
        layout.addLayout(right, 3)
        right.addWidget(preview, 1)
        feedback = label("", "overviewMuted")
        right.addWidget(feedback)
        if self.admin:
            set_cover = QPushButton("Đặt làm ảnh bìa", objectName="overviewPrimary")
            set_cover.setEnabled(bool(photos))

            def choose_cover():
                selected = names.selectedIndexes()
                if len(selected) != 1:
                    return
                index = selected[0].row()
                try:
                    dao.set_cover(self.actor, row[0], photos[index][1])
                except ERRORS as exc:
                    feedback.setText(error_message(exc))
                else:
                    feedback.setText("Đã đổi ảnh bìa.")
                    self.reload()

            set_cover.clicked.connect(choose_cover)
            right.addWidget(set_cover)
            remove = QPushButton("Xóa ảnh đã chọn")
            remove.setStyleSheet("QPushButton {color: #ff9292;} QPushButton:disabled {color: #777;}")
            right.addWidget(remove)
            hint = label("Giữ Cmd/Ctrl hoặc Shift để chọn nhiều ảnh.", "overviewMuted")
            left.addWidget(hint)

            def update_selection():
                count = len(names.selectedIndexes())
                remove.setText(f"Xóa ảnh đã chọn ({count})")
                remove.setEnabled(count > 0 and self.import_job is None)
                set_cover.setEnabled(count == 1)

            def remove_selected():
                if self.import_job is not None:
                    feedback.setText("Vui lòng đợi nhập ảnh hoàn tất.")
                    return
                indices = sorted({index.row() for index in names.selectedIndexes()})
                if not indices:
                    return
                chosen = [photos[index] for index in indices]
                detail = "\n".join(name for name, _ in chosen[:5])
                if len(chosen) > 5:
                    detail += f"\n… và {len(chosen)-5} ảnh khác."
                answer = QMessageBox.question(
                    dialog, "Xóa ảnh khỏi album",
                    f"Xóa {len(chosen)} ảnh khỏi album?\n\n{detail}\n\n"
                    "Ảnh gốc trên máy và Google Drive vẫn được giữ. "
                    "Kết quả AI của ảnh đã xóa sẽ bị gỡ; cần phân tích lại để cập nhật nhóm ảnh trùng. "
                    "Nhập lại nguồn ảnh có thể thêm lại các ảnh này.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
                if answer != QMessageBox.StandardButton.Yes or self.import_job is not None:
                    return
                try:
                    count = dao.delete_photos(self.actor, row[0], [path for _, path in chosen])
                except ERRORS as exc:
                    feedback.setText(error_message(exc))
                    return
                self.set_transfer_status(f"Đã xóa {count} ảnh khỏi album. Ảnh gốc được giữ nguyên.")
                # Rebuild gallery with a fresh loader, avoiding stale thumbnail indices.
                dialog.done(2)

            names.itemSelectionChanged.connect(update_selection)
            remove.clicked.connect(remove_selected)
            update_selection()
        loader.load_more()
        if not photos and self.import_job is not None and self.import_job.album == row[0]:
            feedback.setText("Đang nhập ảnh. Ảnh sẽ xuất hiện khi tải và lưu xong.")
        def refresh_gallery(album):
            if album != row[0]:
                return
            try:
                updated = dao.photos(self.actor, album)
            except ERRORS as exc:
                feedback.setText(error_message(exc))
                return
            loader.refresh_photos(updated)
            if self.admin:
                update_selection()
            feedback.setText(f"{len(photos)} ảnh đã lưu" if photos else "Chưa có ảnh. Xem trạng thái nhập ở trang Album.")
        self.album_updated.connect(refresh_gallery)
        analysis = QPushButton("Phân tích AI")

        def analyze():
            dialog.accept()
            self.window().phan_tich_album(row[0])

        analysis.clicked.connect(analyze)
        right.addWidget(analysis)
        try:
            return dialog.exec()
        finally:
            self.album_updated.disconnect(refresh_gallery)
            dialog.deleteLater()

