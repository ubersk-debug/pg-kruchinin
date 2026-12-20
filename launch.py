"""Локальный запуск учебного портала из Проводника."""
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

from library import Library

ROOT = Path(__file__).resolve().parent


def demo_users(db, *, initialize=False):
    """Сформировать входы из случайного ключа конкретной локальной копии."""
    import hmac
    path=db.path.with_suffix(".demo-key")
    if db.path.name!="library.sqlite3" or os.environ.get("LIBRARY_EMPTY")=="1":
        return []
    if initialize:
        key=secrets.token_bytes(32)
        with path.open("wb") as output:
            output.write(key)
        if os.name!="nt":
            path.chmod(0o600)
    else:
        if not path.is_file():
            return []
        key=path.read_bytes()
        if len(key)!=32:
            return []
    roles=[("admin","Администратор",None),
           ("director","Руководитель библиотеки",None),
           ("librarian","Библиотекарь",None)]
    roles.extend((f"reader{i:02}","Читатель",i) for i in range(1,21))
    return [(login,role,rid,hmac.new(key,login.encode(),"sha256").hexdigest()[:20])
            for login,role,rid in roles]


def prepare_demo(db):
    """Локальные учебные входы только для новой базы из штатного снимка."""
    if os.environ.get("LIBRARY_EMPTY")=="1" or db.path.name!="library.sqlite3":
        return False
    with db.connect(write=True) as conn:
        if conn.execute("SELECT 1 FROM staff LIMIT 1").fetchone():
            return False
        if [r[0] for r in conn.execute("SELECT id FROM readers ORDER BY id")]!=list(range(1,21)):
            return False
        for login,role,rid,password in demo_users(db, initialize=True):
            salt=secrets.token_bytes(16)
            conn.execute("INSERT INTO staff VALUES (?,?,?)",(login,salt,db.digest(password,salt)))
            conn.execute("INSERT INTO access VALUES (?,?,?)",(login,role,rid))
        conn.execute("INSERT OR IGNORE INTO settings VALUES ('demo_logins')")
    return True


def ready(url):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url+"_stcore/health",timeout=1) as response:
            return response.read(10)==b"ok"
    except OSError:
        return False


def main():
    import msvcrt
    work=os.environ.get("LIBRARY_EMPTY")=="1"
    path=Path(os.environ.get("LIBRARY_DB",ROOT/".library-data/library.sqlite3")).resolve()
    db=Library(path,ROOT/"data/staff_seed.json")
    db.initialize()
    marker=path.with_suffix(".port")
    lock=path.with_suffix(".lock").open("a+b")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        for _ in range(60):
            if marker.exists() and marker.read_text().isdigit():
                url="http://127.0.0.1:"+marker.read_text()+"/"
                if ready(url):
                    webbrowser.open(url)
                    return
            time.sleep(.5)
        sys.exit("Портал запускается. Проверьте первое окно запуска.")
    if not work and path==ROOT/".library-data/library.sqlite3":
        prepare_demo(db)
    preferred=8502 if work else 8501
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1",preferred))
        except OSError:
            sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}/"
    marker.write_text(str(port))
    print("Библиотека ·",url,"\nНе закрывайте это окно во время работы.")
    server=subprocess.Popen([sys.executable,"-m","streamlit","run","app.py","--server.headless=true",
        "--server.address=127.0.0.1",f"--server.port={port}","--browser.gatherUsageStats=false"],cwd=ROOT)
    try:
        for _ in range(120):
            if server.poll() is not None:
                sys.exit("Сервер остановился. Проверьте сообщения выше.")
            if ready(url):
                webbrowser.open(url)
                break
            time.sleep(.5)
        else:
            print("Если вкладка не открылась, перейдите по адресу",url)
        sys.exit(server.wait())
    finally:
        lock.close()


if __name__=="__main__":
    main()
