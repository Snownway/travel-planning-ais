from datetime import date
from decimal import Decimal

import customtkinter as ctk

import pdf_export
import services as S
import theme as T
import validators as V
from carrier_view import search_entry
from db import DbError
from widgets import (add_months, attach_suggestions, run_async, DIGITS, BarChart, CityEntry, DataTable, DateEntry, FormDialog, Modal, StatTile, card, confirm,
                     danger_button, entry, error, label, option_menu, page_title, primary_button,
                     secondary_button, segmented, toast)


def toolbar(parent, pady=(0, 10)):
    bar = ctk.CTkFrame(parent, fg_color="transparent")
    bar.pack(fill="x", padx=28, pady=pady)
    return bar


def header(parent, title, subtitle):
    page_title(parent, title, subtitle).pack(anchor="w", padx=28, pady=(20, 10))


def found(parent):
    w = label(parent, "", 12, color=T.MUTED)
    w.pack(anchor="w", padx=30)
    return w


class DashboardPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=T.BG)
        header(self, "Обзор сервиса", "Ключевые показатели на сегодня")
        tiles = ctk.CTkFrame(self, fg_color="transparent")
        tiles.pack(fill="x", padx=24)
        self.t = [StatTile(tiles, "Активных пассажиров", color=T.BLUE),
                  StatTile(tiles, "Перевозчиков", color=T.ACCENT_BRIGHT),
                  StatTile(tiles, "Предстоящих рейсов", color=T.NAVY_3),
                  StatTile(tiles, "Выручка за месяц", color=T.ACCENT, note="оплаты − возвраты"),
                  StatTile(tiles, "Заявок на модели", color=T.AMBER, note="ждут рассмотрения")]
        for t in self.t:
            t.pack(side="left", fill="x", expand=True, padx=4)
        charts = ctk.CTkFrame(self, fg_color="transparent")
        charts.pack(fill="both", expand=True, padx=24, pady=14)
        self.c1 = BarChart(charts, height=300)
        self.c1.pack(side="left", fill="both", expand=True, padx=4)
        self.c2 = BarChart(charts, height=300)
        self.c2.pack(side="left", fill="both", expand=True, padx=4)
        self.refresh()

    def refresh(self):
        for c in (self.c1, self.c2):
            c.set("", [], empty="Загрузка…")
        run_async(self, S.dashboard_data, self._show)

    def _show(self, data):
        d = data["stats"]
        self.t[0].set(str(d["passengers"]))
        self.t[1].set(str(d["carriers"]))
        self.t[2].set(str(d["upcoming"]))
        self.t[3].set(T.money(d["month_income"]))
        self.t[4].set(str(d["model_requests"]))
        self.c1.set("Выручка по видам транспорта за месяц", [(r[0], r[3]) for r in data["income"]], T.money, "multi")
        self.c2.set("Топ направлений за 30 дней (бронирований)", [(r[0], r[1]) for r in data["routes"]], str,
                    T.NAVY_3)


MARKUPS = "Классы мест и наценки"


class DictionariesPage(ctk.CTkFrame):
    def __init__(self, master, admin_id):
        super().__init__(master, fg_color=T.BG)
        self.admin_id = admin_id
        header(self, "Справочники", "Нормативно-справочная информация и наценка сервиса по классам мест")
        bar = toolbar(self)
        self.dict_keys = {spec["title"]: key for key, spec in S.DICTIONARIES.items()}
        self.kind = segmented(bar, list(self.dict_keys) + [MARKUPS], command=lambda v: self.refresh())
        self.kind.set(next(iter(self.dict_keys)))
        self.kind.pack(side="left")
        self.search = search_entry(bar, "Поиск по названию", self.refresh, width=220)
        self.search.pack(side="left", padx=10)
        self.del_btn = danger_button(bar, "Удалить", self._delete, width=110)
        self.del_btn.pack(side="right")
        secondary_button(bar, "Изменить", self._edit, width=110).pack(side="right", padx=6)
        self.add_btn = primary_button(bar, "Добавить", self._add, width=120)
        self.add_btn.pack(side="right")
        self.note = label(self, "", 12, color=T.MUTED, wraplength=1100, justify="left")
        self.note.pack(anchor="w", padx=30)
        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=28, pady=(4, 18))
        self.table = None
        self.refresh()

    def _key(self):
        return self.dict_keys.get(self.kind.get())

    def refresh(self):
        if self.table:
            self.table.destroy()
        key = self._key()
        if key is None:
            self.note.configure(text="Наценка сервиса добавляется к цене перевозчика при публикации рейса. "
                                     "Изменение действует для рейсов, опубликованных после него: у опубликованных "
                                     "рейсов наценка зафиксирована.")
            self.table = DataTable(self.holder, [("Код", 60, "center"), ("Класс", 160, "w"),
                                                 ("Наценка, %", 120, "center"), ("Описание", 500, "w")], height=8)
            self.rows = {r["id"]: r for r in S.seat_classes()}
            self.table.set_rows([((r["id"], r["name"], f"{float(r['markup_pct']):g}", r["description"] or ""), rid)
                                 for rid, r in self.rows.items()])
            self.add_btn.configure(state="disabled")
            self.del_btn.configure(state="disabled")
        else:
            spec = S.DICTIONARIES[key]
            self.note.configure(text=(spec["fixed_reason"] + ": записи нельзя добавлять и удалять, "
                                       "названия не меняются, можно изменить описание.") if spec.get("fixed") else "")
            cols = [("Код", 60, "center")] + [(cap, 400 if f == "description" else 200, "w")
                                              for f, cap, _ in spec["fields"]]
            self.table = DataTable(self.holder, cols, height=14)
            self.rows = {r[0]: r for r in S.dict_rows(key, self.search.get().strip())}
            self.table.set_rows([(tuple(r), rid) for rid, r in self.rows.items()])
            self.add_btn.configure(state="disabled" if spec.get("fixed") else "normal")
            self.del_btn.configure(state="disabled" if spec.get("fixed") else "normal")
        self.table.pack(fill="both", expand=True)
        self.table.on_double(self._edit)

    def _form(self, title, initial, row_id=None):
        key = self._key()
        spec = S.DICTIONARIES[key]
        fields = [(f, cap, "readonly" if f in spec.get("readonly", ()) else "entry", None)
                  for f, cap, _ in spec["fields"]]

        def submit(v):
            clean = {f: V.text(v[f], cap, maxlen, required=f == "name")
                     for f, cap, maxlen in spec["fields"] if f not in spec.get("readonly", ())}
            S.dict_save(self.admin_id, key, clean, row_id)

        if FormDialog(self, title, fields, initial, submit, subtitle=spec["title"]).show():
            toast(self, "Справочник обновлён")
            self.refresh()

    def _add(self):
        self._form("Новая запись", {})

    def _edit(self):
        rid = self.table.selected()
        if rid is None:
            error(self, "Выберите запись в таблице")
            return
        if self._key() is None:
            r = self.rows[rid]

            def submit(v):
                S.set_markup(self.admin_id, rid, V.money(v["markup"], "Наценка", Decimal("0"), Decimal("100")))
            if FormDialog(self, "Наценка сервиса", [("markup", "Наценка, %", "entry", None)],
                          {"markup": f"{float(r['markup_pct']):g}"}, submit, subtitle=f"Класс «{r['name']}»").show():
                toast(self, "Наценка изменена")
                self.refresh()
            return
        spec = S.DICTIONARIES[self._key()]
        row = self.rows[rid]
        self._form("Изменение записи", {f: row[i + 1] for i, (f, _, _) in enumerate(spec["fields"])}, rid)

    def _delete(self):
        rid = self.table.selected()
        if rid is None:
            error(self, "Выберите запись в таблице")
            return
        if not confirm(self, f"Удалить «{self.rows[rid][1]}»?", yes="Удалить"):
            return
        try:
            S.dict_delete(self.admin_id, self._key(), rid)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Запись удалена")
        self.refresh()


MODEL_STATES = {"Все": None, "Заявки": "На рассмотрении", "Одобренные": "Одобрена", "Отклонённые": "Отклонена"}


class ModelsPage(ctk.CTkFrame):

    def __init__(self, master, admin_id):
        super().__init__(master, fg_color=T.BG)
        self.admin_id = admin_id
        header(self, "Модели транспорта", "Справочник марок и моделей; заявки перевозчиков на новые модели")
        bar = toolbar(self)
        self.search = search_entry(bar, "Поиск: марка или модель", self.refresh)
        self.search.pack(side="left")
        self.state = segmented(bar, list(MODEL_STATES), command=lambda v: self.refresh())
        self.state.set("Все")
        self.state.pack(side="left", padx=10)
        self.types = {"Все виды": None}
        self.types.update({t["name"]: t["id"] for t in S.transport_types()})
        self.type = option_menu(bar, list(self.types), width=170, command=lambda v: self.refresh())
        self.type.set("Все виды")
        self.type.pack(side="left")
        danger_button(bar, "Удалить", self._delete, width=100).pack(side="right")
        secondary_button(bar, "Рассмотреть / изменить", self._edit, width=200).pack(side="right", padx=6)
        primary_button(bar, "Добавить", self._add, width=110).pack(side="right")
        self.count = found(self)
        self.table = DataTable(self, [("Вид", 120, "w"), ("Марка", 150, "w"), ("Модель", 230, "w"),
                                      ("Мест", 70, "center"), ("Статус", 130, "w"), ("Заявитель", 200, "w"),
                                      ("Транспорта", 90, "center")], height=15)
        self.table.pack(fill="both", expand=True, padx=28, pady=(4, 18))
        self.table.on_double(self._edit)
        self.refresh()

    def refresh(self):
        self.rows = {m["id"]: m for m in S.all_models(self.search.get().strip(), self.types[self.type.get()],
                                                      MODEL_STATES[self.state.get()])}
        self.table.set_rows([((m["transport"], m["manufacturer"], m["model_name"], m["seats_total"], m["status"],
                               m["requested_by"] or "", m["vehicles"]), mid) for mid, m in self.rows.items()],
                            tag=lambda mid: {"На рассмотрении": "amber", "Отклонена": "muted"}.get(
                                self.rows[mid]["status"]))
        pending = sum(1 for m in self.rows.values() if m["status"] == "На рассмотрении")
        self.count.configure(text=f"Моделей: {len(self.rows)}" + (f" · заявок на рассмотрении: {pending}"
                                                                  if pending else ""))

    def _add(self):
        if ModelDialog(self, self.admin_id).show():
            toast(self, "Модель добавлена")
            self.refresh()

    def _edit(self):
        mid = self.table.selected()
        if mid is None:
            error(self, "Выберите модель в таблице")
            return
        if self.rows[mid]["in_use"]:
            error(self, "На рейсы транспорта этой модели оформлены билеты — изменить модель нельзя, пока "
                        "эти рейсы не выполнены или не отменены.")
            return
        if ModelDialog(self, self.admin_id, self.rows[mid]).show():
            toast(self, "Модель сохранена")
            self.refresh()

    def _delete(self):
        mid = self.table.selected()
        if mid is None:
            error(self, "Выберите модель в таблице")
            return
        if not confirm(self, f"Удалить модель «{self.rows[mid]['manufacturer']} {self.rows[mid]['model_name']}»?",
                       yes="Удалить"):
            return
        try:
            S.delete_model(self.admin_id, mid)
        except DbError as exc:
            error(self, str(exc))
            return
        self.refresh()


class ModelDialog(Modal):
    def __init__(self, parent, admin_id, model=None):
        super().__init__(parent, "Модель транспорта", width=520)
        self.admin_id, self.model = admin_id, model
        request = model is not None and model["status"] == "На рассмотрении"
        title = "Заявка на новую модель" if request else ("Изменение модели" if model else "Новая модель")
        label(self.body, title, 18, "bold").pack(anchor="w")
        if request:
            label(self.body, f"Заявитель: {model['requested_by']}. Проверьте и при необходимости исправьте данные, "
                             "затем одобрите или отклоните заявку.", 12, color=T.MUTED, wraplength=470,
                  justify="left").pack(anchor="w", pady=(0, 6))
        form = card(self.body)
        form.pack(fill="x", pady=(6, 0))
        g = ctk.CTkFrame(form, fg_color="transparent")
        g.pack(fill="x", padx=16, pady=12)
        self.types = {t["name"]: t["id"] for t in S.transport_types()}
        rows = [("Вид транспорта", "type"), ("Производитель (марка)", "maker"), ("Модель", "name"),
                ("Число мест", "seats"), ("Комментарий", "comment")]
        self.w = {}
        for r, (cap, key) in enumerate(rows):
            label(g, cap, 12, "bold", color=T.MUTED).grid(row=r, column=0, sticky="w", padx=(0, 12), pady=5)
            if key == "type":
                w = option_menu(g, list(self.types), width=260)
                w.set(model["transport"] if model else next(iter(self.types)))
                if model:
                    w.configure(state="disabled")
            else:
                w = (entry(g, width=260, maxlen=3, allowed=DIGITS) if key == "seats"
                     else entry(g, width=260, maxlen={"maker": 60, "name": 80}.get(key, 300)))
                value = {"maker": "manufacturer", "name": "model_name", "seats": "seats_total",
                         "comment": "review_comment"}[key]
                if model and model[value] is not None:
                    w.insert(0, str(model[value]))
            w.grid(row=r, column=1, sticky="w", pady=5)
            self.w[key] = w
        if model and model["vehicles"]:
            label(self.body, f"Модель используется: {model['vehicles']} ед. транспорта. При изменении числа мест "
                             "схемы салонов дополнятся местами эконом-класса или сократятся.", 11, color=T.MUTED,
                  wraplength=470, justify="left").pack(anchor="w", pady=(6, 0))
        self.err = label(self.body, "", 12, color=T.RED, wraplength=470, justify="left")
        self.err.pack(anchor="w", pady=(8, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(6, 0))
        if request:
            primary_button(btns, "Одобрить", lambda: self._save("Одобрена"), width=130).pack(side="right")
            danger_button(btns, "Отклонить", lambda: self._save("Отклонена"), width=120).pack(side="right", padx=8)
        else:
            primary_button(btns, "Сохранить", lambda: self._save(model["status"] if model else "Одобрена"),
                           width=130).pack(side="right")
        secondary_button(btns, "Отмена", self.destroy, width=100).pack(side="right", padx=(0, 8))

    def _save(self, status):
        try:
            data = {"transport_type_id": self.types[self.w["type"].get()],
                    "manufacturer": V.model_text(self.w["maker"].get(), "Производитель", 60),
                    "model_name": V.model_text(self.w["name"].get(), "Модель"),
                    "seats_total": V.integer(self.w["seats"].get(), "Число мест", 1, 400),
                    "review_comment": V.text(self.w["comment"].get(), "Комментарий", 300, required=False),
                    "status": status}
            S.save_model(self.admin_id, data, self.model["id"] if self.model else None)
        except (V.ValidationError, DbError) as exc:
            self.err.configure(text=str(exc))
            return
        self.result = True
        self.destroy()


class RoutesPage(ctk.CTkFrame):

    def __init__(self, master, admin_id):
        super().__init__(master, fg_color=T.BG)
        self.admin_id = admin_id
        header(self, "Маршруты", "Пары городов для каждого вида транспорта: перевозчик видит только маршруты "
                                 "своего вида транспорта; расстояние используется для проверки цен")
        bar = toolbar(self)
        self.search = search_entry(bar, "Поиск по городу", self.refresh)
        self.search.pack(side="left")
        self.picked = None
        self.all_routes = []
        attach_suggestions(self.search, self._suggest, self._pick_route)
        self.only_used = ctk.CTkSwitch(bar, text="Только с рейсами", progress_color=T.ACCENT, font=T.font(12),
                                       command=self.refresh)
        self.only_used.pack(side="left", padx=12)
        self.types = {"Все виды транспорта": None} | {t["name"]: t["id"] for t in S.transport_types()}
        self.type = option_menu(bar, list(self.types), width=190, command=lambda v: self.refresh())
        self.type.pack(side="left")
        danger_button(bar, "Удалить", self._delete, width=110).pack(side="right")
        secondary_button(bar, "Изменить", self._edit, width=110).pack(side="right", padx=6)
        primary_button(bar, "Добавить", self._add, width=120).pack(side="right")
        self.count = found(self)
        self.table = DataTable(self, [("Направление", 340, "w"), ("Вид транспорта", 170, "w"),
                                      ("Расстояние, км", 140, "center"), ("Рейсов", 100, "center")], height=16)
        self.table.pack(fill="both", expand=True, padx=28, pady=(4, 18))
        self.table.on_double(self._edit)
        self.refresh()

    def _suggest(self, text):
        norm = CityEntry._norm
        t = norm(text)
        found = [r for r in self.all_routes if t in norm(r["name"])]
        found.sort(key=lambda r: not norm(r["name"]).startswith(t))
        return [(f"{r['name']}   ·  {r['transport']}", r["id"]) for r in found]

    def _pick_route(self, rid):
        r = next(r for r in self.all_routes if r["id"] == rid)
        self.picked = rid
        self.search.delete(0, "end")
        self.search.insert(0, r["name"])
        self.refresh()

    def refresh(self):
        type_id = self.types.get(self.type.get())
        self.all_routes = S.routes("", type_id=type_id)
        text = self.search.get().strip()
        picked = next((r for r in self.all_routes if r["id"] == self.picked), None)
        if picked is not None and text == picked["name"]:
            rows = [picked]
        else:
            self.picked = None
            rows = S.routes(text, type_id=type_id)
        if self.only_used.get():
            rows = [r for r in rows if r["trips"]]
        self.rows = {r["id"]: r for r in rows}
        self.table.set_rows([((r["name"], r["transport"], r["distance_km"], r["trips"]), rid) for rid, r in self.rows.items()])
        self.count.configure(text=f"Маршрутов: {len(rows)}")

    def _form(self, title, initial, rid=None):
        cities = [(c["id"], c["name"], c["region"]) for c in S.cities()]
        types = [(t["id"], t["name"]) for t in S.transport_types()]
        fields = [("from_city_id", "Откуда", "city", cities), ("to_city_id", "Куда", "city", cities),
                  ("transport_type_id", "Вид транспорта", "combo", types),
                  ("distance_km", "Расстояние, км", "number", None)]

        def submit(v):
            if not v["from_city_id"] or not v["to_city_id"]:
                raise V.ValidationError("Выберите города из списка")
            S.save_route(self.admin_id, {"from_city_id": v["from_city_id"], "to_city_id": v["to_city_id"],
                          "transport_type_id": v["transport_type_id"],
                          "distance_km": V.integer(v["distance_km"], "Расстояние", 1, 20000)}, rid)

        if FormDialog(self, title, fields, initial, submit).show():
            toast(self, "Маршрут сохранён")
            self.refresh()

    def _add(self):
        self._form("Новый маршрут", {})

    def _edit(self):
        rid = self.table.selected()
        if rid is None:
            error(self, "Выберите маршрут")
            return
        r = self.rows[rid]
        if r["upcoming"]:
            error(self, f"По маршруту {r['name']} есть предстоящие рейсы ({r['upcoming']}) — изменить его нельзя. "
                        "Маршрут можно изменить, когда все его рейсы выполнены или отменены.")
            return
        self._form("Изменение маршрута", {k: r[k] for k in ("from_city_id", "to_city_id", "transport_type_id", "distance_km")}, rid)

    def _delete(self):
        rid = self.table.selected()
        if rid is None:
            error(self, "Выберите маршрут")
            return
        if not confirm(self, f"Удалить маршрут {self.rows[rid]['name']}?", yes="Удалить"):
            return
        try:
            S.delete_route(self.admin_id, rid)
        except DbError as exc:
            error(self, str(exc))
            return
        self.refresh()


def reset_password_dialog(parent, admin_id, role, uid, name):
    def submit(v):
        S.reset_password(admin_id, role, uid, v["password"], v["password2"])

    if FormDialog(parent, "Сброс пароля", [("password", "Новый пароль", "password", None),
                                          ("password2", "Повтор", "password", None)], {}, submit,
                  subtitle=name).show():
        toast(parent, "Пароль изменён")


class UsersPage(ctk.CTkFrame):

    def __init__(self, master, admin_id):
        super().__init__(master, fg_color=T.BG)
        self.admin_id = admin_id
        header(self, "Пользователи", "Перевозчики, пассажиры и сотрудники сервиса")
        bar = toolbar(self, (0, 6))
        self.kind = segmented(bar, ["Перевозчики", "Пассажиры", "Сотрудники"], command=lambda v: self._switch())
        self.kind.set("Перевозчики")
        self.kind.pack(side="left")
        self.search = search_entry(bar, "Поиск", self.refresh, width=280)
        self.search.pack(side="left", padx=10)
        self.filter_box = ctk.CTkFrame(bar, fg_color="transparent")
        self.filter_box.pack(side="left")
        self.actions = toolbar(self, (0, 6))
        self.count = found(self)
        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=28, pady=(4, 18))
        self.table = None
        self._switch()

    def _clear(self, frame):
        for w in frame.winfo_children():
            w.destroy()

    def _switch(self):
        self._clear(self.filter_box)
        self._clear(self.actions)
        kind = self.kind.get()
        A = self.actions
        if kind == "Перевозчики":
            self.search.configure(placeholder_text="Название, ИНН или логин")
            self.types = {"Все виды": None}
            self.types.update({t["name"]: t["id"] for t in S.transport_types()})
            self.flt = option_menu(self.filter_box, list(self.types), width=170, command=lambda v: self.refresh())
            self.flt.set("Все виды")
            primary_button(A, "Добавить", self._add_carrier, width=120).pack(side="left")
            secondary_button(A, "Изменить", self._edit_carrier, width=110).pack(side="left", padx=6)
            secondary_button(A, "Сбросить пароль", self._reset, width=160).pack(side="left")
            danger_button(A, "Деактивировать / вернуть", self._toggle_carrier, width=220).pack(side="right")
            cols = [("Название", 230, "w"), ("Вид", 130, "w"), ("ИНН", 120, "center"), ("Телефон", 150, "w"),
                    ("Email", 170, "w"), ("Логин", 100, "w"), ("Транспорт", 90, "center"), ("Статус", 100, "center")]
        elif kind == "Пассажиры":
            self.search.configure(placeholder_text="ФИО, логин, телефон или email")
            self.states = {"Все": "all", "Активные": "active", "Заблокированные": "blocked", "Удалённые": "deleted",
                           "Без данных профиля": "no_profile"}
            self.flt = option_menu(self.filter_box, list(self.states), width=190, command=lambda v: self.refresh())
            self.flt.set("Все")
            secondary_button(A, "Сбросить пароль", self._reset, width=150).pack(side="left")
            secondary_button(A, "Блокировка", lambda: self._flag("blocked"), width=120).pack(side="left", padx=6)
            danger_button(A, "Удалить / восстановить", lambda: self._flag("deleted"), width=200).pack(side="right")
            cols = [("ФИО", 240, "w"), ("Логин", 120, "w"), ("Телефон", 150, "w"), ("Email", 190, "w"),
                    ("Зарегистрирован", 130, "center"), ("Броней", 70, "center"), ("Статус", 120, "center")]
        else:
            self.search.configure(placeholder_text="ФИО или логин")
            self.roles = {"Все роли": None, "Администраторы": "Администратор", "Бухгалтеры": "Бухгалтер"}
            self.flt = option_menu(self.filter_box, list(self.roles), width=170, command=lambda v: self.refresh())
            self.flt.set("Все роли")
            primary_button(A, "Добавить сотрудника", self._add_employee, width=190).pack(side="left")
            secondary_button(A, "Изменить", self._edit_employee, width=110).pack(side="left", padx=6)
            secondary_button(A, "Сбросить пароль", self._reset, width=160).pack(side="left")
            danger_button(A, "Заблокировать / вернуть", self._toggle_employee, width=220).pack(side="right")
            label(A, "Учётные записи администраторов и бухгалтеров создаёт только администратор", 11,
                  color=T.MUTED).pack(side="left", padx=12)
            cols = [("ФИО", 260, "w"), ("Роль", 140, "w"), ("Логин", 120, "w"), ("Создан", 130, "center"),
                    ("Кем создан", 220, "w"), ("Статус", 110, "center")]
        self.flt.pack(side="left")
        if self.search.get():
            self.search.delete(0, "end")
        if self.table:
            self.table.destroy()
        self.table = DataTable(self.holder, cols, height=15)
        self.table.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        text = self.search.get().strip()[:100]
        kind = self.kind.get()
        if kind == "Перевозчики":
            self.rows = {c["id"]: c for c in S.all_carriers(text, self.types[self.flt.get()])}
            self.table.set_rows([((c["name"], c["transport"], c["inn"] or "", c["phone"] or "", c["email"] or "",
                                   c["login"], c["vehicles"], "удалён" if c["is_deleted"] else "активен"), cid)
                                 for cid, c in self.rows.items()],
                                tag=lambda cid: "muted" if self.rows[cid]["is_deleted"] else None)
            self.table.on_double(self._edit_carrier)
        elif kind == "Пассажиры":
            self.rows = {p["id"]: p for p in S.all_passengers(text, self.states[self.flt.get()])}

            def status(p):
                return "удалён" if p["is_deleted"] else ("заблокирован" if p["is_blocked"] else "активен")
            self.table.set_rows([((p["full_name"] or "— не заполнено —", p["login"], p["phone"] or "",
                                   p["email"] or "", T.fmt_date(p["registered_at"]), p["bookings"], status(p)), pid)
                                 for pid, p in self.rows.items()],
                                tag=lambda pid: {"удалён": "muted", "заблокирован": "red"}.get(status(self.rows[pid])))
        else:
            self.rows = {e["id"]: e for e in S.all_employees(text, self.roles[self.flt.get()])}
            self.table.set_rows([((e["full_name"], e["role"], e["login"], T.fmt_date(e["created_at"]),
                                   e["created_by"] or "", "активен" if e["is_active"] else "заблокирован"), eid)
                                 for eid, e in self.rows.items()],
                                tag=lambda eid: None if self.rows[eid]["is_active"] else "muted")
            self.table.on_double(self._edit_employee)
        self.count.configure(text=f"Найдено: {len(self.rows)}" + (" (показаны первые 1000)" if len(self.rows) >= 1000
                                                                  else ""))

    def _selected(self, what):
        rid = self.table.selected()
        if rid is None:
            error(self, f"Выберите {what} в таблице")
        return rid

    def _carrier_form(self, title, initial, cid=None):
        types = [(t["id"], t["name"]) for t in S.transport_types()]
        fields = [("name", "Название", "entry", None)]
        if cid is None:
            fields.append(("transport_type_id", "Вид перевозок", "combo", types))
        fields += [("inn", "ИНН", "entry", None), ("phone", "Телефон", "entry", None),
                   ("email", "Email", "entry", None)]
        if cid is None:
            fields += [("login", "Логин", "entry", None), ("password", "Пароль", "password", None)]

        def submit(v):
            data = {"name": V.text(v["name"], "Название", 150), "transport_type_id": v.get("transport_type_id"),
                    "inn": V.inn(v["inn"]), "phone": V.phone(v["phone"]), "email": V.email(v["email"])}
            if cid is None:
                data["login"], data["password"] = v["login"], v["password"]
            S.save_carrier(self.admin_id, data, cid)

        if FormDialog(self, title, fields, initial, submit).show():
            toast(self, "Перевозчик сохранён")
            self.refresh()

    def _add_carrier(self):
        self._carrier_form("Новый перевозчик", {})

    def _edit_carrier(self):
        cid = self._selected("перевозчика")
        if cid is not None:
            c = self.rows[cid]
            self._carrier_form("Изменение перевозчика", {k: c[k] for k in ("name", "inn", "phone", "email")}, cid)

    def _toggle_carrier(self):
        cid = self._selected("перевозчика")
        if cid is None:
            return
        c = self.rows[cid]
        action = "вернуть в работу" if c["is_deleted"] else "деактивировать (история рейсов сохранится)"
        if not confirm(self, f"{c['name']}: {action}?"):
            return
        try:
            S.set_carrier_deleted(self.admin_id, cid, not c["is_deleted"])
        except DbError as exc:
            error(self, str(exc))
            return
        self.refresh()

    def _flag(self, flag):
        pid = self._selected("пассажира")
        if pid is None:
            return
        p = self.rows[pid]
        current = p["is_deleted"] if flag == "deleted" else p["is_blocked"]
        verb = {("blocked", False): "заблокировать", ("blocked", True): "разблокировать",
                ("deleted", False): "удалить (история поездок сохранится)",
                ("deleted", True): "восстановить"}[(flag, current)]
        note = " Активные бронирования будут отменены." if not current else ""
        if not confirm(self, f"{p['full_name'] or p['login']}: {verb}?{note}"):
            return
        try:
            S.set_passenger_flag(self.admin_id, pid, flag, not current)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Готово")
        self.refresh()

    def _employee_form(self, title, initial, eid=None):
        roles = [("Администратор", "Администратор"), ("Бухгалтер", "Бухгалтер")]
        fields = [("full_name", "ФИО", "entry", None), ("role", "Роль", "combo", roles)]
        if eid is None:
            fields += [("login", "Логин", "entry", None), ("password", "Пароль", "password", None)]

        def submit(v):
            data = {"full_name": v["full_name"], "role": v["role"]}
            if eid is None:
                data["login"], data["password"] = v["login"], v["password"]
            S.save_employee(self.admin_id, data, eid)

        if FormDialog(self, title, fields, initial, submit).show():
            toast(self, "Сотрудник сохранён")
            self.refresh()

    def _add_employee(self):
        self._employee_form("Новый сотрудник", {"role": "Бухгалтер"})

    def _edit_employee(self):
        eid = self._selected("сотрудника")
        if eid is not None:
            e = self.rows[eid]
            self._employee_form("Изменение сотрудника", {"full_name": e["full_name"], "role": e["role"]}, eid)

    def _toggle_employee(self):
        eid = self._selected("сотрудника")
        if eid is None:
            return
        e = self.rows[eid]
        if not confirm(self, f"{e['full_name']}: {'вернуть доступ' if not e['is_active'] else 'заблокировать'}?"):
            return
        try:
            S.set_employee_active(self.admin_id, eid, not e["is_active"])
        except DbError as exc:
            error(self, str(exc))
            return
        self.refresh()

    def _reset(self):
        kind = self.kind.get()
        uid = self._selected({"Перевозчики": "перевозчика", "Пассажиры": "пассажира"}.get(kind, "сотрудника"))
        if uid is None:
            return
        r = self.rows[uid]
        role = {"Перевозчики": S.ROLE_CARRIER, "Пассажиры": S.ROLE_PASSENGER}.get(kind, S.ROLE_ADMIN)
        reset_password_dialog(self, self.admin_id, role, uid, r.get("name") or r.get("full_name") or r.get("login"))


class BookingsPage(ctk.CTkFrame):
    def __init__(self, master, admin_id):
        super().__init__(master, fg_color=T.BG)
        self.admin_id = admin_id
        header(self, "Бронирования", "Все заказы пассажиров; отмена с фиксацией администратора")
        bar = toolbar(self, (0, 6))
        self.search = search_entry(bar, "Логин, пассажир, направление или рейс", self.refresh, width=300)
        self.search.pack(side="left")
        self.statuses = {"Все статусы": None}
        self.statuses.update({s["name"]: s["id"] for s in S.statuses()})
        self.status = option_menu(bar, list(self.statuses), width=160, command=lambda v: self.refresh())
        self.status.set("Все статусы")
        self.status.pack(side="left", padx=8)
        self.types = {"Любой транспорт": None}
        self.types.update({t["name"]: t["id"] for t in S.transport_types()})
        self.type = option_menu(bar, list(self.types), width=170, command=lambda v: self.refresh())
        self.type.set("Любой транспорт")
        self.type.pack(side="left")
        danger_button(bar, "Отменить бронирование", self._cancel, width=200).pack(side="right")
        bar2 = toolbar(self, (0, 6))
        label(bar2, "Отправление с", 12, color=T.MUTED).pack(side="left")
        self.d1 = DateEntry(bar2, None, width=160, command=self.refresh)
        self.d1.pack(side="left", padx=6)
        label(bar2, "по", 12, color=T.MUTED).pack(side="left")
        self.d2 = DateEntry(bar2, None, width=160, command=self.refresh)
        self.d2.pack(side="left", padx=6)
        secondary_button(bar2, "Сбросить даты", self._clear_dates, width=140).pack(side="left", padx=6)
        self.sorts = {"Сначала новые": "new", "По отправлению": "departure", "По цене": "price"}
        self.sort = option_menu(bar2, list(self.sorts), width=170, command=lambda v: self.refresh())
        self.sort.set("Сначала новые")
        self.sort.pack(side="right")
        label(bar2, "Сортировка:", 12, color=T.MUTED).pack(side="right", padx=6)
        self.count = found(self)
        self.table = DataTable(self, [("№", 60, "center"), ("Оформлено", 120, "center"), ("Покупатель", 110, "w"),
                                      ("Пассажир", 180, "w"), ("Направление", 180, "w"), ("Рейс", 70, "center"),
                                      ("Отправление", 120, "center"), ("Место", 55, "center"), ("Класс", 80, "w"),
                                      ("Цена, ₽", 90, "e"), ("Статус", 120, "w")], height=14)
        self.table.pack(fill="both", expand=True, padx=28, pady=(4, 18))
        self.refresh()

    def _clear_dates(self):
        self.d1.set(None)
        self.d2.set(None)
        self.refresh()

    def refresh(self):
        rows = S.all_bookings(self.statuses[self.status.get()], self.search.get().strip()[:100],
                              self.sorts[self.sort.get()], self.types[self.type.get()], self.d1.get(), self.d2.get())
        st = {r["id"]: r["status_id"] for r in rows}
        self.table.set_rows([((r["id"], T.fmt_dt(r["created_at"]), r["login"], r["traveler"],
                               r["route_name_at_moment"], r["trip_number"], T.fmt_dt(r["departure_at"]),
                               r["seat_number"], r["seat_class"], T.money2(r["price_at_moment"]),
                               r["status"] + (" (админ)" if r["cancelled_by"] else "")), r["id"]) for r in rows],
                            tag=lambda bid: {1: "amber", 2: "green", 3: "blue", 4: "muted", 5: "red"}[st[bid]])
        self.count.configure(text=f"Показано: {len(rows)}" + (" (первые 500)" if len(rows) >= 500 else ""))

    def _cancel(self):
        bid = self.table.selected()
        if bid is None:
            error(self, "Выберите бронирование")
            return
        if not confirm(self, f"Отменить бронирование № {bid}? Если билет оплачен, будет оформлен возврат.",
                       yes="Отменить бронь", no="Назад"):
            return
        try:
            S.cancel_booking(bid, employee_id=self.admin_id)
        except DbError as exc:
            error(self, str(exc))
            return
        toast(self, "Бронирование отменено", T.AMBER)
        self.refresh()


REPORT_TABS = {"income": "По видам транспорта", "carriers": "Расчёты с перевозчиками", "daily": "По дням",
               "refunds": "Возвраты", "classes": "По классам мест", "expected": "Предстоящие рейсы",
               "statuses": "По статусам", "routes": "Направления", "load": "Загрузка рейсов"}
WIDTHS = {"income": [170, 90, 80, 130, 130, 130], "carriers": [200, 120, 90, 80, 120, 130, 130],
          "daily": [100, 70, 120, 80, 120, 130], "refunds": [60, 120, 180, 170, 70, 90, 70, 170],
          "classes": [150, 90, 80, 140, 150], "expected": [190, 110, 60, 80, 130, 140, 90, 130],
          "statuses": [190, 130, 160], "routes": [230, 120, 130], "load": [70, 180, 130, 60, 70, 90]}
FUTURE_MONTHS = 3


class ReportsPage(ctk.CTkFrame):

    HINT = "Выберите период и нажмите «Сформировать»"

    def __init__(self, master, user_name, role, keys=None, title="Отчёты", period_link=None, future=False,
                 subtitle="Данные за выбранный период с выгрузкой в PDF"):
        super().__init__(master, fg_color=T.BG)
        self.user_name, self.role, self.future = user_name, role, future
        self.keys = keys or [k for k in S.reports_for(role) if not S.REPORTS[k].get("future")]
        self.busy = False
        self.results = {}
        self.table_key = None
        if future:
            self.first_day = None
        else:
            try:
                self.first_day = S.report_period()
            except DbError:
                self.first_day = None
        header(self, title, subtitle)
        self.kinds = {REPORT_TABS[k]: k for k in self.keys}
        tabs = toolbar(self, (0, 6)) if len(self.kinds) > 1 else self
        self.kind = segmented(tabs, list(self.kinds), command=lambda v: self.reset_view())
        self.kind.set(next(iter(self.kinds)))
        if len(self.kinds) > 1:
            self.kind.pack(side="left")
        bar = toolbar(self)
        label(bar, "Отправление с" if future else "Период с", 12, color=T.MUTED).pack(side="left", padx=(0, 4))
        low, high = self._limits()
        self.d1 = DateEntry(bar, None, width=160, min_date=low, max_date=high,
                            max_year=date.today().year + 1)
        self.d1.pack(side="left")
        label(bar, "по", 12, color=T.MUTED).pack(side="left", padx=4)
        self.d2 = DateEntry(bar, None, width=160, min_date=low, max_date=high,
                            max_year=date.today().year + 1)
        self.d2.pack(side="left")
        if future:
            self.d1.set(date.today())
            self.d2.set(add_months(date.today(), FUTURE_MONTHS))
        elif period_link is not None:
            period_link.add(self.d1, self.d2, (self.first_day, date.today()) if self.first_day else None)
        elif self.first_day:
            self.d1.set(self.first_day)
            self.d2.set(date.today())
        self.build_btn = secondary_button(bar, "Сформировать", self.build, width=140)
        self.build_btn.pack(side="left", padx=8)
        if future:
            label(bar, f"не дальше чем на {FUTURE_MONTHS} месяца вперёд", 11, color=T.MUTED).pack(side="left", padx=4)
        elif self.first_day:
            label(bar, f"данные есть с {T.fmt_date(self.first_day)}", 11, color=T.MUTED).pack(side="left", padx=4)
        self.pdf_btn = primary_button(bar, "Экспорт в PDF", self._pdf, width=150)
        self.pdf_btn.pack(side="right")
        note_box = ctk.CTkFrame(self, fg_color=T.ACCENT_SOFT, corner_radius=10)
        note_box.pack(fill="x", padx=28, pady=(0, 8))
        self.note = label(note_box, "", 12, color=T.TEXT, wraplength=1150, justify="left", anchor="w")
        self.note.pack(fill="x", padx=14, pady=8)
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=28, pady=(0, 18))
        self.left = ctk.CTkFrame(body, fg_color="transparent")
        self.left.pack(side="left", fill="both", expand=True)
        self.total = label(self.left, "", 14, "bold", wraplength=700, justify="left")
        self.total.pack(anchor="w", pady=(0, 6))
        self.pager = ctk.CTkFrame(self.left, fg_color="transparent")
        self.pager.pack(side="bottom", fill="x", pady=(8, 0))
        self.table_box = ctk.CTkFrame(self.left, fg_color="transparent")
        self.table_box.pack(fill="both", expand=True)
        self.table = None
        self.chart = BarChart(body, height=380)
        self.chart.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.reset_view()

    def _key(self):
        return self.kinds[self.kind.get()]

    def _limits(self):
        if self.future:
            return date.today, lambda: add_months(date.today(), FUTURE_MONTHS)
        return (lambda: self.first_day), date.today

    def _table_for(self, key, sample=None):
        if self.table is not None and self.table_key == key and sample is None:
            return
        spec = S.REPORTS[key]
        if self.table:
            self.table.destroy()
        cols = [(c, w, "w" if isinstance(sample[i] if sample else "", str) else "center")
                for i, (c, w) in enumerate(zip(spec["columns"], WIDTHS[key]))]
        self.table = DataTable(self.table_box, cols, height=16)
        self.table.pack(fill="both", expand=True)
        self.table_key = key

    def reset_view(self):
        key = self._key()
        note = S.REPORTS[key]["note"]
        self.note.configure(text="Что считается: " + note[:1].lower() + note[1:])
        res = self.results.get(key)
        if res is not None:
            self._render(key, res)
            return
        self.table_key = None
        self._table_for(key)
        self._draw_pager(None)
        self.total.configure(text=self.HINT)
        self.chart.set(S.REPORTS[key]["title"], [], empty="Диаграмма появится после формирования отчёта")

    def _set_busy(self, busy):
        self.busy = busy
        self.build_btn.configure(state="disabled" if busy else "normal",
                                 text="Формируется…" if busy else "Сформировать")
        self.pdf_btn.configure(state="disabled" if busy else "normal")

    @staticmethod
    def _format(rows):
        out = []
        for r in rows:
            vals = []
            for v in r:
                if hasattr(v, "hour"):
                    vals.append(T.fmt_dt(v))
                elif hasattr(v, "strftime"):
                    vals.append(T.fmt_date(v))
                elif isinstance(v, float) or v.__class__.__name__ == "Decimal":
                    vals.append(T.money2(v))
                else:
                    vals.append(v)
            out.append(vals)
        return out

    def build(self):
        if self.busy:
            return
        d1, d2 = self.d1.get(), self.d2.get()
        for field, value in ((self.d1, d1), (self.d2, d2)):
            field.entry.configure(border_color=T.BORDER if value else T.RED)
        if not d1 or not d2:
            low, high = (f() for f in self._limits())
            limits = f" (с {T.fmt_date(low)} по {T.fmt_date(high)})" if low else ""
            self.total.configure(text="Укажите период в календаре" + limits)
            return
        if d1 > d2:
            self.d1.entry.configure(border_color=T.RED)
            self.total.configure(text="Дата начала периода позже даты окончания")
            return
        key = self._key()
        self._set_busy(True)
        self.total.configure(text="Отчёт формируется…")
        run_async(self, lambda: S.report_data(key, d1, d2, self.role),
                  lambda data: self._built(key, d1, d2, data), self._failed)

    def _failed(self, exc):
        self._set_busy(False)
        res = self.results.get(self._key())
        self.total.configure(text=res["total_text"] if res else self.HINT)
        error(self, str(exc) if isinstance(exc, DbError) else "Не удалось сформировать отчёт. Повторите попытку.")

    def _built(self, key, d1, d2, data):
        self._set_busy(False)
        t, rows = data["totals"], data["rows"]
        money = T.money
        if key == "income":
            text = (f"Выручка {money(t['income'])} = перевозчикам {money(t['carrier_share'])} + наценка сервиса "
                    f"{money(t['service_share'])}\nОплачено билетов: {t['tickets']}, возвратов: {t['refunds']}")
            chart = ("Выручка по видам транспорта", [(r[0], r[3]) for r in rows], money, "multi")
        elif key == "carriers":
            text = (f"К перечислению перевозчикам {money(t['carrier_share'])} · наценка сервиса "
                    f"{money(t['service_share'])} · выручка {money(t['income'])}\nПеревозчиков: {t['n']}, "
                    f"оплачено билетов: {t['tickets']}, возвратов: {t['refunds']}")
            chart = ("К перечислению перевозчикам", [(r[0], r[5]) for r in rows], money, T.BLUE)
        elif key == "daily":
            text = (f"Поступило {money(t['paid'])} ({t['payments']} оплат) − возвращено {money(t['refunded'])} "
                    f"({t['refunds']} возвратов) = выручка {money(t['net'])}")
            chart = ("Итог по дням (последние 10)", [(T.fmt_date(r[0]), r[1]) for r in data["chart"]], money,
                     T.ACCENT)
        elif key == "refunds":
            text = f"Возвращено пассажирам: {money(t['amount'])} ({t['n']} возвратов)"
            chart = ("Сумма возвратов по причинам", [(r[0], r[1]) for r in data["chart"]], money, "multi")
        elif key == "classes":
            text = (f"Выручка {money(t['income'])}, в том числе наценка сервиса {money(t['service_share'])}"
                    f"\nОплачено билетов: {t['tickets']}, возвратов: {t['refunds']}")
            chart = ("Выручка по классам мест", [(r[0], r[3]) for r in rows], money, "multi")
        elif key == "expected":
            text = (f"Получено авансом {money(t['paid_amount'])} за {t['paid_tickets']} билетов "
                    f"(перевозчикам после рейсов {money(t['carrier_share'])}) · может поступить "
                    f"{money(t['booked_amount'])} по {t['booked_tickets']} броням без оплаты"
                    f"\nРейсов: {t['trips']}, перевозчиков: {t['n']}")
            chart = ("Получено авансом по перевозчикам", [(r[0], r[4]) for r in rows], money, T.ACCENT)
        elif key == "statuses":
            text = f"Бронирований за период: {t['bookings']} на сумму {money(t['amount'])}"
            chart = ("Бронирования по статусам", [(r[0], r[1]) for r in rows], str, "multi")
        elif key == "routes":
            text = f"Направлений: {t['n']}, бронирований: {t['bookings']}"
            chart = ("Топ-10 направлений по числу бронирований", [(r[0], r[1]) for r in rows[:10]], str, T.NAVY_3)
        else:
            text = f"Рейсов: {t['n']}, средняя загрузка {float(t['avg_load']):.1f} %"
            chart = ("Средняя загрузка по перевозчикам, %", [(r[0], r[1]) for r in data["chart"]],
                     lambda v: f"{float(v):.1f} %", T.ACCENT)
        text += f"\n{'Отправление' if key == 'expected' else 'Период'}: {T.fmt_date(d1)} — {T.fmt_date(d2)}"
        self.results[key] = {"d1": d1, "d2": d2, "n": t["n"], "pages": data["pages"], "page": 0,
                             "cache": {0: self._format(rows)}, "raw0": rows, "total_text": text, "chart": chart}
        if self._key() == key:
            self.table_key = None
            self._render(key, self.results[key])

    def _render(self, key, res):
        page = res["page"]
        sample = res["raw0"][0] if res["raw0"] else None
        self._table_for(key, sample if self.table_key != key else None)
        rows = res["cache"].get(page, [])
        first = page * S.PAGE_SIZE
        self.table.set_rows([(tuple(v), first + i) for i, v in enumerate(rows)])
        self.total.configure(text=res["total_text"])
        self.chart.set(*res["chart"])
        self._draw_pager(res)
        self._prefetch(key, res, page + 1)

    def _draw_pager(self, res):
        for w in self.pager.winfo_children():
            w.destroy()
        if not res or res["pages"] <= 1:
            if res:
                label(self.pager, f"Строк: {res['n']}", 12, color=T.MUTED).pack(side="left")
            return
        page, pages = res["page"], res["pages"]
        first = page * S.PAGE_SIZE + 1
        last = min(res["n"], first + S.PAGE_SIZE - 1)
        label(self.pager, f"Строки {first}–{last} из {res['n']}", 12, color=T.MUTED).pack(side="left")

        def btn(text, target, current=False, enabled=True):
            b = ctk.CTkButton(self.pager, text=text, width=34 if len(text) < 4 else 44, height=30, corner_radius=8,
                              fg_color=T.ACCENT if current else T.CARD, hover_color=T.ACCENT_LIGHT,
                              text_color="white" if current else T.TEXT, border_width=0 if current else 1,
                              border_color=T.BORDER, font=T.font(12, "bold" if current else "normal"),
                              text_color_disabled=T.BORDER, state="normal" if enabled else "disabled",
                              command=lambda: self._go(target))
            b.pack(side="right", padx=2)

        shown = sorted({0, pages - 1, *range(max(0, page - 2), min(pages, page + 3))})
        items, prev = [], None
        for p in shown:
            if prev is not None and p - prev > 1:
                items.append(None)
            items.append(p)
            prev = p
        btn("›", page + 1, enabled=page < pages - 1)
        for p in reversed(items):
            if p is None:
                label(self.pager, "…", 12, color=T.MUTED).pack(side="right", padx=2)
            else:
                btn(str(p + 1), p, current=p == page)
        btn("‹", page - 1, enabled=page > 0)

    def _go(self, page):
        key = self._key()
        res = self.results.get(key)
        if res is None or not 0 <= page < res["pages"] or page == res["page"]:
            return
        res["page"] = page
        if page in res["cache"]:
            self._render(key, res)
            return
        self.total.configure(text=res["total_text"] + "\nЗагрузка страницы…")
        self._fetch(key, res, page, show=True)

    def _fetch(self, key, res, page, show):
        if page in res.setdefault("loading", set()):
            return
        res["loading"].add(page)

        def done(rows):
            res["loading"].discard(page)
            res["cache"][page] = self._format(rows)
            if show and self.results.get(key) is res and self._key() == key and res["page"] == page:
                self._render(key, res)

        def failed(exc):
            res["loading"].discard(page)
            if show:
                self.total.configure(text=res["total_text"])
                error(self, str(exc) if isinstance(exc, DbError) else "Не удалось загрузить страницу.")

        run_async(self, lambda: S.report_page_rows(key, res["d1"], res["d2"], page, self.role), done, failed)

    def _prefetch(self, key, res, page):
        if 0 <= page < res["pages"] and page not in res["cache"]:
            self._fetch(key, res, page, show=False)

    def _pdf(self):
        if self.busy:
            return
        key = self._key()
        res = self.results.get(key)
        if res is None:
            error(self, "Сначала выберите период и нажмите «Сформировать»")
            return
        from tkinter import filedialog
        spec = S.REPORTS[key]
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf",
                                            initialfile=f"Отчёт_{REPORT_TABS[key]}_{date.today():%d.%m.%Y}.pdf",
                                            filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        chart_data = list(res["chart"][1][:10])
        d1, d2, role, total_text, n = res["d1"], res["d2"], self.role, res["total_text"], res["n"]
        self.pdf_done_rows = 0

        def progress(count):
            self.pdf_done_rows = count

        def work():
            with S.report_stream(key, d1, d2, role) as rows:
                return pdf_export.report_pdf_stream(path, spec["title"], spec["columns"],
                                                    (self._format([r])[0] for r in rows), d1, d2, total_text,
                                                    self.user_name, chart_data, progress, WIDTHS[key])

        self._set_busy(True)
        self._pdf_progress(n)
        run_async(self, work, self._pdf_done, self._pdf_failed)

    def _pdf_progress(self, n):
        if not self.busy:
            return
        self.pdf_btn.configure(text=f"PDF: {self.pdf_done_rows} из {n}")
        self.after(300, lambda: self._pdf_progress(n))

    def _pdf_done(self, count):
        self._set_busy(False)
        self.pdf_btn.configure(text="Экспорт в PDF")
        toast(self, f"PDF сохранён: {count} строк")

    def _pdf_failed(self, exc):
        self._set_busy(False)
        self.pdf_btn.configure(text="Экспорт в PDF")
        if isinstance(exc, OSError):
            error(self, "Не удалось сохранить файл. Возможно, он открыт в другой программе или в эту папку "
                        "нельзя записывать — закройте файл или выберите другую папку.")
        elif isinstance(exc, DbError):
            error(self, str(exc))
        else:
            error(self, "Не удалось создать PDF. Повторите попытку.")
