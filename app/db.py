import configparser
import datetime
import hashlib
import hmac
import os
from contextlib import contextmanager

import psycopg2

DB_CONFIG = {"host": "127.0.0.1", "port": "5432", "dbname": "travelplan", "user": "postgres", "password": ""}

_cp = configparser.ConfigParser()
_cp.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "db_config.ini"), encoding="utf-8")
if _cp.has_section("database"):
    DB_CONFIG.update({k: _cp.get("database", k) for k in DB_CONFIG if _cp.has_option("database", k)})
DB_CONFIG["password"] = os.environ.get("TRAVELPLAN_DB_PASSWORD", DB_CONFIG["password"])
DB_CONFIG["port"] = int(DB_CONFIG["port"])


class DbError(Exception):
    pass


CONSTRAINT_MESSAGES = {
    "uq_active_seat": "Это место только что заняли. Выберите, пожалуйста, другое место",
    "uq_active_traveler": "Этот пассажир уже записан на этот рейс",
    "uq_route": "Такой маршрут для этого вида транспорта уже есть",
    "uq_model": "Такая модель уже есть в списке моделей",
    "vehicles_reg_number_key": "Транспорт с таким номером уже зарегистрирован",
    "uq_passengers_login": "Такой логин уже занят",
    "uq_carriers_login": "Такой логин уже занят",
    "uq_employees_login": "Такой логин уже занят",
    "chk_route_cities": "Города отправления и прибытия должны различаться",
    "chk_model_text": "Марка и модель: только буквы, цифры, пробел, точка, дефис и «/», не только цифры",
    "vehicles_reg_number_check": "Номер транспорта: только буквы, цифры, пробел и дефис, хотя бы одна буква",
    "uq_city": "Такой город уже есть в списке",
    "transport_types_name_key": "Такой вид транспорта уже есть",
    "booking_statuses_name_key": "Такой статус уже есть",
    "seat_classes_name_key": "Такой класс мест уже есть",
    "carriers_name_key": "Перевозчик с таким названием уже зарегистрирован",
    "carriers_inn_key": "Перевозчик с таким ИНН уже зарегистрирован",
    "carriers_inn_check": "ИНН должен состоять из 10 или 12 цифр",
    "uq_traveler_doc": "Пассажир с таким документом уже сохранён",
    "chk_traveler_doc": "Номер документа указан неверно",
    "chk_trip_time": "Время прибытия должно быть позже времени отправления",
    "routes_distance_km_check": "Расстояние должно быть больше нуля",
}
SQLSTATE_MESSAGES = {
    "23505": "Такая запись уже существует",
    "23503": "Запись связана с другими данными, поэтому это действие выполнить нельзя",
    "23502": "Заполнены не все обязательные поля",
    "23514": "Введено недопустимое значение. Проверьте данные",
    "22001": "Введён слишком длинный текст",
    "22003": "Введено слишком большое число",
    "22007": "Дата или время указаны неверно",
    "22008": "Дата или время указаны неверно",
    "22P02": "Значение введено в неверном формате",
    "40001": "Данные одновременно изменил другой пользователь. Повторите действие",
    "40P01": "Данные одновременно изменил другой пользователь. Повторите действие",
}
CONNECTION_MESSAGE = ("Нет связи с базой данных. Проверьте, что сервер базы данных запущен, "
                      "или обратитесь к администратору")
GENERAL_MESSAGE = ("Не удалось выполнить действие. Повторите попытку; если ошибка повторится, "
                   "обратитесь к администратору")
TIMEOUT_MESSAGE = ("Отчёт за такой период формируется слишком долго. Выберите период короче "
                   "или повторите попытку позже")
HEAVY_TIMEOUT_S = 60
_LOG = os.path.join(os.path.expanduser("~"), ".travelplan", "errors.log")


def log_error(text):
    try:
        os.makedirs(os.path.dirname(_LOG), exist_ok=True)
        with open(_LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%d.%m.%Y %H:%M:%S} {text}\n")
    except OSError:
        pass


def _message(exc):
    diag = getattr(exc, "diag", None)
    state = getattr(diag, "sqlstate", None) or getattr(exc, "pgcode", None)
    if state == "P0001" and getattr(diag, "message_primary", None):
        return diag.message_primary
    log_error(f"{exc.__class__.__name__}: {exc}")
    if state == "57014":
        return TIMEOUT_MESSAGE
    constraint = getattr(diag, "constraint_name", None)
    if constraint in CONSTRAINT_MESSAGES:
        return CONSTRAINT_MESSAGES[constraint]
    if state in SQLSTATE_MESSAGES:
        return SQLSTATE_MESSAGES[state]
    if str(state or "").startswith(("08", "57", "53")) or isinstance(
            exc, (OSError, psycopg2.OperationalError, psycopg2.InterfaceError)):
        return CONNECTION_MESSAGE
    return GENERAL_MESSAGE


def get_connection(**options):
    return psycopg2.connect(**DB_CONFIG, **options)


class Row(tuple):
    def __new__(cls, values, index):
        obj = super().__new__(cls, values)
        obj._index = index
        return obj

    def __getitem__(self, key):
        if isinstance(key, str):
            key = self._index[key]
        return tuple.__getitem__(self, key)

    def get(self, key, default=None):
        i = self._index.get(key)
        return default if i is None else tuple.__getitem__(self, i)


def _rows(cur):
    if cur.description is None:
        return []
    index = {d[0]: i for i, d in reversed(list(enumerate(cur.description)))}
    return [Row(r, index) for r in cur.fetchall()]


_shared = None


def _connection():
    global _shared
    if _shared is None or _shared.closed:
        try:
            _shared = get_connection()
        except psycopg2.Error as exc:
            raise DbError(_message(exc)) from exc
    return _shared


def _rollback(conn):
    global _shared
    try:
        conn.rollback()
    except psycopg2.Error:
        conn.close()
        _shared = None


def run_query(query, params=None, fetch=True, commit=False):
    conn = _connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            result = _rows(cur) if fetch else None
        if commit:
            conn.commit()
        else:
            conn.rollback()
        return result
    except (psycopg2.Error, ValueError) as exc:
        _rollback(conn)
        raise DbError(_message(exc)) from exc


def one(query, params=None, commit=False):
    rows = run_query(query, params, commit=commit)
    return rows[0] if rows else None


@contextmanager
def transaction():
    conn = _connection()
    cur = conn.cursor()

    def execute(query, params=None):
        cur.execute(query, params or ())
        return _rows(cur)

    try:
        yield execute
        conn.commit()
    except (psycopg2.Error, ValueError) as exc:
        _rollback(conn)
        raise DbError(_message(exc)) from exc
    except BaseException:
        _rollback(conn)
        raise
    finally:
        cur.close()


def _readonly_connection(timeout_s):
    try:
        conn = get_connection(options=f"-c statement_timeout={int(timeout_s * 1000)}")
        conn.set_session(readonly=True)
        return conn
    except psycopg2.Error as exc:
        raise DbError(_message(exc)) from exc


@contextmanager
def separate_connection(timeout_s=HEAVY_TIMEOUT_S):
    conn = _readonly_connection(timeout_s)
    cur = conn.cursor()

    def query(sql, params=None):
        try:
            cur.execute(sql, params or ())
            return _rows(cur)
        except (psycopg2.Error, ValueError) as exc:
            raise DbError(_message(exc)) from exc

    try:
        yield query
    finally:
        conn.close()


@contextmanager
def stream_rows(sql, params=None, timeout_s=600, chunk=2000):
    conn = _readonly_connection(timeout_s)
    cur = conn.cursor(name="report_stream")
    cur.itersize = chunk

    def rows():
        try:
            cur.execute(sql, params or ())
            yield from cur
        except psycopg2.Error as exc:
            raise DbError(_message(exc)) from exc

    try:
        yield rows()
    finally:
        conn.close()


PBKDF2_ITERATIONS = 200_000
HASH_PREFIX = "pbkdf2_sha256"


def hash_password(raw):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"{HASH_PREFIX}${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


_DUMMY_HASH = hash_password(os.urandom(16).hex())


def check_password(raw, stored):
    try:
        prefix, iterations, salt, digest = (stored or _DUMMY_HASH).split("$")
        calc = hashlib.pbkdf2_hmac("sha256", (raw or "").encode("utf-8"), bytes.fromhex(salt), int(iterations))
    except ValueError:
        return False
    return prefix == HASH_PREFIX and stored is not None and hmac.compare_digest(calc.hex(), digest)


def like_pattern(text):
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
