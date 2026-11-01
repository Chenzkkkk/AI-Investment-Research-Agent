"""Launch the new presentation and retain the original professional tools separately."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import uvicorn

ROOT=Path(__file__).resolve().parents[1]


def available(port):
    with socket.socket() as probe:
        return probe.connect_ex(('127.0.0.1',port))!=0


def main():
    os.chdir(ROOT)
    if not available(8501):
        print('8501 已有服务运行。请先关闭现有网页服务，再启动新版知衡。')
        return 1
    child=None
    log=None
    if available(8502):
        logdir=ROOT/'logs';logdir.mkdir(exist_ok=True)
        log=(logdir/'professional-tools.log').open('a',encoding='utf-8')
        environment=dict(os.environ,ZH_PROFESSIONAL_TOOLS_ONLY='1')
        child=subprocess.Popen([sys.executable,'-m','streamlit','run',str(ROOT/'app.py'),
            '--server.address','127.0.0.1','--server.port','8502','--server.headless','true','--browser.gatherUsageStats','false'],
            cwd=ROOT,env=environment,stdout=log,stderr=log,stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print('知衡研究室：http://127.0.0.1:8501  /  专业工具：http://127.0.0.1:8502')
    try:
        uvicorn.run('web.server:app',host='127.0.0.1',port=8501,log_level='info')
    finally:
        if child and child.poll() is None:child.terminate()
        if log:log.close()
    return 0


if __name__=='__main__':raise SystemExit(main())
