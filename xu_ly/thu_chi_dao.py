from contextlib import closing
from database.ket_noi import ket_noi_sql


class ThuChiDAO:
    @staticmethod
    def _connection():
        conn = ket_noi_sql()
        if conn is None:
            raise ConnectionError('Không kết nối được SQL Server.')
        return conn

    @classmethod
    def load(cls, tu_ngay, den_ngay):
        conn = cls._connection()
        try:
            with closing(conn.cursor()) as cur:
                cur.execute("""SELECT COALESCE(SUM(SoTien),0) FROM dbo.THANH_TOAN
                               WHERE NgayThanhToan >= ? AND NgayThanhToan < DATEADD(day,1,?)""", tu_ngay, den_ngay)
                doanh_thu = cur.fetchone()[0] or 0
                cur.execute("""SELECT COALESCE(SUM(SoTien),0) FROM dbo.CHI_PHI
                               WHERE NgayChi >= ? AND NgayChi < DATEADD(day,1,?)""", tu_ngay, den_ngay)
                chi_phi = cur.fetchone()[0] or 0
                cur.execute("""SELECT cp.MaChiPhi, cp.NgayChi, cp.DanhMuc, cp.NoiDung,
                                      cp.SoTien, cp.PhuongThuc, nv.HoTen
                               FROM dbo.CHI_PHI cp LEFT JOIN dbo.NHAN_VIEN nv ON nv.MaNV=cp.MaNV
                               WHERE cp.NgayChi >= ? AND cp.NgayChi < DATEADD(day,1,?)
                               ORDER BY cp.NgayChi DESC, cp.MaChiPhi DESC""", tu_ngay, den_ngay)
                rows = [tuple(r) for r in cur.fetchall()]
                cur.execute("""SELECT COALESCE(SUM(SoTien),0) FROM dbo.THANH_TOAN
                               WHERE NgayThanhToan >= ? AND NgayThanhToan < DATEADD(day,1,?)
                               AND MaHD IS NULL""", tu_ngay, den_ngay)
                thu_truc_tiep = cur.fetchone()[0] or 0
            return {'revenue': doanh_thu, 'expenses': chi_phi, 'profit': doanh_thu-chi_phi,
                    'direct': thu_truc_tiep, 'rows': rows}
        finally:
            conn.close()

    @classmethod
    def add_expense(cls, ngay, danh_muc, noi_dung, so_tien, phuong_thuc, ma_nv):
        conn = cls._connection()
        try:
            with closing(conn.cursor()) as cur:
                cur.execute("""INSERT INTO dbo.CHI_PHI (NgayChi,DanhMuc,NoiDung,SoTien,PhuongThuc,MaNV)
                               VALUES (?,?,?,?,?,?)""", ngay, danh_muc, noi_dung, so_tien, phuong_thuc, ma_nv)
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @classmethod
    def delete_expense(cls, expense_id):
        conn = cls._connection()
        try:
            with closing(conn.cursor()) as cur:
                cur.execute("DELETE dbo.CHI_PHI WHERE MaChiPhi=?", expense_id)
                if cur.rowcount != 1:
                    raise ValueError('Không tìm thấy khoản chi cần xóa.')
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
