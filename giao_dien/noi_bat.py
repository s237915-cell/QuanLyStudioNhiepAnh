"""V12.1: album gần đây dạng danh sách, ảnh bìa đọc bất đồng bộ; không còn trình chiếu nổi bật."""
import logging
from pathlib import Path

from PyQt6.QtCore import Qt, QObject, QRunnable, QThreadPool, QRectF, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QImageReader, QPainter, QPainterPath
from PyQt6.QtWidgets import (QWidget, QFrame, QLabel, QHBoxLayout, QVBoxLayout,
                             QPushButton, QAbstractButton, QSizePolicy)
from xu_ly.nhan_su import session
from xu_ly.phan_quyen import require


def catalog(actor):
    admin = actor.get("Quyen") == "Admin"
    scope = "" if admin else """ AND EXISTS (SELECT 1 FROM dbo.PHAN_CONG pc
        WHERE pc.MaLich=a.MaLich AND pc.MaNV=?)"""
    args = () if admin else (actor.get("MaNV"),)
    with session() as (_, c):
        require(c, actor, "photos")
        c.execute("SELECT COL_LENGTH('dbo.ALBUM','MaAnhBia')")
        order = "CASE WHEN i.MaAnh=a.MaAnhBia THEN 0 ELSE 1 END," if c.fetchone()[0] is not None else ""
        c.execute("""
            SELECT TOP (3) a.MaAlbum, a.TenAlbum,
                (SELECT COUNT(*) FROM dbo.HINH_ANH n WHERE n.MaAlbum=a.MaAlbum),
                CASE WHEN a.TrangThai=N'Đã bàn giao' THEN N'Đã bàn giao' ELSE N'Chưa bàn giao' END,
                cover.DuongDan
            FROM dbo.ALBUM a
            OUTER APPLY (SELECT TOP (1) i.DuongDan FROM dbo.HINH_ANH i
                WHERE i.MaAlbum=a.MaAlbum ORDER BY """ + order + """ i.MaAnh) cover
            WHERE 1=1 """ + scope + " ORDER BY a.NgayTao DESC, a.MaAlbum DESC", *args)
        return [tuple(r) for r in c.fetchall()]


def read_image(path, bound=640):
    if not path:
        return QImage()
    file = Path(path)
    if not file.is_absolute():
        file = Path(__file__).resolve().parents[1] / file
    from ai.anh_raw import preview_path
    try:
        reader = QImageReader(preview_path(file))
    except (OSError, ValueError):
        return QImage()
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > bound:
        reader.setScaledSize(size.scaled(QSize(bound, bound), Qt.AspectRatioMode.KeepAspectRatio))
    return reader.read()


class Signals(QObject):
    ready = pyqtSignal(int, object, str)


class LoadPhotos(QRunnable):
    def __init__(self, generation, actor):
        super().__init__()
        self.generation, self.actor = generation, actor
        self.signals = Signals()

    def run(self):
        try:
            covers = [(i, name, n, status, read_image(path)) for i, name, n, status, path in catalog(self.actor)]
        except Exception:
            logging.exception("Lỗi tải album trên Tổng quan")
            self.signals.ready.emit(self.generation, [], "Chưa tải được album.")
        else:
            self.signals.ready.emit(self.generation, covers, "")


class AlbumCard(QAbstractButton):
    def __init__(self, title, count, status, image):
        super().__init__()
        self.title, self.count, self.status, self.image = title or "", count, status, image
        self.setFixedHeight(94)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(0)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{title}, {count} ảnh, {status}")
        self.setToolTip(self.accessibleName())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if w < 4:
            p.end()
            return
        box = QRectF(1, 1, w-2, h-2)
        clip = QPainterPath()
        clip.addRoundedRect(box, 9, 9)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor("#24252b"))
        area = QRectF(8, 7, min(100, max(1,w/3)), h-14)
        p.fillRect(area, QColor("#15161a"))
        if self.image.isNull():
            p.setPen(QColor("#b5b8c4"))
            p.drawText(area, Qt.AlignmentFlag.AlignCenter, "Chưa có ảnh")
        else:
            p.save()
            p.setClipRect(area, Qt.ClipOperation.IntersectClip)
            if self.image.width() < self.image.height():
                scale = min(area.width()/self.image.width(), area.height()/self.image.height())
                iw, ih = self.image.width()*scale, self.image.height()*scale
                target = QRectF(area.center().x()-iw/2, area.center().y()-ih/2, iw, ih)
                p.drawImage(target, self.image)
            else:
                scale = max(area.width()/self.image.width(), area.height()/self.image.height())
                sw, sh = area.width()/scale, area.height()/scale
                source = QRectF((self.image.width()-sw)/2, (self.image.height()-sh)*.2, sw, sh)
                p.drawImage(area, self.image, source)
            p.restore()
        x = int(area.right()) + 14
        for value, y, size, color, bold in (
            (self.title,34,15,"#fafafa",True),
            (f"{self.count} ảnh",54,12,"#b5b8c4",False),
            (self.status,74,12,"#80d9af" if self.status=="Đã bàn giao" else "#edb56c",False),
        ):
            font = p.font()
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(x,y,p.fontMetrics().elidedText(value,Qt.TextElideMode.ElideRight,max(1,w-x-30)))
        p.setPen(QColor("#b5b8c4"))
        p.drawText(w-23, h//2+4, "›")
        p.setClipping(False)
        p.setPen(QColor("#e7ae5c" if self.underMouse() or self.hasFocus() else "#393a41"))
        p.drawRoundedRect(box,9,9)
        p.end()


class RecentAlbums(QFrame):
    def __init__(self, dashboard):
        super().__init__(objectName="overviewCard")
        self.page = dashboard
        self.generation = 0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        body = QVBoxLayout(self)
        body.setContentsMargins(14,12,14,14)
        body.setSpacing(10)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Album gần đây", objectName="overviewSection"), 1)
        bar.addWidget(dashboard.shortcut("Xem tất cả", "Album ảnh", "image"))
        body.addLayout(bar)
        self.covers = QVBoxLayout()
        self.covers.setSpacing(8)
        body.addLayout(self.covers)
        if dashboard.admin:
            create = QPushButton("+ Tạo album mới")
            create.setMinimumHeight(36)
            create.clicked.connect(self.create_album)
            body.addWidget(create)
        body.addStretch()
        self.clear()

    def create_album(self):
        if not self.page.admin:
            return
        win = self.window()
        index, page = win.trang_theo_ten("Album ảnh")
        win.chuyen_trang(index, "Album ảnh")
        page.create()

    def clear(self):
        self.generation += 1
        while self.covers.count():
            widget = self.covers.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.hide()

    def load(self):
        self.clear()
        self.show()
        loading = QLabel("Đang tải album…", objectName="overviewMuted")
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading.setFixedHeight(80)
        self.covers.addWidget(loading)
        job = LoadPhotos(self.generation, self.page.account)
        job.signals.ready.connect(self.render)
        QThreadPool.globalInstance().start(job)

    def render(self, generation, covers, note):
        if generation != self.generation:
            return
        while self.covers.count():
            widget = self.covers.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        if not covers:
            empty = QLabel(note or "Chưa có album gần đây.", objectName="overviewMuted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setFixedHeight(80)
            self.covers.addWidget(empty)
        for i, (key, title, count, status, image) in enumerate(covers):
            card = AlbumCard(title,count,status,image)
            card.clicked.connect(lambda checked, k=key: self.window().mo_album_cua_lich(k))
            self.covers.addWidget(card)
