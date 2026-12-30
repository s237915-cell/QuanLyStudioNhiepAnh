"""V11 - quyền theo chức vụ, kiểm tra lại trên SQL ở lớp DAO."""
from xu_ly.nhan_su import PHOTO, VIDEO, POST, CARE, ACTIVE, skills

COMMON = frozenset(("dashboard", "profile", "schedule", "tasks"))
ROLE_PERMISSIONS = {
    PHOTO: {"equipment", "albums", "photos", "analysis"},
    VIDEO: {"equipment"},
    POST: {"albums", "photos", "analysis"},
    CARE: {"customers", "catalog", "contracts", "albums", "requests", "all_schedules"},
}
PAGES = {0:"dashboard",1:"customers",2:"profile",3:"schedule",4:"catalog",5:"catalog",
         6:"contracts",7:"finance",8:"albums",9:"analysis",10:"settings",11:"finance",
         12:"tasks",13:"equipment",14:"reports",15:"requests"}

def allows(actor, permission):
    if actor.get("Quyen") == "Admin":
        return True
    roles = skills(actor.get("ChucVu"))
    if actor.get("Quyen") != "NhanVien" or not actor.get("MaNV") or not roles:
        return False
    return permission in COMMON or any(permission in ROLE_PERMISSIONS[r] for r in roles)

def require(cursor, actor, permission):
    cursor.execute("""
        SELECT t.Quyen,t.MaNV,n.ChucVu,n.TrangThai
        FROM dbo.TAI_KHOAN t LEFT JOIN dbo.NHAN_VIEN n ON n.MaNV=t.MaNV
        WHERE t.MaTK=? AND t.TrangThai=1
    """, actor.get("MaTK"))
    row = cursor.fetchone()
    if not row or row[0] != actor.get("Quyen") or row[1] != actor.get("MaNV"):
        raise PermissionError("Tài khoản đã thay đổi. Vui lòng đăng nhập lại.")
    current = dict(Quyen=row[0], MaNV=row[1], ChucVu=row[2])
    if row[0] != "Admin" and (row[3] not in ACTIVE or skills(row[2]) != skills(actor.get("ChucVu"))):
        raise PermissionError("Chức vụ hoặc trạng thái nhân viên đã thay đổi. Hãy đăng nhập lại.")
    if not allows(current, permission):
        raise PermissionError("Bạn không có quyền sử dụng chức năng này.")
    return current

def require_album(cursor, actor, album, permission="photos"):
    current = require(cursor, actor, permission)
    if current["Quyen"] != "Admin":
        cursor.execute("""
            SELECT 1 FROM dbo.ALBUM a JOIN dbo.PHAN_CONG p ON p.MaLich=a.MaLich
            WHERE a.MaAlbum=? AND p.MaNV=?
        """, album, current["MaNV"])
        if not cursor.fetchone():
            raise PermissionError("Album không thuộc lịch được phân công.")
