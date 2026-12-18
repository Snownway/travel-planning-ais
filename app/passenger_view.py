import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import ttk

import customtkinter as ctk

import pdf_export
import services as S
import theme as T
import tickets as TK
import validators as V
from db import DbError
from widgets import (add_months, DIGITS, EMAIL, NAME, PASSWORD, PHONE, format_phone, CityEntry, DateEntry, Modal, StatTile, card, chip, confirm, entry, error, format_birth_cert,
                     format_card_expiry, format_card_number, format_digits, format_passport, icon, info, label,
                     masked, option_menu, page_title, primary_button, secondary_button,
                     danger_button, segmented, status_chip, toast)


class SearchPage(ctk.CTkFrame):
    def __init__(self, master, passenger_id):
        super().__init__(master, fg_color=T.BG)
        self.pid = passenger_id
        self.cities = S.cities()
        self.types = S.transport_types()
        self.results, self.transfers = [], []
        self._build_hero()
        self._build_body()
        self.after(150, self.search)

    def _build_hero(self):
        hero = ctk.CTkFrame(self, fg_color=T.NAVY, corner_radius=0)
        hero.pack(fill="x")
        label(hero, "Куда отправимся сегодня?", 24, "bold", color="white").pack(anchor="w", padx=28, pady=(18, 0))
        form = ctk.CTkFrame(hero, fg_color=T.CARD, corner_radius=16)
        form.pack(fill="x", padx=24, pady=(14, 0))
        row = ctk.CTkFrame(form, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(14, 8))

        def field(parent, caption, widget_factory):
            box = ctk.CTkFrame(parent, fg_color="transparent")
            box.pack(side="left", padx=(0, 10))
            label(box, caption, 11, "bold", color=T.MUTED).pack(anchor="w")
            w = widget_factory(box)
            w.pack(anchor="w", pady=(2, 0))
            return w

        self.src = field(row, "ОТКУДА", lambda p: CityEntry(p, self.cities, "Город отправления", width=200,
                                                                  command=self._city_chosen))
        self.src.set(next(c["id"] for c in self.cities if c["name"] == "Оренбург"))
        swap = ctk.CTkButton(row, text="", image=icon("swap", 18), width=38, height=38, corner_radius=19,
                             fg_color=T.LIGHT, hover_color=T.BORDER, command=self._swap)
        swap.pack(side="left", padx=(0, 10), pady=(16, 0))
        self.dst = field(row, "КУДА", lambda p: CityEntry(p, self.cities, "Город прибытия", width=200,
                                                                  command=self._city_chosen))
        self.dst.set(next(c["id"] for c in self.cities if c["name"] == "Москва"))
        self.day = field(row, "ДАТА ПОЕЗДКИ", lambda p: DateEntry(p, date.today() + timedelta(days=5),
                                                                 width=170, command=self.search,
                                                                 min_year=date.today().year,
                                                                 min_date=date.today,
                                                                 max_date=lambda: add_months(date.today(), 3)))
        self.count = field(row, "ПАССАЖИРОВ", lambda p: option_menu(p, [str(i) for i in range(1, 7)],
                                                                   width=96))
        self.count.set("1")
        btn = primary_button(row, "Найти билеты", self.search, width=150, height=40)
        btn.pack(side="left", pady=(16, 0))

        row2 = ctk.CTkFrame(form, fg_color="transparent")
        row2.pack(fill="x", padx=16, pady=(0, 14))
        label(row2, "Транспорт:", 12, "bold", color=T.MUTED).pack(side="left", padx=(0, 8))
        names = ["Любой"] + [T.TRANSPORT_SHORT.get(t["name"], t["name"]) for t in self.types]
        self.ttype = segmented(row2, names, command=lambda v: self.search())
        self.ttype.set("Любой")
        self.ttype.pack(side="left")
        self.with_transfer = ctk.CTkSwitch(row2, text="Показывать маршруты с пересадкой",
                                           font=T.font(12), text_color=T.TEXT, progress_color=T.ACCENT,
                                           command=self.search)
        self.with_transfer.pack(side="left", padx=20)
        ctk.CTkFrame(hero, height=18, fg_color=T.NAVY).pack(fill="x")

    def _city_chosen(self):
        if self.src.get() is not None and self.dst.get() is not None:
            self.search()

    def _swap(self):
        a, b = self.src.get(), self.dst.get()
        if a is not None:
            self.dst.set(a)
        if b is not None:
            self.src.set(b)
        self.search()

    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color=T.BG)
        body.pack(fill="both", expand=True, padx=24, pady=(14, 12))
        self.strip = ctk.CTkFrame(body, fg_color="transparent")
        self.strip.pack(fill="x")
        bar = ctk.CTkFrame(body, fg_color="transparent")
        bar.pack(fill="x", pady=(12, 6))
        self.found = label(bar, "Укажите маршрут и дату", 15, "bold")
        self.found.pack(side="left")
        self.sort = segmented(bar, ["Дешевле", "Быстрее", "Раньше"], command=lambda v: self._render())
        self.sort.set("Дешевле")
        self.sort.pack(side="right")
        label(bar, "Сортировка:", 12, color=T.MUTED).pack(side="right", padx=8)
        self.list = ctk.CTkScrollableFrame(body, fg_color="transparent")
        self.list.pack(fill="both", expand=True)

    def _type_id(self):
        v = self.ttype.get()
        for t in self.types:
            if T.TRANSPORT_SHORT.get(t["name"], t["name"]) == v:
                return t["id"]
        return None

    def search(self):
        day = self.day.get()
        if day is None:
            self.day.entry.configure(border_color=T.RED)
            return
        a, b = self.src.get(), self.dst.get()
        if a is None or b is None:
            error(self, "Выберите город " + ("отправления" if a is None else "прибытия") + " из списка")
            return
        if a == b:
            error(self, "Пункты отправления и назначения совпадают")
            return
        try:
            n = int(self.count.get())
            self.results = S.search_trips(a, b, day, self._type_id(), n)
            self.transfers = S.search_transfer(a, b, day, n) if self.with_transfer.get() else []
            cal = S.price_calendar(a, b, day, self._type_id())
        except DbError as exc:
            error(self, str(exc))
            return
        self._draw_calendar(cal, day)
        self._render()

    def _draw_calendar(self, cal, day):
        for w in self.strip.winfo_children():
            w.destroy()
        prices = [r["min_price"] for r in cal if r["min_price"] is not None]
        cheapest = min(prices) if prices else None
        for r in cal:
            d = r["day"]
            sel = d == day
            price = T.money(r["min_price"]) if r["min_price"] is not None else "нет прямых"
            past = d < date.today() or d > add_months(date.today(), 3)
            tile = ctk.CTkButton(
                self.strip, text=f"{T.WEEKDAYS[d.weekday()]}, {d.day} {T.MONTHS_SHORT[d.month - 1]}\n{price}",
                height=54, corner_radius=12, font=T.font(12, "bold"),
                fg_color=T.NAVY if sel else T.CARD, hover_color=T.NAVY_2 if sel else T.LIGHT,
                text_color="white" if sel else (T.GREEN if r["min_price"] == cheapest and cheapest else
                                                (T.GREY if past or r["min_price"] is None else T.TEXT)),
                border_width=0 if sel else 1, border_color=T.BORDER,
                state="disabled" if past else "normal",
                command=lambda d=d: (self.day.set(d), self.search()))
            tile.pack(side="left", fill="x", expand=True, padx=3)

    def _render(self):
        for w in self.list.winfo_children():
            w.destroy()
        rows = list(self.results)
        key = {"Дешевле": lambda r: (r["min_price"], r["departure_at"]),
               "Быстрее": lambda r: (r["duration"], r["min_price"]),
               "Раньше": lambda r: r["departure_at"]}[self.sort.get()]
        rows.sort(key=key)
        total = len(rows) + len(self.transfers)
        self.found.configure(text=f"Найдено вариантов: {total}" if total else "Прямых рейсов на эту дату нет")
        if not rows and not self.transfers:
            empty = card(self.list)
            empty.pack(fill="x", pady=4)
            label(empty, "Ничего не найдено", 15, "bold").pack(anchor="w", padx=20, pady=(16, 2))
            label(empty, "Попробуйте соседнюю дату в календаре выше, другой вид транспорта или включите "
                         "маршруты с пересадкой.", 12, color=T.MUTED).pack(anchor="w", padx=20, pady=(0, 16))
            return
        cheapest = min((r["min_price"] for r in rows), default=None)
        fastest = min((r["duration"] for r in rows), default=None)
        for r in rows:
            badges = []
            if r["min_price"] == cheapest:
                badges.append(("Самый дешёвый", T.ACCENT_LIGHT, T.ACCENT_HOVER))
            if r["duration"] == fastest:
                badges.append(("Самый быстрый", "#E8EEFB", T.BLUE))
            TicketCard(self.list, r, badges, int(self.count.get()), self._choose).pack(fill="x", pady=5)
        if self.transfers:
            label(self.list, "С пересадкой", 15, "bold").pack(anchor="w", pady=(12, 4))
            for t in self.transfers[:12]:
                TransferCard(self.list, t, self._book_transfer).pack(fill="x", pady=5)

    def _choose(self, row):
        dlg = SeatDialog(self, self.pid, row["trip_id"], int(self.count.get()))
        if dlg.show():
            self.search()

    def _book_transfer(self, t):
        n = int(self.count.get())
        seats = []
        try:
            for trip in (t[0], t[1]):
                picked = S.transfer_seats(trip, n)
                if picked is None:
                    error(self, "На одном из рейсов уже недостаточно свободных мест. Обновите результаты поиска")
                    self.search()
                    return
                seats.append(picked)
        except DbError as exc:
            error(self, str(exc))
            return
        text = (f"{t[7]} ({t[9]}): места {', '.join(map(str, seats[0]))}\n"
                f"Пересадка в г. {t[2]}\n{t[8]} ({t[10]}): места {', '.join(map(str, seats[1]))}\n\n"
                f"Места самого доступного класса будут закреплены автоматически. После ввода данных "
                f"пассажиров откроется оплата заказа.")
        if not confirm(self, text, "Забронировать оба рейса?", yes="Далее"):
            return
        names = [f"места {a} и {b}" for a, b in zip(seats[0], seats[1])]
        travelers = TravelersDialog(self, self.pid, names, t[12].date()).show()
        if not travelers:
            return
        try:
            ids = S.book_trips(self.pid, [(t[0], seats[0]), (t[1], seats[1])], travelers)
        except DbError as exc:
            error(self, str(exc))
            return
        checkout(self, self.pid, ids)
        self.search()


class TicketCard(ctk.CTkFrame):
    def __init__(self, parent, r, badges, count, on_choose):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        color = T.TRANSPORT_COLORS.get(r["transport"], T.NAVY)
        ctk.CTkFrame(self, width=6, height=10, fg_color=color, corner_radius=3).pack(side="left", fill="y",
                                                                          padx=(8, 0), pady=12)
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        top = ctk.CTkFrame(left, fg_color="transparent")
        top.pack(fill="x")
        chip(top, T.TRANSPORT_SHORT.get(r["transport"], r["transport"]), color, "white").pack(side="left")
        label(top, f"{r['carrier']}  ·  рейс {r['trip_number']}  ·  {r['model']}", 12,
              color=T.MUTED).pack(side="left", padx=10)
        for text, bg, fg in badges:
            chip(top, text, bg, fg).pack(side="left", padx=(0, 6))

        times = ctk.CTkFrame(left, fg_color="transparent")
        times.pack(fill="x", pady=(8, 0))
        a = ctk.CTkFrame(times, fg_color="transparent")
        a.pack(side="left")
        label(a, T.fmt_time(r["departure_at"]), 24, "bold").pack(anchor="w")
        label(a, T.human_date(r["departure_at"]), 12, color=T.MUTED).pack(anchor="w")
        mid = ctk.CTkFrame(times, fg_color="transparent")
        mid.pack(side="left", fill="x", expand=True, padx=24)
        label(mid, f"в пути {T.fmt_duration(r['duration'])}", 12, color=T.MUTED).pack()
        line = ctk.CTkFrame(mid, height=2, fg_color=T.BORDER)
        line.pack(fill="x", pady=4)
        label(mid, "прямой рейс", 11, color=T.ACCENT).pack()
        b = ctk.CTkFrame(times, fg_color="transparent")
        b.pack(side="left")
        label(b, T.fmt_time(r["arrival_at"]), 24, "bold").pack(anchor="e")
        label(b, T.human_date(r["arrival_at"]), 12, color=T.MUTED).pack(anchor="e")

        right = ctk.CTkFrame(self, fg_color=T.LIGHT, corner_radius=12, width=210, height=150)
        right.pack(side="right", fill="y", padx=10, pady=10)
        right.pack_propagate(False)
        label(right, "от " + T.money(r["min_price"]), 24, "bold", color=T.ACCENT).pack(pady=(14, 0))
        label(right, "за 1 пассажира", 11, color=T.MUTED).pack()
        free_color = T.RED if r["free"] < 10 else T.MUTED
        label(right, f"свободно мест: {r['free']}", 11, color=free_color).pack(pady=(2, 6))
        primary_button(right, "Выбрать места", lambda: on_choose(r), width=170, height=36).pack()


class TransferCard(ctk.CTkFrame):
    def __init__(self, parent, t, on_book):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        ctk.CTkFrame(self, width=6, height=10, fg_color=T.AMBER, corner_radius=3).pack(side="left", fill="y",
                                                                            padx=(8, 0), pady=12)
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        label(box, f"{T.fmt_time(t[3])} → пересадка в г. {t[2]} → {T.fmt_time(t[4])}", 17, "bold").pack(anchor="w")
        wait = t[12] - t[11]
        label(box, f"1-й рейс {t[7]} ({t[9]}), прибытие {T.fmt_dt(t[11])}   ·   ожидание "
                   f"{T.fmt_duration(wait)}   ·   2-й рейс {t[8]} ({t[10]})", 12, color=T.MUTED).pack(anchor="w",
                                                                                            pady=(4, 0))
        label(box, f"в пути всего {T.fmt_duration(t[5])}", 12, color=T.AMBER).pack(anchor="w", pady=(2, 0))
        right = ctk.CTkFrame(self, fg_color=T.LIGHT, corner_radius=12, width=210, height=150)
        right.pack(side="right", fill="y", padx=10, pady=10)
        right.pack_propagate(False)
        label(right, T.money(t[6]), 22, "bold", color=T.ACCENT).pack(pady=(12, 0))
        label(right, "за 1 пассажира, самый доступный класс", 11, color=T.MUTED).pack()
        secondary_button(right, "Забронировать", lambda: on_book(t), width=170, height=34).pack(pady=8)


LAYOUTS = {
    "Авиа": (6, 3, "ABCDEF"),
    "Железнодорожный": (6, 4, None),
    "Автобус": (4, 2, None),
}


class SeatMap(ctk.CTkFrame):

    def __init__(self, parent, transport, seats, need, on_change):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        self.transport, self.seats, self.need = transport, seats, need
        self.total = max(seats) if seats else 0
        self.on_change = on_change
        self.selected = []
        self.active_class = None
        self.per_row, self.aisle, self.letters = LAYOUTS.get(transport, (4, 2, None))
        self.scale = ctk.ScalingTracker.get_widget_scaling(self)
        self.canvas = tk.Canvas(self, bg=T.CARD, highlightthickness=0, width=int(380 * self.scale),
                                height=int(400 * self.scale))
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=12)
        sb.pack(side="right", fill="y", pady=12, padx=4)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-int(e.delta / 120), "units"))

    def show_class(self, cls):
        self.active_class = cls
        self._render_seats()
        self.canvas.yview_moveto(0)

    def visible(self, n):
        return self.seats[n][0] == self.active_class

    def seat_name(self, n):
        if self.letters:
            row, pos = divmod(n - 1, self.per_row)
            return f"{row + 1}{self.letters[pos]}"
        return str(n)

    def _first_row(self):
        nums = [n for n in self.seats if self.visible(n)]
        return (min(nums) - 1) // self.per_row if nums else 0

    def _geom(self, n):
        s = self.scale
        size, gap, aisle_w = 34 * s, 6 * s, 26 * s
        row, pos = divmod(n - 1, self.per_row)
        row -= self._row0
        x = 40 * s + pos * (size + gap) + (aisle_w if pos >= self.aisle else 0)
        y = 30 * s + row * (size + gap)
        return x, y, size

    def _render_seats(self):
        c = self.canvas
        c.delete("all")
        s = self.scale
        self._row0 = self._first_row()
        bg, fg_free = T.CLASS_COLORS.get(self.active_class, ("#EAF7EF", T.GREEN))
        rows = sorted({(n - 1) // self.per_row for n in self.seats if self.visible(n)})
        for r in rows:
            _, y, size = self._geom(r * self.per_row + 1)
            c.create_text(18 * s, y + size / 2, text=str(r + 1), fill=T.GREY, font=(T.FONT, -int(11 * s)))
        if self.letters:
            for pos, ch in enumerate(self.letters):
                x, _, size = self._geom(self._row0 * self.per_row + pos + 1)
                c.create_text(x + size / 2, 14 * s, text=ch, fill=T.GREY, font=(T.FONT, -int(12 * s), "bold"))
        bottom = 0
        for n, (cls, taken) in sorted(self.seats.items()):
            if cls != self.active_class:
                continue
            x, y, size = self._geom(n)
            bottom = max(bottom, y + size)
            if taken:
                fill, outline, fg = "#E5E8EF", "#E5E8EF", "#A9B1C2"
            elif n in self.selected:
                fill, outline, fg = T.ACCENT, T.ACCENT, "white"
            else:
                fill, outline, fg = bg, fg_free, fg_free
            c.create_rectangle(x, y, x + size, y + size, fill=fill, outline=outline, width=2)
            c.create_text(x + size / 2, y + size / 2, text=self.seat_name(n), fill=fg,
                          font=(T.FONT, -int(12 * self.scale), "bold"))
        c.configure(scrollregion=(0, 0, 400 * s, bottom + 30 * s))

    def _click(self, e):
        x, y = self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)
        for n in self.seats:
            if not self.visible(n):
                continue
            sx, sy, size = self._geom(n)
            if sx <= x <= sx + size and sy <= y <= sy + size:
                self.toggle(n)
                return

    def toggle(self, n):
        if self.seats[n][1]:
            return
        if n in self.selected:
            self.selected.remove(n)
        else:
            if len(self.selected) >= self.need:
                self.selected.pop(0)
            self.selected.append(n)
        self._render_seats()
        self.on_change()

    def auto_pick(self):
        for n, (cls, taken) in sorted(self.seats.items()):
            if len(self.selected) >= self.need:
                break
            if cls == self.active_class and not taken and n not in self.selected:
                self.selected.append(n)
        self._render_seats()
        self.on_change()


class SeatDialog(Modal):
    def __init__(self, parent, passenger_id, trip_id, count):
        super().__init__(parent, "Выбор мест", width=900)
        self.pid, self.trip_id, self.count = passenger_id, trip_id, count
        self.trip = S.trip_info(trip_id)
        self.classes = {c["class_id"]: c for c in S.trip_classes(trip_id)}
        tr = self.trip
        if tr is None or not self.classes:
            label(self.body, "Билеты на этот рейс сейчас не продаются. Обновите результаты поиска.", 14,
                  wraplength=600).pack(anchor="w", pady=10)
            secondary_button(self.body, "Закрыть", self.destroy, width=110).pack(anchor="e")
            return
        head = ctk.CTkFrame(self.body, fg_color="transparent")
        head.pack(fill="x")
        label(head, f"{tr['city_from']} — {tr['city_to']}", 20, "bold").pack(anchor="w")
        label(head, f"{tr['carrier']} · рейс {tr['trip_number']} · {tr['model']} · отправление "
                    f"{T.fmt_dt(tr['departure_at'])}, прибытие {T.fmt_dt(tr['arrival_at'])}",
              12, color=T.MUTED).pack(anchor="w")
        self.tab_names = {f"{c['name']} · {T.money(c['price'])}": cid for cid, c in self.classes.items()}
        self.tabs = segmented(self.body, list(self.tab_names), command=self._on_tab)
        self.tabs.pack(anchor="w", pady=(12, 0))
        main = ctk.CTkFrame(self.body, fg_color="transparent")
        main.pack(fill="both", expand=True, pady=(10, 0))
        self.map = SeatMap(main, tr["transport"], S.trip_seats(trip_id), count, self._update)
        self.map.pack(side="left", fill="both", expand=True)

        side = card(main, width=320)
        side.pack(side="left", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        inner = ctk.CTkFrame(side, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=18, pady=16)
        legend = ctk.CTkFrame(inner, fg_color="transparent")
        legend.pack(anchor="w")
        self.legend_free = ctk.CTkLabel(legend, text="", width=14, height=14, corner_radius=4)
        self.legend_free.pack(side="left")
        label(legend, "свободно", 11, color=T.MUTED).pack(side="left", padx=(4, 10))
        for text, bg in (("выбрано", T.ACCENT), ("занято", "#E5E8EF")):
            ctk.CTkLabel(legend, text="", width=14, height=14, corner_radius=4, fg_color=bg).pack(side="left")
            label(legend, text, 11, color=T.MUTED).pack(side="left", padx=(4, 10))
        self.class_note = label(inner, "", 12, color=T.MUTED, wraplength=280, justify="left")
        self.class_note.pack(anchor="w", pady=(12, 0))
        label(inner, f"Нужно выбрать мест: {count}", 13, "bold").pack(anchor="w", pady=(12, 2))
        self.sel_label = label(inner, "Места не выбраны", 13, color=T.MUTED, wraplength=280, justify="left")
        self.sel_label.pack(anchor="w")
        secondary_button(inner, "Подобрать автоматически", self.map.auto_pick, height=32).pack(
            anchor="w", pady=(8, 0))
        self.total = label(inner, "", 24, "bold", color=T.ACCENT)
        self.total.pack(anchor="w", pady=(16, 0))
        self.err = label(inner, "", 11, color=T.RED, wraplength=280, justify="left")
        self.err.pack(anchor="w")
        primary_button(inner, "Далее: данные пассажиров", self._book, height=42).pack(fill="x", side="bottom")
        first = next((n for n, cid in self.tab_names.items() if self.classes[cid]["free"] > 0),
                     next(iter(self.tab_names)))
        self.tabs.set(first)
        self._on_tab(first)

    def _on_tab(self, value):
        cid = self.tab_names[value]
        c = self.classes[cid]
        self.map.show_class(cid)
        self.legend_free.configure(fg_color=T.CLASS_COLORS[cid][0])
        desc = next((x["description"] for x in S.seat_classes() if x["id"] == cid), "") or ""
        self.class_note.configure(text=f"Класс «{c['name']}»: свободно {c['free']} из {c['seats']}. {desc}")
        self._update()

    def _update(self):
        seats = sorted(self.map.selected)
        price = sum(float(self.classes[self.map.seats[n][0]]["price"]) for n in seats)
        names = ", ".join(f"{self.map.seat_name(n)} ({S.CLASS_NAMES[self.map.seats[n][0]].lower()})" for n in seats)
        self.sel_label.configure(text=f"Выбрано: {names}" if seats else "Места не выбраны",
                                 text_color=T.TEXT if seats else T.MUTED)
        self.total.configure(text=T.money(price) if seats else "")

    def _book(self):
        seats = sorted(self.map.selected)
        if len(seats) != self.count:
            self.err.configure(text=f"Выберите на схеме {self.count} мест(а)")
            return
        names = [f"место {self.map.seat_name(n)}, {S.CLASS_NAMES[self.map.seats[n][0]].lower()}" for n in seats]
        travelers = TravelersDialog(self, self.pid, names, self.trip["departure_at"].date()).show()
        try:
            self.grab_set()
        except tk.TclError:
            pass
        if not travelers:
            return
        try:
            ids = S.book_seats(self.pid, self.trip_id, seats, travelers)
        except DbError as exc:
            self.err.configure(text=str(exc))
            return
        self.result = True
        parent = self.master
        self.destroy()
        checkout(parent, self.pid, ids)


def checkout(parent, passenger_id, ids):
    paid = PaymentDialog(parent, passenger_id, ids).show()
    if paid:
        PaymentDoneDialog(parent, passenger_id, ids, paid).show()
        return True
    info(parent, "Места забронированы за вами. Оплатить бронирование можно в разделе «Мои поездки» "
                 "до отправления рейса.", "Бронирование оформлено")
    return False


class TripsPage(ctk.CTkFrame):
    def __init__(self, master, passenger_id):
        super().__init__(master, fg_color=T.BG)
        self.pid = passenger_id
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=28, pady=(20, 8))
        page_title(top, "Мои поездки", "Бронирования, оплата, электронные билеты").pack(side="left")
        self.scope = segmented(top, ["Предстоящие", "Прошедшие", "Все"], command=lambda v: self.refresh())
        self.scope.set("Предстоящие")
        self.scope.pack(side="right")
        self.list = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=22, pady=(0, 14))
        self.refresh()

    def refresh(self):
        for w in self.list.winfo_children():
            w.destroy()
        scope = {"Предстоящие": "upcoming", "Прошедшие": "past", "Все": "all"}[self.scope.get()]
        rows = S.passenger_bookings(self.pid, scope)
        if not rows:
            box = card(self.list)
            box.pack(fill="x", pady=4)
            label(box, "Здесь пока пусто", 15, "bold").pack(anchor="w", padx=20, pady=(16, 2))
            label(box, "Найдите рейс на вкладке «Поиск билетов».", 12, color=T.MUTED).pack(
                anchor="w", padx=20, pady=(0, 16))
            return
        for r in rows[:20]:
            self._booking_card(r)
        if len(rows) > 20:
            label(self.list, f"Показаны 20 из {len(rows)} бронирований. Полный список — в фильтре «Все».",
                  12, color=T.MUTED).pack(anchor="w", padx=6, pady=8)

    def _booking_card(self, r):
        box = card(self.list)
        box.pack(fill="x", pady=5)
        color = T.TRANSPORT_COLORS.get(r["transport"], T.NAVY)
        ctk.CTkFrame(box, width=6, height=10, fg_color=color, corner_radius=3).pack(side="left", fill="y", padx=(8, 0),
                                                                         pady=12)
        left = ctk.CTkFrame(box, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        top = ctk.CTkFrame(left, fg_color="transparent")
        top.pack(fill="x")
        label(top, r["route_name_at_moment"], 17, "bold").pack(side="left")
        status_chip(top, r["status_id"], r["status"]).pack(side="left", padx=10)
        if r["by_admin"]:
            chip(top, "отменено администратором", "#FDECEC", T.RED).pack(side="left")
        label(left, f"{T.human_date(r['departure_at'])}, {T.fmt_time(r['departure_at'])} → "
                    f"{T.fmt_dt(r['arrival_at'])}", 13).pack(anchor="w", pady=(6, 0))
        label(left, f"{T.TRANSPORT_SHORT.get(r['transport'])} · {r['carrier']} · рейс {r['trip_number']} · "
                    f"место {r['seat_number']} · {r['seat_class'].lower()}", 12, color=T.MUTED).pack(anchor="w")
        label(left, f"Пассажир: {r['traveler']} · {r['doc_type'].lower()} {TK.mask_doc(r['doc_number'])}",
              12, color=T.MUTED).pack(anchor="w")
        right = ctk.CTkFrame(box, fg_color="transparent")
        right.pack(side="right", padx=16, pady=12)
        label(right, T.money(r["price_at_moment"]), 20, "bold", color=T.ACCENT).pack(anchor="e")
        paid = f"оплачено: {r['method']}" if r["method"] else "не оплачено"
        label(right, paid, 11, color=T.MUTED).pack(anchor="e")
        btns = ctk.CTkFrame(right, fg_color="transparent")
        btns.pack(anchor="e", pady=(6, 0))
        future = r["departure_at"] > datetime.now()
        if r["status_id"] == S.ST_BOOKED and future:
            primary_button(btns, "Оплатить", lambda: self._pay(r), width=100, height=32).pack(side="left", padx=3)
        if r["status_id"] in (S.ST_PAID, S.ST_USED):
            secondary_button(btns, "Билет", lambda: TicketDialog(self, r), width=80, height=32).pack(
                side="left", padx=3)
        if r["status_id"] in (S.ST_BOOKED, S.ST_PAID) and future:
            danger_button(btns, "Отменить", lambda: self._cancel(r), width=100, height=32).pack(side="left",
                                                                                                padx=3)

    def _pay(self, r):
        paid = PaymentDialog(self, self.pid, [r["id"]]).show()
        if paid:
            PaymentDoneDialog(self, self.pid, [r["id"]], paid).show()
            self.refresh()

    def _cancel(self, r):
        refund = " Оплата будет возвращена." if r["status_id"] == S.ST_PAID else ""
        if not confirm(self, f"Отменить бронирование {r['route_name_at_moment']}, место {r['seat_number']}?"
                             f"{refund}", yes="Отменить бронь", no="Не отменять"):
            return
        try:
            S.cancel_booking(r["id"], passenger_id=self.pid)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Бронирование отменено", T.AMBER)
        self.refresh()


class PaymentDialog(Modal):

    def __init__(self, parent, passenger_id, ids):
        super().__init__(parent, "Оплата заказа", width=820)
        self.pid, self.ids = passenger_id, list(ids)
        self.rows = S.bookings_by_ids(passenger_id, self.ids)
        self.total = sum(float(r["price_at_moment"]) for r in self.rows)
        if not self.rows:
            label(self.body, "Эти бронирования уже отменены или не найдены. Обновите список поездок.", 14,
                  wraplength=600, justify="left").pack(anchor="w", pady=10)
            secondary_button(self.body, "Закрыть", self.destroy, width=110).pack(anchor="e")
            return
        r0 = self.rows[0]
        multi = len({r["trip_number"] for r in self.rows}) > 1
        label(self.body, "Оплата заказа", 20, "bold").pack(anchor="w")
        label(self.body, "Места закреплены за вами. После оплаты билеты будут выписаны автоматически.", 12,
              color=T.MUTED).pack(anchor="w", pady=(0, 10))
        main = ctk.CTkFrame(self.body, fg_color="transparent")
        main.pack(fill="both", expand=True)

        order = card(main, width=380)
        order.pack(side="left", fill="y")
        order.pack_propagate(False)
        o = ctk.CTkFrame(order, fg_color="transparent")
        o.pack(fill="both", expand=True, padx=18, pady=16)
        label(o, "Ваш заказ", 12, "bold", color=T.MUTED).pack(anchor="w")
        if multi:
            label(o, "Поездка с пересадкой", 16, "bold").pack(anchor="w", pady=(4, 0))
            label(o, f"{T.human_date(r0['departure_at'])}", 12,
                  color=T.MUTED).pack(anchor="w", pady=(0, 8))
        else:
            label(o, r0["route_name_at_moment"], 16, "bold", wraplength=340, justify="left").pack(anchor="w",
                                                                                               pady=(4, 0))
            label(o, f"{T.human_date(r0['departure_at'])}, {T.fmt_time(r0['departure_at'])} → "
                     f"{T.fmt_dt(r0['arrival_at'])}", 12).pack(anchor="w")
            label(o, f"{r0['carrier']} · рейс {r0['trip_number']}", 12,
                  color=T.MUTED).pack(anchor="w", pady=(0, 8))
        for r in self.rows:
            line = ctk.CTkFrame(o, fg_color=T.LIGHT, corner_radius=10)
            line.pack(fill="x", pady=3)
            left = ctk.CTkFrame(line, fg_color="transparent")
            left.pack(side="left", padx=10, pady=6)
            label(left, f"Место {r['seat_number']} ({r['seat_class'].lower()}) · {r['traveler']}", 12, "bold").pack(anchor="w")
            sub = f"{r['doc_type']} {TK.mask_doc(r['doc_number'])}"
            if multi:
                sub = f"рейс {r['trip_number']} {r['route_name_at_moment']} · " + sub
            label(left, sub, 11, color=T.MUTED, wraplength=250, justify="left").pack(anchor="w")
            label(line, T.money(r["price_at_moment"]), 13, "bold").pack(side="right", padx=10)
        tot = ctk.CTkFrame(o, fg_color="transparent")
        tot.pack(fill="x", side="bottom")
        label(tot, "Итого к оплате", 13, "bold").pack(side="left")
        label(tot, T.money(self.total), 22, "bold", color=T.ACCENT).pack(side="right")

        pay = card(main)
        pay.pack(side="left", fill="both", expand=True, padx=(12, 0))
        p = ctk.CTkFrame(pay, fg_color="transparent")
        p.pack(fill="both", expand=True, padx=18, pady=16)
        label(p, "Способ оплаты", 12, "bold", color=T.MUTED).pack(anchor="w")
        self.method = segmented(p, ["Банковская карта", "СБП"], command=self._on_method)
        self.method.set("Банковская карта")
        self.method.pack(fill="x", pady=(4, 10))
        self.card_box = ctk.CTkFrame(p, fg_color="transparent")
        cap = lambda parent, text: label(parent, text, 11, "bold", color=T.MUTED).pack(anchor="w", pady=(6, 0))
        cap(self.card_box, "Номер карты")
        self.number = masked(entry(self.card_box, "0000 0000 0000 0000", width=360, maxlen=23), format_card_number)
        self.number.pack(anchor="w")
        row = ctk.CTkFrame(self.card_box, fg_color="transparent")
        row.pack(fill="x")
        c1 = ctk.CTkFrame(row, fg_color="transparent")
        c1.pack(side="left")
        cap(c1, "Срок действия")
        self.expiry = masked(entry(c1, "ММ/ГГ", width=170, maxlen=5), format_card_expiry)
        self.expiry.pack(anchor="w")
        c2 = ctk.CTkFrame(row, fg_color="transparent")
        c2.pack(side="left", padx=(20, 0))
        cap(c2, "CVC/CVV")
        self.cvc = masked(entry(c2, "•••", width=170, show="•", maxlen=3, allowed=DIGITS), format_digits(3))
        self.cvc.pack(anchor="w")
        self.sbp_box = ctk.CTkFrame(p, fg_color="transparent")
        cap(self.sbp_box, "Телефон, привязанный к банку")
        self.phone = masked(entry(self.sbp_box, "+7 (900) 000-00-00", width=360, maxlen=18, allowed=PHONE),
                            format_phone)
        self.phone.pack(anchor="w")
        phone = S.passenger_profile(passenger_id)["phone"]
        if phone:
            self.phone.insert(0, phone)
        label(self.sbp_box, "Запрос на оплату придёт в приложение банка — подтвердите его там.", 11,
              color=T.MUTED, wraplength=360, justify="left").pack(anchor="w", pady=(6, 0))
        self.card_box.pack(fill="x")
        self.note = label(p, "Данные карты нигде не сохраняются — запоминаются только сумма, "
                             "способ и время оплаты.", 11, color=T.MUTED, wraplength=380, justify="left")
        self.note.pack(anchor="w", pady=(10, 0))
        self.err = label(p, "", 12, color=T.RED, wraplength=380, justify="left")
        self.err.pack(anchor="w", pady=(6, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(12, 0))
        self.pay_btn = primary_button(btns, f"Оплатить {T.money(self.total)}", self._pay, width=220, height=42)
        self.pay_btn.pack(side="right")
        secondary_button(btns, "Оплатить позже", self.destroy, width=160, height=42).pack(side="right", padx=8)

    def _on_method(self, value):
        self.err.configure(text="")
        if value == "СБП":
            self.card_box.pack_forget()
            self.sbp_box.pack(fill="x", before=self.note)
            self.note.configure(text="Платёж подтверждается в приложении банка. Запоминаются только сумма, "
                                     "способ и время оплаты.")
        else:
            self.sbp_box.pack_forget()
            self.card_box.pack(fill="x", before=self.note)
            self.note.configure(text="Данные карты нигде не сохраняются — запоминаются только сумма, "
                                     "способ и время оплаты.")

    def _check(self):
        for w in (self.number, self.expiry, self.cvc, self.phone):
            w.configure(border_color=T.BORDER)
        if self.method.get() == "СБП":
            try:
                if not self.phone.get().strip():
                    raise V.ValidationError("Введите номер телефона для оплаты через СБП")
                V.phone(self.phone.get())
            except V.ValidationError as exc:
                self.phone.configure(border_color=T.RED)
                raise exc
            return "СБП", "СБП, телефон " + self.phone.get().strip()
        for widget, fn in ((self.number, lambda: V.card_number(self.number.get())),
                           (self.expiry, lambda: V.card_expiry(self.expiry.get())),
                           (self.cvc, lambda: V.card_cvc(self.cvc.get()))):
            try:
                fn()
            except V.ValidationError:
                widget.configure(border_color=T.RED)
                raise
        digits = V.card_number(self.number.get())
        return "Карта", f"банковская карта •••• {digits[-4:]}"

    def _pay(self):
        try:
            method, means = self._check()
        except V.ValidationError as exc:
            self.err.configure(text=str(exc))
            return
        self.err.configure(text="")
        self.pay_btn.configure(text="Обработка платежа…", state="disabled")
        self.update_idletasks()
        try:
            S.pay_bookings(self.pid, self.ids, method)
        except DbError as exc:
            self.pay_btn.configure(text=f"Оплатить {T.money(self.total)}", state="normal")
            self.err.configure(text=str(exc))
            return
        self.result = {"method": method, "means": means, "total": self.total, "at": datetime.now()}
        self.destroy()


class PaymentDoneDialog(Modal):

    def __init__(self, parent, passenger_id, ids, paid):
        super().__init__(parent, "Оплата прошла успешно", width=600)
        self.rows = S.bookings_by_ids(passenger_id, ids)
        if not self.rows:
            label(self.body, "Оплата прошла. Билеты доступны в разделе «Мои поездки».", 14).pack(anchor="w")
            primary_button(self.body, "Готово", self.destroy, width=120).pack(anchor="e", pady=(12, 0))
            return
        head = ctk.CTkFrame(self.body, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text="", image=icon("check", 30, T.ACCENT), width=56, height=56, corner_radius=28,
                     fg_color=T.ACCENT_LIGHT).pack(side="left", anchor="n")
        box = ctk.CTkFrame(head, fg_color="transparent")
        box.pack(side="left", padx=14, fill="x", expand=True)
        label(box, "Оплата прошла успешно", 20, "bold").pack(anchor="w")
        label(box, f"Списано {T.money(paid['total'])} · {paid['means']} · {T.fmt_dt(paid['at'])}", 12,
              color=T.MUTED, wraplength=470, justify="left").pack(anchor="w")
        r0 = self.rows[0]
        info_box = card(self.body)
        info_box.pack(fill="x", pady=(14, 0))
        inner = ctk.CTkFrame(info_box, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)
        label(inner, f"{r0['route_name_at_moment']} · {T.human_date(r0['departure_at'])}, "
                     f"{T.fmt_time(r0['departure_at'])}", 14, "bold").pack(anchor="w")
        label(inner, f"{r0['carrier']} · рейс {r0['trip_number']}", 12, color=T.MUTED).pack(anchor="w", pady=(0, 6))
        for r in self.rows:
            line = ctk.CTkFrame(inner, fg_color="transparent")
            line.pack(fill="x", pady=2)
            label(line, f"Билет № {TK.ticket_number(r['id'])}", 12, "bold").pack(side="left")
            label(line, f"место {r['seat_number']} · {r['traveler']}", 12).pack(side="left", padx=10)
            status_chip(line, r["status_id"], r["status"]).pack(side="right")
        label(self.body, "Электронные билеты доступны в разделе «Мои поездки», их можно сохранить в PDF и "
                         "распечатать. При посадке предъявите документ, указанный в билете.", 12, color=T.MUTED,
              wraplength=550, justify="left").pack(anchor="w", pady=(12, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(14, 0))
        primary_button(btns, "Готово", self.destroy, width=120).pack(side="right")
        secondary_button(btns, "Открыть билет", self._ticket, width=160).pack(side="right", padx=8)

    def _ticket(self):
        r = self.rows[0]
        self.destroy()
        TicketDialog(self.master, r)


class TicketDialog(Modal):

    def __init__(self, parent, r):
        super().__init__(parent, "Электронный билет / E-ticket", width=700)
        self.r = r
        number = TK.ticket_number(r["id"])
        t = ctk.CTkFrame(self.body, fg_color=T.CARD, corner_radius=16, border_width=1, border_color=T.BORDER)
        t.pack(fill="x")
        head = ctk.CTkFrame(t, fg_color=T.NAVY, corner_radius=14)
        head.pack(fill="x", padx=2, pady=2)
        label(head, "ЭЛЕКТРОННЫЙ БИЛЕТ  ·  E-TICKET", 12, "bold", color="#9FB0D3").pack(side="left", padx=18,
                                                                                      pady=12)
        label(head, f"№ {number}", 12, "bold", color="white").pack(side="right", padx=18)
        frm, to = r["route_name_at_moment"].split(" — ")
        row = ctk.CTkFrame(t, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(14, 2))
        for city, dt, side in ((frm, r["departure_at"], "left"), (to, r["arrival_at"], "right")):
            box = ctk.CTkFrame(row, fg_color="transparent")
            box.pack(side=side)
            anchor = "w" if side == "left" else "e"
            label(box, city, 20, "bold").pack(anchor=anchor)
            label(box, TK.translit(city).upper(), 11, color=T.MUTED).pack(anchor=anchor)
            label(box, T.fmt_dt(dt), 13, color=T.MUTED).pack(anchor=anchor)
        label(row, "→", 26, "bold", color=T.ACCENT).pack(side="left", expand=True)

        pas = ctk.CTkFrame(t, fg_color=T.LIGHT, corner_radius=12)
        pas.pack(fill="x", padx=18, pady=(10, 0))
        items = [("Пассажир / Passenger", r["traveler"], TK.translit(r["traveler"]).upper()),
                 ("Дата рождения / Date of birth", T.fmt_date(r["birth_date"]), ""),
                 ("Документ / Document", r["doc_type"], TK.en(r["doc_type"])),
                 ("Номер документа / Document No.", r["doc_number"], "")]
        self._grid(pas, items, 2)
        grid = ctk.CTkFrame(t, fg_color=T.LIGHT, corner_radius=12)
        grid.pack(fill="x", padx=18, pady=10)
        items = [("Рейс / Trip", r["trip_number"], ""), ("Перевозчик / Carrier", r["carrier"], TK.translit(r["carrier"])),
                 ("Место / Seat", str(r["seat_number"]), ""), ("Класс / Class", r["seat_class"], TK.en(r["seat_class"])),
                 ("Стоимость / Price", T.money(r["price_at_moment"]), ""),
                 ("Статус / Status", r["status"], TK.en(r["status"]))]
        self._grid(grid, items, 3)

        bc = tk.Canvas(t, bg=T.CARD, highlightthickness=0, height=80)
        bc.pack(fill="x", padx=18, pady=(0, 14))
        bc.bind("<Configure>", lambda e: self._draw_barcode(bc, number))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(14, 0))
        primary_button(btns, "Сохранить в PDF", self._pdf, width=160).pack(side="right")
        secondary_button(btns, "Закрыть", self.destroy, width=100).pack(side="right", padx=8)

    @staticmethod
    def _grid(parent, items, cols):
        for i, (k, v, v_en) in enumerate(items):
            cell = ctk.CTkFrame(parent, fg_color="transparent")
            cell.grid(row=i // cols, column=i % cols, sticky="w", padx=16, pady=7)
            label(cell, k.upper(), 10, "bold", color=T.MUTED).pack(anchor="w")
            label(cell, v, 14, "bold").pack(anchor="w")
            if v_en and v_en != v:
                label(cell, v_en, 11, color=T.MUTED).pack(anchor="w")
        for c in range(cols):
            parent.grid_columnconfigure(c, weight=1)

    @staticmethod
    def _draw_barcode(canvas, number):
        canvas.delete("all")
        widths = TK.barcode_bars(number)
        module = 2
        total = sum(widths) * module
        x = max(10, (canvas.winfo_width() - total) // 2)
        for i, w in enumerate(widths):
            if i % 2 == 0:
                canvas.create_rectangle(x, 6, x + w * module, 56, fill="black", width=0)
            x += w * module
        canvas.create_text(canvas.winfo_width() // 2, 68, text=number, font=(T.FONT, 11), fill=T.TEXT)

    def _pdf(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf",
                                            initialfile=f"Билет_{TK.ticket_number(self.r['id'])}.pdf",
                                            filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        try:
            pdf_export.ticket_pdf(path, self.r)
        except OSError:
            error(self, "Не удалось сохранить файл. Возможно, он открыт в другой программе или в эту папку "
                        "нельзя записывать — закройте файл или выберите другую папку.")
            return
        toast(self, "Билет сохранён")


OTHER = "Другой человек"


def doc_display(doc_type, number):
    if doc_type == V.PASSPORT and number and len(number) == 10:
        return number[:4] + " " + number[4:]
    return number or ""


class PersonFields(ctk.CTkFrame):

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        cap = lambda text, r, c: label(self, text, 11, "bold", color=T.MUTED).grid(
            row=r, column=c, sticky="w", padx=(0, 12), pady=(2, 0))
        cap("Фамилия", 0, 0)
        cap("Имя", 0, 1)
        cap("Отчество (при наличии)", 0, 2)
        self.last = entry(self, width=215, maxlen=40, allowed=NAME)
        self.first = entry(self, width=215, maxlen=40, allowed=NAME)
        self.middle = entry(self, width=215, maxlen=40, allowed=NAME)
        for i, w in enumerate((self.last, self.first, self.middle)):
            w.grid(row=1, column=i, sticky="w", padx=(0, 12))
        cap("Дата рождения", 2, 0)
        cap("Документ", 2, 1)
        cap("Серия и номер", 2, 2)
        self.birth = DateEntry(self, None, width=215, min_year=1900, max_year=date.today().year)
        self.birth.grid(row=3, column=0, sticky="w", padx=(0, 12))
        self.doc_type = option_menu(self, list(S.DOC_TYPES), command=self._on_type, width=215)
        self.doc_type.set(V.PASSPORT)
        self.doc_type.grid(row=3, column=1, sticky="w", padx=(0, 12))
        self.doc = entry(self, width=215, maxlen=16)
        self.doc.grid(row=3, column=2, sticky="w")
        self.doc.bind("<KeyRelease>", self._mask_doc)
        self.hint = label(self, "", 11, color=T.MUTED)
        self.hint.grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self._on_type(V.PASSPORT)

    def _mask_doc(self, event):
        if event.keysym in ("Left", "Right", "Home", "End", "Tab", "Shift_L", "Shift_R"):
            return
        text = self.doc.get()
        if self.doc_type.get() == V.PASSPORT:
            new = format_passport(text)
        else:
            new = format_birth_cert(text, adding=event.keysym not in ("BackSpace", "Delete"))
        if new != text:
            self.doc.delete(0, "end")
            self.doc.insert(0, new)
            self.doc.icursor("end")

    def _on_type(self, value):
        self.doc.delete(0, "end")
        if value == V.BIRTH_CERT:
            self.hint.configure(text="Формат номера: IV-АР 123456 (дефис и пробел подставляются сами). "
                                     "Свидетельство — для детей, которым на дату поездки нет 14 лет")
        else:
            self.hint.configure(text="Формат номера: 1234 567890 (пробел подставляется сам). Паспорт РФ — с 14 лет, "
                                     "детям до 14 лет укажите свидетельство о рождении")

    def fill(self, t=None):
        t = t or {}
        for w, k in ((self.last, "last_name"), (self.first, "first_name"), (self.middle, "middle_name")):
            w.delete(0, "end")
            if t.get(k):
                w.insert(0, t[k])
        self.birth.set(t.get("birth_date"))
        doc_type = t.get("doc_type") or V.PASSPORT
        self.doc_type.set(doc_type)
        self._on_type(doc_type)
        if t.get("doc_number"):
            self.doc.insert(0, doc_display(doc_type, t["doc_number"]))

    def widgets(self):
        return (self.last, self.first, self.middle, self.birth.entry, self.doc)

    def is_empty(self):
        return not any(w.get().strip() for w in self.widgets())

    def get(self, travel_day=None, fail=None):
        def check(widget, fn):
            try:
                return fn()
            except V.ValidationError as exc:
                if fail:
                    fail(widget, exc)
                raise
        last = check(self.last, lambda: V.name_part(self.last.get(), "Фамилия"))
        first = check(self.first, lambda: V.name_part(self.first.get(), "Имя"))
        middle = check(self.middle, lambda: V.name_part(self.middle.get(), "Отчество", required=False))
        birth = check(self.birth.entry, lambda: V.traveler_birth_date(self.birth.get_text()))
        doc_type = self.doc_type.get()
        number = check(self.doc, lambda: V.traveler_doc(doc_type, self.doc.get(), birth, travel_day))
        return {"last_name": last, "first_name": first, "middle_name": middle, "birth_date": birth,
                "doc_type": doc_type, "doc_number": number}


class TravelerForm(ctk.CTkFrame):

    def __init__(self, parent, caption, profile, saved, on_pick=None, first=False):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        self.caption, self.profile, self.on_pick = caption, profile, on_pick
        self.saved = {f"{s['full_name']} ({TK.mask_doc(s['doc_number'])})": s for s in saved}
        self.value = OTHER
        self.is_self = False
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(10, 4))
        label(top, caption, 14, "bold").pack(side="left")
        if self.saved:
            secondary_button(top, "Из сохранённых", self.pick, width=150, height=32).pack(side="right")
        primary_button(top, "Взять из профиля", self.from_profile, width=160, height=32).pack(side="right", padx=8)
        self.who = label(top, "", 12, color=T.MUTED)
        self.who.pack(side="right", padx=6)
        self.fields = PersonFields(self)
        self.fields.pack(fill="x", padx=16)
        self.err = label(self, "", 12, color=T.RED, wraplength=600, justify="left", anchor="w")
        self.bottom = ctk.CTkFrame(self, fg_color="transparent")
        self.bottom.pack(fill="x", padx=16, pady=(6, 10))
        box = dict(font=T.font(12), fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER, border_color=T.GREY,
                   text_color=T.TEXT, checkbox_width=20, checkbox_height=20)
        self.remember = ctk.CTkCheckBox(self.bottom, text="Запомнить данные для следующих покупок", **box)
        self.remember.pack(side="left")
        self.to_profile = ctk.CTkCheckBox(self.bottom, text="Это мои данные — сохранить в профиль", **box)
        if profile is None and first:
            self.to_profile.pack(side="left", padx=(16, 0))

    def from_profile(self):
        self._clear_errors()
        if self.profile is None:
            self.err.configure(text="Личные данные в профиле не заполнены. Введите их здесь и отметьте "
                                    "«Это мои данные — сохранить в профиль» или заполните раздел «Профиль».")
            self.err.pack(fill="x", padx=16, before=self.bottom)
            return
        if self.on_pick and "self" in self.on_pick(self):
            self.err.configure(text="Данные из профиля уже указаны для другого места")
            self.err.pack(fill="x", padx=16, before=self.bottom)
            return
        self.value, self.is_self = "self", True
        self.fields.fill(self.profile)
        self.remember.deselect()
        self.who.configure(text="данные из профиля")

    def pick(self):
        used = self.on_pick(self) if self.on_pick else set()
        value = SavedTravelerPicker(self, self.caption, self.saved, used).show()
        if value:
            self._clear_errors()
            self.value, self.is_self = value, False
            if value in self.saved:
                self.fields.fill(self.saved[value])
                self.remember.select()
                self.who.configure(text="из сохранённых")
            else:
                self.fields.fill()
                self.remember.deselect()
                self.who.configure(text="новый пассажир")

    def _clear_errors(self):
        for w in self.fields.widgets():
            w.configure(border_color=T.BORDER)
        self.configure(border_color=T.BORDER)
        self.err.configure(text="")
        self.err.pack_forget()

    def _fail(self, widget, exc):
        widget.configure(border_color=T.RED)
        self.configure(border_color=T.RED)
        self.err.configure(text=str(exc))
        self.err.pack(fill="x", padx=16, before=self.bottom)

    def get(self, travel_day=None):
        self._clear_errors()
        data = self.fields.get(travel_day, self._fail)
        mine = self.is_self or bool(self.to_profile.get())
        return dict(data, is_self=mine, save=bool(self.remember.get()) or mine)


class SavedTravelerPicker(Modal):

    def __init__(self, parent, caption, options, used):
        super().__init__(parent, "Сохранённые пассажиры", width=560)
        label(self.body, "Кто поедет?", 18, "bold").pack(anchor="w")
        label(self.body, f"{caption}. Выберите человека, данные которого сохранены при прошлых покупках, "
                         "или введите данные нового пассажира.", 12, color=T.MUTED, wraplength=510,
              justify="left").pack(anchor="w", pady=(0, 8))
        for key, t in options.items():
            row = card(self.body)
            row.pack(fill="x", pady=4)
            initials = (t["last_name"][:1] + t["first_name"][:1]).upper()
            ctk.CTkLabel(row, text=initials, width=40, height=40, corner_radius=20, fg_color=T.ACCENT_LIGHT,
                         text_color=T.ACCENT_HOVER, font=T.font(13, "bold")).pack(side="left", padx=(12, 10), pady=10)
            box = ctk.CTkFrame(row, fg_color="transparent")
            box.pack(side="left", fill="x", expand=True, pady=8)
            label(box, t["full_name"], 14, "bold").pack(anchor="w")
            label(box, f"{T.fmt_date(t['birth_date'])} г. р. · {t['doc_type'].lower()} "
                       f"{TK.mask_doc(t['doc_number'])}", 11, color=T.MUTED).pack(anchor="w")
            if key in used:
                label(row, "уже выбран", 11, color=T.MUTED).pack(side="right", padx=14)
            else:
                primary_button(row, "Выбрать", lambda k=key: self._done(k), width=100, height=32).pack(
                    side="right", padx=12)
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(10, 0))
        secondary_button(btns, "Отмена", self.destroy, width=100).pack(side="right")
        secondary_button(btns, "Новый пассажир", lambda: self._done(OTHER), width=170).pack(side="right", padx=8)

    def _done(self, key):
        self.result = key
        self.destroy()


class TravelersDialog(Modal):

    FORM_H = 245

    def __init__(self, parent, passenger_id, seat_names, travel_day):
        super().__init__(parent, "Данные пассажиров", width=800)
        self.travel_day = travel_day
        profile = S.profile_data(passenger_id)
        saved = [t for t in S.saved_travelers(passenger_id) if not t["is_self"]]
        label(self.body, "Данные пассажиров", 20, "bold").pack(anchor="w")
        label(self.body, f"Поездка {T.fmt_date(travel_day)}. Билет оформляется на документ, который пассажир "
                         "предъявит при посадке.", 12, color=T.MUTED).pack(anchor="w", pady=(0, 6))
        height = len(seat_names) * self.FORM_H
        self.holder = ctk.CTkScrollableFrame(self.body, fg_color="transparent", width=750, height=height)
        self.holder.pack(fill="both", expand=True)
        self.forms = []
        for i, seat in enumerate(seat_names):
            f = TravelerForm(self.holder, f"Пассажир {i + 1} · {seat}", profile, saved, on_pick=self._used,
                             first=i == 0)
            f.pack(fill="x", pady=4)
            self.forms.append(f)
        if profile is not None:
            self.forms[0].from_profile()
        self.err = label(self.body, "", 12, color=T.RED, wraplength=660, justify="left")
        self.err.pack(anchor="w", pady=(6, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(6, 0))
        primary_button(btns, "Далее: оплата", self._ok, width=180).pack(side="right")
        secondary_button(btns, "Назад", self.destroy, width=100).pack(side="right", padx=8)
        self._fit(height)

    def _fit(self, height):
        try:
            self.update_idletasks()
            k = self.holder._parent_canvas.winfo_reqheight() / height
            limit = max(self._root().winfo_height(), int(560 * k)) - 50 * k
            excess = self.winfo_reqheight() - limit
            if excess > 0:
                self.holder.configure(height=max(200, int(height - excess / k)))
        except (AttributeError, ZeroDivisionError, tk.TclError):
            pass

    def _used(self, form):
        return {f.value for f in self.forms if f is not form and f.value != OTHER}

    def _show(self, index):
        try:
            self.holder._parent_canvas.yview_moveto(index / max(len(self.forms), 1))
        except (AttributeError, tk.TclError):
            pass

    def _ok(self):
        result = []
        self.err.configure(text="")
        for i, f in enumerate(self.forms, start=1):
            try:
                result.append(f.get(self.travel_day))
            except V.ValidationError as exc:
                self.err.configure(text=f"Проверьте данные пассажира {i}: {exc}")
                self._show(i - 1)
                return
        docs = [(t["doc_type"], t["doc_number"]) for t in result]
        if len(set(docs)) != len(docs):
            self.err.configure(text="Один и тот же документ указан для нескольких пассажиров")
            return
        if sum(t["is_self"] for t in result) > 1:
            self.err.configure(text="Ваши данные из профиля можно указать только для одного места")
            return
        self.result = result
        self.destroy()


class TravelerEditDialog(Modal):

    def __init__(self, parent, passenger_id, traveler=None):
        super().__init__(parent, "Сохранённый пассажир", width=660)
        self.pid = passenger_id
        self.traveler_id = traveler["id"] if traveler else None
        label(self.body, "Изменение данных" if traveler else "Новый пассажир", 18, "bold").pack(anchor="w")
        label(self.body, "Данные будут предлагаться при покупке билетов. Детям до 14 лет укажите "
                         "свидетельство о рождении.", 12, color=T.MUTED, wraplength=600,
              justify="left").pack(anchor="w", pady=(0, 8))
        box = card(self.body)
        box.pack(fill="x")
        self.fields = PersonFields(box)
        self.fields.pack(fill="x", padx=16, pady=12)
        self.fields.fill(traveler)
        self.err = label(self.body, "", 12, color=T.RED, wraplength=600, justify="left")
        self.err.pack(anchor="w", pady=(6, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(8, 0))
        primary_button(btns, "Сохранить", self._ok, width=140).pack(side="right")
        secondary_button(btns, "Отмена", self.destroy, width=100).pack(side="right", padx=8)

    def _ok(self):
        for w in self.fields.widgets():
            w.configure(border_color=T.BORDER)
        try:
            data = self.fields.get(fail=lambda w, e: w.configure(border_color=T.RED))
            S.save_traveler(self.pid, data, self.traveler_id)
        except (V.ValidationError, DbError) as exc:
            self.err.configure(text=str(exc))
            return
        self.result = True
        self.destroy()


class ProfilePage(ctk.CTkFrame):
    def __init__(self, master, passenger_id):
        super().__init__(master, fg_color=T.BG)
        self.pid = passenger_id
        page_title(self, "Профиль", "Личные данные, контакты и сохранённые пассажиры").pack(
            anchor="w", padx=28, pady=(20, 10))
        self.tiles = ctk.CTkFrame(self, fg_color="transparent")
        self.tiles.pack(fill="x", padx=24)
        self.t_trips = StatTile(self.tiles, "Совершено поездок", color=T.BLUE)
        self.t_up = StatTile(self.tiles, "Предстоящие поездки", color=T.ACCENT_BRIGHT)
        self.t_spent = StatTile(self.tiles, "Потрачено на билеты", color=T.ACCENT)
        self.t_fav = StatTile(self.tiles, "Любимое направление", color=T.NAVY_3)
        for t in (self.t_trips, self.t_up, self.t_spent, self.t_fav):
            t.pack(side="left", fill="x", expand=True, padx=4)
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(12, 10))

        form = card(body)
        form.pack(fill="x", padx=4)
        head = ctk.CTkFrame(form, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(14, 2))
        label(head, "Личные данные", 15, "bold").pack(side="left")
        self.state = label(head, "", 12, color=T.MUTED)
        self.state.pack(side="left", padx=12)
        label(form, "Используются при покупке билетов кнопкой «Взять из профиля».", 11,
              color=T.MUTED).pack(anchor="w", padx=20)
        self.person = PersonFields(form)
        self.person.pack(fill="x", padx=20, pady=(8, 4))
        contacts = ctk.CTkFrame(form, fg_color="transparent")
        contacts.pack(fill="x", padx=20, pady=(4, 0))
        self.contact = {}
        for i, (k, cap) in enumerate((("phone", "Телефон"), ("email", "Email"), ("login", "Логин"))):
            label(contacts, cap, 11, "bold", color=T.MUTED).grid(row=0, column=i, sticky="w", padx=(0, 12))
            if k == "phone":
                w = masked(entry(contacts, "+7 (900) 000-00-00", width=190, maxlen=18, allowed=PHONE), format_phone)
            elif k == "email":
                w = entry(contacts, "name@mail.ru", width=190, maxlen=100, allowed=EMAIL)
            else:
                w = entry(contacts, width=190, maxlen=50)
            w.grid(row=1, column=i, sticky="w", padx=(0, 12))
            self.contact[k] = w
        self.msg = label(form, "", 12, color=T.RED, wraplength=640, justify="left")
        self.msg.pack(anchor="w", padx=20, pady=(8, 0))
        btns = ctk.CTkFrame(form, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=(4, 14))
        primary_button(btns, "Сохранить изменения", self._save, width=200).pack(side="right")
        secondary_button(btns, "Сменить пароль", self._change_pw, width=170).pack(side="right", padx=(0, 10))

        trav = card(body)
        trav.pack(fill="x", padx=4, pady=(10, 0))
        head = ctk.CTkFrame(trav, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(12, 2))
        label(head, "Сохранённые пассажиры", 15, "bold").pack(side="left")
        secondary_button(head, "Добавить", self._add_traveler, width=120, height=32).pack(side="right")
        label(trav, "Данные детей и попутчиков, отмеченные галочкой «Запомнить данные» при покупке", 11,
              color=T.MUTED).pack(anchor="w", padx=20)
        self.trav_list = ctk.CTkFrame(trav, fg_color="transparent")
        self.trav_list.pack(fill="x", padx=12, pady=(4, 12))
        self.refresh()

    def refresh(self):
        p = S.passenger_profile(self.pid)
        st = S.passenger_stats(self.pid)
        self.t_trips.set(str(st["trips"]))
        self.t_up.set(str(st["upcoming"]))
        self.t_spent.set(T.money(st["spent"]))
        fav = st["favourite"] or "—"
        self.t_fav.set(fav)
        prof = S.profile_data(self.pid)
        self.person.fill(prof)
        self.state.configure(text="заполнены" if prof else "не заполнены — понадобятся при покупке билета",
                             text_color=T.ACCENT if prof else T.AMBER)
        login = self.contact["login"]
        login.configure(state="normal")
        for k, w in self.contact.items():
            w.delete(0, "end")
            if p[k]:
                w.insert(0, p[k])
        login.configure(state="disabled")
        self._render_travelers()

    def _render_travelers(self):
        for w in self.trav_list.winfo_children():
            w.destroy()
        rows = [t for t in S.saved_travelers(self.pid) if not t["is_self"]]
        if not rows:
            label(self.trav_list, "Пока ничего не сохранено", 12, color=T.MUTED).pack(anchor="w", padx=8, pady=6)
        for t in rows:
            row = ctk.CTkFrame(self.trav_list, fg_color=T.LIGHT, corner_radius=10)
            row.pack(fill="x", pady=3)
            kid = t["doc_type"] == V.BIRTH_CERT
            chip(row, "ребёнок" if kid else "попутчик", "#E8EEFB" if kid else T.ACCENT_LIGHT,
                 T.BLUE if kid else T.ACCENT_HOVER).pack(side="left", padx=(10, 8), pady=8)
            label(row, t["full_name"], 13, "bold").pack(side="left")
            label(row, f"  {T.fmt_date(t['birth_date'])} · {t['doc_type']} {TK.mask_doc(t['doc_number'])}", 12,
                  color=T.MUTED).pack(side="left")
            danger_button(row, "Удалить", lambda tid=t["id"], n=t["full_name"]: self._forget(tid, n),
                          width=84, height=28).pack(side="right", padx=8)
            secondary_button(row, "Изменить", lambda tr=t: self._edit_traveler(tr), width=90,
                             height=28).pack(side="right")

    def _add_traveler(self):
        if TravelerEditDialog(self, self.pid).show():
            toast(self, "Пассажир сохранён")
            self._render_travelers()

    def _edit_traveler(self, t):
        if TravelerEditDialog(self, self.pid, t).show():
            toast(self, "Данные обновлены")
            self._render_travelers()

    def _forget(self, traveler_id, name):
        if not confirm(self, f"Удалить сохранённые данные «{name}»? Купленные билеты не изменятся.",
                       yes="Удалить", no="Отмена"):
            return
        try:
            S.forget_traveler(self.pid, traveler_id)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Данные удалены", T.AMBER)
        self._render_travelers()

    def _save(self):
        for w in self.person.widgets() + (self.contact["phone"], self.contact["email"]):
            w.configure(border_color=T.BORDER)
        field = None
        try:
            field = self.contact["phone"]
            phone = V.phone(field.get())
            field = self.contact["email"]
            email = V.email(field.get())
            field = None
            person = None
            if not self.person.is_empty() or S.profile_data(self.pid) is not None:
                person = self.person.get(fail=lambda w, e: w.configure(border_color=T.RED))
            if person is not None:
                S.save_profile_data(self.pid, person)
            S.update_contacts(self.pid, phone, email)
        except (V.ValidationError, DbError) as exc:
            if field is not None:
                field.configure(border_color=T.RED)
            self.msg.configure(text=str(exc), text_color=T.RED)
            return
        self.msg.configure(text="Данные сохранены", text_color=T.ACCENT)
        shell = getattr(self.winfo_toplevel(), "shell", None)
        if shell is not None and person is not None:
            shell.set_user(f"{person['last_name']} {person['first_name']}")
        toast(self, "Профиль обновлён")
        self.refresh()

    def _change_pw(self):
        if ChangePasswordDialog(self, S.ROLE_PASSENGER, self.pid).show():
            toast(self, "Пароль изменён")


class ChangePasswordDialog(Modal):

    def __init__(self, parent, role, user_id):
        super().__init__(parent, "Смена пароля", width=420)
        self.role, self.uid = role, user_id
        label(self.body, "Смена пароля", 18, "bold").pack(anchor="w")
        label(self.body, "Новый пароль — " + V.PASSWORD_RULES, 12, color=T.MUTED, wraplength=380,
              justify="left").pack(anchor="w", pady=(0, 6))
        self.pw = {}
        for k, cap in (("old", "Текущий пароль"), ("new", "Новый пароль"), ("new2", "Повтор нового пароля")):
            label(self.body, cap, 12, "bold", color=T.MUTED).pack(anchor="w", pady=(8, 2))
            e = entry(self.body, width=370, show="•", maxlen=64, allowed=PASSWORD)
            e.pack(anchor="w")
            self.pw[k] = e
        self.err = label(self.body, "", 12, color=T.RED, wraplength=370, justify="left")
        self.err.pack(anchor="w", pady=(8, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(10, 0))
        primary_button(btns, "Изменить пароль", self._ok, width=170).pack(side="right")
        secondary_button(btns, "Отмена", self.destroy, width=100).pack(side="right", padx=8)
        self.pw["old"].focus_set()

    def _ok(self):
        try:
            if not self.pw["old"].get():
                raise V.ValidationError("Введите текущий пароль")
            S.change_password(self.role, self.uid, self.pw["old"].get(), self.pw["new"].get(), self.pw["new2"].get())
        except (V.ValidationError, DbError) as exc:
            self.err.configure(text=str(exc))
            return
        self.result = True
        self.destroy()
