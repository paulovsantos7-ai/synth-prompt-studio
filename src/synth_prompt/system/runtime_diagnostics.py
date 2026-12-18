"""Bounded local runtime diagnostics. No Qt dependency until explicitly installed."""
from __future__ import annotations
import os, sys, threading, logging, datetime
from collections import deque
from pathlib import Path
from logging.handlers import RotatingFileHandler

class Journal:
    def __init__(self, path=None, capacity=2000):
        self.lock=threading.RLock(); self.entries=deque(maxlen=capacity); self.seq=0
        self.path=path; self.sink=None
        if path is not None:
            try:
                path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                fd=os.open(path,os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600); os.close(fd)
                self.sink=RotatingFileHandler(path,maxBytes=2*1024*1024,backupCount=2,encoding='utf-8')
                self.sink.setFormatter(logging.Formatter('%(message)s'))
                self.sink.handleError=lambda record: None  # never recurse into captured stderr
            except OSError:
                self.path=None
    def add(self, source, level, message):
        with self.lock:
            for line in str(message).splitlines():
                if not line.strip(): continue
                line=line[:8192]; self.seq+=1
                stamp=datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]
                formatted=f'[{stamp}] [{level}] [{source}] {line}'
                self.entries.append((self.seq,level,formatted))
                if self.sink:
                    rec=logging.LogRecord('synth.runtime',logging.INFO,'',0,formatted,(),None)
                    self.sink.handle(rec)
    def since(self, cursor=0):
        with self.lock: return self.seq, [e for e in self.entries if e[0]>cursor]

_JOURNAL=None
_QT_HANDLER=None
class Tee:
    def __init__(self, original, source, level):
        self.original=original; self.source=source; self.level=level; self.partial=''; self.lock=threading.RLock()
    def write(self, text):
        with self.lock:
            n=self.original.write(text) if self.original is not None else len(text)
            self.partial+=text
            while '\n' in self.partial:
                line,self.partial=self.partial.split('\n',1); record(self.source,self.level,line)
            if len(self.partial)>8192:
                record(self.source,self.level,self.partial); self.partial=''
            return n
    def flush(self):
        with self.lock:
            if self.partial: record(self.source,self.level,self.partial); self.partial=''
            if self.original is not None: self.original.flush()
    def __getattr__(self,name): return getattr(self.original,name)

def journal(): return _JOURNAL

def record(source,level,message):
    if _JOURNAL is not None: _JOURNAL.add(source,level,message)

def install_capture():
    global _JOURNAL
    if _JOURNAL is not None: return _JOURNAL
    base=Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'synth-prompt'/'logs'
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    _JOURNAL=Journal(base/f'session-{stamp}-{os.getpid()}.log')
    sys.stdout=Tee(sys.stdout,'STDOUT','INFO'); sys.stderr=Tee(sys.stderr,'STDERR','WARN')
    record('BOOT','INFO',f'Runtime diagnostics active · pid={os.getpid()}')
    return _JOURNAL

def install_qt_capture():
    global _QT_HANDLER
    if _QT_HANDLER is not None: return
    from PyQt6.QtCore import qInstallMessageHandler, QtMsgType
    levels={QtMsgType.QtDebugMsg:'DEBUG',QtMsgType.QtInfoMsg:'INFO',QtMsgType.QtWarningMsg:'WARN',QtMsgType.QtCriticalMsg:'ERROR',QtMsgType.QtFatalMsg:'FATAL'}
    def handler(kind,context,message):
        category=getattr(context,'category',None) or 'qt'
        record(str(category),levels.get(kind,'INFO'),message)
        # Preserve existing Qt handler / terminal visibility without duplicating via Tee.
        if previous[0] is not None: previous[0](kind,context,message)
        elif sys.__stderr__ is not None:
            sys.__stderr__.write(f'{category}: {message}\n'); sys.__stderr__.flush()
    previous=[None]; _QT_HANDLER=handler; previous[0]=qInstallMessageHandler(handler)
