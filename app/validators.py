import re
from datetime import date, datetime
from decimal import Decimal


class ValidationError(Exception):
    pass


LOGIN_RE = re.compile(r"^[A-Za-z0-9_.]{3,50}$")
NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё\- ']{1,149}$")
PHONE_RE = re.compile(r"^\+?[0-9 ()\-]{10,20}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9_%+\-]+(\.[A-Za-z0-9_%+\-]+)*@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
DOC_RE = re.compile(r"^[0-9]{10}$")
INN_RE = re.compile(r"^([0-9]{10}|[0-9]{12})$")


def text(value, title, max_len, required=True, min_len=1):
    value = (value or "").strip()
    if not value:
        if required:
            raise ValidationError(f"Заполните поле «{title}»")
        return None
    if len(value) < min_len:
        raise ValidationError(f"Поле «{title}»: не меньше {min_len} символов")
    if len(value) > max_len:
        raise ValidationError(f"Поле «{title}»: не больше {max_len} символов")
    return value


def full_name(value):
    value = " ".join((value or "").split())
    if not NAME_RE.match(value) or len(value.split()) < 2:
        raise ValidationError("ФИО: минимум фамилия и имя, только буквы, пробел и дефис")
    return value


NAME_PART_RE = re.compile(r"^[А-ЯЁ][а-яё]*(?:(?:-| |')[А-ЯЁа-яё][а-яё]*)*$")


def name_part(value, title, required=True):
    value = " ".join((value or "").split())
    if not value:
        if required:
            raise ValidationError(f"Заполните поле «{title}»")
        return None
    if len(value) > 60:
        raise ValidationError(f"Поле «{title}»: не больше 60 символов")
    if re.search(r"[A-Za-z]", value):
        raise ValidationError(f"Поле «{title}»: пишите русскими буквами, как в документе")
    if re.search(r"[^А-Яа-яЁё\- ']", value):
        raise ValidationError(f"Поле «{title}»: только буквы, дефис и апостроф")
    value = re.sub(r"[А-Яа-яЁё]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), value)
    if not NAME_PART_RE.match(value):
        raise ValidationError(f"Поле «{title}»: дефис и апостроф могут стоять только между буквами")
    return value


MODEL_RE = re.compile(r"^[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9 .\-/]*$")
REG_RE = re.compile(r"^[A-ZА-ЯЁ0-9][A-ZА-ЯЁ0-9 \-]*$")


def model_text(value, title, max_len=80):
    value = " ".join((value or "").split())
    if not value:
        raise ValidationError(f"Заполните поле «{title}»")
    if len(value) > max_len:
        raise ValidationError(f"Поле «{title}»: не больше {max_len} символов")
    if not MODEL_RE.match(value):
        raise ValidationError(f"Поле «{title}»: допустимы буквы, цифры, пробел, точка, дефис и «/»")
    if not re.search(r"[A-Za-zА-Яа-яЁё]", value):
        raise ValidationError(f"Поле «{title}» не может состоять только из цифр")
    return value


def reg_number(value):
    value = " ".join((value or "").upper().split())
    if not value:
        raise ValidationError("Заполните поле «Госномер или бортовой номер»")
    if len(value) > 20:
        raise ValidationError("Госномер или бортовой номер: не больше 20 символов")
    if not REG_RE.match(value):
        raise ValidationError("Госномер или бортовой номер: только буквы, цифры, пробел и дефис")
    if not re.search(r"[A-ZА-ЯЁ]", value):
        raise ValidationError("Госномер или бортовой номер не может состоять только из цифр")
    if len(re.sub(r"[ \-]", "", value)) < 4:
        raise ValidationError("Госномер или бортовой номер слишком короткий")
    return value


def login(value):
    value = (value or "").strip()
    if not value:
        raise ValidationError("Придумайте логин")
    if re.search(r"[А-Яа-яЁё]", value):
        raise ValidationError("Логин пишется латинскими буквами — переключите раскладку клавиатуры")
    if not LOGIN_RE.match(value):
        raise ValidationError("Логин: от 3 до 50 символов — латинские буквы, цифры, точка или подчёркивание")
    return value


PASSWORD_RULES = "не короче 8 символов: буквы, цифры и спецсимвол (!@#$%^&* и т. п.)"


def password(value, repeat=None):
    value = value or ""
    if not value:
        raise ValidationError("Придумайте пароль")
    if len(value) < 8:
        raise ValidationError("Пароль должен быть не короче 8 символов")
    if len(value) > 64:
        raise ValidationError("Пароль слишком длинный (не более 64 символов)")
    if any(ch.isspace() for ch in value):
        raise ValidationError("Пароль не должен содержать пробелов")
    if not any(ch.isalpha() for ch in value):
        raise ValidationError("Пароль должен содержать хотя бы одну букву")
    if not any(ch.isdigit() for ch in value):
        raise ValidationError("Пароль должен содержать хотя бы одну цифру")
    if all(ch.isalnum() for ch in value):
        raise ValidationError("Пароль должен содержать хотя бы один спецсимвол, например ! @ # $ % _ -")
    if repeat is not None and value != repeat:
        raise ValidationError("Пароли не совпадают")
    return value


def optional(regex, value, message):
    value = (value or "").strip()
    if not value:
        return None
    if not regex.match(value):
        raise ValidationError(message)
    return value


def phone(value):
    value = (value or "").strip()
    if not value or value == "+7":
        return None
    if not PHONE_RE.match(value):
        raise ValidationError("Телефон: только цифры, пробел, скобки и дефис, например +7 (900) 123-45-67")
    digits = re.sub(r"[^0-9]", "", value)
    if len(digits) != 11 or digits[0] not in "78":
        raise ValidationError("Телефон: укажите номер полностью — +7 и 10 цифр")
    return value


def email(value):
    value = (value or "").strip()
    if len(value) > 100:
        raise ValidationError("Email: не больше 100 символов")
    return optional(EMAIL_RE, value, "Email указан неверно, пример: name@mail.ru")


def inn(value):
    return optional(INN_RE, value, "ИНН — 10 или 12 цифр")


def parse_date(value, title="Дата", required=True):
    value = (value or "").strip()
    if not value:
        if required:
            raise ValidationError(f"Заполните поле «{title}»")
        return None
    try:
        return datetime.strptime(value, "%d.%m.%Y").date()
    except ValueError:
        raise ValidationError(f"{title}: формат ДД.ММ.ГГГГ") from None


def integer(value, title, low, high):
    value = str(value if value is not None else "").strip()
    if not value:
        raise ValidationError(f"Заполните поле «{title}»")
    if not value.isdecimal() or len(value) > 9:
        raise ValidationError(f"{title}: укажите целое число от {low} до {high}")
    n = int(value)
    if not low <= n <= high:
        raise ValidationError(f"{title}: от {low} до {high}")
    return n


def money(value, title, low=Decimal("0.01"), high=Decimal("10000000")):
    value = str(value if value is not None else "").replace(",", ".").replace(" ", "")
    if not value:
        raise ValidationError(f"Заполните поле «{title}»")
    if not re.match(r"^[0-9]{1,9}(\.[0-9]{1,2})?$", value):
        raise ValidationError(f"{title}: укажите число, например 1500 или 1500.50")
    n = Decimal(value)
    if not low <= n <= high:
        raise ValidationError(f"{title}: от {low} до {high}")
    return n.quantize(Decimal("0.01"))


PASSPORT, BIRTH_CERT = "Паспорт РФ", "Свидетельство о рождении"
CERT_RE = re.compile(r"^[IVXLC]{1,6}-[А-ЯЁ]{2} [0-9]{6}$")
_LAT_TO_CYR = str.maketrans("ABEKMHOPCTXY", "АВЕКМНОРСТХУ")


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def traveler_birth_date(value):
    d = parse_date(value, "Дата рождения")
    if d > date.today() or d < date(1900, 1, 1):
        raise ValidationError("Дата рождения вне допустимого диапазона")
    return d


def traveler_doc(doc_type, value, birth, travel_day=None):
    day = travel_day or date.today()
    if doc_type in (PASSPORT, BIRTH_CERT) and age_on(birth, date.today()) < 14 <= age_on(birth, day):
        raise ValidationError("К дате поездки пассажиру исполнится 14 лет: ехать можно только по паспорту РФ, "
                              "а его выдают после 14 лет. Оформите билет, когда паспорт будет получен")
    if doc_type == PASSPORT:
        number = (value or "").replace(" ", "")
        if not DOC_RE.match(number):
            raise ValidationError("Серия и номер паспорта — ровно 10 цифр")
        if age_on(birth, date.today()) < 14 or age_on(birth, day) < 14:
            raise ValidationError("Паспорт РФ выдаётся с 14 лет — выберите «Свидетельство о рождении»")
        return number
    if doc_type == BIRTH_CERT:
        raw = " ".join((value or "").upper().split())
        m = re.match(r"^([IVXLCІ1]+)\s*-?\s*([A-ZА-ЯЁ]{2})\s*([0-9]{6})$", raw)
        if not m:
            raise ValidationError("Свидетельство о рождении: формат IV-АР 123456")
        roman = m.group(1).replace("І", "I").replace("1", "I")
        number = f"{roman}-{m.group(2).translate(_LAT_TO_CYR)} {m.group(3)}"
        if not CERT_RE.match(number):
            raise ValidationError("Свидетельство о рождении: формат IV-АР 123456")
        if age_on(birth, day) >= 14:
            raise ValidationError("По свидетельству о рождении билет оформляется только детям до 14 лет "
                                  "на дату поездки — укажите паспорт")
        return number
    raise ValidationError("Выберите тип документа")


def card_number(value):
    digits = re.sub(r"[\s-]", "", value or "")
    if not digits:
        raise ValidationError("Введите номер банковской карты")
    if not re.fullmatch(r"[0-9]{16,19}", digits):
        raise ValidationError("Номер карты должен содержать 16–19 цифр")
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    if total % 10:
        raise ValidationError("Номер карты введён с ошибкой: не сходится контрольная цифра")
    return digits


def card_expiry(value, today=None):
    m = re.fullmatch(r"\s*([0-9]{2})\s*/\s*([0-9]{2})\s*", value or "")
    if not m:
        raise ValidationError("Срок действия карты укажите в формате ММ/ГГ")
    month, year = int(m.group(1)), 2000 + int(m.group(2))
    if not 1 <= month <= 12:
        raise ValidationError("Месяц срока действия — от 01 до 12")
    today = today or date.today()
    if (year, month) < (today.year, today.month):
        raise ValidationError("Срок действия карты истёк")
    if year > today.year + 15:
        raise ValidationError("Срок действия карты указан неверно")
    return month, year


def card_cvc(value):
    if not re.fullmatch(r"[0-9]{3}", (value or "").strip()):
        raise ValidationError("Код CVC/CVV — три цифры с обратной стороны карты")
    return value.strip()
