import base64
import hashlib
import hmac
import json
from pathlib import Path
from contextlib import closing

import pyodbc
from PyQt6.QtCore import QObject, QRunnable, QRectF, QSize, QThreadPool, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QImage, QImageReader, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QLayout, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from database.ket_noi import ket_noi_sql
from xu_ly.nhan_su import ACTIVE, skills


def kiem_tra_mat_khau(mat_khau, mat_khau_hash):
    try:
        loai, so_vong, salt, hash_luu = mat_khau_hash.split("$")

        if loai != "pbkdf2_sha256":
            return False

        hash_moi = hashlib.pbkdf2_hmac(
            "sha256",
            mat_khau.encode("utf-8"),
            salt.encode("utf-8"),
            int(so_vong)
        )

        hash_moi = base64.urlsafe_b64encode(
            hash_moi
        ).decode("utf-8").rstrip("=")

        return hmac.compare_digest(hash_moi, hash_luu)

    except (AttributeError, ValueError, TypeError):
        return False


class KetQuaDangNhap(QObject):
    hoan_tat = pyqtSignal(object, str)


class XacThuc(QRunnable):
    def __init__(self, ten, mat_khau):
        super().__init__()
        self.ten = ten
        self.mat_khau = mat_khau
        self.tin_hieu = KetQuaDangNhap()

    def run(self):
        try:
            tai_khoan, loi = self.doc_tai_khoan()
        except (pyodbc.Error, RuntimeError, ValueError):
            tai_khoan, loi = None, "Không thể kết nối hoặc đọc dữ liệu đăng nhập. Vui lòng thử lại."
        finally:
            self.mat_khau = ""
        self.tin_hieu.hoan_tat.emit(tai_khoan, loi)

    def doc_tai_khoan(self):
        connection = ket_noi_sql()
        if connection is None:
            return None, "Không thể kết nối SQL Server. Vui lòng thử lại."
        with closing(connection), closing(connection.cursor()) as cursor:
            cursor.execute(
                """
                SELECT t.MaTK,t.TenDangNhap,t.MatKhauHash,t.Quyen,t.MaNV,t.TrangThai,n.ChucVu,n.TrangThai
                FROM dbo.TAI_KHOAN t LEFT JOIN dbo.NHAN_VIEN n ON n.MaNV=t.MaNV
                WHERE t.TenDangNhap = ?
                """,
                self.ten,
            )
            row = cursor.fetchone()

        if row is None or not kiem_tra_mat_khau(self.mat_khau, row[2]):
            return None, "Tên đăng nhập hoặc mật khẩu không chính xác."
        ma_tk, ten, _, quyen, ma_nv, trang_thai, chuc_vu, nv_state = row
        if not trang_thai:
            return None, "Tài khoản đang bị khóa. Vui lòng liên hệ quản trị viên."
        if quyen not in ("Admin", "NhanVien"):
            return None, "Tài khoản chưa có quyền truy cập dành cho nhân sự."
        if quyen == "NhanVien" and (not ma_nv or nv_state not in ACTIVE or not skills(chuc_vu)):
            return None, "Hồ sơ nhân viên chưa hoạt động hoặc chưa có chức vụ hợp lệ. Liên hệ Admin."
        return {"MaTK": ma_tk, "TenDangNhap": ten, "Quyen": quyen, "MaNV": ma_nv, "ChucVu":chuc_vu}, ""


ROOT = Path(__file__).resolve().parents[1]


def public_config(parent=None):
    config = getattr(parent, "config", None)
    if isinstance(config, dict):
        return config
    try:
        config = json.loads((ROOT / "studio_public.json").read_text(encoding="utf-8"))
        return config if isinstance(config, dict) else {}
    except (OSError, ValueError):
        return {}


def public_background(config):
    slides = config.get("banner_slides") or []
    paths = [slide.get("image") for slide in slides if isinstance(slide, dict)]
    albums = config.get("featured_albums") or {}
    if isinstance(albums, dict):
        order = config.get("featured_album_order")
        if not isinstance(order, list):
            order = list(albums)
        paths.extend(albums[key].get("image") for key in order
                     if isinstance(key, str) and isinstance(albums.get(key), dict))
    paths.extend(("tai_nguyen/banner/studio.jpg", "tai_nguyen/landing/portrait.jpg",
                  "tai_nguyen/banner/graduation.jpg", "tai_nguyen/banner/wedding.jpg"))
    for relative in paths:
        if not isinstance(relative, str) or not relative:
            continue
        reader = QImageReader(str(ROOT / relative))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > 2200:
            reader.setScaledSize(size.scaled(QSize(2200, 2200), Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read()
        if not image.isNull():
            return image
    return QImage()


def input_icon(password=False):
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#aa9d8c"), 1.5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    if password:
        p.drawRoundedRect(QRectF(5, 10, 14, 11), 2, 2)
        p.drawArc(QRectF(8, 3, 8, 10), 0, 180 * 16)
        p.drawLine(12, 14, 12, 17)
    else:
        p.drawEllipse(QRectF(8, 3, 8, 8))
        p.drawArc(QRectF(4, 13, 16, 13), 0, 180 * 16)
    p.end()
    return QIcon(pixmap)


def blurred_background(image, width, height):
    """Gaussian Blur nền đã cắt theo tỷ lệ màn hình; chỉ tính lại khi đổi kích thước."""
    if image.isNull() or width < 1 or height < 1:
        return QPixmap()
    ratio = min(1.0, 1600 / max(width, height))
    width, height = max(1, round(width * ratio)), max(1, round(height * ratio))
    cover = image.scaled(QSize(width, height),
                         Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
    x = round((cover.width() - width) * (.88 if image.width() / image.height() > 1.6 else .5))
    y = (cover.height() - height) // 2
    cropped = cover.copy(x, y, width, height)
    try:
        from PIL import Image, ImageFilter
        rgba = cropped.convertToFormat(QImage.Format.Format_RGBA8888)
        pixels = rgba.bits()
        pixels.setsize(rgba.sizeInBytes())
        photo = Image.frombytes("RGBA", (width, height), bytes(pixels), "raw", "RGBA", rgba.bytesPerLine())
        photo = photo.filter(ImageFilter.GaussianBlur(radius=max(10, width * .0156)))
        pixels = photo.tobytes()
        result = QImage(pixels, width, height, width * 4, QImage.Format.Format_RGBA8888).copy()
        return QPixmap.fromImage(result)
    except (ImportError, ValueError, OSError):
        # Qt vẫn cho hiệu ứng mờ nếu Pillow chưa được cài.
        tiny = cropped.scaled(QSize(max(1, width // 36), max(1, height // 36)),
                              Qt.AspectRatioMode.IgnoreAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        return QPixmap.fromImage(tiny.scaled(QSize(width, height),
                                  Qt.AspectRatioMode.IgnoreAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation))


class DangNhap(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.tai_khoan = None
        self.tac_vu = None
        self.setObjectName("triQuangLogin")
        self.setWindowTitle("TriQuang Photography")
        self.setStyleSheet(STYLE)

        self.config = public_config(parent)
        self.background_image = public_background(self.config)
        self.background = QPixmap()
        self._background_size = None

        outer = QVBoxLayout(self)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        outer.setContentsMargins(40, 26, 40, 26)
        outer.setSpacing(8)

        ve_sanh = self.nut_phu("←  Về sảnh")
        ve_sanh.setObjectName("loginBack")
        ve_sanh.clicked.connect(self.reject)
        outer.addWidget(ve_sanh, alignment=Qt.AlignmentFlag.AlignLeft)
        outer.addStretch(1)

        self.panel = QFrame(objectName="loginPanel")
        self.panel.setFixedWidth(940)
        self.panel.setMinimumHeight(500)
        outer.addWidget(self.panel, alignment=Qt.AlignmentFlag.AlignHCenter)
        effect = QGraphicsDropShadowEffect(self.panel)
        effect.setBlurRadius(48)
        effect.setOffset(0, 14)
        effect.setColor(QColor(0, 0, 0, 155))
        self.panel.setGraphicsEffect(effect)

        columns = QHBoxLayout(self.panel)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(0)

        self.brand_panel = QFrame(objectName="loginBrandPanel")
        brand_layout = QVBoxLayout(self.brand_panel)
        brand_layout.setContentsMargins(48, 35, 38, 35)
        brand_layout.setSpacing(0)
        brand_layout.addStretch(1)
        monogram = QLabel("TQ", objectName="loginLogo")
        brand_layout.addWidget(monogram)
        rule = QFrame(objectName="loginRule")
        rule.setFixedSize(92, 2)
        brand_layout.addSpacing(12)
        brand_layout.addWidget(rule)
        brand_layout.addSpacing(26)
        self.brand = QLabel("TriQuang", objectName="loginBrand")
        self.brand.setTextFormat(Qt.TextFormat.PlainText)
        self.brand.setWordWrap(True)
        brand_layout.addWidget(self.brand)
        self.brand_subtitle = QLabel("P H O T O G R A P H Y", objectName="loginBrandSubtitle")
        brand_layout.addSpacing(8)
        brand_layout.addWidget(self.brand_subtitle)
        brand_layout.addSpacing(25)
        brand_layout.addWidget(QLabel("Quản lý studio nhiếp ảnh", objectName="loginBrandDescription"))
        brand_layout.addStretch(1)
        columns.addWidget(self.brand_panel, 44)

        self.form = QFrame(objectName="loginForm")
        columns.addWidget(self.form, 56)
        shell = QVBoxLayout(self.form)
        shell.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(widgetResizable=True, objectName="loginScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        shell.addWidget(scroll)
        body = QWidget(objectName="loginBody")
        scroll.setWidget(body)
        self.form_layout = QVBoxLayout(body)
        layout = self.form_layout
        layout.setContentsMargins(56, 38, 56, 38)
        layout.setSpacing(10)
        layout.addStretch(1)
        self.compact_brand = QLabel("TriQuang Photography", objectName="loginCompactBrand")
        self.compact_brand.setWordWrap(True)
        self.compact_brand.hide()
        layout.addWidget(self.compact_brand)
        title = QLabel("Đăng nhập nhân sự", objectName="loginTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addSpacing(20)

        self.txt_ten_dang_nhap = QLineEdit(objectName="loginUser")
        self.txt_ten_dang_nhap.setPlaceholderText("Nhập tên đăng nhập")
        self.txt_ten_dang_nhap.setMinimumHeight(54)
        self.txt_ten_dang_nhap.addAction(input_icon(), QLineEdit.ActionPosition.LeadingPosition)
        nhan_ten = QLabel("Tên đăng nhập")
        nhan_ten.setBuddy(self.txt_ten_dang_nhap)
        layout.addWidget(nhan_ten)
        layout.addWidget(self.txt_ten_dang_nhap)
        layout.addSpacing(9)

        self.txt_mat_khau = QLineEdit(objectName="loginPassword")
        self.txt_mat_khau.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_mat_khau.setPlaceholderText("Nhập mật khẩu")
        self.txt_mat_khau.setMinimumHeight(52)
        self.txt_mat_khau.addAction(input_icon(True), QLineEdit.ActionPosition.LeadingPosition)
        nhan_mat_khau = QLabel("Mật khẩu")
        nhan_mat_khau.setBuddy(self.txt_mat_khau)
        layout.addWidget(nhan_mat_khau)
        khung = QFrame(objectName="loginPasswordFrame")
        khung_layout = QHBoxLayout(khung)
        khung_layout.setContentsMargins(0, 0, 8, 0)
        khung_layout.addWidget(self.txt_mat_khau, 1)
        self.hien_mat_khau = self.nut_phu("Hiện")
        self.hien_mat_khau.setCheckable(True)
        self.hien_mat_khau.setAccessibleName("Hiện mật khẩu")
        self.hien_mat_khau.toggled.connect(self.thay_doi_hien_mat_khau)
        khung_layout.addWidget(self.hien_mat_khau)
        layout.addWidget(khung)

        quen = self.nut_phu("Quên mật khẩu?")
        quen.clicked.connect(self.ho_tro_mat_khau)
        layout.addWidget(quen, alignment=Qt.AlignmentFlag.AlignRight)

        self.thong_bao = QLabel(objectName="loginError")
        self.thong_bao.setTextFormat(Qt.TextFormat.PlainText)
        self.thong_bao.setWordWrap(True)
        self.thong_bao.hide()
        layout.addWidget(self.thong_bao)

        self.btn_dang_nhap = QPushButton("Đăng nhập", objectName="loginSubmit")
        self.btn_dang_nhap.setMinimumHeight(55)
        self.btn_dang_nhap.setDefault(True)
        self.btn_dang_nhap.clicked.connect(self.xu_ly_dang_nhap)
        layout.addWidget(self.btn_dang_nhap)
        layout.addStretch(1)
        outer.addStretch(1)
        outer.addSpacing(42)
        self.resize(1200, 800)
        self.update_brand()

        self.txt_ten_dang_nhap.returnPressed.connect(self.xu_ly_dang_nhap)
        self.txt_mat_khau.returnPressed.connect(self.xu_ly_dang_nhap)
        self.txt_ten_dang_nhap.setFocus()

    def update_brand(self):
        name = str(self.config.get("studio") or "TriQuang Photography")
        if name.casefold().endswith(" photography"):
            self.brand.setText(name[:-12].strip() or "TriQuang")
            self.brand_subtitle.show()
        else:
            self.brand.setText(name)
            self.brand_subtitle.hide()
        self.compact_brand.setText(name)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "panel"):
            return
        w, h = self.width(), self.height()
        wide = w >= 850
        self.brand_panel.setVisible(wide)
        self.compact_brand.setVisible(not wide)
        self.form.setStyleSheet("" if wide else "QFrame#loginForm { border-radius: 16px; }")
        self.panel.setFixedWidth(max(260, min(w - 80, 1120, max(760, round(w * .625)))))
        self.panel.setMinimumHeight(max(330, min(580, h - 145, max(480, round(h * .573)))))
        margin = 54 if w >= 1300 and h >= 780 else 30
        self.form_layout.setContentsMargins(margin, 22 if h < 700 else 36, margin, 22 if h < 700 else 36)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not hasattr(self, "background_image"):
            return
        size = (self.width(), self.height())
        if self._background_size != size:
            self.background = blurred_background(self.background_image, *size)
            self._background_size = size
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        painter.fillRect(rect, QColor("#201a15"))
        if not self.background.isNull():
            painter.drawPixmap(rect, self.background, QRectF(self.background.rect()))
        shade = QLinearGradient(rect.topLeft(), rect.bottomRight())
        shade.setColorAt(0, QColor(19, 17, 14, 112))
        shade.setColorAt(.6, QColor(19, 16, 13, 72))
        shade.setColorAt(1, QColor(19, 17, 14, 112))
        painter.fillRect(rect, shade)
        painter.end()

    def exec(self):
        # Hỗ trợ Landing hiện tại gán parent sau khi tạo dialog.
        config = public_config(self.parentWidget())
        if config != self.config:
            self.config = config
            self.background_image = public_background(config)
            self._background_size = None
            self.update_brand()
        self.showFullScreen()
        return super().exec()

    @staticmethod
    def nut_phu(text):
        nut = QPushButton(text, objectName="loginLink")
        nut.setAutoDefault(False)
        return nut

    def thay_doi_hien_mat_khau(self, hien):
        self.txt_mat_khau.setEchoMode(
            QLineEdit.EchoMode.Normal if hien else QLineEdit.EchoMode.Password
        )
        self.hien_mat_khau.setText("Ẩn" if hien else "Hiện")
        self.hien_mat_khau.setAccessibleName("Ẩn mật khẩu" if hien else "Hiện mật khẩu")

    def hien_thong_bao(self, text, mau):
        self.thong_bao.setStyleSheet(f"color: {mau};")
        self.thong_bao.setText(text)
        self.thong_bao.show()

    def ho_tro_mat_khau(self):
        config = self.config
        hotline = config.get("hotline")
        text = "Liên hệ quản trị viên studio để được đặt lại mật khẩu."
        if hotline:
            text += f" Hotline: {hotline}."
        self.hien_thong_bao(text, "#edab4b")

    def xu_ly_dang_nhap(self):
        if self.tac_vu is not None:
            return
        ten = self.txt_ten_dang_nhap.text().strip()
        mat_khau = self.txt_mat_khau.text()
        if not ten or not mat_khau:
            self.hien_thong_bao("Nhập đầy đủ tên đăng nhập và mật khẩu.", "#edab4b")
            (self.txt_mat_khau if ten else self.txt_ten_dang_nhap).setFocus()
            return

        self.thong_bao.hide()
        self.btn_dang_nhap.setEnabled(False)
        self.btn_dang_nhap.setText("Đang đăng nhập…")
        self.txt_ten_dang_nhap.setReadOnly(True)
        self.txt_mat_khau.setReadOnly(True)
        self.tac_vu = XacThuc(ten, mat_khau)
        self.tac_vu.tin_hieu.hoan_tat.connect(self.hoan_tat_dang_nhap)
        QThreadPool.globalInstance().start(self.tac_vu)

    def hoan_tat_dang_nhap(self, tai_khoan, loi):
        self.tac_vu = None
        self.btn_dang_nhap.setEnabled(True)
        self.btn_dang_nhap.setText("Đăng nhập")
        self.txt_ten_dang_nhap.setReadOnly(False)
        self.txt_mat_khau.setReadOnly(False)
        if not self.isVisible():
            return
        if loi:
            self.hien_thong_bao(loi, "#edab4b")
            self.txt_mat_khau.setFocus()
            return
        self.tai_khoan = tai_khoan
        self.accept()


STYLE = """
QDialog#triQuangLogin { background: #171614; }
QDialog#triQuangLogin QFrame#loginPanel { background: transparent; border: none; }
QDialog#triQuangLogin QFrame#loginBrandPanel {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #edbd78,stop:0.65 #dca256,stop:1 #c5863c);
    border-top-left-radius: 16px; border-bottom-left-radius: 16px;
}
QDialog#triQuangLogin QFrame#loginForm {
    background: #191817; border-radius: 16px;
    border-top-left-radius: 0px; border-bottom-left-radius: 0px;
}
QDialog#triQuangLogin QScrollArea#loginScroll,
QDialog#triQuangLogin QWidget#loginBody { background: transparent; border: none; }
QDialog#triQuangLogin QScrollBar:vertical {
    background: #191817; width: 7px; border: 0;
}
QDialog#triQuangLogin QScrollBar::handle:vertical {
    background: #655746; border-radius: 3px; min-height: 22px;
}
QDialog#triQuangLogin QScrollBar::add-line:vertical, QDialog#triQuangLogin QScrollBar::sub-line:vertical {
    height: 0px;
}
QDialog#triQuangLogin QLabel { background: transparent; color: #d2ccc4; font-size: 14px; }
QDialog#triQuangLogin QLabel#loginLogo {
    color: #20170e; font-family: Georgia, "DejaVu Serif"; font-size: 70px; font-weight: bold;
}
QDialog#triQuangLogin QFrame#loginRule { background: #523619; border: none; }
QDialog#triQuangLogin QLabel#loginBrand {
    color: #20170e; font-family: Georgia, "DejaVu Serif"; font-size: 41px; font-weight: bold;
}
QDialog#triQuangLogin QLabel#loginBrandSubtitle {
    color: #20170e; font-size: 14px; font-weight: bold;
}
QDialog#triQuangLogin QLabel#loginBrandDescription { color: #4a3520; font-size: 14px; }
QDialog#triQuangLogin QLabel#loginCompactBrand { color: #e9af65; font-size: 17px; font-weight: bold; }
QDialog#triQuangLogin QLabel#loginTitle { color: #f7f4ef; font-size: 31px; font-weight: bold; }
QDialog#triQuangLogin QLineEdit#loginUser, QDialog#triQuangLogin QFrame#loginPasswordFrame {
    background: #242321; border: 1px solid #514b44; border-radius: 8px;
}
QDialog#triQuangLogin QLineEdit {
    padding: 0 15px; color: #f7f4ef; placeholder-text-color: #b5afa6; font-size: 14px;
}
QDialog#triQuangLogin QLineEdit#loginPassword { background: transparent; border: 0; }
QDialog#triQuangLogin QLineEdit#loginUser:focus { border-color: #d9a45e; }
QDialog#triQuangLogin QFrame#loginPasswordFrame:focus { border-color: #d9a45e; }
QDialog#triQuangLogin QPushButton#loginLink, QDialog#triQuangLogin QPushButton#loginBack {
    background: transparent; color: #e8ae60; border: 1px solid transparent;
    border-radius: 6px; padding: 7px 8px; font-size: 13px;
}
QDialog#triQuangLogin QPushButton#loginBack {
    color: #f8f1e9; background: rgba(21,20,18,120); border: 1px solid rgba(234,230,223,60);
    padding: 10px 16px; font-size: 14px;
}
QDialog#triQuangLogin QPushButton#loginLink:hover, QDialog#triQuangLogin QPushButton#loginBack:hover { background: #302a22; }
QDialog#triQuangLogin QPushButton#loginLink:focus, QDialog#triQuangLogin QPushButton#loginBack:focus { border-color: #e9af65; }
QDialog#triQuangLogin QPushButton#loginSubmit {
    background: #e9af65; color: #20170e; font-size: 17px; font-weight: bold;
    border-radius: 8px; border: 1px solid #e9af65;
}
QDialog#triQuangLogin QPushButton#loginSubmit:hover { background: #f1bf81; }
QDialog#triQuangLogin QPushButton#loginSubmit:disabled { background: #544a3e; color: #e8e1d9; border-color: #544a3e; }
"""
