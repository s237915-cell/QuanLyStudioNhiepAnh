"""Three-step contract editor. The saved JSON is a snapshot, not a live link."""

import json

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from giao_dien.goi_chup import PACKAGE_STYLE, format_price, parse_price
from giao_dien.mau_hop_dong import ContractFields, SECTIONS, contract_html
from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import STYLE, label
from xu_ly import ho_so_studio as dao, mau_hop_dong_dao as template_dao, ban_giao

WIZARD_STYLE = """
QDialog#overviewDialog, QDialog#overviewDialog QScrollArea {background:#161719;color:#f2f2f2;}
QDialog#overviewDialog QLabel, QDialog#overviewDialog QCheckBox, QDialog#overviewDialog QGroupBox {color:#f0f0f0;}
QDialog#overviewDialog QGroupBox {border:1px solid #444;border-radius:8px;margin-top:14px;padding-top:10px;}
QDialog#overviewDialog QGroupBox::title {subcontrol-origin:margin;left:10px;padding:0 4px;color:#f0b75b;}
QDialog#overviewDialog QTabBar::tab {background:#28292b;color:#eee;padding:8px 12px;}
QDialog#overviewDialog QTabBar::tab:selected {color:#ffbc55;border-bottom:2px solid #ffbc55;}
QDialog#overviewDialog QTextBrowser {background:white;color:#181818;}
QDialog#overviewDialog QScrollArea > QWidget > QWidget {background:#161719;}
"""


def scroll_for(body):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(body)
    return area


def template_dialog(parent, actor):
    if actor.get("Quyen") != "Admin":
        return
    try:
        saved = template_dao.load_template(actor)
    except ERRORS as exc:
        QMessageBox.warning(parent, "Mẫu hợp đồng", error_message(exc))
        return
    dialog = QDialog(parent, objectName="overviewDialog")
    dialog.setWindowTitle("Thông tin studio và mẫu hợp đồng")
    dialog.resize(680, 580)
    dialog.setStyleSheet(STYLE + PACKAGE_STYLE + WIZARD_STYLE)
    root = QVBoxLayout(dialog)
    root.addWidget(
        label("Mẫu chỉ áp dụng cho hợp đồng mới. Hợp đồng đã lưu không tự thay đổi.", "overviewMuted")
    )
    tabs = QTabWidget()
    root.addWidget(tabs, 1)
    values = {**ContractFields.defaults_v7(), **saved}
    fields = {}
    labels = {k: n for _, _, group in SECTIONS for k, n in group}
    for title, keys in (
        ("Thông tin studio", ContractFields.STUDIO_KEYS),
        (
            "Điều khoản chung",
            tuple(k for k in ContractFields.TEMPLATE_KEYS if k not in ContractFields.STUDIO_KEYS),
        ),
    ):
        body = QWidget()
        layout = QVBoxLayout(body)
        form = QFormLayout()
        for k in keys:
            if title == "Thông tin studio":
                widget = QLineEdit(str(values.get(k) or ""))
            else:
                widget = QPlainTextEdit(str(values.get(k) or ""))
                widget.setFixedHeight(66)
            fields[k] = widget
            form.addRow(labels.get(k, k).replace("Bên B · ", ""), widget)
        layout.addLayout(form)
        layout.addStretch()
        tabs.addTab(scroll_for(body), title)
    feedback = label("", "overviewMuted")
    root.addWidget(feedback)
    buttons = QHBoxLayout()
    buttons.addStretch()
    close = QPushButton("Đóng")
    close.clicked.connect(dialog.reject)
    save = QPushButton("Lưu mẫu studio", objectName="overviewPrimary")
    buttons.addWidget(close)
    buttons.addWidget(save)
    root.addLayout(buttons)

    def submit():
        result = {
            k: (w.text() if isinstance(w, QLineEdit) else w.toPlainText()).strip()
            for k, w in fields.items()
        }
        try:
            template_dao.save_template(actor, result)
        except ERRORS as exc:
            feedback.setText(error_message(exc))
        else:
            dialog.accept()

    save.clicked.connect(submit)
    dialog.exec()


def merge_draft(snapshot, prefill, template):
    """Fill absent booking fields in old unsigned contracts without discarding explicit overrides."""
    data = {**ContractFields.defaults_v7(), **template, **snapshot}
    for key, value in prefill.items():
        current = snapshot.get(key)
        if not current or (key in ban_giao.FIELDS and current == ContractFields.DEFAULTS.get(key)):
            data[key] = value
    data["_format"] = 7
    return data


class ContractWizard(QDialog):
    def __init__(self, parent, actor, row=None):
        super().__init__(parent, objectName="overviewDialog")
        self.actor, self.row = actor, row
        from xu_ly.phan_quyen import allows
        if not allows(actor,"contracts") or (actor.get("Quyen")!="Admin" and row and row[6]!="Chưa ký"):
            raise PermissionError("CSKH chỉ được chuẩn bị hợp đồng chưa ký.")
        self.setWindowTitle("Sửa hợp đồng" if row else "Tạo hợp đồng")
        self.resize(850, 670)
        self.setStyleSheet(STYLE + PACKAGE_STYLE + WIZARD_STYLE)
        self.legacy = False
        self.template = {}
        self.prefilled = {}
        self.original_status = row[6] if row else None
        if not row or self.original_status == "Chưa ký":
            self.template = template_dao.load_template(actor)
        self.root = QVBoxLayout(self)
        self.step_text = label("", "overviewTitle")
        self.root.addWidget(self.step_text)
        self.stack = QStackedWidget()
        self.root.addWidget(self.stack, 1)
        self.build_first()
        snapshot = {}
        if row:
            raw = dao.contract_document(actor, row[0])
            if raw:
                snapshot = json.loads(raw)
                if not isinstance(snapshot, dict):
                    raise ValueError("Nội dung hợp đồng không hợp lệ.")
            if row[6] == "Chưa ký":
                data = merge_draft(snapshot, self.prefill(row[9]), self.template)
            else:
                # No live schedule/package or template lookup for signed/cancelled contracts.
                data = snapshot
                self.legacy = data.get("_format") != 7
        else:
            data = {
                **ContractFields.defaults_v7(),
                **self.template,
                **self.prefill(self.booking.currentData()),
            }
        self.document = ContractFields(data, legacy=self.legacy)
        body = QWidget()
        fields = QVBoxLayout(body)
        fields.addWidget(self.document, 1)
        self.document.payment_layout.addWidget(label("Điều khoản bổ sung (nếu có)", "overviewSection"))
        self.terms = QPlainTextEdit(row[8] or "" if row else "")
        self.terms.setFixedHeight(90)
        self.document.payment_layout.addWidget(self.terms)
        self.document.payment_layout.addStretch()
        self.stack.addWidget(body)
        review_body = QWidget()
        review = QVBoxLayout(review_body)
        self.missing = label("", "overviewMuted")
        review.addWidget(self.missing)
        self.viewer = QTextBrowser()
        self.viewer.setStyleSheet("background:white;color:#181818;")
        review.addWidget(self.viewer, 1)
        self.stack.addWidget(review_body)
        self.feedback = label("", "overviewMuted")
        self.root.addWidget(self.feedback)
        controls = QHBoxLayout()
        close = QPushButton("Đóng")
        close.clicked.connect(self.reject)
        controls.addWidget(close)
        controls.addStretch()
        self.back = QPushButton("Quay lại")
        self.back.clicked.connect(lambda: self.set_step(self.stack.currentIndex() - 1))
        self.next = QPushButton("Tiếp tục", objectName="overviewPrimary")
        self.next.clicked.connect(self.advance)
        self.save_button = QPushButton("Lưu hợp đồng", objectName="overviewPrimary")
        self.save_button.clicked.connect(self.save)
        for widget in (self.back, self.next, self.save_button):
            controls.addWidget(widget)
        self.root.addLayout(controls)
        self.booking.currentIndexChanged.connect(self.change_booking)
        self.previous_index = self.booking.currentIndex()
        self.set_step(0)
        self.update_summary(data)

    def prefill(self, key):
        if key not in self.prefilled:
            self.prefilled[key] = dao.contract_prefill(self.actor, key)
        return self.prefilled[key]

    def build_first(self):
        row = self.row
        body = QWidget()
        layout = QVBoxLayout(body)
        form = QFormLayout()
        self.booking = QComboBox()
        self.code = QLineEdit(maxLength=50)
        self.amount = QLineEdit(maxLength=25)
        self.state = QComboBox()
        self.state.addItems(dao.CONTRACT_STATES)
        self.signed = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="dd/MM/yyyy")
        self.has_date = QCheckBox("Có ngày ký")
        self.signed.setEnabled(False)
        self.has_date.toggled.connect(self.signed.setEnabled)
        self.options = []
        if row:
            self.booking.addItem(f"Lịch #{row[9]} · {row[2]} · {row[3]}", row[9])
            self.booking.setEnabled(False)
            self.code.setText(row[1] or "")
            self.amount.setText(format_price(row[4]).removesuffix(" ₫"))
            self.state.setCurrentText(row[6] or "Chưa ký")
            if row[7]:
                self.signed.setDate(QDate(row[7].year, row[7].month, row[7].day))
                self.has_date.setChecked(True)
        else:
            self.code.setText(dao.next_contract_code(self.actor))
            self.options = dao.booking_options(self.actor)
            if not self.options:
                raise ValueError("Chưa có lịch chụp đủ điều kiện tạo hợp đồng.")
            for key, customer, package, day, _ in self.options:
                self.booking.addItem(f"#{key} · {customer} · {package} · {day:%d/%m/%Y}", key)
            self.amount.setText(format_price(self.options[0][4]).removesuffix(" ₫"))
        self.state.currentTextChanged.connect(lambda text: self.has_date.setChecked(text == "Đã ký"))
        if self.actor.get("Quyen")!="Admin":
            self.state.setCurrentText("Chưa ký")
            self.state.setEnabled(False)
            self.has_date.setChecked(False)
            self.has_date.setEnabled(False)
        date_row = QWidget()
        dates = QHBoxLayout(date_row)
        dates.setContentsMargins(0, 0, 0, 0)
        dates.addWidget(self.has_date)
        dates.addWidget(self.signed)
        for caption, field in (
            ("Lịch chụp", self.booking),
            ("Số hợp đồng", self.code),
            ("Tổng giá trị (₫)", self.amount),
            ("Trạng thái", self.state),
            ("Ngày ký", date_row),
        ):
            form.addRow(caption, field)
        layout.addLayout(form)
        self.booking_summary = label("", "overviewSection")
        layout.addWidget(self.booking_summary)
        if self.original_status == "Chưa ký":
            refresh = QPushButton("Nạp lại thông tin từ lịch và gói chụp")
            refresh.clicked.connect(self.refresh_booking)
            layout.addWidget(refresh)
        if self.original_status in ("Đã ký", "Đã hủy"):
            layout.addWidget(
                label(
                    "Đang mở nội dung đã lưu. Thông tin không tự cập nhật từ gói chụp hay mẫu studio.",
                    "overviewMuted",
                )
            )
        layout.addStretch()
        self.stack.addWidget(body)

    def update_summary(self, data):
        self.booking_summary.setText(
            "\n".join(
                [
                    f"Khách hàng · {data.get('customer') or 'Chưa xác nhận'}",
                    f"Gói · {data.get('package') or 'Chưa xác nhận'}",
                    f"Lịch · {data.get('shoot_date') or 'Chưa xác nhận'}  {data.get('start') or ''} – {data.get('end') or ''}",
                    f"Địa điểm · {data.get('location') or 'Chưa xác nhận'}",
                    f"Ê-kíp · {data.get('crew') or 'Chưa phân công / chưa xác nhận'}",
                ]
            )
        )

    def change_booking(self, index):
        if self.row or index < 0:
            return
        try:
            data = self.prefill(self.booking.currentData())
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            self.booking.blockSignals(True)
            self.booking.setCurrentIndex(self.previous_index)
            self.booking.blockSignals(False)
            return
        self.previous_index = index
        self.amount.setText(format_price(self.options[index][4]).removesuffix(" ₫"))
        self.document.apply({**ContractFields.defaults_v7(), **self.template, **data})
        self.terms.clear()
        self.update_summary(data)
        self.feedback.clear()

    def refresh_booking(self):
        if self.original_status != "Chưa ký":
            return
        try:
            data = dao.contract_prefill(self.actor, self.booking.currentData())
            current = self.document.values(parse_price(self.amount.text()))
            self.document.apply({**current, **data, "_format": 7})
            self.update_summary(data)
            self.feedback.setText("Đã nạp lại lịch và sản phẩm bàn giao. Kiểm tra trước khi lưu.")
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))

    def set_step(self, index):
        self.stack.setCurrentIndex(index)
        self.step_text.setText(
            ("1 / 3  ·  Chọn lịch chụp", "2 / 3  ·  Kiểm tra thông tin", "3 / 3  ·  Xem trước hợp đồng")[
                index
            ]
        )
        self.back.setEnabled(index > 0)
        self.next.setVisible(index < 2)
        self.save_button.setVisible(index == 2)

    def collect(self):
        total = parse_price(self.amount.text())
        code = self.code.text().strip()
        if not code or not code.isascii():
            raise ValueError("Nhập số hợp đồng không dấu.")
        signed = self.signed.date().toPyDate() if self.has_date.isChecked() else None
        status = self.state.currentText()
        if status == "Đã ký" and signed is None:
            raise ValueError("Hợp đồng đã ký cần ngày ký.")
        return total, code, signed, status, self.document.values(total)

    def advance(self):
        try:
            if self.stack.currentIndex() == 0:
                parse_price(self.amount.text())
                self.set_step(1)
            else:
                total, code, signed, status, values = self.collect()
                important = (
                    "customer",
                    "phone",
                    "studio_rep",
                    "package",
                    "shoot_date",
                    "start",
                    "end",
                    "location",
                    "crew",
                    "delivery",
                )
                missing = [k for k in important if not str(values.get(k) or "").strip()]
                if not values.get("video_count"):
                    missing.extend(k for k in ("original_mode", "retouch_count") if not values.get(k))
                if not any(
                    values.get(k)
                    for k in ("original_days", "retouch_days", "video_days", "delivery_deadline")
                ):
                    missing.append("delivery_days")
                labels = {key: caption for _, fields in ContractFields.GROUPS for key, caption in fields}
                labels["delivery_days"] = "Thời gian bàn giao"
                self.missing.setText(
                    "Cần kiểm tra: " + ", ".join(labels.get(k, k) for k in missing)
                    if missing
                    else "Kiểm tra nội dung trước khi lưu."
                )
                self.viewer.setHtml(
                    contract_html(code, signed, total, self.terms.toPlainText(), status, values)
                )
                self.set_step(2)
            self.feedback.clear()
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))

    def save(self):
        try:
            total, code, signed, status, values = self.collect()
            dao.save_contract(
                self.actor,
                self.row[0] if self.row else None,
                self.booking.currentData(),
                code,
                signed,
                total,
                self.terms.toPlainText(),
                status,
                json.dumps(values, ensure_ascii=False),
            )
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
        else:
            self.accept()
