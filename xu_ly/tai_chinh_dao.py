"""One cash ledger, backed by existing THANH_TOAN and CHI_PHI tables."""
from datetime import timedelta
from decimal import Decimal
from xu_ly.nhan_su import require_admin, session


def period_bounds(start, end):
    if end < start:
        raise ValueError("Ngày kết thúc phải từ ngày bắt đầu trở đi.")
    return start, end + timedelta(days=1)


def load_ledger(actor, start, end):
    start, stop = period_bounds(start, end)
    with session() as (_, cursor):
        require_admin(cursor, actor)
        cursor.execute("""
            SELECT t.MaTT, CONVERT(date,t.NgayThanhToan),
                   COALESCE(k.HoTen,N'Khách chưa xác định'), t.SoTien, t.PhuongThuc,
                   COALESCE(h.SoHopDong, CASE WHEN t.MaLich IS NOT NULL THEN CONCAT(N'Lịch #',t.MaLich) ELSE N'Thu trực tiếp' END),
                   t.GhiChu
            FROM dbo.THANH_TOAN t
            LEFT JOIN dbo.HOP_DONG h ON h.MaHD=t.MaHD
            LEFT JOIN dbo.KHACH_HANG k ON k.MaKH=COALESCE(h.MaKH,t.MaKH)
            WHERE t.NgayThanhToan>=? AND t.NgayThanhToan<?
            ORDER BY t.NgayThanhToan DESC,t.MaTT DESC
        """, start, stop)
        rows = []
        for key, day, customer, amount, method, reference, note in cursor.fetchall():
            category, sep, content = (note or "").partition(":")
            known = {"Tiền đặt cọc","Thanh toán còn lại","Phí dịch vụ phát sinh","Khoản thu khác"}
            if not sep or category not in known:
                category, content = "Khoản thu", note or ""
            rows.append(("Thu",key,day,category,customer,amount,method or "—",reference or "—",content.strip()))
        received = sum((r[5] for r in rows), Decimal(0))
        cursor.execute("SELECT OBJECT_ID(N'dbo.CHI_PHI',N'U')")
        has_expenses = cursor.fetchone()[0] is not None
        spent = None
        if has_expenses:
            cursor.execute("""
                SELECT c.MaChiPhi,c.NgayChi,c.DanhMuc,c.NoiDung,c.SoTien,c.PhuongThuc,n.HoTen
                FROM dbo.CHI_PHI c LEFT JOIN dbo.NHAN_VIEN n ON n.MaNV=c.MaNV
                WHERE c.NgayChi>=? AND c.NgayChi<?
                ORDER BY c.NgayChi DESC,c.MaChiPhi DESC
            """, start, stop)
            expenses = [("Chi",key,day,cat or "Khác",desc or "—",amount,method or "—",person or "—","")
                        for key,day,cat,desc,amount,method,person in cursor.fetchall()]
            spent = sum((r[5] for r in expenses), Decimal(0))
            rows.extend(expenses)
        # Current signed-contract balances deliberately independent of cash period.
        cursor.execute("""
            SELECT h.MaHD,h.SoHopDong,k.HoTen,g.TenGoi,h.TongTien,
                   COALESCE(p.Paid,0),h.MaLich
            FROM dbo.HOP_DONG h JOIN dbo.KHACH_HANG k ON k.MaKH=h.MaKH
            JOIN dbo.LICH_CHUP l ON l.MaLich=h.MaLich JOIN dbo.GOI_CHUP g ON g.MaGoi=l.MaGoi
            OUTER APPLY (SELECT SUM(t.SoTien) Paid FROM dbo.THANH_TOAN t WHERE t.MaHD=h.MaHD) p
            WHERE h.TrangThai=N'Đã ký' AND h.TongTien>COALESCE(p.Paid,0)
            ORDER BY h.MaHD DESC
        """)
        debts = [tuple(row) for row in cursor.fetchall()]
        rows.sort(key=lambda row:(row[2],row[1],row[0]),reverse=True)
        return {"rows":rows,"debts":debts,"received":received,"spent":spent}


def add_expense(actor, day, category, content, amount, method):
    if not isinstance(amount, Decimal) or not amount.is_finite() or not 0 < amount < Decimal("10000000000000000") or amount.as_tuple().exponent < -2:
        raise ValueError("Số tiền chi phải lớn hơn 0, tối đa hai chữ số thập phân.")
    if not category.strip() or len(category)>80 or len(content)>500 or not method or len(method)>50:
        raise ValueError("Kiểm tra danh mục, nội dung và phương thức.")
    with session() as (conn,cursor):
        require_admin(cursor,actor)
        cursor.execute("""
            INSERT INTO dbo.CHI_PHI(NgayChi,DanhMuc,NoiDung,SoTien,PhuongThuc,MaNV)
            SELECT ?,?,?,?,?,MaNV FROM dbo.TAI_KHOAN WHERE MaTK=?
        """,day,category,content,amount,method,actor["MaTK"])
        if cursor.rowcount != 1:
            raise ValueError("Không ghi nhận được khoản chi.")
        conn.commit()


def delete_expense(actor, key):
    with session() as (conn,cursor):
        require_admin(cursor,actor)
        cursor.execute("DELETE FROM dbo.CHI_PHI WHERE MaChiPhi=?",key)
        if cursor.rowcount != 1:
            raise ValueError("Không tìm thấy khoản chi.")
        conn.commit()


# V13: sửa/hủy giao dịch nhập sai. Nhật ký và thay đổi nằm trong cùng transaction.
import json

PAYMENT_CATEGORIES = ("Tiền đặt cọc", "Thanh toán còn lại", "Phí dịch vụ phát sinh", "Khoản thu khác")
EXPENSE_CATEGORIES = ("Nhân sự", "Thuê địa điểm", "In ấn / Album", "Thiết bị", "Trang phục / Đạo cụ", "Marketing", "Vận hành", "Khác")
METHODS = ("Tiền mặt", "Chuyển khoản", "Thẻ", "Khác")


def transaction_snapshot(cursor, kind, key, lock=False):
    hint = " WITH (UPDLOCK, HOLDLOCK)" if lock else ""
    if kind == "Thu":
        cursor.execute("SELECT MaHD, MaKH, MaLich, NgayThanhToan, SoTien, PhuongThuc, GhiChu, MaNV FROM dbo.THANH_TOAN" + hint + " WHERE MaTT=?", key)
    elif kind == "Chi":
        cursor.execute("SELECT NgayChi, DanhMuc, NoiDung, SoTien, PhuongThuc, MaNV FROM dbo.CHI_PHI" + hint + " WHERE MaChiPhi=?", key)
    else:
        raise ValueError("Loại giao dịch không hợp lệ.")
    row = cursor.fetchone()
    if not row:
        raise ValueError("Giao dịch không còn tồn tại. Hãy làm mới.")
    return tuple(row)


def get_transaction(actor, kind, key):
    with session() as (_, cursor):
        require_admin(cursor, actor)
        return transaction_snapshot(cursor, kind, key)


def change_transaction(actor, kind, key, original, reason, *, amount=None, method=None, category=None, content=None):
    """amount=None means void an erroneous entry, never a customer refund."""
    reason = reason.strip()
    if not reason or len(reason)>500:
        raise ValueError("Nhập lý do chỉnh sửa/hủy (tối đa 500 ký tự).")
    if kind not in ("Thu", "Chi"):
        raise ValueError("Loại giao dịch không hợp lệ.")
    if amount is not None:
        if not isinstance(amount, Decimal) or not amount.is_finite() or not 0 < amount < Decimal("10000000000000000") or amount.as_tuple().exponent < -2:
            raise ValueError("Số tiền phải lớn hơn 0, tối đa 2 chữ số thập phân.")
        if method not in METHODS or not isinstance(content,str):
            raise ValueError("Kiểm tra phương thức và ghi chú.")
        if kind=="Thu" and (category not in PAYMENT_CATEGORIES or len(f"{category}: {content}")>255):
            raise ValueError("Kiểm tra loại khoản thu và độ dài ghi chú.")
        if kind=="Chi" and (category not in EXPENSE_CATEGORIES or len(content)>500):
            raise ValueError("Kiểm tra danh mục và nội dung.")
    with session() as (conn,cursor):
        require_admin(cursor,actor)
        if kind=="Thu" and original[0] is not None:
            # Cùng thứ tự khóa với record_payment/save_contract.
            from xu_ly.ho_so_studio import locked_balance
            total,status,paid=locked_balance(cursor,original[0])
            if amount is not None and (status!="Đã ký" or paid-original[4]+amount>total):
                raise ValueError("Số tiền chỉnh sửa vượt quá tổng hợp đồng hoặc hợp đồng chưa ký.")
        before=transaction_snapshot(cursor,kind,key,True)
        if before!=tuple(original):
            raise ValueError("Giao dịch đã được thay đổi. Hãy làm mới trước khi sửa.")
        if kind=="Thu":
            table="THANH_TOAN"; id_col="MaTT"
            fields=("MaHD","MaKH","MaLich","NgayThanhToan","SoTien","PhuongThuc","GhiChu","MaNV")
            after=None if amount is None else (*before[:4],amount,method,f"{category}: {content}".strip(),before[7])
        else:
            table="CHI_PHI";id_col="MaChiPhi"
            fields=("NgayChi","DanhMuc","NoiDung","SoTien","PhuongThuc","MaNV")
            after=None if amount is None else (before[0],category,content,amount,method,before[5])
        if after is None:
            cursor.execute(f"DELETE FROM dbo.{table} WHERE {id_col}=?",key)
        elif kind=="Thu":
            cursor.execute("UPDATE dbo.THANH_TOAN SET SoTien=?, PhuongThuc=?, GhiChu=? WHERE MaTT=?",*after[4:7],key)
        else:
            cursor.execute("UPDATE dbo.CHI_PHI SET DanhMuc=?, NoiDung=?, SoTien=?, PhuongThuc=? WHERE MaChiPhi=?",*after[1:5],key)
        if cursor.rowcount!=1:
            raise ValueError("Không thể cập nhật giao dịch.")
        description=json.dumps({"ly_do":reason,"truoc":dict(zip(fields,before)),"sau":None if after is None else dict(zip(fields,after))},ensure_ascii=False,default=str)
        cursor.execute("""INSERT INTO dbo.NHAT_KY_HOAT_DONG (MaTK,HanhDong,BangDuLieu,MaBanGhi,NoiDung)
                          VALUES (?,?,?,?,?)""",actor["MaTK"],("Hủy" if after is None else "Sửa")+" khoản "+kind.lower(),table,key,description)
        conn.commit()


def transaction_history(actor):
    with session() as (_,cursor):
        require_admin(cursor,actor)
        cursor.execute("""SELECT TOP (100) n.ThoiGian,n.HanhDong,n.BangDuLieu,n.MaBanGhi,
                          COALESCE(t.TenDangNhap,N'Hệ thống'),n.NoiDung
                          FROM dbo.NHAT_KY_HOAT_DONG n LEFT JOIN dbo.TAI_KHOAN t ON t.MaTK=n.MaTK
                          WHERE n.BangDuLieu IN (N'THANH_TOAN',N'CHI_PHI')
                          ORDER BY n.MaNK DESC""")
        return [tuple(row) for row in cursor.fetchall()]
