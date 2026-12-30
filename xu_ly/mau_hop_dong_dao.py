import json
from xu_ly.nhan_su import require_admin, session
from xu_ly.phan_quyen import require


def load_template(actor):
    with session() as (_, cursor):
        require(cursor,actor,"contracts")
        cursor.execute("SELECT OBJECT_ID(N'dbo.CAU_HINH_HOP_DONG',N'U')")
        if cursor.fetchone()[0] is None:
            return {}
        cursor.execute("SELECT NoiDung FROM dbo.CAU_HINH_HOP_DONG WHERE Ma=1")
        row = cursor.fetchone()
        if row is None:
            return {}
        result = json.loads(row[0])
        if not isinstance(result, dict):
            raise ValueError("Mẫu hợp đồng không hợp lệ.")
        return result


def save_template(actor, values):
    serialized = json.dumps(values, ensure_ascii=False)
    if len(serialized) > 100000:
        raise ValueError("Mẫu hợp đồng quá dài.")
    with session() as (conn, cursor):
        require_admin(cursor, actor)
        cursor.execute("SELECT OBJECT_ID(N'dbo.CAU_HINH_HOP_DONG',N'U')")
        if cursor.fetchone()[0] is None:
            raise ValueError("Chạy database/CapNhat_V7.sql trước khi lưu mẫu.")
        cursor.execute("SELECT Ma FROM dbo.CAU_HINH_HOP_DONG WITH (UPDLOCK,HOLDLOCK) WHERE Ma=1")
        if cursor.fetchone():
            cursor.execute("UPDATE dbo.CAU_HINH_HOP_DONG SET NoiDung=? WHERE Ma=1", serialized)
        else:
            cursor.execute("INSERT INTO dbo.CAU_HINH_HOP_DONG (Ma,NoiDung) VALUES (1,?)", serialized)
        conn.commit()
