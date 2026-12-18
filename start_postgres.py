import os
import subprocess
import sys
import time

PGH = os.path.join(os.environ.get("USERPROFILE", ""), "travelplan_tools")
BIN = os.path.join(PGH, "pgsql", "bin")
NO_WINDOW = 0x08000000


def ready():
    exe = os.path.join(BIN, "pg_isready.exe")
    return subprocess.run([exe, "-h", "127.0.0.1", "-p", "5433", "-t", "1"], capture_output=True,
                          creationflags=NO_WINDOW).returncode == 0


def main():
    if not os.path.exists(os.path.join(BIN, "pg_ctl.exe")):
        print("Портативный PostgreSQL не найден — считаем, что сервер работает как служба.")
        return
    if ready():
        print("Сервер PostgreSQL уже работает (порт 5433).")
        return
    print("Запуск сервера PostgreSQL...")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    subprocess.Popen(
        [os.path.join(BIN, "pg_ctl.exe"), "-D", os.path.join(PGH, "pgdata"),
         "-l", os.path.join(PGH, "pg.log"), "-o", "-p 5433", "start"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        startupinfo=si, creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP)
    for _ in range(120):
        time.sleep(0.5)
        if ready():
            print("Сервер PostgreSQL запущен.")
            return
    print("Не удалось дождаться запуска сервера, см. файл", os.path.join(PGH, "pg.log"))
    sys.exit(1)


if __name__ == "__main__":
    main()
