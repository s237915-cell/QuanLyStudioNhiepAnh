import re
from decimal import Decimal

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QListWidget,
    QListWidgetItem,
    QTabWidget,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QPushButton,
    QWidget,
)

from giao_dien.anh_bia import CARD_STYLE, CardGrid, Cover, CoverEditor, button, tile, metrics
from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import STYLE, label, populate, table
from xu_ly import goi_chup_dao as dao, dich_vu_dao, ban_giao
from giao_dien.ban_giao import DeliveryFields


def format_price(price):
    whole, fraction = f"{price:,.2f}".split(".")
    suffix = f",{fraction}" if fraction != "00" else ""
    return whole.replace(",", ".") + suffix + " ₫"


def parse_price(text):
    value = text.strip()
    if not re.fullmatch(r"(?:\d{1,16}|\d{1,3}(?:\.\d{3}){1,5})(?:,\d{1,2})?", value, re.ASCII):
        raise ValueError("Nhập giá bằng số, ví dụ 1490000 hoặc 1.490.000.")
    return Decimal(value.replace(".", "").replace(",", "."))


class GoiChupPage(QWidget):
    def __init__(self, account):
        super().__init__()
        self.account = self.actor = account
        self.service_rows = []
        self.admin = account.get("Quyen") == "Admin"
        self.packages = []
        self.services = []
        self.filtered = []
        self.selected = None
        self.load_error = ""
        self.setStyleSheet(STYLE + PACKAGE_STYLE + CARD_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        self.metrics = metrics(
            layout,
            (("Tổng dịch vụ", "people"), ("Tổng gói chụp", "file"), ("Gói đang mở bán", "calendar")),
        )
        toolbar = QFrame(objectName="overviewHero")
        filters = QHBoxLayout(toolbar)
        filters.setContentsMargins(14, 12, 14, 12)
        self.search = QLineEdit(placeholderText="Tìm tên gói, dịch vụ hoặc mã gói…")
        filters.addWidget(self.search, 1)
        self.service = QComboBox()
        self.service.addItem("Tất cả dịch vụ", None)
        self.service.setMaximumWidth(210)
        self.service.hide()
        self.status = QComboBox()
        self.status.addItems(("Tất cả trạng thái", "Đang hoạt động", "Tạm dừng"))
        filters.addWidget(self.status)
        refresh = QPushButton("Làm mới")
        refresh.clicked.connect(lambda: self.reload())
        filters.addWidget(refresh)
        if self.admin:
            self.add_service_button = button("+ Thêm dịch vụ", lambda: self.edit_service())
            filters.addWidget(self.add_service_button)
            self.add = QPushButton("+ Thêm gói", objectName="overviewPrimary")
            self.add.clicked.connect(lambda: self.edit())
            filters.addWidget(self.add)
        layout.addWidget(toolbar)
        self.summary = label("", "overviewMuted")
        layout.addWidget(self.summary)

        content = QHBoxLayout()
        content.setSpacing(14)
        left = QFrame(objectName="overviewCard")
        left.setMinimumWidth(175)
        left.setMaximumWidth(236)
        side = QVBoxLayout(left)
        side.setContentsMargins(10, 10, 10, 10)
        side.addWidget(label("Dịch vụ", "overviewSection"))
        self.service_list = QListWidget()
        self.service_list.setIconSize(QSize(60, 44))
        self.service_list.setStyleSheet(
            "QListWidget{background:#1b1c20;border:none;} QListWidget::item{padding:9px;border-radius:6px;} QListWidget::item:selected{background:#392b1c;color:#ffcc82;}"
        )
        self.service_list.currentRowChanged.connect(self.choose_service)
        side.addWidget(self.service_list, 1)
        self.service_cover = Cover(height=110)
        side.addWidget(self.service_cover)
        self.service_details = label("", "overviewMuted")
        side.addWidget(self.service_details)
        if self.admin:
            self.service_edit = button("Sửa dịch vụ / ảnh", self.edit_current_service)
            side.addWidget(self.service_edit)
            self.service_edit.setEnabled(False)
        content.addWidget(left, 1)
        self.catalog = CardGrid(2)
        content.addWidget(self.catalog, 3)

        card = QFrame(objectName="overviewCard")
        card.setMinimumWidth(250)
        details = QVBoxLayout(card)
        details.setContentsMargins(17, 16, 17, 16)
        details.addWidget(label("Chi tiết gói", "overviewSection"))
        self.name = label("Chọn một gói chụp", "overviewTitle")
        self.price = label("", "packagePrice")
        self.info = label("", "overviewMuted")
        details.addWidget(self.name)
        self.cover = Cover(height=100)
        details.addWidget(self.cover)
        details.addWidget(self.price)
        details.addWidget(self.info)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        self.description = label("")
        self.description.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.description.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        area.setWidget(self.description)
        area.setMinimumHeight(95)
        details.addWidget(area, 1)
        if self.admin:
            self.edit_button = QPushButton("Sửa gói")
            self.edit_button.clicked.connect(self.edit_selected)
            self.edit_button.setEnabled(False)
            self.book_button = button("Tạo lịch chụp", self.book_selected, True)
            self.duplicate_button = button("Nhân bản", self.duplicate)
            details.addWidget(self.book_button)
            edits = QHBoxLayout()
            edits.addWidget(self.edit_button)
            edits.addWidget(self.duplicate_button)
            details.addLayout(edits)
            self.book_button.setEnabled(False)
            self.duplicate_button.setEnabled(False)
        content.addWidget(card, 1)
        layout.addLayout(content, 1)

        self.search.textChanged.connect(lambda: self.render())
        self.status.currentIndexChanged.connect(lambda: self.render())
        self.service.currentIndexChanged.connect(self.service_changed)

    def reload(self):
        selected_service = self.service.currentData()
        try:
            self.service_rows = dich_vu_dao.load_services(self.account)
            self.packages, self.services = dao.load_catalog()
        except ERRORS:
            self.packages, self.services, self.service_rows = [], [], []
            self.load_error = "Chưa tải được gói chụp. Bấm Làm mới để thử lại."
        else:
            self.load_error = ""
        self.service.blockSignals(True)
        self.service.clear()
        self.service.addItem("Tất cả dịch vụ", None)
        for key, name, _ in self.services:
            self.service.addItem(name, key)
        self.service.setCurrentIndex(max(0, self.service.findData(selected_service)))
        self.service.blockSignals(False)
        self.service_list.blockSignals(True)
        self.service_list.clear()
        all_item = QListWidgetItem(f"Tất cả dịch vụ · {len(self.packages)} gói")
        all_item.setData(Qt.ItemDataRole.UserRole, None)
        self.service_list.addItem(all_item)
        for r in self.service_rows:
            item = QListWidgetItem(f"{r[1]}\n{r[5]} gói" + (" · Tạm dừng" if not r[4] else ""))
            item.setData(Qt.ItemDataRole.UserRole, r[0])
            pix = QPixmap()
            if r[8] and pix.loadFromData(bytes(r[8])):
                item.setIcon(QIcon(pix))
            item.setSizeHint(QSize(150, 60))
            self.service_list.addItem(item)
        self.service_list.blockSignals(False)
        for v, num in zip(
            self.metrics,
            (len(self.service_rows), len(self.packages), sum(r.available for r in self.packages)),
        ):
            v.setText("—" if self.load_error else str(num))
        if self.admin:
            self.add.setEnabled(not self.load_error and bool(self.services))
            self.add_service_button.setEnabled(not self.load_error)
        self.service_changed()

    def choose_service(self, index):
        item = self.service_list.item(index)
        if item:
            self.service.setCurrentIndex(
                max(0, self.service.findData(item.data(Qt.ItemDataRole.UserRole)))
            )

    def service_changed(self, *_):
        key = self.service.currentData()
        self.service_list.blockSignals(True)
        for i in range(self.service_list.count()):
            if self.service_list.item(i).data(Qt.ItemDataRole.UserRole) == key:
                self.service_list.setCurrentRow(i)
                break
        self.service_list.blockSignals(False)
        row = next((r for r in self.service_rows if r[0] == key), None)
        self.service_cover.setVisible(bool(row))
        self.service_cover.set_image(row[8] if row else None)
        self.service_details.setText((row[2] or "") if row else "")
        if self.admin:
            self.service_edit.setEnabled(bool(row))
        self.render()

    def edit_current_service(self):
        row = next((r for r in self.service_rows if r[0] == self.service.currentData()), None)
        if row:
            self.edit_service(row)

    def edit_service(self, row=None):
        if not self.admin:
            return
        # Reuse the V6 service editor and its existing SQL validation.
        from giao_dien.dich_vu import ServicePage

        ServicePage.edit(self, row)

    def dialog(self, *args, **kwargs):
        from giao_dien.ho_so_studio import RecordPage

        return RecordPage.dialog(self, *args, **kwargs)

    def render(self):
        key = self.selected.key if self.selected else None
        term = self.search.text().strip().casefold()
        service = self.service.currentData()
        mode = self.status.currentIndex()
        self.filtered = [
            row
            for row in self.packages
            if (service is None or row.service_id == service)
            and (mode == 0 or row.available == (mode == 1))
            and any(term in value.casefold() for value in (row.name, row.service, f"#{row.key}"))
        ]
        self.selected = next(
            (r for r in self.filtered if r.key == key), self.filtered[0] if self.filtered else None
        )
        cards = []
        for row in self.filtered:
            frame, box = tile()
            frame.setProperty("selected", bool(self.selected and row.key == self.selected.key))
            box.addWidget(Cover(row.cover or row.service_cover, 105))
            box.addWidget(label(row.name, "catalogName"))
            box.addWidget(label(row.service, "overviewMuted"))
            box.addWidget(label(format_price(row.price), "catalogPrice"))
            box.addWidget(
                label(
                    f"{row.minutes} phút · {row.status}" if row.minutes else row.status,
                    "catalogActive" if row.available else "catalogInactive",
                )
            )
            box.addWidget(button("Xem chi tiết", lambda _, r=row: self.select_package(r)))
            cards.append(frame)
        self.catalog.reset(cards)
        if self.load_error:
            message = self.load_error
        elif not self.packages:
            message = "Chưa có gói chụp."
        elif not self.filtered:
            message = "Không tìm thấy gói phù hợp."
        else:
            active = sum(row.available for row in self.filtered)
            message = f"{len(self.filtered)} gói  ·  {active} đang hoạt động"
        self.summary.setText(message)
        self.show_details()

    def show_details(self):
        row = self.selected
        self.cover.set_image((row.cover or row.service_cover) if row else None)
        self.name.setText(row.name if row else "Chọn một gói chụp")
        self.price.setText(format_price(row.price) if row else "")
        self.info.setText(
            f"#{row.key}  ·  {row.service}\n{f'{row.minutes} phút' if row.minutes else 'Chưa đặt thời lượng'}"
            f"  ·  {row.status}"
            if row
            else ""
        )
        try:
            delivery = ban_giao.summary(ban_giao.decode(row.delivery)) if row else ""
        except ValueError:
            delivery = "Không đọc được thông tin bàn giao."
        self.description.setText(((row.description or "") + "\n\n" + delivery).strip() if row else "")
        if self.admin:
            self.edit_button.setEnabled(row is not None)
            self.duplicate_button.setEnabled(row is not None)
            self.book_button.setEnabled(bool(row and row.available))

    def select_package(self, row):
        self.selected = row
        for r, frame in zip(self.filtered, self.catalog.cards):
            frame.setProperty("selected", r.key == row.key)
            frame.style().unpolish(frame)
            frame.style().polish(frame)
        self.show_details()

    def book_selected(self):
        if self.admin and self.selected and self.selected.available:
            overview = getattr(self.window(), "tong_quan", None)
            if overview:
                overview.create_booking(package_id=self.selected.key)

    def duplicate(self):
        if self.selected:
            self.edit(self.selected, duplicate=True)

    def add_service(self):
        if not self.admin:
            return
        name, accepted = QInputDialog.getText(self, "Thêm dịch vụ", "Tên dịch vụ")
        if not accepted:
            return
        try:
            dao.add_service(self.account, name)
        except ERRORS as exc:
            self.summary.setText(error_message(exc))
        else:
            self.reload()

    def edit_selected(self):
        if self.selected:
            self.edit(self.selected)

    def edit(self, row=None, *, duplicate=False):
        if not self.admin:
            return
        if not self.services:
            self.summary.setText("Tạo dịch vụ trước khi thêm gói chụp.")
            return
        dialog = QDialog(self, objectName="overviewDialog")
        dialog.setWindowTitle(
            "Nhân bản gói chụp" if duplicate else "Sửa gói chụp" if row else "Thêm gói chụp"
        )
        dialog.setStyleSheet(STYLE + PACKAGE_STYLE + CARD_STYLE)
        dialog.resize(660, 600)
        dialog.setMinimumWidth(510)
        layout = QVBoxLayout(dialog)
        tabs = QTabWidget()
        layout.addWidget(tabs, 1)
        basic = QWidget()
        basic_layout = QVBoxLayout(basic)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(basic)
        tabs.addTab(scroll, "Thông tin gói")
        form = QFormLayout()
        basic_layout.addLayout(form)
        basic_layout.addStretch()
        try:
            delivery = DeliveryFields(ban_giao.decode(row.delivery) if row else {})
        except ValueError as exc:
            self.summary.setText(str(exc))
            return
        delivery_scroll = QScrollArea()
        delivery_scroll.setWidgetResizable(True)
        delivery_scroll.setWidget(delivery)
        tabs.addTab(delivery_scroll, "Sản phẩm bàn giao")
        cover = CoverEditor(row.cover if row else None, row.service_cover if row else None)
        form.addRow("Ảnh bìa", cover)
        name = QLineEdit(maxLength=100)
        service = QComboBox()
        for key, title, enabled in self.services:
            service.addItem(title if enabled else f"{title} · Tạm dừng", key)
        price = QLineEdit(placeholderText="Ví dụ 1.490.000", maxLength=25)
        minutes = QLineEdit(placeholderText="Để trống nếu chưa xác định", maxLength=10)
        description = QPlainTextEdit()
        description.setPlaceholderText("Nội dung gói, số ảnh chỉnh sửa, địa điểm hoặc lưu ý…")
        description.setFixedHeight(100)
        enabled = QCheckBox("Đang hoạt động")
        enabled.setChecked(True)
        if row:
            name.setText((row.name[:90] + " (bản sao)") if duplicate else row.name)
            service.setCurrentIndex(service.findData(row.service_id))
            price.setText(format_price(row.price).removesuffix(" ₫"))
            minutes.setText(str(row.minutes) if row.minutes else "")
            description.setPlainText(row.description or "")
            enabled.setChecked(bool(row.enabled))
        else:
            active = self.service.currentData() or next(
                (key for key, _, active in self.services if active), None
            )
            if active is not None:
                service.setCurrentIndex(service.findData(active))

        def change_service():
            cover.fallback = next(
                (r[8] for r in self.service_rows if r[0] == service.currentData()), None
            )
            if not cover.fallback:
                cover.fallback = next(
                    (
                        p.service_cover
                        for p in self.packages
                        if p.service_id == service.currentData() and p.service_cover
                    ),
                    None,
                )
            if not (cover.change if cover.change is not None else cover.current):
                cover.preview.set_image(cover.fallback)

        service.currentIndexChanged.connect(change_service)
        change_service()
        for title, field in (
            ("Tên gói", name),
            ("Dịch vụ", service),
            ("Giá (₫)", price),
            ("Thời lượng (phút)", minutes),
            ("Mô tả / lưu ý", description),
            ("Trạng thái", enabled),
        ):
            form.addRow(title, field)
        feedback = label("", "overviewMuted")
        layout.addWidget(feedback)
        actions = QHBoxLayout()
        actions.addStretch()
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.reject)
        actions.addWidget(close)
        save = QPushButton("Lưu gói", objectName="overviewPrimary")
        actions.addWidget(save)
        layout.addLayout(actions)

        def submit():
            try:
                duration = minutes.text().strip()
                if duration and not re.fullmatch(r"[0-9]+", duration):
                    raise ValueError("Thời lượng phải là số phút nguyên dương.")
                dao.save_package(
                    self.account,
                    row.key if row and not duplicate else None,
                    service.currentData(),
                    name.text(),
                    parse_price(price.text()),
                    int(duration) if duration else None,
                    description.toPlainText(),
                    enabled.isChecked(),
                    (
                        bytes(row.cover)
                        if duplicate and row.cover and cover.change is None
                        else cover.change
                    ),
                    delivery.values(),
                )
            except ERRORS as exc:
                feedback.setText(error_message(exc))
            else:
                dialog.accept()

        save.clicked.connect(submit)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload()


PACKAGE_STYLE = """
QLabel#packagePrice { color: #edab4b; font-size: 23px; font-weight: bold; }
QPlainTextEdit, QLineEdit, QComboBox {
    background: #242424; color: #f2f2f2; border: 1px solid #505050; border-radius: 6px; padding: 7px;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border-color: #dc952f; }
QComboBox QAbstractItemView { background: #242424; color: #f2f2f2; }
QScrollArea { background: #1b1b1b; }
"""
