
from database.ket_noi import ket_noi_sql


class NhanVienDAO:

    @staticmethod
    def lay_danh_sach():
        conn = None
        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT MaNV, HoTen, GioiTinh, NgaySinh,
                       SDT, Email, DiaChi, ChucVu,
                       NgayVaoLam, TrangThai
                FROM dbo.NHAN_VIEN
                ORDER BY MaNV DESC
            """)

            return cursor.fetchall()

        except Exception as e:
            print("Loi lay danh sach nhan vien:", e)
            return []

        finally:
            if conn:
                conn.close()

    @staticmethod
    def tim_kiem(tu_khoa):
        conn = None
        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            tu_khoa = f"%{tu_khoa.strip()}%"

            cursor.execute("""
                SELECT MaNV, HoTen, GioiTinh, NgaySinh,
                       SDT, Email, DiaChi, ChucVu,
                       NgayVaoLam, TrangThai
                FROM dbo.NHAN_VIEN
                WHERE HoTen LIKE ?
                   OR SDT LIKE ?
                   OR Email LIKE ?
                   OR ChucVu LIKE ?
                ORDER BY MaNV DESC
            """, (tu_khoa, tu_khoa, tu_khoa, tu_khoa))

            return cursor.fetchall()

        except Exception as e:
            print("Loi tim kiem nhan vien:", e)
            return []

        finally:
            if conn:
                conn.close()

    @staticmethod
    def them_nhan_vien(
        ho_ten, gioi_tinh, ngay_sinh, sdt,
        email, dia_chi, chuc_vu, ngay_vao_lam, trang_thai, *, tra_ma=False
    ):
        conn = None
        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO dbo.NHAN_VIEN (
                    HoTen, GioiTinh, NgaySinh, SDT,
                    Email, DiaChi, ChucVu, NgayVaoLam, TrangThai
                )
                OUTPUT INSERTED.MaNV
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ho_ten, gioi_tinh, ngay_sinh, sdt,
                email, dia_chi, chuc_vu, ngay_vao_lam, trang_thai
            ))

            ma_nv = cursor.fetchone()[0]
            conn.commit()
            return (True, "", ma_nv) if tra_ma else (True, "Them nhan vien thanh cong!")

        except Exception as e:
            if conn:
                conn.rollback()
            return (False, str(e), None) if tra_ma else (False, str(e))

        finally:
            if conn:
                conn.close()

    @staticmethod
    def cap_nhat_nhan_vien(
        ma_nv, ho_ten, gioi_tinh, ngay_sinh, sdt,
        email, dia_chi, chuc_vu, ngay_vao_lam, trang_thai
    ):
        conn = None
        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE dbo.NHAN_VIEN
                SET HoTen = ?,
                    GioiTinh = ?,
                    NgaySinh = ?,
                    SDT = ?,
                    Email = ?,
                    DiaChi = ?,
                    ChucVu = ?,
                    NgayVaoLam = ?,
                    TrangThai = ?
                WHERE MaNV = ?
            """, (
                ho_ten, gioi_tinh, ngay_sinh, sdt,
                email, dia_chi, chuc_vu, ngay_vao_lam,
                trang_thai, ma_nv
            ))

            if cursor.rowcount == 0:
                conn.rollback()
                return False, "Khong tim thay nhan vien!"

            conn.commit()
            return True, "Cap nhat nhan vien thanh cong!"

        except Exception as e:
            if conn:
                conn.rollback()
            return False, str(e)

        finally:
            if conn:
                conn.close()

    @staticmethod
    def xoa_nhan_vien(ma_nv):
        conn = None
        try:
            conn = ket_noi_sql()
            cursor = conn.cursor()

            cursor.execute("""
                DELETE FROM dbo.NHAN_VIEN
                WHERE MaNV = ?
            """, (ma_nv,))

            if cursor.rowcount == 0:
                conn.rollback()
                return False, "Khong tim thay nhan vien!"

            conn.commit()
            return True, "Xoa nhan vien thanh cong!"

        except Exception as e:
            if conn:
                conn.rollback()
            return False, str(e)

        finally:
            if conn:
                conn.close()
