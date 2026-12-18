import subprocess, sys, time, atexit, threading
from pathlib import Path
class RobinBoot:
    def __init__(self,binding):
        self.start=time.monotonic(); self.proc=None
        path=Path.home()/'.local/share/polia-ecosystem/robin/v1/robin_live.py'
        try: self.proc=subprocess.Popen([sys.executable,str(path),binding],stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as exc: print('[ROBIN]',exc,file=sys.stderr)
        if self.proc is not None and self.proc.stdout is not None:
            threading.Thread(target=self._drain, args=(self.proc.stdout,), daemon=True).start()
        atexit.register(self.close)
    @staticmethod
    def _drain(stream):
        from synth_prompt.system.runtime_diagnostics import record
        with stream:
            for raw in stream:
                line=raw.decode("utf-8",errors="replace").rstrip()
                record("ROBIN", "WARN" if "error" in line.lower() or "failed" in line.lower() else "INFO", line)
                if sys.__stderr__ is not None:
                    print(line,file=sys.__stderr__,flush=True)
    def close(self):
        p=self.proc
        if p is None: return
        self.proc=None
        if p.stdin: p.stdin.close()
        print(f'[ROBIN] boot elapsed={time.monotonic()-self.start:.3f}s',flush=True)
