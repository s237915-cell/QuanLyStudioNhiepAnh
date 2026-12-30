"""Customer-facing forms and staff booking-request inbox."""
from datetime import datetime, date, time
from uuid import uuid4
from PyQt6.QtCore import QDate,QTime,Qt,QObject,QRunnable,QThreadPool,pyqtSignal,pyqtSlot
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,
    QPushButton,QLineEdit,QComboBox,QDateEdit,QTimeEdit,QPlainTextEdit,QScrollArea,QWidget,
    QMessageBox,QInputDialog)
from giao_dien.tong_quan import label,table,populate
from giao_dien.goi_chup import format_price
from giao_dien.nhan_vien import ERRORS,error_message
from giao_dien.anh_bia import Cover
from xu_ly import yeu_cau_dat_lich as dao,ban_giao

def heading(text):
    return label(text,"portalHeading")

def note(text):
    return label(text,"portalMuted")

def button(text,action,primary=False):
    item=QPushButton(text,objectName="primary" if primary else "category")
    item.setMinimumHeight(42);item.clicked.connect(action)
    return item

def date_field(day):
    return QDateEdit(QDate(day.year,day.month,day.day),calendarPopup=True,displayFormat="dd/MM/yyyy")

def time_field(hour,minute):
    q=QTimeEdit(QTime(hour,minute));q.setDisplayFormat("HH:mm");return q

def footer(layout,close,save=None):
    row=QHBoxLayout();row.addStretch();row.addWidget(button("Đóng",close))
    if save:row.addWidget(save)
    layout.addLayout(row)

def safe_delivery(p):
    try:return ban_giao.decode(p.delivery)
    except (ValueError,TypeError):return {}

def package_details(p):
    data=safe_delivery(p)
    facts=[]
    if p.minutes:facts.append(f"{p.minutes} phút")
    if data.get("retouch_count") is not None:facts.append(f"{data['retouch_count']} ảnh retouch")
    if data.get("delivery"):facts.append(data["delivery"])
    return " · ".join(facts) or "Chi tiết theo tư vấn"

def package_dialog(parent,p,register):
    d=QDialog(parent);d.setWindowTitle("Chi tiết gói chụp");d.resize(620,620)
    root=QVBoxLayout(d);root.addWidget(heading(p.name))
    root.addWidget(note(p.service));cover=Cover(p.cover or p.service_cover,180);root.addWidget(cover)
    price=label(format_price(p.price),"price");root.addWidget(price)
    root.addWidget(note(package_details(p)))
    scroll=QScrollArea(widgetResizable=True);body=QWidget();box=QVBoxLayout(body)
    if p.description:box.addWidget(label(p.description))
    values=safe_delivery(p)
    if values:
        box.addWidget(heading("Sản phẩm bàn giao"))
        box.addWidget(label(ban_giao.summary(values)))
    box.addStretch();scroll.setWidget(body);root.addWidget(scroll,1)
    def select():d.accept();register(p.key)
    footer(root,d.reject,button("Đăng ký gói chụp",select,True));d.exec()

class RequestDialog(QDialog):
    def __init__(self,parent,packages,selected=None):
        super().__init__(parent);self.setWindowTitle("Đăng ký lịch chụp");self.setMinimumWidth(530)
        self.token=uuid4();self.result_key=None
        box=QVBoxLayout(self);box.setContentsMargins(24,20,24,20)
        box.addWidget(heading("Đăng ký lịch chụp"))
        box.addWidget(note("Studio sẽ liên hệ xác nhận giờ chụp. Chưa cần thanh toán tại đây."))
        form=QFormLayout();self.name=QLineEdit(maxLength=100,placeholderText="Họ và tên")
        self.phone=QLineEdit(maxLength=20,placeholderText="Số điện thoại liên hệ")
        self.package=QComboBox();self.package.addItem("Chọn gói chụp",None)
        for p in packages:self.package.addItem(f"{p.name} · {format_price(p.price)}",p.key)
        self.package.setCurrentIndex(max(0,self.package.findData(selected)))
        self.day=date_field(dao.today());self.day.setMinimumDate(QDate(dao.today().year,dao.today().month,dao.today().day))
        self.start=time_field(9,0)
        self.place=QLineEdit(maxLength=255,placeholderText="Studio hoặc địa chỉ ngoại cảnh")
        self.comments=QPlainTextEdit(placeholderText="Phong cách, số người, yêu cầu thêm…");self.comments.setFixedHeight(74)
        for title,w in (("Họ và tên",self.name),("Số điện thoại",self.phone),("Gói chụp",self.package),("Ngày dự kiến",self.day),("Giờ dự kiến",self.start),("Địa điểm",self.place),("Ghi chú",self.comments)):form.addRow(title,w)
        box.addLayout(form)
        self.feedback=note("");self.feedback.setStyleSheet("color:#e99576;font-weight:600;");box.addWidget(self.feedback)
        self.send=button("Gửi yêu cầu",self.submit,True);footer(box,self.reject,self.send)
    def submit(self):
        if self.result_key is not None:return
        self.send.setEnabled(False)
        try:
            self.result_key=dao.submit(self.token,self.name.text(),self.phone.text(),self.package.currentData(),self.day.date().toPyDate(),self.start.time().toPyTime(),self.place.text(),self.comments.toPlainText())
        except ValueError as exc:
            self.feedback.setText(str(exc));self.send.setEnabled(True)
        except ERRORS as exc:
            # Do not expose DB connection or personal details in a public dialog.
            state=getattr(exc,"args",("",))[0] if getattr(exc,"args",()) else ""
            print(f"[V10] Gửi yêu cầu không thành công: {type(exc).__name__} ({state if isinstance(state,str) and len(state)<=5 else 'SQL'})",flush=True)
            self.feedback.setText("Chưa gửi được yêu cầu. Kiểm tra kết nối SQL Server và bản cập nhật V10 với nhân viên studio.");self.send.setEnabled(True)
        else:self.accept()

def normalize_request(row):
    # SQL Server ODBC drivers can return date/time columns as strings.
    values=list(row)
    if len(values)!=13:
        raise ValueError("Dữ liệu yêu cầu không đúng cấu trúc V10.")
    try:
        day=values[5]
        if isinstance(day,datetime):day=day.date()
        elif not isinstance(day,date):day=date.fromisoformat(str(day)[:10])
        start=values[6]
        if isinstance(start,datetime):start=start.time()
        elif not isinstance(start,time):start=time.fromisoformat(str(start).strip())
    except (ValueError,TypeError) as exc:
        raise ValueError(f"Yêu cầu #{values[0]} có ngày hoặc giờ không hợp lệ.") from exc
    values[5],values[6]=day,start
    return tuple(values)


class InboxLoadSignals(QObject):
    done=pyqtSignal(object,str)


class InboxLoadJob(QRunnable):
    def __init__(self,actor):
        super().__init__()
        self.actor=actor
        self.signals=InboxLoadSignals()

    def run(self):
        try:
            result=[normalize_request(row) for row in dao.list_requests(self.actor)]
        except ERRORS as exc:
            self.signals.done.emit([],error_message(exc))
        except Exception as exc:
            # An incompatible driver value must not terminate the GUI.
            print(f"[V10.2] Inbox: {type(exc).__name__}",flush=True)
            self.signals.done.emit([],"Không đọc được dữ liệu yêu cầu. Vui lòng kiểm tra SQL Server.")
        else:
            self.signals.done.emit(result,"")


class InboxPage(QWidget):
    back_requested=pyqtSignal()
    updated=pyqtSignal(object)

    def __init__(self,parent,actor):
        super().__init__(parent);self.actor=actor;self.admin=actor.get("Quyen")=="Admin";self.rows=[];self.visible=[]
        self.job=None;self.load_error="";self._reload_again=False
        layout=QVBoxLayout(self);layout.setContentsMargins(0,8,0,8);layout.setSpacing(12)
        toolbar=QHBoxLayout();self.search=QLineEdit(placeholderText="Tìm khách, số điện thoại, gói chụp…");toolbar.addWidget(self.search,1)
        self.filter=QComboBox();self.filter.addItems(("Đang chờ xử lý","Tất cả",*dao.STATES));toolbar.addWidget(self.filter)
        self.refresh_button=button("Làm mới",self.reload);toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(button("‹ Quay lại",lambda:self.back_requested.emit()))
        layout.addLayout(toolbar)
        self.feedback=note("");layout.addWidget(self.feedback)
        self.table=table(("Mã","Khách hàng","Điện thoại","Gói chụp","Ngày dự kiến","Giờ","Trạng thái"));self.table.verticalHeader().setDefaultSectionSize(40);layout.addWidget(self.table,1)
        self.info=note("");layout.addWidget(self.info)
        row=QHBoxLayout();self.contact=button("Đã liên hệ",lambda:self.mark(dao.CONTACTED));row.addWidget(self.contact)
        self.decline=button("Từ chối",lambda:self.mark(dao.DECLINED));row.addWidget(self.decline)
        row.addStretch()
        self.convert_button=button("Tạo lịch từ yêu cầu",self.convert,True);self.convert_button.setVisible(self.admin);row.addWidget(self.convert_button)
        layout.addLayout(row)
        self.search.textChanged.connect(self.render);self.filter.currentIndexChanged.connect(self.render);self.table.itemSelectionChanged.connect(self.selection)
        self.selection()
    def reload(self):
        if self.job is not None:
            self._reload_again=True
            return
        self.load_error="Đang tải yêu cầu…";self.rows=[]
        self.refresh_button.setEnabled(False)
        self.render()
        self.job=InboxLoadJob(self.actor)
        self.job.signals.done.connect(self.finish_load)
        QThreadPool.globalInstance().start(self.job)
    @pyqtSlot(object,str)
    def finish_load(self,rows,error):
        self.job=None
        self.rows=rows;self.load_error=error
        self.refresh_button.setEnabled(True)
        self.render()
        if self._reload_again:
            self._reload_again=False
            self.reload()
    def render(self,*_):
        term=self.search.text().strip().casefold();index=self.filter.currentIndex()
        self.visible=[r for r in self.rows if (index==1 or index==0 and r[9] in (dao.PENDING,dao.CONTACTED) or index>=2 and r[9]==self.filter.currentText()) and term in " ".join(str(v or "") for v in r[:9]).casefold()]
        self.table.blockSignals(True);self.table.clearSelection();self.table.setCurrentCell(-1,-1)
        populate(self.table,[(f"#{r[0]}",r[1],r[2],r[4],r[5].strftime("%d/%m/%Y"),r[6].strftime("%H:%M"),r[9]) for r in self.visible])
        self.table.blockSignals(False)
        new=sum(r[9]==dao.PENDING for r in self.rows);contacted=sum(r[9]==dao.CONTACTED for r in self.rows)
        self.feedback.setText(self.load_error or f"{new} mới · {contacted} đã liên hệ · {len(self.visible)} kết quả")
        self.selection()
    def selected(self):
        i=self.table.currentRow();return self.visible[i] if 0<=i<len(self.visible) else None
    def selection(self):
        r=self.selected();active=bool(r and r[9] in (dao.PENDING,dao.CONTACTED))
        self.contact.setEnabled(active and r[9]==dao.PENDING);self.decline.setEnabled(active);self.convert_button.setEnabled(active and self.admin)
        self.info.setText("Chọn một yêu cầu để xem chi tiết." if not r else f"Địa điểm: {r[7]} · Ghi chú: {r[8] or '—'}"+(f" · Lịch #{r[11]}" if r[11] else "")+(f" · {r[12]}" if r[12] else ""))
    def mark(self,status):
        r=self.selected()
        if not r:return
        reason=""
        if status==dao.DECLINED:
            reason,ok=QInputDialog.getText(self,"Từ chối yêu cầu","Lý do từ chối")
            if not ok:return
        try:dao.mark(self.actor,r[0],status,reason)
        except ERRORS as e:QMessageBox.warning(self,"Yêu cầu",error_message(e))
        else:self.updated.emit(None)
        self.reload()
    def convert(self):
        r=self.selected()
        if not self.admin or not r:return
        try:matches=dao.customer_matches(self.actor,r[2])
        except ERRORS as e:QMessageBox.warning(self,"Yêu cầu",error_message(e));return
        dialog=QDialog(self.window());dialog.setWindowModality(Qt.WindowModality.WindowModal);dialog.setStyleSheet(self.styleSheet());dialog.setWindowTitle("Tạo lịch từ yêu cầu");dialog.setMinimumWidth(500)
        box=QVBoxLayout(dialog);box.addWidget(heading(r[4]));box.addWidget(note(f"{r[1]} · {r[2]} · Yêu cầu #{r[0]}"))
        form=QFormLayout();customer=QComboBox()
        if matches:
            customer.addItem("Chọn hồ sơ trùng số điện thoại",-1)
            for key,name in matches:customer.addItem(f"{name} · #{key}",key)
        else:customer.addItem("Tạo hồ sơ khách mới",None)
        day=date_field(max(r[5],dao.today()));start=time_field(r[6].hour,r[6].minute);end=time_field(min(23,r[6].hour+1),r[6].minute)
        place=QLineEdit(r[7],maxLength=255);comments=QPlainTextEdit(r[8] or "");comments.setFixedHeight(80)
        for title,w in (("Hồ sơ khách",customer),("Ngày chụp",day),("Bắt đầu",start),("Kết thúc",end),("Địa điểm",place),("Ghi chú",comments)):form.addRow(title,w)
        box.addLayout(form);feedback=note("Lịch mới ở trạng thái Chờ xác nhận; phân công nhân viên ở trang Lịch chụp.");box.addWidget(feedback)
        def save():
            if customer.currentData()==-1:feedback.setText("Chọn đúng hồ sơ khách trước khi lưu.");return
            try:key=dao.convert(self.actor,r[0],customer.currentData(),day.date().toPyDate(),start.time().toPyTime(),end.time().toPyTime(),place.text(),comments.toPlainText())
            except ERRORS as e:feedback.setText(error_message(e))
            else:
                self.updated.emit(day.date().toPyDate());dialog.accept()
                QMessageBox.information(self,"Đã tạo lịch",f"Lịch #{key} đã được tạo ở trạng thái Chờ xác nhận.")
        footer(box,dialog.reject,button("Tạo lịch",save,True))
        if dialog.exec()==QDialog.DialogCode.Accepted:self.reload()
