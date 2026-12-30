from datetime import timedelta
import json
import math
from xu_ly.phan_tich_anh_dao import METHOD

from xu_ly.nhan_su import require_admin, session


def load_report(actor, start, end):
    if end < start:
        raise ValueError("Ngày kết thúc phải từ ngày bắt đầu trở đi.")
    stop = end + timedelta(days=1)
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT CONVERT(date, NgayThanhToan), SUM(SoTien)
            FROM dbo.THANH_TOAN WHERE NgayThanhToan>=? AND NgayThanhToan<?
            GROUP BY CONVERT(date, NgayThanhToan)
        """, start, stop)
        revenues = dict(tuple(row) for row in cursor.fetchall())
        cursor.execute("SELECT OBJECT_ID(N'dbo.CHI_PHI', N'U')")
        has_expenses = cursor.fetchone()[0] is not None
        expenses = {}
        if has_expenses:
            cursor.execute("""
                SELECT CONVERT(date, NgayChi), SUM(SoTien)
                FROM dbo.CHI_PHI WHERE NgayChi>=? AND NgayChi<?
                GROUP BY CONVERT(date, NgayChi)
            """, start, stop)
            expenses = dict(tuple(row) for row in cursor.fetchall())

        cash = []
        for day in sorted(revenues.keys() | expenses.keys()):
            revenue, expense = revenues.get(day, 0), expenses.get(day, 0)
            cash.append((day, revenue, expense if has_expenses else None,
                         revenue - expense if has_expenses else None))
        cursor.execute("""
            SELECT g.TenGoi, COUNT(*)
            FROM dbo.LICH_CHUP l JOIN dbo.GOI_CHUP g ON l.MaGoi=g.MaGoi
            WHERE l.NgayChup>=? AND l.NgayChup<?
              AND COALESCE(l.TrangThai,N'') NOT IN (N'Đã hủy',N'Đã huỷ',N'Hủy',N'Huỷ')
            GROUP BY g.MaGoi, g.TenGoi ORDER BY COUNT(*) DESC, g.TenGoi
        """, start, stop)
        packages = [tuple(row) for row in cursor.fetchall()]
        cursor.execute("""
            SELECT n.HoTen, COUNT(DISTINCT p.MaLich)
            FROM dbo.PHAN_CONG p JOIN dbo.NHAN_VIEN n ON n.MaNV=p.MaNV
            JOIN dbo.LICH_CHUP l ON l.MaLich=p.MaLich
            WHERE l.NgayChup>=? AND l.NgayChup<?
              AND COALESCE(l.TrangThai,N'') NOT IN (N'Đã hủy',N'Đã huỷ',N'Hủy',N'Huỷ')
            GROUP BY n.MaNV, n.HoTen ORDER BY COUNT(DISTINCT p.MaLich) DESC,n.HoTen
        """, start, stop)
        staff = [tuple(row) for row in cursor.fetchall()]
        cursor.execute("""
            SELECT COALESCE(NULLIF(TrangThai,N''),N'Chưa cập nhật'),COUNT(*)
            FROM dbo.LICH_CHUP WHERE NgayChup>=? AND NgayChup<?
            GROUP BY COALESCE(NULLIF(TrangThai,N''),N'Chưa cập nhật') ORDER BY COUNT(*) DESC
        """, start, stop)
        schedules = [tuple(row) for row in cursor.fetchall()]
        cursor.execute("""
            SELECT CASE WHEN TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END,COUNT(*)
            FROM dbo.ALBUM WHERE NgayTao>=? AND NgayTao<?
            GROUP BY CASE WHEN TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END
        """, start, stop)
        counts=dict(tuple(row) for row in cursor.fetchall())
        albums=[(name,counts.get(name,0)) for name in ("Đã bàn giao","Chưa bàn giao")]
        cursor.execute("""
            SELECT analysis.GhiChu
            FROM dbo.HINH_ANH i JOIN dbo.ALBUM a ON a.MaAlbum=i.MaAlbum
            OUTER APPLY (
                SELECT TOP(1) GhiChu FROM dbo.PHAN_TICH_AI
                WHERE MaAnh=i.MaAnh AND PhuongPhap=? ORDER BY MaPhanTich DESC
            ) analysis
            WHERE a.NgayTao>=? AND a.NgayTao<?
        """, METHOD, start, stop)
        ai_counts={"Đạt kỹ thuật":0,"Cần kiểm tra":0,"Chưa phân tích":0}
        for (raw,) in cursor:
            ai_counts[technical_status(raw)] += 1
        return (cash, packages, staff, schedules, albums, list(ai_counts.items())), sum(revenues.values()), (
            sum(expenses.values()) if has_expenses else None
        )


def technical_status(raw):
    try:
        result=json.loads(raw) if raw else {}
        if not isinstance(result,dict) or not math.isfinite(float(result["quality_score"])):
            return "Chưa phân tích"
    except (ValueError,KeyError,TypeError,OverflowError):
        return "Chưa phân tích"
    flagged=(result.get("focus")=="Nghi mờ"
             or result.get("dark",result.get("lighting")=="Nghi quá tối")
             or result.get("blown",result.get("lighting")=="Nghi cháy sáng")
             or result.get("eye_status")=="closed" or result.get("screening_error"))
    return "Cần kiểm tra" if flagged else "Đạt kỹ thuật"
