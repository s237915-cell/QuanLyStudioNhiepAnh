import csv
import json
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLineEdit,QComboBox,
    QDateEdit,QFileDialog,QMessageBox,QButtonGroup,QHeaderView,QDialog,QPlainTextEdit,QSplitter)
from giao_dien.tai_chinh_ui import FINANCE_STYLE,Period,metrics,today,panel
from giao_dien.tong_quan import label,table,populate
from giao_dien.goi_chup import format_price,parse_price
from giao_dien.ho_so_studio import PaymentPage
from giao_dien.nhan_vien import ERRORS,error_message
from xu_ly import tai_chinh_dao as dao

TX_HEADERS=("Ngày","Loại / Danh mục","Khách / Nội dung","Số tiền","Phương thức")
TX_EXPORT=("Ngày","Loại","Danh mục","Khách / Nội dung","Tham chiếu","Số tiền","Phương thức")
DEBT_HEADERS=("Hợp đồng","Khách hàng","Gói chụp","Tổng tiền","Đã thu","Còn thu")

def safe_csv(v):
    return "'"+v if isinstance(v,str) and v.lstrip().startswith(("=", "+", "-", "@")) else v

class ThuChiPage(QWidget):
    def __init__(self, account):
        super().__init__()
        self.account=account
        self.admin=account.get("Quyen")=="Admin"
        self.data=None;self.visible=[];self.tab=0
        self.setStyleSheet(FINANCE_STYLE)
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(12)
        if not self.admin:
            root.addWidget(label("Trang tài chính dành cho Admin.","overviewMuted"));root.addStretch();return
        self.payment=PaymentPage(account);self.payment.setParent(self);self.payment.hide()
        self.payment.reload=self.reload
        top=QHBoxLayout();self.period=Period(self.reload,self.invalidate);top.addWidget(self.period,1)
        self.history=QPushButton("Lịch sử chỉnh sửa");self.history.clicked.connect(self.show_history)
        self.export=QPushButton("Xuất CSV");self.export.clicked.connect(self.export_csv);top.addWidget(self.export)
        root.addLayout(top)
        row,self.kpi=metrics((("Đã thu trong kỳ","#55cfa0"),("Đã chi trong kỳ","#ff9279"),("Chênh lệch thu - chi","#ffb347"),("Còn phải thu · Hiện tại","#82b7f5")))
        root.addLayout(row)
        bar=QHBoxLayout();self.tabs=QButtonGroup(self);self.tabs.setExclusive(True)
        for i,name in enumerate(("Tất cả giao dịch","Khoản thu","Khoản chi","Công nợ")):
            b=QPushButton(name,checkable=True);self.tabs.addButton(b,i);bar.addWidget(b)
            if i==0:b.setChecked(True)
        bar.addStretch();bar.addWidget(self.history);self.tabs.idClicked.connect(self.set_tab);root.addLayout(bar)
        controls=QHBoxLayout()
        self.search=QLineEdit(placeholderText="Tìm khách hàng, nội dung, hợp đồng…");controls.addWidget(self.search,1)
        self.method=QComboBox();self.method.addItems(("Tất cả phương thức",*PaymentPage.METHODS));controls.addWidget(self.method)
        self.add_in=QPushButton("+ Ghi nhận thu",objectName="overviewPrimary");self.add_in.clicked.connect(lambda:self.create());controls.addWidget(self.add_in)
        self.add_out=QPushButton("+ Ghi nhận chi");self.add_out.clicked.connect(self.add_expense);controls.addWidget(self.add_out)
        root.addLayout(controls)
        self.feedback=label("","moneyCaption");root.addWidget(self.feedback)
        content=QSplitter(Qt.Orientation.Horizontal)
        self.listing=table(TX_HEADERS)
        self.listing.verticalHeader().setDefaultSectionSize(58)
        self.listing.setWordWrap(True)
        content.addWidget(self.listing)
        card,side=panel("Chi tiết giao dịch")
        card.setMinimumWidth(245)
        self.detail_amount=label("—");self.detail_amount.setStyleSheet("font-size:24px;font-weight:bold;color:#ffb347;")
        side.addWidget(self.detail_amount)
        self.detail=label("","moneyCaption");self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        side.addWidget(self.detail)
        side.addStretch()
        self.edit=QPushButton("Sửa giao dịch");self.edit.clicked.connect(self.edit_transaction);side.addWidget(self.edit)
        self.delete=QPushButton("Hủy giao dịch nhập sai");self.delete.clicked.connect(self.void_transaction);side.addWidget(self.delete)
        self.pay=QPushButton("Ghi nhận thanh toán",objectName="overviewPrimary");self.pay.clicked.connect(self.pay_debt);side.addWidget(self.pay)
        content.addWidget(card);content.setStretchFactor(0,3);content.setStretchFactor(1,1)
        content.setCollapsible(0,False);content.setCollapsible(1,False);content.setSizes([750,300])
        root.addWidget(content,1)
        self.search.textChanged.connect(self.render);self.method.currentIndexChanged.connect(self.render)
        self.listing.itemSelectionChanged.connect(self.selection)
        self.invalidate()
    def set_tab(self,i):
        self.tab=i;self.render()
    def invalidate(self):
        self.data=None
        for w in self.kpi:w.setText("—")
        self.render()
        self.feedback.setText("Chọn khoảng ngày và bấm Áp dụng.")
    def reload(self):
        if not self.admin:return
        self.invalidate()
        try:self.data=dao.load_ledger(self.account,*self.period.dates())
        except ERRORS as e:self.feedback.setText(error_message(e));return
        received,spent=self.data["received"],self.data["spent"]
        outstanding=sum(r[4]-r[5] for r in self.data["debts"])
        for w,v in zip(self.kpi,(received,spent,None if spent is None else received-spent,outstanding)):
            w.setText("—" if v is None else format_price(v))
        self.render()
    def render(self,*_):
        if not self.admin:return
        debt=self.tab==3; self.method.setEnabled(not debt)
        self.method.setVisible(not debt)
        term=self.search.text().strip().casefold()
        data=self.data
        rows=[] if data is None else data["debts" if debt else "rows"]
        if not debt:
            if self.tab in (1,2):rows=[r for r in rows if r[0]==("Thu" if self.tab==1 else "Chi")]
            if self.method.currentIndex():rows=[r for r in rows if r[6]==self.method.currentText()]
        self.visible=[r for r in rows if term in " ".join(str(x or "") for x in r).casefold()]
        heads=DEBT_HEADERS if debt else TX_HEADERS
        self.listing.blockSignals(True)
        self.listing.clearSelection();self.listing.setCurrentCell(-1,-1)
        self.listing.setColumnCount(len(heads));self.listing.setHorizontalHeaderLabels(heads)
        header=self.listing.horizontalHeader();header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents)
        if not debt:
            header.setSectionResizeMode(3,QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(4,QHeaderView.ResizeMode.ResizeToContents)
        cells=[(r[1],r[2],r[3],format_price(r[4]),format_price(r[5]),format_price(r[4]-r[5])) if debt else
               (r[2].strftime("%d/%m/%Y"),r[0]+" · "+r[3],r[4],("+" if r[0]=="Thu" else "−")+format_price(r[5]),r[6]) for r in self.visible]
        populate(self.listing,cells)
        for i,r in enumerate(self.visible):
            for j in ((5,) if debt else (1,3)):
                self.listing.item(i,j).setForeground(QColor("#ffb347" if debt else "#55cfa0" if r[0]=="Thu" else "#ff9279"))
        if self.visible:self.listing.selectRow(0)
        self.listing.blockSignals(False)
        if data is not None:
            info=(f"{len(self.visible)} hợp đồng còn thu · Tổng {format_price(sum(r[4]-r[5] for r in self.visible))} · Công nợ hiện tại, không giới hạn theo ngày" if debt else
                  f"{len(self.visible)} giao dịch · Theo khoảng thời gian đã chọn")
            if not self.visible:info="Không có dữ liệu phù hợp · "+info
            if data["spent"] is None:info+=" · Chưa có bảng chi phí"
            self.feedback.setText(info)
        self.export.setEnabled(data is not None);self.add_out.setEnabled(data is not None and data["spent"] is not None)
        self.add_in.setEnabled(True)
        self.selection()
    def selected(self):
        i=self.listing.currentRow()
        return self.visible[i] if 0<=i<len(self.visible) else None
    def selection(self):
        r=self.selected();debt=self.tab==3
        self.edit.setVisible(not debt);self.edit.setEnabled(bool(r and not debt))
        self.delete.setVisible(not debt);self.delete.setEnabled(bool(r and not debt))
        self.pay.setVisible(debt);self.pay.setEnabled(bool(r and debt))
        if not r:
            self.detail_amount.setText("—")
            self.detail.setText("Chọn hợp đồng cần thu tiền." if debt else "Chọn một giao dịch để xem chi tiết hoặc chỉnh sửa.")
            return
        amount=r[4]-r[5] if debt else r[5]
        self.detail_amount.setText(format_price(amount) if debt else ("+" if r[0]=="Thu" else "−")+format_price(amount))
        color="#ffb347" if debt else "#55cfa0" if r[0]=="Thu" else "#ff9279"
        self.detail_amount.setStyleSheet(f"font-size:24px;font-weight:bold;color:{color};")
        self.detail.setText(
            f"{r[2]}\n{r[3]}\n{r[1]}\n\nTổng hợp đồng: {format_price(r[4])}\nĐã thu: {format_price(r[5])}\nCòn phải thu: {format_price(amount)}"
            if debt else f"{r[4]}\n{r[0]} · {r[3]}\n\nNgày: {r[2].strftime('%d/%m/%Y')}\nPhương thức: {r[6]}\n{'Tham chiếu' if r[0]=='Thu' else 'Người ghi nhận'}: {r[7]}\n\nGhi chú: {r[8] or '—'}")
    def create(self,*,booking_id=None,dialog_parent=None,contract_id=None):
        if not self.admin:return None
        return self.payment.create(booking_id=booking_id,dialog_parent=dialog_parent or self,contract_id=contract_id)
    def pay_debt(self):
        r=self.selected()
        if r and self.tab==3:self.create(booking_id=r[6],contract_id=r[0])
    def add_expense(self):
        if not self.data or self.data["spent"] is None:return
        day=QDateEdit(today(),calendarPopup=True,displayFormat="dd/MM/yyyy")
        cat=QComboBox();cat.addItems(dao.EXPENSE_CATEGORIES)
        content=QLineEdit(placeholderText="Ví dụ: In album khách hàng",maxLength=500)
        amount=QLineEdit(placeholderText="Ví dụ: 500.000",maxLength=25)
        method=QComboBox();method.addItems(PaymentPage.METHODS)
        def submit():
            dao.add_expense(self.account,day.date().toPyDate(),cat.currentText(),content.text().strip(),parse_price(amount.text()),method.currentText())
            return True
        self.payment.dialog("Ghi nhận khoản chi",(("Ngày chi",day),("Danh mục",cat),("Nội dung",content),("Số tiền (₫)",amount),("Phương thức",method)),submit,parent=self)
    def edit_transaction(self):
        r=self.selected()
        if not r or self.tab==3:return
        kind,key=r[:2]
        try:original=dao.get_transaction(self.account,kind,key)
        except ERRORS as e:QMessageBox.warning(self,"Không mở được giao dịch",error_message(e));return
        category=QComboBox();category.addItems(dao.PAYMENT_CATEGORIES if kind=="Thu" else dao.EXPENSE_CATEGORIES)
        current_category=(original[6] or "").partition(":")[0] if kind=="Thu" else original[1]
        valid_categories=dao.PAYMENT_CATEGORIES if kind=="Thu" else dao.EXPENSE_CATEGORIES
        category.setCurrentText(current_category if current_category in valid_categories else "Khoản thu khác" if kind=="Thu" else "Khác")
        amount=QLineEdit(format_price(original[4] if kind=="Thu" else original[3]).replace(" ₫",""),maxLength=25)
        method=QComboBox();method.addItems(dao.METHODS);current_method=original[5] if kind=="Thu" else original[4];method.setCurrentText(current_method if current_method in dao.METHODS else "Khác")
        raw=(original[6] or "") if kind=="Thu" else (original[2] or "")
        if kind=="Thu":
            prefix,sep,rest=raw.partition(":")
            if sep and prefix in dao.PAYMENT_CATEGORIES:raw=rest.strip()
        note=QLineEdit(raw,maxLength=255 if kind=="Thu" else 500)
        reason=QLineEdit(placeholderText="Lý do thay đổi (bắt buộc)",maxLength=500)
        def submit():
            dao.change_transaction(self.account,kind,key,original,reason.text(),amount=parse_price(amount.text()),method=method.currentText(),category=category.currentText(),content=note.text().strip())
            return True
        self.payment.dialog("Sửa giao dịch (giữ nguyên ngày và liên kết)",(("Danh mục",category),("Số tiền (₫)",amount),("Phương thức",method),("Nội dung",note),("Lý do",reason)),submit,parent=self)

    def void_transaction(self):
        r=self.selected()
        if not r or self.tab==3:return
        kind,key=r[:2]
        try:original=dao.get_transaction(self.account,kind,key)
        except ERRORS as e:QMessageBox.warning(self,"Không mở được giao dịch",error_message(e));return
        reason=QLineEdit(placeholderText="Ví dụ: nhập nhầm giao dịch",maxLength=500)
        current_amount=original[4] if kind=="Thu" else original[3]
        def submit():
            if not reason.text().strip():raise ValueError("Nhập lý do hủy.")
            if QMessageBox.question(self,"Xác nhận hủy giao dịch",f"Hủy {kind.lower()} {format_price(current_amount)}? Số tiền sẽ không còn trong thu chi; nhật ký giữ bản ghi trước khi hủy. Đây không phải hoàn tiền khách.")!=QMessageBox.StandardButton.Yes:
                raise ValueError("Chưa xác nhận hủy.")
            dao.change_transaction(self.account,kind,key,original,reason.text())
            return True
        self.payment.dialog("Hủy giao dịch nhập sai",(("Giao dịch",label(f"{r[4]} · {format_price(current_amount)}")),("Lý do",reason)),submit,parent=self)

    def show_history(self):
        try:rows=dao.transaction_history(self.account)
        except ERRORS as e:QMessageBox.warning(self,"Lịch sử chỉnh sửa",error_message(e));return
        dialog=QDialog(self);dialog.setWindowTitle("Lịch sử chỉnh sửa giao dịch");dialog.resize(860,500)
        layout=QVBoxLayout(dialog);layout.addWidget(label("100 thay đổi gần nhất · Chọn dòng để xem nội dung trước và sau.","moneyCaption"))
        listing=table(("Thời gian","Thao tác","Mã giao dịch","Tài khoản"))
        populate(listing,[(r[0].strftime("%d/%m/%Y %H:%M") if r[0] else "—",r[1],f"#{r[3]}",r[4]) for r in rows]);layout.addWidget(listing,1)
        detail=QPlainTextEdit();detail.setReadOnly(True);layout.addWidget(detail,1)
        def show():
            i=listing.currentRow()
            if not 0<=i<len(rows):detail.clear();return
            raw=rows[i][5] or ""
            try:
                record=json.loads(raw)
                names={"MaHD":"Mã hợp đồng","MaKH":"Mã khách","MaLich":"Mã lịch","NgayThanhToan":"Ngày thu","NgayChi":"Ngày chi","SoTien":"Số tiền","PhuongThuc":"Phương thức","GhiChu":"Ghi chú","DanhMuc":"Danh mục","NoiDung":"Nội dung","MaNV":"Mã nhân viên"}
                def describe(snapshot):
                    if snapshot is None:return "Đã hủy giao dịch"
                    return "\n".join(f"{names.get(k,k)}: {v if v is not None else '—'}" for k,v in snapshot.items())
                if isinstance(record,dict) and "truoc" in record and "sau" in record:
                    detail.setPlainText(f"Lý do: {record.get('ly_do','—')}\n\nTRƯỚC\n{describe(record['truoc'])}\n\nSAU\n{describe(record['sau'])}")
                else:detail.setPlainText(raw)
            except (ValueError,TypeError):detail.setPlainText(raw)
        listing.itemSelectionChanged.connect(show)
        if rows:listing.selectRow(0)
        else:detail.setPlainText("Chưa có thay đổi giao dịch.")
        close=QPushButton("Đóng");close.clicked.connect(dialog.accept);layout.addWidget(close)
        dialog.exec()

    def export_csv(self):
        if self.data is None:return
        path,_=QFileDialog.getSaveFileName(self,"Xuất giao dịch","cong_no.csv" if self.tab==3 else "thu_chi.csv","CSV (*.csv)")
        if not path:return
        if not path.lower().endswith(".csv"):path+=".csv"
        try:
            with open(path,"w",newline="",encoding="utf-8-sig") as f:
                w=csv.writer(f);w.writerow(DEBT_HEADERS if self.tab==3 else (*TX_EXPORT,"Ghi chú"))
                for r in self.visible:
                    row=(r[1],r[2],r[3],r[4],r[5],r[4]-r[5]) if self.tab==3 else (r[2],r[0],r[3],r[4],r[7],r[5],r[6],r[8])
                    w.writerow([safe_csv(v) for v in row])
            self.feedback.setText(f"Đã xuất {len(self.visible)} dòng.")
        except OSError as e:QMessageBox.warning(self,"Lỗi xuất CSV",str(e))
