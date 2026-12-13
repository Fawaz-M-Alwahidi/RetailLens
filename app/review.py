"""Single-page A4 sales brief with vector charts and selectable text."""
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

INK, MUTED, TEAL = "#10283B", "#516678", "#007D72"
PALE, LINE, MINT = "#F1F6F8", "#D7E3E9", "#65E4CC"


def report(scope, metrics, facts, monthly, products, markets, currency):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4)
    c.setTitle("RetailLens | Sales review")
    c.setAuthor("Fawaz Mohammed Alwahidi")

    def box(x, y, w, h, fill, radius=0):
        c.setFillColor(HexColor(fill))
        c.roundRect(x, y, w, h, radius, fill=1, stroke=0)

    def text(x, y, value, size=10, color=INK, bold=False, width=520, right=False):
        font = "Helvetica-Bold" if bold else "Helvetica"
        value = " ".join(str(value).split())[:400]
        if c.stringWidth(value, font, size) > width:
            while value and c.stringWidth(value + "...", font, size) > width:
                value = value[:-1]
            value += "..."
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        (c.drawRightString if right else c.drawString)(x, y, value)

    box(0, 726, 596, 117, INK)
    for i, h in enumerate([6, 11, 16]):
        box(34+i*6, 808, 4, h, MINT, 1)
    text(58, 809, "RetailLens", 13, MINT, True)
    text(561, 810, "SALES   /   " + currency, 9, MINT, True, right=True)
    text(34, 771, "Sales & replenishment", 26, "#FFFFFF", True)
    text(34, 746, scope, 10, "#DCEAF2")
    order = [k for k in ["Net sales", "Profit", "Customers", "Products", "Markets"] if k in metrics]
    widths = [145, 145, 87, 80, 70] if len(order) == 5 else [180, 120, 117, 110]
    x = 34
    for k, w in zip(order, widths):
        box(x, 648, w-3, 60, PALE, 5)
        text(x+8, 687, k.upper(), 8, MUTED, True)
        text(x+8, 663, metrics[k], 11 if " " in metrics[k] else 14, TEAL, True, w-15)
        x += w

    text(34, 618, "Monthly net sales", 14, INK, True)
    text(561, 619, currency + "   /   " + str(len(monthly)) + " months", 9, MUTED, right=True)
    values = monthly.Revenue.tolist()
    lo, hi = min(0, min(values)), max(0, max(values))
    if hi == lo:
        hi = lo + 1
    for i in range(5):
        y = 489 + i*27
        box(109, y, 441, .6, LINE)
        text(100, y-3, f"{lo+(hi-lo)*i/4:,.2f}", 8, MUTED, width=68, right=True)
    points = [(109 + 441*i/max(1, len(values)-1), 489 + 108*(v-lo)/(hi-lo))
              for i, v in enumerate(values)]
    c.setStrokeColor(HexColor(TEAL))
    c.setLineWidth(1.8)
    for a, b in zip(points, points[1:]):
        c.line(*a, *b)
    for i in sorted(set(round(j*(len(values)-1)/5) for j in range(6))):
        x, y = points[i]
        c.setFillColor(HexColor(TEAL))
        c.circle(x, y, 2.6, stroke=0, fill=1)
        text(x-17, 470, monthly.InvoiceDate.iloc[i].strftime("%b %Y"), 8, MUTED)

    for x, title, frame in [(34, "Top products", products), (307, "Top markets", markets)]:
        text(x, 433, title, 13, INK, True)
        text(x+254, 434, "NET SALES", 8, MUTED, True, right=True)
        box(x, 424, 254, 1, TEAL)
        for i, (label, amount) in enumerate(frame.head(5).itertuples(index=False, name=None)):
            y = 405 - i*23
            if i % 2 == 0:
                box(x, y-6, 254, 22, PALE)
            text(x+6, y, label, 9, width=142)
            text(x+248, y, f"{amount:,.2f}", 9, INK, True, 98, True)

    box(34, 93, 527, 186, "#EAF7F4", 9)
    text(48, 253, "Highlights", 14, TEAL, True)
    for i, fact in enumerate(facts):
        label, _, value = fact.partition(" — ")
        y = 228 - i*23
        text(48, y, label, 9, MUTED, width=244)
        text(546, y, value, 9, INK, True, 247, True)
    text(34, 68, "Totals include returns. Growth and peak comparisons use complete calendar months.", 9, MUTED)
    box(34, 50, 527, .7, LINE)
    text(34, 30, "RetailLens    /    Fawaz Mohammed Alwahidi", 9, MUTED, True)
    text(561, 30, "01   /   01", 9, TEAL, True, right=True)
    c.save()
    return buf.getvalue()
