"""Offline tests for the photo removal transaction, without SQL Server."""
import ast
import json
import unittest
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]

def load_function(cursor, conn, admin=True):
    @contextmanager
    def session():
        yield conn, cursor
    def require_admin(cursor, actor):
        if not admin:
            raise PermissionError("Admin only")
    tree = ast.parse((ROOT / "xu_ly/ho_so_studio.py").read_text())
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "delete_photos")
    ns = dict(session=session, require_admin=require_admin, json=json)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<dao>", "exec"), ns)
    return ns["delete_photos"]

class Cursor:
    def __init__(self, responses, rowcount=1):
        self.responses = iter(responses)
        self.calls = []
        self.rowcount = rowcount
    def execute(self, sql, *args):
        self.calls.append((" ".join(sql.split()), args))
        return self
    def fetchone(self):
        return next(self.responses)
    def fetchall(self):
        return next(self.responses)

class RemovalTests(unittest.TestCase):
    def test_remove_selected_only_and_preserve_ai_quality(self):
        c = Cursor([(3,), [(10,"a.jpg"),(11,"b.jpg"),(12,"c.jpg")], (1,),
                    [(9,)], [], (1,), [(70,json.dumps(dict(sharp=80,exact_group=1,exact_count=2)))]])
        conn = Mock()
        self.assertEqual(load_function(c,conn)({},3,["a.jpg","b.jpg"]),2)
        self.assertEqual([args for sql,args in c.calls if sql.startswith("DELETE FROM dbo.HINH_ANH")],
                         [(3,10),(3,11)])
        result = next(args for sql,args in c.calls if sql.startswith("UPDATE dbo.PHAN_TICH_AI"))
        self.assertEqual(json.loads(result[0]), {"sharp":80})
        self.assertIn(("DELETE FROM dbo.NHOM_ANH_TRUNG WHERE MaNhom=?",(9,)),c.calls)
        conn.commit.assert_called_once()
    def test_staff_denied(self):
        c, conn = Cursor([]), Mock()
        with self.assertRaises(PermissionError):
            load_function(c,conn,False)({},3,["a.jpg"])
        self.assertEqual(c.calls,[])
        conn.commit.assert_not_called()
    def test_missing_or_duplicate_path_does_not_delete(self):
        for records in ([(11,"b.jpg")],[(10,"a.jpg"),(11,"a.jpg")]):
            c, conn = Cursor([(3,),records]), Mock()
            with self.assertRaises(ValueError):
                load_function(c,conn)({},3,["a.jpg"])
            self.assertFalse(any(sql.startswith("DELETE") for sql,_ in c.calls))
            conn.commit.assert_not_called()
    def test_delete_failure_no_commit(self):
        c, conn = Cursor([(3,),[(10,"a.jpg")], (None,), []], rowcount=0), Mock()
        with self.assertRaises(ValueError):
            load_function(c,conn)({},3,["a.jpg"])
        conn.commit.assert_not_called()

if __name__ == "__main__":
    unittest.main()
