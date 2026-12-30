from pathlib import Path
from PyQt6.QtCore import QSize, QBuffer, QIODevice, Qt
from PyQt6.QtGui import QPixmap, QIcon, QImageReader
from PyQt6.QtWidgets import (QLabel, QPushButton, QHeaderView, QHBoxLayout, QWidget,
                             QFileDialog, QMessageBox)

from datetime import datetime, timedelta, timezone

from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QComboBox, QDateEdit, QDialog, QLineEdit, QVBoxLayout

from giao_dien.ho_so_studio import RecordPage, date_text
from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import populate, table
from xu_ly import thiet_bi_dao as dao


def today():
    return datetime.now(timezone(timedelta(hours=7))).date()


def choices(values, current=None):
    box = QComboBox()
    box.addItems(values)
    if current:
        box.setCurrentText(current)
    return box


def loan_state(row):
    if row[6] is not None:
        return "Quá hạn" if row[8] < today() else "Đang mượn"
    if dao.is_deleted(row[4]):
        return "Đã xóa"
    return "Sẵn sàng" if row[4] == dao.CONDITIONS[0] else row[4]


MODELS = (
    ("Canon EOS R6 Mark II", "Máy ảnh"),
    ("Canon EOS R5", "Máy ảnh"),
    ("Canon RF24-70mm F2.8 L IS USM", "Ống kính"),
    ("Canon RF70-200mm F2.8 L IS USM", "Ống kính"),
    ("Canon RF50mm F1.8 STM", "Ống kính"),
    ("Canon RF85mm F2 Macro IS STM", "Ống kính"),
    ("Canon Speedlite EL-5", "Flash"),
    ("Canon Speedlite Transmitter ST-E10", "Phụ kiện"),
    ("Canon LP-E6NH", "Phụ kiện"),
    ("Canon LC-E6E", "Phụ kiện"),
    ("Thẻ nhớ SDXC 128 GB", "Phụ kiện"),
    ("Chân máy ảnh", "Phụ kiện"),
    ("Godox SL60IIBi", "Đèn LED"),
    ("Softbox bát giác", "Phụ kiện"),
    ("Chân đèn", "Phụ kiện"),
    ("Tấm hắt sáng", "Phụ kiện"),
)


PHOTO_DIR = Path(__file__).resolve().parents[1] / "tai_nguyen" / "thiet_bi"
PHOTO_FILES = (
    "Canon-EOS-R6-Mark-II.png",
    "Canon-EOS-R5.png",
    "Canon-RF24-70.png",
    "Canon-RF70-200.png",
    "Canon-RF50.png",
    "Canon-RF85.png",
    "Canon-EL-5.png",
    "Canon-ST-E10.png",
    "Canon-LP-E6NH.png",
    "Canon-LC-E6E.png",
    "SDXC-128GB.png",
    "Chan-may.png",
    "Godox-SL60IIBi.png",
    "Softbox.png",
    "Chan-den.png",
    "Tam-hat-sang.png",
)


def catalog_images():
    pictures = {}
    # V3 used one image sheet, V3.1 used individual files.
    sheet = QPixmap(str(PHOTO_DIR / "danh_muc.png"))
    for index, ((name, _), filename) in enumerate(zip(MODELS, PHOTO_FILES)):
        image = QPixmap(str(PHOTO_DIR / filename))
        if image.isNull() and not sheet.isNull():
            w, h = sheet.width()/4, sheet.height()/4
            image = sheet.copy(round(index%4*w), round(index//4*h), int(w), int(h))
        pictures[name.casefold()] = image
    for alias, idx in (("canon r5",1), ("eos r5",1), ("r5",1),
                       ("canon r6 mark ii",0), ("canon r6 mark 2",0)):
        pictures[alias] = pictures[MODELS[idx][0].casefold()]
    return pictures


def photo_bytes(path):
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(),size.height()) > 640:
        reader.setScaledSize(size.scaled(640,640,Qt.AspectRatioMode.KeepAspectRatio))
    photo = reader.read()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if photo.isNull() or not photo.save(buf,"JPEG",86):
        raise ValueError("Ảnh không đọc được. Hãy chọn tệp JPG hoặc PNG.")
    return bytes(buf.data())


class EquipmentPage(RecordPage):
    load = staticmethod(dao.inventory)

    def __init__(self, actor):
        super().__init__(actor, ("Thiết bị", "Nhóm", "Mượn trả", "Hạn trả"),
                         ("Tất cả", "Sẵn sàng", "Đang mượn", "Quá hạn", *dao.CONDITIONS[1:], "Đã xóa"),
                         "+ Thêm thiết bị", finance=True, permission="equipment")
        if self.allowed:
            self.search.setPlaceholderText("Tìm tên hoặc nhóm thiết bị…")
            self.pictures = catalog_images()
            self.listing.setIconSize(QSize(66,66))
            self.listing.verticalHeader().setDefaultSectionSize(86)
            header = self.listing.horizontalHeader()
            for col,width in ((1,96),(2,125),(3,108)):
                header.setSectionResizeMode(col,QHeaderView.ResizeMode.Fixed)
                self.listing.setColumnWidth(col,width)
            self.picture = QLabel()
            self.picture.setFixedHeight(146)
            self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.side.insertWidget(1,self.picture)
            if self.admin:
                self.listing.cellDoubleClicked.connect(lambda *_: self.edit(self.selected()))
                self.selection_action("Sửa thông tin", lambda: self.edit(self.selected()))
                self.selection_action("Ghi nhận mượn", self.borrow_selected)
                self.selection_action("Ghi nhận trả", self.return_selected)
                self.selection_action("Lịch sử mượn trả", self.show_history)
                self.selection_action("Xóa thiết bị", self.toggle_deleted)
                self.remove_button = self.selection_buttons[-1]
            else:
                self.filter.clear()
                self.filter.addItems(("Tất cả thiết bị đang mượn","Đang mượn","Quá hạn"))

    def search_values(self, row):
        return row[2], row[3], row[5], row[7]

    def photo(self, name, data):
        pix = QPixmap()
        if data and pix.loadFromData(bytes(data)):
            return pix
        return self.pictures.get(" ".join(name.casefold().split()), QPixmap())

    def render(self):
        archived = self.filter.currentText() == "Đã xóa"
        all_rows = self.records
        self.records = [row for row in all_rows if dao.is_deleted(row[4]) == archived]
        try:
            super().render()
        finally:
            self.records = all_rows
        for i,row in enumerate(self.filtered):
            item = self.listing.item(i,0)
            item.setIcon(QIcon(self.photo(row[2],row[10])))
            item.setToolTip(self.details(row))
        if not self.error and not self.records:
            self.feedback.setText("Kho đang trống. Nhấn + Thêm thiết bị để bắt đầu." if self.admin else "Bạn chưa mượn thiết bị nào.")

    def toggle_deleted(self):
        row = self.selected()
        if not self.admin or not row or row[6] is not None:
            return
        restore = dao.is_deleted(row[4])
        box = QMessageBox(self)
        box.setWindowTitle("Khôi phục thiết bị" if restore else "Xóa thiết bị")
        box.setTextFormat(Qt.TextFormat.PlainText)
        action = "Khôi phục" if restore else "Xóa khỏi kho"
        box.setText(f"{action} “{row[2]}”?")
        note = (row[5] + "\n") if row[5] else ""
        box.setInformativeText(note + ("Thiết bị sẽ trở lại danh sách với tình trạng trước khi xóa."
            if restore else "Lịch sử mượn trả được giữ lại. Bạn có thể khôi phục trong mục Đã xóa."))
        cancel = box.addButton("Hủy", QMessageBox.ButtonRole.RejectRole)
        confirm = box.addButton(action, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.exec()
        if box.clickedButton() != confirm:
            return
        try:
            dao.set_deleted(self.actor, row, not restore)
        except ERRORS as exc:
            QMessageBox.warning(self,"Chưa cập nhật được",error_message(exc))
        self.reload()

    def show_details(self):
        super().show_details()
        row = self.selected()
        self.picture.clear()
        if row:
            pix = self.photo(row[2],row[10])
            if pix.isNull():
                self.picture.setText("Chưa có ảnh")
            else:
                self.picture.setPixmap(pix.scaled(180,144,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        if getattr(self, "selection_buttons", None):
            archived = self.filter.currentText() == "Đã xóa"
            self.selection_buttons[0].setEnabled(bool(row) and not archived)
            self.remove_button.setText("Khôi phục thiết bị" if archived else "Xóa thiết bị")
            self.remove_button.setStyleSheet("color:#83d7ae;" if archived else
                "QPushButton {color:#ff9995;border-color:#804949;} QPushButton:disabled {color:#947575;}")
            self.remove_button.setEnabled(bool(row) and row[6] is None)
            self.remove_button.setToolTip("Hãy ghi nhận trả trước khi xóa." if row and row[6] is not None else "")
            self.selection_buttons[1].setEnabled(row is not None and loan_state(row) == "Sẵn sàng")
            self.selection_buttons[2].setEnabled(row is not None and row[6] is not None)

    @staticmethod
    def matches(row, choice):
        return loan_state(row) == choice

    @staticmethod
    def cells(row):
        title = row[2] + (" · " + row[5][:30] if row[5] else "")
        return title, row[3], loan_state(row), date_text(row[8]) if row[6] is not None else "—"

    @staticmethod
    def details(row):
        lines = [row[2], f"{row[3]} · {row[4]}"]
        if row[6] is not None:
            lines.append(f"{loan_state(row)} · {row[7]} · Hẹn trả {date_text(row[8])}")
            if row[9] is not None:
                lines.append(f"Lịch chụp #{row[9]}")
        if row[5]:
            lines.append(row[5])
        return "\n".join(lines)

    def create(self):
        self.edit()

    def edit(self, row=None):
        if row and dao.is_deleted(row[4]):
            return
        initial, category = "", dao.GROUPS[0]
        name = QLineEdit(row[2] if row else initial, maxLength=150)
        groups = list(dao.GROUPS)
        if row and row[3] not in groups:
            groups.append(row[3])
        group = choices(groups, row[3] if row else category)
        condition = choices(dao.CONDITIONS, row[4] if row else None)
        note = QLineEdit((row[5] or "") if row else "", maxLength=500)
        note.setPlaceholderText("Ví dụ: Bộ A, tủ số 2")
        pending = None
        panel = QWidget()
        body = QVBoxLayout(panel)
        body.setContentsMargins(0,0,0,0)
        preview = QLabel()
        preview.setFixedHeight(152)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(preview)
        controls = QHBoxLayout()
        body.addLayout(controls)
        choose, clear = QPushButton("Chọn ảnh…"), QPushButton("Gỡ ảnh riêng")
        controls.addWidget(choose)
        controls.addWidget(clear)

        def refresh():
            data = row[10] if row and pending is None else pending
            pix = self.photo(name.text(),data)
            preview.clear()
            if pix.isNull():
                preview.setText("Chưa có ảnh")
            else:
                preview.setPixmap(pix.scaled(180,150,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
            clear.setEnabled(bool(data))

        def browse():
            nonlocal pending
            path,_ = QFileDialog.getOpenFileName(panel,"Ảnh thiết bị","","Ảnh (*.png *.jpg *.jpeg *.webp)")
            if path and Path(path).resolve() == (PHOTO_DIR / "danh_muc.png").resolve():
                QMessageBox.information(panel, "Ảnh thiết bị", "Hãy chọn ảnh riêng của một thiết bị.")
                return
            if path:
                try:
                    pending = photo_bytes(path)
                except ValueError as exc:
                    QMessageBox.warning(panel,"Ảnh thiết bị",str(exc))
                refresh()

        def reset():
            nonlocal pending
            pending = b"" if row and row[10] else None
            refresh()

        choose.clicked.connect(browse)
        clear.clicked.connect(reset)
        name.textChanged.connect(refresh)
        refresh()
        form = (("Hình ảnh",panel),("Tên",name),("Nhóm",group),("Tình trạng",condition),("Ghi chú",note))
        self.dialog("Sửa thiết bị" if row else "Thêm thiết bị", form,
                    lambda: dao.save_asset(self.actor,row[0] if row else None,name.text(),
                                           group.currentText(),condition.currentText(),note.text(),pending))

    def borrow_selected(self):
        row = self.selected()
        if row is None:
            return
        try:
            people, bookings = dao.options(self.actor)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        if not people:
            self.feedback.setText("Chưa có nhân viên đang làm việc để ghi nhận mượn.")
            return
        employee = QComboBox()
        employee.addItem("Chọn nhân viên…", None)
        for key, name in people:
            employee.addItem(f"{name} · #{key}", key)
        booking = QComboBox()
        booking.addItem("Không gắn lịch chụp", None)
        for key, day, name in bookings:
            booking.addItem(f"#{key} · {date_text(day)} · {name}", key)
        day = today()
        first = QDate(day.year, day.month, day.day)
        due = QDateEdit(first.addDays(1), calendarPopup=True, displayFormat="dd/MM/yyyy")
        due.setMinimumDate(first)
        self.dialog(f"Ghi nhận mượn · {row[2]}", (("Người mượn", employee), ("Lịch chụp", booking), ("Hạn trả", due)),
                    lambda: dao.borrow(self.actor, row[0], employee.currentData(), booking.currentData(),
                                       today(), due.date().toPyDate()))

    def return_selected(self):
        row = self.selected()
        if row is None or row[6] is None:
            return
        condition = choices(dao.CONDITIONS, row[4])
        self.dialog(f"Ghi nhận trả · {row[2]}", (("Tình trạng khi trả", condition),),
                    lambda: dao.return_asset(self.actor, row[0], row[6], today(), condition.currentText()))

    def show_history(self):
        row = self.selected()
        if row is None:
            return
        try:
            records = dao.history(self.actor, row[0])
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Lịch sử mượn trả · {row[2]}")
        dialog.resize(800, 430)
        layout = QVBoxLayout(dialog)
        listing = table(("Nhân viên", "Lịch chụp", "Ngày mượn", "Hạn trả", "Ngày trả", "Tình trạng khi trả"))
        populate(listing, [(person, f"#{booking}" if booking is not None else "—",
                            date_text(start), date_text(due), date_text(end), condition or "—")
                           for person, booking, start, due, end, condition in records])
        layout.addWidget(listing)
        dialog.exec()
