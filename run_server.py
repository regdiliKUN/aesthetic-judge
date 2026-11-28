import os
import sys
from pathlib import Path

# 用 pythonw（无控制台）启动时 stdout/stderr 是 None，改写到日志文件
if sys.stdout is None or sys.stderr is None:
    log = Path(__file__).resolve().parent / "data" / "server.log"
    log.parent.mkdir(exist_ok=True)
    f = open(log, "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = f

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.main import run

if __name__ == "__main__":
    run()
