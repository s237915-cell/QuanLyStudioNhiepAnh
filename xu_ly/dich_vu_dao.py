from decimal import Decimal

from xu_ly.anh_bia_dao import cover_column, cover_values
from xu_ly.nhan_su import require_admin, session


from xu_ly.phan_quyen import require

def load_services(account):
    with session() as (_, cursor):
        require(cursor,account,"catalog")
        cover = cover_column(cursor, "DICH_VU", "d")
        cursor.execute(
            """
            SELECT d.MaDV, d.TenDV, d.MoTa, d.GiaCoBan, d.TrangThai, p.Total, p.Active, p.MinPrice, """
            + cover
            + """
            FROM dbo.DICH_VU AS d
            CROSS APPLY (
                SELECT COUNT(*) AS Total,
                       COUNT(CASE WHEN g.TrangThai = 1 THEN 1 END) AS Active,
                       MIN(CASE WHEN g.TrangThai = 1 THEN g.GiaGoi END) AS MinPrice
                FROM dbo.GOI_CHUP AS g WHERE g.MaDV = d.MaDV
            ) AS p
            ORDER BY d.TenDV, d.MaDV
        """
        )
        return [tuple(row) for row in cursor.fetchall()]


def save_service(account, key, name, price, description, enabled, image=None):
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("Tên dịch vụ phải có từ 1 đến 100 ký tự.")
    if price is not None and (not price.is_finite() or not 0 <= price < Decimal("10000000000000000")):
        raise ValueError("Giá cơ bản nằm ngoài phạm vi cho phép.")
    values = (name, description.strip() or None, price, enabled)
    with session() as (conn, cursor):
        require_admin(cursor, account)
        cursor.execute(
            """
            SELECT TOP (1) MaDV FROM dbo.DICH_VU WITH (UPDLOCK, HOLDLOCK)
            WHERE TenDV = ? AND MaDV <> COALESCE(?, 0)
        """,
            name,
            key,
        )
        if cursor.fetchone():
            raise ValueError("Tên dịch vụ đã tồn tại.")
        extra, fields, assignments = cover_values(cursor, "DICH_VU", image)
        if key is None:
            cursor.execute(
                """
                INSERT INTO dbo.DICH_VU (TenDV, MoTa, GiaCoBan, TrangThai"""
                + fields
                + """)
                VALUES (?, ?, ?, ?"""
                + (",?" if extra else "")
                + ")",
                *values,
                *extra
            )
        else:
            cursor.execute(
                """
                UPDATE dbo.DICH_VU SET TenDV=?, MoTa=?, GiaCoBan=?, TrangThai=?"""
                + assignments
                + " WHERE MaDV=?",
                *values,
                *extra,
                key
            )
            if cursor.rowcount != 1:
                raise ValueError("Không tìm thấy dịch vụ. Làm mới danh sách rồi thử lại.")
        conn.commit()
