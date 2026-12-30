from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QStackedWidget,
    QScrollArea
)
from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, QObject, QRunnable, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtGui import QFont
from xu_ly.phan_quyen import PAGES, allows
from xu_ly.nhan_su import role_label
from giao_dien.khach_hang import KhachHangPage
from giao_dien.tong_quan import TongQuan, line_icon
from giao_dien.nhan_vien import NhanVienPage
from giao_dien.lich_chup import LichChupPage
from giao_dien.goi_chup import GoiChupPage
from giao_dien.dich_vu import ServicePage
from giao_dien.cai_dat_trang_chu import HomeSettings
from giao_dien.phan_tich_ai import AnalysisPage
from giao_dien.ho_so_studio import AlbumPage, ContractPage, PaymentPage



from giao_dien.thu_chi import ThuChiPage


from giao_dien.cong_viec import CongViecPage


from giao_dien.thiet_bi import EquipmentPage


from giao_dien.bao_cao import ReportPage


class TopMenuItem(QWidget):
    def __init__(self, title, font):
        super().__init__()
        self.button = QPushButton(title, self, objectName="topMenuButton")
        self.button.setFont(font)
        self.button.setCheckable(True)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        width = 166
        self.setFixedSize(width + 16, 40)
        self.normal = QRect(8, 4, width, 32)
        self.expanded = self.normal.adjusted(-6, -3, 6, 3)
        self.button.setGeometry(self.normal)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.animation = QPropertyAnimation(self.button, b"geometry", self)
        self.animation.setDuration(155)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def animate_to(self, bounds):
        self.animation.stop()
        self.animation.setStartValue(self.button.geometry())
        self.animation.setEndValue(bounds)
        self.animation.start()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.animate_to(self.expanded)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.animate_to(self.normal)


class RequestStatusSignals(QObject):
    done = pyqtSignal(object, str)


class RequestStatusJob(QRunnable):
    def __init__(self, actor):
        super().__init__()
        self.actor=actor
        self.signals=RequestStatusSignals()

    def run(self):
        from xu_ly.yeu_cau_dat_lich import request_counts
        from giao_dien.nhan_vien import ERRORS, error_message
        try:
            counts=request_counts(self.actor)
        except ERRORS as exc:
            self.signals.done.emit(None,error_message(exc))
        else:
            self.signals.done.emit(counts,"")


class CuaSoChinh(QMainWindow):
    MAU_NEN = "#101010"
    MAU_PANEL = "#171717"
    MAU_THE = "#242424"
    MAU_NHAN = "#dc952f"
    MAU_NHAN_NHAT = "#edab4b"
    MAU_CHU = "#f2f2f2"
    MAU_PHU = "#adadad"

    def __init__(self, tai_khoan):
        super().__init__()

        self.tai_khoan = tai_khoan
        self.admin = tai_khoan.get("Quyen") == "Admin"
        self.setWindowTitle("PHOTOGRAPHY STUDIO - TRIQUANG")
        self.resize(1400, 860)
        self.setMinimumSize(1120, 720)

        # Font mac dinh cho toan bo ung dung.
        self.setFont(QFont("Segoe UI", 10))

        self.setStyleSheet("""
            QMainWindow {
                background-color: #101010;
            }
            QWidget {
                font-family: "Segoe UI";
                color: #f2f2f2;
            }
            QLabel {
                background: transparent;
            }
            QTableWidget {
                background-color: #171717;
                alternate-background-color: #242424;
                color: #f2f2f2;
                border: 1px solid #363636;
                border-radius: 10px;
                gridline-color: #363636;
                selection-background-color: #505050;
                selection-color: white;
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #2c2c2c;
                color: #edab4b;
                padding: 12px 9px;
                border: none;
                font-size: 10px;
                font-weight: 700;
            }
            QTableWidget::item {
                padding: 9px;
                border: none;
            }
            QScrollBar:vertical {
                background: #171717;
                width: 8px;
                margin: 2px;
            }
            QScrollBar::handle:vertical {
                background: #505050;
                border-radius: 4px;
                min-height: 25px;
            }
            QScrollBar::handle:vertical:hover {
                background: #dc952f;
            }
        """)

        self.khoi_tao_giao_dien()
        self._request_job=None
        self._request_again=False
        self.tong_quan.request_open.connect(self.open_booking_requests)
        self.tong_quan.request_refresh.connect(self.refresh_request_status)
        self._request_timer=QTimer(self,interval=20000)
        self._request_timer.timeout.connect(self.refresh_request_status)
        if allows(self.tai_khoan,"requests"): self._request_timer.start()
        self.tong_quan.refresh()

    # ---------------------------------------------------------
    # KHOI TAO GIAO DIEN
    # ---------------------------------------------------------
    def khoi_tao_giao_dien(self):
        widget_trung_tam = QWidget()
        layout_tong = QHBoxLayout(widget_trung_tam)
        layout_tong.setContentsMargins(0, 0, 0, 0)
        layout_tong.setSpacing(0)

        layout_tong.addWidget(self.tao_menu_ben_trai())

        khu_vuc_noi_dung = QWidget()
        layout_noi_dung = QVBoxLayout(khu_vuc_noi_dung)
        layout_noi_dung.setContentsMargins(24, 14, 18, 16)
        layout_noi_dung.setSpacing(8)

        self.thanh_tren = self.tao_thanh_tren()
        layout_noi_dung.addWidget(self.thanh_tren)

        self.danh_sach_trang = QStackedWidget()
        self.tong_quan = TongQuan(self.tai_khoan, self.them_khach_tu_tong_quan)
        self.danh_sach_trang.addWidget(self.tong_quan)

        cac_trang = [
            "Khách hàng",
            "Nhân viên",
            "Lịch chụp",
            "Dịch vụ",
            "Gói chụp",
            "Hợp đồng",
            "Thanh toán",
            "Album ảnh",
            "Phân tích AI",
            "Cài đặt"
        ]

        studio_pages = {"Hợp đồng": ContractPage, "Thanh toán": ThuChiPage, "Album ảnh": AlbumPage, "Phân tích AI": AnalysisPage}
        for index, ten_trang in enumerate(cac_trang,1):
            if not self.can_page(index):
                self.danh_sach_trang.addWidget(QWidget())
                continue
            if ten_trang == "Khách hàng":
                self.danh_sach_trang.addWidget(KhachHangPage(account=self.tai_khoan, book=self.tong_quan.create_booking))

            elif ten_trang == "Nhân viên":
                self.danh_sach_trang.addWidget(NhanVienPage(account=self.tai_khoan))

            elif ten_trang == "Lịch chụp":
                self.lich_chup = LichChupPage(self.tai_khoan, self.tong_quan)
                self.danh_sach_trang.addWidget(self.lich_chup)

            elif ten_trang == "Dịch vụ":
                self.goi_chup = self.dich_vu = GoiChupPage(self.tai_khoan)
                self.danh_sach_trang.addWidget(self.dich_vu)

            elif ten_trang == "Gói chụp":
                # Retain the index for compatibility with earlier shortcuts.
                self.danh_sach_trang.addWidget(QWidget())

            elif ten_trang == "Cài đặt":
                settings = HomeSettings(self.tai_khoan, lambda: self.chuyen_trang(5, "Gói chụp"))
                self.danh_sach_trang.addWidget(settings)

            elif ten_trang in studio_pages:
                self.danh_sach_trang.addWidget(studio_pages[ten_trang](self.tai_khoan))

            else:
                self.danh_sach_trang.addWidget(
                    self.tao_trang_cho(ten_trang)
                )

        self.danh_sach_trang.addWidget(QWidget())
        self.danh_sach_trang.addWidget(CongViecPage(self.tai_khoan))
        self.danh_sach_trang.addWidget(EquipmentPage(self.tai_khoan) if self.can_page(13) else QWidget())
        self.danh_sach_trang.addWidget(ReportPage(self.tai_khoan) if self.can_page(14) else QWidget())
        # Append, rather than insert, to preserve all previous navigation indices.
        from giao_dien.customer_portal import InboxPage
        from giao_dien.landing import STYLESHEET
        self.request_page=InboxPage(self.danh_sach_trang,self.tai_khoan) if self.can_page(15) else QWidget()
        self.request_page.setStyleSheet(STYLESHEET)
        self.request_page_index=self.danh_sach_trang.addWidget(self.request_page)
        self.request_return=(0,"Tổng quan")
        if self.can_page(15):
            self.request_page.back_requested.connect(self.back_from_requests)
            self.request_page.updated.connect(self.booking_request_updated)
        layout_noi_dung.addWidget(self.danh_sach_trang, 1)
        layout_tong.addWidget(khu_vuc_noi_dung, 1)

        self.setCentralWidget(widget_trung_tam)

    # ---------------------------------------------------------
    # MENU ĐIỀU HÀNH
    # ---------------------------------------------------------
    def can_page(self,index):
        return index in PAGES and allows(self.tai_khoan,PAGES[index])

    def tao_menu_ben_trai(self):
        bar = QFrame(objectName="topNavigation")
        bar.setStyleSheet("""
            QFrame#topNavigation { background: #181818; border-right: 1px solid #34312d; }
            QPushButton#topMenuButton {
                color: #dbd8d3; background-color: transparent;
                border: 1px solid transparent; border-radius: 12px;
                padding: 0 14px; text-align: left; font-weight: 600;
            }
            QPushButton#topMenuButton:hover {
                color: #ffce86; background-color: #292521; border-color: #51402e;
            }
            QPushButton#topMenuButton:checked {
                color: #ffd799; background-color: #392b1c; border-color: #805728;
            }
            QPushButton#topMenuButton:focus { border-color: #c98f46; }
            QPushButton#topMenuButton:pressed { background-color: #4a341f; }
        """)
        bar.setFixedWidth(226)
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(12, 18, 12, 12)
        identity = QHBoxLayout()
        identity.setContentsMargins(8, 0, 0, 0)
        identity.setSpacing(9)
        layout.addLayout(identity)
        layout.setSpacing(12)
        mark = QLabel("TQ")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(32, 32)
        mark.setStyleSheet("color: #17120c; background: #edab4b; border-radius: 9px; font-weight: 800;")
        identity.addWidget(mark)
        brand = QLabel("TriQuang Studio")
        brand.setStyleSheet("color: #f1e9de; font-weight: 800;")
        identity.addWidget(brand, 1)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.setWidgetResizable(True)
        scroll.viewport().setAutoFillBackground(False)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        strip = QWidget(objectName="topMenuStrip")
        strip.setStyleSheet("QWidget#topMenuStrip { background: transparent; }")
        menu_layout = QVBoxLayout(strip)
        menu_layout.setContentsMargins(0, 0, 0, 0)
        menu_layout.setSpacing(0)
        self.danh_sach_nut = []
        pages = ("Tổng quan", "Khách hàng", "Nhân viên", "Lịch chụp", "Dịch vụ",
                 "Gói chụp", "Hợp đồng", "Thanh toán", "Album ảnh", "Phân tích AI", "Cài đặt")
        pages = (*pages, "Thu chi")
        pages = (*pages, "Công việc")
        pages = (*pages, "Thiết bị")
        pages = (*pages, "Thống kê")
        items = {}
        for index, title in enumerate(pages):
            item = TopMenuItem(title, self.font())
            item.button.clicked.connect(lambda checked, i=index, name=title: self.chuyen_trang(i, name))
            self.danh_sach_nut.append(item.button)
            items[title] = item
            item.setParent(strip)
            if not self.can_page(index): item.hide()
        if not self.admin: items["Nhân viên"].button.setText("Hồ sơ của tôi")
        items["Dịch vụ"].button.setText("Dịch vụ && Gói chụp")
        items["Gói chụp"].setParent(strip)
        items["Gói chụp"].hide()
        items["Thanh toán"].button.setText("Thu chi && Thanh toán")
        items["Thu chi"].setParent(strip)
        items["Thu chi"].hide()
        items["Tổng quan"].button.setIcon(line_icon("home", "#edab4b"))
        menu_layout.addWidget(items["Tổng quan"])
        menu_layout.addSpacing(10)
        self._page_groups = {}
        for title, icon, names in (
            ("Vận hành", "calendar", ("Lịch chụp", "Công việc", "Nhân viên", "Thiết bị")),
            ("Khách & dịch vụ", "people", ("Khách hàng", "Dịch vụ", "Hợp đồng")),
            ("Hình ảnh & AI", "image", ("Album ảnh", "Phân tích AI")),
        ):
            names = tuple(n for n in names if self.can_page(pages.index(n)))
            if not names: continue
            header = QPushButton(objectName="topMenuButton")
            header.setIcon(line_icon(icon))
            header.setCheckable(True)
            header.setMinimumHeight(40)
            header.setStyleSheet("QPushButton {font-size:13px; padding-left:9px;} QPushButton#topMenuButton:checked { color:#dedee5; background:transparent; border-color: transparent; } QPushButton#topMenuButton:hover {background:#29292d;}")
            header.setCursor(Qt.CursorShape.PointingHandCursor)
            menu_layout.addWidget(header)
            group = QWidget()
            body = QVBoxLayout(group)
            body.setContentsMargins(6, 0, 0, 4)
            body.setSpacing(0)
            for name in names:
                body.addWidget(items[name])
                items[name].show()
                if name=="Nhân viên" and not self.admin: self._page_groups["Hồ sơ của tôi"]=header
                self._page_groups[name] = header
                if name == "Dịch vụ":
                    self._page_groups["Dịch vụ && Gói chụp"] = header
            menu_layout.addWidget(group)
            def toggle(opened, panel=group, button=header, text=title):
                panel.setVisible(opened)
                button.setText("  " + text.replace("&", "&&") + ("   −" if opened else "   +"))
            header.toggled.connect(toggle)
            toggle(False)
            header.setChecked(title in ("Vận hành", "Hình ảnh & AI"))
        # V13.1: independent destinations, preserving original page indices and permissions.
        for key, text, icon in (
            ("Thanh toán", "Thu chi & Thanh toán", "wallet"),
            ("Thống kê", "Thống kê & Báo cáo", "file"),
        ):
            if not self.can_page(pages.index(key)):
                continue
            item = items[key]
            item.button.setText(text.replace("&", "&&"))
            item.button.setIcon(line_icon(icon))
            item.button.setToolTip(text)
            item.button.setStyleSheet("QPushButton#topMenuButton { padding: 0 6px; font-size: 12px; }")
            menu_layout.addWidget(item)
            item.show()
        menu_layout.addStretch()
        if self.can_page(10): layout.addWidget(items["Cài đặt"])
        logout = QPushButton("Đăng xuất", objectName="topMenuButton")
        logout.setMinimumHeight(38)
        logout.setCursor(Qt.CursorShape.PointingHandCursor)
        logout.clicked.connect(self.dang_xuat)
        layout.addWidget(logout)
        scroll.setWidget(strip)
        layout.insertWidget(1, scroll, 1)
        self.cap_nhat_nut_menu(0)
        return bar

    def dang_xuat(self):
        for index in range(self.danh_sach_trang.count()):
            page = self.danh_sach_trang.widget(index)
            if any(getattr(page, attribute, None) is not None
                   for attribute in ("job", "export_job", "import_job")):
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.information(self, "Đăng xuất", "Đợi tác vụ ảnh hoàn tất rồi đăng xuất.")
                return
        # The landing window already handles dashboard destruction.
        self.close()

    def trang_theo_ten(self, title):
        if title in ("Nhân viên","Hồ sơ của tôi"):
            return 2,self.danh_sach_trang.widget(2)
        if title in ("Thanh toán","Thu chi","Thu chi & Thanh toán","Thu chi && Thanh toán"):
            return 7,self.danh_sach_trang.widget(7)
        if title in ("Báo cáo","Thống kê","Thống kê & Báo cáo","Thống kê && Báo cáo"):
            return 14,self.danh_sach_trang.widget(14)
        if title in ("Dịch vụ","Gói chụp","Dịch vụ & Gói chụp","Dịch vụ && Gói chụp"):
            return 4,self.danh_sach_trang.widget(4)
        index = next(i for i, button in enumerate(self.danh_sach_nut) if button.text() == title)
        return index, self.danh_sach_trang.widget(index)

    def phan_tich_album(self, album_id):
        from PyQt6.QtWidgets import QMessageBox

        if not self.can_page(9): return
        index, analysis = self.trang_theo_ten("Phân tích AI")
        if analysis.job is not None or analysis.export_job is not None:
            QMessageBox.information(self, "Phân tích AI", "Đợi tác vụ đang chạy hoàn tất.")
            return
        self.chuyen_trang(index, "Phân tích AI")
        for row in analysis.album_records:
            if row[0] == album_id:
                analysis.open_album(row)
                return
        QMessageBox.information(self, "Phân tích AI", "Không tìm thấy album trong phạm vi truy cập.")

    def mo_album_cua_lich(self, album_id):
        if not self.can_page(8): return
        index, album = self.trang_theo_ten("Album ảnh")
        self.chuyen_trang(index, "Album ảnh")
        row = next((row for row in album.records if row[0] == album_id), None)
        if row is None:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(self, "Album ảnh", "Không mở được album. Kiểm tra quyền và kết nối SQL.")
            return
        if allows(self.tai_khoan,"photos"): album.gallery(album_row=row)

    def ghi_thu_cua_lich(self, booking_id, parent):
        if not self.can_page(7): return
        _, payment = self.trang_theo_ten("Thanh toán")
        return payment.create(booking_id=booking_id, dialog_parent=parent)


    def cap_nhat_nut_menu(self, vi_tri):
        if 0 <= vi_tri < len(self.danh_sach_nut):
            title = self.danh_sach_nut[vi_tri].text()
            if title in self._page_groups:
                self._page_groups[title].setChecked(True)
        for i, nut in enumerate(self.danh_sach_nut):
            nut.setChecked(i == vi_tri)

    # ---------------------------------------------------------
    # THANH TREN
    # ---------------------------------------------------------
    def tao_thanh_tren(self):
        thanh = QFrame()
        thanh.setFixedHeight(48)
        layout = QHBoxLayout(thanh)
        layout.setContentsMargins(0, 0, 0, 0)

        cum_tieu_de = QVBoxLayout()
        cum_tieu_de.setSpacing(1)

        self.tieu_de_trang = QLabel("Tổng quan")
        self.tieu_de_trang.setStyleSheet("""
            color: #f5f5f7;
            font-size: 26px;
            font-weight: 800;
            letter-spacing: 1px;
        """)

        cum_tieu_de.addWidget(self.tieu_de_trang)

        layout.addLayout(cum_tieu_de)
        layout.addStretch()

        self.request_header=QPushButton(line_icon("calendar","#edab4b")," Yêu cầu đặt lịch")
        self.request_header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.request_header.setStyleSheet("""
            QPushButton {color:#f2c17b;background:#282017;border:1px solid #80613a;
            border-radius:9px;padding:10px 14px;font-weight:700;}
            QPushButton:hover {background:#40301c;}
        """)
        self.request_header.setVisible(self.can_page(15))
        self.request_header.clicked.connect(self.open_booking_requests)
        layout.addWidget(self.request_header,alignment=Qt.AlignmentFlag.AlignVCenter)

        nhan_vien = QLabel(
            f"◉  {self.tai_khoan.get('TenDangNhap', '')}   |   "
            f"{'Admin' if self.admin else role_label(self.tai_khoan.get('ChucVu'))}"
        )
        nhan_vien.setStyleSheet("""
            color: #c6c6c6;
            font-size: 11px;
            font-weight: 600;
            padding: 11px 15px;
            background-color: #1b1b1b;
            border: 1px solid #505050;
            border-radius: 9px;
        """)
        layout.addWidget(nhan_vien, alignment=Qt.AlignmentFlag.AlignVCenter)

        return thanh

    # ---------------------------------------------------------
    # DASHBOARD
    # ---------------------------------------------------------
    def refresh_request_status(self):
        if not self.can_page(15): return
        if self._request_job is not None:
            self._request_again=True
            return
        self._request_job=RequestStatusJob(self.tai_khoan)
        self._request_job.signals.done.connect(self.finish_request_status)
        QThreadPool.globalInstance().start(self._request_job)

    def finish_request_status(self, counts, error):
        self._request_job=None
        admin=self.tai_khoan.get("Quyen")=="Admin"
        self.request_header.setVisible(self.can_page(15) and (counts is not None or bool(error)))
        if error:
            self.request_header.setText(" Yêu cầu đặt lịch · Kiểm tra SQL")
            self.request_header.setToolTip(error)
        elif counts is not None:
            new,contacted=counts
            self.request_header.setText(f" Yêu cầu đặt lịch · {new} mới")
            self.request_header.setToolTip(f"{new} mới · {contacted} đã liên hệ")
        self.tong_quan.set_request_summary(counts,error)
        if counts is not None:
            self.lich_chup.request_button.setText(f"Yêu cầu đặt lịch · {counts[0]} mới")
        if self._request_again:
            self._request_again=False
            self.refresh_request_status()

    def open_booking_requests(self):
        if not self.can_page(15): return
        # Stay inside the authenticated main window (no separate native dialog).
        active=self.danh_sach_trang.currentIndex()
        if active!=self.request_page_index:
            self.request_return=(active,self.tieu_de_trang.text())
            self.danh_sach_trang.setCurrentIndex(self.request_page_index)
            self.tieu_de_trang.setText("Yêu cầu đặt lịch")
            self.cap_nhat_nut_menu(-1)
        self.request_page.reload()
        self.refresh_request_status()

    def back_from_requests(self):
        index,title=self.request_return
        self.chuyen_trang(index,title)
        self.refresh_request_status()

    def booking_request_updated(self,created_day):
        if created_day is not None:
            from giao_dien.lich_chup import monday
            self.lich_chup.first=monday(created_day)
        self.refresh_request_status()

    def closeEvent(self,event):
        self._request_timer.stop()
        super().closeEvent(event)

    def them_khach_tu_tong_quan(self):
        if self.can_page(1): self.danh_sach_trang.widget(1).them_khach_hang()

    def tao_trang_cho(self, ten_trang):
        trang = QWidget()
        layout = QVBoxLayout(trang)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        icon_theo_trang = {
            "Khách hàng": "♙",
            "Nhân viên": "♟",
            "Lịch chụp": "◷",
            "Dịch vụ": "◇",
            "Gói chụp": "▤",
            "Hợp đồng": "▣",
            "Thanh toán": "＄",
            "Album ảnh": "▧",
            "Phân tích AI": "✧",
            "Cài đặt": "⚙",
        }

        icon = QLabel(icon_theo_trang.get(ten_trang, "📷"))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFont(QFont("Segoe UI", 38))
        icon.setStyleSheet("color: #dc952f;")

        tieu_de = QLabel(ten_trang.upper())
        tieu_de.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tieu_de.setStyleSheet("""
            color: #edab4b;
            font-size: 23px;
            font-weight: 800;
            letter-spacing: 2px;
        """)

        mo_ta = QLabel(
            "Chức năng này sẽ được triển khai ở các bước tiếp theo."
        )
        mo_ta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mo_ta.setStyleSheet("color: #929292; font-size: 11px;")

        trang_thai = QLabel("TRIQUANG STUDIO  •  WORKSPACE")
        trang_thai.setAlignment(Qt.AlignmentFlag.AlignCenter)
        trang_thai.setStyleSheet("""
            color: #929292;
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 2px;
        """)

        layout.addWidget(icon)
        layout.addWidget(tieu_de)
        layout.addWidget(mo_ta)
        layout.addSpacing(8)
        layout.addWidget(trang_thai)

        return trang

    # ---------------------------------------------------------
    # CHUYEN TRANG
    # ---------------------------------------------------------

    def mo_goi_theo_dich_vu(self, service_id):
        if not self.can_page(4): return
        self.chuyen_trang(5, "Gói chụp")
        self.goi_chup.search.clear()
        self.goi_chup.status.setCurrentIndex(0)
        index = self.goi_chup.service.findData(service_id)
        self.goi_chup.service.setCurrentIndex(max(0, index))

    def chuyen_trang(self, vi_tri, ten_trang):
        if not self.can_page(vi_tri): return
        if vi_tri==2 and not self.admin: ten_trang="Hồ sơ của tôi"
        if vi_tri in (4,5):
            vi_tri,ten_trang=4,"Dịch vụ & Gói chụp"
        if vi_tri in (7,11):
            vi_tri,ten_trang=7,"Thu chi & Thanh toán"
        if vi_tri==14:ten_trang="Thống kê & Báo cáo"
        self.danh_sach_trang.setCurrentIndex(vi_tri)
        if vi_tri == 0:
            self.tong_quan.refresh()
        elif vi_tri == 1:
            # Khách mới/lịch mới có thể đã được tạo từ trang yêu cầu đặt lịch.
            # Tải lại hồ sơ khi mở trang, thay vì dùng danh sách lúc đăng nhập.
            self.danh_sach_trang.currentWidget().tai_du_lieu()
        elif vi_tri == 3:
            self.lich_chup.reload()
        elif vi_tri == 4:
            self.dich_vu.reload()
        elif vi_tri == 5:
            self.goi_chup.reload()
        elif vi_tri in (6, 7, 8, 9):
            self.danh_sach_trang.currentWidget().reload()
        if vi_tri in (12, 13, 14):
            self.danh_sach_trang.currentWidget().reload()
        self.tieu_de_trang.setText(ten_trang)

        if vi_tri < len(self.danh_sach_nut):
            self.cap_nhat_nut_menu(vi_tri)
        else:
            self.cap_nhat_nut_menu(-1)
