import sys

import customtkinter as ctk

FONT = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"

NAVY = "#14213D"
NAVY_2 = "#22325C"
NAVY_3 = "#2E4373"
ACCENT = "#059669"
ACCENT_HOVER = "#047857"
ACCENT_BRIGHT = "#10B981"
ACCENT_LIGHT = "#D1FAE5"
ACCENT_SOFT = "#ECFDF5"
ACCENT_MID = "#A7F3D0"
BG = "#EEF1F7"
CARD = "#FFFFFF"
BORDER = "#DDE3EE"
TEXT = "#18202F"
MUTED = "#6A7489"
LIGHT = "#F6F8FC"
GREEN = "#16A34A"
BLUE = "#2563EB"
RED = "#DC2626"
AMBER = "#B7791F"
GREY = "#8A93A6"

TRANSPORT_COLORS = {
    "Авиа": "#2563EB",
    "Железнодорожный": "#16A34A",
    "Автобус": "#7C3AED",
}
TRANSPORT_SHORT = {"Авиа": "Авиа", "Железнодорожный": "Ж/д", "Автобус": "Автобус"}
CLASS_COLORS = {
    1: ("#E0F2FE", "#0369A1"),
    2: ("#EDE9FE", "#6D28D9"),
    3: ("#FEF3C7", "#92400E"),
}

STATUS_COLORS = {
    1: ("#FEF9C3", "#854D0E"),
    2: ("#E7F7EE", "#15803D"),
    3: ("#E8EEFB", "#1D4ED8"),
    4: ("#F1F2F5", "#5B6475"),
    5: ("#FDECEC", "#B91C1C"),
}


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


def setup():
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")


def money(value):
    if value is None:
        return "—"
    return f"{float(value):,.0f}".replace(",", "\u00a0") + "\u00a0₽"


def money2(value):
    if value is None:
        return "—"
    return f"{float(value):,.2f}".replace(",", " ").replace(".", ",")


def fmt_date(d):
    return d.strftime("%d.%m.%Y") if d else ""


def fmt_dt(d):
    return d.strftime("%d.%m.%Y %H:%M") if d else ""


def fmt_time(d):
    return d.strftime("%H:%M") if d else ""


def fmt_duration(td):
    if td is None:
        return ""
    mins = int(td.total_seconds() // 60)
    h, m = divmod(mins, 60)
    if h >= 24:
        d, h = divmod(h, 24)
        return f"{d} д {h} ч {m:02d} мин"
    return f"{h} ч {m:02d} мин" if h else f"{m} мин"


MONTHS_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
              "сентября", "октября", "ноября", "декабря"]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь",
          "Октябрь", "Ноябрь", "Декабрь"]
WEEKDAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]


def human_date(d):
    return f"{d.day} {MONTHS_GEN[d.month - 1]}, {WEEKDAYS[d.weekday()]}"
