"""Public booking requests, independent of the real booking calendar."""
import re
from datetime import datetime, timedelta, timezone
from uuid import UUID
from xu_ly.nhan_su import session, require_admin, CARE, ACTIVE, skills
from xu_ly import lich_dieu_phoi as bookings

PENDING="Chờ xử lý"
CONTACTED="Đã liên hệ"
CONVERTED="Đã tạo lịch"
DECLINED="Đã từ chối"
STATES=(PENDING,CONTACTED,CONVERTED,DECLINED)

def today():
    return datetime.now(timezone(timedelta(hours=7))).date()

def phone_number(value):
    value=re.sub(r"[\s().-]","",value)
    if value.startswith("+84"):value="0"+value[3:]
    if not re.fullmatch(r"0[0-9]{9,10}",value):
        raise ValueError("Nhập số điện thoại Việt Nam hợp lệ (10–11 chữ số).")
    return value

def clean(value,maximum,required=False):
    value=value.strip()
    if (required and not value) or len(value.encode("utf-16-le"))>maximum*2:
        raise ValueError(f"Kiểm tra nội dung (tối đa {maximum} ký tự).")
    return value

def installed(cursor):
    cursor.execute("SELECT OBJECT_ID(N'dbo.YEU_CAU_DAT_LICH',N'U')")
    if cursor.fetchone()[0] is None:
        raise ValueError("Chức năng nhận yêu cầu chưa được cài đặt. Liên hệ Admin chạy CapNhat_V10.sql.")

def require_reviewer(cursor,actor):
    from xu_ly.phan_quyen import require
    require(cursor,actor,"requests")

def can_review(actor):
    with session() as (_,cursor):
        try:require_reviewer(cursor,actor)
        except PermissionError:return False
        return True

def submit(token,name,phone,package,day,start,place,note):
    if not name.strip():raise ValueError("Vui lòng nhập họ và tên.")
    if not place.strip():raise ValueError("Vui lòng nhập địa điểm chụp.")
    name=clean(name,100,True);phone=phone_number(phone)
    place=clean(place,255,True);note=clean(note,500)
    if day<today():raise ValueError("Ngày chụp không được là ngày đã qua.")
    if package is None:raise ValueError("Chọn gói chụp.")
    token=str(UUID(str(token)))
    with session() as (conn,cursor):
        installed(cursor)
        cursor.execute("SELECT MaYeuCau FROM dbo.YEU_CAU_DAT_LICH WITH (UPDLOCK,HOLDLOCK) WHERE MaGui=CAST(? AS uniqueidentifier)",token)
        known=cursor.fetchone()
        if known:return known[0]
        cursor.execute("""
            INSERT INTO dbo.YEU_CAU_DAT_LICH(MaGui,HoTen,SDT,MaGoi,TenGoi,NgayChup,GioBatDau,DiaDiem,GhiChu)
            OUTPUT INSERTED.MaYeuCau
            SELECT CAST(? AS uniqueidentifier),?,?,g.MaGoi,g.TenGoi,?,CAST(? AS time),?,?
            FROM dbo.GOI_CHUP g WITH (UPDLOCK,HOLDLOCK)
            JOIN dbo.DICH_VU d WITH (UPDLOCK,HOLDLOCK) ON d.MaDV=g.MaDV
            WHERE g.MaGoi=? AND g.TrangThai=1 AND d.TrangThai=1
        """,token,name,phone,day,start.isoformat(),place,note,package)
        row=cursor.fetchone()
        if not row:raise ValueError("Gói chụp hiện không còn hoạt động. Vui lòng chọn gói khác.")
        conn.commit()
        return row[0]

def request_counts(actor):
    """Return (new, contacted), or None if actor cannot view the inbox."""
    with session() as (_,cursor):
        try:require_reviewer(cursor,actor)
        except PermissionError:
            if actor.get("Quyen")=="Admin":raise
            return None
        installed(cursor)
        cursor.execute("""
            SELECT COUNT(CASE WHEN TrangThai=? THEN 1 END),
                   COUNT(CASE WHEN TrangThai=? THEN 1 END)
            FROM dbo.YEU_CAU_DAT_LICH WHERE TrangThai IN (?,?)
        """,PENDING,CONTACTED,PENDING,CONTACTED)
        return tuple(cursor.fetchone())


def list_requests(actor):
    with session() as (_,cursor):
        require_reviewer(cursor,actor);installed(cursor)
        cursor.execute("""
            SELECT MaYeuCau,HoTen,SDT,MaGoi,TenGoi,NgayChup,GioBatDau,DiaDiem,GhiChu,TrangThai,NgayGui,MaLich,LyDo
            FROM dbo.YEU_CAU_DAT_LICH ORDER BY CASE TrangThai WHEN N'Chờ xử lý' THEN 0 WHEN N'Đã liên hệ' THEN 1 ELSE 2 END,NgayGui DESC,MaYeuCau DESC
        """)
        return [tuple(row) for row in cursor.fetchall()]

def mark(actor,key,status,reason=""):
    if status not in (CONTACTED,DECLINED):raise ValueError("Trạng thái không hợp lệ.")
    reason=clean(reason,500,status==DECLINED)
    with session() as (conn,cursor):
        require_reviewer(cursor,actor);installed(cursor)
        cursor.execute("""
            UPDATE dbo.YEU_CAU_DAT_LICH SET TrangThai=?,MaNguoiXuLy=?,LyDo=?
            WHERE MaYeuCau=? AND TrangThai IN(N'Chờ xử lý',N'Đã liên hệ')
        """,status,actor["MaTK"],reason or None,key)
        if cursor.rowcount!=1:raise ValueError("Yêu cầu đã được xử lý. Làm mới danh sách.")
        conn.commit()

PHONE_SQL="REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(SDT,' ',''),'-',''),'.',''),'(',''),')','')"

def customer_matches(actor,phone):
    phone=phone_number(phone)
    with session() as (_,cursor):
        require_admin(cursor,actor)
        cursor.execute("SELECT MaKH,HoTen FROM dbo.KHACH_HANG WHERE "+PHONE_SQL+" IN (?,?) ORDER BY HoTen,MaKH",phone,"+84"+phone[1:])
        return [tuple(row) for row in cursor.fetchall()]

def convert(actor,key,customer,day,start,end,place,note):
    if day<today() or end<=start:raise ValueError("Kiểm tra ngày và giờ chụp.")
    place=clean(place,255,True);note=clean(note,500)
    with session() as (conn,cursor):
        require_admin(cursor,actor);installed(cursor)
        cursor.execute("""
            SELECT HoTen,SDT,MaGoi,TrangThai FROM dbo.YEU_CAU_DAT_LICH WITH (UPDLOCK,HOLDLOCK) WHERE MaYeuCau=?
        """,key)
        request=cursor.fetchone()
        if not request or request[3] not in (PENDING,CONTACTED):raise ValueError("Yêu cầu đã được xử lý.")
        name,phone,package,_=request
        cursor.execute("SELECT MaKH FROM dbo.KHACH_HANG WITH (UPDLOCK,HOLDLOCK) WHERE "+PHONE_SQL+" IN (?,?)",phone,"+84"+phone[1:])
        matches={r[0] for r in cursor.fetchall()}
        if customer is None:
            if matches:raise ValueError("Số điện thoại đã có hồ sơ. Chọn hồ sơ khách phù hợp.")
            cursor.execute("INSERT INTO dbo.KHACH_HANG(HoTen,SDT) OUTPUT INSERTED.MaKH VALUES (?,?)",name,phone)
            customer=cursor.fetchone()[0]
        elif customer not in matches:raise ValueError("Khách hàng không khớp số điện thoại yêu cầu.")
        cursor.execute("""
            INSERT INTO dbo.LICH_CHUP (MaKH,MaGoi,NgayChup,GioBatDau,GioKetThuc,DiaDiem,GhiChu,TrangThai)
            OUTPUT INSERTED.MaLich
            SELECT ?,g.MaGoi,?,CAST(? AS time),CAST(? AS time),?,?,N'Chờ xác nhận'
            FROM dbo.GOI_CHUP g WITH (UPDLOCK,HOLDLOCK)
            JOIN dbo.DICH_VU d WITH (UPDLOCK,HOLDLOCK) ON d.MaDV=g.MaDV
            WHERE g.MaGoi=? AND g.TrangThai=1 AND d.TrangThai=1
        """,customer,day,start.isoformat(),end.isoformat(),place,note,package)
        result=cursor.fetchone()
        if result is None:raise ValueError("Gói chụp đã tạm dừng. Không tạo lịch.")
        booking=result[0]
        cursor.execute("UPDATE dbo.YEU_CAU_DAT_LICH SET TrangThai=?,MaLich=?,MaNguoiXuLy=?,LyDo=NULL WHERE MaYeuCau=?",CONVERTED,booking,actor["MaTK"],key)
        bookings.log(cursor,actor,booking,"Tạo lịch từ yêu cầu",f"Yêu cầu #{key}")
        conn.commit()
        return booking
