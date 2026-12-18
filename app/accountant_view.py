from datetime import date

import customtkinter as ctk

import services as S
import theme as T
from admin_view import ReportsPage, header, toolbar
from db import DbError
from widgets import BarChart, DateEntry, StatTile, error, label, run_async, secondary_button

HOW_IT_WORKS = ("Как считается: оплата учитывается в день, когда пассажир заплатил, возврат — в день, когда "
                "деньги вернули. Брони без оплаты в выручку не входят. Отчёт за прошедший период не меняется, "
                "если билет вернут позже: возврат попадёт в период возврата.")


def section(parent, title, hint=""):
    box = ctk.CTkFrame(parent, fg_color="transparent")
    box.pack(fill="x", padx=4, pady=(12, 4))
    label(box, title, 15, "bold").pack(side="left")
    if hint:
        label(box, hint, 12, color=T.MUTED).pack(side="left", padx=10)


def tiles_row(parent):
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x")
    return row


def sign_label(parent, text):
    label(parent, text, 26, "bold", color=T.MUTED).pack(side="left", padx=2)


class SummaryPage(ctk.CTkFrame):

    def __init__(self, master, period_link=None):
        super().__init__(master, fg_color=T.BG)
        self.busy = False
        try:
            self.first_day = S.report_period()
        except DbError:
            self.first_day = None
        header(self, "Обзор", "Выручка сервиса за период и деньги за предстоящие рейсы")
        bar = toolbar(self)
        label(bar, "Период с", 12, color=T.MUTED).pack(side="left", padx=(0, 4))
        self.d1 = DateEntry(bar, None, width=160, min_date=lambda: self.first_day, max_date=date.today)
        self.d1.pack(side="left")
        label(bar, "по", 12, color=T.MUTED).pack(side="left", padx=4)
        self.d2 = DateEntry(bar, None, width=160, min_date=lambda: self.first_day, max_date=date.today)
        self.d2.pack(side="left")
        if period_link is not None:
            period_link.add(self.d1, self.d2, (self.first_day, date.today()) if self.first_day else None)
        self.btn = secondary_button(bar, "Сформировать", self.build, width=140)
        self.btn.pack(side="left", padx=8)
        self.since = f"данные есть с {T.fmt_date(self.first_day)}" if self.first_day else ""
        self.hint = label(bar, (self.since + " · " if self.since else "") + "нажмите «Сформировать»", 12,
                          color=T.MUTED)
        self.hint.pack(side="left", padx=4)

        how = ctk.CTkFrame(self, fg_color=T.ACCENT_SOFT, corner_radius=10)
        how.pack(fill="x", padx=28, pady=(0, 4))
        label(how, HOW_IT_WORKS, 12, wraplength=1150, justify="left", anchor="w").pack(fill="x", padx=14, pady=8)

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(0, 10))

        section(body, "1. Деньги за период")
        row = tiles_row(body)
        self.t_paid = StatTile(row, "Поступило оплат", color=T.ACCENT)
        self.t_refunded = StatTile(row, "Возвращено пассажирам", color=T.RED)
        self.t_net = StatTile(row, "Выручка за период", color=T.NAVY_3)
        for tile, sign in ((self.t_paid, "−"), (self.t_refunded, "="), (self.t_net, None)):
            tile.pack(side="left", fill="x", expand=True, padx=4)
            if sign:
                sign_label(row, sign)

        section(body, "2. Из чего состоит выручка")
        row = tiles_row(body)
        self.t_carriers = StatTile(row, "К перечислению перевозчикам", color=T.BLUE)
        self.t_service = StatTile(row, "Наценка сервиса", color=T.ACCENT_BRIGHT)
        self.t_check = StatTile(row, "Выручка за период", color=T.NAVY_3)
        for tile, sign in ((self.t_carriers, "+"), (self.t_service, "="), (self.t_check, None)):
            tile.pack(side="left", fill="x", expand=True, padx=4)
            if sign:
                sign_label(row, sign)

        section(body, "3. Предстоящие рейсы")
        row = tiles_row(body)
        self.t_advance = StatTile(row, "Получено авансом", color=T.ACCENT)
        self.t_booked = StatTile(row, "Брони без оплаты", color=T.AMBER)
        for tile in (self.t_advance, self.t_booked):
            tile.pack(side="left", fill="x", expand=True, padx=4)

        section(body, "Распределение выручки за период")
        charts = ctk.CTkFrame(body, fg_color="transparent")
        charts.pack(fill="x")
        self.c1 = BarChart(charts, height=340)
        self.c1.pack(side="left", fill="both", expand=True, padx=4)
        self.c2 = BarChart(charts, height=340)
        self.c2.pack(side="left", fill="both", expand=True, padx=4)
        for c, title in ((self.c1, "Наценка сервиса по видам транспорта"),
                         (self.c2, "К перечислению перевозчикам (10 крупнейших)")):
            c.set(title, [], empty="Появится после формирования")

    def build(self):
        if self.busy:
            return
        d1, d2 = self.d1.get(), self.d2.get()
        for field, value in ((self.d1, d1), (self.d2, d2)):
            field.entry.configure(border_color=T.BORDER if value else T.RED)
        if not d1 or not d2:
            self.hint.configure(text="Укажите период в календаре" + (f" ({self.since})" if self.since else ""))
            return
        if d1 > d2:
            self.d1.entry.configure(border_color=T.RED)
            self.hint.configure(text="Дата начала периода позже даты окончания")
            return
        self.busy = True
        self.btn.configure(state="disabled", text="Формируется…")
        self.hint.configure(text=self.since)
        run_async(self, lambda: S.accounting_overview(d1, d2), lambda s: self._show(s, d1, d2), self._failed)

    def _done(self):
        self.busy = False
        self.btn.configure(state="normal", text="Сформировать")

    def _failed(self, exc):
        self._done()
        error(self, str(exc) if isinstance(exc, DbError) else "Не удалось получить итоги. Повторите попытку.")

    def _show(self, s, d1, d2):
        self._done()
        self.hint.configure(text=f"итоги за {T.fmt_date(d1)} — {T.fmt_date(d2)}")
        self.t_paid.set(T.money(s["paid"]))
        self.t_refunded.set(T.money(s["refunded"]))
        self.t_net.set(T.money(s["net"]))
        self.t_carriers.set(T.money(s["carriers_total"]))
        self.t_service.set(T.money(s["service"]))
        self.t_check.set(T.money(s["carriers_total"] + s["service"]))
        u = s["upcoming"]
        self.t_advance.set(T.money(u["paid_amount"]))
        self.t_booked.set(T.money(u["booked_amount"]))
        self.c1.set("Наценка сервиса по видам транспорта", [(r[0], r[5]) for r in s["income"]], T.money, "multi")
        self.c2.set("К перечислению перевозчикам (10 крупнейших)", [(r[0], r[5]) for r in s["carriers"]],
                    T.money, T.BLUE)


REPORT_PAGES = {
    "income": (["income", "carriers", "classes"], "Выручка",
               "Выручка за период: кому сколько причитается — перевозчикам и сервису", False),
    "daily": (["daily"], "Движение денег по дням", "Сколько поступило и сколько возвращено в каждый день", False),
    "refunds": (["refunds"], "Возвраты", "Деньги, возвращённые пассажирам, с причиной возврата", False),
    "expected": (["expected"], "Предстоящие рейсы",
                 "Авансы за ещё не выполненные рейсы и брони без оплаты — на ближайшие 3 месяца", True),
}


def report_page(master, user_name, page, period_link=None):
    keys, title, subtitle, future = REPORT_PAGES[page]
    return ReportsPage(master, user_name, S.ROLE_ACCOUNTANT, keys, title, None if future else period_link,
                       future=future, subtitle=subtitle)
