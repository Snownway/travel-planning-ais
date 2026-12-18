import customtkinter as ctk

import theme as T

ROLE_NAMES = {"passenger": "Пассажир", "carrier": "Перевозчик", "admin": "Администратор",
              "accountant": "Бухгалтер"}


def make_initials(name):
    words = ["".join(ch for ch in w if ch.isalnum()) for w in name.split()]
    return "".join(w[0] for w in words if w)[:2].upper()


class Brand(ctk.CTkFrame):

    def __init__(self, parent, dark=True, size=20, compact=False):
        super().__init__(parent, fg_color="transparent")
        ctk.CTkFrame(self, width=6, height=(size + 4) * (2 if compact else 1), corner_radius=3,
                     fg_color=T.ACCENT_BRIGHT).pack(side="left")
        color = "white" if dark else T.NAVY
        words = ctk.CTkFrame(self, fg_color="transparent")
        words.pack(side="left", padx=(10, 0))
        if compact:
            ctk.CTkLabel(words, text="Планирование", text_color=color, font=T.font(size, "bold"),
                         height=size + 4).pack(anchor="w")
            ctk.CTkLabel(words, text="путешествий", text_color=T.ACCENT_BRIGHT, font=T.font(size, "bold"),
                         height=size + 4).pack(anchor="w")
        else:
            ctk.CTkLabel(words, text="Планирование", text_color=color,
                         font=T.font(size, "bold")).pack(side="left")
            ctk.CTkLabel(words, text=" путешествий", text_color=T.ACCENT_BRIGHT,
                         font=T.font(size, "bold")).pack(side="left")


class Shell(ctk.CTkFrame):

    def __init__(self, master, role, user_name, pages, on_logout):
        super().__init__(master, fg_color=T.BG, corner_radius=0)
        self.pages_spec = pages
        self.pages, self.buttons, self.marks = {}, {}, {}
        self.current = None

        bar = ctk.CTkFrame(self, fg_color=T.NAVY, corner_radius=0, height=64)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        Brand(bar, size=14, compact=True).pack(side="left", padx=(22, 26))
        ctk.CTkButton(bar, text="Выйти", width=84, height=34, corner_radius=8, fg_color=T.NAVY_2,
                      hover_color=T.NAVY_3, text_color="white", font=T.font(12, "bold"),
                      command=on_logout).pack(side="right", padx=(8, 20))
        user = ctk.CTkFrame(bar, fg_color=T.NAVY_2, corner_radius=18, height=40)
        user.pack(side="right", pady=12)
        parts = user_name.split()
        initials = make_initials(user_name)
        if role in ("admin", "accountant") and len(parts) >= 2:
            user_name = parts[0] + " " + " ".join(p[0] + "." for p in parts[1:3])
        self.initials = ctk.CTkLabel(user, text=initials, width=30, height=30, corner_radius=15, fg_color=T.ACCENT,
                     text_color="white", font=T.font(11, "bold"))
        self.initials.pack(side="left", padx=(5, 8), pady=5)
        box = ctk.CTkFrame(user, fg_color="transparent")
        box.pack(side="left", padx=(0, 14))
        self.user_label = ctk.CTkLabel(box, text=user_name, text_color="white", font=T.font(12, "bold"), height=16)
        self.user_label.pack(anchor="w")
        ctk.CTkLabel(box, text=ROLE_NAMES[role], text_color="#9FB0D3", font=T.font(10), height=14).pack(anchor="w")

        nav = ctk.CTkFrame(bar, fg_color="transparent", width=1, height=1)
        nav.pack(side="left", fill="y")
        for key, caption, _ in pages:
            holder = ctk.CTkFrame(nav, fg_color="transparent", width=1, height=1)
            holder.pack(side="left", fill="y", padx=6)
            b = ctk.CTkButton(holder, text=caption, width=1, height=40, corner_radius=8, fg_color="transparent",
                              hover_color=T.NAVY_2, text_color="#C9D2E6", font=T.font(13, "bold"),
                              command=lambda k=key: self.open(k))
            b.pack(side="top", pady=(12, 0))
            mark = ctk.CTkFrame(holder, width=1, height=3, fg_color=T.NAVY, corner_radius=2)
            mark.pack(side="bottom", fill="x", padx=12, pady=(0, 6))
            self.buttons[key], self.marks[key] = b, mark

        self.area = ctk.CTkFrame(self, fg_color=T.BG, corner_radius=0)
        self.area.pack(fill="both", expand=True)
        self.open(pages[0][0])

    def set_user(self, name):
        self.user_label.configure(text=name)
        self.initials.configure(text=make_initials(name))

    def open(self, key):
        if self.current:
            self.pages[self.current].pack_forget()
            self.buttons[self.current].configure(text_color="#C9D2E6")
            self.marks[self.current].configure(fg_color=T.NAVY)
        if key not in self.pages:
            factory = next(f for k, _, f in self.pages_spec if k == key)
            self.pages[key] = factory(self.area)
        page = self.pages[key]
        page.pack(fill="both", expand=True)
        if hasattr(page, "refresh") and getattr(page, "_shown", False):
            page.refresh()
        page._shown = True
        self.buttons[key].configure(text_color="white")
        self.marks[key].configure(fg_color=T.ACCENT)
        self.current = key
        return page
