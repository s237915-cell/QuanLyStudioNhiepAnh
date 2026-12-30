"""Statistics dashboard: real database aggregates and lightweight Qt charts."""
import csv
from datetime import timedelta
from collections import defaultdict
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor,QPainter,QPen,QFont
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QScrollArea,
    QProgressBar,QComboBox,QPushButton,QFileDialog,QMessageBox,QSizePolicy)
from giao_dien.goi_chup import format_price
from giao_dien.nhan_vien import ERRORS,error_message
from giao_dien.tai_chinh_ui import FINANCE_STYLE,Period,panel,metrics
from giao_dien.tong_quan import label
from xu_ly.bao_cao_dao import load_report

SECTIONS=(
    ("Thu chi",("Ngày","Đã thu (₫)","Đã chi (₫)","Chênh lệch (₫)")),
    ("Gói chụp",("Gói chụp","Số lịch còn hiệu lực")),
    ("Nhân viên",("Nhân viên","Số lịch được phân công")),
    ("Lịch chụp",("Trạng thái","Số lịch")),
    ("Album",("Trạng thái","Số album")),
    ("AI",("Kết quả kỹ thuật","Số ảnh")),
)
COLORS=("#55cfa0","#ff9279","#82b7f5","#ffb347","#b498ed")
def csv_cell(v):
    return "'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v

def cash_buckets(rows,start,end):
    days=(end-start).days+1
    if days<=14:
        key=lambda d:d
        caption=lambda d:d.strftime("%d/%m")
        dates=[start+timedelta(days=i) for i in range(days)]
    elif days<=93:
        key=lambda d:start+timedelta(days=((d-start).days//7)*7)
        caption=lambda d:d.strftime("%d/%m")
        dates=[start+timedelta(days=i) for i in range(0,days,7)]
    elif days<=730:
        key=lambda d:d.replace(day=1)
        caption=lambda d:d.strftime("%m/%y")
        dates=[];d=key(start)
        while d<=end:
            dates.append(d);d=(d.replace(day=28)+timedelta(days=4)).replace(day=1)
    else:
        key=lambda d:d.replace(month=1,day=1)
        caption=lambda d:str(d.year)
        dates=[start.replace(year=y,month=1,day=1) for y in range(start.year,end.year+1)]
    totals=defaultdict(lambda:[0,0])
    for day,inc,out,*_ in rows:
        g=totals[key(day)];g[0]+=inc;g[1]+=out or 0
    # Avoid hundreds of overlapping columns for unusually long requested periods.
    step=max(1,(len(dates)+23)//24)
    result=[]
    for i in range(0,len(dates),step):
        group=dates[i:i+step]
        result.append((caption(group[0]) if len(group)==1 else f"{caption(group[0])}–{caption(group[-1])}",
                       sum(totals[d][0] for d in group),sum(totals[d][1] for d in group)))
    return result

def short_money(x):
    if abs(x)>=1e9:return f"{x/1e9:.2f}".rstrip("0").rstrip(".").replace(".",",")+" tỷ"
    if abs(x)>=1e6:return f"{x/1e6:.2f}".rstrip("0").rstrip(".").replace(".",",")+" tr"
    if abs(x)>=1e3:return f"{x/1e3:.0f} k"
    return f"{x:.0f}"

class CashChart(QWidget):
    def __init__(self,rows,has_expenses):
        super().__init__();self.rows=rows;self.has_expenses=has_expenses
        self.setMinimumHeight(235);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
        self.setToolTip("\n".join(f"{n}: Thu {format_price(a)}"+(f" · Chi {format_price(b)}" if has_expenses else "") for n,a,b in rows))
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.rows:return
        x=66;y=10;w=max(1,self.width()-77);h=self.height()-42
        ymax=max(1,max(float(max(a,b if self.has_expenses else 0)) for _,a,b in self.rows))
        for i in range(5):
            yy=y+h-i*h/4
            p.setPen(QPen(QColor("#35363c")));p.drawLine(int(x),int(yy),int(x+w),int(yy))
            p.setPen(QColor("#b7b8bd"))
            p.drawText(QRectF(0,yy-9,x-8,18),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,short_money(ymax*i/4))
        slot=w/len(self.rows);bw=min(24,slot*.30 if self.has_expenses else slot*.52)
        for i,(name,a,b) in enumerate(self.rows):
            mid=x+(i+.5)*slot
            for j,(v,color) in enumerate(((a,COLORS[0]),(b,COLORS[1])) if self.has_expenses else ((a,COLORS[0]),)):
                height=max(0,float(v)/ymax*h)
                if height:
                    left=mid-bw-2 if self.has_expenses and j==0 else mid+2 if self.has_expenses else mid-bw/2
                    p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(color));p.drawRoundedRect(QRectF(left,y+h-height,bw,height),3,3)
            if i%max(1,int(64/slot)+1)==0 or i==len(self.rows)-1 and slot>=64:
                p.setPen(QColor("#b7b8bd"));p.drawText(QRectF(mid-slot/2,y+h+5,slot,23),Qt.AlignmentFlag.AlignCenter,name)
        p.end()

def ranked(title,subtitle,rows,colors,limit=None):
    card,box=panel(title);box.setSpacing(5);box.addWidget(label(subtitle,"moneyCaption"))
    if not rows or not any(v for _,v in rows):
        box.addWidget(label("Chưa có dữ liệu trong kỳ.","moneyCaption"));box.addStretch();return card
    peak=max(v for _,v in rows) or 1
    for i,(name,n) in enumerate(rows[:limit] if limit else rows):
        row=QHBoxLayout();row.addWidget(label(str(name)),1)
        num=label(str(n));num.setStyleSheet("font-weight:bold;color:#f0f0f2;");row.addWidget(num)
        box.addLayout(row)
        bar=QProgressBar();bar.setRange(0,1000);bar.setValue(round(n/peak*1000));bar.setTextVisible(False);bar.setFixedHeight(7)
        color=colors[i%len(colors)]
        bar.setStyleSheet(f"QProgressBar{{background:#303138;border:0;border-radius:3px;}} QProgressBar::chunk{{background:{color};border-radius:3px;}}")
        box.addWidget(bar)
    if limit and len(rows)>limit:box.addWidget(label(f"Top {limit} / {len(rows)} · Xuất CSV để xem đầy đủ.","moneyCaption"))
    box.addStretch()
    return card

def shares(rows):
    """Compute actual shares against total, not relative to largest group."""
    total=sum(n for _,n in rows)
    return total, [(name,n,n/total if total else 0) for name,n in rows]


def schedule_color(name):
    status=str(name).casefold()
    if "hủy" in status or "huỷ" in status:return "#ff9279"
    if status in ("đã chụp","đã hoàn thành","hoàn thành"):return "#55cfa0"
    if "xác nhận" in status and status.startswith("đã"):return "#82b7f5"
    if "chờ" in status:return "#ffb347"
    return "#b498ed"


class DonutChart(QWidget):
    def __init__(self, rows, colors, headline, subtitle):
        super().__init__()
        self.total,self.parts=shares(rows)
        self.colors=colors;self.headline=headline;self.subtitle=subtitle
        self.setMinimumSize(125,125);self.setMaximumHeight(152)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        self.setToolTip("\n".join(f"{name}: {n} ({f*100:.1f}%)" for name,n,f in self.parts))
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        size=min(self.width(),self.height())-22
        rect=QRectF((self.width()-size)/2,(self.height()-size)/2,size,size)
        p.setPen(QPen(QColor("#35363c"),11));p.drawEllipse(rect)
        last=0;start=90*16
        for i,(_,_,part) in enumerate(self.parts):
            if part<=0:continue
            end=last+part*5760
            span=round(end)-round(last)
            p.setPen(QPen(QColor(self.colors[i%len(self.colors)]),11))
            p.drawArc(rect,start-round(last),-span)
            last=end
        f=QFont(self.font());f.setBold(True);f.setPointSize(19);p.setFont(f);p.setPen(QColor("#f5f5f5"))
        p.drawText(QRectF(0,self.height()/2-23,self.width(),29),Qt.AlignmentFlag.AlignCenter,self.headline)
        f.setBold(False);f.setPointSize(9);p.setFont(f);p.setPen(QColor("#b2b4bd"))
        p.drawText(QRectF(0,self.height()/2+8,self.width(),18),Qt.AlignmentFlag.AlignCenter,self.subtitle)
        p.end()


def donut_panel(title, subtitle, rows, colors, headline, center_label):
    card,box=panel(title);box.addWidget(label(subtitle,"moneyCaption"))
    total,parts=shares(rows)
    box.addWidget(DonutChart(rows,colors,headline,center_label))
    for i,(name,n,fraction) in enumerate(parts):
        row=QHBoxLayout()
        dot=label("●");dot.setStyleSheet(f"color:{colors[i%len(colors)]};");row.addWidget(dot)
        row.addWidget(label(str(name)),1)
        pct=f"{fraction*100:.1f}".replace(".",",")
        row.addWidget(label(f"{n} · {pct}%" if total else str(n)))
        box.addLayout(row)
    if not total:box.addWidget(label("Chưa có dữ liệu trong kỳ.","moneyCaption"))
    box.addStretch()
    return card


def album_panel(rows):
    card,box=panel("Bàn giao album")
    box.addWidget(label("Trạng thái hiện tại của album tạo trong kỳ","moneyCaption"))
    total,parts=shares(rows)
    delivered=dict(rows).get("Đã bàn giao",0)
    number=label(f"{delivered}/{total}");number.setStyleSheet("font-size:23px;font-weight:bold;color:#55cfa0;");box.addWidget(number)
    bar=QProgressBar();bar.setRange(0,1000);bar.setValue(round(delivered/total*1000) if total else 0)
    bar.setTextVisible(False);bar.setFixedHeight(13);bar.setStyleSheet("QProgressBar{background:#303138;border:0;border-radius:6px;} QProgressBar::chunk{background:#55cfa0;border-radius:6px;}")
    box.addWidget(bar)
    for name,n,_ in parts:
        row=QHBoxLayout();row.addWidget(label(name),1);row.addWidget(label(str(n)));box.addLayout(row)
    if not total:box.addWidget(label("Chưa có album trong kỳ.","moneyCaption"))
    box.addStretch()
    return card


class ReportPage(QWidget):
    def __init__(self,actor):
        super().__init__();self.actor=actor;self.admin=actor.get("Quyen")=="Admin";self.report=None;self.loaded_period=None
        self.setStyleSheet(FINANCE_STYLE)
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(12)
        if not self.admin:
            root.addWidget(label("Trang Thống kê dành cho Admin.","overviewMuted"));root.addStretch();return
        controls=QHBoxLayout();self.period=Period(self.reload,self.invalidate);controls.addWidget(self.period,1)
        self.export_type=QComboBox();self.export_type.addItems(("Tất cả thống kê",*(s[0] for s in SECTIONS)));controls.addWidget(self.export_type)
        self.export=QPushButton("Xuất CSV");self.export.clicked.connect(self.export_current);controls.addWidget(self.export);root.addLayout(controls)
        row,self.kpi=metrics((("Đã thu","#55cfa0"),("Đã chi","#ff9279"),("Lịch chụp","#82b7f5"),("Album đã bàn giao","#b498ed")));root.addLayout(row)
        self.feedback=label("","moneyCaption");root.addWidget(self.feedback)
        self.scroll=QScrollArea(widgetResizable=True);root.addWidget(self.scroll,1)
        self.invalidate()
    def show_body(self,widget):
        old=self.scroll.takeWidget()
        if old:old.deleteLater()
        self.scroll.setWidget(widget)
    def invalidate(self):
        self.report=None;self.export.setEnabled(False)
        for w in self.kpi:w.setText("—")
        self.feedback.setText("Chọn khoảng ngày và bấm Áp dụng.")
        empty=QWidget(objectName="statsBody");layout=QVBoxLayout(empty);layout.addStretch();self.show_body(empty)
    def reload(self):
        if not self.admin:return
        self.invalidate();start,end=self.period.dates()
        try:self.report,received,spent=load_report(self.actor,start,end)
        except ERRORS as exc:self.feedback.setText(error_message(exc));return
        self.loaded_period=start,end
        cash,packages,staff,schedules,albums,ai=self.report
        for w,v in zip(self.kpi,(format_price(received),"—" if spent is None else format_price(spent),
                                 str(sum(n for _,n in schedules)),f"{dict(albums).get('Đã bàn giao',0)}/{sum(n for _,n in albums)}")):
            w.setText(v)
        self.feedback.setText("Thu chi theo ngày giao dịch · Lịch theo ngày chụp · Album và AI theo ngày tạo album"+
                              (" · Chưa có bảng chi phí" if spent is None else ""))
        body=QWidget(objectName="statsBody");grid=QGridLayout(body);grid.setContentsMargins(0,0,4,0);grid.setSpacing(12)
        for col in range(6):grid.setColumnStretch(col,1)
        frame,box=panel("Dòng tiền theo thời gian")
        difference=label("Chênh lệch thu − chi: "+("—" if spent is None else format_price(received-spent)))
        difference.setStyleSheet("color:#ffb347;font-weight:bold;font-size:16px;")
        box.addWidget(difference)
        legend=QHBoxLayout()
        for txt,col in (("●  Đã thu",COLORS[0]),("●  Đã chi",COLORS[1])):
            if txt.endswith("chi") and spent is None:continue
            lab=label(txt);lab.setStyleSheet(f"color:{col};");legend.addWidget(lab)
        legend.addStretch();legend.addWidget(label("Đồng · "+("Theo ngày" if (end-start).days<14 else "Theo nhóm 7 ngày" if (end-start).days<93 else "Theo tháng/năm"),"moneyCaption"));box.addLayout(legend)
        if cash:box.addWidget(CashChart(cash_buckets(cash,start,end),spent is not None))
        else:box.addWidget(label("Chưa có giao dịch trong kỳ.","moneyCaption"))
        grid.addWidget(frame,0,0,1,4)
        ai_total=sum(n for _,n in ai)
        ai_pass=dict(ai).get("Đạt kỹ thuật",0)
        percent=f"{ai_pass/ai_total*100:.1f}%".replace(".",",") if ai_total else "—"
        grid.addWidget(donut_panel("Kết quả phân tích AI","Ảnh trong album tạo trong kỳ · kết quả mới nhất",ai,
                                  ("#55cfa0","#ff9279","#82b7f5"),percent,"Đạt / tổng ảnh"),0,4,1,2)
        grid.addWidget(donut_panel("Tình trạng lịch chụp","Tất cả lịch theo ngày chụp trong kỳ",schedules,
                                  [schedule_color(name) for name,_ in schedules],str(sum(n for _,n in schedules)),"Lịch chụp"),1,0,1,3)
        grid.addWidget(album_panel(albums),1,3,1,3)
        grid.addWidget(ranked("Gói chụp được đặt nhiều","Số lịch còn hiệu lực",packages,("#ffb347",),5),2,0,1,3)
        grid.addWidget(ranked("Phân công nhân viên","Số lịch còn hiệu lực được giao",staff,("#82b7f5",),5),2,3,1,3)
        grid.setRowStretch(3,1);self.show_body(body);self.export.setEnabled(True)
    def export_current(self):
        if not self.report:return
        selection=self.export_type.currentIndex();start,end=self.loaded_period
        path,_=QFileDialog.getSaveFileName(self,"Xuất thống kê",f"thong_ke_{start}_{end}.csv","CSV (*.csv)")
        if not path:return
        if not path.lower().endswith(".csv"):path+=".csv"
        try:
            with open(path,"w",newline="",encoding="utf-8-sig") as f:
                w=csv.writer(f)
                indices=range(len(SECTIONS)) if selection==0 else [selection-1]
                if selection==0:w.writerow(["Nhóm thống kê","Từ ngày","Đến ngày","Chỉ tiêu","Giá trị 1","Tên giá trị 1","Giá trị 2","Tên giá trị 2","Giá trị 3","Tên giá trị 3"])
                for i in indices:
                    title,headers=SECTIONS[i]
                    if selection!=0:w.writerow(headers)
                    for row in self.report[i]:
                        values=[csv_cell(v) for v in row]
                        if selection==0:
                            fields=[x for v,name in zip(values[1:],headers[1:]) for x in (v,name)]
                            w.writerow([title,start,end,values[0],*fields,*([None]*(6-len(fields)))])
                        else:w.writerow(values)
            self.feedback.setText("Đã xuất thống kê CSV.")
        except OSError as exc:QMessageBox.warning(self,"Lỗi xuất CSV",str(exc))
