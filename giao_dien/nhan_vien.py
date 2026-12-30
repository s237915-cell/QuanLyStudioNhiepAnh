
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QLineEdit,
    QVBoxLayout, QHBoxLayout, QGridLayout, QMessageBox, QDialog, QMenu,
    QDialogButtonBox, QComboBox, QFormLayout, QCheckBox
)
import pyodbc

from PyQt6.QtCore import Qt

from xu_ly import nhan_su
from giao_dien.tong_quan import clock, label, STYLE


class FormNhanVien(QDialog):

    def __init__(self, parent=None, du_lieu=None):
        super().__init__(parent)

        self.du_lieu = du_lieu
        self.setWindowTitle("Thông tin nhân viên")
        self.setMinimumWidth(540)
        self.setModal(True)

        self.setStyleSheet("""
            QDialog {
                background-color: #171717;
            }
            QLabel {
                color: #c6c6c6;
                font-size: 11px;
            }
            QLineEdit, QComboBox {
                background-color: #242424;
                color: #f2f2f2;
                border: 1px solid #505050;
                border-radius: 7px;
                padding: 7px;
                font-size: 11px;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #dc952f;
            }
            QComboBox QAbstractItemView {
                background-color: #242424;
                color: #f2f2f2;
                selection-background-color: #2c2c2c;
            }
            QPushButton {
                background-color: #242424;
                color: #f2f2f2;
                border: 1px solid #505050;
                border-radius: 7px;
                padding: 9px 17px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #2c2c2c;
            }
        """)

        self.tao_giao_dien()

        if du_lieu:
            self.nap_du_lieu(du_lieu)

    def tao_giao_dien(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(8)

        tieu_de = QLabel(
            "CHỈNH SỬA NHÂN VIÊN" if self.du_lieu
            else "THÊM NHÂN VIÊN MỚI"
        )
        tieu_de.setStyleSheet("""
            color: #f2f2f2;
            font-size: 17px;
            font-weight: 800;
            letter-spacing: 1px;
        """)
        layout.addWidget(tieu_de)

        mo_ta = QLabel("Chọn bộ phận chính. Thợ chụp và thợ quay có thể kiêm hậu kỳ.")
        mo_ta.setStyleSheet("color: #929292; font-size: 10px;")
        layout.addWidget(mo_ta)

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)

        self.txt_ho_ten = QLineEdit()
        self.txt_ho_ten.setPlaceholderText("Nhập họ và tên")

        self.cbo_gioi_tinh = QComboBox()
        self.cbo_gioi_tinh.addItems(["Chưa chọn", "Nam", "Nữ", "Khác"])

        self.txt_ngay_sinh = QLineEdit()
        self.txt_ngay_sinh.setPlaceholderText("YYYY-MM-DD")

        self.txt_sdt = QLineEdit()
        self.txt_sdt.setPlaceholderText("Nhập số điện thoại")

        self.txt_email = QLineEdit()
        self.txt_email.setPlaceholderText("Nhập email")

        self.txt_dia_chi = QLineEdit()
        self.txt_dia_chi.setPlaceholderText("Nhập địa chỉ")

        self.cbo_bo_phan = QComboBox()
        self.cbo_bo_phan.addItems(nhan_su.DEPARTMENTS)
        self.cbo_bo_phan.setPlaceholderText("Chọn bộ phận")
        self.cbo_bo_phan.setCurrentIndex(-1)
        self.kiem_hau_ky = QCheckBox("Kiêm hậu kỳ")
        self.kiem_hau_ky.setStyleSheet("color:#f4c57a; padding:4px;")
        self.kiem_hau_ky.setToolTip("Nhân viên sẽ xuất hiện cả trong nhóm Hậu kỳ.")
        self.cbo_bo_phan.currentTextChanged.connect(self.toggle_post)
        self.toggle_post("")

        self.txt_ngay_vao_lam = QLineEdit()
        self.txt_ngay_vao_lam.setPlaceholderText("YYYY-MM-DD")

        self.cbo_trang_thai = QComboBox()
        self.cbo_trang_thai.addItems([
            "Đang làm việc",
            "Tạm nghỉ",
            "Đã nghỉ việc"
        ])

        cac_truong = [
            ("Họ và tên *", self.txt_ho_ten),
            ("Giới tính", self.cbo_gioi_tinh),
            ("Ngày sinh", self.txt_ngay_sinh),
            ("Số điện thoại", self.txt_sdt),
            ("Email", self.txt_email),
            ("Địa chỉ", self.txt_dia_chi),
            ("Bộ phận chính *", self.cbo_bo_phan),
            ("", self.kiem_hau_ky),
            ("Ngày vào làm", self.txt_ngay_vao_lam),
            ("Trạng thái", self.cbo_trang_thai)
        ]

        for dong, (nhan, truong) in enumerate(cac_truong):
            form.addWidget(QLabel(nhan), dong, 0)
            form.addWidget(truong, dong, 1)

        layout.addLayout(form)

        nut_xac_nhan = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )

        nut_xac_nhan.button(
            QDialogButtonBox.StandardButton.Save
        ).setText("Lưu thông tin")

        nut_xac_nhan.button(
            QDialogButtonBox.StandardButton.Cancel
        ).setText("Hủy")

        nut_xac_nhan.accepted.connect(self.kiem_tra_du_lieu)
        nut_xac_nhan.rejected.connect(self.reject)

        layout.addWidget(nut_xac_nhan)

    def toggle_post(self, primary):
        enabled = primary in nhan_su.DUAL
        self.kiem_hau_ky.setVisible(enabled)
        if not enabled:
            self.kiem_hau_ky.setChecked(False)

    def profile_role(self):
        primary = self.cbo_bo_phan.currentText()
        if primary in nhan_su.DUAL and self.kiem_hau_ky.isChecked():
            return primary + " + " + nhan_su.POST
        return primary

    def nap_du_lieu(self, du_lieu):
        # MaNV, HoTen, GioiTinh, NgaySinh, SDT,
        # Email, DiaChi, ChucVu, NgayVaoLam, TrangThai

        self.txt_ho_ten.setText(str(du_lieu[1] or ""))

        gioi_tinh = str(du_lieu[2] or "Chưa chọn")
        index = self.cbo_gioi_tinh.findText(gioi_tinh)
        self.cbo_gioi_tinh.setCurrentIndex(index if index >= 0 else 0)

        self.txt_ngay_sinh.setText(
            du_lieu[3].strftime("%Y-%m-%d") if du_lieu[3] else ""
        )

        self.txt_sdt.setText(str(du_lieu[4] or ""))
        self.txt_email.setText(str(du_lieu[5] or ""))
        self.txt_dia_chi.setText(str(du_lieu[6] or ""))
        role = du_lieu[7] or ""
        roles = nhan_su.skills(role)
        if roles:
            self.cbo_bo_phan.setCurrentText(roles[0])
            self.kiem_hau_ky.setChecked(len(roles) == 2)
        elif role:
            self.cbo_bo_phan.setPlaceholderText(f"Chọn lại bộ phận (cũ: {role})")

        self.txt_ngay_vao_lam.setText(
            du_lieu[8].strftime("%Y-%m-%d") if du_lieu[8] else ""
        )

        trang_thai = str(du_lieu[9] or "Đang làm việc")
        if trang_thai in nhan_su.ACTIVE:
            trang_thai = "Đang làm việc"
        index = self.cbo_trang_thai.findText(trang_thai)

        if index < 0:
            self.cbo_trang_thai.addItem(trang_thai)
            index = self.cbo_trang_thai.findText(trang_thai)

        self.cbo_trang_thai.setCurrentIndex(index)

    def kiem_tra_du_lieu(self):
        from datetime import date

        ho_ten = self.txt_ho_ten.text().strip()
        sdt = self.txt_sdt.text().strip()
        email = self.txt_email.text().strip()

        if not ho_ten:
            QMessageBox.warning(
                self, "Thiếu thông tin",
                "Vui lòng nhập họ và tên nhân viên."
            )
            self.txt_ho_ten.setFocus()
            return

        if len(ho_ten) > 100:
            QMessageBox.warning(
                self, "Thông tin không hợp lệ",
                "Họ tên không được vượt quá 100 ký tự."
            )
            return

        if len(sdt) > 15:
            QMessageBox.warning(
                self, "Thông tin không hợp lệ",
                "Số điện thoại không được vượt quá 15 ký tự."
            )
            return

        if len(email) > 100:
            QMessageBox.warning(
                self, "Thông tin không hợp lệ",
                "Email không được vượt quá 100 ký tự."
            )
            return

        if len(self.txt_dia_chi.text().strip()) > 255:
            QMessageBox.warning(
                self, "Thông tin không hợp lệ",
                "Địa chỉ không được vượt quá 255 ký tự."
            )
            return

        if self.cbo_bo_phan.currentIndex() < 0:
            QMessageBox.warning(self, "Thiếu thông tin", "Chọn bộ phận chính cho nhân viên.")
            self.cbo_bo_phan.setFocus()
            return

        if len(self.cbo_gioi_tinh.currentText()) > 10:
            QMessageBox.warning(
                self, "Thông tin không hợp lệ",
                "Giới tính không được vượt quá 10 ký tự."
            )
            return

        for ten_truong, o_nhap in [
            ("Ngày sinh", self.txt_ngay_sinh),
            ("Ngày vào làm", self.txt_ngay_vao_lam)
        ]:
            gia_tri = o_nhap.text().strip()

            if gia_tri:
                try:
                    ngay = date.fromisoformat(gia_tri)
                    if ngay > date.today():
                        raise ValueError
                except ValueError:
                    QMessageBox.warning(
                        self, "Ngày không hợp lệ",
                        f"{ten_truong} phải có dạng YYYY-MM-DD "
                        "và không được là ngày trong tương lai."
                    )
                    o_nhap.setFocus()
                    return

        self.accept()

    def lay_du_lieu(self):
        gioi_tinh = self.cbo_gioi_tinh.currentText()
        if gioi_tinh == "Chưa chọn":
            gioi_tinh = None

        ngay_sinh = self.txt_ngay_sinh.text().strip() or None
        ngay_vao_lam = self.txt_ngay_vao_lam.text().strip() or None

        return {
            "HoTen": self.txt_ho_ten.text().strip(),
            "GioiTinh": gioi_tinh,
            "NgaySinh": ngay_sinh,
            "SDT": self.txt_sdt.text().strip() or None,
            "Email": self.txt_email.text().strip() or None,
            "DiaChi": self.txt_dia_chi.text().strip() or None,
            "ChucVu": self.profile_role(),
            "NgayVaoLam": ngay_vao_lam,
            "TrangThai": self.cbo_trang_thai.currentText()
        }


ERRORS = (pyodbc.Error, ConnectionError, PermissionError, RuntimeError, ValueError)


def error_message(exc):
    if isinstance(exc, pyodbc.Error) or isinstance(exc, RuntimeError):
        return "Không thực hiện được thao tác. Kiểm tra SQL Server và thử lại."
    return str(exc)


from PyQt6.QtCore import (QObject, QRunnable, QThreadPool, pyqtSignal, QSize, QRect,
                          QBuffer, QIODevice, QTimer)
from PyQt6.QtWidgets import (QListWidget, QListWidgetItem, QStyledItemDelegate, QStyle,
                             QTabBar, QScrollArea, QButtonGroup, QFileDialog, QSizePolicy)
from PyQt6.QtGui import QColor, QPainter, QPixmap, QImageReader, QPainterPath
from giao_dien.tong_quan import line_icon
from xu_ly import ho_so_nhan_vien as staff
import unicodedata


def fold(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", str(s or "").casefold().replace("đ","d"))
                   if not unicodedata.combining(ch))


def status(row):
    return "Đang làm việc" if row[9] in nhan_su.ACTIVE else row[9] or "Chưa cập nhật"


def tint(row):
    return "#7edbb0" if row[9] in nhan_su.ACTIVE else "#f3bb69" if row[9]=="Tạm nghỉ" else "#b3b5c3"


def portrait(row):
    photo = QPixmap()
    has_photo = row[10] and photo.loadFromData(bytes(row[10]))
    pix = QPixmap(224,224)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(0,0,224,224,32,32)
    painter.setClipPath(path)
    bg,fg = (("#383048","#e1caff"),("#233d3d","#96e5d1"),("#433321","#ffd296"),
             ("#233553","#b3ceff"))[row[0]%4]
    painter.fillRect(pix.rect(),QColor(bg))
    if has_photo:
        d = min(photo.width(),photo.height())
        painter.drawPixmap(pix.rect(),photo,QRect((photo.width()-d)//2,(photo.height()-d)//2,d,d))
    else:
        words = row[1].strip().split()
        text = (words[0][0]+words[-1][0] if len(words)>1 else words[0][0] if words else "?")
        font = painter.font()
        font.setPixelSize(80)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(fg))
        painter.drawText(pix.rect(),Qt.AlignmentFlag.AlignCenter,text.upper())
    painter.end()
    return pix


class Result(QObject):
    ready = pyqtSignal(int,object,str)


class Fetch(QRunnable):
    def __init__(self, epoch, operation, *args):
        super().__init__()
        self.epoch, self.operation, self.args = epoch,operation,args
        self.signals = Result()

    def run(self):
        try:
            data = self.operation(*self.args)
        except Exception as exc:
            self.signals.ready.emit(self.epoch,None,error_message(exc))
        else:
            self.signals.ready.emit(self.epoch,data,"")


class StaffDelegate(QStyledItemDelegate):
    def __init__(self, page):
        super().__init__(page)
        self.page = page

    def paint(self,p,opt,index):
        if index.row() >= len(self.page.filtered):
            return
        row = self.page.filtered[index.row()]
        grid = self.page.grid.isChecked()
        rect = opt.rect.adjusted(3,3,-3,-4)
        active = opt.state & QStyle.StateFlag.State_Selected
        hover = opt.state & QStyle.StateFlag.State_MouseOver
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.setPen(QColor("#efb65b" if active else "#41424a" if hover else "#2c2d33"))
        p.setBrush(QColor("#382b1d" if active else "#2a2b31" if hover else "#212227"))
        p.drawRoundedRect(rect,11,11)
        x,y,w,h = rect.x(),rect.y(),rect.width(),rect.height()
        size = 72 if grid else 60
        ax = x+(w-size)//2 if grid else x+12
        ay = y+12 if grid else y+(h-size)//2
        p.drawPixmap(QRect(ax,ay,size,size),self.page.photos[row[0]])
        def draw(text,x0,y0,width,px,col,bold=False,center=False):
            font = opt.font
            font.setPixelSize(px)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(col))
            bounds = QRect(x0,y0,max(1,width),22)
            flags = Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignHCenter if center else Qt.AlignmentFlag.AlignLeft)
            p.drawText(bounds,flags,p.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,bounds.width()))
        role = nhan_su.role_label(row[7])
        badge = "●  "+status(row)
        if grid:
            draw(row[1],x+6,y+89,w-12,15,"#ffffff",True,True)
            draw(role,x+6,y+112,w-12,12,"#c2c4ce",False,True)
            draw(badge,x+6,y+138,w-12,12,tint(row),False,True)
        else:
            wide = w>=425
            available = w-(216 if wide else 96)
            draw(row[1],x+85,y+(19 if wide else 9),available,16,"#ffffff",True)
            draw(role,x+85,y+(44 if wide else 31),available,13,"#c2c4ce")
            draw(badge,x+w-127 if wide else x+85,y+(31 if wide else 53),124,12,tint(row))
        p.restore()


class NhanVienPage(QWidget):
    def __init__(self,parent=None,account=None):
        super().__init__(parent)
        self.account = account or {}
        self.admin = self.account.get("Quyen")=="Admin"
        self.rows, self.filtered, self.photos = [],[],{}
        self.selected = None
        self.epoch = self.detail_epoch = 0
        self.photo_column = False
        self.actions = []
        self.setObjectName("staffPage")
        self.setStyleSheet(STYLE + """
            QWidget#staffPage {background:#101010;color:#fafafa;}
            QFrame#panel {background:#1a1b1f;border-radius:13px;border:1px solid #303136;}
            QFrame#entry {background:#24252a;border-radius:9px;}
            QLabel {background:transparent;color:#f0f0f2;font-size:13px;}
            QLabel#muted {color:#b2b4bf; font-size:12px;}
            QLabel#strong {font-size:16px;font-weight:700;}
            QLabel#name {font-size:21px;font-weight:700;}
            QLineEdit,QComboBox {border:1px solid #404146;padding:8px;border-radius:7px;}
            QComboBox QAbstractItemView {background:#242424;color:#eeeeee;}
            QListWidget,QScrollArea,QWidget#stack {background:transparent;border:0;}
            QPushButton {padding:8px 10px; font-size:13px;}
            QPushButton:checked {background:#392b1b;border-color:#dda448;color:#ffc86c;}
            QTabBar::tab {background:transparent;color:#cccdd4;padding:10px 9px;border-bottom:2px solid #393a42;}
            QTabBar::tab:selected {color:#ffc567;border-bottom:2px solid #efb14e;font-weight:700;}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(12)
        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.values = []
        for title,icon,color in (("Tổng nhân viên","people","#f4b65a"),("Đang làm việc","people","#80d9aa"),
                                 ("Có lịch hôm nay","calendar","#93baff"),("Đã nghỉ việc","clock","#c3c5cf")):
            if not self.admin:
                break
            panel = QFrame(objectName="panel")
            body = QHBoxLayout(panel)
            mark = QLabel()
            mark.setPixmap(line_icon(icon,color).pixmap(23,23))
            mark.setFixedSize(40,40)
            mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
            mark.setStyleSheet(f"background:#27282e;color:{color};border-radius:10px;")
            body.addWidget(mark)
            texts = QVBoxLayout()
            texts.setSpacing(1)
            texts.addWidget(label(title,"muted"))
            value = label("—")
            value.setStyleSheet("font-size:23px;font-weight:700;")
            texts.addWidget(value)
            body.addLayout(texts,1)
            stats.addWidget(panel,1)
            self.values.append(value)
        if self.admin:
            root.addLayout(stats)

        tools = QHBoxLayout()
        self.search = QLineEdit(placeholderText="Tìm tên, điện thoại, email, bộ phận…")
        self.search.setClearButtonEnabled(True)
        tools.addWidget(self.search,1)
        self.departments = QComboBox()
        self.departments.addItems(("Tất cả bộ phận",*nhan_su.DEPARTMENTS))
        self.departments.setMaximumWidth(210)
        self.status = QComboBox()
        self.status.addItems(("Tất cả trạng thái","Đang làm việc","Tạm nghỉ","Đã nghỉ việc"))
        tools.addWidget(self.departments)
        tools.addWidget(self.status)
        refresh = QPushButton(line_icon("refresh")," Làm mới")
        refresh.clicked.connect(self.tai_du_lieu)
        tools.addWidget(refresh)
        if self.admin:
            add = QPushButton("+ Thêm nhân viên",objectName="overviewPrimary")
            add.clicked.connect(lambda:self.edit_employee())
            tools.addWidget(add)
        root.addLayout(tools)
        self.notice = label("","muted")
        self.notice.hide()
        root.addWidget(self.notice)
        body = QHBoxLayout()
        root.addLayout(body,1)
        left = QFrame(objectName="panel")
        body.addWidget(left,46)
        layout = QVBoxLayout(left)
        header = QHBoxLayout()
        self.count = label("Nhân viên","strong")
        header.addWidget(self.count,1)
        self.modes = QButtonGroup(self)
        for text in ("Danh sách","Lưới"):
            b = QPushButton(text)
            b.setCheckable(True)
            self.modes.addButton(b)
            header.addWidget(b)
            if text=="Lưới":
                self.grid = b
            else:
                b.setChecked(True)
        layout.addLayout(header)
        self.bang = QListWidget()
        self.bang.setItemDelegate(StaffDelegate(self))
        self.bang.setMouseTracking(True)
        self.bang.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.bang.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.bang.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.bang.setMovement(QListWidget.Movement.Static)
        self.bang.setSpacing(0)
        layout.addWidget(self.bang,1)
        self.empty = label("Không tìm thấy nhân viên.","muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty,1)
        self.empty.hide()
        right = QFrame(objectName="panel")
        body.addWidget(right,54)
        profile = QVBoxLayout(right)
        profile.setContentsMargins(15,14,15,12)
        profile.setSpacing(9)
        identity = QHBoxLayout()
        self.avatar = QLabel()
        self.avatar.setFixedSize(98,98)
        identity.addWidget(self.avatar)
        meta = QVBoxLayout()
        self.name = label("Chọn nhân viên","name")
        self.badge = label("")
        self.role = label("","muted")
        for item in (self.name,self.badge,self.role):
            meta.addWidget(item)
        identity.addLayout(meta,1)
        profile.addLayout(identity)
        if self.admin:
            actions = QHBoxLayout()
            for title,slot in (("Sửa hồ sơ",lambda:self.edit_employee(self.selected)),
                               ("Tài khoản && phân quyền",lambda:self.manage_accounts())):
                button = QPushButton(title)
                button.clicked.connect(slot)
                actions.addWidget(button)
                self.actions.append(button)
            menu_button = QPushButton("Tùy chọn")
            menu_button.setFixedWidth(102)
            menu_button.setAccessibleName("Ảnh đại diện và thao tác khác")
            menu_button.setToolTip("Đổi ảnh, gỡ ảnh hoặc xóa hồ sơ")
            menu = QMenu(menu_button)
            menu.setStyleSheet("QMenu{background:#25262a;color:#fafafa;} QMenu::item{padding:9px 14px;} QMenu::item:selected{background:#65461f;}")
            menu.addAction("Đổi ảnh đại diện…",lambda:self.photo_edit(False))
            self.remove_photo = menu.addAction("Gỡ ảnh đại diện",lambda:self.photo_edit(True))
            menu.addSeparator()
            menu.addAction("Xóa hồ sơ…",self.delete_employee)
            menu_button.setMenu(menu)
            actions.addWidget(menu_button)
            self.actions.append(menu_button)
            profile.addLayout(actions)
            self.avatar.setCursor(Qt.CursorShape.PointingHandCursor)
            self.avatar.setToolTip("Nhấn để thay ảnh đại diện")
            self.avatar.mousePressEvent = lambda event: self.photo_edit(False) if event.button() == Qt.MouseButton.LeftButton else None
        for button in self.actions:
            button.setEnabled(False)
        fields = QGridLayout()
        fields.setHorizontalSpacing(15)
        self.info = []
        for i,caption in enumerate(("Điện thoại","Email","Ngày vào làm")):
            fields.addWidget(label(caption,"muted"),i,0)
            val = label("—")
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            fields.addWidget(val,i,1)
            self.info.append(val)
        fields.setColumnStretch(1,1)
        profile.addLayout(fields)
        self.tabs = QTabBar()
        for text in ("Lịch làm việc","Công việc","Thiết bị"):
            self.tabs.addTab(text)
        profile.addWidget(self.tabs)
        self.stream = QScrollArea()
        self.stream.setWidgetResizable(True)
        self.stream.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        profile.addWidget(self.stream,1)
        self.search.textChanged.connect(self.render)
        self.departments.currentIndexChanged.connect(self.render)
        self.status.currentIndexChanged.connect(self.render)
        self.grid.toggled.connect(self.set_mode)
        self.bang.currentRowChanged.connect(self.show_profile)
        self.tabs.currentChanged.connect(self.read_tab)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.fetch_tab)
        self.clear_filters = QPushButton("Xóa bộ lọc")
        self.clear_filters.clicked.connect(self.reset_search)
        layout.addWidget(self.clear_filters)
        self.clear_filters.hide()

    def reset_search(self):
        for widget in (self.search,self.departments,self.status):
            widget.blockSignals(True)
            if widget is self.search:
                widget.clear()
            else:
                widget.setCurrentIndex(0)
            widget.blockSignals(False)
        self.render()

    def showEvent(self,event):
        super().showEvent(event)
        self.tai_du_lieu()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"bang"):
            QTimer.singleShot(0,self.fit_items)

    def set_mode(self):
        grid = self.grid.isChecked()
        for i in range(self.bang.count()):
            self.bang.item(i).setSizeHint(QSize(140,178 if grid else 92))
        self.bang.setViewMode(QListWidget.ViewMode.IconMode if grid else QListWidget.ViewMode.ListMode)
        self.bang.setMovement(QListWidget.Movement.Static)
        self.bang.setWrapping(grid)
        self.fit_items()

    def fit_items(self):
        if self.grid.isChecked():
            width = self.bang.width()-22
            column = max(120,width//max(2,width//185))
            self.bang.setGridSize(QSize(column,178))
            for i in range(self.bang.count()):
                self.bang.item(i).setSizeHint(QSize(column-2,178))
        else:
            self.bang.setGridSize(QSize())
        self.bang.doItemsLayout()
        if self.bang.currentItem():
            self.bang.scrollToItem(self.bang.currentItem())

    def tai_du_lieu(self,focus=None):
        self.epoch += 1
        self.detail_epoch += 1
        self.timer.stop()
        self.focus_id = focus if type(focus) is int else self.selected[0] if self.selected else None
        self.notice.setText("Đang tải hồ sơ…")
        self.notice.show()
        job = Fetch(self.epoch,staff.directory,self.account)
        job.signals.ready.connect(self.loaded)
        QThreadPool.globalInstance().start(job)

    def loaded(self,epoch,result,error):
        if epoch!=self.epoch:
            return
        self.notice.setText(error)
        self.notice.setVisible(bool(error))
        self.rows,self.photo_column = result if result is not None else ([],False)
        self.photos = {r[0]:portrait(r) for r in self.rows}
        for item,total in zip(self.values,(len(self.rows),sum(r[9] in nhan_su.ACTIVE for r in self.rows),
                                           sum(r[11] for r in self.rows),sum(r[9]=="Đã nghỉ việc" for r in self.rows))):
            item.setText(str(total) if not error else "—")
        self.render(focus=self.focus_id)

    def render(self,*args,focus=None):
        term = fold(self.search.text().strip())
        key = focus if focus is not None else self.selected[0] if self.selected else None
        self.filtered = [r for r in self.rows
            if (not self.departments.currentIndex() or self.departments.currentText() in nhan_su.skills(r[7]))
            and (not self.status.currentIndex() or status(r)==self.status.currentText())
            and (term in fold(nhan_su.role_label(r[7])) or any(term in fold(r[i]) for i in (0,1,4,5,7)))]
        self.bang.blockSignals(True)
        self.bang.clear()
        target = 0
        for i,row in enumerate(self.filtered):
            item = QListWidgetItem(row[1])
            item.setSizeHint(QSize(140,178 if self.grid.isChecked() else 92))
            item.setToolTip(f"{row[1]} · {nhan_su.role_label(row[7])}")
            self.bang.addItem(item)
            if row[0]==key:
                target = i
        self.count.setText(f"Nhân viên  ·  {len(self.filtered)}")
        self.bang.setVisible(bool(self.filtered))
        self.empty.setVisible(not self.filtered)
        self.clear_filters.setVisible(bool(self.rows and not self.filtered))
        self.bang.setCurrentRow(target if self.filtered else -1)
        self.bang.blockSignals(False)
        self.fit_items()
        self.show_profile()

    def show_profile(self):
        i = self.bang.currentRow()
        row = self.filtered[i] if 0<=i<len(self.filtered) else None
        self.selected = row
        for button in self.actions:
            button.setEnabled(bool(row))
        if self.admin:
            self.remove_photo.setEnabled(bool(row and row[10]))
        self.avatar.clear()
        self.name.setText(row[1] if row else "Chưa chọn nhân viên")
        self.name.setToolTip(f"Nhân viên #{row[0]}" if row else "")
        self.badge.clear()
        self.role.clear()
        for val in self.info:
            val.setText("—")
        if row:
            self.avatar.setPixmap(self.photos[row[0]].scaled(98,98,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
            self.badge.setText("●  "+status(row))
            self.badge.setStyleSheet(f"color:{tint(row)}; font-weight:600;")
            self.role.setText(nhan_su.role_label(row[7]))
            for item,val in zip(self.info,(row[4],row[5],row[8].strftime("%d/%m/%Y") if row[8] else None)):
                item.setText(val or "—")
        self.read_tab()

    def stack(self,message=""):
        host = QWidget(objectName="stack")
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0,2,4,2)
        layout.setSpacing(8)
        if message:
            layout.addWidget(label(message,"muted"))
            layout.addStretch()
        self.stream.setWidget(host)
        return layout

    def read_tab(self):
        self.detail_epoch += 1
        self.timer.stop()
        self.stack("Đang tải…" if self.selected else "")
        if self.selected:
            self.timer.start(95)

    def fetch_tab(self):
        if self.selected:
            job = Fetch(self.detail_epoch,staff.records,self.account,self.selected[0],self.tabs.currentIndex())
            job.signals.ready.connect(self.tab_ready)
            QThreadPool.globalInstance().start(job)

    def tab_ready(self,epoch,rows,error):
        if epoch!=self.detail_epoch:
            return
        tab = self.tabs.currentIndex()
        if error or not rows:
            self.stack(error or ("Chưa có lịch phân công.","Chưa có công việc.","Chưa có lịch sử mượn thiết bị.")[tab])
            return
        layout = self.stack()
        now = staff.today()
        if tab==0:
            def upcoming(r):
                return r[0] and r[0]>=now and r[5] not in nhan_su.BLOCKED
            rows = [r for r in rows if upcoming(r)] + [r for r in reversed(rows) if not upcoming(r)]
        def date_text(day):
            return day.strftime("%d/%m/%Y") if day else "—"
        for r in rows:
            alert = False
            if tab==0:
                day,start,end,role,team,state,place = r
                title = f"{date_text(day)}   ·   {clock(start)} – {clock(end)}"
                info = "  ·  ".join(x for x in (role,team,place) if x)
            elif tab==1:
                title,due,priority,state,desc = r
                alert = bool(due and due<now and state not in ("Hoàn thành","Đã hủy"))
                info = f"Hạn {date_text(due)}  ·  Ưu tiên {priority}" + ("\n"+desc if desc else "")
            else:
                title,start,due,end,condition,booking = r
                alert = bool(not end and due and due<now)
                state = "Đã trả" if end else "Đang mượn"
                info = f"Mượn {date_text(start)}  ·  " + (f"Trả {date_text(end)}" if end else f"Hạn {date_text(due)}")
                if condition:
                    info += "  ·  "+condition
                if booking:
                    info += f"  ·  Lịch #{booking}"
            frame = QFrame(objectName="entry")
            body = QVBoxLayout(frame)
            body.setContentsMargins(12,10,12,10)
            head = QHBoxLayout()
            head.addWidget(label(title,"strong"),1)
            badge = label(("Quá hạn · " if alert else "")+(state or "—"))
            color = "#ff9995" if alert else "#81dcad" if state in ("Đã xác nhận","Đã trả","Hoàn thành") else "#e8b973"
            badge.setStyleSheet(f"color:{color};font-size:12px;")
            head.addWidget(badge)
            body.addLayout(head)
            if info:
                body.addWidget(label(info,"muted"))
            layout.addWidget(frame)
        layout.addStretch()

    def photo_edit(self,remove):
        row = self.selected
        if not row or not self.admin:
            return
        if not self.photo_column:
            QMessageBox.information(self,"Ảnh đại diện","Hãy chạy database/CapNhat_AnhNhanVien.sql một lần rồi nhấn Làm mới.")
            return
        data = None
        if remove:
            if QMessageBox.question(self,"Gỡ ảnh",f"Gỡ ảnh đại diện của {row[1]}?",
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                return
        else:
            path,_ = QFileDialog.getOpenFileName(self,"Chọn ảnh đại diện","","Ảnh (*.png *.jpg *.jpeg *.webp)")
            if not path:
                return
            reader = QImageReader(path)
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid() and max(size.width(),size.height())>640:
                reader.setScaledSize(size.scaled(640,640,Qt.AspectRatioMode.KeepAspectRatio))
            image = reader.read()
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            if image.isNull() or not image.save(buf,"JPEG",88):
                QMessageBox.warning(self,"Ảnh đại diện","Không đọc được ảnh. Hãy thử ảnh JPG hoặc PNG.")
                return
            data = bytes(buf.data())
        try:
            staff.change_photo(self.account,row,data)
        except ERRORS as exc:
            QMessageBox.warning(self,"Chưa lưu ảnh",error_message(exc))
            return
        self.tai_du_lieu(row[0])

    def edit_employee(self,row=None):
        if not self.admin:
            return
        form = FormNhanVien(self,row)
        while form.exec()==QDialog.DialogCode.Accepted:
            data = form.lay_du_lieu()
            if row and data["TrangThai"]=="Đã nghỉ việc" and row[9]!="Đã nghỉ việc":
                if QMessageBox.question(self,"Xác nhận nghỉ việc",
                        "Chuyển nhân viên sang Đã nghỉ việc và khóa đăng nhập? Lịch sử sẽ được giữ lại.",
                        QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                    continue
            try:
                key = staff.save(self.account,row,data)
            except ERRORS as exc:
                QMessageBox.warning(self,"Chưa lưu được",error_message(exc))
                continue
            for widget in (self.search,self.departments,self.status):
                widget.blockSignals(True)
                if widget is self.search:
                    widget.clear()
                else:
                    widget.setCurrentIndex(0)
                widget.blockSignals(False)
            self.tai_du_lieu(key)
            if data["TrangThai"] in nhan_su.ACTIVE:
                if row is None and QMessageBox.question(self,"Đã thêm nhân viên","Tạo tài khoản đăng nhập ngay?")==QMessageBox.StandardButton.Yes:
                    self.manage_accounts(key,data["HoTen"])
                elif row and row[9]=="Đã nghỉ việc":
                    QMessageBox.information(self,"Đã khôi phục hồ sơ","Để mở lại đăng nhập, chọn Tài khoản & phân quyền.")
            break

    def delete_employee(self):
        row = self.selected
        if not self.admin or not row:
            return
        if QMessageBox.question(self,"Xóa hồ sơ",f"Xóa vĩnh viễn hồ sơ {row[1]}? Để giữ lịch sử, chọn Sửa hồ sơ → Đã nghỉ việc.",
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
            return
        try:
            staff.remove(self.account,row)
        except ERRORS as exc:
            QMessageBox.warning(self,"Chưa xóa được", "Hồ sơ có dữ liệu liên quan. Hãy dùng trạng thái Đã nghỉ việc."
                                if isinstance(exc,pyodbc.IntegrityError) else error_message(exc))
            return
        self.tai_du_lieu()

    def manage_accounts(self, employee_id=None, name=None):
        if not self.admin:
            return
        if employee_id is None:
            if not self.selected:
                return
            employee_id, name = self.selected[:2]
        dialog = AccountDialog(self, self.account, employee_id, name)
        dialog.exec()


class AccountDialog(QDialog):
    def __init__(self, parent, actor, employee_id, name):
        super().__init__(parent, objectName="overviewDialog")
        self.setWindowTitle("Tài khoản & phân quyền")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(460)
        self.actor, self.employee_id = actor, employee_id
        self.records = []
        layout = QVBoxLayout(self)
        layout.addWidget(label(name, "overviewSection"))
        layout.addWidget(label("Nhân viên tự nhận quyền theo chức vụ trong hồ sơ.\nAdmin có toàn quyền; chỉ cấp cho người quản lý.", "overviewMuted"))
        form = QFormLayout()
        self.selector = QComboBox()
        self.login = QLineEdit(maxLength=50)
        self.role = QComboBox()
        self.role.addItem("Nhân viên", "NhanVien")
        self.role.addItem("Admin · Toàn quyền quản trị", "Admin")
        self.enabled = QCheckBox("Cho phép đăng nhập")
        self.password = QLineEdit(echoMode=QLineEdit.EchoMode.Password, maxLength=128)
        self.confirm_password = QLineEdit(echoMode=QLineEdit.EchoMode.Password, maxLength=128)
        for title, widget in (("Tài khoản", self.selector), ("Tên đăng nhập", self.login),
                              ("Quyền", self.role), ("Trạng thái", self.enabled),
                              ("Mật khẩu mới", self.password), ("Nhập lại", self.confirm_password)):
            form.addRow(title, widget)
        layout.addLayout(form)
        self.feedback = label("", "overviewMuted")
        layout.addWidget(self.feedback)
        self.save = QPushButton("Lưu tài khoản", objectName="overviewPrimary")
        self.save.clicked.connect(self.save_changes)
        close = QPushButton("Đóng")
        close.clicked.connect(self.reject)
        layout.addWidget(self.save)
        layout.addWidget(close)
        self.selector.currentIndexChanged.connect(self.select_account)
        try:
            self.records = nhan_su.accounts(actor, employee_id)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            self.save.setEnabled(False)
            return
        self.selector.addItems([r[1] for r in self.records] or ["Tạo tài khoản mới"])
        self.select_account()

    def select_account(self):
        current = self.records[self.selector.currentIndex()] if self.records else None
        self.login.setText(current[1] if current else "")
        self.role.setCurrentIndex(1 if current and current[2] == "Admin" else 0)
        self.enabled.setChecked(bool(current[3]) if current else True)
        own = current is not None and current[0] == self.actor.get("MaTK")
        self.role.setEnabled(not own)
        self.enabled.setEnabled(not own)
        self.password.clear()
        self.confirm_password.clear()
        self.password.setPlaceholderText("Để trống nếu giữ mật khẩu cũ" if current else "Ít nhất 8 ký tự")

    def save_changes(self):
        password = self.password.text()
        if password != self.confirm_password.text():
            self.feedback.setText("Mật khẩu nhập lại chưa khớp.")
            return
        index = self.selector.currentIndex()
        current = self.records[index] if self.records else None
        role = self.role.currentData()
        if role == "Admin" and (current is None or current[2] != "Admin"):
            choice = QMessageBox.question(
                self, "Cấp quyền Admin", "Tài khoản này sẽ có toàn quyền quản trị. Tiếp tục?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
            )
            if choice != QMessageBox.StandardButton.Yes:
                return
        try:
            nhan_su.save_account(self.actor, self.employee_id, current[0] if current else None,
                                 self.login.text(), password, role, self.enabled.isChecked())
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        self.accept()


class AssignmentDialog(QDialog):
    def __init__(self, parent, actor, schedule_id, summary=""):
        super().__init__(parent, objectName="overviewDialog")
        self.setWindowTitle(f"Phân công lịch #{schedule_id}")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(470)
        self.actor, self.schedule_id = actor, schedule_id
        self.changed = False
        self.employees = []
        layout = QVBoxLayout(self)
        if summary:
            layout.addWidget(label(summary, "overviewMuted"))
        form = QFormLayout()
        self.employee, self.role = QComboBox(), QComboBox()
        self.role.setPlaceholderText("Chọn vai trò…")
        for text, widget in (("Nhân viên", self.employee), ("Vai trò buổi chụp", self.role)):
            form.addRow(text, widget)
        layout.addLayout(form)
        self.feedback = label("", "overviewMuted")
        layout.addWidget(self.feedback)
        actions = QHBoxLayout()
        self.save = QPushButton("Lưu phân công", objectName="overviewPrimary")
        self.remove = QPushButton("Gỡ phân công")
        close = QPushButton("Đóng")
        close.clicked.connect(self.reject)
        for button in (self.save, self.remove, close):
            actions.addWidget(button)
        layout.addLayout(actions)
        self.save.clicked.connect(lambda: self.apply(False))
        self.remove.clicked.connect(lambda: self.apply(True))
        self.employee.currentIndexChanged.connect(self.select_employee)
        self.reload()

    def reload(self):
        selected = self.employee.currentData()
        try:
            self.employees = nhan_su.assignment_options(self.actor, self.schedule_id)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            self.employees = []
        self.employee.blockSignals(True)
        self.employee.clear()
        for row in self.employees:
            self.employee.addItem(f"{row[1]} · {nhan_su.role_label(row[2])}" + (" · Đã phân công" if row[4] else ""), row[0])
        if selected is not None and self.employee.findData(selected) >= 0:
            self.employee.setCurrentIndex(self.employee.findData(selected))
        self.employee.blockSignals(False)
        self.select_employee()

    def select_employee(self):
        index = self.employee.currentIndex()
        self.role.clear()
        self.feedback.clear()
        self.remove.setEnabled(index >= 0 and bool(self.employees[index][4]))
        if index < 0:
            self.save.setEnabled(False)
            return
        row = self.employees[index]
        roles = nhan_su.assignment_roles(row[2])
        self.role.addItems(roles)
        self.role.setCurrentIndex(0 if roles else -1)
        self.save.setEnabled(bool(roles))
        if not roles:
            self.feedback.setText("Hãy cập nhật bộ phận trong hồ sơ nhân viên trước khi phân công.")
        elif row[3]:
            current = nhan_su.role_label(row[3])
            if current in roles:
                self.role.setCurrentText(current)
            else:
                self.feedback.setText(f"Vai trò cũ: {row[3]}. Chọn vai trò mới để thay thế.")
                self.role.setCurrentIndex(-1)
        elif len(roles)>1:
            self.feedback.setText("Chọn vai trò chính, chỉ hậu kỳ hoặc kiêm cả hai cho lịch này.")

    def apply(self, remove):
        try:
            nhan_su.assign(self.actor, self.schedule_id, self.employee.currentData(),
                           self.role.currentText(), remove=remove)
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        self.changed = True
        self.accept()
