"""Простой план на неделю по четырём полным неделям наблюдений."""
from collections import Counter
from datetime import date, timedelta
from math import ceil
from threading import Lock

# Параллельные запросы Streamlit не должны менять шрифт друг другу.
_pdf_lock = Lock()


def weekly(days, start, observed_from):
    """start — первый день прогноза. Неполные недели не учитываем."""
    weeks = min(4, max(0, (start - observed_from).days // 7))
    if not weeks:
        return None
    left = (start - timedelta(weeks=weeks)).isoformat()
    return sum(left <= day < start.isoformat() for day in days) / weeks


def backtest(days, end):
    """Четыре непересекающиеся недели, до каждой доступны 28 дней."""
    if not days:
        return []
    first = date.fromisoformat(min(days))
    checks = []
    for offset in range(4, 0, -1):
        day = end - timedelta(weeks=offset)
        if (day - first).days < 28:
            continue
        estimate = weekly(days, day, first)
        actual = sum(day.isoformat() <= x < (day + timedelta(weeks=1)).isoformat() for x in days)
        checks.append((day.isoformat(), estimate, actual, abs(actual-estimate)))
    return checks


def stock_plan(books, loans, requests, start, duration=14, weeks=4):
    """Один запрос на билет, название и день. Повторный визит в другой день считается отдельно."""
    left = (start - timedelta(weeks=weeks)).isoformat()
    right = start.isoformat()
    issued = {(x["issued"],x["reader_id"],x["book_id"]) for x in loans if left <= x["issued"] < right}
    missed = {(x["day"],x["reader_id"],x["book_id"]) for x in requests if left <= x["day"] < right} - issued
    counts = Counter(k for _,_,k in issued)
    refusals = Counter(k for _,_,k in missed)
    rows = []
    for b in books:
        k = b["id"]
        demand = counts[k] + refusals[k]
        if not demand:
            continue
        required = ceil(demand * duration / (7 * weeks))
        rows.append({"Автор":b["author"] or "Не указан","Название":b["title"],
                     "Выдано":counts[k],"Не хватило":refusals[k],"В фонде":b["copies"],
                     "В неделю":demand/weeks,"Докупить":max(0,required-b["copies"])})
    return sorted(rows,key=lambda x:(-x["Докупить"],-x["Не хватило"],-x["В неделю"],x["Название"]))


def example():
    import json
    from pathlib import Path
    data=json.loads((Path(__file__).parent/"data/staff_seed.json").read_text(encoding="utf-8-sig"))
    books=[dict(id=b[0],title=b[1],author=b[2],copies=b[5]) for b in data["books"]]
    loans=[dict(issued=x[3],reader_id=x[2],book_id=x[1]) for x in data["loans"]]
    days=[x["issued"] for x in loans]
    start=date(2026,9,1)
    return weekly(days,start,date.fromisoformat(min(days))),backtest(days,start),stock_plan(books,loans,[],start)


def order_pdf(items, today, start, duration, weeks, source):
    """Печатная заявка по отобранным позициям плана. В базу ничего не записывается."""
    from io import BytesIO
    from matplotlib import rc_context
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure
    from matplotlib.font_manager import FontProperties, findfont
    from matplotlib.patches import Rectangle
    from PIL import ImageFont

    items = [r for r in items if r["Докупить"] > 0]
    if not items:
        raise ValueError("Нет книг для заказа.")
    width, height = 210 * 72 / 25.4, 297 * 72 / 25.4
    font = ImageFont.truetype(findfont(FontProperties(family="DejaVu Sans")), 40)

    def wrap(value, limit):
        lines, line = [], ""
        for word in str(value).split():
            if line and font.getlength(line + " " + word) > limit * 4:
                lines.append(line)
                line = ""
            for char in (" " if line else "") + word:
                if font.getlength(line + char) > limit * 4:
                    lines.append(line)
                    line = ""
                line += char
        return lines + [line]

    # На каждом листе оставляем место под итог, подпись и номер страницы.
    pages = [[]]
    y = 188
    for number, row in enumerate(items, 1):
        book = wrap(row["Название"], 213)
        author = wrap(row["Автор"], 109)
        h = max(29, 13 * max(len(book), len(author)) + 14)
        if y + h > 697:
            pages.append([])
            y = 188
        pages[-1].append((number, row, book, author, y, h))
        y += h

    ink, teal, muted = "#102840", "#04695f", "#465d70"
    right = width - 36
    total = sum(r["Докупить"] for r in items)
    first, last = start - timedelta(weeks=weeks), start - timedelta(days=1)
    out = BytesIO()
    with _pdf_lock, rc_context({"pdf.fonttype": 42}), PdfPages(out, metadata={"Title": "Заявка на закупку книг"}) as pdf:
        for page_no, page in enumerate(pages, 1):
            fig = Figure(figsize=(width / 72, height / 72))
            ax = fig.add_axes((0, 0, 1, 1), xlim=(0, width), ylim=(height, 0))
            ax.set_axis_off()

            def text(x, y, label, size=10, color=ink, bold=False, align="left"):
                ax.text(x, y, str(label), fontsize=size, color=color, ha=align, va="top",
                        family="DejaVu Sans", weight="bold" if bold else "normal", parse_math=False)

            def rule(y):
                ax.plot([36, right], [y, y], color="#bbcdd1", linewidth=0.65)

            text(36, 34, "УМНАЯ БИБЛИОТЕКА", 10, teal, True)
            text(right, 34, f"Дата заявки   {today:%d.%m.%Y}", 10, muted, align="right")
            text(36, 58, "Заявка на закупку книг", 21, ink, True)
            text(36, 94, source, 10, teal, True)
            text(36, 114, f"Период спроса   {first:%d.%m.%Y} – {last:%d.%m.%Y}", 10, muted)
            text(right, 114, f"Срок выдачи, дней   {duration}", 10, muted, align="right")
            ax.add_patch(Rectangle((36, 151), right-36, 37, color=ink))
            for x, label in [(44, "№"), (73, "Автор"), (194, "Название книги")]:
                text(x, 164, label, 9, "white", True)
            for x, label in [(440, "В фонде"), (484, "Нужно"), (551, "Заказать")]:
                text(x, 164, label, 8, "white", True, "right")
            for number, row, book, author, y, h in page:
                text(44, y+8, number, 9, muted)
                for x, lines in [(73, author), (194, book)]:
                    for k, line in enumerate(lines):
                        text(x, y+8+13*k, line)
                have, qty = row["В фонде"], row["Докупить"]
                text(440, y+8, have, align="right")
                text(484, y+8, have + qty, align="right")
                text(551, y+8, qty, 11, teal, True, "right")
                rule(y+h)
            if page_no == len(pages):
                text(36, y+h+16, f"Наименований   {len(items)}", 11, ink, True)
                text(right, y+h+16, f"Всего к заказу, экз.   {total}", 12, teal, True, "right")
                text(36, 754, "Руководитель библиотеки", 10)
                text(198, 754, "____________________       __________________________")
                text(224, 772, "Подпись", 8, muted)
                text(378, 772, "Расшифровка подписи", 8, muted)
            rule(793)
            text(36, 802, "Количество указано в экземплярах.", 8, muted)
            text(right, 802, f"Лист {page_no} из {len(pages)}", 8, muted, align="right")
            pdf.savefig(fig, bbox_inches=None)
    return out.getvalue()
