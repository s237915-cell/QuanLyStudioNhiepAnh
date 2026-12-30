import base64
import hashlib
import hmac
from contextlib import closing

import pyodbc
from PyQt6.QtCore import QObject, QRunnable, QThreadPool, Qt, pyqtSignal
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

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


class DangNhap(QDialog):
    def __init__(self):
        super().__init__()
        self.tai_khoan = None
        self.tac_vu = None
        self.setObjectName("triQuangLogin")
        self.setWindowTitle("TriQuang Photography")
        self.setFixedWidth(460)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 25, 34, 28)
        layout.setSpacing(9)

        ve_sanh = self.nut_phu("← Về sảnh")
        ve_sanh.clicked.connect(self.reject)
        layout.addWidget(ve_sanh, alignment=Qt.AlignmentFlag.AlignLeft)

        thuong_hieu = QHBoxLayout()
        thuong_hieu.setSpacing(10)
        logo = QLabel("TQ", objectName="loginLogo")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(44, 42)
        thuong_hieu.addWidget(logo)
        thuong_hieu.addWidget(QLabel("TriQuang Photography", objectName="loginBrand"))
        thuong_hieu.addStretch()
        layout.addLayout(thuong_hieu)
        layout.addSpacing(7)
        layout.addWidget(QLabel("Đăng nhập nhân sự", objectName="loginTitle"))

        self.txt_ten_dang_nhap = QLineEdit(objectName="loginUser")
        self.txt_ten_dang_nhap.setPlaceholderText("Nhập tên đăng nhập")
        self.txt_ten_dang_nhap.setMinimumHeight(43)
        nhan_ten = QLabel("Tên đăng nhập")
        nhan_ten.setBuddy(self.txt_ten_dang_nhap)
        layout.addWidget(nhan_ten)
        layout.addWidget(self.txt_ten_dang_nhap)

        self.txt_mat_khau = QLineEdit(objectName="loginPassword")
        self.txt_mat_khau.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_mat_khau.setPlaceholderText("Nhập mật khẩu")
        self.txt_mat_khau.setMinimumHeight(41)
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
        self.btn_dang_nhap.setMinimumHeight(45)
        self.btn_dang_nhap.setDefault(True)
        self.btn_dang_nhap.clicked.connect(self.xu_ly_dang_nhap)
        layout.addWidget(self.btn_dang_nhap)

        self.txt_ten_dang_nhap.returnPressed.connect(self.xu_ly_dang_nhap)
        self.txt_mat_khau.returnPressed.connect(self.xu_ly_dang_nhap)
        self.txt_ten_dang_nhap.setFocus()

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
        config = getattr(self.parentWidget(), "config", {})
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
QDialog#triQuangLogin {
    background: #1a1816;
}
QDialog#triQuangLogin QLabel { background: transparent; color: #c6c6c6; }
QDialog#triQuangLogin QLabel#loginLogo {
    color: #dc952f; font-family: Georgia; font-size: 22px; font-weight: bold;
    background: #1b1b1b; border: 1px solid #505050; border-radius: 10px;
}
QDialog#triQuangLogin QLabel#loginBrand { color: #edab4b; font-size: 14px; font-weight: bold; }
QDialog#triQuangLogin QLabel#loginTitle { color: #f2f2f2; font-size: 27px; font-weight: bold; }
QDialog#triQuangLogin QLineEdit#loginUser, QDialog#triQuangLogin QFrame#loginPasswordFrame {
    background: #171717; border: 1px solid #505050; border-radius: 8px;
}
QDialog#triQuangLogin QLineEdit { padding: 0 12px; color: #f2f2f2; placeholder-text-color: #adadad; }
QDialog#triQuangLogin QLineEdit#loginPassword { background: transparent; border: 0; }
QDialog#triQuangLogin QLineEdit#loginUser:focus { border-color: #dc952f; }
QDialog#triQuangLogin QLineEdit#loginPassword:focus { color: #ffffff; }
QDialog#triQuangLogin QPushButton#loginLink {
    background: transparent; color: #edab4b; border: 1px solid transparent;
    border-radius: 5px; padding: 4px 6px;
}
QDialog#triQuangLogin QPushButton#loginLink:hover { background: #242424; }
QDialog#triQuangLogin QPushButton#loginLink:focus { border-color: #dc952f; }
QDialog#triQuangLogin QPushButton#loginSubmit {
    background: #e9b36f;
    color: #101010; font-size: 15px; font-weight: bold; border-radius: 8px; border: 1px solid #79521f;
}
QDialog#triQuangLogin QPushButton#loginSubmit:hover { background: #f0bd71; }
QDialog#triQuangLogin QPushButton#loginSubmit:disabled { background: #505050; color: #f2f2f2; }
"""
