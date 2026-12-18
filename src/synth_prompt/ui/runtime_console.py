"""On-demand local console and log viewer; no shell execution."""
from pathlib import Path
import sys, os, platform
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFontDatabase, QTextCursor
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QPlainTextEdit, QLineEdit, QComboBox, QApplication, QFileDialog)
from synth_prompt.system.runtime_diagnostics import journal, record

class RuntimeConsole(QWidget):
    visibility_changed = pyqtSignal(bool)
    def __init__(self, parent=None):
        super().__init__(parent); self.setObjectName('runtimeConsole')
        # SYNTH_SHELL_QA_V1: independent, scoped console palette.
        self.setProperty('skinLock', True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet('\nQWidget#runtimeConsole { background: #17252b; color: #e1e9e7; border: 0; border-top: 2px solid #557d80; }\nQWidget#runtimeConsole QLabel { background: transparent; color: #c4d9da; border: 0; font-weight: 600; }\nQWidget#runtimeConsole QPlainTextEdit, QWidget#runtimeConsole QLineEdit { background: #0c151b; color: #dceae7; border: 1px solid #435b65; border-radius: 4px; selection-background-color: #285d6b; selection-color: #ffffff; font-family: "DejaVu Sans Mono", monospace; }\nQWidget#runtimeConsole QPushButton, QWidget#runtimeConsole QComboBox { background: #243b44; color: #e2eae9; border: 1px solid #48616a; border-radius: 4px; padding: 3px 8px; }\nQWidget#runtimeConsole QPushButton:hover, QWidget#runtimeConsole QComboBox:hover { background: #35535d; }\nQWidget#runtimeConsole QPushButton:pressed { background: #101c23; }\nQWidget#runtimeConsole QPushButton:focus, QWidget#runtimeConsole QLineEdit:focus, QWidget#runtimeConsole QComboBox:focus { border: 1px solid #8ac5c3; }\nQWidget#runtimeConsole QComboBox QAbstractItemView { background: #17252b; color: #e2eae9; selection-background-color: #285d6b; selection-color: #ffffff; }\nQWidget#runtimeConsole QScrollBar:vertical { background: #17252b; width: 10px; margin: 0; }\nQWidget#runtimeConsole QScrollBar::handle:vertical { background: #526f79; min-height: 18px; border-radius: 3px; }\nQWidget#runtimeConsole QScrollBar::add-line:vertical, QWidget#runtimeConsole QScrollBar::sub-line:vertical { height: 0; }\n')
        self.setMinimumHeight(120)
        self.cursor=0; self.floor=0
        layout=QVBoxLayout(self); layout.setContentsMargins(8,4,8,4); layout.setSpacing(4)
        bar=QHBoxLayout(); bar.addWidget(QLabel('CONSOLE / LOGS'))
        self.filter=QComboBox(); self.filter.addItems(['Todos','Avisos e erros','Erros']); bar.addWidget(self.filter)
        self.filter.currentIndexChanged.connect(self.reload)
        bar.addStretch()
        for label,fn in [('Copiar',self.copy),('Exportar…',self.export),('Limpar visão',self.clear_view),('Fechar',self.hide)]:
            b=QPushButton(label); b.clicked.connect(fn); bar.addWidget(b)
        layout.addLayout(bar)
        self.output=QPlainTextEdit(); self.output.setReadOnly(True); self.output.setMinimumHeight(50)
        self.output.document().setMaximumBlockCount(2000)
        self.output.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)); layout.addWidget(self.output,1)
        self.cmd=QLineEdit(); self.cmd.setPlaceholderText('Comandos: help, status, path, clear'); self.cmd.returnPressed.connect(self.run_command); layout.addWidget(self.cmd)
        self.timer=QTimer(self); self.timer.setInterval(350); self.timer.timeout.connect(self.refresh)
    def showEvent(self,event):
        super().showEvent(event); self.refresh(); self.timer.start(); self.visibility_changed.emit(True)
    def hideEvent(self,event):
        self.timer.stop(); super().hideEvent(event); self.visibility_changed.emit(False)
    def refresh(self):
        j=journal()
        if j is None: return
        self.cursor,entries=j.since(max(self.cursor,self.floor)); f=self.filter.currentIndex()
        accepted={'WARN','WARNING','ERROR','CRITICAL','FATAL'} if f==1 else {'ERROR','CRITICAL','FATAL'}
        lines=[line for _,level,line in entries if f==0 or level in accepted]
        if lines:
            sb=self.output.verticalScrollBar(); follow=sb.value()>=sb.maximum()-3
            self.output.appendPlainText('\n'.join(lines))
            if follow: sb.setValue(sb.maximum())
    def reload(self,*_):
        self.output.clear(); self.cursor=self.floor; self.refresh()
    def clear_view(self):
        j=journal(); self.floor=j.since()[0] if j else 0; self.reload()
    def copy(self):
        QApplication.clipboard().setText(self.output.toPlainText())
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Exportar logs visíveis','synth-diagnostics.log','Logs (*.log);;Texto (*.txt)')
        if path:
            try: Path(path).write_text(self.output.toPlainText(),encoding='utf-8')
            except OSError as exc: record('CONSOLE','ERROR',str(exc))
    def run_command(self):
        cmd=self.cmd.text().strip().lower(); self.cmd.clear()
        if not cmd: return
        if cmd=='clear': self.clear_view(); return
        if cmd=='help': msg='help: comandos | status: ambiente | path: arquivo de log | clear: limpar visão'
        elif cmd=='path': msg=str(journal().path if journal() else 'indisponível')
        elif cmd=='status': msg=f'Python {platform.python_version()} | {platform.system()} | sessão={os.environ.get("XDG_SESSION_TYPE","?")} | pid={os.getpid()} | log={journal().path if journal() else None}'
        else: msg='Comando desconhecido. Use help. Este console não executa comandos de shell.'
        record('CONSOLE','INFO',msg); self.refresh()
