
from database.ket_noi import ket_noi_sql


class LichChupDAO:

    @staticmethod
    def lay_danh_sach():
        """Lấy danh sách lịch chụp kèm tên khách hàng và gói chụp."""
        conn = None

        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            sql = """
                SELECT
                    LC.MaLich,
                    LC.MaKH,
                    KH.HoTen,
                    LC.MaGoi,
                    G.TenGoi,
                    LC.NgayChup,
                    LC.GioBatDau,
                    LC.GioKetThuc,
                    LC.DiaDiem,
                    LC.GhiChu,
                    LC.TrangThai
                FROM dbo.LICH_CHUP LC
                INNER JOIN dbo.KHACH_HANG KH
                    ON LC.MaKH = KH.MaKH
                INNER JOIN dbo.GOI_CHUP G
                    ON LC.MaGoi = G.MaGoi
                ORDER BY LC.NgayChup DESC, LC.GioBatDau DESC
            """

            cursor.execute(sql)
            return cursor.fetchall()

        except Exception as e:
            print("Loi lay danh sach lich chup:", e)
            return []

        finally:
            if conn:
                conn.close()

    @staticmethod
    def tim_kiem(tu_khoa):
        """Tìm theo khách hàng, gói chụp, địa điểm hoặc trạng thái."""
        conn = None

        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            tu_khoa = f"%{tu_khoa.strip()}%"

            sql = """
                SELECT
                    LC.MaLich,
                    LC.MaKH,
                    KH.HoTen,
                    LC.MaGoi,
                    G.TenGoi,
                    LC.NgayChup,
                    LC.GioBatDau,
                    LC.GioKetThuc,
                    LC.DiaDiem,
                    LC.GhiChu,
                    LC.TrangThai
                FROM dbo.LICH_CHUP LC
                INNER JOIN dbo.KHACH_HANG KH
                    ON LC.MaKH = KH.MaKH
                INNER JOIN dbo.GOI_CHUP G
                    ON LC.MaGoi = G.MaGoi
                WHERE
                    KH.HoTen LIKE ?
                    OR G.TenGoi LIKE ?
                    OR LC.DiaDiem LIKE ?
                    OR LC.TrangThai LIKE ?
                ORDER BY LC.NgayChup DESC, LC.GioBatDau DESC
            """

            cursor.execute(
                sql,
                (tu_khoa, tu_khoa, tu_khoa, tu_khoa)
            )

            return cursor.fetchall()

        except Exception as e:
            print("Loi tim kiem lich chup:", e)
            return []

        finally:
            if conn:
                conn.close()

    @staticmethod
    def them_lich_chup(
        ma_kh,
        ma_goi,
        ngay_chup,
        gio_bat_dau,
        gio_ket_thuc,
        dia_diem,
        ghi_chu,
        trang_thai
    ):
        """Thêm lịch chụp mới."""
        conn = None

        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            sql = """
                INSERT INTO dbo.LICH_CHUP (
                    MaKH,
                    MaGoi,
                    NgayChup,
                    GioBatDau,
                    GioKetThuc,
                    DiaDiem,
                    GhiChu,
                    TrangThai
                )
                SELECT ?, g.MaGoi, ?, ?, ?, ?, ?, ?
                FROM dbo.GOI_CHUP AS g WITH (UPDLOCK, HOLDLOCK)
                JOIN dbo.DICH_VU AS d WITH (UPDLOCK, HOLDLOCK) ON d.MaDV = g.MaDV
                WHERE g.MaGoi = ? AND g.TrangThai = 1 AND d.TrangThai = 1
            """

            cursor.execute(
                sql,
                (
                    ma_kh,
                    ngay_chup,
                    gio_bat_dau,
                    gio_ket_thuc,
                    dia_diem,
                    ghi_chu,
                    trang_thai,
                    ma_goi
                )
            )

            if cursor.rowcount != 1:
                conn.rollback()
                return False, "Gói chụp hiện không còn hoạt động."
            conn.commit()
            return True, "Them lich chup thanh cong!"

        except Exception as e:
            if conn:
                conn.rollback()

            return False, str(e)

        finally:
            if conn:
                conn.close()

    @staticmethod
    def cap_nhat_lich_chup(
        ma_lich,
        ma_kh,
        ma_goi,
        ngay_chup,
        gio_bat_dau,
        gio_ket_thuc,
        dia_diem,
        ghi_chu,
        trang_thai
    ):
        """Cập nhật thông tin lịch chụp."""
        conn = None

        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            sql = """
                UPDATE dbo.LICH_CHUP
                SET
                    MaKH = ?,
                    MaGoi = ?,
                    NgayChup = ?,
                    GioBatDau = ?,
                    GioKetThuc = ?,
                    DiaDiem = ?,
                    GhiChu = ?,
                    TrangThai = ?
                WHERE MaLich = ?
            """

            cursor.execute(
                sql,
                (
                    ma_kh,
                    ma_goi,
                    ngay_chup,
                    gio_bat_dau,
                    gio_ket_thuc,
                    dia_diem,
                    ghi_chu,
                    trang_thai,
                    ma_lich
                )
            )

            if cursor.rowcount == 0:
                conn.rollback()
                return False, "Khong tim thay lich chup can cap nhat!"

            conn.commit()
            return True, "Cap nhat lich chup thanh cong!"

        except Exception as e:
            if conn:
                conn.rollback()

            return False, str(e)

        finally:
            if conn:
                conn.close()

    @staticmethod
    def xoa_lich_chup(ma_lich):
        """Xóa lịch chụp."""
        conn = None

        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            cursor.execute(
                "DELETE FROM dbo.LICH_CHUP WHERE MaLich = ?",
                (ma_lich,)
            )

            if cursor.rowcount == 0:
                conn.rollback()
                return False, "Khong tim thay lich chup can xoa!"

            conn.commit()
            return True, "Xoa lich chup thanh cong!"

        except Exception as e:
            if conn:
                conn.rollback()

            return False, str(e)

        finally:
            if conn:
                conn.close()
