from uuid import uuid4
from xu_ly.nhan_su import ACTIVE, CANCELLED, require_admin, session

from xu_ly.phan_quyen import require

GROUPS = ("Máy ảnh", "Ống kính", "Phụ kiện", "Flash", "Đèn LED")
CONDITIONS = ("Sử dụng tốt", "Cần bảo trì", "Ngừng sử dụng")


def inventory(actor):
    with session() as (_, cursor):
        require(cursor,actor,"equipment")
        admin=actor.get("Quyen")=="Admin"
        cursor.execute("SELECT COL_LENGTH('dbo.THIET_BI','AnhThuNho')")
        image = "t.AnhThuNho" if cursor.fetchone()[0] is not None else "NULL"
        cursor.execute("""
            SELECT t.MaTB, t.MaTaiSan, t.Ten, t.Nhom, t.TinhTrang, t.GhiChu,
                   m.MaMuon, n.HoTen, m.HenTra, m.MaLich, """ + image + """
            FROM dbo.THIET_BI t
            LEFT JOIN dbo.MUON_THIET_BI m ON m.MaTB=t.MaTB AND m.NgayTra IS NULL
            LEFT JOIN dbo.NHAN_VIEN n ON n.MaNV=m.MaNV
            """ + ("" if admin else " WHERE m.MaNV=?") + " ORDER BY t.Nhom,t.Ten,t.MaTB", *(() if admin else (actor.get("MaNV"),)))
        return [tuple(row) for row in cursor.fetchall()]


def history(actor, asset):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT n.HoTen, m.MaLich, m.NgayMuon, m.HenTra, m.NgayTra, m.TinhTrangKhiTra
            FROM dbo.MUON_THIET_BI m JOIN dbo.NHAN_VIEN n ON n.MaNV=m.MaNV
            WHERE m.MaTB=? ORDER BY m.MaMuon DESC
        """, asset)
        return [tuple(row) for row in cursor.fetchall()]


def options(actor):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("SELECT MaNV, HoTen FROM dbo.NHAN_VIEN WHERE TrangThai IN (?, ?) ORDER BY HoTen", *ACTIVE)
        people = [tuple(row) for row in cursor.fetchall()]
        cursor.execute("""
            SELECT l.MaLich, l.NgayChup, k.HoTen
            FROM dbo.LICH_CHUP l JOIN dbo.KHACH_HANG k ON k.MaKH=l.MaKH
            WHERE COALESCE(l.TrangThai,N'') NOT IN (?,?,?,?)
            ORDER BY l.NgayChup DESC, l.MaLich DESC
        """, *CANCELLED)
        return people, [tuple(row) for row in cursor.fetchall()]


def lock_asset(cursor, asset):
    cursor.execute("SELECT TinhTrang FROM dbo.THIET_BI WITH (UPDLOCK, HOLDLOCK) WHERE MaTB=?", asset)
    row = cursor.fetchone()
    if not row:
        raise ValueError("Thiết bị không còn tồn tại.")
    return row[0]


def save_asset(actor, asset, name, group, condition, note, image=None):
    name, note = name.strip(), note.strip()
    if not 0 < len(name) <= 150 or len(note) > 500:
        raise ValueError("Nhập tên thiết bị. Ghi chú tối đa 500 ký tự.")
    if condition not in CONDITIONS:
        raise ValueError("Kiểm tra tình trạng thiết bị.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        if asset is not None:
            if is_deleted(lock_asset(cursor, asset)):
                raise ValueError("Thiết bị đã bị xóa. Vui lòng làm mới kho.")
        if group not in GROUPS:
            cursor.execute("SELECT Nhom FROM dbo.THIET_BI WHERE MaTB=?", asset)
            old = cursor.fetchone()
            if not old or old[0] != group:
                raise ValueError("Chọn nhóm thiết bị.")
        extra, fields = (), ""
        if image is not None:
            cursor.execute("SELECT COL_LENGTH('dbo.THIET_BI','AnhThuNho')")
            if cursor.fetchone()[0] is None:
                raise ValueError("Chạy database/CapNhat_AnhThietBi.sql trước khi lưu ảnh riêng.")
            extra = (image or None,)
            fields = ",AnhThuNho"
        values = (name, group, condition, note or None, *extra)
        if asset is None:
            marks = ",".join("?" for _ in values)
            cursor.execute("INSERT dbo.THIET_BI(MaTaiSan,Ten,Nhom,TinhTrang,GhiChu" + fields +
                           ") VALUES (?," + marks + ")", "TQ-" + uuid4().hex, *values)
        else:
            cursor.execute("UPDATE dbo.THIET_BI SET Ten=?,Nhom=?,TinhTrang=?,GhiChu=?" +
                           (",AnhThuNho=?" if extra else "") + " WHERE MaTB=?", *values, asset)
        conn.commit()


def borrow(actor, asset, employee, booking, today, due):
    if employee is None or due < today:
        raise ValueError("Chọn người mượn và hạn trả từ ngày hôm nay trở đi.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        if lock_asset(cursor, asset) != CONDITIONS[0]:
            raise ValueError("Thiết bị chưa sẵn sàng để cho mượn.")
        cursor.execute("SELECT 1 FROM dbo.MUON_THIET_BI WHERE MaTB=? AND NgayTra IS NULL", asset)
        if cursor.fetchone():
            raise ValueError("Thiết bị đang có người mượn.")
        cursor.execute("SELECT TrangThai FROM dbo.NHAN_VIEN WITH (UPDLOCK,HOLDLOCK) WHERE MaNV=?", employee)
        person = cursor.fetchone()
        if not person or person[0] not in ACTIVE:
            raise ValueError("Nhân viên không còn hoạt động.")
        if booking is not None:
            cursor.execute("SELECT TrangThai FROM dbo.LICH_CHUP WITH (UPDLOCK,HOLDLOCK) WHERE MaLich=?", booking)
            schedule = cursor.fetchone()
            if not schedule or schedule[0] in CANCELLED:
                raise ValueError("Lịch chụp không còn khả dụng.")
        cursor.execute("INSERT dbo.MUON_THIET_BI(MaTB,MaNV,MaLich,NgayMuon,HenTra) VALUES (?,?,?,?,?)",
                       asset, employee, booking, today, due)
        conn.commit()


def return_asset(actor, asset, loan, today, condition):
    if condition not in CONDITIONS:
        raise ValueError("Chọn tình trạng thiết bị khi trả.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        lock_asset(cursor, asset)
        cursor.execute("""
            UPDATE dbo.MUON_THIET_BI SET NgayTra=?, TinhTrangKhiTra=?
            WHERE MaMuon=? AND MaTB=? AND NgayTra IS NULL AND NgayMuon<=?
        """, today, condition, loan, asset, today)
        if cursor.rowcount != 1:
            raise ValueError("Phiếu mượn đã đổi trạng thái hoặc ngày trả không hợp lệ.")
        cursor.execute("UPDATE dbo.THIET_BI SET TinhTrang=? WHERE MaTB=?", condition, asset)
        conn.commit()

# Preserve the previous condition and loan history without altering the V3 schema.
REMOVED = "Đã xóa: "


def is_deleted(condition):
    return condition.startswith(REMOVED)


def set_deleted(actor, row, deleted):
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        cursor.execute("""SELECT MaTaiSan, Ten, Nhom, TinhTrang, GhiChu
                          FROM dbo.THIET_BI WITH (UPDLOCK,HOLDLOCK) WHERE MaTB=?""", row[0])
        current = cursor.fetchone()
        if not current or tuple(current) != tuple(row[1:6]) or is_deleted(row[4]) == deleted:
            raise ValueError("Thông tin thiết bị đã thay đổi. Hãy chọn lại.")
        cursor.execute("""SELECT TOP (1) 1 FROM dbo.MUON_THIET_BI WITH (UPDLOCK,HOLDLOCK)
                          WHERE MaTB=? AND NgayTra IS NULL""", row[0])
        if cursor.fetchone():
            raise ValueError("Thiết bị đang được mượn. Hãy ghi nhận trả trước.")
        condition = REMOVED + row[4] if deleted else row[4][len(REMOVED):]
        if len(condition) > 30:
            raise ValueError("Tình trạng thiết bị quá dài để lưu trữ.")
        cursor.execute("UPDATE dbo.THIET_BI SET TinhTrang=? WHERE MaTB=?", condition, row[0])
        if cursor.rowcount != 1:
            raise ValueError("Không cập nhật được thiết bị.")
        conn.commit()
