import configparser
import getpass
import os
import sys

import psycopg2

import db

INI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db_config.ini")
MIN_VERSION = 130000


def connect_error(cfg):
    try:
        conn = psycopg2.connect(**{**cfg, "dbname": "postgres"}, connect_timeout=5)
    except psycopg2.Error as e:
        return str(e).strip() or "сервер отклонил подключение"
    except UnicodeDecodeError:
        return "неверный пароль или имя пользователя"
    version = conn.server_version
    conn.close()
    if version < MIN_VERSION:
        sys.exit(f"Нужен PostgreSQL 13 или новее, на сервере установлена версия {version // 10000}.")
    return None


def ask(cfg):
    print("Введите параметры вашего сервера PostgreSQL (Enter оставляет значение в скобках).")
    cfg["host"] = input(f"Адрес сервера [{cfg['host']}]: ").strip() or cfg["host"]
    while True:
        port = input(f"Порт [{cfg['port']}]: ").strip() or str(cfg["port"])
        if port.isdigit() and 0 < int(port) < 65536:
            cfg["port"] = int(port)
            break
        print("Порт должен быть числом от 1 до 65535.")
    cfg["user"] = input(f"Пользователь [{cfg['user']}]: ").strip() or cfg["user"]
    cfg["password"] = getpass.getpass(f"Пароль пользователя {cfg['user']} (символы не отображаются): ")


def save(cfg):
    cp = configparser.ConfigParser()
    cp["database"] = {k: str(v).replace("%", "%%") for k, v in cfg.items()}
    with open(INI, "w", encoding="utf-8") as f:
        cp.write(f)


def main():
    cfg = dict(db.DB_CONFIG)
    err = connect_error(cfg)
    if err and cfg["port"] != 5432:
        cfg["port"] = 5432
    while err:
        print(f"\nНе удалось подключиться к PostgreSQL: {err}")
        ask(cfg)
        err = connect_error(cfg)
    if cfg != db.DB_CONFIG:
        save(cfg)
        print("Параметры подключения сохранены в app\\db_config.ini")
    print("Подключение к PostgreSQL установлено.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nНастройка прервана.")
