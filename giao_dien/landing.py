import json
import re
from dataclasses import dataclass, replace
from pathlib import Path

import pyodbc

from PyQt6.QtCore import QObject, QRunnable, QSize, QRect, QRectF, QThreadPool, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImageReader, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from giao_dien.banner import StudioBanner
from giao_dien.customer_portal import RequestDialog,package_dialog,package_details
from giao_dien.tong_quan import line_icon
from giao_dien.goi_chup import format_price
from giao_dien.tim_anh import SearchDialog
from xu_ly import landing_dao

ROOT = Path(__file__).resolve().parents[1]
@dataclass(frozen=True)
class Album:
    image: str
    category: str
    title: str


ALBUMS = (
    Album("wedding", "Cưới", "Một ngày để nhớ"),
    Album("graduation", "Kỷ yếu", "Mùa tốt nghiệp"),
    Album("portrait", "Chân dung", "Chân dung trong studio"),
    Album("lookbook", "Thời trang / Lookbook", "Lookbook tối giản"),
)


class JobSignals(QObject):
    done = pyqtSignal(str, object, bool)


class Job(QRunnable):
    def __init__(self, key, action):
        super().__init__()
        self.key = key
        self.action = action
        self.signals = JobSignals()

    def run(self):
        try:
            result = self.action()
        except (pyodbc.Error, ConnectionError, RuntimeError, ValueError):
            self.signals.done.emit(self.key, None, False)
        else:
            self.signals.done.emit(self.key, result, True)


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    if style:
        widget.setObjectName(style)
    return widget


def package_facts(price, minutes, photos):
    amount = f"{price:,.0f}".replace(",", ".")
    duration = f"{minutes} phút" if minutes else "Thời lượng theo tư vấn"
    count = f"{photos} ảnh chỉnh sửa" if photos is not None else "Số ảnh theo tư vấn"
    return f"{amount} ₫", f"{duration}  ·  {count}"


class AlbumCover(QLabel):
    def __init__(self, path=None, *, data=None, height=184):
        super().__init__("Chưa có ảnh bìa")
        self.setObjectName("photo")
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picture = QPixmap()
        if data:
            self.picture.loadFromData(bytes(data))
        if self.picture.isNull() and path:
            reader = QImageReader(str(path))
            reader.setAutoTransform(True)
            self.picture = QPixmap.fromImage(reader.read())
        self.backdrop = (self.picture.scaled(QSize(24, 24), Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
                         if not self.picture.isNull() else QPixmap())

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.picture.isNull() or self.width() <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 7, 7)
        painter.setClipPath(clip)
        source = self.picture.rect()
        if source.width() < source.height():
            # Soft photographic backdrop; keep the whole portrait visible.
            background = self.backdrop.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                              Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap((self.width()-background.width())//2,
                               (self.height()-background.height())//2, background)
            painter.fillRect(self.rect(), QColor(16, 16, 16, 155))
            size = self.picture.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRect((self.width()-size.width())//2, (self.height()-size.height())//2,
                           size.width(), size.height())
            painter.drawPixmap(target, self.picture, source)
        else:
            # Uniform landscape frame; preserve aspect ratio without stretching.
            ratio = self.width() / self.height()
            if source.width() / source.height() > ratio:
                width = max(1, round(source.height() * ratio))
                source.setLeft((source.width() - width) // 2)
                source.setWidth(width)
            else:
                height = max(1, round(source.width() / ratio))
                source.setTop((source.height() - height) // 3)
                source.setHeight(height)
            painter.drawPixmap(self.rect(), self.picture, source)


class Landing(QWidget):
    def __init__(self):
        super().__init__()
        self.jobs = {}
        self.live_packages = {}
        self.dashboard = None
        self.album_buttons = {}
        self.setWindowTitle("TriQuang Studio | Sảnh đón tiếp")
        self.resize(1180, 850)
        self.setMinimumSize(1020, 600)
        self.setStyleSheet(STYLESHEET)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.load_content_config()
        self.build_content()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_public_data)
        self.timer.start(60000)
        QTimer.singleShot(0, self.refresh_public_data)

    def load_content_config(self):
        self.config = json.loads((ROOT / "studio_public.json").read_text(encoding="utf-8"))
        overrides = self.config.get("featured_albums", {})
        self.albums = [
            replace(album, category=overrides.get(album.image, {}).get("category", album.category),
                    title=overrides.get(album.image, {}).get("title", album.title))
            for album in ALBUMS
        ]

    def build_content(self):
        outer = self.layout()
        while outer.count():
            widget=outer.takeAt(0).widget()
            widget.hide();widget.deleteLater()
        self.album_buttons.clear()
        outer.addWidget(self.build_header())
        self.scroll=QScrollArea(widgetResizable=True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(self.scroll,1)
        body=QWidget();self.scroll.setWidget(body)
        content=QVBoxLayout(body);content.setContentsMargins(32,20,32,22);content.setSpacing(16)
        self.banner=StudioBanner(ROOT,self.config.get("banner_slides"),self.config["slogan"])
        content.addWidget(self.banner)
        actions=QHBoxLayout();actions.setSpacing(12)
        for icon,title,subtitle,handler in (
            ("image","Khám phá bộ ảnh","Tham khảo phong cách chụp",lambda:self.scroll_gallery()),
            ("file","Dịch vụ & Gói chụp","Xem bảng giá và quyền lợi",self.catalog),
            ("calendar","Đăng ký lịch chụp","Chọn gói và gửi yêu cầu",self.register),
        ):
            b=QPushButton(objectName="portalAction");b.setMinimumHeight(104);b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setAccessibleName(title)
            b.setProperty("booking", icon=="calendar")
            box=QHBoxLayout(b);box.setContentsMargins(18,14,18,14);box.setSpacing(14)
            tile=QLabel();tile.setPixmap(line_icon(icon,"#edb56c").pixmap(28,28));tile.setFixedSize(46,46);tile.setAlignment(Qt.AlignmentFlag.AlignCenter);tile.setObjectName("actionIcon");box.addWidget(tile)
            text=QVBoxLayout();text.setSpacing(4);text.addWidget(label(title,"actionTitle"));text.addWidget(label(subtitle,"muted"));box.addLayout(text,1)
            for child in b.findChildren(QLabel):child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            b.clicked.connect(lambda checked=False,fn=handler:fn())
            actions.addWidget(b,1)
        content.addLayout(actions)
        self.gallery_anchor=QFrame();tabs=QHBoxLayout(self.gallery_anchor);tabs.setContentsMargins(0,0,0,0)
        tabs.addWidget(label("Bộ ảnh nổi bật", "sectionTitle"));tabs.addSpacing(8)
        for category in ("Tất cả", *dict.fromkeys(album.category for album in self.albums)):
            b=QPushButton(category,objectName="category",checkable=True)
            b.clicked.connect(lambda checked,value=category:self.show_category(value));self.album_buttons[category]=b;tabs.addWidget(b)
        tabs.addStretch()
        search=QPushButton("Tìm ảnh",objectName="category");search.clicked.connect(self.search_portfolio);tabs.addWidget(search)
        content.addWidget(self.gallery_anchor)
        self.gallery=QGridLayout();self.gallery.setSpacing(12);content.addLayout(self.gallery);self.show_category("Tất cả")
        section=QHBoxLayout();section.addWidget(label("Gói chụp nổi bật","sectionTitle"));section.addStretch()
        all_packages=QPushButton("Xem tất cả gói chụp ›",objectName="category");all_packages.clicked.connect(self.catalog);section.addWidget(all_packages);content.addLayout(section)
        self.package_grid=QGridLayout();self.package_grid.setSpacing(12);content.addLayout(self.package_grid)
        self.render_packages([], "")
        footer=QFrame(objectName="footer");row=QHBoxLayout(footer);row.setContentsMargins(16,18,16,18);row.setSpacing(24)
        brand=QVBoxLayout();brand.addWidget(label(self.config["studio"],"cardTitle"))
        for key, caption in (("address","Địa chỉ"),("hours","Giờ làm việc")):
            if self.config.get(key):brand.addWidget(label(f"{caption}: {self.config[key]}","muted"))
        row.addLayout(brand,1)
        contact=QVBoxLayout()
        for key, caption in (("hotline","Hotline"),("email","Email")):
            if self.config.get(key):contact.addWidget(label(f"{caption}: {self.config[key]}","muted"))
        row.addLayout(contact,1);content.addWidget(footer)
        content.addStretch()

    def build_header(self):
        header=QFrame(objectName="header");row=QHBoxLayout(header);row.setContentsMargins(32,12,32,12);row.setSpacing(12)
        row.addWidget(label("TQ","monogram"));row.addWidget(label(self.config["studio"],"brand"));row.addStretch()
        login=QPushButton("Đăng Nhập",objectName="primary");login.setMinimumHeight(38);login.setMinimumWidth(112);login.clicked.connect(lambda:self.login());row.addWidget(login)
        return header

    def scroll_gallery(self):
        # The featured section may already be visible on a large screen.
        # Open a dedicated public gallery instead of silently scrolling.
        dialog = QDialog(self)
        dialog.setWindowTitle("Khám phá bộ ảnh")
        dialog.resize(1020, 720)
        dialog.setMinimumSize(700, 500)
        root = QVBoxLayout(dialog)
        root.setContentsMargins(20, 18, 20, 18)
        root.addWidget(label("Khám phá bộ ảnh", "sectionTitle"))
        filters = QHBoxLayout()
        categories = QComboBox()
        categories.addItems(("Tất cả", *dict.fromkeys(album.category for album in self.albums)))
        search = QLineEdit(placeholderText="Tìm tên bộ ảnh hoặc phong cách chụp…")
        filters.addWidget(search, 1)
        filters.addWidget(categories)
        root.addLayout(filters)

        scroll = QScrollArea(widgetResizable=True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        grid.setSpacing(12)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        def render(*_):
            while grid.count():
                old = grid.takeAt(0).widget()
                old.hide()
                old.deleteLater()
            albums = self.public_albums(categories.currentText(), search.text())
            if not albums:
                grid.addWidget(label("Không tìm thấy bộ ảnh phù hợp.", "muted"), 0, 0, 1, 2)
            for i, album in enumerate(albums):
                grid.addWidget(self.album_card(album, parent=dialog), i // 2, i % 2)

        categories.currentIndexChanged.connect(render)
        search.textChanged.connect(render)
        render()
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.accept)
        root.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def public_albums(self, category="Tất cả", term=""):
        # Only albums explicitly configured for the customer-facing homepage.
        term = term.strip().casefold()
        return [album for album in self.albums
                if category in ("Tất cả", album.category)
                and term in (album.title + " " + album.category).casefold()]

    def register(self,selected=None):
        if isinstance(selected,bool):selected=None
        if not self.live_packages:
            QMessageBox.information(self,"Đăng ký lịch chụp","Chưa tải được gói chụp đang hoạt động. Vui lòng liên hệ nhân viên.");return
        dialog=RequestDialog(self,list(self.live_packages.values()),selected)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            QMessageBox.information(self,"Đã gửi yêu cầu","Studio đã nhận yêu cầu và sẽ liên hệ xác nhận lịch chụp. Cảm ơn bạn!")
        dialog.deleteLater()

    def catalog(self):
        d=QDialog(self);d.setWindowTitle("Dịch vụ & Gói chụp");d.resize(1050,720);d.setMinimumSize(810,510)
        root=QVBoxLayout(d);root.setContentsMargins(20,18,20,18)
        root.addWidget(label("Dịch vụ & Gói chụp","sectionTitle"))
        row=QHBoxLayout();search=QLineEdit(placeholderText="Tìm tên gói hoặc dịch vụ…");row.addWidget(search,1)
        categories=QComboBox();categories.addItems(("Tất cả dịch vụ",*sorted({p.service for p in self.live_packages.values()})));row.addWidget(categories);root.addLayout(row)
        scroll=QScrollArea(widgetResizable=True);body=QWidget();grid=QGridLayout(body);grid.setAlignment(Qt.AlignmentFlag.AlignTop);grid.setSpacing(12);scroll.setWidget(body);root.addWidget(scroll,1)
        def open_package(p):
            d.accept();package_dialog(self,p,self.register)
        def book_package(p):
            d.accept();self.register(p.key)
        def render(*_):
            while grid.count():
                w=grid.takeAt(0).widget()
                if w:w.hide();w.deleteLater()
            term=search.text().strip().casefold()
            rows=[p for p in self.live_packages.values() if term in (p.name+" "+p.service).casefold() and (categories.currentIndex()==0 or p.service==categories.currentText())]
            for i,p in enumerate(rows):grid.addWidget(self.package_card(p,open_package,book_package),i//3,i%3)
            for i in range(3):grid.setColumnStretch(i,1)
            if not rows:grid.addWidget(label("Không có gói chụp phù hợp.","muted"),0,0)
        search.textChanged.connect(render);categories.currentIndexChanged.connect(render);render()
        close=QPushButton("Đóng");close.clicked.connect(d.accept);root.addWidget(close,alignment=Qt.AlignmentFlag.AlignRight);d.exec()

    def password_help(self):
        hotline = self.config["hotline"]
        message = "Liên hệ quản trị viên studio để được đặt lại mật khẩu."
        if hotline:
            message += f"\nHotline: {hotline}"
        QMessageBox.information(self, "Hỗ trợ đăng nhập nhân sự", message)

    def show_category(self, category):
        for name, button in self.album_buttons.items():
            button.setChecked(name == category)
        while self.gallery.count():
            old=self.gallery.takeAt(0).widget();old.hide();old.deleteLater()
        for index, album in enumerate(self.public_albums(category)):
            self.gallery.addWidget(self.album_card(album), 0, index)
        for index in range(4):
            self.gallery.setColumnStretch(index, 1)

    def album_card(self, album, *, parent=None):
        button = QPushButton(objectName="album")
        button.setMinimumHeight(235)
        button.setMinimumWidth(0)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip("Xem bộ ảnh minh họa và gói chụp")
        button.setAccessibleName(album.title)
        layout = QVBoxLayout(button)
        layout.setContentsMargins(5, 5, 5, 10)
        image = self.config.get("featured_albums", {}).get(album.image, {}).get(
            "image", f"tai_nguyen/landing/{album.image}.jpg"
        )
        layout.addWidget(AlbumCover(ROOT / image))
        layout.addWidget(label(album.category, "accent"))
        layout.addWidget(label(album.title, "cardTitle"))
        for child in button.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        button.clicked.connect(lambda checked=False: self.preview_album(album, parent=parent))
        return button

    def search_portfolio(self):
        featured = self.config.get("featured_albums", {})
        entries = {}
        for album in self.albums:
            entry = featured.get(album.image, {})
            # Match the gallery's public photo sources and exclude internal albums.
            paths = entry.get("photos") or [entry.get("image", f"tai_nguyen/landing/{album.image}.jpg")]
            for path in paths:
                entries.setdefault(str(ROOT / path), album.title)
        SearchDialog(self, [(title, path) for path, title in entries.items()]).exec()

    def preview_album(self, album, *, parent=None):
        owner = parent if parent is not None else self
        dialog = QDialog(owner)
        dialog.setWindowTitle(album.title)
        layout = QVBoxLayout(dialog)
        photo = label("", "photo")
        photo.setFixedSize(620, 410)
        photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(photo)
        entry = self.config.get("featured_albums", {}).get(album.image, {})
        paths = entry.get("photos") or [entry.get("image", f"tai_nguyen/landing/{album.image}.jpg")]
        index = 0
        navigation = QHBoxLayout()
        previous, following = QPushButton("‹ Ảnh trước"), QPushButton("Ảnh sau ›")
        counter = label("", "muted")

        def show_photo(step):
            nonlocal index
            index = (index + step) % len(paths)
            reader = QImageReader(str(ROOT / paths[index]))
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid():
                reader.setScaledSize(size.scaled(QSize(620, 410), Qt.AspectRatioMode.KeepAspectRatio))
            image = reader.read()
            if image.isNull():
                photo.setText("Không tải được ảnh.")
            else:
                photo.setPixmap(QPixmap.fromImage(image).scaled(
                    photo.size(), Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                ))
            counter.setText(f"Ảnh {index + 1} / {len(paths)}")

        if len(paths) > 1:
            previous.clicked.connect(lambda: show_photo(-1))
            following.clicked.connect(lambda: show_photo(1))
            navigation.addWidget(previous)
            navigation.addStretch()
            navigation.addWidget(counter)
            navigation.addStretch()
            navigation.addWidget(following)
            layout.addLayout(navigation)
        show_photo(0)
        layout.addWidget(label(album.title, "sectionTitle"))
        package_id=self.config.get("album_package_ids",{}).get(album.image)
        package=self.live_packages.get(str(package_id))
        if package is not None:
            layout.addWidget(label(package.name,"accent"))
            layout.addWidget(label(format_price(package.price)+" · "+package_details(package)))
            select=QPushButton("Xem gói chụp",objectName="primary")
            def select_package():
                dialog.accept();package_dialog(owner,self.display_package(package),self.register)
            select.clicked.connect(select_package);layout.addWidget(select)
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def display_package(self,p):
        # Reuse only a public portfolio image explicitly linked to this package.
        if p.cover or p.service_cover:
            return p
        links = self.config.get("album_package_ids", {})
        for album in self.albums:
            if str(links.get(album.image)) != str(p.key):
                continue
            image = self.config.get("featured_albums", {}).get(album.image, {}).get(
                "image", f"tai_nguyen/landing/{album.image}.jpg")
            try:
                path = ROOT / image
                if path.stat().st_size > 12 * 1024 * 1024:
                    continue
                if not QImageReader(str(path)).canRead():
                    continue
                return replace(p, cover=path.read_bytes())
            except OSError:
                continue
        return p

    def package_card(self,p,opener=None,booker=None):
        p = self.display_package(p)
        card=QFrame(objectName="card")
        box=QVBoxLayout(card);box.setContentsMargins(10,10,10,12);box.setSpacing(7)
        box.addWidget(AlbumCover(data=p.cover or p.service_cover,height=184))
        box.addWidget(label(p.service,"accent"))
        box.addWidget(label(p.name,"cardTitle"));box.addWidget(label(format_price(p.price),"price"));box.addWidget(label(package_details(p),"muted"))
        box.addStretch()
        view=QPushButton("Xem chi tiết  ›",objectName="category")
        view.clicked.connect(lambda checked=False:opener(p) if opener else package_dialog(self,p,self.register));box.addWidget(view)
        book=QPushButton("Đăng ký lịch chụp",objectName="primary")
        book.setMinimumHeight(36)
        book.clicked.connect(lambda checked=False:booker(p) if booker else self.register(p.key))
        box.addWidget(book)
        return card

    def render_packages(self,packages,caption=""):
        while self.package_grid.count():
            w=self.package_grid.takeAt(0).widget()
            if w:w.hide();w.deleteLater()
        for i,p in enumerate(packages):self.package_grid.addWidget(self.package_card(p),0,i)
        for i in range(3):self.package_grid.setColumnStretch(i,1)

    def start_job(self, key, action):
        if key not in self.jobs:
            job = Job(key, action)
            job.signals.done.connect(self.finish_job)
            self.jobs[key] = job
            QThreadPool.globalInstance().start(job)

    def refresh_public_data(self):
        self.start_job("packages",landing_dao.public_catalog)

    def finish_job(self,key,result,success):
        self.jobs.pop(key,None)
        if key!="packages":return
        packages=sorted(result,key=lambda p:p.key) if success else []
        self.live_packages={str(p.key):p for p in packages}
        chosen=self.config.get("featured_package_ids")
        visible=packages[:3] if chosen is None else [self.live_packages[str(k)] for k in chosen if str(k) in self.live_packages][:3]
        self.render_packages(visible)
        if not visible:
            self.package_grid.addWidget(label("Chưa có gói chụp nổi bật." if success else "Chưa tải được gói chụp. Vui lòng liên hệ nhân viên.","muted"),0,0)

    def login(self, edit_home=False):
        from giao_dien.cua_so_chinh import CuaSoChinh
        from giao_dien.dang_nhap import DangNhap

        dialog = DangNhap()
        dialog.setParent(self, dialog.windowFlags())
        if dialog.exec():
            if edit_home and dialog.tai_khoan.get("Quyen") != "Admin":
                QMessageBox.information(self, "Chỉnh trang chủ", "Tính năng này dành cho Admin.")
                dialog.deleteLater()
                return
            self.dashboard = CuaSoChinh(dialog.tai_khoan)
            self.dashboard.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.dashboard.destroyed.connect(self.return_from_dashboard)
            self.timer.stop()
            self.dashboard.show()
            self.hide()
            if edit_home:
                self.dashboard.chuyen_trang(10, "Cài đặt")
        dialog.deleteLater()

    def closeEvent(self, event):
        super().closeEvent(event)
        if event.isAccepted():
            QApplication.instance().quit()

    def return_from_dashboard(self):
        self.dashboard = None
        old_config = self.config
        self.load_content_config()
        if self.config != old_config:
            self.build_content()
        self.show()
        self.timer.start()
        self.refresh_public_data()


STYLESHEET = """
QWidget { background: #101010; color: #f2f2f2; }
QFrame#header { background: #1b1b1b; border-bottom: 1px solid #363636; }
QFrame#card, QPushButton#album {
    background: #1b1b1b;
    border: 1px solid #363636;
    border-radius: 10px;
}
QPushButton#album:hover, QPushButton#album:focus {
    background: #242424;
    border-color: #dc952f;
}
QLabel { background: transparent; }
QLabel#monogram { font-family: Georgia; font-size: 32px; font-weight: 700; color: #dc952f; }
QLabel#brand { font-weight: 700; color: #c6c6c6; }
QLabel#heroTitle { font-family: Georgia; font-size: 42px; font-weight: 700; color: #f2f2f2; }
QLabel#heroSubtitle { font-size: 15px; color: #c6c6c6; }
QLabel#sectionTitle { color: #f4eee6; }
QLabel#packageTitle { font-size: 22px; font-weight: 700; color: #edab4b; }
QLabel#activityTitle { font-size: 15px; font-weight: 700; color: #f2f2f2; }
QLabel#sectionTitle { font-size: 22px; font-weight: 700; }
QLabel#cardTitle { font-size: 15px; font-weight: 700; }
QLabel#muted { color: #adadad; }
QLabel#accent { color: #edab4b; }
QLabel#price { color: #edab4b; font-size: 20px; font-weight: 700; }
QLabel#photo { background: #171717; border-radius: 7px; }
QPushButton, QLineEdit, QComboBox, QDateEdit, QTimeEdit, QPlainTextEdit {
    padding: 8px 11px;
    border-radius: 6px;
    border: 1px solid #505050;
    background: #1b1b1b;
}
QLineEdit { placeholder-text-color: #adadad; selection-background-color: #35291a; }
QPushButton:hover { background: #2c2c2c; }
QPushButton:focus, QLineEdit:focus { border-color: #dc952f; }
QPushButton:disabled { color: #929292; }
QPushButton#textButton {
    background: transparent;
    border: 1px solid transparent;
    padding: 2px;
    color: #adadad;
}
QPushButton#textButton:hover { color: #f2f2f2; }
QPushButton#textButton:focus { border-color: #dc952f; }
QPushButton#primary {
    background: #dc952f;
    color: #101010;
    font-weight: 700;
}
QPushButton#primary:hover { background: #f0bd71; }
QPushButton#primary:focus { border-color: #dc952f; }
QPushButton#category:checked {
    background: #35291a;
    border-color: #79521f;
    color: #f2f2f2;
    font-weight: 700;
}
QPushButton#category:checked:focus { border-color: #dc952f; }
QPushButton#bannerDot {
    background: #1b1b1b; color: #929292; border: 1px solid #505050;
    border-radius: 12px; padding: 0; min-width: 24px; min-height: 24px;
}
QPushButton#bannerDot:checked { background: #dc952f; color: #101010; }
QPushButton#bannerArrow, QPushButton#bannerControl {
    background: #1b1b1b; border-color: #505050; color: #f2f2f2;
}
QPushButton#bannerArrow { font-size: 20px; padding: 1px 12px; }
QPushButton#bannerArrow:hover, QPushButton#bannerControl:hover { background: #2c2c2c; }
QPushButton#bannerArrow:focus, QPushButton#bannerControl:focus, QPushButton#bannerDot:focus {
    border-color: #f0bd71;
}
QScrollBar:vertical { background: #171717; width: 10px; }
QScrollBar::handle:vertical {
    background: #505050;
    border: 2px solid #171717;
    border-radius: 5px;
    min-height: 28px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
"""

STYLESHEET += """
QLabel#portalHeading {font-size:22px;font-weight:bold;color:#f5eee5;}
QLabel#portalMuted {color:#b7b0a6;}
QLabel#actionTitle {font-size:15px;font-weight:bold;color:#f4eee6;}
QPushButton#portalAction {background:#1c1a18;border:1px solid #41382e;border-radius:12px;}
QPushButton#portalAction:hover {background:#22201d;border-color:#66574a;}
QPushButton#portalAction:focus {border-color:#d7aa72;}
QPushButton#portalAction[booking="true"] {background:#302317;border:1px solid #b38750;}
QPushButton#portalAction[booking="true"]:hover,QPushButton#portalAction[booking="true"]:focus {background:#42301f;border-color:#f5c98e;}
QLabel#actionIcon {background:#2b2119;border-radius:10px;}
QFrame#footer {background:#191817;border:1px solid #37302a;border-radius:10px;}
QPushButton#primary {background:#e9b36f;color:#18120c;border-color:#e9b36f;border-radius:8px;}
QPushButton#primary:hover {background:#ffd093;}
QPushButton#primary:disabled {background:#333;color:#999;border-color:#444;}
QComboBox QAbstractItemView {background:#24211e;color:#f4eee6;selection-background-color:#5b4027;}
QDialog {background:#151412;}
QTableWidget {background:#181716;color:#eee;alternate-background-color:#23211f;border:1px solid #40392f;selection-background-color:#4a3421;}
QHeaderView::section {background:#27231e;color:#e5c89e;font-weight:bold;padding:7px;border:none;}
"""
