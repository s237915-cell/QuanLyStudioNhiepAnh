import re
from contextlib import closing, contextmanager

import pyodbc

from database.ket_noi import ket_noi_sql
from tao_admin import ma_hoa_mat_khau

PHOTO = "Thợ chụp"
VIDEO = "Thợ quay"
POST = "Hậu kỳ"
CARE = "Chăm sóc khách hàng"
DEPARTMENTS = (PHOTO, VIDEO, POST, CARE)
ROLES = DEPARTMENTS
DUAL = (PHOTO, VIDEO)
# The existing ChucVu field supports the two optional combinations.
ALIASES = {
    PHOTO: ("Thợ chụp", "Nhiếp ảnh gia chính", "Nhiếp ảnh gia", "Photographer",
            "Nhiếp ảnh", "Thợ chụp chính"),
    VIDEO: ("Thợ quay", "Quay phim", "Thợ quay phim", "Videographer"),
    POST: ("Hậu kỳ", "Chuyên viên chỉnh sửa ảnh", "Thiết kế album & In ấn",
           "Retoucher", "Dựng phim", "Chỉnh sửa ảnh"),
    CARE: ("Chăm sóc khách hàng", "Nhân viên chăm sóc", "Nhân viên chăm sóc khách hàng",
           "Nhân viên tư vấn", "Lễ tân / Điều phối lịch", "CSKH"),
}
_BY_NAME = {name.casefold(): key for key, names in ALIASES.items() for name in names}

ACTIVE = ("Đang làm", "Đang làm việc")
CANCELLED = ("Đã hủy", "Đã huỷ", "Hủy", "Huỷ")
BLOCKED = CANCELLED + ("Đã chụp", "Hoàn thành", "Đã hoàn thành")


def skills(role):
    text = " ".join((role or "").casefold().split())
    if text == "quay phim / dựng video":
        return (VIDEO, POST)
    for key in DUAL:
        if text == f"{key} + {POST}".casefold():
            return (key, POST)
    primary = _BY_NAME.get(text)
    return (primary,) if primary else ()


def department(role):
    roles = skills(role)
    return roles[0] if roles else "Chưa phân bộ phận"


def role_label(role):
    return " + ".join(skills(role)) or role or "Chưa phân bộ phận"


def assignment_roles(role):
    roles = skills(role)
    return (*roles, role_label(role)) if len(roles) == 2 else roles


@contextmanager
def session():
    conn = ket_noi_sql()
    if conn is None:
        raise ConnectionError("Không kết nối được SQL Server.")
    with closing(conn), closing(conn.cursor()) as cursor:
        yield conn, cursor


def require_admin(cursor, actor):
    if actor.get("Quyen") != "Admin":
        raise PermissionError("Chỉ Admin được thực hiện thao tác này.")
    cursor.execute("""
        SELECT MaTK FROM dbo.TAI_KHOAN WITH (UPDLOCK, HOLDLOCK)
        WHERE MaTK = ? AND Quyen = N'Admin' AND TrangThai = 1
    """, actor["MaTK"])
    if not cursor.fetchone():
        raise PermissionError("Tài khoản Admin không còn quyền thực hiện thao tác.")


def accounts(actor, employee_id):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT MaTK, TenDangNhap, Quyen, TrangThai FROM dbo.TAI_KHOAN
            WHERE MaNV = ? ORDER BY MaTK
        """, employee_id)
        return [tuple(row) for row in cursor.fetchall()]


def save_account(actor, employee_id, account_id, login, password, role, enabled):
    login = login.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,50}", login):
        raise ValueError("Tên đăng nhập tối đa 50 ký tự, chỉ gồm chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang.")
    if role not in {"Admin", "NhanVien"}:
        raise ValueError("Quyền tài khoản không hợp lệ.")
    if (account_id is None or password) and not 8 <= len(password) <= 128:
        raise ValueError("Mật khẩu phải từ 8 đến 128 ký tự.")
    if account_id == actor.get("MaTK") and account_id is not None and (role != "Admin" or not enabled):
        raise ValueError("Bạn không thể tự khóa hoặc hạ quyền tài khoản đang đăng nhập.")
    digest = ma_hoa_mat_khau(password) if password else None
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        cursor.execute("SELECT TrangThai, ChucVu FROM dbo.NHAN_VIEN WITH (UPDLOCK, HOLDLOCK) WHERE MaNV = ?", employee_id)
        employee = cursor.fetchone()
        if employee is None:
            raise ValueError("Nhân viên không còn tồn tại.")
        if enabled and employee[0] not in ACTIVE:
            raise ValueError("Cập nhật trạng thái nhân viên trước khi mở đăng nhập.")
        if enabled and role == "NhanVien" and not skills(employee[1]):
            raise ValueError("Chọn chức vụ hợp lệ trong hồ sơ nhân viên trước khi cấp tài khoản.")
        cursor.execute("SELECT MaTK FROM dbo.TAI_KHOAN WHERE TenDangNhap = ?", login)
        existing = cursor.fetchone()
        if existing and existing[0] != account_id:
            raise ValueError("Tên đăng nhập đã tồn tại.")
        try:
            if account_id is None:
                cursor.execute("SELECT TOP (1) MaTK FROM dbo.TAI_KHOAN WHERE MaNV = ?", employee_id)
                if cursor.fetchone():
                    raise ValueError("Nhân viên đã có tài khoản. Mở lại hồ sơ để chỉnh sửa.")
                cursor.execute("""
                    INSERT INTO dbo.TAI_KHOAN (TenDangNhap, MatKhauHash, Quyen, MaNV, TrangThai)
                    VALUES (?, ?, ?, ?, ?)
                """, login, digest, role, employee_id, enabled)
            else:
                cursor.execute("""
                    UPDATE dbo.TAI_KHOAN SET TenDangNhap = ?, MatKhauHash = COALESCE(?, MatKhauHash),
                                             Quyen = ?, TrangThai = ?
                    WHERE MaTK = ? AND MaNV = ?
                """, login, digest, role, enabled, account_id, employee_id)
                if cursor.rowcount != 1:
                    raise ValueError("Tài khoản đã thay đổi. Mở lại hồ sơ để tải thông tin mới.")
            conn.commit()
        except pyodbc.IntegrityError as exc:
            raise ValueError("Tên đăng nhập đã tồn tại hoặc liên kết nhân viên đã thay đổi.") from exc


def history(actor, employee_id):
    if actor.get("Quyen") != "Admin" and actor.get("MaNV") != employee_id:
        return []
    with session() as (_, cursor):
        cursor.execute("""
            SELECT l.NgayChup, l.GioBatDau, l.GioKetThuc, COALESCE(p.VaiTro, nv.ChucVu),
                   e.TenEkip, l.TrangThai
            FROM dbo.PHAN_CONG AS p
            JOIN dbo.NHAN_VIEN AS nv ON nv.MaNV = p.MaNV
            JOIN dbo.LICH_CHUP AS l ON l.MaLich = p.MaLich
            LEFT JOIN dbo.EKIP AS e ON e.MaEkip = p.MaEkip
            WHERE p.MaNV = ? ORDER BY l.NgayChup DESC, l.GioBatDau DESC
        """, employee_id)
        return [tuple(row) for row in cursor.fetchall()]


def assignment_options(actor, schedule_id):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT nv.MaNV, nv.HoTen, nv.ChucVu, p.VaiTro, p.MaPC
            FROM dbo.NHAN_VIEN AS nv LEFT JOIN dbo.PHAN_CONG AS p ON p.MaNV = nv.MaNV AND p.MaLich = ?
            WHERE nv.TrangThai IN (N'Đang làm', N'Đang làm việc') OR p.MaPC IS NOT NULL
            ORDER BY nv.HoTen, nv.MaNV
        """, schedule_id)
        return cursor.fetchall()


def lock_employee(cursor, employee_id):
    cursor.execute("SELECT TrangThai, ChucVu FROM dbo.NHAN_VIEN WITH (UPDLOCK, HOLDLOCK) WHERE MaNV = ?", employee_id)
    return cursor.fetchone()


def check_employee_overlap(cursor, employee_id, schedule_id, day, start, end):
    cursor.execute("""
        SELECT TOP (1) l.MaLich
        FROM dbo.PHAN_CONG AS p WITH (UPDLOCK, HOLDLOCK)
        JOIN dbo.LICH_CHUP AS l WITH (UPDLOCK, HOLDLOCK) ON l.MaLich = p.MaLich
        WHERE p.MaNV = ? AND p.MaLich <> ? AND l.NgayChup = ?
          AND COALESCE(l.TrangThai, N'') NOT IN (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ')
          AND l.GioBatDau < CAST(? AS time)
          AND COALESCE(l.GioKetThuc, CAST('23:59:59.9999999' AS time)) > CAST(? AS time)
    """, employee_id, schedule_id, day, str(end or "23:59:59.9999999"), str(start))
    conflict = cursor.fetchone()
    if conflict:
        raise ValueError(f"Nhân viên bị trùng giờ với lịch #{conflict[0]}.")


def assign(actor, schedule_id, employee_id, role, remove=False):
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        employee = lock_employee(cursor, employee_id)
        cursor.execute("""
            SELECT NgayChup, GioBatDau, GioKetThuc, TrangThai
            FROM dbo.LICH_CHUP WITH (UPDLOCK, HOLDLOCK) WHERE MaLich = ?
        """, schedule_id)
        schedule = cursor.fetchone()
        if employee is None or schedule is None or schedule[3] in BLOCKED:
            raise ValueError("Lịch hoặc nhân viên không còn khả dụng để phân công.")
        if remove:
            cursor.execute("DELETE FROM dbo.PHAN_CONG WHERE MaLich = ? AND MaNV = ?", schedule_id, employee_id)
            if cursor.rowcount != 1:
                raise ValueError("Nhân viên chưa được phân công vào lịch này.")
        else:
            if employee[0] not in ACTIVE:
                raise ValueError("Chỉ phân công nhân viên đang làm việc.")
            if role not in assignment_roles(employee[1]):
                raise ValueError("Vai trò không thuộc chuyên môn hiện tại. Hãy kiểm tra hồ sơ nhân viên.")
            check_employee_overlap(cursor, employee_id, schedule_id, *schedule[:3])
            cursor.execute("""
                UPDATE dbo.PHAN_CONG SET VaiTro = ? WHERE MaLich = ? AND MaNV = ?
            """, role, schedule_id, employee_id)
            if cursor.rowcount == 0:
                cursor.execute("""
                    INSERT INTO dbo.PHAN_CONG (MaLich, MaNV, VaiTro) VALUES (?, ?, ?)
                """, schedule_id, employee_id, role)
        conn.commit()
