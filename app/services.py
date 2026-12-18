import re
import time
from datetime import date, datetime, timedelta

import validators as V
from db import (DbError, check_password, hash_password, like_pattern, one, run_query, separate_connection,
                stream_rows, transaction)

ST_BOOKED, ST_PAID, ST_USED, ST_CANCELLED, ST_REFUND = 1, 2, 3, 4, 5
PAY_METHODS = ("Карта", "СБП", "Наличные")
CL_ECONOMY, CL_COMFORT, CL_BUSINESS = 1, 2, 3
CLASS_NAMES = {CL_ECONOMY: "Эконом", CL_COMFORT: "Комфорт", CL_BUSINESS: "Бизнес"}
ROLE_PASSENGER, ROLE_CARRIER, ROLE_ADMIN, ROLE_ACCOUNTANT = "passenger", "carrier", "admin", "accountant"
EMPLOYEE_ROLES = {"Администратор": ROLE_ADMIN, "Бухгалтер": ROLE_ACCOUNTANT}
MODEL_SQL = ("(CASE WHEN m.model_name ILIKE m.manufacturer || ' %%' THEN m.model_name "
             "ELSE m.manufacturer || ' ' || m.model_name END)")
PRICE_PER_KM = (0.5, 40.0)


def _like(text):
    return like_pattern(text or "")


MAX_ATTEMPTS = 5
LOCK_SECONDS = 60
_failures = {}


def _check_attempts(key):
    left = _failures.get(key, (0, 0.0))[1] - time.monotonic()
    if left > 0:
        raise DbError(f"Слишком много неудачных попыток. Повторите через {int(left) + 1} с")


def _failed_attempt(key):
    count = _failures.get(key, (0, 0.0))[0] + 1
    _failures[key] = (0, time.monotonic() + LOCK_SECONDS) if count >= MAX_ATTEMPTS else (count, 0.0)


LOGIN_SQL = (
    "SELECT CASE role WHEN 'Администратор' THEN 'admin' ELSE 'accountant' END, employee_id, full_name, "
    "       password_hash, NOT is_active, FALSE FROM employee_by_login(%s) "
    "UNION ALL "
    "SELECT 'carrier', id, name, password_hash, FALSE, is_deleted FROM carriers WHERE lower(login) = lower(%s) "
    "UNION ALL "
    "SELECT 'passenger', p.id, COALESCE(t.last_name || ' ' || t.first_name, p.login), p.password_hash, "
    "       p.is_blocked, p.is_deleted "
    "FROM passengers p LEFT JOIN travelers t ON t.passenger_id = p.id AND t.is_self AND t.is_saved "
    "WHERE lower(p.login) = lower(%s) LIMIT 1")


def authenticate(login, password):
    login = (login or "").strip()[:50]
    key = ("login", login.lower())
    _check_attempts(key)
    row = one(LOGIN_SQL, (login, login, login))
    if not check_password(password, row[3] if row else None):
        _failed_attempt(key)
        raise DbError("Неверный логин или пароль")
    _failures.pop(key, None)
    role, uid, name, _, blocked, deleted = row
    if deleted:
        raise DbError("Учётная запись удалена. Обратитесь к администратору сервиса")
    if blocked:
        raise DbError("Учётная запись заблокирована. Обратитесь к администратору сервиса")
    return role, uid, name


def register_passenger(login, password, repeat=None):
    login, password = V.login(login), V.password(password, repeat)
    return one("INSERT INTO passengers(login, password_hash) VALUES (%s, %s) RETURNING id",
               (login, hash_password(password)), commit=True)[0]


PASSWORD_TABLES = {ROLE_PASSENGER: "passengers", ROLE_CARRIER: "carriers",
                   ROLE_ADMIN: "employees", ROLE_ACCOUNTANT: "employees"}


def change_password(role, user_id, old, new, repeat=None):
    table = PASSWORD_TABLES[role]
    key = ("password", table, user_id)
    _check_attempts(key)
    new = V.password(new, repeat)
    row = one(f"SELECT password_hash FROM {table} WHERE id = %s", (user_id,))
    if not check_password(old, row[0] if row else None):
        _failed_attempt(key)
        raise DbError("Текущий пароль указан неверно")
    _failures.pop(key, None)
    if new == old:
        raise DbError("Новый пароль совпадает с текущим — придумайте другой")
    run_query(f"UPDATE {table} SET password_hash = %s WHERE id = %s",
              (hash_password(new), user_id), fetch=False, commit=True)


def reset_password(admin_id, role, user_id, new_password, repeat=None):
    _require_admin(admin_id)
    new_password = V.password(new_password, repeat)
    if one(f"UPDATE {PASSWORD_TABLES[role]} SET password_hash = %s WHERE id = %s RETURNING id",
           (hash_password(new_password), user_id), commit=True) is None:
        raise DbError("Учётная запись не найдена. Обновите список")


def cities():
    return run_query("SELECT id, name, region FROM cities ORDER BY name")


def transport_types():
    return run_query("SELECT id, name, description FROM transport_types ORDER BY id")


def seat_classes():
    return run_query("SELECT id, name, markup_pct, description FROM seat_classes ORDER BY id")


def statuses():
    return run_query("SELECT id, name, description FROM booking_statuses ORDER BY id")


def set_markup(admin_id, class_id, markup_pct):
    _require_admin(admin_id)
    one("SELECT set_class_markup(%s, %s)", (class_id, markup_pct), commit=True)


DICTIONARIES = {
    "transport_types": {
        "title": "Виды транспорта",
        "fields": [("name", "Название", 30), ("description", "Описание", 500)],
        "readonly": ("name",),
        "fixed": True,
        "fixed_reason": "Виды транспорта используются в логике системы (схема салона, расчёт времени в пути)",
        "used_by": ("carriers", "transport_type_id"),
    },
    "cities": {
        "title": "Города",
        "fields": [("name", "Название", 100), ("region", "Регион", 100)],
        "used_by": ("routes", "from_city_id", "to_city_id"),
    },
    "booking_statuses": {
        "title": "Статусы бронирования",
        "fields": [("name", "Название", 30), ("description", "Описание", 500)],
        "readonly": ("name",),
        "fixed": True,
        "fixed_reason": "Статусы бронирования используются в логике системы",
        "used_by": ("bookings", "status_id"),
    },
}


def dict_rows(key, text=""):
    spec = DICTIONARIES[key]
    cols = ", ".join(f for f, _, _ in spec["fields"])
    first = spec["fields"][0][0]
    return run_query(f"SELECT id, {cols} FROM {key} WHERE (%s = '' OR search_norm({first}) LIKE search_norm(%s)) ORDER BY id",
                     (text or "", _like(text)))


def dict_save(admin_id, key, values, row_id=None):
    _require_admin(admin_id)
    spec = DICTIONARIES[key]
    fields = [f for f, _, _ in spec["fields"] if f not in spec.get("readonly", ())]
    params = [values.get(f) or None for f in fields]
    if row_id is None:
        if spec.get("fixed"):
            raise DbError(spec["fixed_reason"] + " — добавлять новые записи нельзя")
        cols = ", ".join(fields)
        marks = ", ".join(["%s"] * len(fields))
        run_query(f"INSERT INTO {key}({cols}) VALUES ({marks})", params, fetch=False, commit=True)
    else:
        sets = ", ".join(f"{f} = %s" for f in fields)
        run_query(f"UPDATE {key} SET {sets} WHERE id = %s", params + [row_id],
                  fetch=False, commit=True)


def dict_usage(key, row_id):
    table, *cols = DICTIONARIES[key]["used_by"]
    cond = " OR ".join(f"{c} = %s" for c in cols)
    return one(f"SELECT count(*) FROM {table} WHERE {cond}", [row_id] * len(cols))[0]


def dict_delete(admin_id, key, row_id):
    _require_admin(admin_id)
    if DICTIONARIES[key].get("fixed"):
        raise DbError(DICTIONARIES[key]["fixed_reason"] + " — удалять записи нельзя")
    n = dict_usage(key, row_id)
    if n:
        raise DbError(f"Эта запись используется в других данных ({n}) — удалить её нельзя")
    run_query(f"DELETE FROM {key} WHERE id = %s", (row_id,), fetch=False, commit=True)


def search_trips(from_id, to_id, day, type_id=None, count=1):
    return run_query(
        "SELECT s.trip_id, s.trip_number, s.carrier, s.transport, s.departure_at, "
        "       s.arrival_at, s.duration, s.min_price, s.free, m.seats_total, "
        "       " + MODEL_SQL + " AS model "
        "FROM search_trips(%s, %s, %s, %s) s "
        "JOIN trips t ON t.id = s.trip_id JOIN vehicles v ON v.id = t.vehicle_id "
        "JOIN vehicle_models m ON m.id = v.model_id "
        "WHERE s.free >= %s",
        (from_id, to_id, day, type_id, count))


def price_calendar(from_id, to_id, day, type_id=None, days=3):
    return run_query("SELECT day, min_price, trips_count FROM price_calendar(%s, %s, %s, %s, %s)",
                     (from_id, to_id, day, days, type_id))


def search_transfer(from_id, to_id, day, count=1):
    return run_query(
        "SELECT s.first_trip, s.second_trip, s.transfer_city, s.departure_at, s.arrival_at, "
        "       s.total_time, s.total_price, t1.trip_number, t2.trip_number, "
        "       c1.name, c2.name, t1.arrival_at, t2.departure_at "
        "FROM search_with_transfer(%s, %s, %s, %s) s "
        "JOIN trips t1 ON t1.id = s.first_trip JOIN trips t2 ON t2.id = s.second_trip "
        "JOIN vehicles v1 ON v1.id = t1.vehicle_id JOIN vehicles v2 ON v2.id = t2.vehicle_id "
        "JOIN carriers c1 ON c1.id = v1.carrier_id JOIN carriers c2 ON c2.id = v2.carrier_id "
        "LIMIT 30", (from_id, to_id, day, count))


def trip_info(trip_id):
    return one(
        "SELECT t.id, t.trip_number, c.name AS carrier, tt.name AS transport, tt.id AS transport_id, "
        "       t.departure_at, t.arrival_at, " + MODEL_SQL + " AS model, "
        "       m.seats_total, cf.name AS city_from, ct.name AS city_to, free_seats(t.id) AS free "
        "FROM trips t JOIN vehicles v ON v.id = t.vehicle_id JOIN vehicle_models m ON m.id = v.model_id "
        "JOIN carriers c ON c.id = v.carrier_id JOIN transport_types tt ON tt.id = c.transport_type_id "
        "JOIN routes r ON r.id = t.route_id "
        "JOIN cities cf ON cf.id = r.from_city_id JOIN cities ct ON ct.id = r.to_city_id "
        "WHERE t.id = %s", (trip_id,))


def trip_classes(trip_id):
    return run_query(
        "SELECT p.class_id, sc.name, class_price(p.trip_id, p.class_id) AS price, "
        "       (SELECT count(*) FROM trips t JOIN vehicle_seats s ON s.vehicle_id = t.vehicle_id "
        "         WHERE t.id = p.trip_id AND s.class_id = p.class_id) AS seats, "
        "       free_seats(p.trip_id, p.class_id) AS free "
        "FROM trip_prices p JOIN seat_classes sc ON sc.id = p.class_id "
        "WHERE p.trip_id = %s ORDER BY p.class_id", (trip_id,))


def trip_seats(trip_id):
    rows = run_query("SELECT seat_number, class_id, taken FROM trip_seat_map(%s)", (trip_id,))
    return {r[0]: (r[1], r[2]) for r in rows}


def transfer_seats(trip_id, count):
    by_class = {}
    for num, (cls, taken) in sorted(trip_seats(trip_id).items()):
        if not taken:
            by_class.setdefault(cls, []).append(num)
    for cls in sorted(by_class):
        if len(by_class[cls]) >= count:
            return by_class[cls][:count]
    return None


DOC_TYPES = ("Паспорт РФ", "Свидетельство о рождении")
OWN_TRAVELER = "traveler_id IN (SELECT id FROM travelers WHERE passenger_id = %s)"
TRAVELER_COLS = "id, last_name, first_name, middle_name, full_name, birth_date, doc_type, doc_number, is_self"


def _save_traveler(ex, passenger_id, t):
    if t["doc_type"] not in DOC_TYPES:
        raise DbError("Выберите тип документа из списка")
    is_self, save = bool(t.get("is_self")), bool(t.get("save"))
    if is_self and save:
        ex("UPDATE travelers SET is_saved = FALSE WHERE passenger_id = %s AND is_self AND is_saved "
           "AND NOT (doc_type = %s AND doc_number = %s)", (passenger_id, t["doc_type"], t["doc_number"]))
    row = ex("INSERT INTO travelers(passenger_id, last_name, first_name, middle_name, birth_date, doc_type, "
             "                      doc_number, is_self, is_saved) "
             "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
             "ON CONFLICT (passenger_id, doc_type, doc_number) DO UPDATE SET "
             "  last_name = EXCLUDED.last_name, first_name = EXCLUDED.first_name, "
             "  middle_name = EXCLUDED.middle_name, birth_date = EXCLUDED.birth_date, "
             "  is_self = EXCLUDED.is_self, is_saved = travelers.is_saved OR EXCLUDED.is_saved "
             "RETURNING id",
             (passenger_id, t["last_name"], t["first_name"], t.get("middle_name") or None, t["birth_date"],
              t["doc_type"], t["doc_number"], is_self, save))
    return row[0][0]


def saved_travelers(passenger_id):
    return run_query(f"SELECT {TRAVELER_COLS} FROM saved_travelers(%s)", (passenger_id,))


def profile_data(passenger_id):
    return one(f"SELECT {TRAVELER_COLS} FROM travelers WHERE passenger_id = %s AND is_self AND is_saved",
               (passenger_id,))


def save_profile_data(passenger_id, data):
    with transaction() as ex:
        return _save_traveler(ex, passenger_id, dict(data, is_self=True, save=True))


def save_traveler(passenger_id, data, traveler_id=None):
    with transaction() as ex:
        if traveler_id is not None:
            rows = ex("SELECT doc_type, doc_number FROM travelers WHERE id = %s AND passenger_id = %s "
                      "FOR UPDATE", (traveler_id, passenger_id))
            if not rows:
                raise DbError("Эти данные уже удалены. Обновите страницу")
            if (rows[0][0], rows[0][1]) != (data["doc_type"], data["doc_number"]):
                ex("UPDATE travelers SET is_saved = FALSE WHERE id = %s", (traveler_id,))
        return _save_traveler(ex, passenger_id, dict(data, save=True))


def forget_traveler(passenger_id, traveler_id):
    with transaction() as ex:
        rows = ex("SELECT (SELECT count(*) FROM bookings b WHERE b.traveler_id = t.id) FROM travelers t "
                  "WHERE t.id = %s AND t.passenger_id = %s FOR UPDATE", (traveler_id, passenger_id))
        if not rows:
            raise DbError("Эти данные уже удалены. Обновите страницу")
        if rows[0][0]:
            ex("UPDATE travelers SET is_saved = FALSE WHERE id = %s", (traveler_id,))
        else:
            ex("DELETE FROM travelers WHERE id = %s", (traveler_id,))


def passenger_profile(passenger_id):
    return one("SELECT id, login, phone, email, registered_at FROM passengers WHERE id = %s", (passenger_id,))


def update_contacts(passenger_id, phone, email):
    run_query("UPDATE passengers SET phone = %s, email = %s WHERE id = %s",
              (phone or None, email or None, passenger_id), fetch=False, commit=True)


def passenger_stats(passenger_id):
    return one(
        "SELECT count(*) FILTER (WHERE b.status_id = %s) AS trips, "
        "       COALESCE(sum(b.price_at_moment) FILTER (WHERE b.status_id IN (%s, %s)), 0) AS spent, "
        "       count(*) FILTER (WHERE b.status_id IN (%s, %s) AND t.departure_at >= now()) AS upcoming, "
        f"       (SELECT route_name_at_moment FROM bookings WHERE {OWN_TRAVELER} "
        "         GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1) AS favourite "
        f"FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.{OWN_TRAVELER}",
        (ST_USED, ST_PAID, ST_USED, ST_BOOKED, ST_PAID, passenger_id, passenger_id))


def _check_passenger_active(passenger_id):
    row = one("SELECT is_blocked OR is_deleted FROM passengers WHERE id = %s", (passenger_id,))
    if row is None or row[0]:
        raise DbError("Ваша учётная запись заблокирована — покупка и оплата билетов недоступны. "
                      "Обратитесь к администратору сервиса")


def book_trips(passenger_id, legs, travelers):
    if not legs or any(not seats for _, seats in legs):
        raise DbError("Не выбрано ни одного места")
    if not travelers or any(len(seats) != len(travelers) for _, seats in legs):
        raise DbError("Укажите данные пассажира для каждого места")
    docs = [(t["doc_type"], t["doc_number"]) for t in travelers]
    if len(set(docs)) != len(docs):
        raise DbError("Один и тот же документ указан для нескольких мест")
    _check_passenger_active(passenger_id)
    ids = []
    with transaction() as ex:
        trav_ids = [_save_traveler(ex, passenger_id, t) for t in travelers]
        for trip_id, seats in legs:
            for seat, trav_id in zip(seats, trav_ids):
                row = ex("INSERT INTO bookings(traveler_id, trip_id, seat_number, class_id, status_id) "
                         "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                         (trav_id, trip_id, seat, CL_ECONOMY, ST_BOOKED))[0]
                ids.append(row[0])
    return ids


def book_seats(passenger_id, trip_id, seats, travelers):
    return book_trips(passenger_id, [(trip_id, seats)], travelers)


def pay_bookings(passenger_id, booking_ids, method):
    if method not in PAY_METHODS:
        raise DbError("Выберите способ оплаты")
    if not booking_ids:
        raise DbError("Нет бронирований для оплаты")
    _check_passenger_active(passenger_id)
    total = 0
    with transaction() as ex:
        for booking_id in booking_ids:
            rows = ex("SELECT b.price_at_moment, b.status_id, t.departure_at FROM bookings b "
                      "JOIN trips t ON t.id = b.trip_id "
                      f"WHERE b.id = %s AND b.{OWN_TRAVELER} FOR UPDATE OF b", (booking_id, passenger_id))
            if not rows:
                raise DbError("Билет не найден. Обновите список поездок")
            price, status, dep = rows[0]
            if status != ST_BOOKED:
                raise DbError("Этот билет уже оплачен или отменён")
            if dep < datetime.now():
                raise DbError("Рейс уже отправился — оплатить билет нельзя")
            ex("INSERT INTO payments(booking_id, amount, method) VALUES (%s, %s, %s)", (booking_id, price, method))
            total += price
    return total


def cancel_booking(booking_id, passenger_id=None, employee_id=None):
    if passenger_id is None:
        if employee_id is None:
            raise DbError("Не указано, кто отменяет бронирование")
        _require_admin(employee_id)
    with transaction() as ex:
        cond, params = (f"AND b.{OWN_TRAVELER}", [passenger_id]) if passenger_id else ("", [])
        rows = ex("SELECT b.status_id, t.departure_at FROM bookings b JOIN trips t ON t.id = b.trip_id "
                  f"WHERE b.id = %s {cond} FOR UPDATE OF b", [booking_id] + params)
        if not rows:
            raise DbError("Билет не найден. Обновите список поездок")
        status, dep = rows[0]
        if status not in (ST_BOOKED, ST_PAID):
            raise DbError("Этот билет уже отменён или использован")
        if dep < datetime.now():
            raise DbError("Рейс уже отправился — отменить билет нельзя")
        new_status = ST_REFUND if status == ST_PAID else ST_CANCELLED
        ex("UPDATE bookings SET status_id = %s, cancelled_by_employee_id = %s WHERE id = %s",
           (new_status, employee_id, booking_id))
        if status == ST_PAID:
            ex("UPDATE payments SET refunded_at = now() WHERE booking_id = %s", (booking_id,))
    return new_status


BOOKING_COLS = (
    "b.id, b.route_name_at_moment, t.trip_number, c.name AS carrier, tt.name AS transport, "
    "t.departure_at, t.arrival_at, b.seat_number, sc.name AS seat_class, b.price_at_moment, "
    "bs.id AS status_id, bs.name AS status, p.method, p.paid_at, p.refunded_at, b.created_at, "
    "(b.cancelled_by_employee_id IS NOT NULL) AS by_admin, " + MODEL_SQL + " AS model, "
    "tr.full_name AS traveler, tr.birth_date, tr.doc_type, tr.doc_number ")
BOOKING_FROM = (
    "FROM bookings b JOIN travelers tr ON tr.id = b.traveler_id JOIN trips t ON t.id = b.trip_id "
    "JOIN vehicles v ON v.id = t.vehicle_id JOIN vehicle_models m ON m.id = v.model_id "
    "JOIN carriers c ON c.id = v.carrier_id JOIN transport_types tt ON tt.id = c.transport_type_id "
    "JOIN seat_classes sc ON sc.id = b.class_id JOIN booking_statuses bs ON bs.id = b.status_id "
    "LEFT JOIN payments p ON p.booking_id = b.id ")


def passenger_bookings(passenger_id, scope="upcoming", ids=None):
    cond = {"upcoming": "AND t.departure_at >= now()",
            "past": "AND t.departure_at < now()",
            "all": ""}[scope]
    params = [passenger_id]
    if ids is not None:
        cond += " AND b.id = ANY(%s)"
        params.append(list(ids))
    order = "ASC" if scope == "upcoming" else "DESC"
    return run_query(f"SELECT {BOOKING_COLS} {BOOKING_FROM} "
                     f"WHERE tr.passenger_id = %s {cond} ORDER BY t.departure_at {order}, b.seat_number",
                     tuple(params))


def bookings_by_ids(passenger_id, ids):
    return passenger_bookings(passenger_id, "all", ids)


MODEL_STATUSES = ("Одобрена", "На рассмотрении", "Отклонена")


def carrier_routes(carrier_id):
    return run_query("SELECT route_id AS id, from_city_id, to_city_id, name, distance_km "
                     "FROM routes_for_carrier(%s)", (carrier_id,))


def carrier_type(carrier_id):
    row = one("SELECT transport_type_id FROM carriers WHERE id = %s", (carrier_id,))
    return row[0] if row else None


def approved_models(type_id):
    return run_query("SELECT id, manufacturer, model_name, seats_total FROM vehicle_models "
                     "WHERE transport_type_id = %s AND status = 'Одобрена' ORDER BY manufacturer, model_name",
                     (type_id,))


VEHICLE_SORT = {"model": "model, v.reg_number", "reg": "v.reg_number", "seats": "m.seats_total DESC",
                "trips": "future_trips DESC"}


def carrier_vehicles(carrier_id, text="", status=None, sort="model"):
    order = VEHICLE_SORT.get(sort, VEHICLE_SORT["model"])
    return run_query(
        "SELECT v.id, " + MODEL_SQL + " AS model, v.reg_number, m.seats_total, "
        "       m.status, m.review_comment, "
        "       (SELECT count(*) FROM vehicle_seats s WHERE s.vehicle_id = v.id AND s.class_id = %s) AS comfort, "
        "       (SELECT count(*) FROM vehicle_seats s WHERE s.vehicle_id = v.id AND s.class_id = %s) AS business, "
        "       (SELECT count(*) FROM trips t WHERE t.vehicle_id = v.id AND t.departure_at > now() "
        "         AND NOT t.is_cancelled) AS future_trips, v.model_id, vehicle_has_passengers(v.id) AS in_use "
        "FROM vehicles v JOIN vehicle_models m ON m.id = v.model_id "
        "WHERE v.carrier_id = %s AND (%s::varchar IS NULL OR m.status = %s) "
        "  AND (%s = '' OR search_norm(m.manufacturer) LIKE search_norm(%s) OR search_norm(m.model_name) LIKE search_norm(%s) OR search_norm(v.reg_number) LIKE search_norm(%s)) "
        f"ORDER BY {order}",
        (CL_COMFORT, CL_BUSINESS, carrier_id, status, status, text or "", _like(text), _like(text), _like(text)))


def vehicle_row(carrier_id, vehicle_id):
    return one("SELECT v.id, v.model_id, v.reg_number, m.manufacturer, m.model_name, m.seats_total, m.status "
               "FROM vehicles v JOIN vehicle_models m ON m.id = v.model_id "
               "WHERE v.id = %s AND v.carrier_id = %s", (vehicle_id, carrier_id))


def vehicle_layout(vehicle_id):
    return {r[0]: r[1] for r in run_query("SELECT seat_number, class_id FROM vehicle_seats WHERE vehicle_id = %s",
                                          (vehicle_id,))}


def vehicle_classes(carrier_id, vehicle_id):
    return [r[0] for r in run_query(
        "SELECT f.class_id FROM vehicles v, vehicle_class_counts(v.id) f "
        "WHERE v.id = %s AND v.carrier_id = %s ORDER BY 1", (vehicle_id, carrier_id))]


def _write_layout(ex, vehicle_id, seats_total, special):
    if any(cls not in CLASS_NAMES for cls in special.values()):
        raise DbError("Неизвестный класс места")
    ex("DELETE FROM vehicle_seats WHERE vehicle_id = %s AND seat_number > %s", (vehicle_id, seats_total))
    ex("INSERT INTO vehicle_seats(vehicle_id, seat_number, class_id) "
       "SELECT %s, n, COALESCE(s.cls, %s) FROM generate_series(1, %s) n "
       "LEFT JOIN unnest(%s::int[], %s::int[]) AS s(seat, cls) ON s.seat = n "
       "ON CONFLICT (vehicle_id, seat_number) DO UPDATE SET class_id = EXCLUDED.class_id "
       "WHERE vehicle_seats.class_id <> EXCLUDED.class_id",
       (vehicle_id, CL_ECONOMY, seats_total, list(special), list(special.values())))


def save_vehicle(carrier_id, data, vehicle_id=None):
    with transaction() as ex:
        if vehicle_id is not None:
            rows = ex("SELECT model_id, vehicle_has_passengers(id) FROM vehicles WHERE id = %s AND carrier_id = %s "
                      "FOR UPDATE", (vehicle_id, carrier_id))
            if not rows:
                raise DbError("Транспорт не найден. Обновите список")
            if rows[0][1]:
                raise DbError(VEHICLE_LOCKED)
            old_model = rows[0][0]
        type_id = ex("SELECT transport_type_id FROM carriers WHERE id = %s", (carrier_id,))[0][0]
        new = data.get("new_model")
        if new:
            dup = ex("SELECT id, status FROM vehicle_models WHERE transport_type_id = %s "
                     "AND lower(manufacturer) = lower(%s) AND lower(model_name) = lower(%s)",
                     (type_id, new["manufacturer"], new["model_name"]))
            if dup and dup[0][1] == "Одобрена":
                raise DbError("Эта модель уже есть в списке. Снимите отметку «Моей модели нет в списке» и выберите её в полях «Марка» и «Модель»")
            if dup and dup[0][1] == "На рассмотрении":
                model_id = dup[0][0]
            else:
                if dup:
                    raise DbError("Администратор сервиса отклонил эту модель. Уточните данные у администратора")
                model_id = ex("INSERT INTO vehicle_models(transport_type_id, manufacturer, model_name, "
                              "seats_total, status, requested_by) VALUES (%s, %s, %s, %s, 'На рассмотрении', %s) "
                              "RETURNING id", (type_id, new["manufacturer"], new["model_name"],
                                               new["seats_total"], carrier_id))[0][0]
        else:
            model_id = data["model_id"]
            rows = ex("SELECT status FROM vehicle_models WHERE id = %s AND transport_type_id = %s",
                      (model_id, type_id))
            if not rows or (rows[0][0] != "Одобрена" and (vehicle_id is None or model_id != old_model)):
                raise DbError("Выберите марку и модель из списка")
        seats_total = ex("SELECT seats_total FROM vehicle_models WHERE id = %s", (model_id,))[0][0]
        if vehicle_id is None:
            vehicle_id = ex("INSERT INTO vehicles(carrier_id, model_id, reg_number) VALUES (%s, %s, %s) "
                            "RETURNING id", (carrier_id, model_id, data["reg_number"]))[0][0]
        else:
            if model_id != old_model and ex("SELECT 1 FROM trips WHERE vehicle_id = %s LIMIT 1", (vehicle_id,)):
                raise DbError("По транспорту уже есть рейсы — модель изменить нельзя")
            ex("UPDATE vehicles SET model_id = %s, reg_number = %s WHERE id = %s",
               (model_id, data["reg_number"], vehicle_id))
        bad = [n for n in data.get("seats", {}) if not 1 <= n <= seats_total]
        if bad:
            raise DbError(f"Места {bad[0]} нет в модели ({seats_total} мест)")
        _write_layout(ex, vehicle_id, seats_total, data.get("seats", {}))
    return vehicle_id


def delete_vehicle(carrier_id, vehicle_id):
    row = one("DELETE FROM vehicles v WHERE v.id = %s AND v.carrier_id = %s "
              "AND NOT EXISTS (SELECT 1 FROM trips t WHERE t.vehicle_id = v.id) RETURNING v.id",
              (vehicle_id, carrier_id), commit=True)
    if row is None:
        raise DbError("Транспорт уже выполнял рейсы или удалён — удалить его нельзя, чтобы сохранилась "
                      "история поездок")


MODEL_SORT = {"name": "m.manufacturer, m.model_name", "seats": "m.seats_total DESC", "new": "m.id DESC"}


def all_models(text="", type_id=None, status=None, sort="name"):
    order = MODEL_SORT.get(sort, MODEL_SORT["name"])
    return run_query(
        "SELECT m.id, tt.name AS transport, m.manufacturer, m.model_name, m.seats_total, m.status, "
        "       c.name AS requested_by, m.review_comment, "
        "       (SELECT count(*) FROM vehicles v WHERE v.model_id = m.id) AS vehicles, m.transport_type_id, "
        "       EXISTS (SELECT 1 FROM vehicles v WHERE v.model_id = m.id AND vehicle_has_passengers(v.id)) AS in_use "
        "FROM vehicle_models m JOIN transport_types tt ON tt.id = m.transport_type_id "
        "LEFT JOIN carriers c ON c.id = m.requested_by "
        "WHERE (%s::int IS NULL OR m.transport_type_id = %s) AND (%s::varchar IS NULL OR m.status = %s) "
        "  AND (%s = '' OR search_norm(m.manufacturer) LIKE search_norm(%s) OR search_norm(m.model_name) LIKE search_norm(%s)) "
        f"ORDER BY (m.status = 'На рассмотрении') DESC, {order}",
        (type_id, type_id, status, status, text or "", _like(text), _like(text)))


def save_model(employee_id, data, model_id=None):
    _require_admin(employee_id)
    status = data.get("status", "Одобрена")
    if status not in MODEL_STATUSES:
        raise DbError("Недопустимый статус модели")
    with transaction() as ex:
        if model_id is None:
            ex("INSERT INTO vehicle_models(transport_type_id, manufacturer, model_name, seats_total, status, "
               "reviewed_by) VALUES (%s, %s, %s, %s, %s, %s)",
               (data["transport_type_id"], data["manufacturer"], data["model_name"], data["seats_total"],
                status, employee_id))
            return
        ex("UPDATE vehicle_models SET manufacturer = %s, model_name = %s, seats_total = %s, status = %s, "
           "reviewed_by = %s, review_comment = %s WHERE id = %s",
           (data["manufacturer"], data["model_name"], data["seats_total"], status, employee_id,
            data.get("review_comment") or None, model_id))
        for (vid,) in ex("SELECT id FROM vehicles WHERE model_id = %s", (model_id,)):
            special = {r[0]: r[1] for r in ex("SELECT seat_number, class_id FROM vehicle_seats "
                                              "WHERE vehicle_id = %s AND class_id <> %s", (vid, CL_ECONOMY))}
            _write_layout(ex, vid, data["seats_total"], special)


def delete_model(admin_id, model_id):
    _require_admin(admin_id)
    n = one("SELECT count(*) FROM vehicles WHERE model_id = %s", (model_id,))[0]
    if n:
        raise DbError(f"Модель используется ({n} ед. транспорта) — удалить её нельзя")
    run_query("DELETE FROM vehicle_models WHERE id = %s", (model_id,), fetch=False, commit=True)


def routes(text="", city_id=None, type_id=None):
    return run_query(
        "SELECT r.id, cf.name || ' — ' || ct.name AS name, r.distance_km, r.from_city_id, r.to_city_id, "
        "       r.transport_type_id, tt.name AS transport, "
        "       (SELECT count(*) FROM trips t WHERE t.route_id = r.id) AS trips, "
        "       (SELECT count(*) FROM trips t WHERE t.route_id = r.id AND NOT t.is_cancelled "
        "         AND t.departure_at > now()) AS upcoming "
        "FROM routes r JOIN cities cf ON cf.id = r.from_city_id JOIN cities ct ON ct.id = r.to_city_id "
        "JOIN transport_types tt ON tt.id = r.transport_type_id "
        "WHERE (%s::int IS NULL OR %s IN (r.from_city_id, r.to_city_id)) "
        "  AND (%s::int IS NULL OR r.transport_type_id = %s) "
        "  AND (%s = '' OR search_norm(cf.name) LIKE search_norm(%s) OR search_norm(ct.name) LIKE search_norm(%s)) "
        "ORDER BY cf.name, ct.name, r.transport_type_id",
        (city_id, city_id, type_id, type_id, text or "", _like(text), _like(text)))


def save_route(admin_id, data, route_id=None):
    _require_admin(admin_id)
    if not data.get("from_city_id") or not data.get("to_city_id"):
        raise DbError("Выберите города из списка")
    if data["from_city_id"] == data["to_city_id"]:
        raise DbError("Города отправления и прибытия должны различаться")
    if not data.get("transport_type_id"):
        raise DbError("Выберите вид транспорта")
    params = (data["from_city_id"], data["to_city_id"], data["transport_type_id"], data["distance_km"])
    if route_id is None:
        run_query("INSERT INTO routes(from_city_id, to_city_id, transport_type_id, distance_km) "
                  "VALUES (%s, %s, %s, %s)", params, fetch=False, commit=True)
    else:
        run_query("UPDATE routes SET from_city_id = %s, to_city_id = %s, transport_type_id = %s, distance_km = %s "
                  "WHERE id = %s", params + (route_id,), fetch=False, commit=True)


def delete_route(admin_id, route_id):
    _require_admin(admin_id)
    n = one("SELECT count(*) FROM trips WHERE route_id = %s", (route_id,))[0]
    if n:
        raise DbError(f"По маршруту уже были рейсы ({n}) — удалить его нельзя, чтобы сохранилась история поездок")
    run_query("DELETE FROM routes WHERE id = %s", (route_id,), fetch=False, commit=True)


OWN_TRIP = "vehicle_id IN (SELECT id FROM vehicles WHERE carrier_id = %s)"
TRIP_SORT = {
    "dep": "departure_at", "dep_desc": "departure_at DESC", "number": "trip_number, departure_at",
    "load": "sold::numeric / seats_total DESC, departure_at", "price": "min_price, departure_at",
}
TRIP_STATE = {
    "all": "", "upcoming": "AND t.departure_at > now() AND NOT t.is_cancelled",
    "past": "AND t.departure_at <= now() AND NOT t.is_cancelled", "cancelled": "AND t.is_cancelled",
}


def carrier_trips(carrier_id, date_from, date_to, text="", state="all", vehicle_id=None, route_id=None,
                  sort="dep", limit=1000):
    order = TRIP_SORT.get(sort, TRIP_SORT["dep"])
    cond = TRIP_STATE.get(state, "")
    return run_query(
        "SELECT * FROM (SELECT t.id, t.trip_number, cf.name || ' — ' || ct.name AS route, "
        "       " + MODEL_SQL + " || ', ' || v.reg_number AS vehicle, "
        "       t.departure_at, t.arrival_at, "
        "       (SELECT min(base_price) FROM trip_prices p WHERE p.trip_id = t.id) AS min_price, "
        "       (SELECT count(*) FROM bookings b WHERE b.trip_id = t.id AND b.status_id IN (1, 2, 3)) AS sold, "
        "       m.seats_total, t.is_cancelled "
        "FROM trips t JOIN routes r ON r.id = t.route_id "
        "JOIN cities cf ON cf.id = r.from_city_id JOIN cities ct ON ct.id = r.to_city_id "
        "JOIN vehicles v ON v.id = t.vehicle_id JOIN vehicle_models m ON m.id = v.model_id "
        f"WHERE v.carrier_id = %s AND t.departure_at >= %s AND t.departure_at < %s::date + 1 {cond} "
        "  AND (%s::int IS NULL OR t.vehicle_id = %s) AND (%s::int IS NULL OR t.route_id = %s) "
        "  AND (%s = '' OR search_norm(t.trip_number) LIKE search_norm(%s) OR search_norm(cf.name) LIKE search_norm(%s) OR search_norm(ct.name) LIKE search_norm(%s)) "
        f") x ORDER BY {order} LIMIT %s",
        (carrier_id, date_from, date_to, vehicle_id, vehicle_id, route_id, route_id,
         text or "", _like(text), _like(text), _like(text), limit))


def carrier_trip_names(carrier_id, date_from, date_to):
    return run_query(
        "SELECT t.id, t.trip_number, cf.name || ' — ' || ct.name AS route, t.departure_at, t.is_cancelled "
        "FROM trips t JOIN routes r ON r.id = t.route_id "
        "JOIN cities cf ON cf.id = r.from_city_id JOIN cities ct ON ct.id = r.to_city_id "
        "JOIN vehicles v ON v.id = t.vehicle_id "
        "WHERE v.carrier_id = %s AND t.departure_at >= %s AND t.departure_at < %s::date + 1 "
        "ORDER BY t.departure_at", (carrier_id, date_from, date_to))


def trip_row(trip_id, carrier_id):
    return one("SELECT id, trip_number, route_id, vehicle_id, departure_at, arrival_at "
               f"FROM trips WHERE id = %s AND {OWN_TRIP}", (trip_id, carrier_id))


def trip_prices(trip_id):
    return run_query("SELECT p.class_id, sc.name, p.base_price, p.markup_pct, class_price(p.trip_id, p.class_id) "
                     "FROM trip_prices p JOIN seat_classes sc ON sc.id = p.class_id WHERE p.trip_id = %s "
                     "ORDER BY p.class_id", (trip_id,))


def price_range(distance_km):
    low, high = PRICE_PER_KM
    return max(100, round(low * distance_km)), min(500000, round(high * distance_km + 1000))


def check_prices(prices, distance_km):
    lo, hi = price_range(distance_km)
    for cls, price in prices.items():
        name = CLASS_NAMES[cls]
        if price < lo:
            raise DbError(f"Цена класса «{name}» слишком низкая для расстояния {distance_km} км: "
                          f"укажите не меньше {lo} ₽")
        if price > hi:
            raise DbError(f"Цена класса «{name}» слишком высокая для расстояния {distance_km} км: "
                          f"укажите не больше {hi} ₽")
    ordered = [(c, prices[c]) for c in sorted(prices)]
    for (c1, p1), (c2, p2) in zip(ordered, ordered[1:]):
        if p1 > p2:
            raise DbError(f"Класс «{CLASS_NAMES[c2]}» не может стоить дешевле класса «{CLASS_NAMES[c1]}»")


SPEED_KMH = {"Авиа": 650, "Железнодорожный": 70, "Автобус": 65}
TRIP_NUMBER_RE = re.compile(r"^(\D*?)(\d+)(\D*)$")


def trip_number_for(carrier_id, route_id, ex=None):
    q = ex or run_query
    rows = q(f"SELECT trip_number FROM trips WHERE route_id = %s AND {OWN_TRIP} "
             "ORDER BY departure_at DESC LIMIT 1", (route_id, carrier_id))
    if rows:
        return rows[0][0]
    numbers = [r[0] for r in q(f"SELECT DISTINCT trip_number FROM trips WHERE {OWN_TRIP}", (carrier_id,))]
    parsed = [m.groups() for m in (TRIP_NUMBER_RE.match(n) for n in numbers) if m]
    if parsed:
        prefix, digits, suffix = max(parsed, key=lambda g: int(g[1]))
        return f"{prefix}{int(digits) + 1:0{len(digits)}d}{suffix}"
    name = q("SELECT name FROM carriers WHERE id = %s", (carrier_id,))[0][0]
    words = [w.strip("«»\"'") for w in name.split()]
    letters = "".join(w[0] for w in words if w and w[0].isalpha()).upper()[-2:] or "Р"
    return f"{letters}-101"


def trip_defaults(carrier_id, route_id, vehicle_id):
    last = one(f"SELECT t.id, t.arrival_at - t.departure_at FROM trips t WHERE t.route_id = %s "
               f"AND t.{OWN_TRIP} AND NOT t.is_cancelled ORDER BY t.departure_at DESC LIMIT 1",
               (route_id, carrier_id))
    prices = {}
    if last:
        minutes = int(last[1].total_seconds() // 60)
        prices = {r[0]: r[1] for r in run_query("SELECT class_id, base_price FROM trip_prices WHERE trip_id = %s",
                                                 (last[0],))}
    else:
        km, ttype = one("SELECT r.distance_km, tt.name FROM routes r, carriers c "
                        "JOIN transport_types tt ON tt.id = c.transport_type_id WHERE r.id = %s AND c.id = %s",
                        (route_id, carrier_id))
        minutes = int(km / SPEED_KMH.get(ttype, 70) * 60) + (60 if ttype == "Авиа" else 15)
        lo, hi = price_range(km)
        rates = run_query(f"SELECT tp.class_id, avg(tp.base_price / r.distance_km) FROM trip_prices tp "
                          f"JOIN trips t ON t.id = tp.trip_id JOIN routes r ON r.id = t.route_id "
                          f"WHERE t.{OWN_TRIP} AND r.distance_km > 0 GROUP BY tp.class_id ORDER BY tp.class_id",
                          (carrier_id,))
        last_price = 0
        for cls, rate in rates:
            value = int(round(float(rate) * km, -1))
            value = max(int(lo), min(int(hi), value, 500000), last_price)
            prices[cls] = last_price = value
    minutes = max(5, min(7 * 24 * 60, (minutes + 4) // 5 * 5))
    return minutes, prices


TRIP_LOCKED = ("На рейс оформлены билеты — изменить его нельзя. Рейс можно только отменить "
               "(пассажирам будут оформлены возвраты), а затем создать новый рейс с нужными данными")
VEHICLE_LOCKED = ("На рейсы этого транспорта оформлены билеты — изменить его нельзя. Сначала отмените "
                  "эти рейсы (пассажирам будут оформлены возвраты)")


def save_trip(carrier_id, data, trip_id=None):
    with transaction() as ex:
        rows = ex("SELECT m.status FROM vehicles v JOIN vehicle_models m ON m.id = v.model_id "
                  "WHERE v.id = %s AND v.carrier_id = %s FOR UPDATE OF v", (data["vehicle_id"], carrier_id))
        if not rows:
            raise DbError("Выберите транспорт из списка")
        if rows[0][0] != "Одобрена":
            raise DbError("Этот транспорт ещё проверяется администратором сервиса. Рейсы на нём можно будет создавать после проверки")
        if data["departure_at"] < datetime.now():
            raise DbError("Дата отправления не может быть в прошлом")
        classes = {r[0] for r in ex("SELECT DISTINCT class_id FROM vehicle_seats WHERE vehicle_id = %s",
                                    (data["vehicle_id"],))}
        prices = {int(c): p for c, p in (data.get("prices") or {}).items()}
        if set(prices) != classes:
            missing = sorted(classes - set(prices))
            if missing:
                raise DbError(f"Укажите цену для класса «{CLASS_NAMES[missing[0]]}»")
            raise DbError("В салоне транспорта нет мест класса "
                          f"«{CLASS_NAMES[sorted(set(prices) - classes)[0]]}»")
        km = ex("SELECT r.distance_km FROM routes r JOIN carriers c ON c.id = %s "
                "WHERE r.id = %s AND r.transport_type_id = c.transport_type_id", (carrier_id, data["route_id"]))
        if not km:
            raise DbError("Выберите направление из списка")
        check_prices(prices, km[0][0])
        if not data.get("trip_number"):
            data = dict(data, trip_number=trip_number_for(carrier_id, data["route_id"], ex))
        if not re.match(r"^[0-9A-Za-zА-Яа-яЁё-]{1,20}$", data["trip_number"]):
            raise DbError("Номер рейса указан неверно")
        dur = data["arrival_at"] - data["departure_at"]
        if dur.total_seconds() <= 0:
            raise DbError("Время прибытия должно быть позже времени отправления")
        if dur.total_seconds() > 7 * 24 * 3600:
            raise DbError("Рейс не может длиться больше 7 суток")
        if data["departure_at"] > datetime.now() + timedelta(days=366):
            raise DbError("Рейсы можно создавать не больше чем на год вперёд")
        params = (data["trip_number"], data["route_id"], data["vehicle_id"], data["departure_at"],
                  data["arrival_at"])
        if trip_id is None:
            trip_id = ex("INSERT INTO trips(trip_number, route_id, vehicle_id, departure_at, arrival_at) "
                         "VALUES (%s, %s, %s, %s, %s) RETURNING id", params)[0][0]
            old = {}
        else:
            rows = ex(f"SELECT trip_has_passengers(id) FROM trips WHERE id = %s AND {OWN_TRIP} "
                      "AND NOT is_cancelled AND departure_at > now() FOR UPDATE", (trip_id, carrier_id))
            if not rows:
                raise DbError("Рейс уже отменён или отправился — изменить его нельзя")
            if rows[0][0]:
                raise DbError(TRIP_LOCKED)
            ex("UPDATE trips SET trip_number = %s, route_id = %s, vehicle_id = %s, departure_at = %s, "
               "arrival_at = %s WHERE id = %s", params + (trip_id,))
            old = {r[0]: r[1] for r in ex("SELECT class_id, base_price FROM trip_prices WHERE trip_id = %s",
                                          (trip_id,))}
            for cls in old:
                if cls not in prices or float(old[cls]) != float(prices[cls]):
                    ex("DELETE FROM trip_prices WHERE trip_id = %s AND class_id = %s", (trip_id, cls))
        for cls in sorted(prices):
            if cls not in old or float(old[cls]) != float(prices[cls]):
                ex("INSERT INTO trip_prices(trip_id, class_id, base_price, markup_pct) VALUES (%s, %s, %s, 0)",
                   (trip_id, cls, prices[cls]))
    return trip_id


def cancel_trip(carrier_id, trip_id):
    row = one(f"UPDATE trips SET is_cancelled = TRUE WHERE id = %s AND {OWN_TRIP} "
              "AND NOT is_cancelled AND departure_at > now() RETURNING id", (trip_id, carrier_id), commit=True)
    if row is None:
        raise DbError("Рейс уже отменён или отправился")


MANIFEST_STATE = {None: (ST_BOOKED, ST_PAID, ST_USED), "paid": (ST_PAID,), "boarded": (ST_USED,),
                  "booked": (ST_BOOKED,)}


def manifest(carrier_id, trip_id, text="", state=None, class_id=None):
    st = MANIFEST_STATE.get(state, MANIFEST_STATE[None])
    text = (text or "").strip()
    seat = None
    if text.isascii() and text.isdigit() and len(text) <= 3:
        seat, text = int(text), ""
    return run_query(
        "SELECT id, seat_number, full_name, doc_type, doc_number, phone, seat_class, status_id, status "
        "FROM trip_manifest(%s, %s) "
        "WHERE status_id = ANY(%s) "
        "  AND (%s::int IS NULL OR class_id = %s) "
        "  AND (%s::int IS NULL OR seat_number = %s) "
        "  AND (%s = '' OR search_norm(full_name) LIKE search_norm(%s) OR search_norm(replace(doc_number, ' ', '')) LIKE search_norm(%s)) "
        "ORDER BY seat_number",
        (trip_id, carrier_id, list(st), class_id, class_id, seat, seat, text, _like(text),
         _like(text.replace(" ", ""))))


def mark_boarded(carrier_id, booking_id):
    row = one("UPDATE bookings b SET status_id = %s FROM trips t JOIN vehicles v ON v.id = t.vehicle_id "
              "WHERE b.id = %s AND t.id = b.trip_id AND v.carrier_id = %s AND b.status_id = %s "
              "RETURNING b.id", (ST_USED, booking_id, carrier_id, ST_PAID), commit=True)
    if row is None:
        raise DbError("Отметить посадку можно только по оплаченному билету")


def carrier_summary(carrier_id):
    return one("SELECT trips_month, sold, revenue, upcoming FROM carrier_summary(%s)", (carrier_id,))


def _require_admin(employee_id):
    row = one("SELECT role, is_active FROM employees WHERE id = %s", (employee_id,))
    if row is None or row[0] != "Администратор" or not row[1]:
        raise DbError("Действие доступно только администратору")


def all_employees(text="", role=None):
    return run_query(
        "SELECT e.id, e.full_name, e.role, e.login, e.is_active, e.created_at, c.full_name AS created_by "
        "FROM employees e LEFT JOIN employees c ON c.id = e.created_by "
        "WHERE (%s::varchar IS NULL OR e.role = %s) AND (%s = '' OR search_norm(e.full_name) LIKE search_norm(%s) OR search_norm(e.login) LIKE search_norm(%s)) "
        "ORDER BY NOT e.is_active, e.role, e.full_name",
        (role, role, text or "", _like(text), _like(text)))


def save_employee(admin_id, data, employee_id=None):
    _require_admin(admin_id)
    if data["role"] not in EMPLOYEE_ROLES:
        raise DbError("Недопустимая роль сотрудника")
    full_name = V.full_name(data["full_name"])
    if employee_id is None:
        run_query("INSERT INTO employees(full_name, role, login, password_hash, created_by) "
                  "VALUES (%s, %s, %s, %s, %s)",
                  (full_name, data["role"], V.login(data["login"]), hash_password(V.password(data["password"])),
                   admin_id), fetch=False, commit=True)
        return
    if employee_id == admin_id and data["role"] != "Администратор":
        raise DbError("Нельзя снять с себя роль администратора")
    if one("UPDATE employees SET full_name = %s, role = %s WHERE id = %s RETURNING id",
           (full_name, data["role"], employee_id), commit=True) is None:
        raise DbError("Сотрудник не найден. Обновите список")


def set_employee_active(admin_id, employee_id, active):
    _require_admin(admin_id)
    if employee_id == admin_id and not active:
        raise DbError("Нельзя заблокировать собственную учётную запись")
    with transaction() as ex:
        if not active and not ex("SELECT id FROM employees WHERE role = 'Администратор' AND is_active AND id <> %s "
                                 "FOR UPDATE", (employee_id,)):
            raise DbError("В системе должен остаться хотя бы один активный администратор")
        if not ex("UPDATE employees SET is_active = %s WHERE id = %s RETURNING id", (active, employee_id)):
            raise DbError("Сотрудник не найден. Обновите список")


def all_carriers(text="", type_id=None, show_deleted=True):
    return run_query(
        "SELECT c.id, c.name, tt.name AS transport, c.inn, c.phone, c.email, c.login, c.is_deleted, "
        "       c.transport_type_id, (SELECT count(*) FROM vehicles v WHERE v.carrier_id = c.id) AS vehicles "
        "FROM carriers c JOIN transport_types tt ON tt.id = c.transport_type_id "
        "WHERE (%s::int IS NULL OR c.transport_type_id = %s) AND (%s OR NOT c.is_deleted) "
        "  AND (%s = '' OR search_norm(c.name) LIKE search_norm(%s) OR search_norm(c.inn) LIKE search_norm(%s) OR search_norm(c.login) LIKE search_norm(%s)) "
        "ORDER BY c.is_deleted, c.name",
        (type_id, type_id, show_deleted, text or "", _like(text), _like(text), _like(text)))


def save_carrier(admin_id, data, carrier_id=None):
    _require_admin(admin_id)
    if carrier_id is None:
        run_query("INSERT INTO carriers(name, transport_type_id, inn, phone, email, login, password_hash) "
                  "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                  (data["name"], data["transport_type_id"], data.get("inn"), data.get("phone"),
                   data.get("email"), V.login(data["login"]), hash_password(V.password(data["password"]))),
                  fetch=False, commit=True)
    else:
        run_query("UPDATE carriers SET name = %s, inn = %s, phone = %s, email = %s WHERE id = %s",
                  (data["name"], data.get("inn"), data.get("phone"), data.get("email"), carrier_id),
                  fetch=False, commit=True)


def set_carrier_deleted(admin_id, carrier_id, deleted):
    _require_admin(admin_id)
    if deleted:
        n = one(f"SELECT count(*) FROM trips WHERE {OWN_TRIP} AND departure_at > now() "
                "AND NOT is_cancelled", (carrier_id,))[0]
        if n:
            raise DbError(f"У перевозчика {n} предстоящих рейсов. Сначала их нужно отменить")
    run_query("UPDATE carriers SET is_deleted = %s WHERE id = %s", (deleted, carrier_id),
              fetch=False, commit=True)


PASSENGER_STATE = {"all": "", "active": "AND NOT p.is_blocked AND NOT p.is_deleted",
                   "blocked": "AND p.is_blocked", "deleted": "AND p.is_deleted",
                   "no_profile": "AND t.id IS NULL"}


def all_passengers(text="", state="all", limit=1000):
    cond = PASSENGER_STATE.get(state, "")
    return run_query(
        "SELECT p.id, t.full_name, p.login, p.phone, p.email, p.is_blocked, p.is_deleted, "
        "       (SELECT count(*) FROM bookings b JOIN travelers tr ON tr.id = b.traveler_id "
        "         WHERE tr.passenger_id = p.id) AS bookings, p.registered_at "
        "FROM passengers p LEFT JOIN travelers t ON t.passenger_id = p.id AND t.is_self AND t.is_saved "
        f"WHERE (%s = '' OR search_norm(t.full_name) LIKE search_norm(%s) OR search_norm(p.login) LIKE search_norm(%s) OR search_norm(p.phone) LIKE search_norm(%s) OR search_norm(p.email) LIKE search_norm(%s)) {cond} "
        "ORDER BY p.is_deleted, t.full_name NULLS LAST, p.login LIMIT %s",
        (text or "", _like(text), _like(text), _like(text), _like(text), limit))


def set_passenger_flag(admin_id, passenger_id, flag, value):
    _require_admin(admin_id)
    column = {"blocked": "is_blocked", "deleted": "is_deleted"}[flag]
    with transaction() as ex:
        ex(f"UPDATE passengers SET {column} = %s WHERE id = %s", (value, passenger_id))
        if value:
            ex("UPDATE payments SET refunded_at = now() WHERE booking_id IN (SELECT b.id FROM bookings b "
               f"JOIN trips t ON t.id = b.trip_id WHERE b.{OWN_TRAVELER} AND b.status_id = %s "
               "AND t.departure_at > now())", (passenger_id, ST_PAID))
            ex("UPDATE bookings b SET status_id = CASE WHEN b.status_id = %s THEN %s ELSE %s END "
               f"FROM trips t WHERE t.id = b.trip_id AND b.{OWN_TRAVELER} "
               "AND b.status_id IN (%s, %s) AND t.departure_at > now()",
               (ST_PAID, ST_REFUND, ST_CANCELLED, passenger_id, ST_BOOKED, ST_PAID))


BOOKING_SORT = {
    "new": "b.created_at DESC",
    "departure": "t.departure_at",
    "price": "b.price_at_moment DESC",
}


def all_bookings(status_id=None, text="", sort="new", type_id=None, date_from=None, date_to=None, limit=500):
    order = BOOKING_SORT.get(sort, BOOKING_SORT["new"])
    return run_query(
        "SELECT b.id, b.created_at, p.login, b.route_name_at_moment, t.trip_number, t.departure_at, "
        "       b.seat_number, sc.name AS seat_class, b.price_at_moment, bs.name AS status, bs.id AS status_id, "
        "       e.full_name AS cancelled_by, tr.full_name AS traveler "
        "FROM bookings b JOIN travelers tr ON tr.id = b.traveler_id JOIN passengers p ON p.id = tr.passenger_id "
        "JOIN trips t ON t.id = b.trip_id JOIN vehicles v ON v.id = t.vehicle_id "
        "JOIN carriers c ON c.id = v.carrier_id JOIN seat_classes sc ON sc.id = b.class_id "
        "JOIN booking_statuses bs ON bs.id = b.status_id LEFT JOIN employees e ON e.id = b.cancelled_by_employee_id "
        "WHERE (%s::int IS NULL OR b.status_id = %s) AND (%s::int IS NULL OR c.transport_type_id = %s) "
        "  AND (%s::date IS NULL OR t.departure_at >= %s) AND (%s::date IS NULL OR t.departure_at < %s::date + 1) "
        "  AND (%s = '' OR search_norm(p.login) LIKE search_norm(%s) OR search_norm(tr.full_name) LIKE search_norm(%s) OR search_norm(b.route_name_at_moment) LIKE search_norm(%s) "
        "       OR search_norm(t.trip_number) LIKE search_norm(%s)) "
        f"ORDER BY {order} LIMIT %s",
        (status_id, status_id, type_id, type_id, date_from, date_from, date_to, date_to,
         text or "", _like(text), _like(text), _like(text), _like(text), limit))


MONEY_NOTE = ("Учитывается движение денег: оплата — в день оплаты, возврат — в день возврата (с минусом). "
              "Выручка = оплаты − возвраты = к перечислению перевозчикам + наценка сервиса. "
              "Брони без оплаты в выручку не входят.")

REPORTS = {
    "income": {
        "title": "Выручка по видам транспорта",
        "sql": "SELECT transport, tickets, refunds, income, carrier_share, service_share FROM report_income(%s, %s)",
        "columns": ["Вид транспорта", "Оплачено билетов", "Возвратов", "Выручка, ₽", "Перевозчикам, ₽",
                    "Наценка сервиса, ₽"],
        "note": MONEY_NOTE,
        "chart": (0, 3), "roles": (ROLE_ADMIN, ROLE_ACCOUNTANT),
    },
    "carriers": {
        "title": "Расчёты с перевозчиками",
        "sql": "SELECT carrier, transport, tickets, refunds, income, carrier_share, service_share "
               "FROM report_carrier_income(%s, %s)",
        "columns": ["Перевозчик", "Вид транспорта", "Оплачено билетов", "Возвратов", "Выручка, ₽",
                    "К перечислению, ₽", "Наценка сервиса, ₽"],
        "note": "«К перечислению» — цена перевозчика по билетам, оплаченным за период, за вычетом билетов, "
                "возвращённых за период. Наценка сервиса остаётся сервису. " + MONEY_NOTE,
        "chart": (0, 5), "roles": (ROLE_ACCOUNTANT,),
    },
    "classes": {
        "title": "Выручка по классам мест",
        "sql": "SELECT seat_class, tickets, refunds, income, service_share FROM report_class_sales(%s, %s)",
        "columns": ["Класс мест", "Оплачено билетов", "Возвратов", "Выручка, ₽", "Наценка сервиса, ₽"],
        "note": MONEY_NOTE,
        "chart": (0, 3), "roles": (ROLE_ADMIN, ROLE_ACCOUNTANT),
    },
    "daily": {
        "title": "Движение денег по дням",
        "sql": "SELECT day, payments, paid, refunds, refunded, net FROM report_daily(%s, %s)",
        "columns": ["День", "Оплат", "Поступило, ₽", "Возвратов", "Возвращено, ₽", "Итого за день, ₽"],
        "note": "Сколько денег пришло от пассажиров и сколько им вернули в каждый день периода. "
                "Итого за день = поступило − возвращено. Сумма «Итого» за период равна выручке "
                "в отчётах «Выручка».",
        "chart": (0, 5), "roles": (ROLE_ACCOUNTANT,),
    },
    "refunds": {
        "title": "Реестр возвратов",
        "sql": "SELECT booking_id, refunded_at, traveler, route, trip_number, amount, method, reason "
               "FROM report_refunds(%s, %s)",
        "columns": ["Бронь", "Дата возврата", "Пассажир", "Маршрут", "Рейс", "Сумма, ₽", "Способ", "Причина"],
        "note": "Деньги, возвращённые пассажирам за период (по дате возврата), с причиной возврата. "
                "Эти суммы вычитаются из выручки периода, в котором сделан возврат.",
        "chart": None, "roles": (ROLE_ACCOUNTANT,),
    },
    "expected": {
        "title": "Предстоящие рейсы: авансы и ожидаемые оплаты",
        "sql": "SELECT carrier, transport, trips, paid_tickets, paid_amount, carrier_share, booked_tickets, "
               "booked_amount FROM report_expected(%s, %s)",
        "columns": ["Перевозчик", "Вид транспорта", "Рейсов", "Оплачено билетов", "Получено авансом, ₽",
                    "Перевозчику после рейса, ₽", "Броней без оплаты", "Может поступить, ₽"],
        "note": "Рейсы, которые ещё не выполнены, с отправлением в выбранном периоде (не дальше 3 месяцев "
                "вперёд). «Получено авансом» — билеты уже оплачены, деньги вошли в выручку в день оплаты, "
                "но поездка не состоялась и пассажир может вернуть билет. «Может поступить» — брони без "
                "оплаты: это ещё не выручка, деньги могут не поступить.",
        "chart": (0, 4), "roles": (ROLE_ACCOUNTANT,), "future": True,
    },
    "statuses": {
        "title": "Бронирования по статусам",
        "sql": "SELECT status, bookings, amount FROM booking_status_summary(%s, %s)",
        "columns": ["Статус", "Бронирований", "Сумма, ₽"],
        "note": "Бронирования, оформленные за период (по дате оформления), по их текущему статусу.",
        "chart": (0, 1), "roles": (ROLE_ADMIN,),
    },
    "routes": {
        "title": "Востребованные направления",
        "sql": "SELECT route, bookings, avg_price FROM report_popular_routes(%s, %s)",
        "columns": ["Направление", "Бронирований", "Средняя цена, ₽"],
        "note": "Действующие бронирования, оформленные за период, по направлениям.",
        "chart": (0, 1), "roles": (ROLE_ADMIN,),
    },
    "load": {
        "title": "Загрузка рейсов",
        "sql": "SELECT trip_number, carrier, departure_at, seats, sold, load_pct "
               "FROM report_trip_load(%s, %s)",
        "columns": ["Рейс", "Перевозчик", "Отправление", "Мест", "Продано", "Загрузка, %"],
        "note": "Рейсы с отправлением в периоде: доля мест, занятых действующими бронированиями.",
        "chart": None, "roles": (ROLE_ADMIN,),
    },
}


def reports_for(role):
    return [k for k, r in REPORTS.items() if role in r["roles"]]


PAGE_SIZE = 100

_INCOME_TOTALS = ("count(*) AS n, COALESCE(sum(tickets), 0) AS tickets, COALESCE(sum(refunds), 0) AS refunds, "
                  "COALESCE(sum(income), 0) AS income, COALESCE(sum(carrier_share), 0) AS carrier_share, "
                  "COALESCE(sum(service_share), 0) AS service_share")
REPORT_TOTALS = {
    "income": _INCOME_TOTALS,
    "carriers": _INCOME_TOTALS,
    "classes": "count(*) AS n, COALESCE(sum(tickets), 0) AS tickets, COALESCE(sum(refunds), 0) AS refunds, "
               "COALESCE(sum(income), 0) AS income, COALESCE(sum(service_share), 0) AS service_share",
    "daily": "count(*) AS n, COALESCE(sum(payments), 0) AS payments, COALESCE(sum(paid), 0) AS paid, "
             "COALESCE(sum(refunds), 0) AS refunds, COALESCE(sum(refunded), 0) AS refunded, "
             "COALESCE(sum(net), 0) AS net",
    "refunds": "count(*) AS n, COALESCE(sum(amount), 0) AS amount",
    "expected": "count(*) AS n, COALESCE(sum(trips), 0) AS trips, COALESCE(sum(paid_tickets), 0) AS paid_tickets, "
                "COALESCE(sum(paid_amount), 0) AS paid_amount, COALESCE(sum(carrier_share), 0) AS carrier_share, "
                "COALESCE(sum(booked_tickets), 0) AS booked_tickets, "
                "COALESCE(sum(booked_amount), 0) AS booked_amount",
    "statuses": "count(*) AS n, COALESCE(sum(bookings), 0) AS bookings, COALESCE(sum(amount), 0) AS amount",
    "routes": "count(*) AS n, COALESCE(sum(bookings), 0) AS bookings",
    "load": "count(*) AS n, COALESCE(round(avg(load_pct), 1), 0) AS avg_load",
}

REPORT_ORDER = {"income": "4 DESC, 1", "carriers": "6 DESC, 1, 2", "daily": "1", "refunds": "2 DESC, 1",
                "expected": "5 DESC, 8 DESC, 1, 2", "routes": "2 DESC, 1", "load": "6 DESC, 3, 1, 2"}


def _report_rows(q, key, args, limit, offset=0):
    sql = REPORTS[key]["sql"]
    order = REPORT_ORDER.get(key)
    if order:
        sql = f"SELECT * FROM ({sql}) AS r ORDER BY {order}"
    return q(sql + " LIMIT %s OFFSET %s", args + (limit, offset))


def _check_report(key, date_from, date_to, role):
    if role is not None and role not in REPORTS[key]["roles"]:
        raise DbError("Отчёт недоступен для вашей роли")
    if date_from > date_to:
        raise DbError("Дата начала периода позже даты окончания")


def report_period():
    row = one("SELECT LEAST((SELECT min(paid_at) FROM payments), (SELECT min(created_at) FROM bookings))::date "
              "AS first_day")
    first = row["first_day"] if row else None
    return min(first, date.today()) if first else date.today()


def report_data(key, date_from, date_to, role=None):
    _check_report(key, date_from, date_to, role)
    args = (date_from, date_to)
    with separate_connection() as q:
        rows = _report_rows(q, key, args, PAGE_SIZE)
        totals = q(f"SELECT {REPORT_TOTALS[key]} FROM ({REPORTS[key]['sql']}) AS r", args)[0]
        chart = None
        if key == "daily":
            chart = list(reversed(q("SELECT day, net FROM report_daily(%s, %s) ORDER BY day DESC LIMIT 10", args)))
        elif key == "refunds":
            chart = q("SELECT reason, sum(amount) FROM report_refunds(%s, %s) GROUP BY reason ORDER BY 2 DESC", args)
        elif key == "load":
            chart = q("SELECT carrier, round(avg(load_pct), 1) FROM report_trip_load(%s, %s) "
                      "GROUP BY carrier ORDER BY 2 DESC LIMIT 10", args)
    pages = max(1, -(-totals["n"] // PAGE_SIZE))
    return {"rows": rows, "totals": totals, "chart": chart, "pages": pages}


def report_page_rows(key, date_from, date_to, page, role=None):
    _check_report(key, date_from, date_to, role)
    with separate_connection() as q:
        return _report_rows(q, key, (date_from, date_to), PAGE_SIZE, page * PAGE_SIZE)


def report_stream(key, date_from, date_to, role=None):
    _check_report(key, date_from, date_to, role)
    sql = REPORTS[key]["sql"]
    order = REPORT_ORDER.get(key)
    if order:
        sql = f"SELECT * FROM ({sql}) AS r ORDER BY {order}"
    return stream_rows(sql, (date_from, date_to))


SALES_HORIZON_DAYS = 93


def accounting_overview(date_from, date_to):
    args = (date_from, date_to)
    with separate_connection() as q:
        money = q("SELECT count(*) FILTER (WHERE sign = 1) AS payments, "
                  "       COALESCE(sum(amount) FILTER (WHERE sign = 1), 0) AS paid, "
                  "       count(*) FILTER (WHERE sign = -1) AS refunds, "
                  "       COALESCE(-sum(amount) FILTER (WHERE sign = -1), 0) AS refunded, "
                  "       COALESCE(sum(amount), 0) AS net, COALESCE(sum(carrier_part), 0) AS carriers, "
                  "       COALESCE(sum(service_part), 0) AS service "
                  "FROM money_flow(%s, %s)", args)[0]
        income = q(REPORTS["income"]["sql"], args)
        carriers = q(f"SELECT * FROM ({REPORTS['carriers']['sql']}) AS r ORDER BY carrier_share DESC LIMIT 10",
                     args)
        today = date.today()
        upcoming = q("SELECT COALESCE(sum(paid_tickets), 0) AS paid_tickets, "
                     "       COALESCE(sum(paid_amount), 0) AS paid_amount, "
                     "       COALESCE(sum(booked_tickets), 0) AS booked_tickets, "
                     "       COALESCE(sum(booked_amount), 0) AS booked_amount "
                     "FROM report_expected(%s, %s)", (today, today + timedelta(days=SALES_HORIZON_DAYS)))[0]
    return {"payments": money["payments"], "paid": money["paid"], "refunds": money["refunds"],
            "refunded": money["refunded"], "net": money["net"], "carriers_total": money["carriers"],
            "service": money["service"], "income": income, "carriers": carriers, "upcoming": upcoming}


def dashboard_data():
    today = date.today()
    month = (today.replace(day=1), today)
    with separate_connection() as q:
        d = q("SELECT (SELECT count(*) FROM passengers WHERE NOT is_deleted) AS passengers, "
              "       (SELECT count(*) FROM carriers WHERE NOT is_deleted) AS carriers, "
              "       (SELECT count(*) FROM trips WHERE departure_at > now() AND NOT is_cancelled) AS upcoming, "
              "       (SELECT COALESCE(sum(amount), 0) FROM money_flow(%s, %s)) AS month_income, "
              "       (SELECT count(*) FROM models_for_review()) AS model_requests", month)[0]
        income = q(REPORTS["income"]["sql"], month)
        routes = q(REPORTS["routes"]["sql"] + " LIMIT 8", (today - timedelta(days=30), today))
    return {"stats": d, "income": income, "routes": routes}
