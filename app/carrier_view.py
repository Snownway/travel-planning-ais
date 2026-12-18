import tkinter as tk
from datetime import date, datetime, timedelta
from decimal import Decimal
from tkinter import ttk

import customtkinter as ctk

import services as S
import theme as T
import tickets as TK
import validators as V
from db import DbError
from passenger_view import LAYOUTS
from widgets import (add_months, attach_suggestions, DIGITS, MODEL, REG, CityEntry, DataTable, DateEntry, Modal, Spinner, StatTile, card,
                     confirm, danger_button, entry, error, label, option_menu, page_title, primary_button,
                     secondary_button, segmented, toast)


def toolbar(parent, pady=(0, 10)):
    bar = ctk.CTkFrame(parent, fg_color="transparent")
    bar.pack(fill="x", padx=28, pady=pady)
    return bar


def search_entry(parent, placeholder, command, width=260):
    w = entry(parent, placeholder, width=width, maxlen=50)
    state = {"job": None}

    def typed(_):
        if state["job"]:
            w.after_cancel(state["job"])
        state["job"] = w.after(300, command)
    w.bind("<KeyRelease>", typed)
    return w


def trip_suggestions(rows, text, exact=False):
    norm = CityEntry._norm
    t = norm(text)
    cities = sorted({c for r in rows for c in r["route"].split(" — ") if t in norm(c)},
                    key=lambda c: (not norm(c).startswith(t), c))
    out = [(f"{c}   ·  город", ("text", c)) for c in cities]
    seen = set()
    for r in rows:
        if t not in norm(r["trip_number"]) and t not in norm(r["route"]):
            continue
        key = r["id"] if exact else (r["trip_number"], r["route"])
        if key in seen:
            continue
        seen.add(key)
        caption = f"{r['trip_number']}   ·  {r['route']}"
        if exact:
            caption += f"   ·  {T.fmt_dt(r['departure_at'])}"
        out.append((caption, ("trip", r["trip_number"], r["id"])))
    return out


TYPE_NAMES = {1: "Авиа", 2: "Железнодорожный", 3: "Автобус"}


class OverviewPage(ctk.CTkFrame):
    def __init__(self, master, carrier_id, carrier_name):
        super().__init__(master, fg_color=T.BG)
        self.cid = carrier_id
        page_title(self, carrier_name, "Сводка по рейсам перевозчика").pack(anchor="w", padx=28, pady=(20, 12))
        tiles = ctk.CTkFrame(self, fg_color="transparent")
        tiles.pack(fill="x", padx=24)
        self.t1 = StatTile(tiles, "Рейсов в этом месяце", color=T.BLUE)
        self.t2 = StatTile(tiles, "Предстоящих рейсов", color=T.ACCENT_BRIGHT)
        self.t3 = StatTile(tiles, "Продано мест всего", color=T.NAVY_3)
        self.t4 = StatTile(tiles, "Выручка перевозчика", color=T.ACCENT, note="без наценки сервиса")
        for t in (self.t1, self.t2, self.t3, self.t4):
            t.pack(side="left", fill="x", expand=True, padx=4)
        label(self, "Ближайшие рейсы", 15, "bold").pack(anchor="w", padx=28, pady=(18, 6))
        self.table = DataTable(self, [("Рейс", 80, "w"), ("Маршрут", 220, "w"), ("Транспорт", 220, "w"),
                                      ("Отправление", 130, "center"), ("Продано", 90, "center"),
                                      ("Загрузка", 90, "center")], height=12)
        self.table.pack(fill="both", expand=True, padx=28, pady=(0, 18))
        self.refresh()

    def refresh(self):
        s = S.carrier_summary(self.cid)
        self.t1.set(str(s["trips_month"]))
        self.t2.set(str(s["upcoming"]))
        self.t3.set(str(s["sold"]))
        self.t4.set(T.money(s["revenue"]))
        rows = S.carrier_trips(self.cid, date.today(), date.today() + timedelta(days=14), state="upcoming",
                               limit=40)
        self.table.set_rows([((r["trip_number"], r["route"], r["vehicle"], T.fmt_dt(r["departure_at"]),
                               f"{r['sold']} / {r['seats_total']}", f"{100 * r['sold'] / r['seats_total']:.0f} %"),
                              r["id"]) for r in rows])


TRIP_STATES = {"Все": "all", "Предстоящие": "upcoming", "Выполненные": "past", "Отменённые": "cancelled"}
TRIP_SORTS = {"По отправлению": "dep", "Сначала поздние": "dep_desc", "По номеру рейса": "number",
              "По загрузке": "load", "По цене": "price"}


class TripsPage(ctk.CTkFrame):
    def __init__(self, master, carrier_id):
        super().__init__(master, fg_color=T.BG)
        self.cid = carrier_id
        page_title(self, "Рейсы", "Создание, изменение и отмена рейсов; поиск, фильтры и сортировка").pack(
            anchor="w", padx=28, pady=(20, 10))
        bar = toolbar(self, (0, 6))
        self.text = search_entry(bar, "Поиск: номер рейса или город", self.refresh)
        self.text.pack(side="left")
        attach_suggestions(self.text, self._suggest, self._pick)
        label(bar, "с", 12, color=T.MUTED).pack(side="left", padx=(12, 4))
        self.d1 = DateEntry(bar, date.today(), width=160, command=self.refresh)
        self.d1.pack(side="left")
        label(bar, "по", 12, color=T.MUTED).pack(side="left", padx=4)
        self.d2 = DateEntry(bar, date.today() + timedelta(days=30), width=160, command=self.refresh)
        self.d2.pack(side="left")
        danger_button(bar, "Отменить рейс", self._cancel, width=140).pack(side="right")
        secondary_button(bar, "Изменить", self._edit, width=110).pack(side="right", padx=6)
        primary_button(bar, "Новый рейс", self._add, width=130).pack(side="right")
        bar2 = toolbar(self)
        self.state = segmented(bar2, list(TRIP_STATES), command=lambda v: self.refresh())
        self.state.set("Все")
        self.state.pack(side="left")
        label(bar2, "Транспорт:", 12, color=T.MUTED).pack(side="left", padx=(14, 6))
        self.vehicle = option_menu(bar2, ["Любой"], width=260, command=lambda v: self.refresh())
        self.vehicle.pack(side="left")
        self.sort = option_menu(bar2, list(TRIP_SORTS), width=180, command=lambda v: self.refresh())
        self.sort.set("По отправлению")
        self.sort.pack(side="right")
        label(bar2, "Сортировка:", 12, color=T.MUTED).pack(side="right", padx=6)
        self.count = label(self, "", 12, color=T.MUTED)
        self.count.pack(anchor="w", padx=30)
        self.table = DataTable(self, [("Рейс", 80, "w"), ("Маршрут", 210, "w"), ("Транспорт", 220, "w"),
                                      ("Отправление", 125, "center"), ("Прибытие", 125, "center"),
                                      ("Цена от, ₽", 90, "e"), ("Продано", 90, "center"), ("Статус", 90, "center")],
                               height=15)
        self.table.pack(fill="both", expand=True, padx=28, pady=(4, 18))
        self.table.on_double(self._edit)
        self.refresh()

    def _suggest(self, text):
        d1, d2 = self.d1.get(), self.d2.get()
        return trip_suggestions(S.carrier_trip_names(self.cid, d1, d2), text) if d1 and d2 else []

    def _pick(self, value):
        self.text.delete(0, "end")
        self.text.insert(0, value[1])
        self.refresh()

    def refresh(self):
        d1, d2 = self.d1.get(), self.d2.get()
        if not d1 or not d2:
            return
        vehicles = {f"{v['model']}, {v['reg_number']}": v["id"] for v in S.carrier_vehicles(self.cid)}
        self.vehicle.configure(values=["Любой"] + list(vehicles))
        rows = S.carrier_trips(self.cid, d1, d2, self.text.get().strip(), TRIP_STATES[self.state.get()],
                               vehicles.get(self.vehicle.get()), sort=TRIP_SORTS[self.sort.get()])
        self._status = {}
        self._sold = {r["id"]: r["sold"] for r in rows}
        out = []
        for r in rows:
            st = "отменён" if r["is_cancelled"] else ("выполнен" if r["departure_at"] < datetime.now() else "по плану")
            self._status[r["id"]] = st
            out.append(((r["trip_number"], r["route"], r["vehicle"], T.fmt_dt(r["departure_at"]),
                         T.fmt_dt(r["arrival_at"]), T.money2(r["min_price"]),
                         f"{r['sold']} / {r['seats_total']}", st), r["id"]))
        self.table.set_rows(out, tag=lambda rid: {"отменён": "red", "выполнен": "muted"}.get(self._status[rid]))
        self.count.configure(text=f"Найдено рейсов: {len(rows)}" + (" (показаны первые 1000)" if len(rows) >= 1000
                                                                   else ""))

    def _add(self):
        if TripDialog(self, self.cid).show():
            toast(self, "Рейс опубликован")
            self.refresh()

    def _edit(self):
        tid = self.table.selected()
        if tid is None:
            error(self, "Выберите рейс в таблице")
            return
        if self._status.get(tid) != "по плану":
            error(self, "Изменять можно только рейсы, которые ещё не выполнены и не отменены")
            return
        if self._sold.get(tid):
            error(self, f"На рейс оформлено билетов: {self._sold[tid]}. {S.TRIP_LOCKED}.")
            return
        if TripDialog(self, self.cid, tid).show():
            toast(self, "Рейс сохранён")
            self.refresh()

    def _cancel(self):
        tid = self.table.selected()
        if tid is None:
            error(self, "Выберите рейс в таблице")
            return
        if self._status.get(tid) != "по плану":
            error(self, "Этот рейс нельзя отменить")
            return
        if not confirm(self, "Отменить рейс? Все бронирования будут аннулированы, оплаченные билеты — "
                             "возвращены пассажирам.", yes="Отменить рейс", no="Назад"):
            return
        try:
            S.cancel_trip(self.cid, tid)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Рейс отменён, оформлены возвраты", T.AMBER)
        self.refresh()


class TripDialog(Modal):

    def __init__(self, parent, carrier_id, trip_id=None):
        super().__init__(parent, "Изменение рейса" if trip_id else "Новый рейс", width=660)
        self.cid, self.trip_id = carrier_id, trip_id
        self.routes = {(r["from_city_id"], r["to_city_id"]): r for r in S.carrier_routes(carrier_id)}
        self.markups = {c["id"]: c["markup_pct"] for c in S.seat_classes()}
        self.vehicles = {f"{v['model']}, {v['reg_number']} ({v['seats_total']} мест)": v
                         for v in S.carrier_vehicles(carrier_id, status="Одобрена")}
        self.number_value = None
        label(self.body, "Изменение рейса" if trip_id else "Новый рейс", 18, "bold").pack(anchor="w")
        label(self.body, "Выберите направление, транспорт и время отправления и укажите цены. Номер рейса "
                         "назначается автоматически, наценка сервиса добавляется к цене при публикации.", 12,
              color=T.MUTED, wraplength=610, justify="left").pack(anchor="w", pady=(0, 8))
        if not self.vehicles:
            label(self.body, "У вас пока нет транспорта, на котором можно выполнять рейсы. Добавьте его на вкладке "
                             "«Транспорт». Если вы добавили транспорт новой модели, дождитесь, пока администратор "
                             "сервиса её проверит.", 13, color=T.RED, wraplength=610, justify="left").pack(
                anchor="w", pady=10)
            secondary_button(self.body, "Закрыть", self.destroy, width=110).pack(anchor="e")
            return
        form = card(self.body)
        form.pack(fill="x")
        g = ctk.CTkFrame(form, fg_color="transparent")
        g.pack(fill="x", padx=16, pady=12)
        cap = lambda text, r, c: label(g, text, 11, "bold", color=T.MUTED).grid(row=r, column=c, sticky="w",
                                                                              padx=(0, 12), pady=(6, 2))
        cities = {c["id"]: c for c in S.cities()}
        self.city_rows = cities
        origins = sorted({a for a, _ in self.routes}, key=lambda i: cities[i]["name"])
        cap("Откуда", 0, 0)
        cap("Куда", 0, 1)
        self.src = CityEntry(g, [(i, cities[i]["name"], cities[i]["region"]) for i in origins], "Начните вводить город",
                             width=280, command=self._src_changed)
        self.src.grid(row=1, column=0, sticky="w", padx=(0, 12))
        self.dst = CityEntry(g, [], "Сначала выберите «Откуда»", width=280, command=self._route_changed)
        self.dst.grid(row=1, column=1, sticky="w")
        self.route_info = label(g, "", 11, color=T.MUTED, wraplength=580, justify="left")
        self.route_info.grid(row=2, column=0, columnspan=2, sticky="w")
        cap("Транспорт", 3, 0)
        cap("Номер рейса", 3, 1)
        self.vehicle = option_menu(g, list(self.vehicles), width=280, command=lambda v: self._build_prices())
        self.vehicle.grid(row=4, column=0, sticky="w", padx=(0, 12))
        self.number = label(g, "назначится после выбора направления", 13, "bold", color=T.MUTED)
        self.number.grid(row=4, column=1, sticky="w")
        last_day = add_months(date.today(), 3)
        cap(f"Дата отправления (можно до {T.fmt_date(last_day)})", 5, 0)
        cap("Время отправления (ч : мин)", 5, 1)
        self.dep_day = DateEntry(g, None, width=200, command=self._update_arrival, min_year=date.today().year,
                                 max_year=date.today().year + 1, min_date=date.today,
                                 max_date=lambda: add_months(date.today(), 3))
        self.dep_day.grid(row=6, column=0, sticky="w", padx=(0, 12))
        tbox = ctk.CTkFrame(g, fg_color="transparent")
        tbox.grid(row=6, column=1, sticky="w")
        self.dep_h = Spinner(tbox, 0, 23, value=9, wrap=True, command=self._update_arrival)
        self.dep_h.pack(side="left")
        label(tbox, ":", 14, "bold").pack(side="left", padx=4)
        self.dep_m = Spinner(tbox, 0, 55, step=5, value=0, wrap=True, command=self._update_arrival)
        self.dep_m.pack(side="left")
        cap("Время в пути (ч : мин)", 7, 0)
        cap("Прибытие", 7, 1)
        dbox = ctk.CTkFrame(g, fg_color="transparent")
        dbox.grid(row=8, column=0, sticky="w")
        self.dur_h = Spinner(dbox, 0, 168, value=4, command=self._update_arrival)
        self.dur_h.pack(side="left")
        label(dbox, ":", 14, "bold").pack(side="left", padx=4)
        self.dur_m = Spinner(dbox, 0, 55, step=5, value=0, wrap=True, command=self._update_arrival)
        self.dur_m.pack(side="left")
        self.arrival = label(g, "", 13, "bold")
        self.arrival.grid(row=8, column=1, sticky="w")
        self.prices_box = card(self.body)
        self.prices_box.pack(fill="x", pady=(10, 0))
        self.price_entries = {}
        self.err = label(self.body, "", 12, color=T.RED, wraplength=610, justify="left")
        self.err.pack(anchor="w", pady=(8, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(6, 0))
        primary_button(btns, "Сохранить" if trip_id else "Опубликовать рейс", self._save, width=190).pack(side="right")
        secondary_button(btns, "Отмена", self.destroy, width=100).pack(side="right", padx=8)
        self._fill()

    def _fill(self):
        old = {}
        if self.trip_id:
            t = S.trip_row(self.trip_id, self.cid)
            r = next(r for r in self.routes.values() if r["id"] == t["route_id"])
            self.src.set(r["from_city_id"])
            self._src_changed(defaults=False)
            self.dst.set(r["to_city_id"])
            self.number_value = t["trip_number"]
            self._set_time(t["departure_at"], t["arrival_at"])
            name = next((n for n, v in self.vehicles.items() if v["id"] == t["vehicle_id"]), None)
            if name:
                self.vehicle.set(name)
            old = {p[0]: p[2] for p in S.trip_prices(self.trip_id)}
            self._route_changed(defaults=False)
        else:
            self.dep_day.set(date.today() + timedelta(days=7))
            self.vehicle.set(next(iter(self.vehicles)))
            self._route_changed()
        self._build_prices(old)

    def _set_time(self, dep, arr):
        self.dep_day.set(dep.date())
        self.dep_h.set(dep.hour)
        self.dep_m.set(dep.minute - dep.minute % 5)
        minutes = int((arr - dep).total_seconds() // 60)
        self.dur_h.set(min(168, minutes // 60))
        self.dur_m.set(minutes % 60 - minutes % 5)
        self._update_arrival()

    def _src_changed(self, defaults=True):
        a = self.src.get()
        options = [(b, self.city_rows[b]["name"], self.city_rows[b]["region"]) for (x, b) in self.routes if x == a]
        self.dst.set_options(sorted(options, key=lambda o: o[1]))
        self.dst.entry.configure(placeholder_text="Выберите город прибытия" if options else "Сначала выберите «Откуда»")
        self._route_changed(defaults)

    def _route(self):
        return self.routes.get((self.src.get(), self.dst.get()))

    def _route_changed(self, defaults=True):
        r = self._route()
        if r:
            lo, hi = S.price_range(r["distance_km"])
            self.route_info.configure(text=f"Направление {r['name']}, {r['distance_km']} км. Допустимая цена билета "
                                           f"(без наценки): от {lo} до {hi} ₽", text_color=T.MUTED)
            if not self.trip_id or defaults:
                self.number_value = S.trip_number_for(self.cid, r["id"])
            if defaults and not self.trip_id:
                minutes, prices = S.trip_defaults(self.cid, r["id"], self.vehicles[self.vehicle.get()]["id"])
                self.dur_h.set(minutes // 60)
                self.dur_m.set(minutes % 60)
                self._build_prices(prices)
        else:
            self.route_info.configure(text="В списках только открытые в сервисе направления. Нужного направления "
                                           "нет — обратитесь к администратору сервиса, чтобы его добавили.",
                                      text_color=T.MUTED)
            if not self.trip_id:
                self.number_value = None
        self.number.configure(text=self.number_value or "назначится после выбора направления",
                              text_color=T.TEXT if self.number_value else T.MUTED)
        self._update_arrival()

    def _times(self):
        day = self.dep_day.get()
        if day is None:
            return None, None
        dep = datetime.combine(day, datetime.min.time()).replace(hour=self.dep_h.get(), minute=self.dep_m.get())
        return dep, dep + timedelta(hours=self.dur_h.get(), minutes=self.dur_m.get())

    def _update_arrival(self):
        dep, arr = self._times()
        if dep is None:
            self.arrival.configure(text="укажите дату отправления", text_color=T.MUTED)
        elif dep < datetime.now():
            self.arrival.configure(text="время отправления уже прошло — выберите более позднее", text_color=T.RED)
        else:
            self.arrival.configure(text=T.fmt_dt(arr), text_color=T.TEXT)

    def _build_prices(self, old=None):
        old = dict(old or {})
        for cls, e in getattr(self, "price_entries", {}).items():
            if e.winfo_exists() and e.get().strip():
                old.setdefault(cls, e.get().strip())
        for w in self.prices_box.winfo_children():
            w.destroy()
        v = self.vehicles[self.vehicle.get()]
        classes = S.vehicle_classes(self.cid, v["id"])
        layout = S.vehicle_layout(v["id"])
        inner = ctk.CTkFrame(self.prices_box, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)
        label(inner, "Цены по классам", 14, "bold").grid(row=0, column=0, columnspan=4, sticky="w")
        for i, h in enumerate(("Класс", "Мест", "Ваша цена, ₽", "Для пассажира")):
            label(inner, h, 11, "bold", color=T.MUTED).grid(row=1, column=i, sticky="w", padx=(0, 14), pady=(4, 2))
        self.price_entries, self.preview = {}, {}
        for r, cls in enumerate(classes, start=2):
            bg, fg = T.CLASS_COLORS[cls]
            ctk.CTkLabel(inner, text=f"  {S.CLASS_NAMES[cls]}  ", fg_color=bg, text_color=fg, corner_radius=8,
                         font=T.font(12, "bold")).grid(row=r, column=0, sticky="w", padx=(0, 14), pady=3)
            label(inner, str(sum(1 for c in layout.values() if c == cls)), 12).grid(row=r, column=1, sticky="w")
            e = entry(inner, "только цифры", width=150, maxlen=6, allowed=DIGITS)
            e.grid(row=r, column=2, sticky="w", padx=(0, 14))
            if old.get(cls) not in (None, ""):
                e.insert(0, str(int(old[cls])))
            e.bind("<KeyRelease>", lambda ev: self._update_preview())
            self.price_entries[cls] = e
            self.preview[cls] = label(inner, "", 12, color=T.MUTED)
            self.preview[cls].grid(row=r, column=3, sticky="w")
        self._update_preview()

    def _update_preview(self):
        for cls, e in self.price_entries.items():
            text = e.get().strip()
            if text.isascii() and text.isdigit():
                price = (Decimal(text) * (1 + Decimal(str(self.markups[cls])) / 100)).quantize(Decimal("0.01"))
                self.preview[cls].configure(text=f"{T.money(price)} (наценка {float(self.markups[cls]):g} %)")
            else:
                self.preview[cls].configure(text=f"наценка {float(self.markups[cls]):g} %")

    def _save(self):
        try:
            route = self._route()
            if route is None:
                raise V.ValidationError("Выберите города «Откуда» и «Куда» из выпадающего списка")
            dep, arr = self._times()
            if dep is None:
                raise V.ValidationError("Выберите дату отправления в календаре: с сегодняшнего дня до "
                                        f"{T.fmt_date(add_months(date.today(), 3))}")
            if dep < datetime.now():
                raise V.ValidationError("Время отправления уже прошло — выберите более позднее")
            if arr <= dep:
                raise V.ValidationError("Укажите время в пути")
            prices = {}
            for cls, e in self.price_entries.items():
                title = f"Цена класса «{S.CLASS_NAMES[cls]}»"
                if not e.get().strip():
                    raise V.ValidationError(f"Укажите цену класса «{S.CLASS_NAMES[cls]}»")
                prices[cls] = V.money(e.get(), title, Decimal("1"), Decimal("500000"))
            data = {"trip_number": self.number_value, "route_id": route["id"],
                    "vehicle_id": self.vehicles[self.vehicle.get()]["id"], "departure_at": dep, "arrival_at": arr,
                    "prices": prices}
            price_text = ", ".join(f"{S.CLASS_NAMES[c].lower()} {T.money(p)}" for c, p in prices.items())
            summary = (f"Рейс {self.number_value}: {route['name']}\n"
                       f"Отправление: {T.fmt_dt(dep)}\nПрибытие: {T.fmt_dt(arr)}\n"
                       f"Транспорт: {self.vehicle.get()}\nЦены (без наценки сервиса): {price_text}")
            question = "Сохранить изменения рейса?" if self.trip_id else "Опубликовать рейс?"
            if not confirm(self, f"{summary}\n\n{question}", "Проверьте данные рейса",
                           yes="Сохранить" if self.trip_id else "Опубликовать"):
                return
            S.save_trip(self.cid, data, self.trip_id)
        except (V.ValidationError, DbError) as exc:
            self.err.configure(text=str(exc))
            return
        self.result = True
        self.destroy()


VEHICLE_STATES = {"Все": None, "Активен": "Одобрена", "На проверке": "На рассмотрении",
                  "Не принят": "Отклонена"}
STATE_TEXT = {"Одобрена": "активен", "На рассмотрении": "на проверке у администратора",
              "Отклонена": "модель не принята — обратитесь к администратору"}


def vehicle_state(v):
    if v["status"] == "Одобрена" and v["in_use"]:
        return "активен, есть билеты"
    return STATE_TEXT[v["status"]]


class VehiclesPage(ctk.CTkFrame):
    def __init__(self, master, carrier_id):
        super().__init__(master, fg_color=T.BG)
        self.cid = carrier_id
        page_title(self, "Транспорт", "Ваш транспорт: модель, номер и схема классов мест").pack(
            anchor="w", padx=28, pady=(20, 10))
        bar = toolbar(self)
        self.text = search_entry(bar, "Поиск: марка, модель или номер", self.refresh)
        self.text.pack(side="left")
        self.state = segmented(bar, list(VEHICLE_STATES), command=lambda v: self.refresh())
        self.state.set("Все")
        self.state.pack(side="left", padx=12)
        danger_button(bar, "Удалить", self._delete, width=110).pack(side="right")
        secondary_button(bar, "Изменить", self._edit, width=110).pack(side="right", padx=6)
        primary_button(bar, "Добавить", self._add, width=120).pack(side="right")
        self.table = DataTable(self, [("Марка и модель", 260, "w"), ("Номер", 130, "w"), ("Мест", 70, "center"),
                                      ("Комфорт", 80, "center"), ("Бизнес", 80, "center"),
                                      ("Состояние", 290, "w"), ("Будущих рейсов", 120, "center")], height=14)
        self.table.pack(fill="both", expand=True, padx=28, pady=(0, 18))
        self.table.on_double(self._edit)
        self.refresh()

    def refresh(self):
        self.rows = {v["id"]: v for v in S.carrier_vehicles(self.cid, self.text.get().strip(),
                                                              VEHICLE_STATES[self.state.get()])}
        self.table.set_rows([((v["model"], v["reg_number"], v["seats_total"], v["comfort"], v["business"],
                               vehicle_state(v), v["future_trips"]), vid) for vid, v in self.rows.items()],
                            tag=lambda vid: {"На рассмотрении": "amber", "Отклонена": "red"}.get(
                                self.rows[vid]["status"]))

    def _add(self):
        if VehicleDialog(self, self.cid).show():
            toast(self, "Транспорт сохранён")
            self.refresh()

    def _edit(self):
        vid = self.table.selected()
        if vid is None:
            error(self, "Выберите транспорт в таблице")
            return
        if self.rows[vid]["in_use"]:
            error(self, S.VEHICLE_LOCKED + ".")
            return
        if VehicleDialog(self, self.cid, vid).show():
            toast(self, "Транспорт сохранён")
            self.refresh()

    def _delete(self):
        vid = self.table.selected()
        if vid is None:
            error(self, "Выберите транспорт в таблице")
            return
        if not confirm(self, f"Удалить «{self.rows[vid]['model']}, {self.rows[vid]['reg_number']}»?", yes="Удалить"):
            return
        try:
            S.delete_vehicle(self.cid, vid)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Транспорт удалён")
        self.refresh()


class LayoutEditor(ctk.CTkFrame):

    def __init__(self, parent, transport):
        super().__init__(parent, fg_color="transparent")
        self.per_row, self.aisle, self.letters = LAYOUTS.get(transport, (4, 2, None))
        self.total, self.special = 0, {}
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x")
        label(top, "Отмечать места как:", 12, "bold", color=T.MUTED).pack(side="left")
        self.brush = segmented(top, ["Комфорт", "Бизнес"])
        self.brush.set("Бизнес")
        self.brush.pack(side="left", padx=8)
        self.counts = label(top, "", 12, color=T.MUTED)
        self.counts.pack(side="right")
        holder = ctk.CTkFrame(self, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        holder.pack(fill="both", expand=True, pady=(6, 0))
        self.scale = ctk.ScalingTracker.get_widget_scaling(self)
        self.canvas = tk.Canvas(holder, bg=T.CARD, highlightthickness=0, height=int(330 * self.scale),
                                width=int(560 * self.scale))
        sb = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        sb.pack(side="right", fill="y", pady=8)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-int(e.delta / 120), "units"))

    def set_seats(self, total, special=None):
        self.total = total or 0
        self.special = {n: c for n, c in (special or {}).items() if n <= self.total and c != S.CL_ECONOMY}
        self._paint()

    def _geom(self, n):
        s = self.scale
        size, gap, aisle_w = 30 * s, 5 * s, 22 * s
        rows_per_line = 2
        row, pos = divmod(n - 1, self.per_row)
        line, part = divmod(row, rows_per_line)
        block_w = self.per_row * (size + gap) + aisle_w + 34 * s
        x = 36 * s + part * block_w + pos * (size + gap) + (aisle_w if pos >= self.aisle else 0)
        y = 10 * s + line * (size + gap)
        return x, y, size, row

    def _paint(self):
        c = self.canvas
        c.delete("all")
        s = self.scale
        bottom = 0
        for n in range(1, self.total + 1):
            x, y, size, row = self._geom(n)
            if (n - 1) % self.per_row == 0:
                c.create_text(x - 14 * s, y + size / 2, text=str(row + 1), fill=T.GREY, font=(T.FONT, -int(10 * s)))
            cls = self.special.get(n, S.CL_ECONOMY)
            bg, fg = T.CLASS_COLORS[cls]
            c.create_rectangle(x, y, x + size, y + size, fill=bg, outline=fg, width=1)
            name = f"{row + 1}{self.letters[(n - 1) % self.per_row]}" if self.letters else str(n)
            c.create_text(x + size / 2, y + size / 2, text=name, fill=fg, font=(T.FONT, -int(10 * s), "bold"))
            bottom = max(bottom, y + size)
        c.configure(scrollregion=(0, 0, 600 * s, bottom + 10 * s))
        comfort = sum(1 for v in self.special.values() if v == S.CL_COMFORT)
        biz = sum(1 for v in self.special.values() if v == S.CL_BUSINESS)
        self.counts.configure(text=f"Эконом: {self.total - comfort - biz} · Комфорт: {comfort} · Бизнес: {biz}")

    def _click(self, e):
        x, y = self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)
        for n in range(1, self.total + 1):
            sx, sy, size, _ = self._geom(n)
            if sx <= x <= sx + size and sy <= y <= sy + size:
                cls = S.CL_BUSINESS if self.brush.get() == "Бизнес" else S.CL_COMFORT
                if self.special.get(n) == cls:
                    del self.special[n]
                else:
                    self.special[n] = cls
                self._paint()
                return


class VehicleDialog(Modal):

    def __init__(self, parent, carrier_id, vehicle_id=None):
        super().__init__(parent, "Транспорт", width=1180)
        self.cid, self.vid = carrier_id, vehicle_id
        self.type_id = S.carrier_type(carrier_id)
        self.models = S.approved_models(self.type_id)
        self.makers = sorted({m["manufacturer"] for m in self.models})
        label(self.body, "Изменение транспорта" if vehicle_id else "Новый транспорт", 18, "bold").pack(anchor="w")
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="both", expand=True, pady=(8, 0))
        form = card(row)
        form.pack(side="left", fill="y")
        g = ctk.CTkFrame(form, fg_color="transparent")
        g.pack(fill="x", padx=16, pady=12)
        self.g = g
        cap = lambda text, r, c: label(g, text, 11, "bold", color=T.MUTED).grid(row=r, column=c, sticky="w",
                                                                              padx=(0, 12), pady=(4, 2))
        cap("Марка", 0, 0)
        cap("Модель", 0, 1)
        cap("Мест", 0, 2)
        self.maker = option_menu(g, self.makers or [""], width=170, command=lambda v: self._maker_changed())
        self.maker.grid(row=1, column=0, sticky="w", padx=(0, 12))
        self.model = option_menu(g, [""], width=230, command=lambda v: self._model_changed())
        self.model.grid(row=1, column=1, sticky="w", padx=(0, 12))
        self.seats_label = label(g, "—", 14, "bold")
        self.seats_label.grid(row=1, column=2, sticky="w")
        self.custom = ctk.CTkCheckBox(g, text="Моей модели нет в списке", command=self._toggle_custom,
                                      font=T.font(12), fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                                      border_color=T.GREY, checkbox_width=20, checkbox_height=20)
        self.custom.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.new_box = ctk.CTkFrame(g, fg_color=T.ACCENT_SOFT, corner_radius=10)
        nb = self.new_box
        for i, t in enumerate(("Производитель", "Модель", "Число мест")):
            label(nb, t, 11, "bold", color=T.MUTED).grid(row=0, column=i, sticky="w", padx=(10, 2), pady=(8, 2))
        self.new_maker = entry(nb, "например, Airbus", width=150, maxlen=40, allowed=MODEL)
        self.new_name = entry(nb, "например, A319", width=170, maxlen=60, allowed=MODEL)
        self.new_seats = entry(nb, "1–400", width=90, maxlen=3, allowed=DIGITS)
        for i, w in enumerate((self.new_maker, self.new_name, self.new_seats)):
            w.grid(row=1, column=i, sticky="w", padx=(10, 2))
        self.new_seats.bind("<KeyRelease>", lambda e: self._new_seats_changed())
        label(nb, "Данные модели проверит администратор сервиса. Рейсы на этом транспорте можно будет "
                  "создавать сразу после проверки — статус виден в списке транспорта.", 11, color=T.MUTED, wraplength=430, justify="left").grid(
            row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(4, 8))
        cap("Госномер или бортовой номер", 4, 0)
        self.reg = entry(g, "например, RA-89101", width=220, maxlen=15, allowed=REG, upper=True)
        self.reg.grid(row=5, column=0, columnspan=2, sticky="w")
        lay = card(row)
        lay.pack(side="left", fill="both", expand=True, padx=(10, 0))
        li = ctk.CTkFrame(lay, fg_color="transparent")
        li.pack(fill="both", expand=True, padx=16, pady=12)
        label(li, "Схема салона", 14, "bold").pack(anchor="w")
        label(li, "Отметьте места классов «Комфорт» и «Бизнес»; остальные места автоматически относятся к "
                  "классу «Эконом».", 11, color=T.MUTED, wraplength=560, justify="left").pack(anchor="w")
        self.layout = LayoutEditor(li, TYPE_NAMES.get(self.type_id))
        self.layout.pack(fill="both", expand=True, pady=(6, 0))
        self.err = label(self.body, "", 12, color=T.RED, wraplength=1100, justify="left")
        self.err.pack(anchor="w", pady=(8, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(6, 0))
        primary_button(btns, "Сохранить", self._save, width=150).pack(side="right")
        secondary_button(btns, "Отмена", self.destroy, width=100).pack(side="right", padx=8)
        self._fill()

    def _fill(self):
        if self.vid:
            v = S.vehicle_row(self.cid, self.vid)
            self.reg.insert(0, v["reg_number"])
            if v["status"] == "Одобрена":
                self.maker.set(v["manufacturer"])
                self._maker_changed(v["model_name"])
            else:
                self.custom.select()
                self._toggle_custom()
                self.new_maker.insert(0, v["manufacturer"])
                self.new_name.insert(0, v["model_name"])
                self.new_seats.insert(0, str(v["seats_total"]))
            self.layout.set_seats(v["seats_total"], S.vehicle_layout(self.vid))
        elif self.makers:
            self.maker.set(self.makers[0])
            self._maker_changed()
        else:
            self.custom.select()
            self._toggle_custom()

    def _models_of(self, maker):
        return {m["model_name"]: m for m in self.models if m["manufacturer"] == maker}

    def _maker_changed(self, model_name=None):
        names = list(self._models_of(self.maker.get()))
        self.model.configure(values=names or [""])
        self.model.set(model_name if model_name in names else (names[0] if names else ""))
        self._model_changed(keep=model_name is not None)

    def _model_changed(self, keep=False):
        m = self._models_of(self.maker.get()).get(self.model.get())
        self.seats_label.configure(text=str(m["seats_total"]) if m else "—")
        if m and not keep:
            self.layout.set_seats(m["seats_total"], self.layout.special)

    def _toggle_custom(self):
        if self.custom.get():
            self.new_box.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 0))
            for w in (self.maker, self.model):
                w.configure(state="disabled")
            self.seats_label.configure(text="—")
            self._new_seats_changed()
        else:
            self.new_box.grid_forget()
            for w in (self.maker, self.model):
                w.configure(state="normal")
            self._model_changed()

    def _new_seats_changed(self):
        try:
            n = int(self.new_seats.get())
        except ValueError:
            n = 0
        self.layout.set_seats(n if 1 <= n <= 400 else 0, self.layout.special)

    def _save(self):
        try:
            data = {"reg_number": V.reg_number(self.reg.get()), "seats": dict(self.layout.special)}
            if self.custom.get():
                data["new_model"] = {"manufacturer": V.model_text(self.new_maker.get(), "Производитель", 60),
                                     "model_name": V.model_text(self.new_name.get(), "Модель"),
                                     "seats_total": V.integer(self.new_seats.get(), "Число мест", 1, 400)}
            else:
                m = self._models_of(self.maker.get()).get(self.model.get())
                if m is None:
                    raise V.ValidationError("Выберите марку и модель из списка")
                data["model_id"] = m["id"]
            S.save_vehicle(self.cid, data, self.vid)
        except (V.ValidationError, DbError) as exc:
            self.err.configure(text=str(exc))
            return
        if self.custom.get():
            from widgets import info
            info(self, "Транспорт сохранён. Новую модель проверит администратор сервиса — после проверки "
                       "на этом транспорте можно будет создавать рейсы.", "Транспорт отправлен на проверку")
        self.result = True
        self.destroy()


MANIFEST_STATES = {"Все": None, "Ожидают посадки": "paid", "Прошли посадку": "boarded", "Не оплачено": "booked"}


class BoardingPage(ctk.CTkFrame):
    def __init__(self, master, carrier_id):
        super().__init__(master, fg_color=T.BG)
        self.cid = carrier_id
        self.trip = None
        page_title(self, "Посадочная ведомость", "Поиск рейса, список пассажиров и отметка посадки").pack(
            anchor="w", padx=28, pady=(20, 10))
        bar = toolbar(self, (0, 6))
        self.trip_text = search_entry(bar, "Поиск рейса: номер или город", self.refresh)
        self.trip_text.pack(side="left")
        attach_suggestions(self.trip_text, self._suggest, self._pick)
        label(bar, "с", 12, color=T.MUTED).pack(side="left", padx=(12, 4))
        self.d1 = DateEntry(bar, date.today() - timedelta(days=1), width=160, command=self.refresh)
        self.d1.pack(side="left")
        label(bar, "по", 12, color=T.MUTED).pack(side="left", padx=4)
        self.d2 = DateEntry(bar, date.today() + timedelta(days=7), width=160, command=self.refresh)
        self.d2.pack(side="left")
        self.trips_table = DataTable(self, [("Рейс", 80, "w"), ("Маршрут", 230, "w"), ("Транспорт", 220, "w"),
                                            ("Отправление", 130, "center"), ("Продано", 90, "center")], height=5)
        self.trips_table.pack(fill="x", padx=28)
        self.trips_table.tree.bind("<<TreeviewSelect>>", lambda e: self.load())
        info = card(self)
        info.pack(fill="x", padx=28, pady=(10, 6))
        self.summary = label(info, "Выберите рейс в списке", 13, "bold")
        self.summary.pack(side="left", padx=18, pady=10)
        self.bar = ctk.CTkProgressBar(info, width=240, height=12, progress_color=T.ACCENT, fg_color=T.LIGHT)
        self.bar.pack(side="right", padx=18)
        self.bar.set(0)
        bar2 = toolbar(self, (0, 6))
        self.text = search_entry(bar2, "Пассажир: ФИО, номер документа или место", self.load, width=320)
        self.text.pack(side="left")
        self.state = segmented(bar2, list(MANIFEST_STATES), command=lambda v: self.load())
        self.state.set("Все")
        self.state.pack(side="left", padx=10)
        self.cls = option_menu(bar2, ["Все классы"] + list(S.CLASS_NAMES.values()), width=140,
                               command=lambda v: self.load())
        self.cls.pack(side="left")
        primary_button(bar2, "Отметить посадку", self._board, width=170).pack(side="right")
        self.table = DataTable(self, [("Место", 70, "center"), ("Пассажир", 250, "w"), ("Документ", 170, "center"),
                                      ("Телефон", 150, "w"), ("Класс", 100, "w"), ("Статус", 130, "w")], height=9)
        self.table.pack(fill="both", expand=True, padx=28, pady=(0, 18))
        self.table.on_double(self._board)
        self.refresh()

    def _suggest(self, text):
        d1, d2 = self.d1.get(), self.d2.get()
        if not d1 or not d2:
            return []
        rows = [r for r in S.carrier_trip_names(self.cid, d1, d2) if not r["is_cancelled"]]
        return trip_suggestions(rows, text, exact=True)

    def _pick(self, value):
        self.trip_text.delete(0, "end")
        self.trip_text.insert(0, value[1])
        if value[0] == "trip":
            self.trip = value[2]
        self.refresh()

    def refresh(self):
        d1, d2 = self.d1.get(), self.d2.get()
        if not d1 or not d2:
            return
        rows = S.carrier_trips(self.cid, d1, d2, self.trip_text.get().strip(), state="all", limit=300)
        rows = [r for r in rows if not r["is_cancelled"]]
        self.trips = {r["id"]: r for r in rows}
        self.trips_table.set_rows([((r["trip_number"], r["route"], r["vehicle"], T.fmt_dt(r["departure_at"]),
                                     f"{r['sold']} / {r['seats_total']}"), r["id"]) for r in rows])
        if self.trip in self.trips:
            for iid, rid in self.trips_table._ids.items():
                if rid == self.trip:
                    self.trips_table.tree.selection_set(iid)
                    self.trips_table.tree.see(iid)
        self.load()

    def load(self):
        sel = self.trips_table.selected()
        self.trip = sel if sel is not None else self.trip
        r = self.trips.get(self.trip)
        if not r:
            self.table.set_rows([])
            self.summary.configure(text="Выберите рейс в списке")
            self.bar.set(0)
            return
        cls = next((k for k, v in S.CLASS_NAMES.items() if v == self.cls.get()), None)
        rows = S.manifest(self.cid, r["id"], self.text.get(), MANIFEST_STATES[self.state.get()], cls)
        everyone = S.manifest(self.cid, r["id"])
        boarded = sum(1 for m in everyone if m["status_id"] == S.ST_USED)
        self.summary.configure(text=f"Рейс {r['trip_number']}, {T.fmt_dt(r['departure_at'])} · пассажиров: "
                                    f"{len(everyone)} из {r['seats_total']} · прошли посадку: {boarded}"
                                    f" · показано: {len(rows)}")
        self.bar.set(boarded / len(everyone) if everyone else 0)
        st = {m["id"]: m["status_id"] for m in rows}
        kind = {"Паспорт РФ": "паспорт", "Свидетельство о рождении": "св-во"}
        self.table.set_rows([((m["seat_number"], m["full_name"],
                               f"{kind.get(m['doc_type'], '')} {TK.mask_doc(m['doc_number'])}", m["phone"] or "",
                               m["seat_class"], m["status"]), m["id"]) for m in rows],
                            tag=lambda bid: {S.ST_USED: "blue", S.ST_BOOKED: "amber"}.get(st[bid]))

    def _board(self):
        bid = self.table.selected()
        if bid is None:
            error(self, "Выберите пассажира в ведомости")
            return
        try:
            S.mark_boarded(self.cid, bid)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Посадка отмечена")
        self.load()
