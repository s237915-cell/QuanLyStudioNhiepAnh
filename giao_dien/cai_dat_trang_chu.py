import copy
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QMessageBox, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from giao_dien.goi_chup import PACKAGE_STYLE, format_price
from giao_dien.landing import ALBUMS, ROOT
from giao_dien.nhan_vien import ERRORS, error_message
from giao_dien.tong_quan import STYLE, label
from xu_ly import landing_dao

CONFIG = ROOT / "studio_public.json"


def write_config(data):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=CONFIG.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, CONFIG)
    finally:
        temporary.unlink(missing_ok=True)


class ImageField(QWidget):
    def __init__(self, relative):
        super().__init__()
        self.relative = relative
        self.source = None
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.preview = QLabel()
        self.preview.setFixedSize(108, 66)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet("background: #101010; border: 1px solid #505050;")
        row.addWidget(self.preview)
        choose = QPushButton("Chọn ảnh…")
        choose.clicked.connect(self.choose)
        row.addWidget(choose)
        row.addStretch()
        self.show_preview(ROOT / relative if relative else None)

    def show_preview(self, path):
        if path is None:
            self.preview.setText("Chưa có ảnh")
            return False
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(QSize(104, 62), Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read()
        if image.isNull():
            return False
        self.preview.setPixmap(QPixmap.fromImage(image))
        return True

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn ảnh", "", "Ảnh (*.jpg *.jpeg *.png *.webp)")
        if path and self.show_preview(path):
            self.source = Path(path)
        elif path:
            QMessageBox.warning(self, "Không đọc được ảnh", "Chọn ảnh JPG, PNG hoặc WebP còn mở được.")

    def store(self, created):
        if self.source is None:
            return self.relative
        return store_photo(self.source, created)


def store_photo(source, created):
    reader = QImageReader(str(source))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > 2400:
        reader.setScaledSize(size.scaled(QSize(2400, 2400), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise ValueError(f"Không đọc được ảnh {source.name}.")
    target = ROOT / "tai_nguyen" / "trang_chu" / f"{uuid4().hex}.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    created.append(target)
    if not image.save(str(target), "JPG", 92):
        raise OSError("Không ghi được ảnh vào thư mục trang chủ.")
    return target.relative_to(ROOT).as_posix()


class GalleryField(QWidget):
    def __init__(self, photos):
        super().__init__()
        self.entries = [(False, path) for path in photos]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.files = QListWidget()
        self.files.setFixedHeight(95)
        layout.addWidget(self.files)
        row = QHBoxLayout()
        add = QPushButton("Thêm ảnh…")
        remove = QPushButton("Bỏ ảnh đã chọn")
        add.clicked.connect(self.add)
        remove.clicked.connect(self.remove)
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch()
        layout.addLayout(row)
        self.render()

    def render(self):
        self.files.clear()
        self.files.addItems([Path(path).name if pending else f"Ảnh {i}"
                             for i, (pending, path) in enumerate(self.entries, 1)])

    def add(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh công khai", "",
                                                "Ảnh (*.jpg *.jpeg *.png *.webp)")
        if not paths:
            return
        existing = {str(path) for pending, path in self.entries if pending}
        self.entries.extend((True, Path(path)) for path in dict.fromkeys(paths) if path not in existing)
        self.render()

    def remove(self):
        index = self.files.currentRow()
        if index >= 0:
            self.entries.pop(index)
            self.render()

    def store(self, created):
        return [store_photo(path, created) if pending else path for pending, path in self.entries]

    def saved(self, photos):
        self.entries = [(False, path) for path in photos]
        self.render()


class HomeSettings(QWidget):
    def __init__(self, account, open_packages):
        super().__init__()
        self.account = account
        self.admin = account.get("Quyen") == "Admin"
        self.open_packages = open_packages
        self.setStyleSheet(STYLE + PACKAGE_STYLE + """
            QTabWidget::pane { border: 1px solid #363636; }
            QTabBar::tab { background: #242424; padding: 10px 16px; color: #f2f2f2; }
            QTabBar::tab:selected { background: #35291a; color: #edab4b; }
        """)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.addWidget(label("Nội dung trang chủ", "overviewTitle"))
        if not self.admin:
            self.layout.addWidget(label("Trang này dành cho Admin.", "overviewMuted"))
            self.layout.addStretch()
            return
        contract=QPushButton("Thông tin studio & mẫu hợp đồng")
        contract.clicked.connect(self.open_contract_template)
        self.layout.addWidget(contract,alignment=Qt.AlignmentFlag.AlignLeft)
        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs, 1)
        self.feedback = label("", "overviewMuted")
        self.layout.addWidget(self.feedback)
        save = QPushButton("Lưu trang chủ", objectName="overviewPrimary")
        save.clicked.connect(self.save)
        self.layout.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)
        self.config = None

    def open_contract_template(self):
        from giao_dien.tao_hop_dong import template_dialog
        template_dialog(self,self.account)

    def showEvent(self, event):
        super().showEvent(event)
        if self.admin and self.config is None:
            self.build()

    def tab(self, title):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        scroll.setWidget(page)
        self.tabs.addTab(scroll, title)
        return QVBoxLayout(page)

    @staticmethod
    def card(layout, title, fields):
        frame = QFrame(objectName="overviewCard")
        outer = QVBoxLayout(frame)
        outer.addWidget(label(title, "overviewSection"))
        form = QFormLayout()
        for name, field in fields:
            form.addRow(name, field)
        outer.addLayout(form)
        layout.addWidget(frame)

    def build(self):
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        contact = self.tab("Thông tin liên hệ")
        self.contact_fields = {}
        for key, caption, placeholder in (
            ("address", "Địa chỉ studio", "Nhập địa chỉ thực tế"),
            ("hours", "Giờ làm việc", "Nhập giờ làm việc"),
            ("hotline", "Hotline", "Số điện thoại liên hệ"),
            ("email", "Email", "Email studio"),
        ):
            self.contact_fields[key] = QLineEdit(str(self.config.get(key) or ""), maxLength=255, placeholderText=placeholder)
        self.card(contact, "Thông tin công khai", [(caption, self.contact_fields[key]) for key, caption in
                  (("address","Địa chỉ studio"),("hours","Giờ làm việc"),("hotline","Hotline"),("email","Email"))])
        contact.addStretch()
        banners = self.tab("Banner bìa")
        banners.addWidget(label("Banner 1 xuất hiện đầu tiên. Ưu tiên ảnh ngang, chủ thể ở bên phải.", "overviewMuted"))
        self.banners = []
        for i, slide in enumerate(self.config.get("banner_slides") or [
            {"image": "", "title": self.config["studio"], "subtitle": self.config["slogan"]}
        ], 1):
            image = ImageField(slide.get("image", ""))
            title = QLineEdit(slide["title"].replace("\n", " "), maxLength=150)
            subtitle = QLineEdit(slide.get("subtitle", ""), maxLength=220)
            self.banners.append((image, title, subtitle))
            self.card(banners, f"Banner {i}", (("Ảnh bìa", image), ("Tiêu đề", title), ("Dòng phụ", subtitle)))
        banners.addStretch()

        pricing = []
        try:
            pricing = landing_dao.packages()
        except ERRORS as exc:
            self.price_error = error_message(exc)
        else:
            self.price_error = ""
        albums = self.tab("Album nổi bật")
        self.albums = []
        albums.addWidget(label("Ảnh trong bộ sẽ hiện cho khách trước khi đăng nhập.", "overviewMuted"))
        overrides = self.config.get("featured_albums", {})
        links = self.config.get("album_package_ids", {})
        for album in ALBUMS:
            entry = overrides.get(album.image, {})
            image = ImageField(entry.get("image", f"tai_nguyen/landing/{album.image}.jpg"))
            category = QLineEdit(entry.get("category", album.category), maxLength=45)
            title = QLineEdit(entry.get("title", album.title), maxLength=100)
            package = QComboBox()
            package.addItem("Chưa gắn gói", None)
            for key, name, *_ in pricing:
                package.addItem(name, key)
            linked = links.get(album.image)
            if linked is not None:
                linked = int(linked)
                if package.findData(linked) < 0:
                    package.addItem(f"Gói #{linked} · chưa khả dụng", linked)
                package.setCurrentIndex(package.findData(linked))
            gallery = GalleryField(entry.get("photos", []))
            self.albums.append((album.image, image, category, title, package, gallery))
            self.card(albums, album.category,
                      (("Ảnh đại diện", image), ("Danh mục", category), ("Tên album", title), ("Gói chụp", package), ("Ảnh trong bộ", gallery)))
        albums.addStretch()

        prices = self.tab("Gói và giá hiển thị")
        prices.addWidget(label("Giá lấy từ Gói chụp. Chọn tối đa 3 gói đang hoạt động để hiện trên trang chủ.", "overviewMuted"))
        open_button = QPushButton("Mở Gói chụp để sửa giá")
        open_button.clicked.connect(self.open_packages)
        prices.addWidget(open_button, alignment=Qt.AlignmentFlag.AlignLeft)
        reload_button = QPushButton("Tải lại danh sách gói")
        reload_button.clicked.connect(self.refresh_prices)
        prices.addWidget(reload_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.price_note = label("", "overviewMuted")
        prices.addWidget(self.price_note)
        self.price_choices = []
        self.pricing_layout = QVBoxLayout()
        prices.addLayout(self.pricing_layout)
        self.display_prices(pricing)
        prices.addStretch()

    def display_prices(self, pricing):
        from decimal import Decimal

        selected = self.config.get("featured_package_ids")
        ids = {row[0] for row in pricing[:3]} if selected is None else {int(value) for value in selected}
        self.price_note.setText(self.price_error or ("" if pricing else "Chưa có gói đang hoạt động."))
        for key, name, price, *_ in pricing:
            check = QCheckBox(f"{name}  ·  {format_price(Decimal(str(price)))}")
            check.setChecked(key in ids)
            self.pricing_layout.addWidget(check)
            self.price_choices.append((key, check))

    def refresh_prices(self):
        try:
            pricing = landing_dao.packages()
        except ERRORS as exc:
            self.feedback.setText(error_message(exc))
            return
        self.price_error = ""
        for _, checkbox in self.price_choices:
            self.pricing_layout.removeWidget(checkbox)
            checkbox.deleteLater()
        self.price_choices.clear()
        self.display_prices(pricing)
        for _, _, _, _, combo, _ in self.albums:
            for key, name, *_ in pricing:
                index = combo.findData(key)
                if index < 0:
                    combo.addItem(name, key)
                else:
                    combo.setItemText(index, name)
        self.feedback.setText("Đã tải lại danh sách gói.")

    def save(self):
        if not self.admin or self.config is None:
            return
        chosen = [key for key, checkbox in self.price_choices if checkbox.isChecked()]
        if len(chosen) > 3:
            self.feedback.setText("Chọn tối đa 3 gói chụp.")
            return
        if any(not title.text().strip() for _, title, _ in self.banners):
            self.feedback.setText("Mỗi banner cần có tiêu đề.")
            return
        if any(not category.text().strip() or not title.text().strip() for _, _, category, title, _, _ in self.albums):
            self.feedback.setText("Mỗi album cần có danh mục và tên.")
            return
        data = copy.deepcopy(self.config)
        data.update({key: field.text().strip() for key, field in self.contact_fields.items()})
        created = []
        try:
            data["banner_slides"] = [
                {"image": image.store(created), "title": title.text().strip(), "subtitle": sub.text().strip()}
                for image, title, sub in self.banners
            ]
            data["featured_albums"] = {
                key: {"image": image.store(created), "category": category.text().strip(),
                      "title": title.text().strip(), "photos": gallery.store(created)}
                for key, image, category, title, _, gallery in self.albums
            }
            data["album_package_ids"] = {
                key: package.currentData() for key, _, _, _, package, _ in self.albums
                if package.currentData() is not None
            }
            if not self.price_error:
                data["featured_package_ids"] = chosen
            write_config(data)
        except (OSError, ValueError) as exc:
            for path in created:
                path.unlink(missing_ok=True)
            self.feedback.setText(f"Chưa lưu được trang chủ. {exc}")
            return
        self.config = data
        for index, (image, _, _) in enumerate(self.banners):
            image.relative = data["banner_slides"][index]["image"]
            image.source = None
        for key, image, _, _, _, gallery in self.albums:
            entry = data["featured_albums"][key]
            image.relative = entry["image"]
            image.source = None
            gallery.saved(entry["photos"])
        self.feedback.setText("Đã lưu. Đóng cửa sổ quản lý để quay về trang chủ và xem thay đổi.")
