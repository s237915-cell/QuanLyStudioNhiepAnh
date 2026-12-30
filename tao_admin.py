
import hashlib
import secrets
import base64
import getpass

from database.ket_noi import ket_noi_sql


def ma_hoa_mat_khau(mat_khau):
    salt = secrets.token_urlsafe(16)

    hash_bytes = hashlib.pbkdf2_hmac(
        "sha256",
        mat_khau.encode("utf-8"),
        salt.encode("utf-8"),
        600000
    )

    hash_text = base64.urlsafe_b64encode(
        hash_bytes
    ).decode("utf-8").rstrip("=")

    return f"pbkdf2_sha256$600000${salt}${hash_text}"


def tao_tai_khoan_admin():
    print("===== TAO TAI KHOAN ADMIN =====")

    ten_dang_nhap = input("Nhap ten dang nhap: ").strip()

    if not ten_dang_nhap:
        print("Ten dang nhap khong duoc de trong!")
        return

    mat_khau = getpass.getpass("Nhap mat khau: ")
    xac_nhan = getpass.getpass("Xac nhan mat khau: ")

    if len(mat_khau) < 8:
        print("Mat khau phai co it nhat 8 ky tu!")
        return

    if mat_khau != xac_nhan:
        print("Mat khau xac nhan khong khop!")
        return

    mat_khau_hash = ma_hoa_mat_khau(mat_khau)

    connection = ket_noi_sql()

    if connection is None:
        print("Khong the ket noi SQL Server!")
        return

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM TAI_KHOAN
            WHERE TenDangNhap = ?
            """,
            ten_dang_nhap
        )

        if cursor.fetchone()[0] > 0:
            print("Ten dang nhap da ton tai!")
            return

        cursor.execute(
            """
            INSERT INTO TAI_KHOAN
                (TenDangNhap, MatKhauHash, Quyen, MaNV, TrangThai)
            VALUES (?, ?, ?, NULL, 1)
            """,
            ten_dang_nhap,
            mat_khau_hash,
            "Admin"
        )

        connection.commit()

        print("TAO TAI KHOAN ADMIN THANH CONG!")

    except Exception as e:
        connection.rollback()
        print("Loi tao tai khoan:", e)

    finally:
        connection.close()


if __name__ == "__main__":
    tao_tai_khoan_admin()
