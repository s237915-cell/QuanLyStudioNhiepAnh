from giao_dien.noi_bat import RecentAlbums
from giao_dien.thong_bao import show_toast

from datetime import datetime, timedelta, timezone
from PyQt6.QtGui import QPainter, QIcon
from PyQt6.QtSvg import QSvgRenderer

import pyodbc
from PyQt6.QtCore import QDate, QObject, QRunnable, QThreadPool, QTime, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
    QTimeEdit, QVBoxLayout, QWidget,
)

from xu_ly.dashboard_dao import DashboardDAO
from xu_ly import lich_dieu_phoi


class Signals(QObject):
    finished = pyqtSignal(object, str)


class LoadDashboard(QRunnable):
    def __init__(self, account, day):
        super().__init__()
        self.account = account
        self.day = day
        self.signals = Signals()

    def run(self):
        try:
            result = DashboardDAO.load(self.account, self.day)
        except PermissionError as exc:
            self.signals.finished.emit(None,str(exc))
        except (pyodbc.Error, ConnectionError, RuntimeError, ValueError):
            self.signals.finished.emit(None, "Chưa tải được dữ liệu từ SQL Server.")
        else:
            self.signals.finished.emit(result, "")


def label(text, name=""):
    item = QLabel(text, objectName=name)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    return item


def clock(value):
    return value.strftime("%H:%M") if value else "—"


def table(headers):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    widget.verticalHeader().hide()
    widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    widget.setAlternatingRowColors(True)
    widget.setShowGrid(False)
    return widget


def populate(widget, rows):
    widget.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            text = str(value) if value is not None else "—"
            item = QTableWidgetItem(text)
            item.setToolTip(text)
            if text in STATUS_COLORS:
                item.setForeground(STATUS_COLORS[text])
            widget.setItem(i, j, item)


STATUS_COLORS = {
    "Chờ xác nhận": QColor("#edab4b"),
    "Đang xử lý": QColor("#edab4b"),
    "Đang retouch": QColor("#edab4b"),
    "Chờ duyệt ảnh": QColor("#edab4b"),
    "Đã xác nhận": QColor("#edab4b"),
    "Sẵn sàng bàn giao": QColor("#edab4b"),
}


def assigned_people(people):
    return ", ".join(f"{name} · {role}" if role else name for name, role in people.values())


def line_icon(key, color="#b9bac3"):
    paths = {
        "calendar": "M4 5H20V21H4Z M4 10H20 M8 3V7 M16 3V7 M8 14H10 M14 14H16 M8 17H10",
        "clock": "M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12 M12 6V12L16 14",
        "image": "M3 4H21V20H3Z M3 17L9 11L14 16L17 13L21 17 M17 8A1 1 0 1 1 15 8A1 1 0 1 1 17 8",
        "wallet": "M20 7H4V5L17 3V7 M4 7V20H20V7 M20 11H14V16H20 M17 13.5H17.2",
        "home": "M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z",
        "people": "M15 8A4 4 0 1 1 7 8A4 4 0 1 1 15 8 M3 21Q3 15 11 15T19 21 M18 5Q22 8 18 11",
        "file": "M5 3H15L19 7V21H5Z M9 11H15 M9 15H15",
        "ai": "M10 3Q11 12 19 13Q11 14 10 22Q9 14 2 13Q9 12 10 3 M19 2V8 M16 5H22",
        "refresh": "M20 10A8 8 0 1 0 19 17 M20 4V10H14",
    }
    svg = f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{paths[key]}" stroke="{color}" fill="none" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/></svg>'
    pix = QPixmap(40, 40)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


from xu_ly.phan_quyen import allows

class TongQuan(QScrollArea):
    request_open = pyqtSignal()
    request_refresh = pyqtSignal()

    def __init__(self, account, add_customer):
        super().__init__()
        self.account = account
        self.admin = account["Quyen"] == "Admin"
        self.job = None
        self.data = None
        self.request_active = None if allows(account,"requests") else 0
        self.request_error = ""
        self.today_rows = []
        self.upcoming_rows = []
        self.week_rows = {}
        self.selected_day = None
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        page = QWidget(objectName="overview")
        self.setWidget(page)
        page.setStyleSheet(STYLE + DASHBOARD)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 8, 4)
        layout.setSpacing(16)
        bar = QHBoxLayout()
        self.date = label("", "overviewMuted")
        bar.addWidget(self.date, 1)
        self.refresh_button = QPushButton(line_icon("refresh"), " Làm mới")
        self.refresh_button.clicked.connect(self.refresh)
        bar.addWidget(self.refresh_button)
        if self.admin:
            customer = QPushButton("Thêm khách hàng")
            customer.clicked.connect(add_customer)
            bar.addWidget(customer)
            self.new_booking = QPushButton("＋  Tạo lịch chụp", objectName="overviewPrimary")
            self.new_booking.clicked.connect(lambda: self.create_booking())
            bar.addWidget(self.new_booking)
        layout.addLayout(bar)
        self.message = label("", "overviewMuted")
        layout.addWidget(self.message)
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.values = []
        metrics = [
            ("Lịch hôm nay", "calendar", "#f4b661"),
            ("Lịch sắp tới", "clock", "#89baff"),
            ("Album chưa bàn giao", "image", "#c2a3fa"),
            ("Đã thu tháng này" if self.admin else "Lịch chờ xác nhận",
             "wallet" if self.admin else "image", "#78dab0"),
        ]
        for title, icon, color in metrics:
            frame, body = self.panel()
            head = QHBoxLayout()
            head.addWidget(label(title, "overviewMuted"), 1)
            mark = QLabel()
            mark.setPixmap(line_icon(icon, color).pixmap(20, 20))
            head.addWidget(mark)
            body.addLayout(head)
            value = label("—", "overviewValue")
            value.setStyleSheet(f"color: {color};")
            self.values.append(value)
            body.addWidget(value)
            cards.addWidget(frame, 1)
            if title=="Album chưa bàn giao" and not allows(account,"albums"): frame.hide()
        layout.addLayout(cards)

        work = QHBoxLayout()
        work.setSpacing(16)
        frame, left = self.panel()
        head = QHBoxLayout()
        head.addWidget(label("Lịch chụp trong tuần", "overviewSection"), 1)
        self.week_caption = label("", "overviewMuted")
        head.addWidget(self.week_caption)
        head.addWidget(self.shortcut("Mở lịch", "Lịch chụp", "calendar"))
        left.addLayout(head)
        days = QHBoxLayout()
        days.setSpacing(6)
        self.day_buttons = []
        for i in range(7):
            day = QPushButton("—", objectName="weekDay", checkable=True)
            day.setMinimumWidth(0)
            day.setMinimumHeight(73)
            day.clicked.connect(lambda checked=False, index=i: self.select_day(index))
            self.day_buttons.append(day)
            days.addWidget(day,1)
        left.addLayout(days)
        self.day_title = label("", "overviewMuted")
        left.addWidget(self.day_title)
        self.listing = QVBoxLayout()
        self.listing.setSpacing(6)
        left.addLayout(self.listing)
        left.addStretch()
        work.addWidget(frame, 5)
        tasks, right = self.panel()
        right.setSpacing(8)
        right.addWidget(label("Cần xử lý", "overviewSection"))
        self.request_note = label("Yêu cầu đặt lịch  ·  —", "overviewMuted")
        self.request_note.setStyleSheet("background:#24252b;border-radius:8px;padding:9px 12px;")
        self.request_note.setVisible(allows(account,"requests"))
        right.addWidget(self.request_note)
        self.task_buttons = {}
        for key, title in (("pending", "Lịch chờ xác nhận"), ("unassigned", "Lịch chưa phân công"),
                           ("overdue", "Công việc quá hạn"), ("review", "Album chưa bàn giao")):
            button = QPushButton(title, objectName="task")
            button.clicked.connect(lambda checked, key=key: self.open_tasks(key))
            self.task_buttons[key] = (button, title)
            right.addWidget(button)
        self.clear_note = label("", "ok")
        right.addWidget(self.clear_note)
        right.addStretch()
        work.addWidget(tasks, 3)
        layout.addLayout(work)

        lower = QHBoxLayout()
        lower.setSpacing(16)
        self.showcase = RecentAlbums(self)
        lower.addWidget(self.showcase,5)
        self.showcase.setVisible(allows(account,"photos"))
        activity, activity_body = self.panel()
        activity_head = QHBoxLayout()
        activity_head.addWidget(label("Hoạt động gần đây", "overviewSection"), 1)
        self.more = QPushButton(line_icon("clock"), " Xem tất cả")
        self.more.clicked.connect(self.open_activity)
        activity_head.addWidget(self.more)
        activity_body.addLayout(activity_head)
        self.activity_listing = QVBoxLayout()
        self.activity_listing.setSpacing(6)
        activity_body.addLayout(self.activity_listing)
        activity_body.addStretch()
        lower.addWidget(activity,3)
        layout.addLayout(lower,1)
        self.set_message("Đang tải dữ liệu…")

    def shortcut(self, caption, page, icon):
        button = QPushButton(line_icon(icon), " " + caption)
        def navigate():
            window = self.window()
            index, _ = window.trang_theo_ten(page)
            window.chuyen_trang(index, page)
        button.clicked.connect(navigate)
        return button

    @staticmethod
    def panel(name="overviewCard", horizontal=False):
        frame = QFrame(objectName=name)
        layout = QHBoxLayout(frame) if horizontal else QVBoxLayout(frame)
        layout.setContentsMargins(16, 12, 16, 12)
        return frame, layout

    def set_request_summary(self, counts, error=""):
        permitted = allows(self.account, "requests")
        self.request_active = (sum(counts) if counts is not None and not error else None) if permitted else 0
        self.request_error = error if permitted else ""
        value = "—" if self.request_active is None else str(self.request_active)
        self.request_note.setText(f"Yêu cầu đặt lịch  ·  {value}")
        self.request_note.setToolTip("Xem nút Yêu cầu đặt lịch ở góc trên." if not error else error)
        self.request_note.setVisible(permitted)
        if self.data is not None:
            self.update_clear_note()

    def task_visible(self, key):
        if key == "review":
            return allows(self.account,"albums")
        if key == "unassigned":
            return allows(self.account,"all_schedules")
        return True

    def update_clear_note(self):
        known = self.data.get("overdue") is not None and self.request_active is not None
        self.clear_note.setText("Không có việc đang chờ.")
        self.clear_note.setVisible(known and not any(self.tasks.values()) and not self.request_active and not self.request_error)

    def refresh(self):
        self.request_refresh.emit()
        if self.job is not None:
            return
        self.today = datetime.now(timezone(timedelta(hours=7))).date()
        self.date.setText(f"{self.today:%d/%m/%Y}" if allows(self.account,"all_schedules")
                          else f"{self.today:%d/%m/%Y}  ·  Lịch được phân công cho bạn")
        self.set_message("Đang tải dữ liệu…")
        self.refresh_button.setEnabled(False)
        self.job = LoadDashboard(self.account, self.today)
        self.job.signals.finished.connect(self.finish)
        QThreadPool.globalInstance().start(self.job)

    def set_message(self, message):
        self.showcase.clear()
        self.message.setText(message)
        self.message.show()
        self.data = None
        self.today_rows = []
        self.upcoming_rows = []
        self.week_rows = {}
        self.selected_day = None
        self.clear_rows()
        for i, button in enumerate(self.day_buttons):
            button.setText(f"{('T2','T3','T4','T5','T6','T7','CN')[i]}\n—")
            button.setChecked(False)
            button.setEnabled(False)
        self.week_caption.clear()
        self.day_title.clear()
        self.clear_note.hide()
        for value in self.values:
            value.setText("—")
        for key, (button, title) in self.task_buttons.items():
            button.setText(f"{title}  ·  —")
            button.setVisible(self.task_visible(key))
            button.setEnabled(False)
        self.render_activity(None, message)
        self.more.setEnabled(False)

    def finish(self, data, error):
        self.job = None
        self.refresh_button.setEnabled(True)
        self.refresh_button.setText(" Thử lại" if error else " Làm mới")
        if error:
            self.set_message(error)
            return
        self.data = data
        schedules = data["schedules"]
        canceled = {"đã hủy", "đã huỷ", "hủy", "huỷ"}
        finished = {"hoàn thành", "đã hoàn thành", "đã chụp"}
        self.today_rows = [entry for entry in schedules
                           if entry[0][1] == self.today and entry[0][5].casefold() not in canceled]
        self.upcoming_rows = [entry for entry in schedules if entry[0][1] > self.today
                              and entry[0][5].casefold() not in canceled | finished]
        self.tasks = {
            "pending": [entry for entry in schedules if entry[0][5] == "Chờ xác nhận"],
            "unassigned": [entry for entry in schedules if not entry[1] and entry[0][1] >= self.today
                           and entry[0][5].casefold() not in canceled | finished],
            "overdue": data.get("overdue") or [],
            "review": [row for row in data["albums"] if row[2] != "Đã bàn giao"],
        }
        for key, (button, title) in self.task_buttons.items():
            known = key != "overdue" or data.get("overdue") is not None
            count = len(self.tasks[key])
            button.setText(f"{title}  ·  {count if known else '—'}")
            button.setVisible(self.task_visible(key))
            button.setEnabled(known and count > 0)
            button.setToolTip("" if known else "Chưa tải được công việc quá hạn.")
        self.update_clear_note()
        fourth = (f"{data['revenue']:,.0f}".replace(",", ".") + " ₫"
                  if self.admin else str(len(self.tasks["pending"])))
        for widget, value in zip(self.values, (len(self.today_rows), len(self.upcoming_rows),
                                              len(data["albums"]), fourth)):
            widget.setText(str(value))
            widget.setToolTip(str(value))
            widget.setStyleSheet(widget.styleSheet().split("font-size")[0] +
                                 ("font-size: 18px;" if len(str(value)) > 10 else "font-size: 26px;"))
        self.message.hide()
        if allows(self.account,"photos"): self.showcase.load()
        else: self.showcase.hide()
        self.week_rows = self.build_week(self.today, schedules)
        self.render_week()
        self.render_activity(data["activity"])
        self.more.setEnabled(bool(data["activity"]))
        self.more.setToolTip("" if data["activity"] else "Chưa có hoạt động")

    @staticmethod
    def schedule_cells(entry):
        row, people = entry
        return clock(row[2]), row[3], row[4], assigned_people(people) or "Chưa phân công", row[5]

    @staticmethod
    def activity_cells(rows):
        return [(when.strftime("%d/%m %H:%M") if when else "—", action, user or "Hệ thống")
                for when, action, user in rows]

    @staticmethod
    def build_week(today, schedules):
        start = today - timedelta(days=today.weekday())
        days = {start+timedelta(days=i): [] for i in range(7)}
        canceled = {"đã hủy", "đã huỷ", "hủy", "huỷ"}
        for entry in schedules:
            row = entry[0]
            if row[1] in days and row[5].casefold() not in canceled:
                days[row[1]].append(entry)
        return days

    def render_week(self):
        dates = list(self.week_rows)
        self.week_caption.setText(f"{dates[0]:%d/%m} – {dates[-1]:%d/%m/%Y}")
        for i, (day, button) in enumerate(zip(dates, self.day_buttons)):
            button.setText(f"{('T2','T3','T4','T5','T6','T7','CN')[i]}\n{day:%d/%m}\n{len(self.week_rows[day])} lịch")
            button.setEnabled(True)
            button.setToolTip(f"{day:%d/%m/%Y}" + (" · Hôm nay" if day == self.today else ""))
        self.select_day(self.today.weekday())

    def select_day(self, index):
        dates = list(self.week_rows)
        if not 0 <= index < len(dates):
            return
        self.selected_day = dates[index]
        for i, button in enumerate(self.day_buttons):
            button.setChecked(i == index)
        self.day_title.setText("Hôm nay" if self.selected_day == self.today else f"Lịch ngày {self.selected_day:%d/%m/%Y}")
        self.render_schedules()

    def visible_schedules(self):
        return self.week_rows.get(self.selected_day, [])

    def render_activity(self, rows, message=""):
        while self.activity_listing.count():
            widget = self.activity_listing.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        if not rows:
            empty = label(message or "Chưa có hoạt động nào.", "overviewMuted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(90)
            self.activity_listing.addWidget(empty)
            return
        for when, action, user in self.activity_cells(rows[:4]):
            tile = QFrame(objectName="activityRow")
            line = QHBoxLayout(tile)
            line.setContentsMargins(10,8,10,8)
            mark = QLabel()
            mark.setPixmap(line_icon("clock","#d4a052").pixmap(20,20))
            line.addWidget(mark)
            details = QVBoxLayout()
            details.setSpacing(3)
            details.addWidget(label(str(action or "Hoạt động"), "client"))
            details.addWidget(label(f"{user} · {when}", "overviewMuted"))
            line.addLayout(details,1)
            self.activity_listing.addWidget(tile)

    def clear_rows(self):
        while self.listing.count():
            widget = self.listing.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

    def render_schedules(self):
        self.clear_rows()
        if self.data is None:
            return
        rows = self.visible_schedules()
        if not rows:
            empty = label("Hôm nay chưa có lịch chụp." if self.selected_day == self.today
                          else "Ngày này chưa có lịch chụp.", "overviewMuted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(96)
            self.listing.addWidget(empty)
        for entry in rows[:3]:
            row, people = entry
            time, name, package, staff, status = self.schedule_cells(entry)
            tile = QPushButton(objectName="shoot")
            tile.setMinimumHeight(66)
            tile.setAccessibleName(f"{row[1]:%d/%m} {time} {name} {status}")
            tile.setToolTip(f"{name} · {package}\n{staff}\n{row[6] or ''}")
            tile.clicked.connect(lambda checked, e=entry: self.show_schedule(e))
            line = QHBoxLayout(tile)
            line.setContentsMargins(12, 8, 12, 8)
            line.setSpacing(14)
            date = label(f"{row[1]:%d/%m}\n{time}", "when")
            date.setAlignment(Qt.AlignmentFlag.AlignCenter)
            date.setFixedWidth(54)
            line.addWidget(date)
            info = QVBoxLayout()
            info.setSpacing(3)
            for text, kind in ((name, "client"), (f"{package}  ·  {staff}", "summary")):
                item = CompactLabel(str(text), objectName=kind)
                info.addWidget(item)
            line.addLayout(info, 1)
            badge = label(status, "badge")
            badge.setFixedWidth(110)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if status == "Đã xác nhận":
                badge.setStyleSheet("color: #85deb4; background: #20382f;")
            line.addWidget(badge, alignment=Qt.AlignmentFlag.AlignVCenter)
            for child in tile.findChildren(QLabel):
                child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.listing.addWidget(tile)
        if len(rows) > 3:
            all_rows = QPushButton(f"Xem tất cả {len(rows)} lịch")
            all_rows.clicked.connect(lambda: self.show_list(
                "Lịch chụp", ("Ngày", "Giờ", "Khách hàng", "Gói chụp", "Nhân viên", "Trạng thái"),
                [(f"{e[0][1]:%d/%m/%Y}", *self.schedule_cells(e)) for e in rows],
                lambda i: self.show_schedule(rows[i])))
            self.listing.addWidget(all_rows)

    def dialog(self, title):
        dialog = QDialog(self, objectName="overviewDialog")
        dialog.setWindowTitle(title)
        dialog.setStyleSheet(STYLE)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label(title, "overviewSection"))
        return dialog, layout

    @staticmethod
    def close_button(dialog, layout):
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.reject)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

    def open_activity(self):
        if self.data is None:
            return
        self.show_list("Hoạt động gần đây", ("Thời gian", "Hoạt động", "Người thực hiện"),
                       self.activity_cells(self.data["activity"]))

    def show_list(self, title, headers, rows, open_row=None, action="Mở chi tiết"):
        dialog, layout = self.dialog(title)
        listing = table(headers)
        populate(listing, rows)
        layout.addWidget(listing)
        if open_row is not None:
            button = QPushButton(action)
            button.setEnabled(False)

            def select(row):
                dialog.accept()
                open_row(row)

            listing.cellActivated.connect(lambda row, column: select(row))
            listing.itemSelectionChanged.connect(lambda: button.setEnabled(listing.currentRow() >= 0))
            button.clicked.connect(lambda: select(listing.currentRow()))
            layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignRight)
        self.close_button(dialog, layout)
        dialog.resize(850, 405)
        dialog.exec()

    def open_tasks(self, key):
        entries = self.tasks[key]
        title = self.task_buttons[key][1]
        if key == "overdue":
            window = self.window()
            window.chuyen_trang(window.trang_theo_ten("Công việc")[0], "Công việc")
            return
        if key == "review":
            self.show_list(title, ("Mã album", "Tên album", "Trạng thái", "Gói chụp", "Mã lịch"), entries)
            return
        if key == "unassigned" and self.admin and len(entries) == 1:
            self.assign_schedule(entries[0])
            return
        quick_assign = key == "unassigned" and self.admin
        open_entry = self.assign_schedule if quick_assign else self.show_schedule
        self.show_list(title, ("Ngày", "Giờ", "Khách hàng", "Gói chụp", "Nhân viên", "Trạng thái"),
                       [(f"{entry[0][1]:%d/%m/%Y}", *self.schedule_cells(entry)) for entry in entries],
                       lambda row: open_entry(entries[row]),
                       "Phân công nhân viên" if quick_assign else "Mở chi tiết")

    def assign_schedule(self, entry, parent=None):
        from giao_dien.nhan_vien import AssignmentDialog

        row = entry[0]
        summary = f"{row[3]} · {row[1]:%d/%m/%Y} lúc {clock(row[2])}"
        assignment = AssignmentDialog(parent or self, self.account, row[0], summary)
        assignment.exec()
        if assignment.changed:
            if parent is not None:
                parent.accept()
            self.refresh()

    def show_schedule(self, entry):
        row, people = entry
        dialog, layout = self.dialog(f"Lịch chụp #{row[0]}")
        form = QFormLayout()
        for title, value in (("Khách hàng", row[3]), ("Gói chụp", row[4]), ("Ngày", f"{row[1]:%d/%m/%Y}"),
                             ("Giờ", f"{clock(row[2])} – {clock(row[7])}"), ("Địa điểm", row[6]),
                             ("Nhân viên", assigned_people(people)), ("Trạng thái", row[5]), ("Ghi chú", row[8])):
            form.addRow(title, label(value or "—"))
        layout.addLayout(form)
        feedback = label("", "overviewMuted")
        layout.addWidget(feedback)
        if self.admin:
            from xu_ly.nhan_su import BLOCKED

            if row[5] not in BLOCKED:
                assign = QPushButton("Phân công nhân viên")
                assign.clicked.connect(lambda: self.assign_schedule(entry, dialog))
                layout.addWidget(assign)
        if self.admin and lich_dieu_phoi.CANCEL in lich_dieu_phoi.TRANSITIONS.get(row[5], ()):
            cancel = QPushButton("Hủy lịch chụp")

            def cancel_booking():
                reason, accepted = QInputDialog.getMultiLineText(dialog, "Hủy lịch chụp", "Lý do hủy")
                if not accepted:
                    return
                try:
                    lich_dieu_phoi.set_status(self.account, row[0], lich_dieu_phoi.CANCEL, reason)
                except ValueError as exc:
                    feedback.setText(str(exc))
                except (pyodbc.Error, ConnectionError, RuntimeError):
                    feedback.setText("Chưa hủy được lịch. Kiểm tra kết nối và thử lại.")
                else:
                    dialog.accept()
                    self.refresh()

            cancel.clicked.connect(cancel_booking)
            layout.addWidget(cancel)
        if self.admin and row[5] == "Chờ xác nhận":
            confirm = QPushButton("Xác nhận lịch", objectName="overviewPrimary")

            def apply():
                try:
                    updated = DashboardDAO.confirm(self.account, row[0])
                except (pyodbc.Error, ConnectionError, RuntimeError, ValueError):
                    feedback.setText("Chưa xác nhận được lịch. Vui lòng thử lại.")
                    return
                if updated:
                    dialog.accept()
                else:
                    feedback.setText("Trạng thái lịch đã thay đổi. Đóng cửa sổ và kiểm tra lại.")
                    confirm.setEnabled(False)
                self.refresh()

            confirm.clicked.connect(apply)
            layout.addWidget(confirm)
        self.close_button(dialog, layout)
        dialog.setMinimumWidth(420)
        dialog.exec()

    def create_booking(self, customer_id=None, *, day=None, package_id=None):
        if not self.admin:
            return False
        day = day or datetime.now(timezone(timedelta(hours=7))).date()
        dialog, layout = self.dialog("Tạo lịch chụp")
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        dialog.setMinimumWidth(560)
        try:
            customers, packages = DashboardDAO.booking_options()
            photographers = lich_dieu_phoi.photographers(self.account)
        except (pyodbc.Error, ConnectionError, RuntimeError, ValueError):
            layout.addWidget(label("Chưa tải được danh sách khách và gói chụp."))
            self.close_button(dialog, layout)
        else:
            self.booking_form(dialog, layout, customers, packages, photographers, day, customer_id, package_id)
        saved = dialog.exec() == QDialog.DialogCode.Accepted
        if saved:
            self.refresh()
            show_toast(self, "Đã lưu lịch chụp")
        return saved

    def add_booking_customer(self, parent):
        dialog = QDialog(parent, objectName="overviewDialog")
        dialog.setWindowTitle("Thêm khách hàng")
        dialog.setMinimumWidth(360)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        name = QLineEdit(placeholderText="Họ và tên", maxLength=100)
        phone = QLineEdit(placeholderText="Số điện thoại nếu có", maxLength=15)
        form.addRow("Họ tên", name)
        form.addRow("Điện thoại", phone)
        layout.addLayout(form)
        feedback = label("", "overviewMuted")
        feedback.setWordWrap(True)
        layout.addWidget(feedback)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton("Đóng")
        cancel.clicked.connect(dialog.reject)
        actions.addWidget(cancel)
        save = QPushButton("Lưu khách", objectName="overviewPrimary")
        actions.addWidget(save)
        layout.addLayout(actions)
        customer = None

        def submit():
            nonlocal customer
            try:
                customer = lich_dieu_phoi.create_booking_customer(self.account, name.text(), phone.text())
            except (ValueError, PermissionError) as exc:
                feedback.setText(str(exc))
            except (pyodbc.Error, ConnectionError, RuntimeError):
                feedback.setText("Chưa lưu được khách hàng. Kiểm tra kết nối rồi thử lại.")
            else:
                dialog.accept()

        save.clicked.connect(submit)
        name.setFocus()
        dialog.exec()
        return customer

    def booking_form(self, dialog, layout, customers, packages, photographers, day, customer_id=None, package_id=None):
        customer, package, photographer = QComboBox(), QComboBox(), QComboBox()
        customer.addItem("Chọn khách hàng", None)
        package.addItem("Chọn gói chụp", None)
        for combo, items in ((customer, customers), (package, packages)):
            for key, name in items:
                combo.addItem(f"{name} · #{key}", key)
        customer.setCurrentIndex(max(0, customer.findData(customer_id)))
        if package_id is not None and package.findData(package_id) >= 0:
            package.setCurrentIndex(package.findData(package_id))
        elif package.count() == 2:
            package.setCurrentIndex(1)

        photographer.addItem("Phân công sau", None)
        for key, name, position in photographers:
            photographer.addItem(f"{name} · {position}" if position else name, key)
        booking_card, booking_body = self.panel("overviewCard")
        booking_body.addWidget(label("Khách hàng và gói chụp", "bookingSection"))
        booking_form = QFormLayout()
        customer_row = QHBoxLayout()
        customer_row.addWidget(customer, 1)
        new_customer = QPushButton("+ Thêm khách")
        customer_row.addWidget(new_customer)
        booking_form.addRow("Khách hàng", customer_row)
        booking_form.addRow("Gói chụp", package)
        booking_form.addRow("Thợ chụp chính", photographer)
        booking_body.addLayout(booking_form)
        layout.addWidget(booking_card)

        date = QDateEdit(QDate(day.year, day.month, day.day), calendarPopup=True, displayFormat="dd/MM/yyyy")
        start, end = QTimeEdit(QTime(9, 0)), QTimeEdit(QTime(10, 0))
        start.setDisplayFormat("HH:mm")
        end.setDisplayFormat("HH:mm")
        place = QLineEdit(placeholderText="Studio hoặc địa chỉ ngoại cảnh", maxLength=255)
        note = QLineEdit(placeholderText="Concept, đạo cụ hoặc yêu cầu của khách")
        time_card, time_body = self.panel("overviewCard")
        time_body.addWidget(label("Thời gian và địa điểm", "bookingSection"))
        time_form = QFormLayout()
        hours = QHBoxLayout()
        hours.addWidget(start, 1)
        hours.addWidget(label("đến", "overviewMuted"))
        hours.addWidget(end, 1)
        for title, widget in (("Ngày chụp", date), ("Đặt giờ", hours), ("Địa điểm", place), ("Ghi chú", note)):
            time_form.addRow(title, widget)
        time_body.addLayout(time_form)
        layout.addWidget(time_card)
        feedback = label("", "overviewMuted")
        feedback.setWordWrap(True)
        layout.addWidget(feedback)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Đóng")
        cancel.clicked.connect(dialog.reject)
        buttons.addWidget(cancel)
        save = QPushButton("Lưu lịch", objectName="overviewPrimary")
        save.setMinimumWidth(118)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        def update_ready():
            save.setEnabled(customer.currentData() is not None and package.currentData() is not None)

        def add_customer():
            created = self.add_booking_customer(dialog)
            if created is not None:
                key, name = created
                customer.addItem(f"{name} · #{key}", key)
                customer.setCurrentIndex(customer.count() - 1)

        def submit():
            if end.time() <= start.time():
                feedback.setText("Giờ kết thúc phải sau giờ bắt đầu.")
                return
            try:
                lich_dieu_phoi.create_booking(
                    self.account, customer.currentData(), package.currentData(), date.date().toPyDate(),
                    start.time().toPyTime(), end.time().toPyTime(), place.text().strip() or None,
                    note.text().strip() or None, photographer.currentData(),
                )
            except (ValueError, PermissionError) as exc:
                feedback.setText(str(exc))
            except (pyodbc.Error, ConnectionError, RuntimeError):
                feedback.setText("Chưa lưu được lịch. Vui lòng kiểm tra kết nối và thử lại.")
            else:
                dialog.accept()

        customer.currentIndexChanged.connect(update_ready)
        package.currentIndexChanged.connect(update_ready)
        new_customer.clicked.connect(add_customer)
        save.clicked.connect(submit)
        update_ready()
        if not packages:
            feedback.setText("Cần một gói chụp đang hoạt động để lưu lịch.")


STYLE = """
QWidget#overview, QDialog#overviewDialog { background: #101010; color: #f2f2f2; }
QDialog#overviewDialog QLabel { color: #f2f2f2; }
QFrame#overviewHero {
    background: #1b1b1b;
    border: 1px solid #505050; border-radius: 12px;
}
QFrame#overviewCard { background: #1b1b1b; border: 1px solid #363636; border-radius: 10px; }
QLabel#bookingSection { color: #edab4b; font-size: 14px; font-weight: 700; }
QLabel#overviewTitle { font-size: 23px; font-weight: bold; color: #f2f2f2; }
QLabel#overviewSection { font-size: 17px; font-weight: bold; color: #edab4b; }
QLabel#overviewValue { font-size: 25px; font-weight: bold; }
QLabel#overviewMuted { color: #adadad; }
QPushButton {
    color: #f2f2f2; background: #242424; border: 1px solid #505050;
    border-radius: 6px; padding: 7px 10px;
}
QPushButton:hover, QPushButton:focus { border-color: #dc952f; }
QPushButton:disabled { color: #929292; border-color: #363636; }
QPushButton#overviewPrimary {
    color: #101010; font-weight: bold;
    background: #dc952f;
}
QTableWidget {
    background: #171717; alternate-background-color: #242424; color: #f2f2f2;
    border: 1px solid #363636; selection-background-color: #35291a;
}
QHeaderView::section { background: #2c2c2c; color: #edab4b; padding: 8px; border: none; }
QLineEdit, QComboBox, QDateEdit, QTimeEdit { background: #242424; color: #f2f2f2; padding: 5px; }
"""

class CompactLabel(QLabel):
    def __init__(self, text, **kwargs):
        super().__init__(**kwargs)
        self.full_text = text
        self.setTextFormat(Qt.TextFormat.PlainText)
        from PyQt6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideRight, self.width()))


DASHBOARD = """
QWidget#overview {font-size: 14px;}
QFrame#overviewCard {background:#1c1d21; border: none; border-radius:14px;}
QLabel#overviewSection {color:#fafafa; font-size:17px;}
QLabel#overviewMuted, QLabel#summary {color:#b5b8c4; font-size:13px;}
QLabel#ok {color:#80d9af; padding:8px 0;}
QPushButton {background:#25262c; border:1px solid #37383f; border-radius:8px; padding:8px 12px; font-size:13px;}
QPushButton:hover, QPushButton:focus {background:#303138; border-color:#d4a052;}
QPushButton#overviewPrimary {background:#f0b152; color:#19140f; border:none;}
QPushButton#overviewPrimary:hover {background:#ffca78;}
QPushButton#task {text-align:left; color:#ffd291;}
QPushButton#task:disabled {color:#b5b8c4;background:#24252b;border-color:#303138;}
QPushButton#weekDay {padding:5px 2px;background:#26272c;color:#e7e7eb;}
QPushButton#weekDay:checked {background:#413020;border-color:#e3ab5d;color:#ffd18c;font-weight:bold;}
QPushButton#weekDay:disabled {color:#929292;}
QFrame#activityRow {background:#24252b;border-radius:8px;}
QPushButton#shoot {background:#24252b; border:1px solid transparent; padding:0;}
QPushButton#shoot:hover, QPushButton#shoot:focus {background:#2d2e35; border-color:#b98742;}
QLabel#when {font-size:14px; font-weight:600; color:#f4b661;}
QLabel#client {font-size:15px; font-weight:600;}
QLabel#badge {font-size:12px; color:#ffce86; background:#413425; border-radius:7px; padding:5px;}
QComboBox {background:#292a30; border-radius:6px; padding:6px 12px;}
"""
