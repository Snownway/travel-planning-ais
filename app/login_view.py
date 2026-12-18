import math
import tkinter as tk

import customtkinter as ctk

import services as S
import theme as T
import validators as V
from db import DbError
from widgets import PASSWORD, entry, label, primary_button

MAP_CITIES = [
    ("Москва", 37.62, 55.75), ("Санкт-Петербург", 30.32, 59.94), ("Оренбург", 55.10, 51.77),
    ("Самара", 50.15, 53.20), ("Уфа", 55.96, 54.73), ("Казань", 49.12, 55.79), ("Екатеринбург", 60.60, 56.84),
    ("Челябинск", 61.40, 55.16), ("Орск", 58.57, 51.23), ("Бузулук", 52.27, 52.79), ("Сочи", 39.72, 43.59),
    ("Магнитогорск", 58.98, 53.41), ("Новосибирск", 82.93, 55.03), ("Пермь", 56.25, 58.01),
    ("Нижний Новгород", 44.00, 56.33), ("Волгоград", 44.52, 48.71), ("Саратов", 46.03, 51.53),
    ("Тюмень", 65.53, 57.15), ("Краснодар", 38.98, 45.04), ("Ростов-на-Дону", 39.72, 47.24),
    ("Воронеж", 39.20, 51.66), ("Ульяновск", 48.40, 54.32), ("Пенза", 45.00, 53.20), ("Тольятти", 49.42, 53.51),
    ("Стерлитамак", 55.95, 53.63), ("Новотроицк", 58.30, 51.20), ("Набережные Челны", 52.40, 55.74),
    ("Курган", 65.34, 55.44), ("Омск", 73.37, 54.99), ("Минеральные Воды", 43.13, 44.21),
    ("Ярославль", 39.87, 57.63), ("Тверь", 35.90, 56.86), ("Киров", 49.67, 58.60), ("Ижевск", 53.21, 56.85),
    ("Астрахань", 48.03, 46.35), ("Махачкала", 47.50, 42.98), ("Липецк", 39.60, 52.61), ("Рязань", 39.74, 54.63), ("Белгород", 36.59, 50.60),
    ("Курск", 36.19, 51.73), ("Смоленск", 32.05, 54.78), ("Вологда", 39.89, 59.22), ("Сыктывкар", 50.83, 61.67),
    ("Томск", 84.95, 56.48), ("Барнаул", 83.78, 53.35), ("Сургут", 73.40, 61.25), ("Петрозаводск", 34.36, 61.79),
    ("Великий Новгород", 31.27, 58.52), ("Чебоксары", 47.25, 56.13), ("Брянск", 34.36, 53.24), ("Архангельск", 40.53, 64.54), ("Ханты-Мансийск", 69.02, 61.00), ("Кемерово", 86.09, 55.35),
]
MAP_ROUTES = [
    ("Оренбург", "Москва"), ("Оренбург", "Санкт-Петербург"), ("Оренбург", "Самара"), ("Оренбург", "Уфа"),
    ("Оренбург", "Казань"), ("Оренбург", "Екатеринбург"), ("Оренбург", "Орск"), ("Оренбург", "Сочи"),
    ("Оренбург", "Челябинск"), ("Оренбург", "Саратов"), ("Оренбург", "Минеральные Воды"),
    ("Оренбург", "Новосибирск"), ("Самара", "Москва"), ("Уфа", "Москва"), ("Екатеринбург", "Москва"),
    ("Казань", "Москва"), ("Самара", "Казань"), ("Орск", "Магнитогорск"), ("Уфа", "Челябинск"),
    ("Екатеринбург", "Тюмень"), ("Екатеринбург", "Пермь"), ("Казань", "Нижний Новгород"),
    ("Москва", "Санкт-Петербург"), ("Москва", "Сочи"), ("Москва", "Краснодар"), ("Москва", "Ростов-на-Дону"),
    ("Москва", "Воронеж"), ("Саратов", "Волгоград"), ("Тюмень", "Омск"), ("Омск", "Новосибирск"),
    ("Москва", "Новосибирск"), ("Москва", "Минеральные Воды"), ("Самара", "Ульяновск"), ("Самара", "Пенза"),
    ("Уфа", "Набережные Челны"), ("Челябинск", "Курган"),
]
BIG = {"Москва", "Санкт-Петербург", "Оренбург", "Самара", "Уфа", "Казань", "Екатеринбург", "Новосибирск",
       "Сочи", "Челябинск", "Омск", "Пермь", "Волгоград", "Краснодар", "Ростов-на-Дону", "Тюмень"}
MAP_BG = "#0F1B33"
MAP_LAND = "#16264A"
MAP_LINE = "#1F7A63"


class LoginView(ctk.CTkFrame):
    def __init__(self, master, on_success):
        super().__init__(master, fg_color=MAP_BG, corner_radius=0)
        self.on_success = on_success
        self.canvas = tk.Canvas(self, bg=MAP_BG, highlightthickness=0)
        self.canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.canvas.bind("<Configure>", lambda e: self._draw_map())
        self.title = label(self, "Планирование путешествий", 34, "bold", color="white", fg_color=MAP_BG)
        self.panel = None
        self.show_login()

    def _draw_map(self):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        lons = [x for _, x, _ in MAP_CITIES]
        lats = [y for _, _, y in MAP_CITIES]
        k = math.cos(math.radians(55))
        x0, x1 = min(lons) - 1.5, max(lons) + 1.5
        y0, y1 = min(lats) - 1.0, max(lats) + 1.0
        sx, sy = w / ((x1 - x0) * k), h / (y1 - y0)
        pos = {n: ((lon - x0) * k * sx, (y1 - lat) * sy) for n, lon, lat in MAP_CITIES}
        for lat in range(int(y0), int(y1) + 2, 4):
            y = (y1 - lat) * sy
            c.create_line(0, y, w, y, fill=MAP_LAND, width=1)
        for lon in range(int(x0) // 5 * 5, int(x1) + 5, 5):
            x = (lon - x0) * k * sx
            c.create_line(x, 0, x, h, fill=MAP_LAND, width=1)
        for a, b in MAP_ROUTES:
            (xa, ya), (xb, yb) = pos[a], pos[b]
            dist = math.hypot(xb - xa, yb - ya)
            mx, my = (xa + xb) / 2, (ya + yb) / 2 - dist * 0.18
            c.create_line(xa, ya, mx, my, xb, yb, smooth=True, fill=MAP_LINE, width=max(1, int(1.6 * scale)),
                          dash=(int(6 * scale), int(5 * scale)))
        small = (T.FONT, -int(11 * scale))
        bold = (T.FONT, -int(13 * scale), "bold")
        for name, _, _ in MAP_CITIES:
            x, y = pos[name]
            big = name in BIG
            r = (5 if big else 3) * scale
            if big:
                c.create_oval(x - r * 2, y - r * 2, x + r * 2, y + r * 2, outline=T.ACCENT_BRIGHT, width=1)
            c.create_oval(x - r, y - r, x + r, y + r, fill=T.ACCENT_BRIGHT if big else "#8FA3C8", outline="")
            c.create_text(x + r + 5 * scale, y, text=name, anchor="w", fill="#DCE4F2" if big else "#7C8DB0",
                          font=bold if big else small)
        if self.panel is not None:
            self.after_idle(self._place_title)

    def _new_panel(self, title):
        if self.panel is not None:
            self.panel.destroy()
        self.panel = ctk.CTkFrame(self, fg_color=T.CARD, corner_radius=18, border_width=1, border_color=T.BORDER)
        self.panel.place(relx=0.5, rely=0.53, anchor="center")
        inner = ctk.CTkFrame(self.panel, fg_color="transparent")
        inner.pack(padx=40, pady=32)
        label(inner, title, 22, "bold").pack(anchor="w", pady=(0, 6))
        self.after(20, self._place_title)
        return inner

    def _place_title(self):
        self.update_idletasks()
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        top = self.panel.winfo_y() / scale
        self.title.place(relx=0.5, y=max(10, top - 70), anchor="n")
        self.title.lift()

    def _field(self, parent, caption, secret=False):
        label(parent, caption, 12, "bold", color=T.MUTED).pack(anchor="w", pady=(12, 4))
        w = entry(parent, width=340, show="•" if secret else None, maxlen=64 if secret else 50,
                  allowed=PASSWORD)
        w.pack(fill="x")
        return w

    def _show_password(self, parent, fields):
        var = tk.BooleanVar(value=False)

        def toggle():
            for f in fields:
                f.configure(show="" if var.get() else "•")
        ctk.CTkCheckBox(parent, text="Показать пароль", variable=var, command=toggle, font=T.font(12),
                        text_color=T.MUTED, checkbox_width=18, checkbox_height=18, corner_radius=5,
                        fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER, border_color=T.BORDER).pack(
            anchor="w", pady=(10, 0))

    def _link(self, parent, question, caption, command):
        foot = ctk.CTkFrame(parent, fg_color="transparent")
        foot.pack(pady=(16, 0))
        label(foot, question, 12, color=T.MUTED).pack(side="left")
        ctk.CTkButton(foot, text=caption, fg_color="transparent", hover_color=T.LIGHT, text_color=T.ACCENT,
                      font=T.font(12, "bold"), width=10, command=command).pack(side="left")

    def show_login(self, login=""):
        inner = self._new_panel("Вход в систему")
        self.login = self._field(inner, "Логин")
        self.password = self._field(inner, "Пароль", secret=True)
        self._show_password(inner, [self.password])
        self.msg = label(inner, "", 12, color=T.RED, wraplength=340, justify="left")
        self.msg.pack(anchor="w", pady=(10, 0))
        primary_button(inner, "Войти", self._login, height=44).pack(fill="x", pady=(6, 0))
        self._link(inner, "Нет учётной записи?", "Зарегистрироваться", self.show_register)
        self.password.bind("<Return>", lambda e: self._login())
        self.login.bind("<Return>", lambda e: self.password.focus())
        if login:
            self.login.insert(0, login)
            self.after(50, self.password.focus)
        else:
            self.after(50, self.login.focus)

    def _login(self):
        login, pwd = self.login.get().strip(), self.password.get()
        if not login or not pwd:
            self.msg.configure(text="Введите логин и пароль")
            return
        try:
            role, uid, name = S.authenticate(login, pwd)
        except DbError as exc:
            self.msg.configure(text=str(exc))
            return
        self.on_success(role, uid, name)

    def show_register(self):
        inner = self._new_panel("Регистрация")
        self.reg_login = self._field(inner, "Логин")
        self.reg_pwd = self._field(inner, "Пароль", secret=True)
        self.reg_pwd2 = self._field(inner, "Повтор пароля", secret=True)
        self._show_password(inner, [self.reg_pwd, self.reg_pwd2])
        label(inner, "Логин: латинские буквы, цифры, точка и подчёркивание.\nПароль: " + V.PASSWORD_RULES + ".",
              11, color=T.MUTED, wraplength=340, justify="left").pack(anchor="w", pady=(8, 0))
        self.reg_msg = label(inner, "", 12, color=T.RED, wraplength=340, justify="left")
        self.reg_msg.pack(anchor="w", pady=(8, 0))
        primary_button(inner, "Зарегистрироваться", self._do_register, height=44).pack(fill="x", pady=(6, 0))
        self._link(inner, "Уже есть учётная запись?", "Войти", self.show_login)
        self.reg_pwd2.bind("<Return>", lambda e: self._do_register())
        self.after(50, self.reg_login.focus)

    def _do_register(self):
        login = self.reg_login.get().strip()
        try:
            uid = S.register_passenger(login, self.reg_pwd.get(), self.reg_pwd2.get())
        except (V.ValidationError, DbError) as exc:
            self.reg_msg.configure(text=str(exc))
            return
        self.on_success(S.ROLE_PASSENGER, uid, login)
