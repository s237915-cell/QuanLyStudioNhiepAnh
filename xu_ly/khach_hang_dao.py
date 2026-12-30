from contextlib import closing, contextmanager

import pyodbc

from database.ket_noi import ket_noi_sql
from xu_ly.phan_quyen import require, allows
from xu_ly.nhan_su import require_admin


class KhachHangDAO:

    # Lay toan bo danh sach khach hang
    @staticmethod
    def lay_danh_sach():
        connection = ket_noi_sql()

        if connection is None:
            return []

        try:
            cursor = connection.cursor()

            sql = """
                SELECT
                    MaKH,
                    HoTen,
                    SDT,
                    Email,
                    DiaChi,
                    GhiChu,
                    NgayTao
                FROM dbo.KHACH_HANG
                ORDER BY MaKH DESC
            """

            cursor.execute(sql)
            danh_sach = cursor.fetchall()

            return danh_sach

        except Exception as e:
            print("Loi lay danh sach khach hang:", e)
            return []

        finally:
            connection.close()

    # Tim kiem khach hang
    @staticmethod
    def tim_kiem(tu_khoa):
        connection = ket_noi_sql()

        if connection is None:
            return []

        try:
            cursor = connection.cursor()

            sql = """
                SELECT
                    MaKH,
                    HoTen,
                    SDT,
                    Email,
                    DiaChi,
                    GhiChu,
                    NgayTao
                FROM dbo.KHACH_HANG
                WHERE
                    HoTen LIKE ?
                    OR SDT LIKE ?
                    OR Email LIKE ?
                ORDER BY MaKH DESC
            """

            tu_khoa = f"%{tu_khoa}%"

            cursor.execute(
                sql,
                (tu_khoa, tu_khoa, tu_khoa)
            )

            return cursor.fetchall()

        except Exception as e:
            print("Loi tim kiem khach hang:", e)
            return []

        finally:
            connection.close()

    # Them khach hang
    @staticmethod
    def them_khach_hang(
        ho_ten,
        sdt,
        email,
        dia_chi,
        ghi_chu
    ):
        connection = ket_noi_sql()

        if connection is None:
            return False, "Khong ket noi duoc SQL Server!"

        try:
            cursor = connection.cursor()

            sql = """
                INSERT INTO dbo.KHACH_HANG
                (
                    HoTen,
                    SDT,
                    Email,
                    DiaChi,
                    GhiChu
                )
                VALUES (?, ?, ?, ?, ?)
            """

            cursor.execute(
                sql,
                (
                    ho_ten,
                    sdt or None,
                    email or None,
                    dia_chi or None,
                    ghi_chu or None
                )
            )

            connection.commit()

            return True, "Them khach hang thanh cong!"

        except Exception as e:
            connection.rollback()
            return False, str(e)

        finally:
            connection.close()

    # Cap nhat khach hang
    @staticmethod
    def cap_nhat_khach_hang(
        ma_kh,
        ho_ten,
        sdt,
        email,
        dia_chi,
        ghi_chu
    ):
        connection = ket_noi_sql()

        if connection is None:
            return False, "Khong ket noi duoc SQL Server!"

        try:
            cursor = connection.cursor()

            sql = """
                UPDATE dbo.KHACH_HANG
                SET
                    HoTen = ?,
                    SDT = ?,
                    Email = ?,
                    DiaChi = ?,
                    GhiChu = ?
                WHERE MaKH = ?
            """

            cursor.execute(
                sql,
                (
                    ho_ten,
                    sdt or None,
                    email or None,
                    dia_chi or None,
                    ghi_chu or None,
                    ma_kh
                )
            )

            if cursor.rowcount == 0:
                connection.rollback()
                return False, "Khong tim thay khach hang!"

            connection.commit()

            return True, "Cap nhat khach hang thanh cong!"

        except Exception as e:
            connection.rollback()
            return False, str(e)

        finally:
            connection.close()

    # Xoa khach hang
    @staticmethod
    def xoa_khach_hang(ma_kh):
        connection = ket_noi_sql()

        if connection is None:
            return False, "Khong ket noi duoc SQL Server!"

        try:
            cursor = connection.cursor()

            cursor.execute(
                """
                DELETE FROM dbo.KHACH_HANG
                WHERE MaKH = ?
                """,
                (ma_kh,)
            )

            if cursor.rowcount == 0:
                connection.rollback()
                return False, "Khong tim thay khach hang!"

            connection.commit()

            return True, "Xoa khach hang thanh cong!"

        except Exception as e:
            connection.rollback()
            return False, (
                "Khong the xoa khach hang. "
                "Co the khach hang da phat sinh lich chup "
                "hoac hop dong.\n" + str(e)
            )

        finally:
            connection.close()

    @staticmethod
    def danh_sach_ho_so(account, today):
        debt = "0"
        if account.get("Quyen") == "Admin":
            debt = """CASE WHEN EXISTS (
                SELECT 1 FROM dbo.HOP_DONG h
                WHERE h.MaKH=k.MaKH AND h.TrangThai=N'Đã ký'
                  AND h.TongTien > COALESCE((SELECT SUM(t.SoTien)
                      FROM dbo.THANH_TOAN t WHERE t.MaHD=h.MaHD),0)
            ) THEN 1 ELSE 0 END"""
        scope, params = _lich_cua_nhan_vien(account)
        with _cursor() as cursor:
            require(cursor,account,"customers")
            cursor.execute("""
                SELECT k.MaKH, k.HoTen, k.SDT, k.Email, k.DiaChi, k.GhiChu, k.NgayTao,
                       upcoming.NgayChup, upcoming.GioBatDau, album.TrangThai,
                       history.HasBooking, editing.HasEditing, """ + debt + """ AS HasDebt
                FROM dbo.KHACH_HANG AS k
                OUTER APPLY (
                    SELECT TOP (1) l.NgayChup, l.GioBatDau FROM dbo.LICH_CHUP AS l
                    WHERE l.MaKH = k.MaKH AND l.NgayChup >= ?
                      AND (l.NgayChup > ? OR l.GioBatDau >= ?)
                      AND COALESCE(l.TrangThai, N'') NOT IN
                          (N'Hủy', N'Huỷ', N'Đã hủy', N'Đã huỷ', N'Đã chụp', N'Hoàn thành', N'Đã hoàn thành')
            """ + scope + """
                    ORDER BY l.NgayChup, l.GioBatDau, l.MaLich
                ) AS upcoming
                OUTER APPLY (
                    SELECT TOP (1) CASE WHEN a.TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END AS TrangThai
                    FROM dbo.LICH_CHUP AS l
                    JOIN dbo.ALBUM AS a ON a.MaLich = l.MaLich
                    WHERE l.MaKH = k.MaKH
            """ + scope + """
                    ORDER BY l.NgayChup DESC, l.GioBatDau DESC, a.NgayTao DESC, a.MaAlbum DESC
                ) AS album
                OUTER APPLY (
                    SELECT TOP (1) 1 AS HasBooking
                    FROM dbo.LICH_CHUP AS l WHERE l.MaKH = k.MaKH
            """ + scope + """
                ) AS history
                OUTER APPLY (
                    SELECT TOP (1) 1 AS HasEditing
                    FROM dbo.LICH_CHUP AS l JOIN dbo.ALBUM AS a ON a.MaLich = l.MaLich
                    WHERE l.MaKH = k.MaKH AND COALESCE(a.TrangThai,N'') <> N'Đã bàn giao'
            """ + scope + """
                ) AS editing
                ORDER BY k.MaKH DESC
            """, today.date(), today.date(), today.time().replace(microsecond=0),
                           *params, *params, *params, *params)
            return [tuple(row) for row in cursor.fetchall()]

    @staticmethod
    def chi_tiet_ho_so(account, customer_id):
        scope, params = _lich_cua_nhan_vien(account)
        with _cursor() as cursor:
            require(cursor,account,"customers")
            cursor.execute("""
                SELECT l.NgayChup, l.GioBatDau, g.TenGoi, l.TrangThai, l.DiaDiem
                FROM dbo.LICH_CHUP AS l JOIN dbo.GOI_CHUP AS g ON g.MaGoi = l.MaGoi
                WHERE l.MaKH = ?
            """ + scope + " ORDER BY l.NgayChup DESC, l.GioBatDau DESC, l.MaLich DESC",
                           customer_id, *params)
            bookings = [tuple(row) for row in cursor.fetchall()]
            cursor.execute("SELECT COL_LENGTH('dbo.ALBUM', 'MaAnhBia')")
            priority = ("CASE WHEN i.MaAnh=a.MaAnhBia THEN 0 ELSE 1 END, "
                        if cursor.fetchone()[0] is not None else "")
            cursor.execute("""
                SELECT a.TenAlbum, CASE WHEN a.TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END, l.NgayChup, a.MaAlbum,
                       (SELECT COUNT(*) FROM dbo.HINH_ANH i WHERE i.MaAlbum=a.MaAlbum),
                       (SELECT TOP (1) i.DuongDan FROM dbo.HINH_ANH i
                        WHERE i.MaAlbum=a.MaAlbum ORDER BY """ + priority + """i.MaAnh)
                FROM dbo.LICH_CHUP AS l JOIN dbo.ALBUM AS a ON a.MaLich = l.MaLich
                WHERE l.MaKH = ?
            """ + scope + " ORDER BY l.NgayChup DESC, a.NgayTao DESC, a.MaAlbum DESC",
                           customer_id, *params)
            albums = [tuple(row) if allows(account,"photos") else (*row[:5],None) for row in cursor.fetchall()]
            contracts = []
            if account.get("Quyen") == "Admin":
                cursor.execute("""
                    SELECT h.SoHopDong, h.TrangThai, h.TongTien, COALESCE(p.Paid, 0)
                    FROM dbo.HOP_DONG AS h
                    OUTER APPLY (SELECT SUM(t.SoTien) AS Paid FROM dbo.THANH_TOAN AS t
                                 WHERE t.MaHD = h.MaHD) AS p
                    WHERE h.MaKH = ? ORDER BY h.NgayKy DESC, h.MaHD DESC
                """, customer_id)
                contracts = [tuple(row) for row in cursor.fetchall()]
        return bookings, albums, contracts

    @staticmethod
    def xoa_ho_so_an_toan(account, customer_id):
        if account.get("Quyen") != "Admin":
            return False, "Chỉ quản trị viên có quyền xóa khách hàng."
        try:
            with _cursor() as cursor:
                require_admin(cursor,account)
                cursor.execute("""
                    DELETE FROM dbo.KHACH_HANG WHERE MaKH = ?
                    AND NOT EXISTS (SELECT 1 FROM dbo.LICH_CHUP WHERE MaKH = ?)
                    AND NOT EXISTS (SELECT 1 FROM dbo.HOP_DONG WHERE MaKH = ?)
                """, customer_id, customer_id, customer_id)
                if cursor.rowcount != 1:
                    return False, "Hồ sơ đã có dữ liệu liên kết hoặc đã được xóa."
                cursor.connection.commit()
        except (pyodbc.Error, ConnectionError, RuntimeError, PermissionError):
            return False, "Chưa xóa được hồ sơ. Kiểm tra kết nối hoặc dữ liệu liên kết."
        return True, ""


def _lich_cua_nhan_vien(account):
    if allows(account,"all_schedules"):
        return "", ()
    return (" AND EXISTS (SELECT 1 FROM dbo.PHAN_CONG AS p "
            "WHERE p.MaLich = l.MaLich AND p.MaNV = ?) ", (account.get("MaNV"),))


@contextmanager
def _cursor():
    connection = ket_noi_sql()
    if connection is None:
        raise ConnectionError("SQL Server")
    with closing(connection), closing(connection.cursor()) as cursor:
        yield cursor

def save_customer(account, key, name, phone, email, address, note):
    with _cursor() as cursor:
        require(cursor,account,"customers")
        if not name.strip():
            raise ValueError("Nhập tên khách hàng.")
        values = (name.strip(),phone or None,email or None,address or None,note or None)
        if key is None:
            cursor.execute("INSERT dbo.KHACH_HANG(HoTen,SDT,Email,DiaChi,GhiChu) VALUES (?,?,?,?,?)", *values)
        else:
            cursor.execute("UPDATE dbo.KHACH_HANG SET HoTen=?,SDT=?,Email=?,DiaChi=?,GhiChu=? WHERE MaKH=?", *values,key)
            if cursor.rowcount!=1:
                raise ValueError("Không tìm thấy khách hàng.")
        cursor.connection.commit()
