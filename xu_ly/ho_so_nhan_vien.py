"""Dữ liệu trang Nhân viên. Không phụ thuộc vào giao diện Qt."""
from datetime import datetime, timezone, timedelta

from xu_ly.nhan_su import CANCELLED, require_admin, session


def today():
    return datetime.now(timezone(timedelta(hours=7))).date()


from xu_ly.phan_quyen import require

def scope(cur, actor):
    """Đọc lại phạm vi từ tài khoản đang hoạt động, kể cả khi đổi quyền."""
    require(cur,actor,"profile")
    cur.execute("SELECT Quyen, MaNV FROM dbo.TAI_KHOAN WHERE MaTK=? AND TrangThai=1",
                actor.get("MaTK"))
    record = cur.fetchone()
    if not record or record[0] != actor.get("Quyen") or record[1] != actor.get("MaNV"):
        raise PermissionError("Tài khoản đã thay đổi. Hãy đăng nhập lại.")
    if record[0] == "Admin":
        return None
    if record[0] != "NhanVien" or record[1] is None:
        raise PermissionError("Tài khoản chưa có hồ sơ nhân viên.")
    return record[1]


def directory(actor):
    with session() as (_, cur):
        own = scope(cur, actor)
        cur.execute("SELECT COL_LENGTH('dbo.NHAN_VIEN','AnhDaiDien')")
        photos = cur.fetchone()[0] is not None
        image = "n.AnhDaiDien" if photos else "NULL"
        cur.execute("""
            SELECT n.MaNV,n.HoTen,n.GioiTinh,n.NgaySinh,n.SDT,n.Email,n.DiaChi,
                   n.ChucVu,n.NgayVaoLam,n.TrangThai, """ + image + """,
                   CASE WHEN EXISTS (
                     SELECT 1 FROM dbo.PHAN_CONG p JOIN dbo.LICH_CHUP l ON p.MaLich=l.MaLich
                     WHERE p.MaNV=n.MaNV AND l.NgayChup=?
                     AND COALESCE(l.TrangThai,N'') NOT IN (?,?,?,?)
                   ) THEN 1 ELSE 0 END
            FROM dbo.NHAN_VIEN n """ + ("" if own is None else "WHERE n.MaNV=? ") +
            "ORDER BY n.MaNV DESC", today(), *CANCELLED, *(() if own is None else (own,)))
        return [tuple(row) for row in cur.fetchall()], photos


QUERIES = (
    """SELECT l.NgayChup,l.GioBatDau,l.GioKetThuc,COALESCE(p.VaiTro,n.ChucVu),
              e.TenEkip,l.TrangThai,l.DiaDiem
       FROM dbo.PHAN_CONG p JOIN dbo.LICH_CHUP l ON l.MaLich=p.MaLich
       JOIN dbo.NHAN_VIEN n ON n.MaNV=p.MaNV
       LEFT JOIN dbo.EKIP e ON e.MaEkip=p.MaEkip
       WHERE p.MaNV=? ORDER BY l.NgayChup,l.GioBatDau""",
    """SELECT TieuDe,HanHoanThanh,MucUuTien,TrangThai,MoTa
       FROM dbo.CONG_VIEC WHERE MaNV=?
       ORDER BY CASE WHEN TrangThai IN (N'Hoàn thành',N'Đã hủy') THEN 1 ELSE 0 END,
                HanHoanThanh,MaCV DESC""",
    """SELECT t.Ten,m.NgayMuon,m.HenTra,m.NgayTra,m.TinhTrangKhiTra,m.MaLich
       FROM dbo.MUON_THIET_BI m JOIN dbo.THIET_BI t ON t.MaTB=m.MaTB
       WHERE m.MaNV=? ORDER BY CASE WHEN m.NgayTra IS NULL THEN 0 ELSE 1 END,
       CASE WHEN m.NgayTra IS NULL THEN m.HenTra END,m.NgayTra DESC,m.MaMuon DESC"""
)


def records(actor, employee, tab):
    with session() as (_, cur):
        own = scope(cur, actor)
        if own is not None and own != employee:
            raise PermissionError("Bạn chỉ được xem hồ sơ của mình.")
        cur.execute(QUERIES[tab], employee)
        return [tuple(row) for row in cur.fetchall()]


def lock_profile(cur, row):
    cur.execute("""SELECT HoTen,GioiTinh,NgaySinh,SDT,Email,DiaChi,ChucVu,NgayVaoLam,TrangThai
                   FROM dbo.NHAN_VIEN WITH (UPDLOCK,HOLDLOCK) WHERE MaNV=?""", row[0])
    current = cur.fetchone()
    if not current or tuple(current) != tuple(row[1:10]):
        raise ValueError("Hồ sơ đã thay đổi. Hãy làm mới trước khi tiếp tục.")


def save(actor, row, data):
    values = tuple(data[k] for k in ("HoTen","GioiTinh","NgaySinh","SDT","Email","DiaChi",
                                     "ChucVu","NgayVaoLam","TrangThai"))
    with session() as (conn, cur):
        require_admin(cur, actor)
        if row is None:
            cur.execute("""INSERT INTO dbo.NHAN_VIEN
                (HoTen,GioiTinh,NgaySinh,SDT,Email,DiaChi,ChucVu,NgayVaoLam,TrangThai)
                OUTPUT INSERTED.MaNV VALUES (?,?,?,?,?,?,?,?,?)""", *values)
            key = cur.fetchone()[0]
        else:
            lock_profile(cur, row)
            key = row[0]
            if data["TrangThai"] == "Đã nghỉ việc":
                cur.execute("SELECT MaTK FROM dbo.TAI_KHOAN WITH (UPDLOCK,HOLDLOCK) WHERE MaNV=?",key)
                if any(a[0] == actor["MaTK"] for a in cur.fetchall()):
                    raise ValueError("Không thể tự khóa tài khoản đang đăng nhập.")
                cur.execute("UPDATE dbo.TAI_KHOAN SET TrangThai=0 WHERE MaNV=?",key)
            cur.execute("""UPDATE dbo.NHAN_VIEN SET HoTen=?,GioiTinh=?,NgaySinh=?,SDT=?,Email=?,
                DiaChi=?,ChucVu=?,NgayVaoLam=?,TrangThai=? WHERE MaNV=?""",*values,key)
        conn.commit()
        return key


def change_photo(actor, row, image):
    with session() as (conn, cur):
        require_admin(cur, actor)
        lock_profile(cur, row)
        cur.execute("UPDATE dbo.NHAN_VIEN SET AnhDaiDien=? WHERE MaNV=?",image,row[0])
        conn.commit()


def remove(actor,row):
    with session() as (conn,cur):
        require_admin(cur,actor)
        lock_profile(cur,row)
        cur.execute("DELETE FROM dbo.NHAN_VIEN WHERE MaNV=?",row[0])
        if cur.rowcount != 1:
            raise ValueError("Không xóa được hồ sơ.")
        conn.commit()
