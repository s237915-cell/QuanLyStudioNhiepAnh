"""Structured package deliverables, shared by catalogue and contract snapshots."""

import json
import re

CHOICES = {
    "original_mode": ("", "Giao toàn bộ ảnh đạt yêu cầu", "Giao ảnh chọn lọc", "Không giao ảnh gốc"),
    "delivery": ("", "Google Drive", "USB", "Trực tiếp", "Khác"),
}
NUMBER_KEYS = (
    "original_count",
    "retouch_count",
    "original_days",
    "retouch_days",
    "video_count",
    "video_days",
)
FIELDS = {
    "original_mode": "Ảnh gốc",
    "original_count": "Số ảnh gốc cam kết",
    "retouch_count": "Số ảnh retouch",
    "retouch_scope": "Phạm vi chỉnh sửa",
    "original_days": "Số ngày giao ảnh gốc sau ngày chụp",
    "retouch_days": "Số ngày giao ảnh sửa sau khi khách chốt ảnh",
    "delivery": "Hình thức bàn giao",
    "prints": "Ấn phẩm (số lượng, kích thước, chất liệu)",
    "video_count": "Số video",
    "video_spec": "Thời lượng và định dạng video",
    "video_days": "Số ngày giao video sau ngày quay",
    "wardrobe": "Trang phục / phụ kiện và quyền lợi kèm theo",
}
DAYS = {"original_days", "retouch_days", "video_days"}


def decode(raw):
    if not raw:
        return {}
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu bàn giao không hợp lệ.")
    return {k: str(v) for k, v in data.items() if k in FIELDS and v is not None}


def normalize(values):
    data = {k: str(values.get(k) or "").strip() for k in FIELDS}
    for key, options in CHOICES.items():
        if data[key] not in options:
            raise ValueError(f"Chọn {FIELDS[key].lower()} hợp lệ.")
    if data["original_mode"] != "Giao ảnh chọn lọc":
        data["original_count"] = ""
    elif not data["original_count"]:
        raise ValueError("Nhập số ảnh gốc cam kết khi giao ảnh chọn lọc.")
    if data["original_mode"] == "Không giao ảnh gốc":
        data["original_days"] = ""
    if data["retouch_count"] == "0":
        data["retouch_scope"] = data["retouch_days"] = ""
    if not data["video_count"] or data["video_count"] == "0":
        data["video_count"] = data["video_spec"] = data["video_days"] = ""
    for key in NUMBER_KEYS:
        val = data[key]
        if val:
            if not re.fullmatch(r"[0-9]{1,6}", val) or (
                key in {"original_count", "video_count"} and int(val) < 1
            ):
                raise ValueError(f"{FIELDS[key]} phải là số nguyên hợp lệ.")
            data[key] = str(int(val))
    if any(len(v) > 1000 for v in data.values()):
        raise ValueError("Mỗi nội dung bàn giao tối đa 1.000 ký tự.")
    return {k: v for k, v in data.items() if v}


def encode(data):
    return json.dumps(normalize(data), ensure_ascii=False)


def summary(data):
    return (
        "\n".join(
            f"{FIELDS[k]} · {v}" + (" ngày làm việc" if k in DAYS else "")
            for k, v in data.items()
            if k in FIELDS and v
        )
        or "Chưa thiết lập sản phẩm bàn giao."
    )


def column(cursor, alias="g"):
    cursor.execute("SELECT COL_LENGTH('dbo.GOI_CHUP','BanGiao')")
    return alias + ".BanGiao" if cursor.fetchone()[0] is not None else "NULL"
