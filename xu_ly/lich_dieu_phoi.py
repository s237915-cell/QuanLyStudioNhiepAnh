from dataclasses import dataclass, field
from datetime import date, time

from xu_ly.nhan_su import PHOTO, skills, role_label, ACTIVE, BLOCKED, check_employee_overlap, lock_employee, require_admin, session

PENDING = "Chờ xác nhận"
CONFIRMED = "Đã xác nhận"
SHOT = "Đã chụp"
CANCEL = "Đã hủy"
TRANSITIONS = {
    PENDING: (CONFIRMED, CANCEL),
    CONFIRMED: (SHOT, CANCEL),
}


@dataclass
class Booking:
    key: int
    day: date
    start: time
    end: time | None
    customer: str
    phone: str | None
    package: str
    place: str | None
    note: str | None
    status: str
    album_id: int | None
    album_name: str | None
    album_status: str | None
    cancel_reason: str | None
    people: list = field(default_factory=list)


from xu_ly.phan_quyen import allows, require

def week(account, start, end):
    scope, params = "", ()
    if not allows(account,"all_schedules"):
        scope = """ AND EXISTS (SELECT 1 FROM dbo.PHAN_CONG AS mine
                                WHERE mine.MaLich = l.MaLich AND mine.MaNV = ?) """
        params = (account.get("MaNV"),)
    with session() as (_, cursor):
        require(cursor,account,"schedule")
        cursor.execute("""
            SELECT l.MaLich, l.NgayChup, l.GioBatDau, l.GioKetThuc, k.HoTen, k.SDT,
                   g.TenGoi, l.DiaDiem, l.GhiChu, COALESCE(l.TrangThai, N'Chưa cập nhật'),
                   a.MaAlbum, a.TenAlbum, CASE WHEN a.MaAlbum IS NULL THEN NULL WHEN a.TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END, n.NoiDung, p.MaNV, nv.HoTen,
                   COALESCE(p.VaiTro, nv.ChucVu), e.TenEkip
            FROM dbo.LICH_CHUP AS l
            JOIN dbo.KHACH_HANG AS k ON k.MaKH = l.MaKH
            JOIN dbo.GOI_CHUP AS g ON g.MaGoi = l.MaGoi
            LEFT JOIN dbo.PHAN_CONG AS p ON p.MaLich = l.MaLich
            LEFT JOIN dbo.NHAN_VIEN AS nv ON nv.MaNV = p.MaNV
            LEFT JOIN dbo.EKIP AS e ON e.MaEkip = p.MaEkip
            OUTER APPLY (SELECT TOP (1) a.MaAlbum, a.TenAlbum, a.TrangThai FROM dbo.ALBUM AS a
                         WHERE a.MaLich = l.MaLich ORDER BY a.NgayTao DESC, a.MaAlbum DESC) AS a
            OUTER APPLY (SELECT TOP (1) n.NoiDung FROM dbo.NHAT_KY_HOAT_DONG AS n
                         WHERE n.BangDuLieu = N'LICH_CHUP' AND n.MaBanGhi = l.MaLich
                           AND n.HanhDong = N'Hủy lịch chụp'
                         ORDER BY n.ThoiGian DESC, n.MaNK DESC) AS n
            WHERE l.NgayChup >= ? AND l.NgayChup < ?
        """ + scope + " ORDER BY l.NgayChup, l.GioBatDau, l.MaLich, p.MaNV", start, end, *params)
        bookings = {}
        for row in cursor.fetchall():
            key = row[0]
            if key not in bookings:
                bookings[key] = Booking(*row[:14])
            if row[14] is not None:
                bookings[key].people.append(tuple(row[14:18]))
        return list(bookings.values())


def locked_status(cursor, booking_id):
    cursor.execute("SELECT TrangThai FROM dbo.LICH_CHUP WITH (UPDLOCK, HOLDLOCK) WHERE MaLich = ?", booking_id)
    row = cursor.fetchone()
    if row is None:
        raise ValueError("Không tìm thấy lịch chụp.")
    return row[0]


def log(cursor, account, booking_id, action, description=None):
    cursor.execute("""
        INSERT INTO dbo.NHAT_KY_HOAT_DONG (MaTK, HanhDong, BangDuLieu, MaBanGhi, NoiDung)
        VALUES (?, ?, N'LICH_CHUP', ?, ?)
    """, account["MaTK"], action, booking_id, description)


def set_status(account, booking_id, new_status, reason=""):
    reason = reason.strip()
    if new_status == CANCEL and not reason:
        raise ValueError("Nhập lý do hủy lịch.")
    with session() as (conn, cursor):
        require_admin(cursor, account)
        old = locked_status(cursor, booking_id)
        if new_status not in TRANSITIONS.get(old, ()):
            raise ValueError("Trạng thái lịch đã thay đổi. Làm mới rồi thử lại.")
        cursor.execute("UPDATE dbo.LICH_CHUP SET TrangThai = ? WHERE MaLich = ?", new_status, booking_id)
        action = {CONFIRMED: "Xác nhận lịch chụp", SHOT: "Đánh dấu đã chụp", CANCEL: "Hủy lịch chụp"}[new_status]
        log(cursor, account, booking_id, action, reason if new_status == CANCEL else None)
        conn.commit()


def reschedule(account, booking_id, day, start, end):
    if end <= start:
        raise ValueError("Giờ kết thúc phải sau giờ bắt đầu.")
    with session() as (conn, cursor):
        require_admin(cursor, account)
        if locked_status(cursor, booking_id) in BLOCKED:
            raise ValueError("Lịch đã hoàn thành hoặc đã hủy.")
        cursor.execute("""
            SELECT TOP (1) other.MaLich, nv.HoTen
            FROM dbo.PHAN_CONG AS own WITH (UPDLOCK, HOLDLOCK)
            JOIN dbo.PHAN_CONG AS p WITH (UPDLOCK, HOLDLOCK) ON p.MaNV = own.MaNV
            JOIN dbo.LICH_CHUP AS other WITH (UPDLOCK, HOLDLOCK) ON other.MaLich = p.MaLich
            JOIN dbo.NHAN_VIEN AS nv ON nv.MaNV = p.MaNV
            WHERE own.MaLich = ? AND p.MaLich <> own.MaLich AND other.NgayChup = ?
              AND COALESCE(other.TrangThai, N'') NOT IN (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ')
              AND other.GioBatDau < CAST(? AS time)
              AND COALESCE(other.GioKetThuc, CAST('23:59:59.9999999' AS time)) > CAST(? AS time)
            ORDER BY other.GioBatDau, other.MaLich
        """, booking_id, day, end.isoformat(), start.isoformat())
        conflict = cursor.fetchone()
        if conflict:
            raise ValueError(f"{conflict[1]} bị trùng giờ với lịch #{conflict[0]}.")
        cursor.execute("""
            UPDATE dbo.LICH_CHUP SET NgayChup = ?, GioBatDau = CAST(? AS time),
                                     GioKetThuc = CAST(? AS time) WHERE MaLich = ?
        """, day, start.isoformat(), end.isoformat(), booking_id)
        log(cursor, account, booking_id, "Đổi giờ chụp", f"{day:%d/%m/%Y} · {start:%H:%M}–{end:%H:%M}")
        conn.commit()


def photographers(account):
    with session() as (_, cursor):
        require_admin(cursor, account)
        cursor.execute("""
            SELECT MaNV, HoTen, ChucVu FROM dbo.NHAN_VIEN
            WHERE TrangThai IN (N'Đang làm', N'Đang làm việc')
            ORDER BY HoTen, MaNV
        """)
        return [(key, name, role_label(role)) for key,name,role in cursor.fetchall()
                if PHOTO in skills(role)]


def create_booking(account, customer, package, day, start, end, place, note, employee_id):
    if end <= start:
        raise ValueError("Giờ kết thúc phải sau giờ bắt đầu.")
    with session() as (conn, cursor):
        require_admin(cursor, account)
        if employee_id is not None:
            employee = lock_employee(cursor, employee_id)
            if employee is None or employee[0] not in ACTIVE:
                raise ValueError("Thợ chụp đã chọn hiện không hoạt động.")
            if PHOTO not in skills(employee[1]):
                raise ValueError("Chọn nhân viên thuộc bộ phận Thợ chụp.")
            check_employee_overlap(cursor, employee_id, 0, day, start, end)
        cursor.execute("""
            INSERT INTO dbo.LICH_CHUP
            (MaKH, MaGoi, NgayChup, GioBatDau, GioKetThuc, DiaDiem, GhiChu, TrangThai)
            OUTPUT INSERTED.MaLich
            SELECT ?, g.MaGoi, ?, CAST(? AS time), CAST(? AS time), ?, ?, N'Chờ xác nhận'
            FROM dbo.GOI_CHUP AS g WITH (UPDLOCK, HOLDLOCK)
            JOIN dbo.DICH_VU AS d WITH (UPDLOCK, HOLDLOCK) ON d.MaDV = g.MaDV
            WHERE g.MaGoi = ? AND g.TrangThai = 1 AND d.TrangThai = 1
        """, customer, day, start.isoformat(), end.isoformat(), place, note, package)
        row = cursor.fetchone()
        if row is None:
            raise ValueError("Gói chụp hiện không còn hoạt động.")
        if employee_id is not None:
            cursor.execute("""
                INSERT INTO dbo.PHAN_CONG (MaLich, MaNV, VaiTro)
                VALUES (?, ?, N'Thợ chụp')
            """, row[0], employee_id)
        conn.commit()


def day_notes(account, start, end):
    with session() as (_, cursor):
        require_admin(cursor, account)
        cursor.execute(
            "SELECT Ngay, NoiDung FROM dbo.GHI_CHU_LICH_TUAN WHERE Ngay >= ? AND Ngay < ?",
            start, end,
        )
        return dict(map(tuple, cursor.fetchall()))


def save_day_note(account, day, previous, note):
    if len(note.encode("utf-16-le")) > 4000:
        raise ValueError("Ghi chú ngày tối đa 2.000 đơn vị ký tự.")
    with session() as (conn, cursor):
        require_admin(cursor, account)
        cursor.execute(
            "SELECT NoiDung FROM dbo.GHI_CHU_LICH_TUAN WITH (UPDLOCK, HOLDLOCK) WHERE Ngay = ?", day
        )
        row = cursor.fetchone()
        if (row[0] if row else "") != previous:
            raise ValueError("Ghi chú đã thay đổi. Mở lại ghi chú để cập nhật.")
        if not note:
            cursor.execute("DELETE FROM dbo.GHI_CHU_LICH_TUAN WHERE Ngay = ?", day)
        elif row:
            cursor.execute("UPDATE dbo.GHI_CHU_LICH_TUAN SET NoiDung = ? WHERE Ngay = ?", note, day)
        else:
            cursor.execute("INSERT INTO dbo.GHI_CHU_LICH_TUAN (Ngay, NoiDung) VALUES (?, ?)", day, note)
        conn.commit()


def save_booking_note(account, key, previous, note):
    with session() as (conn, cursor):
        require_admin(cursor, account)
        cursor.execute("SELECT GhiChu FROM dbo.LICH_CHUP WITH (UPDLOCK, HOLDLOCK) WHERE MaLich = ?", key)
        row = cursor.fetchone()
        if row is None:
            raise ValueError("Không tìm thấy lịch chụp.")
        if (row[0] or "") != previous:
            raise ValueError("Ghi chú đã thay đổi. Mở lại ghi chú để cập nhật.")
        cursor.execute("UPDATE dbo.LICH_CHUP SET GhiChu = ? WHERE MaLich = ?", note or None, key)
        log(cursor, account, key, "Cập nhật ghi chú lịch chụp")
        conn.commit()


def create_booking_customer(account, name, phone):
    name, phone = name.strip(), phone.strip()
    if not name or len(name.encode("utf-16-le")) > 200:
        raise ValueError("Nhập họ tên khách hàng, tối đa 100 ký tự.")
    if len(phone) > 15 or (phone and (not phone.isascii() or not phone.isdigit())):
        raise ValueError("Số điện thoại chỉ gồm chữ số, tối đa 15 số.")
    with session() as (conn, cursor):
        require_admin(cursor, account)
        cursor.execute("""
            INSERT INTO dbo.KHACH_HANG (HoTen, SDT)
            OUTPUT INSERTED.MaKH
            VALUES (?, ?)
        """, name, phone or None)
        key = cursor.fetchone()[0]
        conn.commit()
    return key, name
