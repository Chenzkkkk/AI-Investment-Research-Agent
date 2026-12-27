"""Run the loopback workspace and stop only services owned by this launcher."""

import http.client
import json
import os
import threading
import time
import uuid
from pathlib import Path
import socket
import subprocess
import sys
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "logs" / "workspace-session.json"
URL = "http://127.0.0.1:8501/"


def available(port):
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) != 0


def healthy():
    conn = http.client.HTTPConnection("127.0.0.1", 8501, timeout=1)
    try:
        conn.request("GET", "/api/health")
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(4096)).get("service") == "zhiheng-web"
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def open_workspace():
    import webbrowser

    for _ in range(80):
        if healthy():
            webbrowser.open(URL)
            return
        time.sleep(0.25)


def active_instance():
    import psutil

    try:
        row = json.loads(RUN.read_text(encoding="utf-8"))
        if abs(psutil.Process(row["pid"]).create_time() - row["start"]) < 0.01:
            return uuid.UUID(row["session"]).hex
    except (OSError, ValueError, TypeError, KeyError, AttributeError, psutil.Error):
        pass
    return None


def stop_workspace():
    session = active_instance()
    if not session:
        print("当前项目没有由启动脚本管理的服务。")
        return 0
    # Local file handshake, never a shutdown route exposed to web pages.
    (RUN.parent / ("workspace-" + session + ".stop")).touch()
    for _ in range(60):
        if active_instance() != session:
            print("本项目的工作台和配套工具已停止。")
            return 0
        time.sleep(0.2)
    print("停止请求已发出，仍在等待当前处理结束。")
    return 1


def serve(listener):
    import psutil
    from . import server as api

    server = uvicorn.Server(
        uvicorn.Config(api.app, host="127.0.0.1", port=8501, log_level="info", access_log=False)
    )
    session = uuid.uuid4().hex
    signal = RUN.parent / ("workspace-" + session + ".stop")
    finished = threading.Event()

    def watch():
        while not finished.wait(0.5):
            if signal.exists():
                server.should_exit = True
                return

    RUN.write_text(
        json.dumps({"pid": os.getpid(), "start": psutil.Process().create_time(), "session": session}),
        encoding="utf-8",
    )
    threading.Thread(target=watch, daemon=True).start()
    try:
        server.run(sockets=[listener])
    finally:
        finished.set()
        if api._runner is not None:
            api._runner.shutdown()
        signal.unlink(missing_ok=True)


def main():
    os.chdir(ROOT)
    if "--stop" in sys.argv:
        return stop_workspace()
    if "--status" in sys.argv:
        ready = healthy() and active_instance()
        print("知衡正在运行 " + URL if ready else "当前项目的知衡服务未启动。")
        return 0 if ready else 1
    # Reserve the port before starting a sidecar or writing our session file.
    # Two simultaneous double-clicks cannot start two workers.
    listener = socket.socket()
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", 8501))
    except OSError:
        listener.close()
        if active_instance() and healthy():
            print("知衡已经启动 " + URL)
            if "--open" in sys.argv:
                open_workspace()
            return 0
        print("8501 已由其他进程使用，请先核对已有服务。")
        return 1
    child = None
    log = None
    logdir = RUN.parent
    logdir.mkdir(exist_ok=True)
    if available(8502):
        log = (logdir / "professional-tools.log").open("a", encoding="utf-8")
        environment = dict(os.environ, ZH_PROFESSIONAL_TOOLS_ONLY="1")
        child = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(ROOT / "app.py"),
                "--server.address",
                "127.0.0.1",
                "--server.port",
                "8502",
                "--server.headless",
                "true",
                "--browser.gatherUsageStats",
                "false",
            ],
            cwd=ROOT,
            env=environment,
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    print("知衡研究室 " + URL)
    print("专业工具 http://127.0.0.1:8502" if child else "8502 已经被占用，本次未启动专业工具。")
    print("按 Ctrl+C 或运行 start_agent.bat --stop 可停止本项目的服务。")
    try:
        if "--open" in sys.argv:
            threading.Thread(target=open_workspace, daemon=True).start()
        serve(listener)
    finally:
        listener.close()
        if child and child.poll() is None:
            child.terminate()
            child.wait(timeout=10)
        if log:
            log.close()
        if active_instance() and json.loads(RUN.read_text(encoding="utf-8"))["pid"] == os.getpid():
            RUN.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
