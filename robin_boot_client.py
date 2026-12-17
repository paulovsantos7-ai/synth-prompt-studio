import subprocess, sys, time, atexit
from pathlib import Path
class RobinBoot:
    def __init__(self,binding):
        self.start=time.monotonic(); self.proc=None
        path=Path.home()/'.local/share/polia-ecosystem/robin/v1/robin_live.py'
        try: self.proc=subprocess.Popen([sys.executable,str(path),binding],stdin=subprocess.PIPE)
        except OSError as exc: print('[ROBIN]',exc,file=sys.stderr)
        atexit.register(self.close)
    def close(self):
        p=self.proc
        if p is None: return
        self.proc=None
        if p.stdin: p.stdin.close()
        print(f'[ROBIN] boot elapsed={time.monotonic()-self.start:.3f}s',flush=True)
