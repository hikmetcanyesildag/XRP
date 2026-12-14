from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QFrame
from app.ui.widgets import DropArea,qta_icon
from app.core.models import model_manager
from app.constants import MODELS

class HomePage(QWidget):
    def __init__(self,ctx):
        super().__init__()
        self.ctx=ctx
        l=QVBoxLayout(self)
        l.setContentsMargins(26,18,26,22)
        l.setSpacing(13)
        title=QLabel("Yeni transkript")
        title.setStyleSheet("font-size:26px;font-weight:700")
        l.addWidget(title)
        group=QFrame()
        group.setObjectName("card")
        box=QVBoxLayout(group)
        box.setContentsMargins(18,16,18,18)
        drop=DropArea()
        drop.files_dropped.connect(lambda paths:ctx.queue_page.add_files(paths))
        box.addWidget(drop)
        row=QHBoxLayout()
        row.addStretch()
        for label,icon,action in [
            ("Dosya seç","plus",lambda:ctx.queue_page.choose_files()),
            ("Klasör ekle","folder-open",lambda:ctx.queue_page.choose_folder()),
            ("Kuyruğu aç","list-ul",lambda:ctx.switch_page("queue"))]:
            b=QPushButton("  "+label)
            b.setIcon(qta_icon("fa5s."+icon,"#ffffff" if icon=="plus" else "#94a3bf"))
            if icon=="plus": b.setObjectName("primary")
            b.clicked.connect(action)
            row.addWidget(b)
        row.addStretch()
        box.addLayout(row)
        l.addWidget(group)
        for name,key,action in [("Kayıt ayarları","settings",lambda:ctx.switch_page("settings")),("Çıktı klasörü","folder",ctx.open_output_folder)]:
            card=QFrame()
            card.setObjectName("card")
            row=QHBoxLayout(card)
            row.setContentsMargins(18,13,18,13)
            col=QVBoxLayout()
            head=QLabel(name)
            head.setStyleSheet("font-weight:600;font-size:14px")
            col.addWidget(head)
            info=QLabel()
            info.setWordWrap(True)
            info.setStyleSheet("color:#899bb7")
            setattr(self,key,info)
            col.addWidget(info)
            row.addLayout(col,1)
            b=QPushButton("Düzenle" if key=="settings" else "Klasörü aç")
            b.clicked.connect(action)
            row.addWidget(b)
            l.addWidget(card)
        l.addStretch()
        self.refresh()
    def refresh(self):
        s=self.ctx.settings
        m=s.get("model")
        status="Hazır" if model_manager().is_downloaded(m) else "İndirme gerekli"
        self.settings.setText("   •   ".join([MODELS.get(m,{}).get("label",m),status,"Türkçe" if s.get("language")=="tr" else s.get("language")," + ".join(s.get("formats")).upper()]))
        self.folder.setText("Kaynak dosyanın yanında" if s.get("output_mode")=="source" else s.resolve_output_dir())
