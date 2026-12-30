from datetime import datetime, timedelta, timezone
from html import escape

from PyQt6.QtCore import QDate, QEasingCurve, QTime, Qt, QVariantAnimation
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QFrame,
    QHBoxLayout, QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QMenu, QMessageBox, QTabWidget, QTimeEdit, QVBoxLayout, QWidget,
)

from giao_dien.nhan_vien import AssignmentDialog, ERRORS, error_message
from giao_dien.tong_quan import STYLE, clock, label, populate, table
from xu_ly import lich_dieu_phoi as dao
from xu_ly.nhan_su import BLOCKED, CANCELLED

DAY_NAMES = ("Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy", "Chủ nhật")
COLORS = {
    dao.PENDING: "#f8c481", dao.CONFIRMED: "#8fe6d7", dao.SHOT: "#b9c8ff",
    **{status: "#ff9fb5" for status in CANCELLED},
}


def today():
    return datetime.now(timezone(timedelta(hours=7))).date()


def monday(day):
    return day - timedelta(days=day.weekday())


class WeekDay(QWidget):
    def __init__(self):
        super().__init__()
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(4, 7, 4, 1)
        self.panel = QFrame(objectName="weekDay")
        self.panel.setStyleSheet("""
            QFrame#weekDay { background: #191919; border: 1px solid #343434; border-radius: 9px; }
            QFrame#weekDay[today="true"] { border-color: #75603c; }
            QLabel#weekDate { color: #e4dcd0; font-size: 13px; font-weight: 700; }
            QLabel#weekDate[today="true"] { color: #ffca72; }
            QFrame#weekDay[active="true"] { background: #24201a; border-color: #bb823b; }
            QListWidget#weekBookings { background: transparent; border: none; }
            QListWidget#weekBookings::item { padding: 8px 6px; margin-bottom: 5px;
                background: #222222; border: 1px solid #3d3a36; border-radius: 6px; }
            QListWidget#weekBookings::item:selected { background: #342b1f; border-color: #bb823b; }
            QListWidget#weekBookings::item:hover { background: #382a1c; border-radius: 6px; }
        """)
        self.outer.addWidget(self.panel)
        self.content = QVBoxLayout(self.panel)
        self.content.setContentsMargins(7, 8, 7, 7)
        self.content.setSpacing(6)
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(165)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.motion.valueChanged.connect(self.move_panel)

    def move_panel(self, top):
        self.outer.setContentsMargins(4, top, 4, 8 - top)

    def set_active(self, active):
        self.panel.setProperty("active", active)
        style = self.panel.style()
        style.unpolish(self.panel)
        style.polish(self.panel)
        self.panel.update()
        self.motion.stop()
        self.motion.setStartValue(self.outer.contentsMargins().top())
        self.motion.setEndValue(3 if active else 7)
        self.motion.start()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.set_active(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.set_active(False)


from xu_ly.phan_quyen import allows

class LichChupPage(QWidget):
    def __init__(self, account, overview):
        super().__init__()
        self.account, self.overview = account, overview
        self.admin = account.get("Quyen") == "Admin"
        self.first = monday(today())
        self.bookings, self.shown = [], []
        self.load_error = ""
        self.setStyleSheet(STYLE + """
            QListWidget { background: #1b1828; color: #f3eafc; border: 1px solid #493a5b; border-radius: 7px; }
            QListWidget::item { padding: 7px 4px; border-bottom: 1px solid #332841; }
            QListWidget::item:selected { background: #4a365e; }
            QTabWidget::pane { border: 1px solid #3e3730; border-radius: 7px; }
            QTabBar::tab { background: #212121; color: #c6c1b9; padding: 8px 16px; }
            QTabBar::tab:selected { background: #392c1d; color: #ffce84; }
            QComboBox QAbstractItemView { background: #262626; color: #f4eee6; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        header, bar = overview.panel("overviewHero", horizontal=True)
        heading = QVBoxLayout()
        heading.addWidget(label("Lịch chụp trong tuần", "overviewTitle"))
        self.period = label("", "overviewMuted")
        heading.addWidget(self.period)
        bar.addLayout(heading, 1)
        for text, action in (
            ("‹ Tuần trước", lambda: self.move(-7)),
            ("Hôm nay", self.go_today),
            ("Tuần sau ›", lambda: self.move(7)),
            ("Làm mới", self.reload),
        ):
            button = QPushButton(text)
            button.clicked.connect(action)
            bar.addWidget(button)
        if self.admin:
            button = QPushButton("+ Tạo lịch chụp", objectName="overviewPrimary")
            button.clicked.connect(self.create)
            bar.addWidget(button)
        layout.addWidget(header)

        filters = QHBoxLayout()
        self.search = QLineEdit(placeholderText="Tìm theo khách, mã lịch hoặc gói chụp trong tuần…")
        filters.addWidget(self.search, 1)
        self.filter = QComboBox()
        self.filter.addItems(("Tất cả trạng thái", dao.PENDING, dao.CONFIRMED, "Chưa phân ê-kíp", dao.SHOT, dao.CANCEL))
        filters.addWidget(self.filter)
        self.request_button=QPushButton("Yêu cầu đặt lịch")
        self.request_button.clicked.connect(self.open_requests)
        self.request_button.setVisible(self.admin)
        filters.addWidget(self.request_button)
        layout.addLayout(filters)
        self.feedback = label("", "overviewMuted")
        layout.addWidget(self.feedback)

        tabs = QTabWidget()
        week_view = QWidget()
        columns = QHBoxLayout(week_view)
        columns.setSpacing(6)
        self.day_columns = []
        self.day_note_buttons = []
        self.day_panels = []
        self.week_notes = {}
        for i in range(7):
            column = WeekDay()
            day = column.content
            self.day_panels.append(column.panel)
            heading = label("", "weekDate")
            heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
            day.addWidget(heading)
            if self.admin:
                actions = QHBoxLayout()
                actions.setSpacing(4)
                create = QPushButton("+ Lịch")
                create.clicked.connect(lambda _, index=i: self.create_on_day(index))
                actions.addWidget(create, 1)
                note = QPushButton("Ghi chú")
                note.clicked.connect(lambda _, index=i: self.edit_day_note(index))
                actions.addWidget(note, 1)
                day.addLayout(actions)
                self.day_note_buttons.append(note)
            items = QListWidget(objectName="weekBookings")
            items.setMouseTracking(True)
            items.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            items.customContextMenuRequested.connect(
                lambda position, widget=items: self.week_booking_menu(widget, position)
            )
            items.setWordWrap(True)
            items.setAccessibleName(DAY_NAMES[i])
            items.setMinimumWidth(82)
            items.itemActivated.connect(lambda item: self.open(item.data(Qt.ItemDataRole.UserRole)))
            day.addWidget(items, 1)
            self.day_columns.append((heading, items))
            columns.addWidget(column, 1)
        tabs.addTab(week_view, "Lịch tuần")
        self.listing = table(("Mã", "Ngày", "Giờ", "Khách hàng", "Gói chụp", "Địa điểm", "Trạng thái"))
        self.listing.cellActivated.connect(lambda row, _: self.open(self.shown[row].key))
        tabs.addTab(self.listing, "Danh sách")
        layout.addWidget(tabs, 1)
        footer = QHBoxLayout()
        footer.addStretch()
        details = QPushButton("Mở chi tiết")
        details.setEnabled(False)
        details.clicked.connect(lambda: self.open_selected(tabs.currentIndex()))
        if self.admin:
            edit_note = QPushButton("Sửa ghi chú lịch")
            edit_note.setEnabled(False)
            edit_note.clicked.connect(lambda: self.edit_booking_note(self.selected_key(tabs.currentIndex())))
            footer.addWidget(edit_note)
        footer.addWidget(details)
        layout.addLayout(footer)

        def update_actions():
            selected = self.selected_key(tabs.currentIndex()) is not None
            details.setEnabled(selected)
            if self.admin:
                edit_note.setEnabled(selected)

        for _, items in self.day_columns:
            items.itemSelectionChanged.connect(lambda widget=items: self.clear_other_days(widget))
            items.itemSelectionChanged.connect(update_actions)
        self.listing.itemSelectionChanged.connect(update_actions)
        tabs.currentChanged.connect(update_actions)
        self.selection_changed = update_actions
        self.search.textChanged.connect(self.render)
        self.filter.currentIndexChanged.connect(self.render)

    def clear_other_days(self, selected):
        if selected.selectedItems():
            for _, items in self.day_columns:
                if items is not selected:
                    items.clearSelection()

    def selected_key(self, index):
        if index == 1:
            row = self.listing.currentRow()
            return self.shown[row].key if self.listing.selectedItems() and 0 <= row < len(self.shown) else None
        for _, items in self.day_columns:
            selected = items.selectedItems()
            if selected:
                return selected[0].data(Qt.ItemDataRole.UserRole)
        return None

    def open_selected(self, index):
        key = self.selected_key(index)
        if key is not None:
            self.open(key)

    def move(self, days):
        self.first += timedelta(days=days)
        self.reload()

    def go_today(self):
        self.first = monday(today())
        self.reload()

    def open_requests(self):
        # Route every entry point to the same in-window inbox.
        host=self.window()
        if hasattr(host,"open_booking_requests"):
            host.open_booking_requests()
        else:
            QMessageBox.information(self,"Yêu cầu đặt lịch","Mở chức năng từ cửa sổ quản lý studio.")

    def reload(self):
        from xu_ly.yeu_cau_dat_lich import can_review
        if not self.admin:
            try:self.request_button.setVisible(can_review(self.account))
            except ERRORS:self.request_button.hide()
        self.load_error = ""
        try:
            self.bookings = dao.week(self.account, self.first, self.first + timedelta(days=7))
        except ERRORS:
            self.bookings = []
            self.load_error = "Chưa tải được lịch từ SQL Server. Bấm Làm mới để thử lại."
        self.week_notes = {}
        if self.admin and not self.load_error:
            try:
                self.week_notes = dao.day_notes(self.account, self.first, self.first + timedelta(days=7))
            except ERRORS:
                self.load_error = "Chưa tải được ghi chú ngày. Kiểm tra cập nhật SQL."
        self.render()

    def render(self):
        term = self.search.text().strip().casefold()
        choice = self.filter.currentText()
        self.shown = [
            b for b in self.bookings
            if (not self.filter.currentIndex()
                or (choice == "Chưa phân ê-kíp" and b.status not in BLOCKED and not any(p[3] for p in b.people))
                or (choice == dao.SHOT and b.status in (dao.SHOT, "Hoàn thành", "Đã hoàn thành"))
                or (choice == dao.CANCEL and b.status in CANCELLED)
                or b.status == choice)
            and any(term in str(value or "").casefold() for value in (b.key, f"#{b.key}", b.customer, b.package))
        ]
        end = self.first + timedelta(days=6)
        scope = "Toàn studio" if allows(self.account,"all_schedules") else "Lịch được giao cho bạn"
        self.period.setText(f"{self.first:%d/%m/%Y} – {end:%d/%m/%Y}  ·  {scope}")
        self.feedback.setText(self.load_error or (f"{len(self.shown)} lịch chụp" if self.shown
                                                  else "Không có lịch chụp phù hợp trong tuần này."))
        for index, (heading, items) in enumerate(self.day_columns):
            day = self.first + timedelta(days=index)
            is_today = day == today()
            heading.setText(f"{DAY_NAMES[index]}\n{day:%d/%m}" + (" · Hôm nay" if is_today else ""))
            for widget in (heading, self.day_panels[index]):
                widget.setProperty("today", is_today)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
            if self.admin:
                note = self.week_notes.get(day, "")
                button = self.day_note_buttons[index]
                button.setText("Có ghi chú" if note else "Ghi chú")
                button.setToolTip("<pre>" + escape(note) + "</pre>" if note else "Thêm ghi chú cho ngày này")
            items.clear()
        for booking in self.shown:
            _, items = self.day_columns[(booking.day - self.first).days]
            end_time = f"–{clock(booking.end)}" if booking.end else ""
            item = QListWidgetItem(f"{clock(booking.start)}{end_time}\n{booking.customer}\n{booking.status}")
            if booking.note:
                item.setText(f"{item.text()}\nGhi chú: {' '.join(booking.note.split())[:85]}")
            summary = f"#{booking.key} · {booking.package}\n{booking.place or 'Chưa có địa điểm'}"
            if booking.note:
                summary += f"\n{booking.note}"
            item.setToolTip("<pre>" + escape(summary) + "</pre>")
            item.setData(Qt.ItemDataRole.UserRole, booking.key)
            item.setForeground(QColor(COLORS.get(booking.status, "#eee4fa")))
            items.addItem(item)
        populate(self.listing, [
            (b.key, f"{b.day:%d/%m}", f"{clock(b.start)}–{clock(b.end)}", b.customer,
             b.package, b.place, b.status) for b in self.shown
        ])
        for i, booking in enumerate(self.shown):
            if booking.status in COLORS:
                self.listing.item(i, 6).setForeground(QColor(COLORS[booking.status]))
        self.selection_changed()

    def create_on_day(self, index):
        day = self.first + timedelta(days=index)
        if self.overview.create_booking(day=day):
            self.reload()

    def edit_day_note(self, index):
        if not self.admin:
            return
        day = self.first + timedelta(days=index)
        previous = self.week_notes.get(day, "")
        self.edit_week_note(
            f"Ghi chú ngày {day:%d/%m/%Y}", previous,
            lambda note: dao.save_day_note(self.account, day, previous, note),
        )

    def edit_booking_note(self, key):
        if not self.admin:
            return
        booking = next((row for row in self.bookings if row.key == key), None)
        if booking is None:
            return
        previous = booking.note or ""
        self.edit_week_note(
            f"Ghi chú lịch #{booking.key}", previous,
            lambda note: dao.save_booking_note(self.account, booking.key, previous, note),
        )

    def edit_week_note(self, title, previous, save):
        note, accepted = QInputDialog.getMultiLineText(self, title, "Nội dung", previous)
        if not accepted or note.strip() == previous:
            return
        try:
            save(note.strip())
        except ERRORS as error:
            QMessageBox.warning(self, title, error_message(error))
        finally:
            self.reload()

    def week_booking_menu(self, items, position):
        item = items.itemAt(position)
        if item is None:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(items)
        view = menu.addAction("Mở lịch chụp")
        note = menu.addAction("Sửa ghi chú") if self.admin else None
        action = menu.exec(items.viewport().mapToGlobal(position))
        if action is view:
            self.open(key)
        elif note is not None and action is note:
            self.edit_booking_note(key)

    def create(self):
        if self.overview.create_booking():
            self.reload()

    def open(self, key):
        booking = next((b for b in self.shown if b.key == key), None)
        if booking is None:
            return
        dialog, layout = self.overview.dialog(f"Lịch chụp #{booking.key} · {booking.status}")
        dialog.setMinimumWidth(490)
        text = (
            f"Khách hàng: {booking.customer} · {booking.phone or 'Chưa có SĐT'}\n"
            f"Gói chụp: {booking.package}\n"
            f"Ngày giờ: {booking.day:%d/%m/%Y} · {clock(booking.start)}–{clock(booking.end)}\n"
            f"Địa điểm: {booking.place or '—'}\nConcept / ghi chú: {booking.note or '—'}"
        )
        if booking.cancel_reason:
            text += f"\nLý do hủy: {booking.cancel_reason}"
        layout.addWidget(label(text))
        layout.addWidget(label("Nhân sự được phân công", "overviewSection"))
        team = table(("Nhân viên", "Vai trò", "Ê-kíp"))
        populate(team, [
            (name + (" (Bạn)" if employee == self.account.get("MaNV") else ""), role, group)
            for employee, name, role, group in booking.people
        ])
        team.setMinimumHeight(135)
        layout.addWidget(team)
        if not booking.people:
            layout.addWidget(label("Chưa phân công nhân viên.", "overviewMuted"))
        if booking.album_id:
            layout.addWidget(label(f"Tiến độ ảnh: {booking.album_status or 'Chưa cập nhật'}", "overviewMuted"))
            album = QPushButton("Mở album")
            def open_album():
                dialog.accept()
                self.window().mo_album_cua_lich(booking.album_id)

            album.clicked.connect(open_album)
            if allows(self.account,"albums"): layout.addWidget(album)
        else:
            layout.addWidget(label("Tiến độ ảnh: Chưa tạo album.", "overviewMuted"))

        if self.admin:
            from giao_dien.goi_chup import format_price
            from xu_ly import ho_so_studio as studio_dao

            def refresh_finance():
                try:
                    contracts = [row for row in studio_dao.contract_rows(self.account)
                                 if row[9] == booking.key]
                    payments = studio_dao.payments(self.account)
                    total = sum(row[4] for row in payments if row[8] == booking.key)
                    names = ", ".join(f"{row[1] or row[0]} ({row[6]})" for row in contracts)
                    finance.setText(f"Đã thu: {format_price(total)} · Hợp đồng: {names or 'Chưa có'}")
                except ERRORS as exc:
                    finance.setText(error_message(exc))

            finance = label("", "overviewMuted")
            finance.setTextFormat(Qt.TextFormat.PlainText)
            finance.setWordWrap(True)
            layout.addWidget(finance)
            refresh_finance()
            payment = QPushButton("Ghi nhận thanh toán")

            def record_payment():
                self.window().ghi_thu_cua_lich(booking.key, dialog)
                refresh_finance()

            payment.clicked.connect(record_payment)
            layout.addWidget(payment)

        if self.admin:
            messages = label("", "overviewMuted")
            layout.addWidget(messages)
            actions = QHBoxLayout()
            if booking.status not in BLOCKED:
                shift = QPushButton("Đổi ngày / giờ")
                shift.clicked.connect(lambda: self.shift(dialog, booking))
                actions.addWidget(shift)
                assignment = QPushButton("Phân công")
                assignment.clicked.connect(lambda: self.assignment(dialog, booking))
                actions.addWidget(assignment)
            for status in dao.TRANSITIONS.get(booking.status, ()):
                caption = {dao.CONFIRMED: "Xác nhận", dao.SHOT: "Đánh dấu đã chụp", dao.CANCEL: "Hủy lịch"}[status]
                button = QPushButton(caption)
                button.clicked.connect(lambda checked, value=status: self.status(dialog, booking, value, messages))
                actions.addWidget(button)
            layout.addLayout(actions)
        self.overview.close_button(dialog, layout)
        dialog.exec()

    def open_album(self, parent, booking):
        dialog = QDialog(parent, objectName="overviewDialog")
        dialog.setStyleSheet(STYLE)
        dialog.setWindowTitle(f"Album #{booking.album_id}")
        layout = QVBoxLayout(dialog)
        layout.addWidget(label(booking.album_name or "Album ảnh", "overviewSection"))
        layout.addWidget(label(f"Tiến độ: {booking.album_status or 'Chưa cập nhật'}"))
        self.overview.close_button(dialog, layout)
        dialog.setMinimumWidth(320)
        dialog.exec()

    def changed(self, dialog):
        dialog.accept()
        self.reload()
        self.overview.refresh()

    def status(self, dialog, booking, new_status, messages):
        reason = ""
        if new_status == dao.CANCEL:
            reason, accepted = QInputDialog.getMultiLineText(dialog, "Hủy lịch", "Lý do hủy lịch")
            if not accepted:
                return
        try:
            dao.set_status(self.account, booking.key, new_status, reason)
        except ERRORS as exc:
            messages.setText(error_message(exc))
        else:
            self.changed(dialog)

    def assignment(self, parent, booking):
        dialog = AssignmentDialog(parent, self.account, booking.key)
        dialog.exec()
        if dialog.changed:
            self.changed(parent)

    def shift(self, parent, booking):
        dialog = QDialog(parent, objectName="overviewDialog")
        dialog.setStyleSheet(STYLE)
        dialog.setWindowTitle("Đổi ngày và giờ chụp")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        day = QDateEdit(QDate(booking.day.year, booking.day.month, booking.day.day))
        day.setDisplayFormat("dd/MM/yyyy")
        day.setCalendarPopup(True)
        start = QTimeEdit(QTime(booking.start.hour, booking.start.minute, booking.start.second))
        finish = booking.end or booking.start
        end = QTimeEdit(QTime(finish.hour, finish.minute, finish.second))
        for widget in (start, end):
            widget.setDisplayFormat("HH:mm:ss")
        for title, widget in (("Ngày chụp", day), ("Bắt đầu", start), ("Kết thúc", end)):
            form.addRow(title, widget)
        layout.addLayout(form)
        feedback = label("", "overviewMuted")
        layout.addWidget(feedback)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Lưu đổi giờ")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy")
        layout.addWidget(buttons)

        def save():
            try:
                dao.reschedule(self.account, booking.key, day.date().toPyDate(),
                               start.time().toPyTime(), end.time().toPyTime())
            except ERRORS as exc:
                feedback.setText(error_message(exc))
                return
            dialog.accept()

        buttons.accepted.connect(save)
        buttons.rejected.connect(dialog.reject)
        dialog.setMinimumWidth(355)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.first = monday(day.date().toPyDate())
            self.changed(parent)
