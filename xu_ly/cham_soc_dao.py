from xu_ly.nhan_su import session
from xu_ly.phan_quyen import require

CHANNELS = ("Điện thoại", "Zalo", "Email", "Trực tiếp", "Khác")


def interactions(actor, customer=None):
    with session() as (_, cursor):
        require(cursor,actor,"customers")
        sql = """
            SELECT c.MaCS, k.HoTen, c.Kenh, c.NoiDung, c.NgayTao, c.HenLienHe,
                   c.DaXuLy, t.TenDangNhap
            FROM dbo.CHAM_SOC_KHACH_HANG c
            JOIN dbo.KHACH_HANG k ON k.MaKH=c.MaKH
            JOIN dbo.TAI_KHOAN t ON t.MaTK=c.MaTK
        """
        if customer is None:
            cursor.execute(sql + " WHERE c.HenLienHe IS NOT NULL AND c.DaXuLy=0 ORDER BY c.HenLienHe,c.MaCS")
        else:
            cursor.execute(sql + " WHERE c.MaKH=? ORDER BY c.MaCS DESC", customer)
        return [tuple(row) for row in cursor.fetchall()]


def add_interaction(actor, customer, channel, note, due):
    note = note.strip()
    if channel not in CHANNELS or not 0 < len(note) <= 1000:
        raise ValueError("Chọn kênh liên hệ và nhập nội dung từ 1 đến 1.000 ký tự.")
    with session() as (conn, cursor):
        require(cursor,actor,"customers")
        cursor.execute("""
            INSERT dbo.CHAM_SOC_KHACH_HANG (MaKH,MaTK,Kenh,NoiDung,HenLienHe)
            VALUES (?,?,?,?,?)
        """, customer, actor["MaTK"], channel, note, due)
        conn.commit()


def complete(actor, interaction):
    with session() as (conn, cursor):
        require(cursor,actor,"customers")
        cursor.execute("""
            UPDATE dbo.CHAM_SOC_KHACH_HANG SET DaXuLy=1
            WHERE MaCS=? AND HenLienHe IS NOT NULL AND DaXuLy=0
        """, interaction)
        if cursor.rowcount != 1:
            raise ValueError("Lịch hẹn đã được xử lý hoặc không còn tồn tại.")
        conn.commit()
