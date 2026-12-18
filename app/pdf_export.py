import os
from datetime import datetime

from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#14213D")
ACCENT = colors.HexColor("#059669")
LIGHT = colors.HexColor("#F3F5FA")

_FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]
_registered = False


def _fonts():
    global _registered
    if not _registered:
        for regular, bold in _FONT_CANDIDATES:
            if os.path.exists(regular) and os.path.exists(bold):
                pdfmetrics.registerFont(TTFont("TP", regular))
                pdfmetrics.registerFont(TTFont("TP-Bold", bold))
                _registered = True
                break
        else:
            raise RuntimeError("Не найден шрифт с кириллицей для PDF")
    return "TP", "TP-Bold"


def _styles():
    reg, bold = _fonts()
    return {
        "brand": ParagraphStyle("brand", fontName=bold, fontSize=10, textColor=ACCENT),
        "title": ParagraphStyle("title", fontName=bold, fontSize=17, leading=21, textColor=NAVY),
        "meta": ParagraphStyle("meta", fontName=reg, fontSize=9.5, leading=13, textColor=colors.HexColor("#5B6475")),
        "cell": ParagraphStyle("cell", fontName=reg, fontSize=9, leading=11),
        "total": ParagraphStyle("total", fontName=bold, fontSize=11, leading=14, textColor=NAVY),
    }


def report_pdf_stream(path, title, columns, rows, d1, d2, total_text, author, chart_data=None, progress=None,
                      widths=None):
    from reportlab.lib.utils import simpleSplit
    from reportlab.graphics import renderPDF
    from reportlab.pdfgen import canvas

    reg, bold = _fonts()
    page_w, page_h = landscape(A4) if len(columns) > 4 else A4
    left, right, top, bottom = 16 * mm, 16 * mm, 14 * mm, 16 * mm
    width = page_w - left - right
    weights = list(widths or [1] * len(columns))[:len(columns)]
    weights += [1] * (len(columns) - len(weights))
    col_w = [width * w / sum(weights) for w in weights]
    col_x = [left + sum(col_w[:i]) for i in range(len(columns))]
    size, head_size, leading, pad = 8.5, 8.5, 10.5, 3
    grid = colors.HexColor("#DDE3EE")
    c = canvas.Canvas(path, pagesize=(page_w, page_h), pageCompression=1)
    c.setTitle(title)
    c.setAuthor(author)
    state = {"page": 1, "y": 0.0}

    def wrap(text, font, fsize, w):
        out = []
        for part in str(text).split("\n"):
            for line in simpleSplit(part, font, fsize, w) or [""]:
                while pdfmetrics.stringWidth(line, font, fsize) > w and len(line) > 1:
                    cut = len(line) - 1
                    while cut > 1 and pdfmetrics.stringWidth(line[:cut], font, fsize) > w:
                        cut -= 1
                    out.append(line[:cut])
                    line = line[cut:]
                out.append(line)
        return out or [""]

    head_lines = [wrap(name, bold, head_size, col_w[i] - 2 * pad) for i, name in enumerate(columns)]
    head_h = max(len(x) for x in head_lines) * leading + 2 * pad + 2

    def footer():
        c.setFont(reg, 8)
        c.setFillColor(colors.HexColor("#8A93A6"))
        c.drawString(left, bottom - 9 * mm + 2, f"{title} · {d1:%d.%m.%Y} — {d2:%d.%m.%Y}")
        c.drawRightString(page_w - right, bottom - 9 * mm + 2, f"Страница {state['page']}")

    def header_row():
        y = state["y"] - head_h
        c.setFillColor(NAVY)
        c.rect(left, y, width, head_h, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont(bold, head_size)
        for i, lines in enumerate(head_lines):
            for k, line in enumerate(lines):
                c.drawString(col_x[i] + pad, y + head_h - pad - leading * (k + 1) + 2.5, line)
        state["y"] = y

    def new_page():
        footer()
        c.showPage()
        state["page"] += 1
        state["y"] = page_h - top
        header_row()

    y = page_h - top
    c.setFont(bold, 10)
    c.setFillColor(ACCENT)
    c.drawString(left, y - 10, "АИС «Планирование путешествий»")
    c.setFillColor(NAVY)
    title_lines = simpleSplit(title, bold, 17, width)
    for k, line in enumerate(title_lines):
        c.setFont(bold, 17)
        c.drawString(left, y - 32 - 20 * k, line)
    c.setFont(reg, 9.5)
    c.setFillColor(colors.HexColor("#5B6475"))
    meta = (f"Период: {d1:%d.%m.%Y} — {d2:%d.%m.%Y}. Сформировал: {author}. "
            f"Дата формирования: {datetime.now():%d.%m.%Y %H:%M}")
    meta_lines = simpleSplit(meta, reg, 9.5, width)
    base = y - 48 - 20 * (len(title_lines) - 1)
    for k, line in enumerate(meta_lines):
        c.drawString(left, base - 12 * k, line)
    state["y"] = base - 12 * (len(meta_lines) - 1) - 12
    header_row()

    count = 0
    for r in rows:
        cells = [wrap("" if v is None else v, reg, size, col_w[i] - 2 * pad) for i, v in enumerate(r)]
        row_h = max(len(x) for x in cells) * leading + 2 * pad
        if state["y"] - row_h < bottom:
            new_page()
        y = state["y"] - row_h
        if count % 2:
            c.setFillColor(LIGHT)
            c.rect(left, y, width, row_h, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#18202F"))
        c.setFont(reg, size)
        for i, lines in enumerate(cells):
            for k, line in enumerate(lines):
                c.drawString(col_x[i] + pad, y + row_h - pad - leading * (k + 1) + 2.5, line)
        c.setStrokeColor(grid)
        c.setLineWidth(0.4)
        c.line(left, y, left + width, y)
        state["y"] = y
        count += 1
        if progress and count % 500 == 0:
            progress(count)
    if progress:
        progress(count)

    lines = []
    for part in str(total_text).split("\n"):
        lines += simpleSplit(part, bold, 11, width)
    need = 14 * len(lines) + 16
    if state["y"] - need < bottom:
        footer()
        c.showPage()
        state["page"] += 1
        state["y"] = page_h - top
    y = state["y"] - 18
    c.setFont(bold, 11)
    c.setFillColor(NAVY)
    for line in lines:
        c.drawString(left, y, line)
        y -= 14
    if chart_data:
        d = _chart(chart_data[:10], width, reg)
        if y - d.height - 10 < bottom:
            footer()
            c.showPage()
            state["page"] += 1
            y = page_h - top
        renderPDF.draw(d, c, left, y - d.height - 6)
    footer()
    c.save()
    return count


def _chart(data, width, font):
    n = len(data)
    h = 30 * n + 30
    d = Drawing(width, h)
    ch = HorizontalBarChart()
    ch.x, ch.y, ch.width, ch.height = 150, 10, width - 200, h - 25
    ch.data = [[float(v) for _, v in reversed(data)]]
    from reportlab.lib.utils import simpleSplit
    names = ["\n".join(simpleSplit(str(k), font, 8, 170)) for k, _ in reversed(data)]
    ch.categoryAxis.categoryNames = names
    label_w = max(pdfmetrics.stringWidth(line, font, 8) for n in names for line in n.split("\n")) + 12
    ch.x = min(max(60, label_w), 190)
    ch.width = width - ch.x - 50
    ch.categoryAxis.labels.fontName = font
    ch.categoryAxis.labels.fontSize = 8
    ch.valueAxis.labels.fontName = font
    ch.valueAxis.labels.fontSize = 7
    ch.valueAxis.valueMin = min(0, min(ch.data[0], default=0))
    ch.bars[0].fillColor = ACCENT
    ch.bars[0].strokeColor = None
    d.add(ch)
    return d


def ticket_pdf(path, r):
    from reportlab.graphics.barcode import createBarcodeDrawing
    import tickets as TK

    st = _styles()
    reg, bold = _fonts()
    number = TK.ticket_number(r["id"])
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"Электронный билет / E-ticket {number}")
    W = A4[0] - 36 * mm
    lbl = ParagraphStyle("lbl", fontName=reg, fontSize=7.5, leading=9, textColor=colors.HexColor("#6A7489"))
    val = ParagraphStyle("val", fontName=bold, fontSize=11, leading=13, textColor=colors.HexColor("#18202F"))
    sub = ParagraphStyle("sub", fontName=reg, fontSize=8.5, leading=10, textColor=colors.HexColor("#5B6475"))
    big = ParagraphStyle("big", fontName=bold, fontSize=19, leading=23, textColor=NAVY)
    big_r = ParagraphStyle("bigr", parent=big, alignment=2)
    sub_r = ParagraphStyle("subr", parent=sub, alignment=2)
    white = ParagraphStyle("w", fontName=bold, fontSize=11, leading=14, textColor=colors.white)
    white_r = ParagraphStyle("wr", parent=white, alignment=2)

    def cell(ru_label, en_label, value, value_en=""):
        parts = [Paragraph(f"{ru_label} / {en_label}".upper(), lbl), Paragraph(str(value), val)]
        if value_en and value_en != value:
            parts.append(Paragraph(value_en, sub))
        return parts

    def block(title, cells, cols):
        rows = [cells[i:i + cols] for i in range(0, len(cells), cols)]
        rows = [row + [""] * (cols - len(row)) for row in rows]
        t = Table([[Paragraph(title, ParagraphStyle("bt", fontName=bold, fontSize=9, textColor=ACCENT))]
                   + [""] * (cols - 1)] + rows, colWidths=[W / cols] * cols)
        t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8),
                               ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                               ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#DDE3EE"))]))
        return t

    head = Table([[Paragraph("ЭЛЕКТРОННЫЙ БИЛЕТ · E-TICKET", white),
                   Paragraph(f"№ {number}", white_r)]], colWidths=[W * 0.65, W * 0.35])
    head.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("PADDING", (0, 0), (-1, -1), 9)]))
    brand = Paragraph("АИС «Планирование путешествий» · Travel Planning Service", st["brand"])

    frm, to = r["route_name_at_moment"].split(" — ")
    route = Table([[Paragraph(frm, big), Paragraph("→", big), Paragraph(to, big_r)],
                   [Paragraph(TK.translit(frm).upper(), sub), "", Paragraph(TK.translit(to).upper(), sub_r)],
                   [Paragraph(f"Отправление / Departure: {r['departure_at']:%d.%m.%Y %H:%M}", sub), "",
                    Paragraph(f"Прибытие / Arrival: {r['arrival_at']:%d.%m.%Y %H:%M}", sub_r)]],
                  colWidths=[W * 0.45, W * 0.1, W * 0.45])
    route.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "CENTER"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))

    passenger = block("ПАССАЖИР · PASSENGER", [
        cell("Фамилия, имя, отчество", "Full name", r["traveler"], TK.translit(r["traveler"]).upper()),
        cell("Дата рождения", "Date of birth", f"{r['birth_date']:%d.%m.%Y}"),
        cell("Документ", "Identity document", r["doc_type"], TK.en(r["doc_type"])),
        cell("Серия и номер документа", "Document number", r["doc_number"]),
    ], 2)
    price = f"{float(r['price_at_moment']):,.2f} ₽".replace(",", " ")
    paid = (f"{r['method']}, {r['paid_at']:%d.%m.%Y %H:%M}" if r.get("method") and r.get("paid_at")
            else "не оплачено")
    paid_en = (f"{TK.en(r['method'])}, {r['paid_at']:%d.%m.%Y %H:%M}" if r.get("method") and r.get("paid_at")
               else "not paid")
    trip = block("ПОЕЗДКА · TRIP", [
        cell("Рейс", "Trip No.", r["trip_number"]),
        cell("Перевозчик", "Carrier", r["carrier"], TK.translit(r["carrier"])),
        cell("Вид транспорта", "Transport", r["transport"], TK.en(r["transport"])),
        cell("Место", "Seat", str(r["seat_number"])),
        cell("Класс места", "Seat class", r["seat_class"], TK.en(r["seat_class"])),
        cell("Стоимость", "Price", price, price.replace("₽", "RUB")),
        cell("Статус", "Status", r["status"], TK.en(r["status"])),
        cell("Оплата", "Payment", paid, paid_en),
        cell("Транспортное средство", "Vehicle", r.get("model") or "—", TK.translit(r.get("model") or "")),
    ], 3)

    barcode = createBarcodeDrawing("Code128", value=number, barHeight=13 * mm, barWidth=0.36 * mm,
                                   humanReadable=True, fontName=reg, fontSize=8)
    num_style = ParagraphStyle("num", fontName=bold, fontSize=13, leading=16, textColor=NAVY)
    top = Table([[[brand, Spacer(1, 6), Paragraph("НОМЕР БИЛЕТА / TICKET NUMBER", lbl), Paragraph(number, num_style),
                   Paragraph(f"Дата оформления / Issued: {r['created_at']:%d.%m.%Y %H:%M}", sub)], barcode]],
                colWidths=[W - barcode.width, barcode.width])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                             ("TOPPADDING", (0, 0), (-1, -1), 0)]))
    note = Paragraph(
        "Предъявите билет и указанный в нём документ, удостоверяющий личность, при посадке. Детям до 14 лет "
        "билет оформляется по свидетельству о рождении.<br/>"
        "Please present this ticket and the identity document indicated above at boarding. Children under 14 "
        "travel on a birth certificate.", st["meta"])
    doc.build([top, Spacer(1, 10), head, Spacer(1, 12), route, Spacer(1, 12), passenger, Spacer(1, 8), trip,
               Spacer(1, 14), note])
