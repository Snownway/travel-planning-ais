from reportlab.graphics.barcode.code128 import Code128

_TRANSLIT = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
             "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
             "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
             "щ": "shch", "ъ": "ie", "ы": "y", "ь": "", "э": "e", "ю": "iu", "я": "ia"}

EN = {
    "Эконом": "Economy", "Комфорт": "Comfort", "Бизнес": "Business",
    "Авиа": "Air", "Железнодорожный": "Rail", "Автобус": "Bus",
    "Забронировано": "Booked", "Оплачено": "Paid", "Использовано": "Used",
    "Отменено": "Cancelled", "Возврат": "Refunded",
    "Паспорт РФ": "Russian passport", "Свидетельство о рождении": "Birth certificate",
    "Карта": "Card", "СБП": "SBP (fast payment)", "Наличные": "Cash",
}


def translit(text):
    out = []
    for ch in text or "":
        low = ch.lower()
        if low in _TRANSLIT:
            t = _TRANSLIT[low]
            out.append(t.capitalize() if ch.isupper() else t)
        else:
            out.append(ch)
    return "".join(out)


def en(value):
    return EN.get(value, translit(value))


def ticket_number(booking_id):
    return f"{int(booking_id):010d}"


def barcode_bars(code):
    b = Code128(code)
    b.validate()
    b.encode()
    b.decompose()
    return [" ABCD".index(ch.upper()) for ch in b.decomposed]


def mask_doc(number):
    if not number:
        return ""
    return number[:2] + "*" * max(0, len(number) - 6) + number[-4:]
