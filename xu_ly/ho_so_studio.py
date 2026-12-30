from decimal import Decimal
import json
import re

import pyodbc
from urllib.parse import parse_qs, urlsplit

from xu_ly.nhan_su import CANCELLED, require_admin, session
from xu_ly import ban_giao
from xu_ly.phan_quyen import allows, require, require_album

CONTRACT_STATES = ("Chưa ký", "Đã ký", "Đã hủy")
ALBUM_STATES = ("Chưa bàn giao", "Đã bàn giao")


def album_status(value):
    return "Đã bàn giao" if (value or "").strip().casefold() == "đã bàn giao" else "Chưa bàn giao"


def contract_rows(actor):
    with session() as (_, cursor):
        require(cursor, actor, "contracts")
        cursor.execute("""
            SELECT h.MaHD, h.SoHopDong, k.HoTen, g.TenGoi, h.TongTien, COALESCE(p.Total, 0),
                   h.TrangThai, h.NgayKy, h.DieuKhoan, h.MaLich, h.ChiTietHopDong
            FROM dbo.HOP_DONG h JOIN dbo.KHACH_HANG k ON k.MaKH = h.MaKH
            JOIN dbo.LICH_CHUP l ON l.MaLich = h.MaLich
            JOIN dbo.GOI_CHUP g ON g.MaGoi = l.MaGoi
            OUTER APPLY (SELECT SUM(SoTien) Total FROM dbo.THANH_TOAN WHERE MaHD = h.MaHD) p
            ORDER BY h.MaHD DESC
        """)
        rows=[]
        for row in cursor.fetchall():
            record=list(row[:10])
            if actor.get("Quyen")!="Admin": record[5]=0
            try:
                snapshot=json.loads(row[10]) if row[10] else {}
                if isinstance(snapshot,dict):
                    record[2]=snapshot.get("customer") or record[2]
                    record[3]=snapshot.get("package") or record[3]
            except (ValueError,TypeError):
                pass
            rows.append(tuple(record))
        return rows


def contract_document(actor, key):
    with session() as (_, cursor):
        require(cursor, actor, "contracts")
        cursor.execute("SELECT ChiTietHopDong FROM dbo.HOP_DONG WHERE MaHD = ?", key)
        row = cursor.fetchone()
        if row is None:
            raise ValueError("Không tìm thấy hợp đồng.")
        return row[0]


def contract_prefill(actor, booking):
    with session() as (_, cursor):
        require(cursor, actor, "contracts")
        delivery = ban_giao.column(cursor)
        cursor.execute("""
            SELECT k.HoTen, k.SDT, k.DiaChi, g.TenGoi, l.NgayChup,
                   l.GioBatDau, l.GioKetThuc, l.DiaDiem, """ + delivery + """, g.MoTa
            FROM dbo.LICH_CHUP l
            JOIN dbo.KHACH_HANG k ON k.MaKH = l.MaKH
            JOIN dbo.GOI_CHUP g ON g.MaGoi = l.MaGoi
            WHERE l.MaLich = ?
        """, booking)
        row = cursor.fetchone()
        if row is None:
            raise ValueError("Không tìm thấy lịch chụp.")
        data = {k: "" for k in ban_giao.FIELDS}
        data.update(ban_giao.decode(row[8]))
        cursor.execute("""
            SELECT n.HoTen, COALESCE(p.VaiTro,n.ChucVu)
            FROM dbo.PHAN_CONG p JOIN dbo.NHAN_VIEN n ON n.MaNV=p.MaNV
            WHERE p.MaLich=? ORDER BY n.HoTen
        """,booking)
        people=cursor.fetchall()
        team="; ".join(f"{name} ({role})" if role else name for name,role in people)
        data.update(customer=row[0] or "",phone=row[1] or "",address=row[2] or "",
                    package=row[3] or "",shoot_date=row[4].strftime("%d/%m/%Y") if row[4] else "",
                    start=row[5].strftime("%H:%M") if row[5] else "",
                    end=row[6].strftime("%H:%M") if row[6] else "",location=row[7] or "",
                    crew=team,package_description=row[9] or "")
        return data


def booking_options(actor):
    with session() as (_, cursor):
        require(cursor, actor, "contracts")
        cursor.execute("""
            SELECT l.MaLich, k.HoTen, g.TenGoi, l.NgayChup, g.GiaGoi
            FROM dbo.LICH_CHUP l JOIN dbo.KHACH_HANG k ON k.MaKH = l.MaKH
            JOIN dbo.GOI_CHUP g ON g.MaGoi = l.MaGoi
            WHERE COALESCE(l.TrangThai, N'') NOT IN (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ')
              AND NOT EXISTS (SELECT 1 FROM dbo.HOP_DONG WHERE MaLich = l.MaLich)
            ORDER BY l.NgayChup DESC, l.MaLich DESC
        """)
        return [tuple(row) for row in cursor.fetchall()]


def next_contract_code(actor, year=None):
    """Sinh mã HD-NAM-####; kiểm tra trùng vẫn được thực hiện lúc lưu."""
    from datetime import date
    year = int(year or date.today().year)
    with session() as (_, cursor):
        require(cursor, actor, "contracts")
        cursor.execute("""
            SELECT COALESCE(MAX(TRY_CONVERT(int, RIGHT(SoHopDong, 4))), 0) + 1
            FROM dbo.HOP_DONG WITH (UPDLOCK, HOLDLOCK)
            WHERE SoHopDong LIKE ?
        """, f"HD-{year}-%")
        number = int(cursor.fetchone()[0])
    return f"HD-{year}-{number:04d}"


def save_contract(actor, key, booking, code, signed, total, terms, status, document=None):
    code = code.strip()
    if not code or len(code) > 50 or not code.isascii():
        raise ValueError("Nhập số hợp đồng không dấu, tối đa 50 ký tự.")
    if status not in CONTRACT_STATES or (status == "Đã ký" and signed is None):
        raise ValueError("Hợp đồng đã ký cần có ngày ký.")
    with session() as (conn, cursor):
        require(cursor, actor, "contracts")
        staff = actor.get("Quyen") != "Admin"
        if staff and (status != "Chưa ký" or signed is not None):
            raise PermissionError("CSKH chỉ được lưu hợp đồng chưa ký.")
        cursor.execute("SELECT MaHD FROM dbo.HOP_DONG WITH (UPDLOCK, HOLDLOCK) WHERE SoHopDong = ?", code)
        duplicate = cursor.fetchone()
        if duplicate and duplicate[0] != key:
            raise ValueError("Số hợp đồng đã tồn tại.")
        if key is None:
            cursor.execute("SELECT MaKH, TrangThai FROM dbo.LICH_CHUP WITH (UPDLOCK, HOLDLOCK) WHERE MaLich = ?", booking)
            row = cursor.fetchone()
            if row is None or row[1] in CANCELLED:
                raise ValueError("Lịch chụp không còn khả dụng.")
            cursor.execute("SELECT MaHD FROM dbo.HOP_DONG WITH (UPDLOCK, HOLDLOCK) WHERE MaLich = ?", booking)
            if cursor.fetchone():
                raise ValueError("Lịch chụp đã có hợp đồng.")
            cursor.execute("""
                INSERT INTO dbo.HOP_DONG (MaLich, MaKH, SoHopDong, NgayKy, TongTien, DieuKhoan, TrangThai)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, booking, row[0], code, signed, total, terms, status)
        else:
            _, old_status, paid = locked_balance(cursor, key)
            if staff and (old_status != "Chưa ký" or paid):
                raise PermissionError("Chỉ Admin được sửa hợp đồng đã ký, đã thu hoặc đã hủy.")
            if paid > total:
                raise ValueError("Tổng tiền không thể thấp hơn số tiền đã thu.")
            if paid and status != "Đã ký":
                raise ValueError("Hợp đồng đã có khoản thu cần giữ trạng thái Đã ký.")
            cursor.execute("""
                UPDATE dbo.HOP_DONG SET SoHopDong=?, NgayKy=?, TongTien=?, DieuKhoan=?, TrangThai=? WHERE MaHD=?
            """, code, signed, total, terms, status, key)
        if document is not None:
            cursor.execute("""
                UPDATE dbo.HOP_DONG SET ChiTietHopDong = ? WHERE SoHopDong = ?
            """, document, code)
        conn.commit()


def locked_balance(cursor, key):
    cursor.execute("SELECT TongTien, TrangThai FROM dbo.HOP_DONG WITH (UPDLOCK, HOLDLOCK) WHERE MaHD = ?", key)
    contract = cursor.fetchone()
    if contract is None:
        raise ValueError("Không tìm thấy hợp đồng.")
    cursor.execute("SELECT COALESCE(SUM(SoTien), 0) FROM dbo.THANH_TOAN WHERE MaHD = ?", key)
    return contract[0], contract[1], cursor.fetchone()[0]


def payment_targets(actor):
    """Danh sach lich chup va khach hang de ghi thu, khong bat buoc co hop dong."""
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT N'Lịch chụp' AS Loai, l.MaLich, k.MaKH, k.HoTen,
                   g.TenGoi, l.NgayChup
            FROM dbo.LICH_CHUP l
            JOIN dbo.KHACH_HANG k ON k.MaKH = l.MaKH
            LEFT JOIN dbo.GOI_CHUP g ON g.MaGoi = l.MaGoi
            WHERE COALESCE(l.TrangThai, N'') NOT IN (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ')
            ORDER BY l.NgayChup DESC, l.MaLich DESC
        """)
        bookings = [("Lịch chụp", row[1], row[2],
                     f"{row[3]} · {row[4] or 'Dịch vụ'} · {row[5].strftime('%d/%m/%Y') if row[5] else ''}")
                    for row in cursor.fetchall()]
        cursor.execute("""
            SELECT MaKH, HoTen FROM dbo.KHACH_HANG
            ORDER BY HoTen
        """)
        customers = [("Khách hàng", None, row[0], f"{row[1]} · Không gắn lịch") for row in cursor.fetchall()]
        return bookings + customers


def payments(actor):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT t.MaTT, COALESCE(h.SoHopDong, CASE WHEN t.MaLich IS NOT NULL THEN CONCAT(N'Lịch #', t.MaLich) ELSE N'Thu trực tiếp' END),
                   COALESCE(k.HoTen, N'Khách chưa xác định'),
                   t.NgayThanhToan, t.SoTien, t.PhuongThuc, t.GhiChu, t.MaHD, COALESCE(h.MaLich, t.MaLich)
            FROM dbo.THANH_TOAN t
            LEFT JOIN dbo.HOP_DONG h ON h.MaHD = t.MaHD
            LEFT JOIN dbo.KHACH_HANG k ON k.MaKH = COALESCE(h.MaKH, t.MaKH)
            ORDER BY t.NgayThanhToan DESC, t.MaTT DESC
        """)
        return [tuple(row) for row in cursor.fetchall()]


def record_payment(actor, contract_key, booking_key, customer_key, amount, method, note, category):
    if not amount.is_finite() or amount <= Decimal("0"):
        raise ValueError("Số tiền thu phải lớn hơn 0.")
    if not method or len(method) > 50 or len(note) > 255:
        raise ValueError("Kiểm tra phương thức và ghi chú khoản thu.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        if contract_key is not None:
            total, status, paid = locked_balance(cursor, contract_key)
            if status != "Đã ký" or amount > total - paid:
                raise ValueError("Chỉ thu trên hợp đồng đã ký và trong số tiền còn lại.")
            cursor.execute("""
                INSERT INTO dbo.THANH_TOAN (MaHD, MaKH, MaLich, MaNV, SoTien, PhuongThuc, GhiChu)
                SELECT h.MaHD, h.MaKH, h.MaLich, tk.MaNV, ?, ?, ?
                FROM dbo.HOP_DONG h CROSS JOIN dbo.TAI_KHOAN tk
                WHERE h.MaHD = ? AND tk.MaTK = ?
            """, amount, method, f"{category}: {note}".strip(), contract_key, actor["MaTK"])
        else:
            if customer_key is None:
                raise ValueError("Chọn khách hàng hoặc lịch chụp.")
            if booking_key is not None:
                cursor.execute("SELECT MaKH FROM dbo.LICH_CHUP WHERE MaLich = ?", booking_key)
                booking = cursor.fetchone()
                if booking is None or booking[0] != customer_key:
                    raise ValueError("Lịch chụp không khớp với khách hàng.")
            cursor.execute("""
                INSERT INTO dbo.THANH_TOAN (MaHD, MaKH, MaLich, MaNV, SoTien, PhuongThuc, GhiChu)
                SELECT NULL, ?, ?, MaNV, ?, ?, ?
                FROM dbo.TAI_KHOAN WHERE MaTK = ?
            """, customer_key, booking_key, amount, method, f"{category}: {note}".strip(), actor["MaTK"])
        if cursor.rowcount == 0:
            raise ValueError("Không thể ghi nhận khoản thu. Kiểm tra tài khoản nhân viên.")
        conn.commit()


def album_rows(actor):
    admin = allows(actor,"all_schedules")
    scope = "" if admin else """WHERE EXISTS (
        SELECT 1 FROM dbo.PHAN_CONG p WHERE p.MaLich = l.MaLich AND p.MaNV = ?)"""
    with session() as (_, cursor):
        require(cursor,actor,"albums")
        cursor.execute("SELECT COL_LENGTH('dbo.ALBUM', 'MaAnhBia')")
        order = "CASE WHEN i.MaAnh=a.MaAnhBia THEN 0 ELSE 1 END, " if cursor.fetchone()[0] is not None else ""
        cursor.execute("""
            SELECT a.MaAlbum, a.TenAlbum, k.HoTen, CASE WHEN a.TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END, n.PhotoCount,
                   a.NgayTao, a.MoTa, a.MaLich, a.ThuMucLuuTru, cover.DuongDan
            FROM dbo.ALBUM a JOIN dbo.LICH_CHUP l ON l.MaLich = a.MaLich
            JOIN dbo.KHACH_HANG k ON k.MaKH = l.MaKH
            CROSS APPLY (SELECT COUNT(*) PhotoCount FROM dbo.HINH_ANH WHERE MaAlbum = a.MaAlbum) n
            OUTER APPLY (SELECT TOP (1) i.DuongDan FROM dbo.HINH_ANH i
                         WHERE i.MaAlbum=a.MaAlbum ORDER BY """ + order + """i.MaAnh) cover
        """ + scope + " ORDER BY a.NgayTao DESC, a.MaAlbum DESC", *(() if admin else (actor.get("MaNV"),)))
        return [tuple(row) if allows(actor,"photos") else (*row[:8],None,None) for row in cursor.fetchall()]


def album_options(actor):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT l.MaLich, k.HoTen, l.NgayChup FROM dbo.LICH_CHUP l
            JOIN dbo.KHACH_HANG k ON k.MaKH = l.MaKH
            WHERE COALESCE(l.TrangThai, N'') NOT IN (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ')
            ORDER BY l.NgayChup DESC, l.MaLich DESC
        """)
        return [tuple(row) for row in cursor.fetchall()]


def google_drive_url(value):
    if not value:
        return None
    link = value.strip()
    if len(link) > 500 or any(ch.isspace() or ord(ch) < 32 for ch in link):
        return None
    try:
        parts = urlsplit(link)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc.lower() != "drive.google.com":
        return None
    if re.fullmatch(r"/(?:drive/(?:u/[0-9]+/)?folders|file/(?:u/[0-9]+/)?d)/[A-Za-z0-9_-]+(?:/(?:view|preview))?/?", parts.path):
        return link
    file_id = parse_qs(parts.query).get("id", [""])[0]
    if parts.path == "/open" and re.fullmatch(r"[A-Za-z0-9_-]+", file_id):
        return link
    return None


def save_album(actor, key, booking, name, description, status, *, drive_link=None):
    # None leaves a previously stored path untouched. An empty string clears the link.
    link = google_drive_url(drive_link)
    if drive_link and not link:
        raise ValueError("Dán link chia sẻ Google Drive của thư mục hoặc tệp ảnh (tối đa 500 ký tự).")
    if not name.strip() or len(name.strip()) > 150 or status not in ALBUM_STATES:
        raise ValueError("Kiểm tra tên album và tiến độ ảnh.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        if key is None:
            cursor.execute("SELECT TrangThai FROM dbo.LICH_CHUP WITH (UPDLOCK, HOLDLOCK) WHERE MaLich = ?", booking)
            row = cursor.fetchone()
            if row is None or row[0] in CANCELLED:
                raise ValueError("Lịch chụp không còn khả dụng.")
            cursor.execute("INSERT INTO dbo.ALBUM (MaLich, TenAlbum, MoTa, TrangThai, ThuMucLuuTru) OUTPUT INSERTED.MaAlbum VALUES (?, ?, ?, ?, ?)",
                           booking, name.strip(), description, status, link)
            key = cursor.fetchone()[0]
        else:
            cursor.execute("""
                UPDATE dbo.ALBUM SET TenAlbum=?, MoTa=?, TrangThai=?,
                    ThuMucLuuTru=CASE WHEN ? = 1 THEN ? ELSE ThuMucLuuTru END
                WHERE MaAlbum=?
            """, name.strip(), description, status, int(drive_link is not None), link, key)
            if cursor.rowcount != 1:
                raise ValueError("Không tìm thấy album.")
        conn.commit()
        return key


def photos(actor, album):
    admin = actor.get("Quyen") == "Admin"
    scope = "" if admin else """AND EXISTS (
        SELECT 1 FROM dbo.PHAN_CONG p WHERE p.MaLich = a.MaLich AND p.MaNV = ?)"""
    with session() as (_, cursor):
        require_album(cursor,actor,album)
        cursor.execute("""
            SELECT i.TenAnh, i.DuongDan FROM dbo.HINH_ANH i
            JOIN dbo.ALBUM a ON a.MaAlbum=i.MaAlbum WHERE a.MaAlbum=?
        """ + scope + " ORDER BY i.MaAnh", album, *(() if admin else (actor.get("MaNV"),)))
        return [tuple(row) for row in cursor.fetchall()]


def add_photos(actor, album, files, *, expected_link=None):
    with session() as (conn, cursor):
        require_album(cursor,actor,album)
        cursor.execute("SELECT ThuMucLuuTru FROM dbo.ALBUM WITH (UPDLOCK, HOLDLOCK) WHERE MaAlbum=?", album)
        current = cursor.fetchone()
        if current is None:
            raise ValueError("Không tìm thấy album.")
        if expected_link is not None and google_drive_url(current[0]) != expected_link:
            raise ValueError("Link của album đã thay đổi trong lúc nhập. Hãy nhập lại.")
        cursor.execute("SELECT DuongDan FROM dbo.HINH_ANH WHERE MaAlbum=?", album)
        existing = {row[0] for row in cursor.fetchall()}
        records = []
        for name, path, fmt, size in files:
            if path not in existing:
                records.append((album, name, path, fmt, size))
                existing.add(path)
        if records:
            cursor.executemany("""
                INSERT INTO dbo.HINH_ANH (MaAlbum, TenAnh, DuongDan, DinhDang, KichThuoc) VALUES (?, ?, ?, ?, ?)
            """, records)
        conn.commit()
        return len(records)


def cover_path(actor, album):
    # Read-only access follows the album's existing employee assignment scope.
    admin = actor.get("Quyen") == "Admin"
    scope = "" if admin else """ AND EXISTS (
        SELECT 1 FROM dbo.PHAN_CONG p WHERE p.MaLich=a.MaLich AND p.MaNV=?)"""
    with session() as (_, cursor):
        require_album(cursor,actor,album)
        cursor.execute("SELECT COL_LENGTH('dbo.ALBUM', 'MaAnhBia')")
        has_cover = cursor.fetchone()[0] is not None
        order = "CASE WHEN i.MaAnh=a.MaAnhBia THEN 0 ELSE 1 END, " if has_cover else ""
        cursor.execute("""
            SELECT TOP (1) i.DuongDan FROM dbo.ALBUM AS a
            JOIN dbo.HINH_ANH AS i ON i.MaAlbum=a.MaAlbum WHERE a.MaAlbum=?
        """ + scope + " ORDER BY " + order + "i.MaAnh",
            album, *(() if admin else (actor.get("MaNV"),)))
        row = cursor.fetchone()
        return row[0] if row else None


def set_cover(actor, album, path):
    with session() as (conn, cursor):
        require_album(cursor,actor,album)
        cursor.execute("SELECT COL_LENGTH('dbo.ALBUM', 'MaAnhBia')")
        if cursor.fetchone()[0] is None:
            require_admin(cursor,actor)
            try:
                cursor.execute("ALTER TABLE dbo.ALBUM ADD MaAnhBia INT NULL")
                conn.commit()
            except pyodbc.Error:
                conn.rollback()
                raise ValueError("SQL Server chưa cho phép thêm trường ảnh bìa. Chạy Album_Anh_Bia.sql trong đúng database của app.") from None
        cursor.execute("""
            UPDATE a SET MaAnhBia=photo.MaAnh
            FROM dbo.ALBUM AS a
            CROSS APPLY (SELECT TOP (1) i.MaAnh FROM dbo.HINH_ANH AS i
                         WHERE i.MaAlbum=a.MaAlbum AND i.DuongDan=? ORDER BY i.MaAnh) AS photo
            WHERE a.MaAlbum=?
        """, path, album)
        if cursor.rowcount != 1:
            raise ValueError("Ảnh đã chọn hiện không thuộc album.")
        conn.commit()


def album_drive_for_import(actor, album):
    with session() as (_, cursor):
        require_album(cursor,actor,album)
        cursor.execute("SELECT ThuMucLuuTru FROM dbo.ALBUM WHERE MaAlbum=?", album)
        row = cursor.fetchone()
        return google_drive_url(row[0]) if row else None


def delete_empty_album(actor, key, expected_name, booking):
    """Only remove an empty record. Never touch files or remote folders."""
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        cursor.execute("SELECT TenAlbum, MaLich FROM dbo.ALBUM WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", key)
        current = cursor.fetchone()
        if not current or tuple(current) != (expected_name, booking):
            raise ValueError("Album đã thay đổi. Hãy làm mới và chọn lại.")
        cursor.execute("SELECT TOP (1) 1 FROM dbo.HINH_ANH WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", key)
        if cursor.fetchone():
            raise ValueError("Album đã có ảnh nên không thể xóa.")
        cursor.execute("SELECT TOP (1) 1 FROM dbo.NHOM_ANH_TRUNG WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", key)
        if cursor.fetchone():
            raise ValueError("Album có dữ liệu nhóm ảnh trùng. Không thể xóa.")
        cursor.execute("DELETE FROM dbo.ALBUM WHERE MaAlbum=?", key)
        if cursor.rowcount != 1:
            raise ValueError("Không thể xác nhận việc xóa album.")
        conn.commit()


def delete_album(actor, key, expected_name, booking, expected_count):
    """Delete album records atomically; never delete filesystem or Drive files."""
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        cursor.execute("SELECT TenAlbum, MaLich FROM dbo.ALBUM WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", key)
        current = cursor.fetchone()
        if not current or tuple(current) != (expected_name, booking):
            raise ValueError("Album đã thay đổi. Hãy làm mới và chọn lại.")
        cursor.execute("SELECT COUNT(*) FROM dbo.HINH_ANH WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", key)
        if cursor.fetchone()[0] != expected_count:
            raise ValueError("Số ảnh đã thay đổi. Hãy làm mới và xác nhận lại.")
        # Remove references before parent rows (original CSDL.sql foreign keys).
        if cursor.execute("SELECT COL_LENGTH('dbo.ALBUM', 'MaAnhBia')").fetchone()[0] is not None:
            cursor.execute("UPDATE dbo.ALBUM SET MaAnhBia=NULL WHERE MaAlbum=?", key)
        cursor.execute("""DELETE c FROM dbo.CHI_TIET_NHOM_ANH c
            WHERE EXISTS (SELECT 1 FROM dbo.NHOM_ANH_TRUNG n WHERE n.MaNhom=c.MaNhom AND n.MaAlbum=?)
               OR EXISTS (SELECT 1 FROM dbo.HINH_ANH i WHERE i.MaAnh=c.MaAnh AND i.MaAlbum=?)""", key, key)
        cursor.execute("""DELETE p FROM dbo.PHAN_TICH_AI p
            JOIN dbo.HINH_ANH i ON i.MaAnh=p.MaAnh WHERE i.MaAlbum=?""", key)
        cursor.execute("DELETE FROM dbo.NHOM_ANH_TRUNG WHERE MaAlbum=?", key)
        cursor.execute("DELETE FROM dbo.HINH_ANH WHERE MaAlbum=?", key)
        cursor.execute("DELETE FROM dbo.ALBUM WHERE MaAlbum=?", key)
        if cursor.rowcount != 1:
            raise ValueError("Không thể xác nhận việc xóa album.")
        conn.commit()



def delete_photos(actor, album, paths):
    """Remove selected album entries, never files on disk or Drive."""
    selected = set(paths)
    if not selected:
        raise ValueError("Chưa chọn ảnh cần xóa.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        cursor.execute("SELECT MaAlbum FROM dbo.ALBUM WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", album)
        if not cursor.fetchone():
            raise ValueError("Không tìm thấy album.")
        cursor.execute("SELECT MaAnh, DuongDan FROM dbo.HINH_ANH WITH (UPDLOCK,HOLDLOCK) WHERE MaAlbum=?", album)
        matches = [(key, path) for key, path in cursor.fetchall() if path in selected]
        if len(matches) != len(selected) or {path for _, path in matches} != selected:
            raise ValueError("Danh sách ảnh đã thay đổi hoặc có đường dẫn trùng. Hãy mở lại album.")
        cursor.execute("SELECT COL_LENGTH('dbo.ALBUM', 'MaAnhBia')")
        has_cover = cursor.fetchone()[0] is not None
        groups = set()
        for key, _ in matches:
            if has_cover:
                cursor.execute("UPDATE dbo.ALBUM SET MaAnhBia=NULL WHERE MaAlbum=? AND MaAnhBia=?", album, key)
            cursor.execute("SELECT MaNhom FROM dbo.CHI_TIET_NHOM_ANH WITH (UPDLOCK,HOLDLOCK) WHERE MaAnh=?", key)
            groups.update(r[0] for r in cursor.fetchall())
            cursor.execute("DELETE FROM dbo.CHI_TIET_NHOM_ANH WHERE MaAnh=?", key)
            cursor.execute("DELETE FROM dbo.PHAN_TICH_AI WHERE MaAnh=?", key)
            cursor.execute("DELETE FROM dbo.HINH_ANH WHERE MaAlbum=? AND MaAnh=?", album, key)
            if cursor.rowcount != 1:
                raise ValueError("Không thể xác nhận việc xóa ảnh.")
        for group in groups:
            cursor.execute("SELECT COUNT(*) FROM dbo.CHI_TIET_NHOM_ANH WITH (UPDLOCK,HOLDLOCK) WHERE MaNhom=?", group)
            if cursor.fetchone()[0] < 2:
                cursor.execute("DELETE FROM dbo.CHI_TIET_NHOM_ANH WHERE MaNhom=?", group)
                cursor.execute("DELETE FROM dbo.NHOM_ANH_TRUNG WHERE MaNhom=?", group)
        # V14 embeds group counts and suggested photos in AI JSON. Invalidate
        # only grouping fields; retain remaining technical and eye results.
        cursor.execute("""SELECT p.MaPhanTich,p.GhiChu FROM dbo.PHAN_TICH_AI p
            JOIN dbo.HINH_ANH i ON i.MaAnh=p.MaAnh
            WHERE i.MaAlbum=? AND p.PhuongPhap=?""", album, "TriQuang photo analysis v1")
        fields = ("exact_group","exact_count","similar_group","similar_count","near_duplicate","preferred_photo")
        for key, note in cursor.fetchall():
            try:
                result = json.loads(note)
            except (ValueError, TypeError):
                continue
            if isinstance(result, dict) and any(field in result for field in fields):
                for field in fields:
                    result.pop(field, None)
                cursor.execute("UPDATE dbo.PHAN_TICH_AI SET GhiChu=?, LaAnhTrung=0 WHERE MaPhanTich=?",
                               json.dumps(result, ensure_ascii=False), key)
        conn.commit()
        return len(matches)
