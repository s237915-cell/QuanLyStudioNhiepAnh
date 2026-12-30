from datetime import date
from xu_ly.nhan_su import session, require_admin, role_label

from xu_ly.phan_quyen import require

TASK_STATES = ("Chưa bắt đầu", "Đang thực hiện", "Chờ xác nhận", "Hoàn thành", "Đã hủy")
PRIORITIES = ("Thấp", "Bình thường", "Cao", "Khẩn cấp")


def employees(actor):
    with session() as (_, cur):
        require_admin(cur, actor)
        cur.execute("SELECT MaNV, HoTen, COALESCE(ChucVu,N'') FROM dbo.NHAN_VIEN WHERE TrangThai IN (N'Đang làm',N'Đang làm việc') ORDER BY HoTen")
        return [(key,name,role_label(role)) for key,name,role in cur.fetchall()]


def tasks(actor, state=None):
    with session() as (_, cur):
        require(cur,actor,"tasks")
        if actor.get('Quyen') == 'Admin':
            sql = """SELECT t.MaCV,t.TieuDe,t.MoTa,n.HoTen,t.HanHoanThanh,t.MucUuTien,t.TrangThai,t.NgayTao,t.MaNV
                     FROM dbo.CONG_VIEC t LEFT JOIN dbo.NHAN_VIEN n ON n.MaNV=t.MaNV"""
            args=[]
        else:
            if not actor.get('MaNV'):
                return []
            sql = """SELECT t.MaCV,t.TieuDe,t.MoTa,n.HoTen,t.HanHoanThanh,t.MucUuTien,t.TrangThai,t.NgayTao,t.MaNV
                     FROM dbo.CONG_VIEC t LEFT JOIN dbo.NHAN_VIEN n ON n.MaNV=t.MaNV WHERE t.MaNV=?"""
            args=[actor['MaNV']]
        if state and state != 'Tất cả':
            sql += " AND " if ' WHERE ' in sql else " WHERE "
            sql += "t.TrangThai=?"; args.append(state)
        sql += " ORDER BY CASE t.MucUuTien WHEN N'Khẩn cấp' THEN 0 WHEN N'Cao' THEN 1 WHEN N'Bình thường' THEN 2 ELSE 3 END, t.HanHoanThanh, t.MaCV DESC"
        cur.execute(sql,args)
        return [tuple(r) for r in cur.fetchall()]


def create_task(actor, title, description, employee_id, due, priority):
    if actor.get('Quyen') != 'Admin': raise PermissionError('Chỉ Admin được giao công việc.')
    title=title.strip()
    if not title: raise ValueError('Vui lòng nhập tên công việc.')
    if priority not in PRIORITIES: raise ValueError('Mức ưu tiên không hợp lệ.')
    with session() as (conn,cur):
        require_admin(cur,actor)
        if employee_id is not None:
            cur.execute("SELECT 1 FROM dbo.NHAN_VIEN WHERE MaNV=? AND TrangThai IN (N'Đang làm',N'Đang làm việc')",employee_id)
            if not cur.fetchone(): raise ValueError('Nhân viên không còn hoạt động.')
        cur.execute("INSERT dbo.CONG_VIEC(TieuDe,MoTa,MaNV,HanHoanThanh,MucUuTien,TrangThai,MaTKTao) VALUES(?,?,?,?,?,N'Chưa bắt đầu',?)",
                    title,description.strip() or None,employee_id,due,priority,actor['MaTK'])
        conn.commit()


def update_state(actor, task_id, state):
    if state not in TASK_STATES: raise ValueError('Trạng thái không hợp lệ.')
    with session() as (conn,cur):
        require(cur,actor,"tasks")
        if actor.get('Quyen') == 'Admin':
            require_admin(cur,actor)
            cur.execute("UPDATE dbo.CONG_VIEC SET TrangThai=?,NgayCapNhat=SYSDATETIME() WHERE MaCV=?",state,task_id)
        else:
            if not actor.get('MaNV') or state=='Đã hủy': raise PermissionError('Chỉ Admin được hủy công việc.')
            cur.execute("UPDATE dbo.CONG_VIEC SET TrangThai=?,NgayCapNhat=SYSDATETIME() WHERE MaCV=? AND MaNV=? AND TrangThai<>N'Đã hủy'",state,task_id,actor['MaNV'])
        if cur.rowcount != 1: raise ValueError('Không tìm thấy công việc hoặc bạn không được phép cập nhật.')
        conn.commit()


def delete_task(actor, task_id):
    with session() as (conn,cur):
        require_admin(cur,actor)
        cur.execute("DELETE dbo.CONG_VIEC WHERE MaCV=?",task_id)
        if cur.rowcount != 1: raise ValueError('Công việc không còn tồn tại.')
        conn.commit()
