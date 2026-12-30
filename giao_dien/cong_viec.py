from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,QComboBox,QLineEdit,QTextEdit,QDateEdit,QTableWidget,QTableWidgetItem,QDialog,QMessageBox,QHeaderView)
from xu_ly import cong_viec_dao as dao

STYLE='''QWidget{background:#101010;color:#f2f2f2;font-family:"Segoe UI";} QLineEdit,QTextEdit,QComboBox,QDateEdit{background:#202020;border:1px solid #414141;border-radius:8px;padding:8px;color:#f2f2f2;} QTableWidget{background:#171717;alternate-background-color:#222;color:#f2f2f2;border:1px solid #383838;border-radius:10px;gridline-color:#333;} QHeaderView::section{background:#292929;color:#edab4b;padding:9px;border:0;font-weight:700;} QPushButton{background:#292929;border:1px solid #49413a;border-radius:9px;padding:9px 14px;color:#f4eee5;} QPushButton:hover{border-color:#dc952f;color:#ffcb83;} QPushButton#primary{background:#dc952f;color:#17120c;font-weight:700;border:0;}'''

class TaskDialog(QDialog):
    def __init__(self, parent, people):
        super().__init__(parent); self.setWindowTitle('Giao công việc'); self.setMinimumWidth(470); self.setStyleSheet(STYLE)
        lay=QVBoxLayout(self); form=QFormLayout()
        self.title=QLineEdit(); self.desc=QTextEdit(); self.desc.setMaximumHeight(90)
        self.person=QComboBox(); self.person.addItem('Chưa phân công',None)
        for p in people: self.person.addItem(f'{p[1]} · {p[2]}',p[0])
        self.due=QDateEdit(QDate.currentDate().addDays(1)); self.due.setCalendarPopup(True); self.due.setDisplayFormat('dd/MM/yyyy')
        self.priority=QComboBox(); self.priority.addItems(dao.PRIORITIES)
        form.addRow('Tên công việc *',self.title); form.addRow('Mô tả',self.desc); form.addRow('Người phụ trách',self.person); form.addRow('Hạn hoàn thành',self.due); form.addRow('Mức ưu tiên',self.priority); lay.addLayout(form)
        row=QHBoxLayout(); row.addStretch(); cancel=QPushButton('Hủy'); save=QPushButton('Giao việc'); save.setObjectName('primary'); row.addWidget(cancel); row.addWidget(save); lay.addLayout(row)
        cancel.clicked.connect(self.reject); save.clicked.connect(self.accept)

from datetime import datetime, timedelta, timezone
from PyQt6.QtWidgets import QFrame, QScrollArea, QSizePolicy
from giao_dien.tong_quan import label


class CongViecPage(QWidget):
    def __init__(self, actor):
        super().__init__()
        self.actor = actor
        self.admin = actor.get("Quyen") == "Admin"
        self.rows = []
        self.setStyleSheet(STYLE + """
            QFrame#lane {background:#18191d; border-radius:12px;}
            QFrame#task {background:#25262b; border-radius:10px;}
            QLabel {background:transparent;}
            QScrollArea, QWidget#stack {background:transparent; border:0;}
            QPushButton#small {padding:6px; font-size:12px;}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(14)
        tools = QHBoxLayout()
        self.search = QLineEdit(placeholderText="Tìm việc, mô tả hoặc người phụ trách…")
        self.search.setClearButtonEnabled(True)
        self.filter = QComboBox()
        self.filter.addItems(["Tất cả", "Quá hạn", "Đến hạn hôm nay", "Chưa phân công", *dao.TASK_STATES])
        tools.addWidget(self.search,1)
        tools.addWidget(self.filter)
        refresh = QPushButton("Làm mới")
        refresh.clicked.connect(self.reload)
        tools.addWidget(refresh)
        if self.admin:
            create = QPushButton("+ Giao công việc",objectName="primary")
            create.clicked.connect(self.create)
            tools.addWidget(create)
        root.addLayout(tools)
        self.summary = label("")
        self.summary.setStyleSheet("color:#bcbec9;")
        root.addWidget(self.summary)
        board = QHBoxLayout()
        board.setSpacing(12)
        self.lanes = []
        for title, color in (("Chưa bắt đầu","#f0b258"),("Đang làm / chờ xác nhận","#8abaff"),
                             ("Đã kết thúc","#79d6ac")):
            lane = QFrame(objectName="lane")
            lane.setMinimumWidth(200)
            layout = QVBoxLayout(lane)
            heading = label(title)
            heading.setStyleSheet(f"color:{color};font-size:15px;font-weight:700;padding:6px;")
            layout.addWidget(heading)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            layout.addWidget(scroll,1)
            self.lanes.append((title,heading,scroll))
            board.addWidget(lane,1)
        root.addLayout(board,1)
        self.search.textChanged.connect(self.render)
        self.filter.currentIndexChanged.connect(self.render)
        self.error = ""
        self.render()

    def reload(self):
        try:
            self.rows = dao.tasks(self.actor)
            self.error = ""
        except Exception as exc:
            self.rows = []
            self.error = f"Chưa tải được công việc. {exc}"
        self.render()

    def render(self):
        today = datetime.now(timezone(timedelta(hours=7))).date()
        term = self.search.text().strip().casefold()
        choice = self.filter.currentText()
        groups = [[],[],[]]
        late_count = 0
        for r in self.rows:
            _,title,desc,person,due,priority,state = r[:7]
            if isinstance(due,datetime):
                due = due.date()
            if term not in " ".join((title,desc or "",person or "Chưa phân công")).casefold():
                continue
            done = state in ("Hoàn thành","Đã hủy")
            late = bool(not done and due and due < today)
            if choice not in ("Tất cả",state) and not (
                (choice=="Quá hạn" and late) or (choice=="Đến hạn hôm nay" and not done and due==today)
                or (choice=="Chưa phân công" and not person and not done)):
                continue
            late_count += int(late)
            groups[2 if done else 0 if state=="Chưa bắt đầu" else 1].append((r,due,late))
        total = sum(map(len,groups))
        completed = sum(r[6]=="Hoàn thành" for r,_,_ in groups[2])
        self.summary.setText(self.error or f"{total} công việc   ·   {late_count} quá hạn   ·   {completed} hoàn thành   ·   {len(groups[2])-completed} đã hủy")
        for (title, heading, scroll), group in zip(self.lanes,groups):
            heading.setText(f"{title}  ·  {len(group)}")
            container = QWidget(objectName="stack")
            stack = QVBoxLayout(container)
            stack.setContentsMargins(2,4,4,4)
            stack.setSpacing(10)
            if not group:
                hint = label("Chưa có việc ở cột này" if not self.error else "—")
                hint.setStyleSheet("color:#999ca7;padding:14px;")
                hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
                stack.addWidget(hint)
            for r,due,late in sorted(group,key=lambda x:not x[2]):
                card = QFrame(objectName="task")
                body = QVBoxLayout(card)
                body.setContentsMargins(12,12,12,12)
                body.setSpacing(8)
                state = label(r[6] + "  ·  " + r[5])
                color = "#ff978d" if r[5] in ("Cao","Khẩn cấp") and r[6] not in dao.TASK_STATES[-2:] else "#b8bdca"
                state.setStyleSheet(f"color:{color}; font-size:12px;")
                body.addWidget(state)
                name = label(r[1])
                name.setStyleSheet("font-size:16px; font-weight:700;")
                body.addWidget(name)
                body.addWidget(label(r[3] or "Chưa phân công"))
                deadline = label(("Quá hạn  ·  " if late else "Hạn  ·  ") + (due.strftime("%d/%m/%Y") if due else "—"))
                deadline.setStyleSheet("color:#ff948c;" if late else "color:#c7cad3;")
                body.addWidget(deadline)
                button = QPushButton("Chi tiết và cập nhật",objectName="small")
                button.clicked.connect(lambda checked, row=r:self.detail(row))
                body.addWidget(button)
                stack.addWidget(card)
            stack.addStretch()
            scroll.setWidget(container)

    def detail(self,r):
        dlg = QDialog(self)
        dlg.setWindowTitle("Công việc")
        dlg.setMinimumWidth(450)
        box = QVBoxLayout(dlg)
        box.addWidget(label(r[1]))
        box.addWidget(label((r[3] or "Chưa phân công")+"  ·  "+r[5]))
        desc = QTextEdit()
        desc.setReadOnly(True)
        desc.setPlainText(r[2] or "Chưa có mô tả.")
        box.addWidget(desc)
        state = QComboBox()
        state.addItems(dao.TASK_STATES if self.admin else tuple(x for x in dao.TASK_STATES if x!="Đã hủy" or r[6]=="Đã hủy"))
        state.setCurrentText(r[6])
        state.setEnabled(self.admin or r[6]!="Đã hủy")
        box.addWidget(state)
        buttons = QHBoxLayout()
        def submit(delete=False):
            try:
                if delete:
                    if QMessageBox.question(dlg,"Xóa công việc",f'Xóa “{r[1]}”?',
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                        return
                    dao.delete_task(self.actor,r[0])
                else:
                    dao.update_state(self.actor,r[0],state.currentText())
            except Exception as exc:
                QMessageBox.warning(dlg,"Chưa lưu được",str(exc))
                return
            dlg.accept()
        if self.admin:
            delete = QPushButton("Xóa")
            delete.setStyleSheet("color:#ff9696;")
            delete.clicked.connect(lambda:submit(True))
            buttons.addWidget(delete)
        buttons.addStretch()
        close = QPushButton("Đóng")
        close.clicked.connect(dlg.reject)
        buttons.addWidget(close)
        save = QPushButton("Cập nhật",objectName="primary")
        save.clicked.connect(lambda:submit())
        save.setEnabled(self.admin or r[6]!="Đã hủy")
        buttons.addWidget(save)
        box.addLayout(buttons)
        if dlg.exec():
            self.reload()

    def create(self):
        try:
            people = dao.employees(self.actor)
        except Exception as exc:
            QMessageBox.warning(self,"Chưa tải được nhân viên",str(exc))
            return
        d = TaskDialog(self,people)
        d.priority.setCurrentText("Bình thường")
        while d.exec():
            try:
                dao.create_task(self.actor,d.title.text(),d.desc.toPlainText(),d.person.currentData(),
                                d.due.date().toPyDate(),d.priority.currentText())
            except Exception as exc:
                QMessageBox.warning(self,"Chưa giao được",str(exc))
                continue
            self.search.clear()
            self.filter.setCurrentIndex(0)
            self.reload()
            break
