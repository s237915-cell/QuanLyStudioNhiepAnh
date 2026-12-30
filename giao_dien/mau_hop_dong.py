from html import escape

from PyQt6.QtGui import QPageSize
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QLabel,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from giao_dien.goi_chup import format_price, parse_price
from giao_dien.tong_quan import label
from xu_ly import ban_giao

# Each field belongs to the same section in the editor and the printed form.
SECTIONS = (
    (
        "Các bên",
        "1. THÔNG TIN CÁC BÊN",
        (
            ("customer", "Bên A · Họ tên / Tên công ty"),
            ("identity", "Bên A · CCCD / CMND / MST"),
            ("customer_rep", "Bên A · Đại diện doanh nghiệp"),
            ("phone", "Bên A · Số điện thoại"),
            ("address", "Bên A · Địa chỉ liên hệ"),
            ("studio", "Bên B · Tên studio"),
            ("studio_rep", "Bên B · Người đại diện"),
            ("studio_address", "Bên B · Địa chỉ"),
            ("studio_phone", "Bên B · Số điện thoại"),
            ("bank", "Bên B · Ngân hàng, số tài khoản, chủ tài khoản"),
        ),
    ),
    (
        "Lịch trình",
        "2. GÓI DỊCH VỤ VÀ LỊCH TRÌNH",
        (
            ("package", "Gói chụp / quay"),
            ("shoot_date", "Ngày chụp"),
            ("start", "Giờ bắt đầu"),
            ("end", "Giờ kết thúc"),
            ("location_type", "Hình thức địa điểm"),
            ("location", "Địa chỉ chụp"),
            ("photographers", "Số photographer"),
            ("makeup", "Số makeup artist"),
            ("stylists", "Số stylist / trợ lý"),
            ("wardrobe", "Trang phục, phụ kiện và số lượng"),
            ("wardrobe_fee", "Phí vượt số lượng trang phục / phụ kiện"),
        ),
    ),
    (
        "Bàn giao",
        "3. SẢN PHẨM BÀN GIAO",
        (
            ("original_mode", "Ảnh gốc giao cho khách"),
            ("original_count", "Số ảnh gốc cam kết"),
            ("retouch_count", "Số ảnh retouch"),
            ("retouch_scope", "Phạm vi chỉnh sửa"),
            ("prints", "Ấn phẩm, số lượng, kích thước, chất liệu"),
            ("original_days", "Số ngày giao ảnh gốc sau buổi chụp"),
            ("retouch_days", "Số ngày giao ảnh sửa sau khi khách chốt"),
            ("delivery_deadline", "Hạn bàn giao cuối (dd/MM/yyyy)"),
            ("delivery", "Hình thức bàn giao"),
        ),
    ),
    (
        "Thanh toán",
        "4. GIÁ TRỊ VÀ TIẾN ĐỘ THANH TOÁN",
        (
            ("vat", "VAT"),
            ("venue_fee", "Phí vào cổng / phim trường"),
            ("travel_fee", "Phí đi lại / ăn ở"),
            ("deposit", "Đợt 1 · Tiền cọc (₫)"),
            ("deposit_due", "Thời điểm thanh toán tiền cọc"),
            ("balance_due", "Đợt 2 · Thời điểm thanh toán còn lại"),
            ("overtime", "Phí làm thêm giờ"),
            ("extra_retouch", "Phí sửa thêm ảnh"),
            ("revision", "Phí chỉnh lại sau khi khách đã duyệt"),
        ),
    ),
    (
        "Đổi / hủy lịch",
        "5. ĐỔI LỊCH, HỦY LỊCH VÀ HOÀN CỌC",
        (
            ("reschedule_days", "Số ngày phải báo trước"),
            ("reschedule_limit", "Số lần được dời"),
            ("force_majeure", "Cách xử lý khi có sự kiện bất khả kháng"),
            ("cancel_policy", "Điều kiện hoàn / giữ cọc khi hủy, đến trễ hoặc vắng mặt"),
        ),
    ),
    (
        "Quyền hình ảnh",
        "6. QUYỀN SỬ DỤNG HÌNH ẢNH VÀ LƯU TRỮ",
        (
            ("portfolio", "Khách cho phép studio dùng hình ảnh quảng bá"),
            ("channels", "Kênh được phép và phạm vi sử dụng của studio"),
            ("client_usage", "Phạm vi sử dụng của khách (cá nhân / thương mại)"),
            ("retention", "Thời gian lưu file gốc và nơi lưu"),
        ),
    ),
    (
        "Trách nhiệm",
        "7. TRÁCH NHIỆM VÀ BỒI THƯỜNG",
        (
            ("client_liability", "Trách nhiệm với trang phục và đạo cụ"),
            ("studio_liability", "Phương án chụp lại / bồi thường khi có sự cố kỹ thuật"),
        ),
    ),
    (
        "Chữ ký",
        "8. CHỮ KÝ VÀ HIỆU LỰC",
        (
            ("effective", "Ngày hoặc điều kiện có hiệu lực"),
            ("copies", "Số bản và số bản mỗi bên giữ"),
            ("signature_a", "Họ tên người ký bên A"),
            ("signature_b", "Họ tên người ký bên B"),
        ),
    ),
)

CHOICES = {
    "portfolio": ("Chưa xác nhận", "Không đồng ý", "Đồng ý"),
    "original_mode": ("", "Giao toàn bộ", "Giao chọn lọc", "Không giao ảnh gốc"),
    "location_type": ("", "Tại studio", "Ngoại cảnh", "Kết hợp"),
    "vat": ("", "Đã bao gồm VAT", "Chưa bao gồm VAT", "Không áp dụng"),
}
LONG_FIELDS = {
    "wardrobe",
    "prints",
    "force_majeure",
    "cancel_policy",
    "channels",
    "client_usage",
    "client_liability",
    "studio_liability",
}


class ContractFields(QWidget):
    """Compact contract editor: only ask staff for information not already in the booking/package."""

    DEFAULTS = {
        "customer_rep": "",
        "studio": "TRIQUANG PHOTOGRAPHY",
        "studio_address": "",
        "studio_phone": "",
        "bank": "",
        "location_type": "Theo lịch chụp",
        "photographers": "Theo phân công lịch chụp",
        "makeup": "Theo phân công lịch chụp",
        "stylists": "Theo phân công lịch chụp",
        "wardrobe": "Theo thỏa thuận trong gói",
        "wardrobe_fee": "Chỉ tính khi phát sinh và được khách xác nhận",
        "original_mode": "Theo gói chụp",
        "original_count": "Theo gói chụp",
        "retouch_count": "Theo gói chụp",
        "retouch_scope": "Chỉnh màu, ánh sáng và retouch theo tiêu chuẩn studio",
        "prints": "Không bao gồm, trừ khi được ghi rõ trong gói",
        "original_days": "07 ngày làm việc",
        "retouch_days": "10 ngày làm việc kể từ khi khách chốt ảnh",
        "delivery_deadline": "Theo tiến độ xác nhận với khách",
        "delivery": "Google Drive hoặc hình thức khác theo thỏa thuận",
        "vat": "Theo quy định và thỏa thuận tại thời điểm thanh toán",
        "venue_fee": "Chưa bao gồm nếu địa điểm có thu phí",
        "travel_fee": "Chưa bao gồm nếu phát sinh ngoài phạm vi studio",
        "deposit_due": "Thanh toán khi xác nhận hợp đồng",
        "balance_due": "Thanh toán trước khi bàn giao sản phẩm hoàn chỉnh",
        "overtime": "Chỉ tính khi khách đồng ý trước",
        "extra_retouch": "Báo giá và xác nhận trước khi thực hiện",
        "revision": "Theo phạm vi chỉnh sửa đã thống nhất",
        "reschedule_days": "Thông báo trước tối thiểu 03 ngày",
        "reschedule_limit": "Tối đa 01 lần, tùy lịch trống của studio",
        "force_majeure": "Hai bên thống nhất dời lịch gần nhất phù hợp; chi phí thực tế phát sinh được trao đổi trước.",
        "cancel_policy": "Việc hủy lịch và xử lý tiền cọc thực hiện theo thỏa thuận cụ thể giữa hai bên và quy định pháp luật áp dụng.",
        "portfolio": "Chưa xác nhận",
        "channels": "Chỉ sử dụng khi khách đồng ý; có thể rút lại sự đồng ý cho các lần sử dụng sau.",
        "client_usage": "Khách được sử dụng ảnh cho mục đích cá nhân; mục đích thương mại cần thỏa thuận riêng.",
        "retention": "Studio dự kiến lưu trữ file trong 06 tháng kể từ ngày bàn giao.",
        "client_liability": "Khách có trách nhiệm bồi hoàn thiệt hại do lỗi cố ý hoặc sử dụng sai hướng dẫn đối với trang phục, đạo cụ được bàn giao.",
        "studio_liability": "Nếu sự cố kỹ thuật do lỗi studio làm mất dữ liệu, hai bên ưu tiên phương án chụp lại hoặc thỏa thuận bồi hoàn phù hợp.",
        "effective": "Có hiệu lực kể từ ngày hai bên ký.",
        "copies": "02 bản có giá trị như nhau, mỗi bên giữ 01 bản.",
        "signature_a": "",
        "signature_b": "Đại diện TriQuang Photography",
    }

    STUDIO_KEYS = ("studio", "studio_rep", "studio_address", "studio_phone", "bank")
    TEMPLATE_KEYS = STUDIO_KEYS + tuple(
        key
        for _, _, fields in SECTIONS[3:]
        for key, _ in fields
        if key not in {"deposit", "portfolio", "signature_a", "signature_b", "effective"}
    )
    GROUPS = (
        (
            "Khách hàng",
            (
                ("customer", "Họ và tên"),
                ("identity", "CCCD / MST (nếu cần)"),
                ("customer_rep", "Người đại diện (nếu có)"),
                ("phone", "Điện thoại"),
                ("address", "Địa chỉ"),
            ),
        ),
        (
            "Studio",
            tuple(
                zip(STUDIO_KEYS, ("Tên studio", "Đại diện studio", "Địa chỉ", "Hotline", "Ngân hàng"))
            ),
        ),
        (
            "Lịch chụp và nhân sự",
            (
                ("package", "Gói chụp / quay"),
                ("shoot_date", "Ngày chụp"),
                ("start", "Giờ bắt đầu"),
                ("end", "Giờ kết thúc"),
                ("location", "Địa điểm"),
                ("crew", "Ê-kíp / nhân sự thực hiện"),
                ("wardrobe", "Trang phục / quyền lợi"),
                ("package_description", "Mô tả gói / lưu ý"),
            ),
        ),
        (
            "Sản phẩm bàn giao",
            tuple((k, v) for k, v in ban_giao.FIELDS.items() if k != "wardrobe")
            + (("delivery_deadline", "Hạn bàn giao cuối (nếu có)"),),
        ),
        (
            "Thanh toán và quyền hình ảnh",
            (
                ("deposit", "Tiền cọc (₫) · để trống dùng 30%"),
                ("portfolio", "Cho phép dùng ảnh quảng bá"),
                ("channels", "Phạm vi sử dụng ảnh nếu đồng ý"),
            ),
        ),
    )

    def __init__(self, values=None, *, legacy=False):
        super().__init__()
        self.legacy = legacy
        self.fields = {}
        self.field_rows = {}
        self.optional_toggles = {}
        self.base = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(9)
        root.addWidget(
            label(
                "Kiểm tra các thông tin tự lấy từ lịch và gói chụp. Ô chưa có dữ liệu được đánh dấu trong bản xem trước.",
                "overviewMuted",
            )
        )
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        layouts = []
        for name in ("Khách và studio", "Lịch và bàn giao", "Thanh toán và điều khoản"):
            area = QScrollArea()
            area.setWidgetResizable(True)
            body = QWidget()
            box = QVBoxLayout(body)
            area.setWidget(body)
            self.tabs.addTab(area, name)
            layouts.append(box)
        self.payment_layout = layouts[2]
        for number, (title, specs) in enumerate(self.GROUPS):
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            for key, caption in specs:
                if not self.legacy and key in ("prints", "video_count"):
                    toggle = QCheckBox(
                        "Có ấn phẩm / album vật lý" if key == "prints" else "Có sản phẩm video"
                    )
                    self.optional_toggles[key] = toggle
                    form.addRow(toggle)
                if key == "portfolio":
                    widget = QComboBox()
                    widget.addItems(CHOICES["portfolio"])
                elif key in ("original_mode", "delivery"):
                    widget = QComboBox()
                    widget.setEditable(True)
                    widget.addItems([v or "Chưa thiết lập" for v in ban_giao.CHOICES[key]])
                    widget.lineEdit().setPlaceholderText("Chưa thiết lập")
                else:
                    widget = QLineEdit(maxLength=1000)
                    widget.setPlaceholderText("Chưa thiết lập")
                self.fields[key] = widget
                form.addRow(caption, widget)
                self.field_rows[key] = (form.labelForField(widget), widget)
            layouts[min(number // 2, 2)].addWidget(group)
        # Keep optional common terms accessible without overwhelming the main form.
        self.clauses = QGroupBox("Điều khoản chung (mở khi cần chỉnh)")
        self.clauses.setCheckable(True)
        self.clauses.setChecked(False)
        clauses_layout = QVBoxLayout(self.clauses)
        self.clause_body = QWidget()
        form = QFormLayout(self.clause_body)
        labels = {key: name for _, _, fields in SECTIONS for key, name in fields}
        for key in self.TEMPLATE_KEYS:
            if key not in self.fields:
                widget = QPlainTextEdit()
                widget.setFixedHeight(54)
                self.fields[key] = widget
                form.addRow(labels.get(key, key), widget)
        clauses_layout.addWidget(self.clause_body)
        self.clause_body.hide()
        self.clauses.toggled.connect(self.clause_body.setVisible)
        self.payment_layout.addWidget(self.clauses)
        for box in layouts[:2]:
            box.addStretch()
        if not self.legacy:
            for toggle in self.optional_toggles.values():
                toggle.toggled.connect(self.visibility)
            self.fields["original_mode"].currentTextChanged.connect(self.visibility)
            self.fields["retouch_count"].textChanged.connect(self.visibility)
        self.apply(values or {})

    def visibility(self, *_):
        if self.legacy:
            return
        mode = self.fields["original_mode"].currentText()
        visibility = {
            "original_count": mode not in ("Giao toàn bộ ảnh đạt yêu cầu", "Không giao ảnh gốc"),
            "original_days": mode != "Không giao ảnh gốc",
            "retouch_scope": self.fields["retouch_count"].text().strip() != "0",
            "retouch_days": self.fields["retouch_count"].text().strip() != "0",
            "prints": self.optional_toggles["prints"].isChecked(),
            **{
                k: self.optional_toggles["video_count"].isChecked()
                for k in ("video_count", "video_spec", "video_days")
            },
        }
        for k, visible in visibility.items():
            for widget in self.field_rows[k]:
                widget.setVisible(visible)

    @classmethod
    def defaults_v7(cls):
        defaults = dict(cls.DEFAULTS)
        for key in (
            *ban_giao.FIELDS,
            "delivery_deadline",
            "crew",
            "package_description",
            "location_type",
            "photographers",
            "makeup",
            "stylists",
            "signature_a",
            "signature_b",
        ):
            defaults[key] = ""
        defaults["_format"] = 7
        return defaults

    def apply(self, values):
        # Replace the whole snapshot, including values without widgets. No stale fields survive a booking change.
        self.base = dict(values) if self.legacy else {**self.defaults_v7(), **values}
        for key, widget in self.fields.items():
            value = str(self.base.get(key) or "")
            if isinstance(widget, QComboBox):
                if widget.isEditable():
                    widget.setCurrentText(value or "Chưa thiết lập")
                else:
                    widget.setCurrentIndex(max(0, widget.findText(value)))
            elif isinstance(widget, QPlainTextEdit):
                widget.setPlainText(value)
            else:
                widget.setText(value)
        if not self.legacy:
            self.optional_toggles["prints"].setChecked(bool(self.base.get("prints")))
            self.optional_toggles["video_count"].setChecked(
                any(self.base.get(k) for k in ("video_count", "video_spec", "video_days"))
            )
            self.visibility()

    def values(self, total, *, for_preview=False):
        values = dict(self.base)
        for key, widget in self.fields.items():
            if isinstance(widget, QComboBox):
                value = widget.currentText()
                if key != "portfolio" and value == "Chưa thiết lập":
                    value = ""
            elif isinstance(widget, QPlainTextEdit):
                value = widget.toPlainText().strip()
            else:
                value = widget.text().strip()
            # On old signed records, keep unrepresented fields and don't add V7 format.
            if not self.legacy or key in self.base or value:
                values[key] = value
        mode = values.get("original_mode")
        if not self.legacy:
            if not self.optional_toggles["prints"].isChecked():
                values["prints"] = ""
            if not self.optional_toggles["video_count"].isChecked():
                for k in ("video_count", "video_spec", "video_days"):
                    values[k] = ""
            if mode == "Giao toàn bộ ảnh đạt yêu cầu":
                values["original_count"] = ""
            elif mode == "Không giao ảnh gốc":
                values["original_count"] = values["original_days"] = ""
            if values.get("retouch_count") == "0":
                values["retouch_scope"] = values["retouch_days"] = ""
        if not values.get("deposit") and not self.legacy:
            values["deposit"] = str(int(total * 30 / 100))
        if values.get("deposit") and parse_price(values["deposit"]) > total:
            raise ValueError("Tiền cọc không thể cao hơn tổng giá trị hợp đồng.")
        return values


def contract_html(code, signed, total, terms, status, values):
    if values.get("_format") == 7:
        return compact_html(code, signed, total, terms, status, values)

    def safe(value):
        return escape(str(value)).replace("\n", "<br>")

    html = [
        '<body style="font-family: sans-serif; font-size: 10pt; color: #1b1b1b; background-color: white;">',
        '<h1 align="center">HỢP ĐỒNG DỊCH VỤ CHỤP ẢNH / QUAY PHIM</h1>',
        f'<p align="center">Số {safe(code)} · {safe(status)}</p>',
    ]
    if values.get("_missing_snapshot"):
        html.append(
            '<p style="color:#a65c00">Hồ sơ cũ chưa lưu nội dung chi tiết. Đối chiếu bản hợp đồng gốc trước khi sử dụng.</p>'
        )
    for _, heading, fields in SECTIONS:
        html.append(f'<h3 style="color: #805008;">{heading}</h3>')
        rows = []
        if fields[0][0] == "vat":
            rows.append(("Tổng giá trị hợp đồng", format_price(total)))
        if fields[0][0] == "effective":
            rows.append(("Ngày ký", signed.strftime("%d/%m/%Y") if signed else "—"))
        for key, caption in fields:
            value = values.get(key) or "—"
            if key == "balance_due" and values.get("deposit"):
                deposit = parse_price(values["deposit"])
                rows.append(("Đợt 2 · Phần còn lại theo hợp đồng", format_price(total - deposit)))
            if key == "deposit" and values.get("deposit"):
                value = format_price(parse_price(values["deposit"]))
            rows.append((caption, value))
        body = "<br>".join(f"<b>{safe(caption)}</b> {safe(value)}" for caption, value in rows)
        html.append(f"<p>{body}</p>")
    if terms.strip():
        html.append(f"<h3>Điều khoản bổ sung</h3><p>{safe(terms)}</p>")
    html.append(
        '<table width="100%"><tr><td align="center"><b>ĐẠI DIỆN BÊN A</b><br>'
        "(Ký, ghi rõ họ tên và đóng dấu nếu áp dụng)</td>"
        '<td align="center"><b>ĐẠI DIỆN BÊN B</b><br>'
        "(Ký, ghi rõ họ tên và đóng dấu nếu áp dụng)</td></tr></table>"
        "<p><br><br><br></p></body>"
    )
    return "".join(html)


def compact_html(code, signed, total, terms, status, values):
    def safe(v):
        return escape(str(v)).replace("\n", "<br>")

    def v(key):
        return str(values.get(key) or "").strip()

    def row(caption, value, required=False):
        if not value and not required:
            return ""
        return f"<tr><td width='35%' style='padding:4px;color:#474747'><b>{safe(caption)}</b></td><td style='padding:4px'>{safe(value) if value else '<span style=\'color:#a65c00\'>Chưa xác nhận</span>'}</td></tr>"

    def section(title, rows):
        return f"<h3 style='color:#805008;margin-bottom:5px'>{safe(title)}</h3><table width='100%' cellspacing='0' cellpadding='2'>{''.join(rows)}</table>"

    html = [
        '<body style="font-family:sans-serif;font-size:10pt;color:#1b1b1b;background:white;">',
        f'<h1 align="center" style="font-size:17pt">HỢP ĐỒNG DỊCH VỤ CHỤP ẢNH / QUAY PHIM</h1><p align="center">{safe(code)} · {safe(status)}</p>',
    ]
    html.append(
        section(
            "1. THÔNG TIN CÁC BÊN",
            [
                row("Khách hàng", v("customer"), True),
                row("CCCD / MST", v("identity")),
                row("Đại diện", v("customer_rep")),
                row(
                    "Điện thoại · Địa chỉ", " · ".join(x for x in [v("phone"), v("address")] if x), True
                ),
                row("Studio", v("studio"), True),
                row("Đại diện studio", v("studio_rep"), True),
                row(
                    "Liên hệ studio",
                    " · ".join(x for x in [v("studio_phone"), v("studio_address")] if x),
                ),
                row("Thông tin thanh toán", v("bank")),
            ],
        )
    )
    time = " – ".join(x or "Chưa xác nhận" for x in [v("start"), v("end")])
    html.append(
        section(
            "2. GÓI VÀ LỊCH CHỤP",
            [
                row("Gói dịch vụ", v("package"), True),
                row("Ngày chụp", v("shoot_date"), True),
                row("Giờ chụp", time, True),
                row("Địa điểm", v("location"), True),
                row("Ê-kíp", v("crew"), True),
                row("Quyền lợi / trang phục", v("wardrobe")),
                row("Mô tả gói / lưu ý", v("package_description")),
                row("Phí phát sinh trang phục", v("wardrobe_fee") if v("wardrobe") else ""),
            ],
        )
    )
    # Keep the original delivery terms in legacy drafts when editing. No guessed counts.
    mode = v("original_mode")
    original = mode
    if mode == "Giao ảnh chọn lọc":
        original += " · " + (
            v("original_count") + " ảnh" if v("original_count") else "Chưa xác nhận số ảnh"
        )
    elif mode not in ("Giao toàn bộ ảnh đạt yêu cầu", "Không giao ảnh gốc") and v("original_count"):
        original += (" · " if original else "") + v("original_count")

    def count(k, unit):
        value = v(k)
        return value + " " + unit if value.isdigit() else value

    def days(k, suffix):
        value = v(k)
        return (value + " ngày làm việc " + suffix) if value.isdigit() else value

    timing = []
    if mode != "Không giao ảnh gốc" and v("original_days"):
        timing.append("Ảnh gốc: " + days("original_days", "sau buổi chụp"))
    if v("retouch_count") != "0" and v("retouch_days"):
        timing.append("Ảnh sửa: " + days("retouch_days", "sau khi khách chốt ảnh"))
    if v("video_count") and v("video_days"):
        timing.append("Video: " + days("video_days", "sau buổi quay"))
    html.append(
        section(
            "3. SẢN PHẨM BÀN GIAO",
            [
                row("Ảnh gốc", original, not bool(v("video_count"))),
                row("Ảnh retouch", count("retouch_count", "ảnh"), not bool(v("video_count"))),
                row("Chỉnh sửa", v("retouch_scope") if v("retouch_count") != "0" else ""),
                row(
                    "Video", " · ".join(x for x in [count("video_count", "video"), v("video_spec")] if x)
                ),
                row("Ấn phẩm", v("prints")),
                row("Thời gian bàn giao", "\n".join(timing), True),
                row("Hạn cuối", v("delivery_deadline")),
                row("Hình thức giao", v("delivery"), True),
            ],
        )
    )
    deposit = parse_price(v("deposit")) if v("deposit") else None
    html.append(
        section(
            "4. GIÁ TRỊ VÀ THANH TOÁN",
            [
                row("Tổng giá trị", format_price(total), True),
                row("Tiền cọc", format_price(deposit) if deposit is not None else "", True),
                row("Còn lại", format_price(total - deposit) if deposit is not None else "", True),
                *[row(name, v(key)) for key, name in SECTIONS[3][2] if key != "deposit"],
            ],
        )
    )
    for _, heading, fields in SECTIONS[4:7]:
        if heading.startswith("6."):
            fields = tuple(
                (key, name) for key, name in fields if key != "channels" or v("portfolio") == "Đồng ý"
            )
        html.append(section(heading, [row(name, v(key), key == "portfolio") for key, name in fields]))
    if terms.strip():
        html.append("<h3>Điều khoản bổ sung</h3><p>" + safe(terms) + "</p>")
    html.append(
        section(
            "8. HIỆU LỰC VÀ CHỮ KÝ",
            [
                row("Ngày ký", signed.strftime("%d/%m/%Y") if signed else ""),
                row("Hiệu lực", v("effective")),
                row("Số bản", v("copies")),
            ],
        )
    )
    html.append(
        "<table width='100%'><tr><td align='center'><b>ĐẠI DIỆN BÊN A</b><br>"
        + safe(v("signature_a") or v("customer"))
        + "</td><td align='center'><b>ĐẠI DIỆN BÊN B</b><br>"
        + safe(v("signature_b") or v("studio_rep"))
        + "</td></tr></table><p><br><br><br></p></body>"
    )
    return "".join(html)


def preview_contract(parent, html):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Xem trước hợp đồng")
    dialog.resize(820, 660)
    layout = QVBoxLayout(dialog)
    viewer = QTextBrowser()
    viewer.setStyleSheet("background: white; color: #1b1b1b;")
    viewer.setHtml(html)
    layout.addWidget(viewer)
    buttons = QHBoxLayout()
    buttons.addStretch()
    for caption, pdf in (("Lưu PDF", True), ("In hợp đồng", False)):
        button = QPushButton(caption)
        button.clicked.connect(lambda _, to_pdf=pdf: print_contract(dialog, viewer, to_pdf))
        buttons.addWidget(button)
    layout.addLayout(buttons)
    dialog.exec()


def print_contract(parent, viewer, pdf):
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    if pdf:
        path, _ = QFileDialog.getSaveFileName(parent, "Lưu hợp đồng", "HopDong.pdf", "PDF (*.pdf)")
        if not path:
            return
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path if path.lower().endswith(".pdf") else path + ".pdf")
    elif QPrintDialog(printer, parent).exec() != QDialog.DialogCode.Accepted:
        return
    viewer.document().print(printer)
    if printer.printerState() == QPrinter.PrinterState.Error:
        QMessageBox.warning(
            parent, "Hợp đồng", "Không thể in hoặc lưu tệp. Kiểm tra máy in hoặc thư mục đích."
        )
