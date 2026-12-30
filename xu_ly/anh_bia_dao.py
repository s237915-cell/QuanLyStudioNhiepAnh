def cover_column(cursor, table, alias):
    # Only fixed internal table names are accepted.
    if table not in ("DICH_VU", "GOI_CHUP"):
        raise ValueError("Bảng ảnh bìa không hợp lệ.")
    cursor.execute("SELECT COL_LENGTH(?, 'AnhBia')", "dbo." + table)
    return alias + ".AnhBia" if cursor.fetchone()[0] is not None else "NULL"


def cover_values(cursor, table, image):
    if image is None:  # unchanged
        return (), "", ""
    if cover_column(cursor, table, "x") == "NULL":
        raise ValueError("Chạy database/CapNhat_AnhDichVuGoiChup.sql trước khi lưu ảnh bìa.")
    if not isinstance(image, bytes) or len(image) > 2_000_000:
        raise ValueError("Ảnh bìa không hợp lệ.")
    return (image or None,), ",AnhBia", ",AnhBia=?"
