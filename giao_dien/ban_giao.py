from PyQt6.QtWidgets import QWidget, QFormLayout, QComboBox, QLineEdit, QCheckBox, QVBoxLayout
from giao_dien.tong_quan import label
from xu_ly import ban_giao


class DeliveryFields(QWidget):
    def __init__(self, values=None):
        super().__init__()
        self.fields = {}
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(0, 0, 0, 0)
        self.layout_box.addWidget(
            label("Thiết lập theo quyền lợi thật của gói. Ô chưa biết có thể để trống.", "overviewMuted")
        )
        form = QFormLayout()
        self.layout_box.addLayout(form)
        self.rows = {}
        for key, title in ban_giao.FIELDS.items():
            if key == "video_count":
                self.has_video = QCheckBox("Gói có quay phim")
                form.addRow(self.has_video)
            if key == "prints":
                self.has_print = QCheckBox("Có ấn phẩm / album vật lý")
                form.addRow(self.has_print)
            if key in ban_giao.CHOICES:
                field = QComboBox()
                for value in ban_giao.CHOICES[key]:
                    field.addItem(value or "Chưa thiết lập", value)
            else:
                field = QLineEdit(maxLength=1000)
                field.setPlaceholderText(
                    "Chưa thiết lập" if key not in ban_giao.NUMBER_KEYS else "Nhập số, có thể để trống"
                )
            self.fields[key] = field
            form.addRow(title, field)
            self.rows[key] = (form.labelForField(field), field)
        self.fields["original_mode"].currentIndexChanged.connect(self.visibility)
        self.fields["retouch_count"].textChanged.connect(self.visibility)
        self.has_video.toggled.connect(self.visibility)
        self.has_print.toggled.connect(self.visibility)
        self.apply(values or {})
        self.layout_box.addStretch()

    def apply(self, values):
        for k, field in self.fields.items():
            value = str(values.get(k) or "")
            if isinstance(field, QComboBox):
                field.setCurrentIndex(max(0, field.findData(value)))
            else:
                field.setText(value)
        self.has_video.setChecked(bool(values.get("video_count") or values.get("video_spec")))
        self.has_print.setChecked(bool(values.get("prints")))
        self.visibility()

    def visibility(self, *_):
        mode = self.fields["original_mode"].currentData()
        visible = {
            "original_count": mode == "Giao ảnh chọn lọc",
            "original_days": mode != "Không giao ảnh gốc",
            "retouch_scope": self.fields["retouch_count"].text().strip() != "0",
            "retouch_days": self.fields["retouch_count"].text().strip() != "0",
            "prints": self.has_print.isChecked(),
            **{k: self.has_video.isChecked() for k in ("video_count", "video_spec", "video_days")},
        }
        for k, show in visible.items():
            for w in self.rows[k]:
                w.setVisible(show)

    def values(self):
        data = {
            k: (f.currentData() if isinstance(f, QComboBox) else f.text())
            for k, f in self.fields.items()
        }
        if not self.has_print.isChecked():
            data["prints"] = ""
        if not self.has_video.isChecked():
            for k in ("video_count", "video_spec", "video_days"):
                data[k] = ""
        elif not data["video_count"].strip():
            raise ValueError("Nhập số video hoặc bỏ chọn gói quay phim.")
        return ban_giao.normalize(data)
