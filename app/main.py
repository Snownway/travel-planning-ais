import tkinter
import traceback

import customtkinter as ctk

import theme as T
import widgets
from db import DbError, log_error, one
from validators import ValidationError
from widgets import error


class App(ctk.CTk):
    def __init__(self):
        T.setup()
        super().__init__()
        widgets.hide_window_icon(self)
        self.title("Планирование путешествий")
        self.geometry("1360x860")
        self.minsize(1180, 760)
        self.configure(fg_color=T.BG)
        self.view = None
        self.report_callback_exception = self._on_error
        self.show_login()
        self.after(100, self._maximize)

    def _maximize(self):
        try:
            self.state("zoomed")
        except tkinter.TclError:
            pass

    def _on_error(self, exc, value, tb):
        log_error("".join(traceback.format_exception(exc, value, tb)))
        if isinstance(value, tkinter.TclError) and "invalid command name" in str(value):
            return
        text = str(value) if isinstance(value, (DbError, ValidationError)) else widgets.UNEXPECTED
        if getattr(self, "_error_open", False):
            return
        self._error_open = True
        try:
            error(self, text, "Ошибка")
        finally:
            self._error_open = False

    def _set_view(self, view):
        if self.view is not None:
            self.view.destroy()
        self.view = view
        view.pack(fill="both", expand=True)

    def show_login(self):
        from login_view import LoginView
        self._set_view(LoginView(self, self.show_main))

    def show_main(self, role, uid, name):
        from shell import Shell
        if role == "passenger":
            import passenger_view as P
            pages = [("search", "Поиск билетов", lambda m: P.SearchPage(m, uid)),
                     ("trips", "Мои поездки", lambda m: P.TripsPage(m, uid)),
                     ("profile", "Профиль", lambda m: P.ProfilePage(m, uid))]
        elif role == "carrier":
            import carrier_view as C
            pages = [("overview", "Обзор", lambda m: C.OverviewPage(m, uid, name)),
                     ("trips", "Рейсы", lambda m: C.TripsPage(m, uid)),
                     ("vehicles", "Транспорт", lambda m: C.VehiclesPage(m, uid)),
                     ("boarding", "Посадка", lambda m: C.BoardingPage(m, uid))]
        elif role == "admin":
            import admin_view as A
            pages = [("dash", "Обзор", lambda m: A.DashboardPage(m)),
                     ("dicts", "Справочники", lambda m: A.DictionariesPage(m, uid)),
                     ("models", "Модели транспорта", lambda m: A.ModelsPage(m, uid)),
                     ("routes", "Маршруты", lambda m: A.RoutesPage(m, uid)),
                     ("users", "Пользователи", lambda m: A.UsersPage(m, uid)),
                     ("bookings", "Бронирования", lambda m: A.BookingsPage(m, uid)),
                     ("reports", "Отчёты", lambda m: A.ReportsPage(m, name, "admin"))]
        else:
            import accountant_view as B
            from widgets import PeriodLink
            period = PeriodLink()
            pages = [("summary", "Обзор", lambda m: B.SummaryPage(m, period)),
                     ("income", "Выручка", lambda m: B.report_page(m, name, "income", period)),
                     ("daily", "По дням", lambda m: B.report_page(m, name, "daily", period)),
                     ("refunds", "Возвраты", lambda m: B.report_page(m, name, "refunds", period)),
                     ("expected", "Предстоящие рейсы", lambda m: B.report_page(m, name, "expected"))]
        self.shell = Shell(self, role, name, pages, self.show_login)
        self._set_view(self.shell)


def database_available():
    try:
        one("SELECT 1")
        return True
    except DbError:
        return False


def main():
    app = App()
    if not database_available():
        app.after(300, lambda: error(app, "Программа не может подключиться к базе данных. Запустите сервер "
                                          "базы данных (в PyCharm — конфигурация «Запуск PostgreSQL») и "
                                          "откройте программу снова, или обратитесь к администратору.",
                                     "Нет связи с базой данных"))
    app.mainloop()


if __name__ == "__main__":
    main()
