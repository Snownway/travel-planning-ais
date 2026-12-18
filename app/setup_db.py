import argparse
import os
import re
import sys
from datetime import datetime, timedelta

import db

SQL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sql")
DATA_DIR = os.path.join(SQL_DIR, "data")
OBJECTS_SCRIPT = "01_objects.sql"
DATA_NOW = datetime(2026, 10, 15, 12, 0)
DATE_COLUMNS = {"trips": ["departure_at", "arrival_at"], "bookings": ["created_at"],
                "payments": ["paid_at", "refunded_at"], "travelers": ["birth_date"],
                "passengers": ["registered_at"], "employees": ["created_at"]}
CSV_TABLES = ["transport_types", "cities", "booking_statuses", "seat_classes",
              "employees", "carriers", "passengers", "travelers", "vehicle_models", "vehicles",
              "vehicle_seats", "routes", "trips", "trip_prices", "bookings", "payments"]


def create_database(name):
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", name):
        raise SystemExit("Недопустимое имя базы данных")
    saved = db.DB_CONFIG["dbname"]
    db.DB_CONFIG["dbname"] = "postgres"
    conn = db.get_connection()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    cur.execute(f'CREATE DATABASE "{name}" ENCODING \'UTF8\' TEMPLATE template0')
    conn.close()
    db.DB_CONFIG["dbname"] = name
    return saved


def create_objects(cur):
    with open(os.path.join(SQL_DIR, OBJECTS_SCRIPT), encoding="utf-8") as f:
        cur.execute(f.read())
    print(f"{OBJECTS_SCRIPT}: выполнен")


def load_csv(cur):
    cur.execute("SET session_replication_role = replica")
    for table in CSV_TABLES:
        with open(os.path.join(DATA_DIR, table + ".csv"), "rb") as f:
            columns = f.readline().decode("utf-8-sig").strip()
            if not re.fullmatch(r"[a-z_]+(,[a-z_]+)*", columns):
                raise SystemExit(f"{table}.csv: неверная строка заголовка")
            cur.copy_expert(f"COPY {table} ({columns}) FROM STDIN WITH (FORMAT csv, ENCODING 'UTF8')", f)
        if columns.split(",")[0] == "id":
            cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), max(id)) FROM {table}")
        cur.execute(f"SELECT count(*) FROM {table}")
        print(f"{table}.csv: загружено строк — {cur.fetchone()[0]}")
    shift_dates(cur)
    cur.execute("SET session_replication_role = DEFAULT")


def shift_dates(cur, now=None):
    now = now or datetime.now()
    days = (now - DATA_NOW).days
    if days:
        for table, columns in DATE_COLUMNS.items():
            sets = ", ".join(f"{c} = {c} + %s * interval '1 day'" for c in columns)
            cur.execute(f"UPDATE {table} SET {sets}", (days,) * len(columns))
    cur.execute("UPDATE bookings b SET status_id = CASE WHEN b.status_id = 2 THEN 3 ELSE 4 END "
                "FROM trips t WHERE t.id = b.trip_id AND t.departure_at < now() AND b.status_id IN (1, 2)")
    print(f"даты тестовых данных сдвинуты на {days} дн.: условное «сейчас» {DATA_NOW:%d.%m.%Y %H:%M} "
          f"стало {DATA_NOW + timedelta(days=days):%d.%m.%Y %H:%M}")


def load_scripts():
    conn = db.get_connection()
    cur = conn.cursor()
    try:
        create_objects(cur)
        load_csv(cur)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=db.DB_CONFIG["dbname"])
    args = ap.parse_args()
    create_database(args.db)
    load_scripts()
    print("База данных", args.db, "готова.")
    sys.exit(0)
