from PyQt6.QtWidgets import QCheckBox, QLineEdit, QPlainTextEdit

from giao_dien.anh_bia import CARD_STYLE, CardGrid, Cover, CoverEditor, button, metrics, tile
from giao_dien.tong_quan import label
from giao_dien.goi_chup import format_price
from giao_dien.ho_so_studio import RecordPage
from xu_ly import dich_vu_dao as dao


def service_price(value):
    return format_price(value) if value is not None else "Chưa đặt giá"


class ServicePage(RecordPage):
    load = staticmethod(dao.load_services)

    def __init__(self, account, open_packages):
        super().__init__(
            account,
            ("Mã", "Tên dịch vụ", "Giá cơ bản", "Số gói", "Trạng thái"),
            ("Tất cả trạng thái", "Đang hoạt động", "Tạm dừng"),
            "+ Thêm dịch vụ",
        )
        self.open_packages = open_packages
        self.search.setPlaceholderText("Tìm theo mã, tên hoặc mô tả dịch vụ…")
        self.setStyleSheet(self.styleSheet() + CARD_STYLE)
        self.listing.hide()
        self.detail_card.hide()
        self.cards = CardGrid(3)
        self.content.addWidget(self.cards, 1)
        self.metrics = metrics(
            self.layout(),
            (("Tổng dịch vụ", "people"), ("Đang hoạt động", "calendar"), ("Tổng gói chụp", "file")),
        )
        # Move summary above filters.
        summary = self.layout().takeAt(self.layout().count() - 1)
        self.layout().insertLayout(0, summary.layout())

    def render(self):
        term = self.search.text().strip().casefold()
        mode = self.filter.currentIndex()
        self.filtered = [
            r
            for r in self.records
            if (mode == 0 or self.matches(r, self.filter.currentText()))
            and any(term in str(v or "").casefold() for v in r[:3])
        ]
        for value, count in zip(
            self.metrics,
            (len(self.records), sum(bool(r[4]) for r in self.records), sum(r[5] for r in self.records)),
        ):
            value.setText("—" if self.error else str(count))
        cards = []
        for row in self.filtered:
            frame, box = tile()
            box.addWidget(Cover(row[8], 155))
            box.addWidget(label(row[1], "catalogName"))
            box.addWidget(
                label(
                    "Đang hoạt động" if row[4] else "Tạm dừng",
                    "catalogActive" if row[4] else "catalogInactive",
                )
            )
            box.addWidget(
                label(
                    f"{row[5]} gói  ·  "
                    + (
                        "Từ " + format_price(row[7])
                        if row[4] and row[7] is not None
                        else "Chưa có gói mở bán"
                    ),
                    "catalogPrice",
                )
            )
            if row[2]:
                box.addWidget(label(row[2], "overviewMuted"))
            box.addWidget(button("Xem gói chụp", lambda _, r=row: self.open_packages(r[0])))
            if self.admin:
                box.addWidget(button("Sửa dịch vụ / ảnh bìa", lambda _, r=row: self.edit(r)))
            cards.append(frame)
        self.cards.reset(cards)
        self.feedback.setText(
            self.error or (self.summary() if self.filtered else "Không có dịch vụ phù hợp.")
        )

    @staticmethod
    def matches(row, choice):
        return bool(row[4]) == (choice == "Đang hoạt động")

    @staticmethod
    def cells(row):
        return (
            f"#{row[0]}",
            row[1],
            service_price(row[3]),
            row[5],
            "Đang hoạt động" if row[4] else "Tạm dừng",
        )

    @staticmethod
    def details(row):
        available = row[6] if row[4] else 0
        return (
            f"{row[1]} · #{row[0]}\nGiá cơ bản: {service_price(row[3])}\n"
            f"{row[5]} gói liên kết · {available} gói đang mở bán\n\n"
            f"{row[2] or 'Chưa có mô tả.'}"
        )

    def summary(self):
        return (
            f"{len(self.filtered)} dịch vụ · {sum(bool(row[4]) for row in self.filtered)} đang hoạt động"
        )

    def show_packages(self):
        row = self.selected()
        if row:
            self.open_packages(row[0])

    def create(self):
        self.edit()

    def edit_selected(self):
        row = self.selected()
        if row:
            self.edit(row)

    def edit(self, row=None):
        if not self.admin:
            return
        cover = CoverEditor(row[8] if row else None)
        name = QLineEdit(maxLength=100)
        description = QPlainTextEdit()
        description.setFixedHeight(100)
        enabled = QCheckBox("Đang hoạt động")
        enabled.setChecked(True)
        if row:
            name.setText(row[1])
            description.setPlainText(row[2] or "")
            enabled.setChecked(bool(row[4]))

        def save():
            dao.save_service(
                self.actor,
                row[0] if row else None,
                name.text(),
                row[3] if row and row[3] is not None else None,
                description.toPlainText(),
                enabled.isChecked(),
                cover.change,
            )

        self.dialog(
            "Sửa dịch vụ" if row else "Thêm dịch vụ",
            (("Ảnh bìa", cover), ("Tên dịch vụ", name), ("Mô tả", description), ("Trạng thái", enabled)),
            save,
        )
