import json

from xu_ly.nhan_su import session
from xu_ly.phan_quyen import require, require_album

METHOD = "TriQuang photo analysis v1"


def list_photos(account, album):
    admin = account.get("Quyen") == "Admin"
    scope = "" if admin else """AND EXISTS (
        SELECT 1 FROM dbo.PHAN_CONG p WHERE p.MaLich=a.MaLich AND p.MaNV=?)"""
    with session() as (_, cursor):
        require_album(cursor,account,album,"analysis")
        cursor.execute("""
            SELECT i.MaAnh, i.TenAnh, i.DuongDan, analysis.GhiChu
            FROM dbo.HINH_ANH i JOIN dbo.ALBUM a ON a.MaAlbum=i.MaAlbum
            OUTER APPLY (
                SELECT TOP(1) GhiChu FROM dbo.PHAN_TICH_AI
                WHERE MaAnh=i.MaAnh AND PhuongPhap=?
                ORDER BY MaPhanTich DESC
            ) analysis
            WHERE i.MaAlbum=?
        """ + scope + " ORDER BY i.MaAnh", METHOD, album, *(() if admin else (account.get("MaNV"),)))
        return [tuple(row) for row in cursor.fetchall()]


def save_results(account, album, rows):
    if not rows:
        return
    with session() as (connection, cursor):
        require_album(cursor,account,album,"analysis")
        cursor.execute("SELECT MaAnh FROM dbo.HINH_ANH WHERE MaAlbum=?", album)
        known = {row[0] for row in cursor.fetchall()}
        cursor.executemany("""
            INSERT INTO dbo.PHAN_TICH_AI
                (MaAnh, DiemDoNet, DiemAnhSang, DiemChatLuong, KetQuaDoNet, KetQuaAnhSang, PhuongPhap, GhiChu, LaAnhTrung)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [(key, r["sharp"], r["light"], r["quality_score"], r["focus"], r["lighting"], METHOD,
               json.dumps(r, ensure_ascii=False), bool(r.get("exact_group"))) for key, r in rows if key in known])
        connection.commit()


def library_results(account):
    """Latest AI result for each photo, scoped like the album library."""
    admin = account.get("Quyen") == "Admin"
    scope = "" if admin else """WHERE EXISTS (
        SELECT 1 FROM dbo.PHAN_CONG p WHERE p.MaLich=a.MaLich AND p.MaNV=?)"""
    with session() as (_, cursor):
        require(cursor,account,"analysis")
        cursor.execute("""
            SELECT a.MaAlbum, analysis.GhiChu
            FROM dbo.HINH_ANH i JOIN dbo.ALBUM a ON a.MaAlbum=i.MaAlbum
            OUTER APPLY (
                SELECT TOP(1) GhiChu FROM dbo.PHAN_TICH_AI
                WHERE MaAnh=i.MaAnh AND PhuongPhap=?
                ORDER BY MaPhanTich DESC
            ) analysis
        """ + scope, METHOD, *(() if admin else (account.get("MaNV"),)))
        return [tuple(row) for row in cursor.fetchall()]
