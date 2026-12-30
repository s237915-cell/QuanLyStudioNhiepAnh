from dataclasses import dataclass
from decimal import Decimal

from xu_ly import ban_giao
from xu_ly.anh_bia_dao import cover_column, cover_values
from xu_ly.nhan_su import require_admin, session


@dataclass(frozen=True)
class Package:
    key: int
    service_id: int
    service: str
    name: str
    price: Decimal
    minutes: int | None
    description: str | None
    enabled: bool
    service_enabled: bool
    cover: bytes | None = None
    service_cover: bytes | None = None
    delivery: str | None = None

    @property
    def available(self):
        return self.enabled and self.service_enabled

    @property
    def status(self):
        if not self.enabled:
            return "Tạm dừng"
        return "Đang hoạt động" if self.available else "Dịch vụ tạm dừng"


def load_catalog():
    with session() as (_, cursor):
        cover = cover_column(cursor, "GOI_CHUP", "g")
        service_cover = cover_column(cursor, "DICH_VU", "d")
        delivery = ban_giao.column(cursor)
        cursor.execute(
            """
            SELECT g.MaGoi, g.MaDV, d.TenDV, g.TenGoi, g.GiaGoi, g.ThoiLuong,
                   g.MoTa, g.TrangThai, d.TrangThai, """
            + cover
            + ", "
            + service_cover
            + ", "
            + delivery
            + """
            FROM dbo.GOI_CHUP AS g JOIN dbo.DICH_VU AS d ON d.MaDV = g.MaDV
            ORDER BY g.MaGoi DESC
        """
        )
        packages = [Package(*row) for row in cursor.fetchall()]
        cursor.execute("SELECT MaDV, TenDV, TrangThai FROM dbo.DICH_VU ORDER BY TenDV, MaDV")
        return packages, [tuple(row) for row in cursor.fetchall()]


def add_service(account, name):
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("Tên dịch vụ phải có từ 1 đến 100 ký tự.")
    with session() as (conn, cursor):
        require_admin(cursor, account)
        cursor.execute(
            "SELECT TOP (1) MaDV FROM dbo.DICH_VU WITH (UPDLOCK, HOLDLOCK) WHERE TenDV = ?", name
        )
        if cursor.fetchone():
            raise ValueError("Tên dịch vụ đã tồn tại.")
        cursor.execute("INSERT INTO dbo.DICH_VU (TenDV, GiaCoBan, TrangThai) VALUES (?, 0, 1)", name)
        conn.commit()


def save_package(
    account, key, service_id, name, price, minutes, description, enabled, image=None, delivery=None
):
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("Tên gói phải có từ 1 đến 100 ký tự.")
    if not price.is_finite() or price < 0 or price >= Decimal("10000000000000000"):
        raise ValueError("Giá gói nằm ngoài phạm vi cho phép.")
    if minutes is not None and not 1 <= minutes <= 2147483647:
        raise ValueError("Thời lượng phải là số phút lớn hơn 0.")
    if service_id is None:
        raise ValueError("Chọn dịch vụ cho gói chụp.")
    values = (service_id, name, price, minutes, description.strip() or None, enabled)
    with session() as (conn, cursor):
        require_admin(cursor, account)
        cursor.execute(
            "SELECT TrangThai FROM dbo.DICH_VU WITH (UPDLOCK, HOLDLOCK) WHERE MaDV = ?", service_id
        )
        service = cursor.fetchone()
        if service is None or (enabled and not service[0]):
            raise ValueError("Chọn dịch vụ đang hoạt động để mở bán gói.")
        extra, fields, assignments = cover_values(cursor, "GOI_CHUP", image)
        if delivery is not None:
            if ban_giao.column(cursor) == "NULL":
                raise ValueError("Chạy database/CapNhat_V7.sql trước khi lưu thông tin bàn giao.")
            extra += (ban_giao.encode(delivery),)
            fields += ",BanGiao"
            assignments += ",BanGiao=?"
        if key is None:
            cursor.execute(
                """
                INSERT INTO dbo.GOI_CHUP (MaDV, TenGoi, GiaGoi, ThoiLuong, MoTa, TrangThai"""
                + fields
                + """)
                VALUES (?, ?, ?, ?, ?, ?"""
                + (",?" * len(extra))
                + ")",
                *values,
                *extra
            )
        else:
            cursor.execute(
                """
                UPDATE dbo.GOI_CHUP SET MaDV = ?, TenGoi = ?, GiaGoi = ?, ThoiLuong = ?,
                                        MoTa = ?, TrangThai = ?""" + assignments + " WHERE MaGoi = ?",
                *values,
                *extra,
                key
            )
            if cursor.rowcount != 1:
                raise ValueError("Gói chụp đã thay đổi. Làm mới danh sách rồi thử lại.")
        conn.commit()
