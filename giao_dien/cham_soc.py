from datetime import datetime, timedelta, timezone

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QDialog, QFormLayout, QHBoxLayout,
    QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import STYLE, populate, table
from xu_ly import cham_soc_dao as dao


def open_customer_care(parent, actor, customer=None):
    dialog = CustomerCare(parent, actor, customer)
    dialog.exec()


class CustomerCare(QDialog):
    def __init__(self, parent, actor, customer):
        super().__init__(parent, objectName="overviewDialog")
        self.actor = actor
        self.customer = customer
        self.rows = []
        self.setWindowTitle(f"Chăm sóc · {customer[1]}" if customer else "Lịch hẹn chăm sóc khách hàng")
        self.setStyleSheet(STYLE)
        self.resize(880, 520)
        layout = QVBoxLayout(self)
        actions = QHBoxLayout()
        refresh = QPushButton("Làm mới")
        refresh.clicked.connect(self.reload)
        actions.addWidget(refresh)
        if customer:
            add = QPushButton("+ Ghi nhận liên hệ", objectName="overviewPrimary")
            add.clicked.connect(self.add)
            actions.addWidget(add)
        self.done = QPushButton("Đánh dấu đã liên hệ")
        self.done.clicked.connect(self.complete)
        actions.addWidget(self.done)
        actions.addStretch()
        layout.addLayout(actions)
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.listing = table(("Khách hàng", "Kênh", "Ngày ghi", "Hẹn liên hệ", "Trạng thái", "Người ghi"))
        self.listing.itemSelectionChanged.connect(self.show_details)
        layout.addWidget(self.listing, 1)
        self.note = QPlainTextEdit()
        self.note.setReadOnly(True)
        self.note.setMaximumHeight(100)
        self.note.setPlaceholderText("Chọn một dòng để xem nội dung liên hệ.")
        layout.addWidget(self.note)
        self.reload()

    def reload(self):
        try:
            self.rows = dao.interactions(self.actor, self.customer[0] if self.customer else None)
        except ERRORS as exc:
            self.rows = []
            self.feedback.setText(error_message(exc))
        else:
            self.feedback.setText(f"{len(self.rows)} mục" if self.rows else "Chưa có dữ liệu chăm sóc.")
        today = datetime.now(timezone(timedelta(hours=7))).date()
        cells = []
        for _, name, channel, _, created, due, done, author in self.rows:
            status = "Đã liên hệ" if done else "Quá hạn" if due and due < today else "Chờ liên hệ" if due else "Đã ghi nhận"
            cells.append((name, channel, created.strftime("%d/%m/%Y %H:%M"),
                          due.strftime("%d/%m/%Y") if due else "—", status, author))
        self.listing.clearSelection()
        self.listing.setCurrentCell(-1, -1)
        populate(self.listing, cells)
        self.show_details()

    def show_details(self):
        index = self.listing.currentRow()
        row = self.rows[index] if 0 <= index < len(self.rows) else None
        self.note.setPlainText(row[3] if row else "")
        self.done.setEnabled(bool(row and row[5] and not row[6]))

    def complete(self):
        index = self.listing.currentRow()
        if not 0 <= index < len(self.rows):
            return
        try:
            dao.complete(self.actor, self.rows[index][0])
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
        else:
            self.reload()

    def add(self):
        editor = QDialog(self)
        editor.setWindowTitle("Ghi nhận trao đổi")
        editor.setMinimumWidth(440)
        form = QFormLayout(editor)
        channel = QComboBox()
        channel.addItems(dao.CHANNELS)
        note = QPlainTextEdit()
        note.setPlaceholderText("Ví dụ khách muốn tư vấn thêm gói chụp gia đình.")
        has_due = QCheckBox("Hẹn liên hệ lại")
        day = datetime.now(timezone(timedelta(hours=7))).date()
        due = QDateEdit(QDate(day.year, day.month, day.day), calendarPopup=True, displayFormat="dd/MM/yyyy")
        due.setEnabled(False)
        has_due.toggled.connect(due.setEnabled)
        error = QLabel()
        error.setWordWrap(True)
        error.setTextFormat(Qt.TextFormat.PlainText)
        save = QPushButton("Lưu", objectName="overviewPrimary")
        form.addRow("Kênh liên hệ", channel)
        form.addRow("Nội dung", note)
        form.addRow(has_due, due)
        form.addRow(error)
        form.addRow(save)

        def submit():
            try:
                dao.add_interaction(self.actor, self.customer[0], channel.currentText(),
                                    note.toPlainText(), due.date().toPyDate() if has_due.isChecked() else None)
            except ERRORS as exc:
                error.setText(error_message(exc))
            else:
                editor.accept()

        save.clicked.connect(submit)
        if editor.exec() == QDialog.DialogCode.Accepted:
            self.reload()
