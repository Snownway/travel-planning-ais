import csv
import hashlib
import os
import random
from datetime import date, datetime, timedelta

random.seed(2026)


def H(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${salt.hex()}${digest.hex()}"


DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
now = datetime(2026, 10, 15, 12, 0)

COLUMNS = {
    "transport_types": ["id", "name", "description"],
    "cities": ["id", "name", "region"],
    "booking_statuses": ["id", "name", "description"],
    "seat_classes": ["id", "name", "markup_pct", "description"],
    "employees": ["id", "full_name", "role", "login", "password_hash", "is_active", "created_by", "created_at"],
    "carriers": ["id", "name", "transport_type_id", "inn", "phone", "email", "login", "password_hash"],
    "passengers": ["id", "login", "password_hash", "phone", "email", "registered_at", "is_blocked"],
    "travelers": ["id", "passenger_id", "last_name", "first_name", "middle_name", "birth_date", "doc_type",
                  "doc_number", "is_self", "is_saved"],
    "vehicle_models": ["id", "transport_type_id", "manufacturer", "model_name", "seats_total", "status",
                       "requested_by", "reviewed_by"],
    "vehicles": ["id", "carrier_id", "model_id", "reg_number"],
    "vehicle_seats": ["vehicle_id", "seat_number", "class_id"],
    "routes": ["id", "from_city_id", "to_city_id", "transport_type_id", "distance_km"],
    "trips": ["id", "trip_number", "route_id", "vehicle_id", "departure_at", "arrival_at", "is_cancelled"],
    "trip_prices": ["trip_id", "class_id", "base_price", "markup_pct"],
    "bookings": ["id", "traveler_id", "trip_id", "seat_number", "class_id", "status_id", "price_at_moment",
                 "route_name_at_moment", "created_at", "cancelled_by_employee_id"],
    "payments": ["id", "booking_id", "amount", "method", "paid_at", "refunded_at"],
}
rows = {t: [] for t in COLUMNS}
NO_ID = {"vehicle_seats", "trip_prices"}


def add(table, *values):
    if table in NO_ID:
        rows[table].append(values)
        return None
    rows[table].append((len(rows[table]) + 1,) + values)
    return len(rows[table])


def ts(d):
    return f"{d:%Y-%m-%d %H:%M}"


AIR, RAIL, BUS = 1, 2, 3
for n, d in [("Авиа", "Воздушные перевозки"), ("Железнодорожный", "Поезда дальнего следования"),
             ("Автобус", "Междугородние автобусные рейсы")]:
    add("transport_types", n, d)

cities = [("Оренбург", "Оренбургская область"), ("Москва", "г. Москва"),
          ("Санкт-Петербург", "г. Санкт-Петербург"), ("Самара", "Самарская область"),
          ("Уфа", "Республика Башкортостан"), ("Казань", "Республика Татарстан"),
          ("Екатеринбург", "Свердловская область"), ("Челябинск", "Челябинская область"),
          ("Орск", "Оренбургская область"), ("Бузулук", "Оренбургская область"),
          ("Сочи", "Краснодарский край"), ("Магнитогорск", "Челябинская область"),
          ("Новосибирск", "Новосибирская область"), ("Пермь", "Пермский край"),
          ("Нижний Новгород", "Нижегородская область"), ("Волгоград", "Волгоградская область"),
          ("Саратов", "Саратовская область"), ("Тюмень", "Тюменская область"),
          ("Краснодар", "Краснодарский край"), ("Ростов-на-Дону", "Ростовская область"),
          ("Воронеж", "Воронежская область"), ("Ульяновск", "Ульяновская область"),
          ("Пенза", "Пензенская область"), ("Тольятти", "Самарская область"),
          ("Стерлитамак", "Республика Башкортостан"), ("Новотроицк", "Оренбургская область"),
          ("Набережные Челны", "Республика Татарстан"), ("Курган", "Курганская область"),
          ("Омск", "Омская область"), ("Минеральные Воды", "Ставропольский край")]
for n, r in cities:
    add("cities", n, r)
city_name = {i + 1: n for i, (n, _) in enumerate(cities)}
C = {n: i + 1 for i, (n, _) in enumerate(cities)}

for n, d in [("Забронировано", "Место закреплено, ожидается оплата"),
             ("Оплачено", "Билет оплачен и выписан"),
             ("Использовано", "Пассажир прошёл посадку, поездка состоялась"),
             ("Отменено", "Неоплаченное бронирование отменено"),
             ("Возврат", "Оплаченный билет отменён, деньги возвращены")]:
    add("booking_statuses", n, d)

ECO, COMF, BIZ = 1, 2, 3
MARKUP = {ECO: 5.00, COMF: 8.00, BIZ: 12.00}
OLD_MARKUP = {ECO: 4.00, COMF: 7.00, BIZ: 10.00}
for cid, n, d in [(ECO, "Эконом", "Стандартное место"),
                  (COMF, "Комфорт", "Места с увеличенным пространством, приоритетная посадка"),
                  (BIZ, "Бизнес", "Повышенный комфорт, питание, возврат без удержаний")]:
    add("seat_classes", n, f"{MARKUP[cid]:.2f}", d)

created0 = datetime(2026, 8, 1, 9, 0)
add("employees", "Соколова Марина Игоревна", "Администратор", "admin", H("Admin#2026"), True, None, ts(created0))
add("employees", "Петрова Анна Сергеевна", "Администратор", "petrova", H("Admin#2026"), True, 1,
    ts(created0 + timedelta(days=3)))
add("employees", "Белова Ирина Викторовна", "Бухгалтер", "buh", H("Buh#2026"), True, 1,
    ts(created0 + timedelta(days=5)))

carriers = [
    ("АвиаЛиния «Южный Урал»", AIR, "5610000101", "+7 3532 40-10-10", "info@yu-avia.ru", "yuavia", "ЮУ"),
    ("Авиакомпания «Степной ветер»", AIR, "5610000202", "+7 3532 40-20-20", "sales@stepwind.ru", "stepwind", "СВ"),
    ("Авиакомпания «Волга Авиа»", AIR, "6315000808", "+7 846 300-80-80", "info@volga-avia.ru", "volgaavia", "ВА"),
    ("ЖелДорЭкспресс", RAIL, "7701000303", "+7 800 100-30-30", "help@zde.ru", "zde", "Э"),
    ("Уральский экспресс", RAIL, "6601000404", "+7 343 200-40-40", "office@uralexp.ru", "uralexp", "У"),
    ("Северный экспресс", RAIL, "7802000909", "+7 812 400-90-90", "info@sevexp.ru", "sevexp", "С"),
    ("ОренАвтоТранс", BUS, "5611000505", "+7 3532 55-05-05", "bus@orenauto.ru", "orenauto", "ОА"),
    ("ВолгаБас", BUS, "6316000606", "+7 846 260-06-06", "info@volgabus.ru", "volgabus", "ВБ"),
    ("Урал-Тур", BUS, "7451001010", "+7 351 700-10-10", "go@ural-tour.ru", "uraltur", "УТ"),
    ("БашАвтоЛайн", BUS, "0274001111", "+7 347 290-11-11", "info@bashline.ru", "bashline", "БЛ"),
]
for n, t, inn, ph, em, lg, _ in carriers:
    add("carriers", n, t, inn, ph, em, lg, H("Carrier#2026"))
carrier_type = {i + 1: c[1] for i, c in enumerate(carriers)}
carrier_prefix = {i + 1: c[6] for i, c in enumerate(carriers)}

models = [
    (AIR, "Sukhoi", "Superjet 100", 98, "Одобрена", None),
    (AIR, "Airbus", "A320", 158, "Одобрена", None),
    (AIR, "Airbus", "A321", 190, "Одобрена", None),
    (AIR, "Boeing", "737-800 NG", 189, "Одобрена", None),
    (AIR, "ATR", "ATR 72-500", 70, "Одобрена", None),
    (AIR, "Bombardier", "CRJ200", 50, "Одобрена", None),
    (AIR, "Яковлев", "МС-21-300", 163, "Одобрена", None),
    (RAIL, "ТВЗ", "Купейный вагон 61-4440", 36, "Одобрена", None),
    (RAIL, "ТВЗ", "Плацкартный вагон 61-4447", 54, "Одобрена", None),
    (RAIL, "ТВЗ", "Вагон СВ 61-4458", 18, "Одобрена", None),
    (RAIL, "ТВЗ", "Двухэтажный купейный вагон 61-4465", 64, "Одобрена", None),
    (BUS, "ПАЗ", "Вектор Next", 25, "Одобрена", None),
    (BUS, "Higer", "KLQ6128", 51, "Одобрена", None),
    (BUS, "Yutong", "ZK6122H9", 49, "Одобрена", None),
    (BUS, "Neoplan", "Tourliner", 53, "Одобрена", None),
    (BUS, "Golden Dragon", "XML6127", 45, "Одобрена", None),
    (BUS, "МАЗ", "МАЗ-251", 44, "Одобрена", None),
    (BUS, "ГАЗ", "ГАЗель Next", 19, "Одобрена", None),
    (AIR, "Embraer", "E190", 100, "На рассмотрении", 2),
    (BUS, "Yutong", "ZK6938HB9", 35, "На рассмотрении", 10),
]
model_seats = {}
model_type = {}
for t, mf, mn, s, st, req in models:
    mid = add("vehicle_models", t, mf, mn, s, st, req, 1 if st == "Одобрена" and req else None)
    model_seats[mid] = s
    model_type[mid] = t
M = {f"{mf} {mn}": i + 1 for i, (_, mf, mn, *_rest) in enumerate(models)}

fleet = {
    1: [("Sukhoi Superjet 100", "RA-89101"), ("Sukhoi Superjet 100", "RA-89102"), ("Airbus A320", "RA-73201"),
        ("Bombardier CRJ200", "RA-67211")],
    2: [("Boeing 737-800 NG", "RA-73802"), ("ATR ATR 72-500", "RA-67203"), ("Airbus A321", "RA-73721"),
        ("Embraer E190", "RA-89150")],
    3: [("Яковлев МС-21-300", "RA-73051"), ("Airbus A320", "RA-73236"), ("ATR ATR 72-500", "RA-67244")],
    4: [("ТВЗ Купейный вагон 61-4440", "ЖДЭ-015-04"), ("ТВЗ Плацкартный вагон 61-4447", "ЖДЭ-015-07"),
        ("ТВЗ Вагон СВ 61-4458", "ЖДЭ-117-01"), ("ТВЗ Купейный вагон 61-4440", "ЖДЭ-117-05")],
    5: [("ТВЗ Купейный вагон 61-4440", "УЭ-039-06"), ("ТВЗ Плацкартный вагон 61-4447", "УЭ-039-09"),
        ("ТВЗ Двухэтажный купейный вагон 61-4465", "УЭ-145-03")],
    6: [("ТВЗ Купейный вагон 61-4440", "СЭ-021-05"), ("ТВЗ Вагон СВ 61-4458", "СЭ-021-02"),
        ("ТВЗ Плацкартный вагон 61-4447", "СЭ-063-08")],
    7: [("ПАЗ Вектор Next", "А101АА56"), ("Higer KLQ6128", "А202АА56"), ("Yutong ZK6122H9", "А303АА56"),
        ("ГАЗ ГАЗель Next", "А404АА56")],
    8: [("Neoplan Tourliner", "В404ВВ63"), ("Golden Dragon XML6127", "В505ВВ63"), ("Higer KLQ6128", "В606ВВ63")],
    9: [("МАЗ МАЗ-251", "Е707ЕЕ74"), ("Yutong ZK6122H9", "Е808ЕЕ74"), ("ГАЗ ГАЗель Next", "Е909ЕЕ74")],
    10: [("Neoplan Tourliner", "К111КК02"), ("МАЗ МАЗ-251", "К222КК02"), ("Yutong ZK6938HB9", "К333КК02")],
}
LETTERS_PER_ROW = {AIR: 6, RAIL: 4, BUS: 4}


def seat_layout(model_key, seats, variant):
    cls = {}
    for n in range(1, seats + 1):
        cls[n] = ECO
    t = model_type[M[model_key]]
    if t == AIR:
        per_row = 4 if seats <= 70 else 6
        biz_rows = 0 if seats <= 70 else (2 if variant % 2 == 0 else 3)
        comf_rows = 2 if seats <= 70 else (3 if variant % 3 == 0 else 2)
        for n in range(1, seats + 1):
            row = (n - 1) // per_row
            if row < biz_rows:
                cls[n] = BIZ
            elif row < biz_rows + comf_rows:
                cls[n] = COMF
    elif "СВ" in model_key:
        cls = {n: BIZ for n in range(1, seats + 1)}
    elif "купейный" in model_key.lower():
        for n in range(1, (16 if "Двухэтажный" in model_key else 8 + 4 * (variant % 2)) + 1):
            cls[n] = COMF
    elif t == BUS and seats >= 40:
        for n in range(1, 5 + 4 * (variant % 2)):
            cls[n] = COMF
    return cls


vehicles = []
variant = 0
for cid, lst in fleet.items():
    for mkey, reg in lst:
        mid = M[mkey]
        vid = add("vehicles", cid, mid, reg)
        variant += 1
        layout = seat_layout(mkey, model_seats[mid], variant)
        for n, cl in layout.items():
            add("vehicle_seats", vid, n, cl)
        approved = models[mid - 1][4] == "Одобрена"
        vehicles.append((vid, cid, mid, model_seats[mid], layout, approved))

pairs = [("Оренбург", "Москва", 1480), ("Оренбург", "Санкт-Петербург", 2150), ("Оренбург", "Самара", 410),
         ("Оренбург", "Уфа", 380), ("Оренбург", "Казань", 770), ("Оренбург", "Екатеринбург", 940),
         ("Оренбург", "Орск", 280), ("Оренбург", "Бузулук", 250), ("Оренбург", "Сочи", 2040),
         ("Оренбург", "Челябинск", 760), ("Оренбург", "Новотроицк", 270), ("Оренбург", "Стерлитамак", 260),
         ("Оренбург", "Саратов", 760), ("Оренбург", "Минеральные Воды", 1820), ("Оренбург", "Новосибирск", 2400),
         ("Самара", "Москва", 1060), ("Уфа", "Москва", 1350), ("Екатеринбург", "Москва", 1790),
         ("Казань", "Москва", 820), ("Самара", "Казань", 360), ("Орск", "Магнитогорск", 300),
         ("Самара", "Тольятти", 90), ("Самара", "Ульяновск", 220), ("Самара", "Саратов", 440),
         ("Уфа", "Стерлитамак", 140), ("Уфа", "Набережные Челны", 290), ("Уфа", "Челябинск", 410),
         ("Челябинск", "Екатеринбург", 210), ("Челябинск", "Курган", 270), ("Екатеринбург", "Тюмень", 330),
         ("Екатеринбург", "Пермь", 360), ("Казань", "Нижний Новгород", 400), ("Москва", "Санкт-Петербург", 710),
         ("Москва", "Сочи", 1620), ("Москва", "Краснодар", 1350), ("Москва", "Ростов-на-Дону", 1070),
         ("Москва", "Воронеж", 520), ("Москва", "Нижний Новгород", 420), ("Самара", "Пенза", 390),
         ("Саратов", "Волгоград", 390), ("Тюмень", "Омск", 630), ("Омск", "Новосибирск", 650),
         ("Москва", "Новосибирск", 3350), ("Москва", "Минеральные Воды", 1650)]
routes = []
for a, b, km in pairs:
    routes += [(C[a], C[b], km), (C[b], C[a], km)]
route_km = {(a, b): km for a, b, km in routes}


def suits(t, km):
    return {AIR: km >= 700, RAIL: 300 <= km <= 2500, BUS: km <= 800}[t]


route_id = {}
for t in (AIR, RAIL, BUS):
    for a, b, km in routes:
        if suits(t, km):
            route_id[(a, b, t)] = add("routes", a, b, t, km)


SPEED = {AIR: 650, RAIL: 70, BUS: 65}
RATE = {AIR: 4.2, RAIL: 2.0, BUS: 1.6}
CLASS_K = {ECO: 1.0, COMF: 1.45, BIZ: 2.3}

start, end = datetime(2026, 8, 20), datetime(2027, 1, 25)
pair_ids = {}
trips = []
trip_prices = {}
used_pairs = {}
for vid, cid, mid, seats, layout, approved in vehicles:
    if not approved:
        continue
    t = carrier_type[cid]
    options = [(a, b) for (a, b), km in route_km.items() if a < b and suits(t, km)]
    options.sort(key=lambda p: (-(1 in p) - (2 in p), used_pairs.get((t, p), 0), random.random()))
    a, b = options[min(len(options) - 1, random.randint(0, 6))]
    used_pairs[(t, (a, b))] = used_pairs.get((t, (a, b)), 0) + 1
    km = route_km[(a, b)]
    dur = timedelta(hours=km / SPEED[t] + (1.0 if t == AIR else 0.2))
    period = random.choice([1, 2, 2, 3]) if t != BUS or km > 300 else 1
    hour = random.choice([6, 7, 8, 9, 10, 12, 14, 16, 18, 20])
    pair_no = len(pair_ids) + 1
    pair_ids[(vid, a, b)] = pair_no
    if t == AIR:
        out_no, back_no = f"{carrier_prefix[cid]}-{100 + 2 * pair_no - 1}", f"{carrier_prefix[cid]}-{100 + 2 * pair_no}"
    elif t == RAIL:
        out_no, back_no = f"{2 * pair_no - 1:03d}{carrier_prefix[cid]}", f"{2 * pair_no:03d}{carrier_prefix[cid]}"
    else:
        out_no, back_no = f"{carrier_prefix[cid]}-{500 + 2 * pair_no - 1}", f"{carrier_prefix[cid]}-{500 + 2 * pair_no}"
    eco = round(km * RATE[t] * random.uniform(0.9, 1.15), -1)
    day = start + timedelta(days=random.randint(0, period - 1))
    while day < end:
        dep = day.replace(hour=hour, minute=random.choice([0, 15, 30, 45]))
        for (x, y, num) in ((a, b, out_no), (b, a, back_no)):
            arr = dep + dur
            arr = arr.replace(minute=(arr.minute // 5) * 5, second=0)
            cancelled = random.random() < 0.01
            tid = add("trips", num, route_id[(x, y, t)], vid, ts(dep), ts(arr), cancelled)
            markup = OLD_MARKUP if dep < datetime(2026, 10, 1) else MARKUP
            prices = {}
            for cl in sorted(set(layout.values())):
                base = max(100.0, round(eco * CLASS_K[cl] * random.uniform(0.97, 1.03), -1))
                add("trip_prices", tid, cl, f"{base:.2f}", f"{markup[cl]:.2f}")
                prices[cl] = (base, round(base * (1 + markup[cl] / 100), 2))
            trip_prices[tid] = prices
            trips.append((tid, route_id[(x, y, t)], cid, vid, dep, arr, cancelled, (x, y), layout))
            back = arr + timedelta(minutes=random.choice([90, 120, 150, 180]))
            dep = back.replace(minute=(back.minute // 15) * 15)
        day = max(day + timedelta(days=period), datetime(dep.year, dep.month, dep.day) + timedelta(days=1))

first = ["Иван", "Алексей", "Дмитрий", "Сергей", "Артём", "Никита", "Максим", "Тимур", "Руслан", "Егор",
         "Андрей", "Павел", "Кирилл", "Роман", "Олег", "Илья", "Владимир", "Михаил", "Денис", "Ринат"]
firstf = ["Анна", "Мария", "Екатерина", "Ольга", "Дарья", "Алина", "Елена", "Юлия", "Ксения", "Виктория",
          "Наталья", "Светлана", "Татьяна", "Полина", "Софья", "Ирина", "Валерия", "Диана", "Регина", "Лилия"]
last = ["Иванов", "Смирнов", "Кузнецов", "Попов", "Васильев", "Петров", "Соколов", "Михайлов",
        "Новиков", "Фёдоров", "Морозов", "Волков", "Алексеев", "Лебедев", "Семёнов", "Егоров",
        "Павлов", "Козлов", "Степанов", "Николаев", "Галиев", "Ахметов", "Сафин", "Мухаметов",
        "Орлов", "Андреев", "Макаров", "Никитин", "Захаров", "Зайцев", "Соловьёв", "Борисов",
        "Яковлев", "Григорьев", "Романов", "Воробьёв", "Сергеев", "Кузьмин", "Фролов", "Александров",
        "Абрамов", "Хабибуллин", "Гарипов", "Шарипов", "Юсупов", "Тарасов", "Белов", "Комаров"]
mid_m = ["Иванович", "Сергеевич", "Петрович", "Алексеевич", "Маратович", "Андреевич", "Олегович",
         "Дмитриевич", "Владимирович", "Рустамович", "Павлович", "Николаевич"]
mid_f = [m[:-2] + "на" for m in mid_m]
translit = str.maketrans({"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
                          "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
                          "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "c",
                          "ч": "ch", "ш": "sh", "щ": "sch", "ы": "y", "э": "e", "ю": "yu", "я": "ya",
                          "ь": "", "ъ": ""})
logins = {"admin", "petrova", "buh"} | {c[5] for c in carriers}
travelers_of = {}


def phone():
    return f"+7 9{random.randint(10, 99)} {random.randint(100, 999)}-{random.randint(10, 99)}-{random.randint(10, 99)}"


def cert():
    return f"{random.choice(['I', 'II', 'III', 'IV', 'V'])}-{random.choice(['АР', 'РА', 'ЖО', 'МЮ', 'ЕК'])} " \
           f"{random.randint(100000, 999999)}"


def passenger(login, blocked=False, registered=None):
    logins.add(login)
    reg = registered or datetime(2026, random.randint(1, 8), random.randint(1, 28), random.randint(8, 22),
                                 random.randint(0, 59))
    return add("passengers", login, H("Travel#2026"), phone(), login + "@mail.ru", ts(reg), blocked)


def traveler(pid, ln, fn, mn, bd, doc_type, number, is_self, saved):
    tid = add("travelers", pid, ln, fn, mn, bd, doc_type, number, is_self, saved)
    travelers_of.setdefault(pid, []).append((tid, bd))
    return tid


p = passenger("nikolaev9", registered=datetime(2026, 3, 12, 19, 40))
traveler(p, "Николаева", "Екатерина", "Ивановна", date(2001, 3, 4), "Паспорт РФ", "5315643446", True, True)
traveler(p, "Николаев", "Руслан", "Андреевич", date(2020, 3, 30), "Свидетельство о рождении", "II-МЮ 140570",
         False, True)
traveler(p, "Николаева", "Юлия", "Ивановна", date(2017, 10, 28), "Свидетельство о рождении", "III-АР 270533",
         False, True)
p = passenger("mihaylov99", registered=datetime(2026, 2, 3, 10, 15))
traveler(p, "Михайлов", "Иван", "Маратович", date(1994, 6, 12), "Паспорт РФ", "5321101111", True, True)
p = passenger("vasilev8", blocked=True)
traveler(p, "Васильева", "Анна", "Олеговна", date(1988, 9, 2), "Паспорт РФ", "5312456789", True, True)
p = passenger("novikov9", blocked=True)
traveler(p, "Новиков", "Максим", "Петрович", date(1979, 1, 25), "Паспорт РФ", "5309112233", True, True)
passenger("sidorov_new", registered=datetime(2026, 10, 14, 18, 5))
demo_count = len(rows["passengers"])

NP = 600
while len(rows["passengers"]) < NP:
    fem = random.random() < 0.47
    ln = random.choice(last)
    lnf = ln + "а"
    fn, mn = (random.choice(firstf), random.choice(mid_f)) if fem else (random.choice(first), random.choice(mid_m))
    lg = ln.lower().translate(translit)
    while lg in logins:
        lg += str(random.randint(1, 9))
    pid = passenger(lg)
    bd = date(random.randint(1958, 2008), random.randint(1, 12), random.randint(1, 28))
    doc = f"53{random.randint(10, 24):02d}{random.randint(100000, 999999)}"
    traveler(pid, lnf if fem else ln, fn, mn, bd, "Паспорт РФ", doc, True, random.random() < 0.8)
    if random.random() < 0.3:
        for _ in range(random.randint(1, 2)):
            kid_f = random.random() < 0.5
            kfn = random.choice(firstf if kid_f else first)
            father = random.choice(first)
            kmn = (father + ("овна" if not father.endswith("й") else "евна")) if kid_f else \
                  (father + ("ович" if not father.endswith("й") else "евич"))
            kbd = date(random.randint(2014, 2024), random.randint(1, 12), random.randint(1, 28))
            traveler(pid, ln + ("а" if kid_f else ""), kfn, kmn, kbd, "Свидетельство о рождении", cert(), False,
                     random.random() < 0.8)
    if random.random() < 0.15:
        mate_f = not fem
        mfn, mmn = (random.choice(firstf), random.choice(mid_f)) if mate_f else \
                   (random.choice(first), random.choice(mid_m))
        mbd = date(random.randint(1958, 2006), random.randint(1, 12), random.randint(1, 28))
        traveler(pid, lnf if mate_f else ln, mfn, mmn, mbd, "Паспорт РФ",
                 f"53{random.randint(10, 24):02d}{random.randint(100000, 999999)}", False, random.random() < 0.6)

buyers = [pid for pid in range(1, NP + 1) if pid in travelers_of and pid not in (3, 4)]


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


used_trav = set()
for tid, rid, cid, vid, dep, arr, cancelled, (a, b), layout in trips:
    days = (dep - now).total_seconds() / 86400
    if days < -55 or days > 70:
        continue
    seats = len(layout)
    pop = 1.0 + (0.5 if 2 in (a, b) else 0) + (0.3 if 1 in (a, b) else 0) + (0.2 if C["Сочи"] in (a, b) else 0)
    if days > 0:
        target = random.uniform(0.05, 0.4) * pop * max(0.2, 1 - days / 60)
    else:
        target = random.uniform(0.3, 0.75) * pop
    n = min(seats, max(0, int(round(seats * min(target, 0.95)))))
    rname = f"{city_name[a]} — {city_name[b]}"
    for seat in random.sample(range(1, seats + 1), n):
        cl = layout[seat]
        price = trip_prices[tid][cl][1]
        created = dep - timedelta(days=random.randint(1, 45), hours=random.randint(0, 20))
        if created > now:
            created = now - timedelta(hours=random.randint(1, 72))
        pas = random.choice(buyers)
        own = travelers_of[pas]
        cands = [own[0]] * 4 + own[1:]
        random.shuffle(cands)
        trav = None
        for tr, bd in cands:
            if (tid, tr) in used_trav:
                continue
            kid = rows["travelers"][tr - 1][6] == "Свидетельство о рождении"
            if kid and age_on(bd, dep.date()) >= 14:
                continue
            trav = tr
            break
        if trav is None:
            continue
        used_trav.add((tid, trav))
        paid = random.random() < 0.9
        refund_reason = None
        if cancelled:
            status = 5 if paid else 4
            refund_reason = "trip" if paid else None
        elif dep < now:
            status = 3 if paid else 4
        else:
            status = 2 if paid else 1
        if status in (2, 3) and random.random() < 0.035:
            status, refund_reason = 5, "passenger"
        elif status == 1 and random.random() < 0.05:
            status = 4
        emp = None
        if status in (4, 5) and not cancelled and random.random() < 0.25:
            emp = random.choice([1, 2])
        bid = add("bookings", trav, tid, seat, cl, status, f"{price:.2f}", rname, ts(created), emp)
        if status in (2, 3, 5):
            pt = created + timedelta(minutes=random.randint(3, 600))
            if pt >= now:
                pt = created + (now - created) * random.uniform(0.1, 0.9)
            refunded = None
            if status == 5:
                latest = min(dep, now)
                if latest <= pt:
                    latest = now
                refunded = ts(pt + (latest - pt) * random.uniform(0.2, 0.95))
            meth = random.choices(["Карта", "СБП", "Наличные"], weights=[60, 32, 8])[0]
            add("payments", bid, f"{price:.2f}", meth, ts(pt), refunded)


def cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return v


os.makedirs(DATA_DIR, exist_ok=True)
for name in os.listdir(DATA_DIR):
    if name.endswith(".csv") and name[:-4] not in COLUMNS:
        os.remove(os.path.join(DATA_DIR, name))
for table, columns in COLUMNS.items():
    with open(os.path.join(DATA_DIR, table + ".csv"), "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([cell(v) for v in r] for r in rows[table])
print(", ".join(f"{t}: {len(r)}" for t, r in rows.items()))
