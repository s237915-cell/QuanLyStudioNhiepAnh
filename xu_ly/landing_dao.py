from contextlib import closing
from datetime import datetime, timedelta, timezone

from database.ket_noi import ket_noi_sql


def query(sql, *parameters):
    connection = ket_noi_sql()
    if connection is None:
        raise ConnectionError("Không thể kết nối SQL Server")
    with closing(connection), closing(connection.cursor()) as cursor:
        cursor.execute(sql, *parameters)
        return cursor.fetchall()


def packages():
    return query("""
        SELECT g.MaGoi, g.TenGoi, g.GiaGoi, g.ThoiLuong, g.MoTa
        FROM dbo.GOI_CHUP AS g
        JOIN dbo.DICH_VU AS d ON d.MaDV = g.MaDV
        WHERE g.TrangThai = 1 AND d.TrangThai = 1
        ORDER BY g.MaGoi
    """)


def today():
    local_time = datetime.now(timezone(timedelta(hours=7)))
    rows = query("""
        SELECT COUNT(DISTINCT l.MaLich), COUNT(DISTINCT p.MaNV)
        FROM dbo.LICH_CHUP AS l
        LEFT JOIN dbo.PHAN_CONG AS p ON p.MaLich = l.MaLich
        WHERE l.NgayChup = ?
          AND COALESCE(l.TrangThai, N'') NOT IN
              (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ')
    """, local_time.date())
    return tuple(rows[0])


def public_catalog():
    from xu_ly.goi_chup_dao import load_catalog
    packages, _ = load_catalog()
    return [p for p in packages if p.available]
