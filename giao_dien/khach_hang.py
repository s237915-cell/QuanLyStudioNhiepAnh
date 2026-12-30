from datetime import datetime, timedelta, timezone

import pyodbc
from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from giao_dien.tong_quan import label, line_icon
from xu_ly import cham_soc_dao
from xu_ly.khach_hang_dao import KhachHangDAO


class FormKhachHang(QDialog):
    def __init__(self, parent=None, du_lieu=None):
        super().__init__(parent)

        self.du_lieu = du_lieu
        self.setWindowTitle("Thông tin khách hàng")
        self.setMinimumWidth(480)
        self.setModal(True)

        self.setStyleSheet("""
            QDialog {
                background-color: #171717;
            }
            QLabel {
                color: #c6c6c6;
                font-size: 11px;
            }
            QLineEdit, QTextEdit {
                background-color: #242424;
                color: #f2f2f2;
                border: 1px solid #363636;
                border-radius: 7px;
                padding: 9px;
                selection-background-color: #505050;
                font-size: 11px;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #dc952f;
            }
            QPushButton {
                background-color: #2c2c2c;
                color: #edab4b;
                border: 1px solid #505050;
                border-radius: 7px;
                padding: 9px 17px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #505050;
            }
        """)

        self.tao_giao_dien()

        if du_lieu:
            self.nap_du_lieu(du_lieu)

    def tao_giao_dien(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(13)

        tieu_de = QLabel("CHỈNH SỬA KHÁCH HÀNG" if self.du_lieu else "THÊM KHÁCH HÀNG MỚI")
        tieu_de.setStyleSheet("""
            color: #edab4b;
            font-size: 17px;
            font-weight: 800;
            letter-spacing: 1px;
        """)
        layout.addWidget(tieu_de)

        mo_ta = QLabel("Thông tin có dấu * là thông tin bắt buộc.")
        mo_ta.setStyleSheet("color: #929292; font-size: 10px;")
        layout.addWidget(mo_ta)

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.txt_ho_ten = QLineEdit()
        self.txt_ho_ten.setPlaceholderText("Nhập họ và tên khách hàng")

        self.txt_sdt = QLineEdit()
        self.txt_sdt.setPlaceholderText("Nhập số điện thoại")

        self.txt_email = QLineEdit()
        self.txt_email.setPlaceholderText("Nhập địa chỉ email")

        self.txt_dia_chi = QLineEdit()
        self.txt_dia_chi.setPlaceholderText("Nhập địa chỉ")

        self.txt_ghi_chu = QTextEdit()
        self.txt_ghi_chu.setPlaceholderText("Ghi chú thêm về khách hàng")
        self.txt_ghi_chu.setFixedHeight(85)

        cac_truong = [
            ("Họ và tên *", self.txt_ho_ten),
            ("Số điện thoại", self.txt_sdt),
            ("Email", self.txt_email),
            ("Địa chỉ", self.txt_dia_chi),
            ("Ghi chú", self.txt_ghi_chu),
        ]

        for dong, (nhan, truong) in enumerate(cac_truong):
            label = QLabel(nhan)
            form.addWidget(label, dong, 0, Qt.AlignmentFlag.AlignTop)
            form.addWidget(truong, dong, 1)

        layout.addLayout(form)

        nut_xac_nhan = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        nut_xac_nhan.button(QDialogButtonBox.StandardButton.Save).setText("Lưu thông tin")
        nut_xac_nhan.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy")

        nut_xac_nhan.accepted.connect(self.kiem_tra_du_lieu)
        nut_xac_nhan.rejected.connect(self.reject)
        layout.addWidget(nut_xac_nhan)

    def nap_du_lieu(self, du_lieu):
        # Thu tu du lieu: MaKH, HoTen, SDT, Email, DiaChi, GhiChu, NgayTao
        self.txt_ho_ten.setText(str(du_lieu[1] or ""))
        self.txt_sdt.setText(str(du_lieu[2] or ""))
        self.txt_email.setText(str(du_lieu[3] or ""))
        self.txt_dia_chi.setText(str(du_lieu[4] or ""))
        self.txt_ghi_chu.setPlainText(str(du_lieu[5] or ""))

    def kiem_tra_du_lieu(self):
        ho_ten = self.txt_ho_ten.text().strip()
        sdt = self.txt_sdt.text().strip()
        email = self.txt_email.text().strip()

        if not ho_ten:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập họ và tên khách hàng.")
            self.txt_ho_ten.setFocus()
            return

        if len(ho_ten) > 200:
            QMessageBox.warning(self, "Thông tin không hợp lệ", "Họ tên không được vượt quá 200 ký tự.")
            return

        if len(sdt) > 15:
            QMessageBox.warning(
                self, "Thông tin không hợp lệ", "Số điện thoại không được vượt quá 15 ký tự."
            )
            return

        if len(email) > 100:
            QMessageBox.warning(self, "Thông tin không hợp lệ", "Email không được vượt quá 100 ký tự.")
            return

        self.accept()

    def lay_du_lieu(self):
        return {
            "HoTen": self.txt_ho_ten.text().strip(),
            "SDT": self.txt_sdt.text().strip(),
            "Email": self.txt_email.text().strip(),
            "DiaChi": self.txt_dia_chi.text().strip(),
            "GhiChu": self.txt_ghi_chu.toPlainText().strip(),
        }


def local_now():
    return datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None)


def show_date(value):
    return value.strftime("%d/%m/%Y") if value else "—"


def show_time(value):
    return value.strftime("%H:%M") if value else "—"


def money(value):
    return f"{value:,.0f}".replace(",", ".") + " ₫"


ERRORS = (pyodbc.Error, ConnectionError, PermissionError, RuntimeError, ValueError)


def avatar(name, size):
    parts = (name or "?").split() or ["?"]
    initials = parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")
    badge = label(initials.upper())
    badge.setFixedSize(size, size)
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge.setStyleSheet(
        f"background:#48331e;color:#ffd08a;border-radius:{size//2}px;font:bold {size//3}px;"
    )
    return badge


def action(text, callback, primary=False):
    button = QPushButton(text, objectName="customerPrimary" if primary else "")
    button.clicked.connect(callback)
    return button


def stack(parent):
    box = QVBoxLayout(parent)
    box.setContentsMargins(12, 12, 12, 12)
    box.setSpacing(8)
    return box


from xu_ly.phan_quyen import allows
from xu_ly.khach_hang_dao import save_customer as save_checked_customer

class KhachHangPage(QWidget):
    def __init__(self, parent=None, account=None, book=None):
        super().__init__(parent)
        self.account = account or {}
        self.admin = self.account.get("Quyen") == "Admin"
        self.book = book
        self.selected = self.profile_data = None
        self.setStyleSheet(CUSTOMER_STYLE)
        self.setup()
        self.tai_du_lieu()

    def setup(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        stats = QHBoxLayout()
        self.metrics = []
        titles = [
            ("Tổng khách hàng", "people", "#f8b552"),
            ("Có lịch sắp tới", "calendar", "#84bafa"),
            ("Ảnh chưa bàn giao", "image", "#81ddbd"),
        ]
        if self.admin:
            titles.append(("Còn công nợ", "wallet", "#fa958e"))
        for title, icon, color in titles:
            tile = QFrame(objectName="customerPanel")
            row = QHBoxLayout(tile)
            mark = label("")
            mark.setPixmap(line_icon(icon, color).pixmap(24, 24))
            row.addWidget(mark)
            info = QVBoxLayout()
            info.setSpacing(1)
            info.addWidget(label(title, "customerMuted"))
            count = label("—", "customerTitle")
            info.addWidget(count)
            self.metrics.append(count)
            row.addLayout(info, 1)
            stats.addWidget(tile, 1)
        root.addLayout(stats)
        controls = QHBoxLayout()
        self.search = QLineEdit(placeholderText="Tìm tên, mã, số điện thoại hoặc email…")
        self.search.setClearButtonEnabled(True)
        self.delay = QTimer(self, singleShot=True, interval=180)
        self.delay.timeout.connect(self.render)
        self.search.textChanged.connect(lambda: self.delay.start())
        controls.addWidget(self.search, 1)
        self.filter = QComboBox()
        self.filter.addItems(
            [
                "Tất cả",
                "Có lịch sắp tới",
                "Ảnh chưa bàn giao",
                "Chưa từng đặt lịch",
            ]
        )
        if self.admin:
            self.filter.addItem("Còn công nợ")
        self.filter.currentIndexChanged.connect(self.render)
        controls.addWidget(self.filter)
        controls.addWidget(action("Làm mới", self.tai_du_lieu))
        controls.addWidget(action("+ Thêm khách hàng", self.them_khach_hang, True))
        root.addLayout(controls)
        columns = QHBoxLayout()
        columns.setSpacing(12)
        root.addLayout(columns, 1)
        left = QFrame(objectName="customerPanel")
        listing = stack(left)
        self.message = label("", "customerHeading")
        listing.addWidget(self.message)
        self.bang = QListWidget()
        self.bang.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.bang.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.bang.setSpacing(2)
        self.bang.currentRowChanged.connect(self.select_customer)
        self.bang.itemActivated.connect(lambda: self.open_profile())
        listing.addWidget(self.bang)
        columns.addWidget(left, 4)
        side = QFrame(objectName="customerPanel")
        columns.addWidget(side, 6)
        panel = stack(side)
        self.head = QHBoxLayout()
        self.badge = avatar("?", 50)
        self.head.addWidget(self.badge)
        self.profile_name = label("", "customerTitle")
        self.head.addWidget(self.profile_name, 1)
        self.more = QPushButton("•••")
        self.more.setAccessibleName("Thao tác khác")
        menu = QMenu(self.more)
        menu.addAction("Mở hồ sơ", self.open_profile)
        if self.admin:
            menu.addSeparator()
            menu.addAction("Xóa khách hàng…", self.xoa_khach_hang)
        self.more.setMenu(menu)
        self.head.addWidget(self.more)
        panel.addLayout(self.head)
        self.profile_contact = label("", "customerMuted")
        self.profile_contact.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        panel.addWidget(self.profile_contact)
        buttons = QHBoxLayout()
        self.action_buttons = [self.more]
        if self.admin and callable(self.book):
            self.action_buttons.append(action("+ Tạo lịch chụp", self.create_booking, True))
        self.action_buttons.append(action("Sửa thông tin", self.sua_khach_hang))
        self.action_buttons.append(action("Sao chép SĐT", self.copy_phone))
        for button in self.action_buttons[1:]:
            buttons.addWidget(button)
        panel.addLayout(buttons)
        self.summary = label("", "customerName")
        self.summary.setStyleSheet("background:#28292d;padding:9px;border-radius:7px;")
        panel.addWidget(self.summary)
        self.tabs = QTabWidget()
        names = ["Lịch chụp", "Album ảnh"]
        if self.admin:
            names.extend(["Hợp đồng && thu tiền", "Chăm sóc"])
        elif allows(self.account,"customers"):
            names.append("Chăm sóc")
        for title in names:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            self.tabs.addTab(scroll, title)
        self.tabs.currentChanged.connect(self.show_tab)
        panel.addWidget(self.tabs, 1)

    def tai_du_lieu(self):
        self.load_failed = False
        try:
            self.rows = KhachHangDAO.danh_sach_ho_so(self.account, local_now())
        except ERRORS:
            self.rows = []
            self.load_failed = True
        for value, index in zip(self.metrics, [None, 7, 11, 12]):
            total = len(self.rows) if index is None else sum(bool(r[index]) for r in self.rows)
            value.setText("—" if self.load_failed else str(total))
        self.render()

    def render(self):
        self.delay.stop()
        old = self.selected[0] if self.selected else None
        term = self.search.text().strip().casefold()
        test = (lambda r: True, lambda r: r[7], lambda r: r[11], lambda r: not r[10], lambda r: r[12])[
            self.filter.currentIndex()
        ]
        self.visible_rows = [
            r
            for r in self.rows
            if test(r) and any(term in str(x or "").casefold() for x in (*r[:4], f"KH{r[0]}"))
        ]
        self.bang.blockSignals(True)
        self.bang.clear()
        current = 0
        for i, r in enumerate(self.visible_rows):
            if r[0] == old:
                current = i
            item = QListWidgetItem(self.bang)
            item.setSizeHint(QSize(0, 78))
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, str(r[1]))
            item.setToolTip(f"{r[1]} · {r[2] or '—'}")
            widget = QWidget()
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            row = QHBoxLayout(widget)
            row.addWidget(avatar(r[1], 38))
            details = QVBoxLayout()
            details.addWidget(label(r[1], "customerHeading"))
            details.addWidget(label(r[2] or "Chưa có SĐT", "customerMuted"))
            row.addLayout(details, 1)
            date = label(
                r[7].strftime("%d/%m") + " · " + show_time(r[8]) if r[7] else ("Không có lịch sắp tới" if r[10] else "Chưa có lịch"),
                "customerMuted",
            )
            date.setWordWrap(False)
            row.addWidget(date)
            self.bang.setItemWidget(item, widget)
        self.bang.setCurrentRow(current if self.visible_rows else -1)
        self.bang.blockSignals(False)
        self.message.setText(
            "Không tải được dữ liệu. Hãy làm mới."
            if self.load_failed
            else (
                f"Danh sách khách hàng  ·  {len(self.visible_rows)}"
                if self.visible_rows
                else "Không có khách hàng phù hợp."
            )
        )
        self.select_customer()

    def select_customer(self):
        i = self.bang.currentRow()
        r = self.visible_rows[i] if 0 <= i < len(self.visible_rows) else None
        self.selected = r
        self.profile_data = None
        for b in self.action_buttons:
            b.setEnabled(bool(r))
        self.action_buttons[-1].setEnabled(bool(r and r[2]))
        self.summary.hide()
        self.badge.hide()
        self.profile_name.setText("Chưa chọn khách hàng")
        self.profile_contact.clear()
        for idx in range(self.tabs.count()):
            self.tabs.widget(idx).setWidget(QWidget())
        if r:
            self.head.removeWidget(self.badge)
            self.badge.deleteLater()
            self.badge = avatar(r[1], 50)
            self.head.insertWidget(0, self.badge)
            self.profile_name.setText(f"{r[1]}  ·  KH{r[0]}")
            self.profile_contact.setText(f"{r[2] or 'Chưa có SĐT'}   ·   {r[3] or 'Chưa có email'}")
            try:
                self.profile_data = KhachHangDAO.chi_tiet_ho_so(self.account, r[0])
            except ERRORS:
                pass
            if self.admin and self.profile_data:
                signed = [c for c in self.profile_data[2] if c[1] == "Đã ký"]
                paid = sum(c[3] for c in signed)
                due = sum(max(0, c[2] - c[3]) for c in signed)
                self.summary.setText(
                    f"Đã thu   {money(paid)}       ·       Còn lại   {money(due)}"
                    if signed
                    else "Chưa có hợp đồng đã ký"
                )
                self.summary.setToolTip("Tổng trên các hợp đồng đã ký")
                self.summary.show()
        self.show_tab()

    def show_tab(self):
        idx = self.tabs.currentIndex()
        scroll = self.tabs.widget(idx)
        body = QWidget()
        box = stack(body)
        if not self.selected:
            box.addWidget(label("Chọn khách để xem hồ sơ.", "customerMuted"))
        elif self.tabs.tabText(idx)=="Chăm sóc" and allows(self.account,"customers"):
            self.care(box)
        elif not self.profile_data:
            box.addWidget(label("Chưa tải được hồ sơ. Bấm Làm mới để thử lại."))
        else:
            rows = self.profile_data[idx]
            if not rows:
                box.addWidget(
                    label(
                        ("Chưa có lịch chụp.", "Chưa có album ảnh.", "Chưa có hợp đồng.")[idx],
                        "customerMuted",
                    )
                )
            for row in rows:
                tile = QFrame(objectName="customerRow")
                card = stack(tile)
                box.addWidget(tile)
                if idx == 0:
                    day, hour, package, status, place = row
                    card.addWidget(label(f"{show_date(day)}  ·  {show_time(hour)}", "customerName"))
                    card.addWidget(
                        label(f"{package}  ·  {status or 'Chưa cập nhật'}", "customerHeading")
                    )
                    if place:
                        card.addWidget(label(place, "customerMuted"))
                elif idx == 1:
                    self.album(card, row)
                elif self.admin:
                    code, status, total, paid = row
                    card.addWidget(
                        label(f"{code or 'Chưa có số hợp đồng'}  ·  {status or '—'}", "customerHeading")
                    )
                    card.addWidget(
                        label(f"Giá trị {money(total)}   ·   Đã thu {money(paid)}", "customerMuted")
                    )
                    if status == "Đã ký":
                        card.addWidget(label(f"Còn lại {money(max(0,total-paid))}", "customerName"))
        box.addStretch()
        scroll.setWidget(body)
        scroll.verticalScrollBar().setValue(0)

    def album(self, card, row):
        from giao_dien.ho_so_studio import thumbnail

        name, status, day, key, count, path = row
        cover = label("Chưa có ảnh bìa" if not path else "Không đọc được ảnh bìa", "customerMuted")
        cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cover.setStyleSheet("background:#141417;border-radius:7px;")
        cover.setFixedHeight(185 if path else 68)
        cover.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        if path:
            image = thumbnail(path, max(260, self.tabs.width() - 75), 185, self.devicePixelRatioF())
            if not image.isNull():
                cover.setPixmap(image)
        card.addWidget(cover)
        card.addWidget(label(name, "customerHeading"))
        footer = QHBoxLayout()
        footer.addWidget(
            label(f"{count} ảnh  ·  {show_date(day)}  ·  {status or '—'}", "customerMuted"), 1
        )
        opener = getattr(self.window(), "mo_album_cua_lich", None)
        if callable(opener):
            footer.addWidget(action("Mở album →", lambda _, k=key: opener(k)))
        card.addLayout(footer)

    def care(self, box):
        box.addWidget(action("Quản lý liên hệ và lịch hẹn", self.manage_care))
        try:
            records = cham_soc_dao.interactions(self.account, self.selected[0])
        except ERRORS:
            box.addWidget(label("Không tải được lịch sử chăm sóc. Kiểm tra kết nối và quyền truy cập."))
            return
        if not records:
            box.addWidget(label("Chưa có liên hệ nào.", "customerMuted"))
        for _, _, channel, note, created, due, done, author in records:
            tile = QFrame(objectName="customerRow")
            card = stack(tile)
            card.addWidget(label(f"{channel} · {show_date(created)} · {author}", "customerHeading"))
            card.addWidget(label(note, "customerMuted"))
            if due:
                card.addWidget(
                    label(("Đã liên hệ" if done else "Hẹn liên hệ · " + show_date(due)), "customerName")
                )
            box.addWidget(tile)

    def manage_care(self):
        from giao_dien.cham_soc import open_customer_care

        if allows(self.account,"customers") and self.selected:
            open_customer_care(self, self.account, self.selected)
            self.show_tab()

    def open_profile(self):
        if not self.selected:
            return
        r = self.selected
        dialog = QDialog(self)
        dialog.setWindowTitle("Hồ sơ khách hàng")
        dialog.resize(480, 330)
        layout = stack(dialog)
        layout.addWidget(label(self.profile_name.text(), "customerTitle"))
        layout.addWidget(label(self.profile_contact.text()))
        layout.addWidget(label(f"Địa chỉ · {r[4] or '—'}\nNgày tạo · {show_date(r[6])}"))
        note = QTextEdit(readOnly=True)
        note.setPlainText(r[5] or "Chưa có ghi chú.")
        layout.addWidget(note)
        layout.addWidget(action("Đóng", dialog.accept))
        dialog.exec()

    def copy_phone(self):
        if self.selected and self.selected[2]:
            QApplication.clipboard().setText(self.selected[2])
            self.message.setText("Đã sao chép số điện thoại.")

    def create_booking(self):
        if self.admin and self.selected and self.book(self.selected[0]):
            self.tai_du_lieu()

    def them_khach_hang(self):
        self.save_customer()

    def sua_khach_hang(self):
        if self.selected:
            self.save_customer(self.selected)

    def save_customer(self, customer=None):
        form = FormKhachHang(self, customer)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        data = form.lay_du_lieu()
        values = [data[key] for key in ("HoTen", "SDT", "Email", "DiaChi", "GhiChu")]
        try:
            save_checked_customer(self.account,customer[0] if customer else None,*values)
            saved=True
        except ERRORS as exc:
            QMessageBox.warning(self,"Chưa lưu được hồ sơ",str(exc))
            return
        if saved:
            if customer is None:
                self.search.clear()
                self.filter.setCurrentIndex(0)
            self.tai_du_lieu()
            if not self.load_failed:
                self.message.setText("Đã lưu hồ sơ khách hàng.")
        else:
            QMessageBox.warning(self, "Chưa lưu được hồ sơ", "Kiểm tra dữ liệu và kết nối SQL Server.")

    def xoa_khach_hang(self):
        if not self.admin or not self.selected:
            return
        customer = self.selected
        answer = QMessageBox.question(
            self,
            "Xóa khách hàng",
            f"Xóa hồ sơ của {customer[1]}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            saved, error = KhachHangDAO.xoa_ho_so_an_toan(self.account, customer[0])
            if saved:
                self.tai_du_lieu()
            else:
                QMessageBox.warning(self, "Không thể xóa khách hàng", error)


CUSTOMER_STYLE = """
QDialog { background: #171717; color: #f2f2f2; }
QFrame#customerHero {
    background: #1b1b1b;
    border: 1px solid #505050; border-radius: 10px;
}
QFrame#customerPanel { background: #1b1b1b; border: 1px solid #363636; border-radius: 10px; }
QLabel#customerTitle { color: #edab4b; font-size: 18px; font-weight: bold; }
QLabel#customerName { color: #edab4b; font-size: 15px; font-weight: bold; }
QLabel#customerMuted, QLabel#customerDetail { color: #c6c6c6; }
QPushButton, QLineEdit, QComboBox {
    padding: 7px; color: #f2f2f2; background: #242424;
    border: 1px solid #505050; border-radius: 6px;
}
QPushButton:hover, QLineEdit:focus, QComboBox:focus { border-color: #dc952f; }
QPushButton:disabled { color: #929292; border-color: #363636; }
QPushButton#customerPrimary {
    color: #101010; font-weight: bold;
    background: #dc952f;
}
QPushButton#customerPrimary:disabled { color: #adadad; background: #505050; }
QMenu, QComboBox QAbstractItemView { background: #242424; color: #f2f2f2; }
QTableWidget { background: #171717; alternate-background-color: #242424; color: #f2f2f2;
    border: 1px solid #363636; selection-background-color: #35291a; }
QHeaderView::section { background: #2c2c2c; color: #edab4b; border: none; padding: 8px; }
QTabWidget::pane { border: 1px solid #363636; }
QTabBar::tab { background: #242424; color: #c6c6c6; padding: 6px 8px; }
QTabBar::tab:selected { background: #35291a; color: #f2f2f2; }
QScrollArea { background: #1b1b1b; }
"""
CUSTOMER_STYLE += """
QFrame#customerPanel {background:#1b1c20;border:1px solid #35363b;border-radius:12px;}
QFrame#customerRow {background:#242529;border-radius:9px;}
QLabel {color:#efeff2;background:transparent;}
QLabel#customerTitle {color:#fafafa;font-size:21px;}
QLabel#customerHeading {font-size:14px;font-weight:bold;}
QListWidget {background:transparent;border:none;outline:none;}
QListWidget::item {background:#242529;border:1px solid #333438;border-radius:10px;}
QListWidget::item:hover {border-color:#77787c;}
QListWidget::item:selected {background:#392918;border-color:#f4ae40;}
QTabWidget::pane {border:none;border-top:1px solid #424349;}
QTabBar::tab {background:transparent;padding:10px 7px;}
QTabBar::tab:selected {color:#ffc165;background:transparent;border-bottom:2px solid #f6b449;}
QScrollArea, QScrollArea > QWidget > QWidget {background:#1b1c20;}
QPushButton#customerPrimary {background:#ffb441;border:none;padding:9px;}
QPushButton#customerPrimary:hover {background:#ffc569;}
QMenu {background:#252529;color:white;}
QMenu::item:selected {background:#513818;}
"""
