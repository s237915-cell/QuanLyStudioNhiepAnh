from contextlib import closing
from datetime import timedelta

from database.ket_noi import ket_noi_sql
from xu_ly.phan_quyen import allows, require
from xu_ly.nhan_su import require_admin


class DashboardDAO:
    @staticmethod
    def load(account, today):
        connection = ket_noi_sql()
        if connection is None:
            raise ConnectionError("SQL Server")
        admin = account["Quyen"] == "Admin"
        wide=allows(account,"all_schedules")
        scope = "" if wide else """
            AND EXISTS (SELECT 1 FROM dbo.PHAN_CONG AS pc
                        WHERE pc.MaLich = l.MaLich AND pc.MaNV = ?)
        """
        params = () if wide else (account.get("MaNV"),)
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        with closing(connection), closing(connection.cursor()) as cursor:
            require(cursor,account,"dashboard")
            cursor.execute("""
                SELECT l.MaLich, l.NgayChup, l.GioBatDau, k.HoTen, g.TenGoi,
                       COALESCE(l.TrangThai, N'Chưa cập nhật'), l.DiaDiem, l.GioKetThuc,
                       l.GhiChu, p.MaNV, nv.HoTen, COALESCE(p.VaiTro, nv.ChucVu)
                FROM dbo.LICH_CHUP AS l
                JOIN dbo.KHACH_HANG AS k ON k.MaKH = l.MaKH
                JOIN dbo.GOI_CHUP AS g ON g.MaGoi = l.MaGoi
                LEFT JOIN dbo.PHAN_CONG AS p ON p.MaLich = l.MaLich
                LEFT JOIN dbo.NHAN_VIEN AS nv ON nv.MaNV = p.MaNV
                WHERE (l.NgayChup BETWEEN ? AND ? OR
                       (l.NgayChup >= ? AND COALESCE(l.TrangThai, N'') NOT IN
                          (N'Đã hủy', N'Đã huỷ', N'Hủy', N'Huỷ', N'Hoàn thành',
                           N'Đã hoàn thành', N'Đã chụp'))
                       OR l.TrangThai = N'Chờ xác nhận')
            """ + scope + " ORDER BY l.NgayChup, l.GioBatDau, l.MaLich, p.MaNV",
                           week_start, week_end, today, *params)
            schedules = {}
            for row in cursor.fetchall():
                schedule = schedules.setdefault(row[0], (tuple(row[:9]), {}))
                if row[9] is not None:
                    schedule[1][row[9]] = (row[10], row[11])

            cursor.execute("""
                SELECT a.MaAlbum, a.TenAlbum, CAST(N'Chưa bàn giao' AS nvarchar(30)), g.TenGoi, a.MaLich
                FROM dbo.ALBUM AS a
                JOIN dbo.LICH_CHUP AS l ON l.MaLich = a.MaLich
                JOIN dbo.GOI_CHUP AS g ON g.MaGoi = l.MaGoi
                WHERE COALESCE(a.TrangThai,N'') <> N'Đã bàn giao'
            """ + scope + " ORDER BY a.NgayTao DESC, a.MaAlbum DESC", *params)
            albums = [tuple(row) for row in cursor.fetchall()] if allows(account,"albums") else []

            cursor.execute("""
                SELECT TOP (100) n.ThoiGian, n.HanhDong, t.TenDangNhap
                FROM dbo.NHAT_KY_HOAT_DONG AS n
                LEFT JOIN dbo.TAI_KHOAN AS t ON t.MaTK = n.MaTK
            """ + ("" if admin else " WHERE n.MaTK = ?") +
                " ORDER BY n.ThoiGian DESC, n.MaNK DESC",
                *(() if admin else (account["MaTK"],)))
            activity = [tuple(row) for row in cursor.fetchall()]

            # Same task visibility as the Công việc module. Older databases
            # without the task table report unknown, rather than a false zero.
            overdue = None
            cursor.execute("SELECT OBJECT_ID(N'dbo.CONG_VIEC',N'U')")
            if cursor.fetchone()[0] is not None:
                cursor.execute("""
                    SELECT MaCV FROM dbo.CONG_VIEC
                    WHERE HanHoanThanh < ? AND TrangThai NOT IN (N'Hoàn thành',N'Đã hủy')
                """ + ("" if admin else " AND MaNV = ?"), today,
                    *(() if admin else (account.get("MaNV"),)))
                overdue = [row[0] for row in cursor.fetchall()]

            revenue = None
            if admin:
                month = today.replace(day=1)
                next_month = (month + timedelta(days=32)).replace(day=1)
                cursor.execute("""
                    SELECT COALESCE(SUM(SoTien), 0) FROM dbo.THANH_TOAN
                    WHERE NgayThanhToan >= ? AND NgayThanhToan < ?
                """, month, next_month)
                revenue = cursor.fetchone()[0]
        return {"schedules": list(schedules.values()), "albums": albums,
                "activity": activity, "revenue": revenue, "overdue": overdue}

    @staticmethod
    def confirm(account, schedule_id):
        if account["Quyen"] != "Admin":
            raise PermissionError("Admin")
        connection = ket_noi_sql()
        if connection is None:
            raise ConnectionError("SQL Server")
        with closing(connection), closing(connection.cursor()) as cursor:
            require_admin(cursor,account)
            cursor.execute("""
                UPDATE dbo.LICH_CHUP SET TrangThai = N'Đã xác nhận'
                WHERE MaLich = ? AND TrangThai = N'Chờ xác nhận'
            """, schedule_id)
            if cursor.rowcount != 1:
                return False
            cursor.execute("""
                INSERT INTO dbo.NHAT_KY_HOAT_DONG (MaTK, HanhDong, BangDuLieu, MaBanGhi)
                VALUES (?, N'Xác nhận lịch chụp', N'LICH_CHUP', ?)
            """, account["MaTK"], schedule_id)
            connection.commit()
            return True

    @staticmethod
    def booking_options():
        connection = ket_noi_sql()
        if connection is None:
            raise ConnectionError("SQL Server")
        with closing(connection), closing(connection.cursor()) as cursor:
            cursor.execute("SELECT MaKH, HoTen FROM dbo.KHACH_HANG ORDER BY HoTen, MaKH")
            customers = cursor.fetchall()
            cursor.execute("""
                SELECT g.MaGoi, g.TenGoi FROM dbo.GOI_CHUP AS g
                JOIN dbo.DICH_VU AS d ON d.MaDV = g.MaDV
                WHERE g.TrangThai = 1 AND d.TrangThai = 1
                ORDER BY g.TenGoi, g.MaGoi
            """)
            return customers, cursor.fetchall()
