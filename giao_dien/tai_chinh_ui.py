from datetime import datetime,timedelta,timezone
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import QFrame,QHBoxLayout,QVBoxLayout,QComboBox,QDateEdit,QPushButton
from giao_dien.tong_quan import STYLE,label

FINANCE_STYLE = STYLE + """
QFrame#moneyCard {background:#1c1d21;border:1px solid #363940;border-radius:12px;}
QLabel#moneyHeading {color:#f5f5f5;font-size:16px;font-weight:bold;}
QLabel#moneyCaption {color:#b2b4bd;font-size:13px;}
QLabel#overviewMuted {color:#b2b4bd;}
QPushButton {padding:8px 11px;background:#25262b;border:1px solid #40414a;border-radius:8px;}
QPushButton#overviewPrimary {background:#ffb347;color:#17130d;border:1px solid #ffb347;}
QPushButton:checked {background:#3b2d1c;border-color:#e7a54c;color:#ffd28d;}
QPushButton:disabled {color:#777;background:#232327;border-color:#34343a;}
QLineEdit,QDateEdit,QComboBox {padding:7px;background:#24252a;border:1px solid #42434a;border-radius:7px;}
QScrollArea{background:#121212;border:none;}
QWidget#statsBody{background:#101010;}
QTableWidget{background:#1a1b1e;alternate-background-color:#232429;border:1px solid #35363d;selection-background-color:#3c3020;}
QTableWidget {font-size:13px;}
QHeaderView::section {padding:7px;color:#bfc0c8;background:#282a30;font-weight:bold;border:none;}
"""


def today():
    d=datetime.now(timezone(timedelta(hours=7))).date()
    return QDate(d.year,d.month,d.day)


def panel(title=None):
    card=QFrame(objectName="moneyCard")
    box=QVBoxLayout(card)
    box.setContentsMargins(14,12,14,12)
    box.setSpacing(8)
    if title:
        box.addWidget(label(title,"moneyHeading"))
    return card,box


def metrics(specs):
    row=QHBoxLayout();row.setSpacing(12);values=[]
    for title,color in specs:
        frame,box=panel()
        box.addWidget(label(title,"moneyCaption"))
        value=label("—")
        value.setStyleSheet(f"color:{color};font-weight:bold;font-size:23px;")
        value.setMinimumHeight(30)
        box.addWidget(value);row.addWidget(frame,1);values.append(value)
    return row,values


class Period(QFrame):
    def __init__(self, apply, invalidate):
        super().__init__()
        bar=QHBoxLayout(self);bar.setContentsMargins(0,0,0,0);bar.setSpacing(7)
        self.presets=QComboBox();self.presets.addItems(("Tháng này","Tuần này","Quý này","Năm nay","Tùy chọn"))
        bar.addWidget(self.presets)
        d=today()
        self.start=QDateEdit(d.addDays(1-d.day()),calendarPopup=True,displayFormat="dd/MM/yyyy")
        self.end=QDateEdit(d,calendarPopup=True,displayFormat="dd/MM/yyyy")
        for name,field in (("Từ",self.start),("Đến",self.end)):
            bar.addWidget(label(name,"moneyCaption"));bar.addWidget(field)
            field.dateChanged.connect(self.manual)
        self.invalidate_callback=invalidate
        self.apply_callback=apply
        self.presets.currentIndexChanged.connect(self.preset)
        self.apply=QPushButton("Áp dụng");self.apply.clicked.connect(apply);bar.addWidget(self.apply)
        bar.addStretch()
    def manual(self,*_):
        self.presets.blockSignals(True);self.presets.setCurrentIndex(4);self.presets.blockSignals(False)
        self.invalidate_callback()
    def preset(self,i):
        if i==4: return
        d=today()
        start=d.addDays(1-d.dayOfWeek()) if i==1 else QDate(d.year(),d.month() if i==0 else ((d.month()-1)//3)*3+1 if i==2 else 1,1)
        for w,v in ((self.start,start),(self.end,d)):
            w.blockSignals(True);w.setDate(v);w.blockSignals(False)
        self.apply_callback()
    def dates(self):
        return self.start.date().toPyDate(), self.end.date().toPyDate()
