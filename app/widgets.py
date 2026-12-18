import calendar
import tkinter as tk
import tkinter.font as tkfont
from datetime import date, datetime
from tkinter import ttk

import customtkinter as ctk

import theme as T
from db import DbError, log_error
from validators import ValidationError

UNEXPECTED = ("Что-то пошло не так. Повторите действие; если ошибка повторится, "
              "обратитесь к администратору сервиса.")


def user_message(exc):
    if isinstance(exc, (DbError, ValidationError)):
        return str(exc)
    log_error(f"{exc.__class__.__name__}: {exc}")
    return UNEXPECTED


def card(parent, **kw):
    opts = dict(fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
    opts.update(kw)
    return ctk.CTkFrame(parent, **opts)


def label(parent, text="", size=13, weight="normal", color=T.TEXT, **kw):
    return ctk.CTkLabel(parent, text=text, font=T.font(size, weight), text_color=color, **kw)


def primary_button(parent, text, command, width=140, height=38, **kw):
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=height,
                         corner_radius=10, fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                         text_color="white", font=T.font(13, "bold"), **kw)


def secondary_button(parent, text, command, width=140, height=38, **kw):
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=height,
                         corner_radius=10, fg_color=T.CARD, hover_color=T.LIGHT,
                         text_color=T.NAVY, border_width=1, border_color=T.BORDER,
                         font=T.font(13, "bold"), **kw)


def danger_button(parent, text, command, width=140, height=38, **kw):
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=height,
                         corner_radius=10, fg_color="#FDECEC", hover_color="#F9D5D5",
                         text_color=T.RED, font=T.font(13, "bold"), **kw)


DIGITS = lambda ch: "0" <= ch <= "9"
NAME = lambda ch: ch.isalpha() or ch in "-' "
PASSWORD = lambda ch: not ch.isspace() and ch.isprintable()
REG = lambda ch: ch.isalnum() or ch in " -"
MODEL = lambda ch: ch.isalnum() or ch in " .-/"
PHONE = lambda ch: ("0" <= ch <= "9") or ch in "+()- "
EMAIL = lambda ch: not ch.isspace() and ch.isprintable()
TEXT = str.isprintable


def restrict(widget, maxlen=100, allowed=TEXT, upper=False):
    inner = getattr(widget, "_entry", widget)
    placeholder = getattr(widget, "_placeholder_text", None)

    def check(proposed):
        if placeholder and proposed == placeholder:
            return True
        if any(ord(ch) > 0xFFFF or 0xD800 <= ord(ch) <= 0xDFFF for ch in proposed):
            return False
        return len(proposed) <= maxlen and (allowed is None or all(allowed(ch) for ch in proposed))

    inner.configure(validate="key", validatecommand=(inner.register(check), "%P"))
    if upper:
        def to_upper(_):
            text = widget.get()
            if text != text.upper():
                pos = inner.index("insert")
                widget.delete(0, "end")
                widget.insert(0, text.upper())
                inner.icursor(pos)
        widget.bind("<KeyRelease>", to_upper, add="+")
    return widget


def entry(parent, placeholder="", width=220, show=None, maxlen=100, allowed=TEXT, upper=False, **kw):
    w = ctk.CTkEntry(parent, placeholder_text=placeholder, width=width, height=38,
                     corner_radius=10, border_width=1, border_color=T.BORDER,
                     fg_color=T.LIGHT, text_color=T.TEXT, font=T.font(13), show=show, **kw)
    return restrict(w, maxlen, allowed, upper)


def format_card_number(text):
    digits = "".join(ch for ch in text if ("0" <= ch <= "9"))[:19]
    return " ".join(digits[i:i + 4] for i in range(0, len(digits), 4))


def format_card_expiry(text):
    digits = "".join(ch for ch in text if ("0" <= ch <= "9"))[:4]
    return digits if len(digits) <= 2 else digits[:2] + "/" + digits[2:]


def _grouped(text, groups, limit):
    digits = "".join(ch for ch in text if ("0" <= ch <= "9"))[:limit]
    out, pos = "", 0
    for size, sep in groups:
        part = digits[pos:pos + size]
        out += part
        pos += size
        if len(part) < size or pos >= len(digits) and not sep:
            break
        if pos < limit:
            out += sep
    return out


def format_date(text):
    return _grouped(text, [(2, "."), (2, "."), (4, "")], 8)


def format_datetime(text):
    return _grouped(text, [(2, "."), (2, "."), (4, " "), (2, ":"), (2, "")], 12)


def format_phone(text):
    digits = "".join(ch for ch in text if "0" <= ch <= "9")
    if not digits:
        return ""
    if digits[0] in "78":
        digits = digits[1:]
    d = digits[:10]
    out = "+7"
    if d:
        out += " (" + d[:3]
    if len(d) >= 3:
        out += ") " + d[3:6]
    if len(d) >= 6:
        out += "-" + d[6:8]
    if len(d) >= 8:
        out += "-" + d[8:10]
    return out


def format_passport(text):
    return _grouped(text, [(4, " "), (6, "")], 10)


ROMAN = "IVXLC"
_ROMAN_ALIASES = {"І": "I", "1": "I"}
_LAT_TO_CYR = str.maketrans("ABEKMHOPCTXY", "АВЕКМНОРСТХУ")


def format_birth_cert(text, adding=True):
    raw = text.upper()
    if "-" in raw:
        left, rest = raw.split("-", 1)
        roman = "".join(_ROMAN_ALIASES.get(ch, ch) for ch in left if _ROMAN_ALIASES.get(ch, ch) in ROMAN)[:6]
        dash = True
    else:
        roman, i = "", 0
        while i < len(raw) and _ROMAN_ALIASES.get(raw[i], raw[i]) in ROMAN and len(roman) < 6:
            roman += _ROMAN_ALIASES.get(raw[i], raw[i])
            i += 1
        rest, dash = raw[i:], bool(raw[i:].strip())
    rest = rest.replace(" ", "")
    letters, i = "", 0
    while i < len(rest) and len(letters) < 2 and rest[i].isalpha():
        ch = rest[i].translate(_LAT_TO_CYR)
        if "А" <= ch <= "Я" or ch == "Ё":
            letters += ch
        i += 1
    digits = "".join(ch for ch in rest[i:] if ("0" <= ch <= "9"))[:6] if len(letters) == 2 else ""
    out = roman
    if roman and (dash or letters):
        out += "-" + letters
    if len(letters) == 2 and (digits or adding):
        out += " " + digits
    return out


def format_digits(limit):
    return lambda text: "".join(ch for ch in text if ("0" <= ch <= "9"))[:limit]


def masked(widget, formatter):
    digits_of = lambda s: "".join(ch for ch in s if ("0" <= ch <= "9"))
    state = {"prev": ""}

    def on_key(event):
        if event.keysym in ("Left", "Right", "Home", "End", "Tab", "Shift_L", "Shift_R"):
            return
        text = widget.get()
        digits_before = len(digits_of(text[:widget.index("insert")]))
        source = text
        if (event.keysym == "BackSpace" and len(text) < len(state["prev"])
                and digits_of(text) == digits_of(state["prev"]) and digits_before > 0):
            d = digits_of(text)
            source = d[:digits_before - 1] + d[digits_before:]
            digits_before -= 1
        new = formatter(source)
        total = len(digits_of(new))
        if new != text:
            widget.delete(0, "end")
            widget.insert(0, new)
            pos = count = 0
            for i, ch in enumerate(new):
                if count == digits_before:
                    break
                if ("0" <= ch <= "9"):
                    count += 1
                pos = i + 1
            widget.icursor(len(new) if digits_before >= total else pos)
        state["prev"] = widget.get()

    widget.bind("<KeyRelease>", on_key)
    return widget


def option_menu(parent, values, command=None, width=160, **kw):
    return ctk.CTkOptionMenu(parent, values=values, command=command, width=width, height=38,
                             corner_radius=10, fg_color=T.LIGHT, button_color=T.LIGHT,
                             button_hover_color=T.BORDER, text_color=T.TEXT,
                             dropdown_fg_color=T.CARD, dropdown_text_color=T.TEXT,
                             dropdown_hover_color=T.LIGHT, font=T.font(13),
                             dropdown_font=T.font(13), dynamic_resizing=False, **kw)


def segmented(parent, values, command=None, **kw):
    return ctk.CTkSegmentedButton(parent, values=values, command=command, height=34,
                                  corner_radius=10, fg_color=T.LIGHT, selected_color=T.ACCENT_MID,
                                  selected_hover_color=T.ACCENT_LIGHT, unselected_color=T.LIGHT,
                                  unselected_hover_color=T.BORDER, text_color=T.NAVY,
                                  font=T.font(12, "bold"), **kw)


def chip(parent, text, bg, fg, size=11):
    return ctk.CTkLabel(parent, text=f"  {text}  ", fg_color=bg, text_color=fg, corner_radius=10,
                        height=24, font=T.font(size, "bold"))


def status_chip(parent, status_id, name):
    bg, fg = T.STATUS_COLORS.get(status_id, (T.LIGHT, T.MUTED))
    return chip(parent, name, bg, fg)


def page_title(parent, title, subtitle=""):
    box = ctk.CTkFrame(parent, fg_color="transparent")
    label(box, title, 22, "bold").pack(anchor="w")
    if subtitle:
        label(box, subtitle, 13, color=T.MUTED).pack(anchor="w", pady=(2, 0))
    return box


class StatTile(ctk.CTkFrame):
    def __init__(self, parent, title, value="—", color=T.NAVY, note=""):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        strip = ctk.CTkFrame(self, fg_color=color, width=6, height=10, corner_radius=3)
        strip.pack(side="left", fill="y", padx=(10, 0), pady=14)
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.pack(side="left", fill="both", expand=True, padx=14, pady=12)
        self.title = label(box, title, 12, color=T.MUTED, justify="left")
        self.title.pack(anchor="w")
        self.value = label(box, value, 22, "bold", color=T.TEXT, justify="left")
        self.value.pack(anchor="w")
        self.note = label(box, note, 11, color=T.MUTED, justify="left")
        if note:
            self.note.pack(anchor="w")
        box.bind("<Configure>", self._wrap)

    def _wrap(self, event):
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        width = max(60, int(event.width / scale) - 4)
        for w in (self.title, self.value, self.note):
            w.configure(wraplength=width)

    def set(self, value, note=None):
        self.value.configure(text=value)
        if note is not None:
            self.note.configure(text=note)
            if note and not self.note.winfo_ismapped():
                self.note.pack(anchor="w")


_style_ready = False


def _setup_tree_style(widget):
    global _style_ready
    if _style_ready:
        return
    scale = ctk.ScalingTracker.get_widget_scaling(widget)
    style = ttk.Style(widget)
    style.theme_use("clam")
    style.configure("TP.Treeview", background=T.CARD, fieldbackground=T.CARD, foreground=T.TEXT,
                    rowheight=int(34 * scale), borderwidth=0, font=(T.FONT, -int(13 * scale)))
    style.configure("TP.Treeview.Heading", background=T.LIGHT, foreground=T.MUTED, relief="flat",
                    font=(T.FONT, -int(12 * scale), "bold"), padding=(8, int(8 * scale)))
    style.map("TP.Treeview.Heading", background=[("active", T.BORDER)])
    style.map("TP.Treeview", background=[("selected", T.ACCENT_LIGHT)], foreground=[("selected", T.TEXT)])
    style.layout("TP.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("TP.Vertical.TScrollbar", troughcolor=T.LIGHT, background=T.BORDER,
                    bordercolor=T.LIGHT, arrowcolor=T.MUTED)
    _style_ready = True


class DataTable(ctk.CTkFrame):

    def __init__(self, parent, columns, height=12):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        _setup_tree_style(self)
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        ids = [f"c{i}" for i in range(len(columns))]
        self.tree = ttk.Treeview(self, columns=ids, show="headings", height=height, style="TP.Treeview",
                                 selectmode="browse")
        for cid, (title, width, anchor) in zip(ids, columns):
            self.tree.heading(cid, text=title, anchor=anchor)
            self.tree.column(cid, width=int(width * scale), anchor=anchor, stretch=True)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview, style="TP.Vertical.TScrollbar")
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)

        def xset(first, last):
            hsb.set(first, last)
            need = float(first) > 0 or float(last) < 1
            if need and not hsb.winfo_ismapped():
                hsb.pack(side="bottom", fill="x", padx=(8, 22), pady=(0, 6), before=self.tree)
            elif not need and hsb.winfo_ismapped():
                hsb.pack_forget()
        self.tree.configure(yscrollcommand=sb.set, xscrollcommand=xset)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(8, 0))
        sb.pack(side="right", fill="y", padx=(0, 6), pady=8)
        self._cols = list(zip(ids, columns))
        self._scale = scale
        self._fit_columns([])
        self.tree.tag_configure("odd", background="#FAFBFE")
        self.tree.tag_configure("muted", foreground=T.GREY)
        self.tree.tag_configure("red", foreground=T.RED)
        self.tree.tag_configure("green", foreground=T.GREEN)
        self.tree.tag_configure("amber", foreground=T.AMBER)
        self.tree.tag_configure("blue", foreground=T.BLUE)
        self._ids = {}

    def set_rows(self, rows, key=None, tag=None):
        self.tree.delete(*self.tree.get_children())
        self._ids = {}
        for i, row in enumerate(rows):
            values, rid = row
            tags = ["odd"] if i % 2 else []
            if tag:
                t = tag(rid)
                if t:
                    tags.append(t)
            iid = self.tree.insert("", "end", values=["" if v is None else v for v in values],
                                   tags=tags)
            self._ids[iid] = rid
        self._fit_columns([r[0] for r in rows])

    def _fit_columns(self, rows):
        try:
            body = tkfont.Font(font=(T.FONT, -int(13 * self._scale)))
            head = tkfont.Font(font=(T.FONT, -int(12 * self._scale), "bold"))
        except tk.TclError:
            return
        pad = int(26 * self._scale)
        for i, (cid, (title, width, _)) in enumerate(self._cols):
            need = head.measure(str(title)) + pad
            for values in rows[:2000]:
                if i < len(values) and values[i] is not None:
                    need = max(need, body.measure(str(values[i])) + pad)
            self.tree.column(cid, width=max(int(width * self._scale), need), minwidth=need, stretch=True)

    def selected(self):
        sel = self.tree.selection()
        return self._ids.get(sel[0]) if sel else None

    def count(self):
        return len(self.tree.get_children())

    def on_double(self, callback):
        self.tree.bind("<Double-1>", lambda e: callback())


_icons = {}


def icon(name, size=18, color=None):
    from PIL import Image, ImageDraw
    color = color or T.NAVY
    key = (name, size, color)
    if key in _icons:
        return _icons[key]
    k = 4
    s = size * k
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = max(2, s // 12)
    if name == "calendar":
        d.rounded_rectangle([s * .12, s * .2, s * .88, s * .88], radius=s * .1, outline=color, width=w)
        d.line([s * .12, s * .4, s * .88, s * .4], fill=color, width=w)
        for x in (.32, .68):
            d.line([s * x, s * .1, s * x, s * .28], fill=color, width=w)
        for i, x in enumerate((.3, .5, .7)):
            for y in (.56, .72):
                d.rectangle([s * x - w, s * y - w, s * x + w, s * y + w], fill=color)
    elif name == "swap":
        d.line([s * .18, s * .35, s * .82, s * .35], fill=color, width=w)
        d.polygon([(s * .82, s * .35), (s * .64, s * .2), (s * .64, s * .5)], fill=color)
        d.line([s * .18, s * .65, s * .82, s * .65], fill=color, width=w)
        d.polygon([(s * .18, s * .65), (s * .36, s * .5), (s * .36, s * .8)], fill=color)
    elif name == "check":
        d.line([(s * .2, s * .52), (s * .42, s * .74), (s * .82, s * .3)], fill=color, width=w * 2, joint="curve")
    img = img.resize((size, size), Image.LANCZOS)
    _icons[key] = ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
    return _icons[key]


_open_popups = []
_watched = set()


def _geometry(top):
    return top.winfo_rootx(), top.winfo_rooty(), top.winfo_width(), top.winfo_height()


def _watch(top):
    if str(top) in _watched:
        return
    _watched.add(str(top))

    def on_click(event):
        for p in list(_open_popups):
            if p.top is top and not p.inside(event.widget):
                p.close()

    def on_configure(event):
        if event.widget is top:
            for p in list(_open_popups):
                if p.top is top and p.top_geometry != _geometry(top):
                    p.close()
    top.bind("<Button-1>", on_click, add="+")
    top.bind("<Configure>", on_configure, add="+")


class Popup(ctk.CTkToplevel):

    def __init__(self, anchor):
        super().__init__(anchor)
        self.withdraw()
        self.overrideredirect(True)
        self.configure(fg_color=T.CARD)
        self.anchor = anchor
        self.top = anchor.winfo_toplevel()
        self.top_geometry = _geometry(self.top)
        self.bind("<Escape>", lambda e: self.close())
        _watch(self.top)
        _open_popups.append(self)

    def show_below(self):
        self.update_idletasks()
        x = self.anchor.winfo_rootx()
        y = self.anchor.winfo_rooty() + self.anchor.winfo_height() + 4
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.lift()

    def inside(self, widget):
        return str(widget).startswith((str(self), str(self.anchor)))

    def close(self):
        if self in _open_popups:
            _open_popups.remove(self)
        try:
            if self.winfo_exists():
                self.destroy()
        except tk.TclError:
            pass

def attach_suggestions(widget, source, on_pick, limit=8):
    st = {"popup": None, "lb": None, "items": [], "hover": None}

    def close(_=None):
        if st["popup"] is not None:
            st["popup"].close()
        st["popup"] = None

    def hover(event):
        lb = st["lb"]
        idx = lb.nearest(event.y) if event is not None and st["items"] else None
        if idx == st["hover"]:
            return
        if st["hover"] is not None and st["hover"] < lb.size():
            lb.itemconfigure(st["hover"], background=lb.cget("background"))
        st["hover"] = idx
        if idx is not None:
            lb.itemconfigure(idx, background=T.ACCENT_LIGHT)

    def pick(event):
        lb = st["lb"]
        idx = lb.nearest(event.y)
        if 0 <= idx < len(st["items"]):
            value = st["items"][idx][1]
            close()
            on_pick(value)

    def show(event=None):
        if event is not None and event.keysym in ("Escape", "Return", "Tab", "Up", "Down", "Left", "Right"):
            if event.keysym in ("Escape", "Return"):
                close()
            return
        text = widget.get().strip()
        items = source(text)[:limit] if text else []
        if not items:
            close()
            return
        if st["popup"] is None or not st["popup"].winfo_exists():
            st["popup"] = Popup(widget)
            scale = ctk.ScalingTracker.get_widget_scaling(widget)
            lb = tk.Listbox(st["popup"], activestyle="none", borderwidth=0, highlightthickness=1,
                            highlightbackground=T.BORDER, selectbackground=T.ACCENT_LIGHT,
                            selectforeground=T.TEXT, font=(T.FONT, -int(13 * scale)), cursor="hand2")
            lb.pack(fill="both", expand=True)
            lb.bind("<Motion>", hover)
            lb.bind("<Leave>", lambda e: hover(None))
            lb.bind("<ButtonRelease-1>", pick)
            st["lb"] = lb
        st["items"], st["hover"] = items, None
        lb = st["lb"]
        lb.delete(0, "end")
        for caption, _ in items:
            lb.insert("end", "  " + caption)
        lb.configure(height=len(items), width=max(30, max(len(c) for c, _ in items) + 4))
        st["popup"].show_below()
        widget.focus_set()

    widget.bind("<KeyRelease>", show, add="+")
    return widget


def add_months(d, months):
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


class DateEntry(ctk.CTkFrame):

    def __init__(self, parent, value=None, width=150, with_time=False, command=None, min_year=None,
                 max_year=None, min_date=None, max_date=None):
        super().__init__(parent, fg_color="transparent")
        self.with_time = with_time
        self.min_date = min_date
        self.listeners = []
        self.max_date = max_date
        self.command = command
        self.years = (min_year or date.today().year - 110, max_year or date.today().year + 5)
        self.entry = entry(self, "ДД.ММ.ГГГГ ЧЧ:ММ" if with_time else "ДД.ММ.ГГГГ", width=width - 42, maxlen=16,
                           allowed=lambda ch: "0" <= ch <= "9" or ch in ". :")
        self.entry.pack(side="left")
        masked(self.entry, format_datetime if with_time else format_date)
        self.entry.bind("<KeyRelease>", lambda e: self._live(), add="+")
        self.button = ctk.CTkButton(self, text="", image=icon("calendar", 18), width=38, height=38,
                                    corner_radius=10, fg_color=T.LIGHT, hover_color=T.BORDER, command=self._open)
        self.button.pack(side="left", padx=(4, 0))
        self.popup = None
        self._last = None
        self.entry.bind("<Return>", lambda e: self._typed_done())
        self.entry.bind("<FocusOut>", lambda e: self._typed_done())
        if value is not None:
            self.set(value)

    def get_text(self):
        return self.entry.get().strip()

    def set(self, value):
        self.entry.delete(0, "end")
        if value:
            self.entry.insert(0, T.fmt_dt(value) if self.with_time else T.fmt_date(value))
        self._last = self.get()
        self.entry.configure(border_color=T.BORDER)

    def _typed_done(self):
        text, value = self.get_text(), self.get()
        bad = bool(text) and value is None
        self.entry.configure(border_color=T.RED if bad else T.BORDER)
        if not bad and value != self._last:
            self._last = value
            if self.command:
                self.command()
            self._notify()

    def get(self):
        try:
            if self.with_time:
                value = datetime.strptime(self.get_text(), "%d.%m.%Y %H:%M")
            else:
                value = datetime.strptime(self.get_text(), "%d.%m.%Y").date()
        except ValueError:
            return None
        if not self.years[0] <= value.year <= self.years[1]:
            return None
        d = value.date() if isinstance(value, datetime) else value
        low, high = self._min(), self._max()
        if (low is not None and d < low) or (high is not None and d > high):
            return None
        return value

    def _notify(self):
        for listener in self.listeners:
            listener()

    def _min(self):
        return self.min_date() if callable(self.min_date) else self.min_date

    def _live(self):
        digits = "".join(ch for ch in self.get_text() if "0" <= ch <= "9")
        if len(digits) < (12 if self.with_time else 8):
            self.entry.configure(border_color=T.BORDER)
        else:
            self._typed_done()

    def _max(self):
        return self.max_date() if callable(self.max_date) else self.max_date

    def _open(self):
        if self.popup is not None and self.popup.winfo_exists():
            self.popup.close()
            return
        current = self.get()
        d = current.date() if isinstance(current, datetime) else current
        self.popup = CalendarPopup(self, d, self._picked, self.years, self._min(), self._max())

    def _picked(self, d):
        if self.with_time:
            old = self.get()
            t = old.time() if isinstance(old, datetime) else datetime.strptime("08:00", "%H:%M").time()
            self.set(datetime.combine(d, t))
        else:
            self.set(d)
        if self.command:
            self.command()
        self._notify()


class PeriodLink:

    def __init__(self):
        self.pairs = []
        self.values = [None, None]

    def add(self, d1, d2, defaults=None):
        pair = (d1, d2)
        self.pairs.append(pair)
        if defaults:
            self.values = [v if v else d for v, d in zip(self.values, defaults)]
        for i, field in enumerate(pair):
            if self.values[i]:
                field.set(self.values[i])
            field.listeners.append(lambda i=i, f=field: self._changed(i, f))

    def _changed(self, i, field):
        value = field.get()
        if value is None:
            return
        self.values[i] = value
        for pair in self.pairs:
            other = pair[i]
            try:
                alive = other.winfo_exists()
            except tk.TclError:
                alive = False
            if other is not field and alive and other.get() != value:
                other.set(value)


class CalendarPopup(Popup):

    def __init__(self, anchor, current, callback, years, min_date=None, max_date=None):
        super().__init__(anchor)
        self.callback = callback
        self.current = current
        self.years = years
        self.min_date = min_date
        self.max_date = max_date
        base = current or min(max(date.today(), date(years[0], 1, 1)), date(years[1], 12, 31))
        if min_date and base < min_date:
            base = min_date
        if max_date and base > max_date:
            base = max_date
        self.year, self.month = base.year, base.month
        self.mode = "days"
        self.box = ctk.CTkFrame(self, fg_color=T.CARD, border_width=1, border_color=T.BORDER, corner_radius=12)
        self.box.pack(padx=1, pady=1)
        self._render_view()
        self.show_below()

    def _nav(self, text, cmd):
        return ctk.CTkButton(self.box_head, text=text, width=30, height=28, fg_color=T.LIGHT, text_color=T.NAVY,
                             hover_color=T.BORDER, font=T.font(14, "bold"), command=cmd)

    def _shift(self, delta):
        if self.mode == "days":
            m = self.month + delta
            self.year += (m - 1) // 12
            self.month = (m - 1) % 12 + 1
        elif self.mode == "months":
            self.year += delta
        else:
            self.year += 12 * delta
        self.year = min(max(self.year, self.years[0]), self.years[1])
        if self.min_date and (self.year, self.month) < (self.min_date.year, self.min_date.month):
            self.year, self.month = self.min_date.year, self.min_date.month
        if self.max_date and (self.year, self.month) > (self.max_date.year, self.max_date.month):
            self.year, self.month = self.max_date.year, self.max_date.month
        self._render_view()

    def _set_mode(self, mode):
        self.mode = mode
        self._render_view()

    def _render_view(self):
        for w in self.box.winfo_children():
            w.destroy()
        self.box_head = ctk.CTkFrame(self.box, fg_color="transparent")
        self.box_head.grid(row=0, column=0, columnspan=7, sticky="ew", padx=8, pady=(8, 4))
        self._nav("‹", lambda: self._shift(-1)).pack(side="left")
        self._nav("›", lambda: self._shift(1)).pack(side="right")
        if self.mode == "days":
            title, nxt = f"{T.MONTHS[self.month - 1]} {self.year}", "months"
        elif self.mode == "months":
            title, nxt = str(self.year), "years"
        else:
            first = self.year - (self.year - self.years[0]) % 12
            title, nxt = f"{first} – {min(first + 11, self.years[1])}", "years"
        ctk.CTkButton(self.box_head, text=title, height=28, fg_color="transparent", hover_color=T.LIGHT,
                      text_color=T.TEXT, font=T.font(13, "bold"),
                      command=lambda: self._set_mode(nxt)).pack(side="left", expand=True, padx=4)
        getattr(self, "_render_" + self.mode)()

    def _cell(self, text, row, col, cmd, selected=False, width=36, span=1, color=T.TEXT, disabled=False):
        ctk.CTkButton(self.box, text=text, width=width, height=30, corner_radius=8,
                      fg_color=T.ACCENT if selected else "transparent",
                      text_color="white" if selected else color, hover_color=T.ACCENT_LIGHT, font=T.font(12),
                      text_color_disabled=T.BORDER, state="disabled" if disabled else "normal",
                      hover=not disabled,
                      command=cmd).grid(row=row, column=col, columnspan=span, padx=1, pady=1)

    def _render_days(self):
        for i, wd in enumerate(T.WEEKDAYS):
            label(self.box, wd, 11, "bold", color=T.MUTED, width=36).grid(row=1, column=i, padx=1)
        today = date.today()
        for r, week in enumerate(calendar.Calendar().monthdayscalendar(self.year, self.month), start=2):
            for c, day in enumerate(week):
                if day:
                    d = date(self.year, self.month, day)
                    blocked = ((self.min_date is not None and d < self.min_date) or
                               (self.max_date is not None and d > self.max_date))
                    self._cell(str(day), r, c, lambda d=d: self._pick(d), d == self.current,
                               color=T.ACCENT if d == today else (T.RED if c >= 5 else T.TEXT), disabled=blocked)
        if self.years[0] <= today.year <= self.years[1] and not (self.max_date and today > self.max_date):
            ctk.CTkButton(self.box, text="Сегодня", height=28, fg_color="transparent", text_color=T.ACCENT,
                          hover_color=T.LIGHT, font=T.font(12, "bold"),
                          command=lambda: self._pick(today)).grid(row=9, column=0, columnspan=7, pady=(2, 8))

    def _render_months(self):
        for i, name in enumerate(T.MONTHS):
            self._cell(name[:3], 1 + i // 3, (i % 3) * 2 + (i % 3 > 0), lambda m=i + 1: self._month(m),
                       self.current is not None and (self.current.year, self.current.month) == (self.year, i + 1),
                       width=74, span=2 if i % 3 == 0 else 2)
        label(self.box, "", 4).grid(row=6, column=0, pady=(0, 4))

    def _render_years(self):
        first = self.year - (self.year - self.years[0]) % 12
        for i in range(12):
            y = first + i
            if y > self.years[1]:
                break
            self._cell(str(y), 1 + i // 3, (i % 3) * 2 + (i % 3 > 0), lambda y=y: self._year(y),
                       self.current is not None and self.current.year == y, width=74, span=2)
        label(self.box, "", 4).grid(row=6, column=0, pady=(0, 4))

    def _month(self, m):
        self.month = m
        self._set_mode("days")

    def _year(self, y):
        self.year = y
        self._set_mode("months")

    def _pick(self, d):
        self.close()
        self.callback(d)


class Spinner(ctk.CTkFrame):

    def __init__(self, parent, low, high, step=1, value=None, wrap=False, command=None, width=46):
        super().__init__(parent, fg_color="transparent")
        self.low, self.high, self.step, self.wrap, self.command = low, high, step, wrap, command
        btn = dict(width=30, height=38, corner_radius=10, fg_color=T.LIGHT, hover_color=T.BORDER,
                   text_color=T.NAVY, font=T.font(16, "bold"))
        ctk.CTkButton(self, text="−", command=lambda: self._shift(-1), **btn).pack(side="left")
        self.entry = entry(self, width=width, maxlen=len(str(high)), allowed=DIGITS, justify="center")
        self.entry.pack(side="left", padx=3)
        ctk.CTkButton(self, text="+", command=lambda: self._shift(1), **btn).pack(side="left")
        self.entry.bind("<FocusOut>", lambda e: self._normalize())
        self.entry.bind("<Return>", lambda e: self._normalize())
        self.entry.bind("<Up>", lambda e: self._shift(1))
        self.entry.bind("<Down>", lambda e: self._shift(-1))
        self.set(low if value is None else value)

    def get(self):
        try:
            n = int(self.entry.get())
        except ValueError:
            n = self.low
        n = min(max(n, self.low), self.high)
        return n - (n - self.low) % self.step

    def set(self, value):
        self.entry.delete(0, "end")
        self.entry.insert(0, f"{int(value):0{len(str(self.high))}d}" if self.high < 100 else str(int(value)))

    def _normalize(self):
        self.set(self.get())
        if self.command:
            self.command()

    def _shift(self, direction):
        n = self.get() + direction * self.step
        if n > self.high:
            n = self.low if self.wrap else self.high
        if n < self.low:
            n = self.high - (self.high - self.low) % self.step if self.wrap else self.low
        self.set(n)
        if self.command:
            self.command()


class CityEntry(ctk.CTkFrame):

    def __init__(self, parent, cities, placeholder="Город", width=220, command=None):
        super().__init__(parent, fg_color="transparent")
        self.cities = [(c[0], c[1], c[2] or "") for c in cities]
        self.command = command
        self.value = None
        self.popup = None
        self.entry = entry(self, placeholder, width=width, maxlen=40, allowed=NAME)
        self.entry.pack(fill="x")
        self.entry.bind("<KeyRelease>", self._typed)
        self.entry.bind("<Button-1>", lambda e: self.after(10, self._show))
        self.entry.bind("<Return>", lambda e: self._choose_first())
        self.entry.bind("<Down>", lambda e: self._focus_list())
        self.entry.bind("<FocusOut>", lambda e: self.after(150, self._focus_lost))

    @staticmethod
    def _norm(text):
        return " ".join(text.lower().replace("ё", "е").split())

    def set_options(self, cities):
        self.cities = [(c[0], c[1], c[2] or "") for c in cities]
        if self.value is not None and all(c[0] != self.value for c in self.cities):
            self.value = None
            self.entry.delete(0, "end")

    def matches(self, text):
        text = self._norm(text)
        if not text:
            return self.cities[:]
        starts = [c for c in self.cities if self._norm(c[1]).startswith(text)]
        inside = [c for c in self.cities if text in self._norm(c[1]) and c not in starts]
        return starts + inside

    def get(self):
        if self.value is not None:
            return self.value
        text = self._norm(self.entry.get())
        found = [c for c in self.cities if self._norm(c[1]) == text]
        return found[0][0] if found else None

    def name(self):
        return self.entry.get().strip()

    def set(self, city_id):
        self.value = city_id
        self.entry.configure(border_color=T.BORDER)
        self.entry.delete(0, "end")
        name = next((c[1] for c in self.cities if c[0] == city_id), "")
        self.entry.insert(0, name)

    def _typed(self, event):
        if event.keysym in ("Return", "Down", "Up", "Escape", "Tab"):
            if event.keysym == "Escape" and self.popup:
                self.popup.close()
            return
        self.value = None
        self._show()

    def _show(self):
        items = self.matches(self.entry.get())[:8]
        if self.popup is None or not self.popup.winfo_exists():
            self.popup = Popup(self.entry)
            scale = ctk.ScalingTracker.get_widget_scaling(self)
            self.listbox = tk.Listbox(self.popup, activestyle="none", borderwidth=0, highlightthickness=1,
                                      highlightbackground=T.BORDER, selectbackground=T.ACCENT_LIGHT,
                                      selectforeground=T.TEXT, font=(T.FONT, -int(13 * scale)),
                                      width=40, cursor="hand2")
            self.listbox.pack(fill="both", expand=True)
            self.listbox.bind("<<ListboxSelect>>", lambda e: self.after_idle(self._choose_selected))
            self.listbox.bind("<Return>", lambda e: self._choose_selected())
            self.listbox.bind("<Escape>", lambda e: self.popup.close())
            self.listbox.bind("<Motion>", self._hover_item)
            self.listbox.bind("<Leave>", lambda e: self._hover_item(None))
        self.items = items
        self._hover = None
        self.listbox.delete(0, "end")
        for _, name, region in items:
            self.listbox.insert("end", f"  {name}   —  {region}" if region else f"  {name}")
        if not items:
            self.listbox.insert("end", "  Город не найден")
        longest = max((len(n) + len(r) + 9 for _, n, r in items), default=20)
        self.listbox.configure(height=max(1, len(items)), width=max(28, longest))
        self.popup.show_below()
        self.entry.focus_set()

    def _hover_item(self, event):
        lb = self.listbox
        idx = lb.nearest(event.y) if event is not None and self.items else None
        old = getattr(self, "_hover", None)
        if idx == old:
            return
        if old is not None and old < lb.size():
            lb.itemconfigure(old, background=lb.cget("background"))
        self._hover = idx
        if idx is not None:
            lb.itemconfigure(idx, background=T.ACCENT_LIGHT)

    def _focus_list(self):
        if self.popup and self.popup.winfo_exists() and self.items:
            self.listbox.unbind("<<ListboxSelect>>")
            self.listbox.focus_set()
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(0)
            self.listbox.activate(0)

    def _choose(self, city):
        self.set(city[0])
        if self.popup:
            self.popup.close()
        if self.command:
            self.command()

    def _choose_selected(self):
        if self.popup is None or not self.popup.winfo_exists():
            return
        try:
            sel = self.listbox.curselection()
        except tk.TclError:
            return
        if sel and sel[0] < len(self.items):
            self._choose(self.items[sel[0]])

    def _choose_first(self):
        items = self.matches(self.entry.get())
        if items:
            self._choose(items[0])

    def _focus_lost(self):
        try:
            focus = self.focus_get()
        except (KeyError, tk.TclError):
            focus = None
        if self.popup and self.popup.winfo_exists() and (focus is None or not str(focus).startswith(str(self.popup))):
            self.popup.close()
            if self.get() is not None and self.value is None:
                self.set(self.get())
                if self.command:
                    self.command()
        try:
            bad = bool(self.entry.get().strip()) and self.get() is None
            self.entry.configure(border_color=T.RED if bad else T.BORDER)
        except tk.TclError:
            pass


_blank_icon = []


def hide_window_icon(window):
    try:
        if not _blank_icon:
            import os
            import tempfile
            from PIL import Image
            path = os.path.join(tempfile.gettempdir(), "travelplan_blank.ico")
            Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(path, format="ICO")
            _blank_icon.append(path)
        window._iconbitmap_method_called = True
        window.wm_iconbitmap(_blank_icon[0])
        window.after(300, lambda: window.winfo_exists() and window.wm_iconbitmap(_blank_icon[0]))
    except (tk.TclError, OSError):
        pass


class Modal(ctk.CTkToplevel):
    def __init__(self, parent, title, width=460, height=None):
        super().__init__(parent)
        hide_window_icon(self)
        self.title(title)
        self.configure(fg_color=T.BG)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.result = None
        self.body = ctk.CTkFrame(self, fg_color=T.BG)
        self.body.pack(fill="both", expand=True, padx=22, pady=18)
        self._mw, self._mh = width, height
        self.after(20, self._place)
        self.bind("<Escape>", lambda e: self.destroy())

    def _place(self):
        self.update_idletasks()
        top = self.master.winfo_toplevel()
        scale = ctk.ScalingTracker.get_window_scaling(self)
        w = max(self.winfo_reqwidth(), int((self._mw or 0) * scale))
        h = self.winfo_reqheight()
        x = top.winfo_rootx() + (top.winfo_width() - w) // 2
        y = top.winfo_rooty() + max(30, (top.winfo_height() - h) // 3)
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def show(self):
        self.wait_window()
        return self.result


class MessageBox(Modal):
    ICONS = {"info": ("i", T.ACCENT, T.ACCENT_LIGHT), "error": ("!", T.RED, "#FDECEC"),
             "warning": ("!", T.AMBER, "#FEF9C3"), "question": ("?", T.BLUE, "#E8EEFB")}

    def __init__(self, parent, kind, title, text, buttons=(("OK", True),)):
        super().__init__(parent, title, width=430)
        mark, color, bg = self.ICONS[kind]
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text=mark, width=44, height=44, corner_radius=22, fg_color=bg, text_color=color,
                     font=T.font(20, "bold")).pack(side="left", anchor="n")
        box = ctk.CTkFrame(row, fg_color="transparent")
        box.pack(side="left", fill="x", expand=True, padx=(14, 0))
        label(box, title, 15, "bold").pack(anchor="w")
        label(box, text, 13, color=T.MUTED, wraplength=320, justify="left").pack(anchor="w", pady=(4, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(18, 0))
        for i, (caption, value) in enumerate(reversed(buttons)):
            maker = primary_button if i == 0 else secondary_button
            maker(btns, caption, lambda v=value: self._done(v), width=110).pack(side="right", padx=(8, 0))

    def _done(self, value):
        self.result = value
        self.destroy()


def run_async(widget, work, done, failed=None):
    import threading
    box = {}

    def worker():
        try:
            box["result"] = work()
        except Exception as exc:
            box["error"] = exc

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    def poll():
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        if thread.is_alive():
            widget.after(100, poll)
        elif "error" in box:
            if failed:
                failed(box["error"])
            else:
                error(widget, user_message(box["error"]))
        else:
            done(box.get("result"))

    widget.after(100, poll)


def info(parent, text, title="Готово"):
    return MessageBox(parent, "info", title, text).show()


def error(parent, text, title="Ошибка"):
    return MessageBox(parent, "error", title, text).show()


def warning(parent, text, title="Внимание"):
    return MessageBox(parent, "warning", title, text).show()


def confirm(parent, text, title="Подтверждение", yes="Да", no="Отмена"):
    return bool(MessageBox(parent, "question", title, text, buttons=((no, False), (yes, True))).show())


class FormDialog(Modal):

    def __init__(self, parent, title, fields, initial=None, on_submit=None, subtitle=""):
        super().__init__(parent, title, width=480)
        self.fields, self.on_submit = fields, on_submit
        initial = initial or {}
        label(self.body, title, 18, "bold").pack(anchor="w")
        if subtitle:
            label(self.body, subtitle, 12, color=T.MUTED).pack(anchor="w")
        form = card(self.body)
        form.pack(fill="x", pady=(12, 0))
        self.widgets = {}
        for r, (key, caption, kind, opts) in enumerate(fields):
            label(form, caption, 12, "bold", color=T.MUTED).grid(row=r, column=0, sticky="w",
                                                                  padx=(16, 10), pady=6)
            if kind == "combo":
                names = [t for _, t in opts]
                w = option_menu(form, names, width=270)
                sel = initial.get(key)
                match = [t for i, t in opts if i == sel]
                w.set(match[0] if match else (names[0] if names else ""))
                w._tp_opts = opts
            elif kind in ("date", "datetime"):
                w = DateEntry(form, initial.get(key), width=270, with_time=kind == "datetime")
            elif kind == "city":
                w = CityEntry(form, opts, width=270)
                if initial.get(key):
                    w.set(initial[key])
            else:
                w = entry(form, width=270, show="•" if kind == "password" else None,
                          maxlen=6 if kind == "number" else 100, allowed=DIGITS if kind == "number" else TEXT)
                if initial.get(key) is not None:
                    w.insert(0, str(initial[key]))
                if kind == "readonly":
                    w.configure(state="disabled", text_color=T.MUTED)
            w.grid(row=r, column=1, sticky="w", padx=(0, 16), pady=6)
            self.widgets[key] = (kind, w)
        form.grid_columnconfigure(1, weight=1)
        label(form, "", 4).grid(row=len(fields), column=0, pady=(0, 4))
        self.err = label(self.body, "", 12, color=T.RED, wraplength=420, justify="left")
        self.err.pack(anchor="w", pady=(8, 0))
        btns = ctk.CTkFrame(self.body, fg_color="transparent")
        btns.pack(fill="x", pady=(6, 0))
        primary_button(btns, "Сохранить", self._submit, width=130).pack(side="right")
        secondary_button(btns, "Отмена", self.destroy, width=110).pack(side="right", padx=8)

    def values(self):
        out = {}
        for key, (kind, w) in self.widgets.items():
            if kind == "combo":
                text = w.get()
                out[key] = next((i for i, t in w._tp_opts if t == text), None)
            elif kind in ("date", "datetime"):
                out[key] = w.get_text()
            else:
                out[key] = w.get()
        return out

    def _submit(self):
        try:
            result = self.on_submit(self.values()) if self.on_submit else self.values()
        except Exception as exc:
            self.err.configure(text=user_message(exc))
            return
        self.result = result if result is not None else True
        self.destroy()


def toast(widget, text, color=T.GREEN):
    root = widget.winfo_toplevel()
    t = ctk.CTkLabel(root, text=f"   {text}   ", fg_color=T.NAVY, text_color="white", corner_radius=12,
                     height=42, font=T.font(13, "bold"))
    dot = ctk.CTkFrame(t, width=8, height=8, corner_radius=4, fg_color=color)
    t.place(relx=1.0, rely=1.0, x=-24, y=-24, anchor="se")
    dot.place(x=9, rely=0.5, anchor="w")
    root.after(2600, t.destroy)


class BarChart(ctk.CTkFrame):

    def __init__(self, parent, height=260):
        super().__init__(parent, fg_color=T.CARD, corner_radius=14, border_width=1, border_color=T.BORDER)
        self.title = label(self, "", 13, "bold")
        self.title.pack(anchor="w", padx=16, pady=(12, 0))
        self.canvas = tk.Canvas(self, height=height, bg=T.CARD, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        self.data, self.fmt = [], str
        self.canvas.bind("<Configure>", lambda e: self._render_view())

    def set(self, title, data, fmt=str, color=T.ACCENT, empty="Нет данных за выбранный период"):
        self.title.configure(text=title)
        self.data, self.fmt, self.color, self.empty = data[:10], fmt, color, empty
        self._render_view()

    @staticmethod
    def _wrap(text, width, font):
        lines, cur = [], ""
        for word in str(text).split():
            cand = f"{cur} {word}".strip()
            if font.measure(cand) <= width or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines or [str(text)]

    def _render_view(self):
        c = self.canvas
        c.delete("all")
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        w = max(c.winfo_width(), 200)
        h = max(c.winfo_height(), 100)
        self.title.configure(wraplength=max(120, int(self.winfo_width() / scale) - 32))
        if not self.data:
            c.create_text(8, 24, text=getattr(self, "empty", "Нет данных за выбранный период"), anchor="w",
                          fill=T.MUTED, font=(T.FONT, -int(14 * scale)), width=w - 16)
            return
        palette = [T.ACCENT, T.NAVY_3, T.BLUE, "#7C3AED", T.AMBER, "#0891B2"]
        maxv = max(abs(float(v)) for _, v in self.data) or 1
        for size in (13, 12, 11, 10, 9):
            name_font = tkfont.Font(family=T.FONT, size=-int(size * scale))
            value_font = tkfont.Font(family=T.FONT, size=-int(size * scale), weight="bold")
            line_h = name_font.metrics("linespace")
            value_w = max(value_font.measure(self.fmt(v)) for _, v in self.data)
            name_w = max(60, w - 8 - value_w - int(12 * scale))
            rows = [(self._wrap(name, name_w, name_font), value) for name, value in self.data]
            bar_h = max(4, int(size * 0.5 * scale))
            gap = int(size * 0.7 * scale)
            need = sum(len(lines) * line_h + 2 + bar_h + gap for lines, _ in rows)
            if need <= h:
                break
        y = 2
        for i, (lines, value) in enumerate(rows):
            top = y
            for line in lines:
                c.create_text(4, y, text=line, anchor="nw", fill=T.TEXT, font=name_font)
                y += line_h
            c.create_text(w - 4, top, text=self.fmt(value), anchor="ne", fill=T.MUTED, font=value_font)
            y += 2
            length = max((w - 8) * abs(float(value)) / maxv, 2)
            col = palette[i % len(palette)] if self.color == "multi" else self.color
            if float(value) < 0:
                col = T.RED
            c.create_rectangle(4, y, 4 + length, y + bar_h, fill=col, outline="")
            y += bar_h + gap
