from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

teal = colors.HexColor("#086E65")
ink = colors.HexColor("#163543")
for path in [
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]:
    if Path(path).exists():
        pdfmetrics.registerFont(TTFont("Local", path))
        break


def plot(rows, key, title):
    d = Drawing(480, 105)
    pts = [(v["days"], v[key]) for v in rows]
    a, b = pts[0][0], pts[-1][0]
    lo, hi = min(y for _, y in pts), max(y for _, y in pts)
    d.add(String(0, 90, title, fontSize=11, fillColor=ink))
    prev = None
    for x, y in pts:
        pt = (
            45 + (x - a) * 395 / max(1, b - a),
            25 + 47 * (y - lo) / max(0.1, hi - lo),
        )
        if prev:
            d.add(Line(*prev, *pt, strokeColor=teal))
        d.add(Circle(*pt, 3, fillColor=teal, strokeColor=teal))
        prev = pt
    for y, t in [(25, lo), (72, hi)]:
        if y == 72 and hi == lo:
            continue
        d.add(String(0, y, str(t), fontSize=9))
    d.add(
        String(
            45, 4, f"Age in days    {a}" + (f" to {b}" if a != b else ""), fontSize=9
        )
    )
    return d


def report(p, rows, plans, labels, ml, trend):
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=48,
        rightMargin=48,
        topMargin=52,
        bottomMargin=55,
        title="GrowthAid assessment",
    )
    styles = getSampleStyleSheet()
    if "Local" in pdfmetrics.getRegisteredFontNames():
        styles["BodyText"].fontName = "Local"
    styles["BodyText"].leading = 15
    styles["Heading2"].textColor = teal
    parts = []

    def line(t, style="BodyText"):
        parts.append(Paragraph(escape(str(t)), styles[style]))

    v = rows[-1]
    line("GrowthAid AI   /   Growth assessment", "Heading2")
    line(
        f"GA-{p['id']:05d}   |   {p['name']}   |   Born {p['dob']}   |   "
        + ("Male" if p["sex"] == 1 else "Female")
    )
    line(f"Latest visit   {v['day']}    /    {v['days']} days", "Heading2")
    line(
        f"{v['kg']} kg   |   {v['cm']} cm ({v['posture']})   |   Standardized {v['size']} cm   |   BMI {v['bmi'] or 'withheld'}"
    )
    vals = [["WHO indicator", "Z", "Percentile", "Screening"]]
    for k, i in v["indicators"].items():
        vals.append(
            [
                labels[k],
                str(i["z"] if i["z"] != None else "-"),
                str(i["pct"] if i["pct"] != None else "-"),
                i["label"],
            ]
        )
    t = Table(vals, colWidths=[145, 55, 70, 205], rowHeights=23)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ink),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    parts.extend([Spacer(1, 10), t])
    line(" / ".join(v["warnings"]) or "No current screening flags.")
    line("Recorded growth", "Heading2")
    parts.extend(
        [
            plot(rows, "kg", "Weight (kg)"),
            plot(rows, "size", "Standardized length / height (cm)"),
        ]
    )
    line(
        "WHO 2006 screening only. Confirm measurements and seek clinical review. Weight may be misleading with oedema."
    )
    for flag in trend.get("flags", []):
        line(flag + " - review with clinician")
    for unit,mid,lo,hi in trend.get("ranges", []):
        line(f"30-day scenario {mid} {unit} ({lo} to {hi} by recent rates). Unvalidated.")
    for point in trend.get("horizons",[]):
        line(f"Constant WHO Z scenario at +{point['days']} days: {point['kg']} kg, {point['size']} cm. Illustration only.")
    if ml["scores"]:
        line("Survey estimates / " + ml["version"], "Heading2")
        line("Bangladesh 2022, current profile at latest visit age. Research estimates only. Never use for triage.")
        for s in ml["scores"]:
            if s["name"]=="Wasting":
                continue
            line(f"{s['name']} {s['probability']}% - {s['band']} relative to survey scores (test AUC {s['auc']:.3f})")
        if ml["missing"]:
            line("Imputed: " + ", ".join(ml["missing"]))
    line("Follow-up", "Heading2")
    if ml.get("message"):
        line(ml["message"])
    if not plans:
        line("No follow-up recorded.")
    for a in plans:
        line(
            f"{a['due']} | {a['plan']} | "
            + (
                f"Closed {a['completed']} {a['outcome']}"
                if a["completed"]
                else "Pending"
            )
        )
    line("Clinical notes", "Heading2")
    for row in reversed(rows):
        line(
            f"{row['day']} | {row['kg']} kg | {row['cm']} cm | {row['note'] or 'No notes'}"
        )
        if row["warnings"]:
            line(" / ".join(row["warnings"]) + " | " + (row["ack"] or "Review pending"))

    def footer(c, doc):
        c.setFont("Helvetica", 9)
        c.drawString(
            52,
            28,
            f"CONFIDENTIAL    /    Evaluation only     GA-{p['id']:05d}                                      Page {doc.page}",
        )

    doc.build(parts, onFirstPage=footer, onLaterPages=footer)
    buf.seek(0)
    return buf

def family_report(p,rows,plans,guidance):
    """Only include family-visible measurements and shared instructions."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf,pagesize=A4,title="Family growth summary")
    styles = getSampleStyleSheet()
    if "Local" in pdfmetrics.getRegisteredFontNames():
        for key in ("Heading1","Heading2","BodyText"):
            styles[key].fontName = "Local"
    parts = []

    def line(text,key="BodyText"):
        parts.append(Paragraph(escape(str(text)),styles[key]))

    line("GrowthAid · Family summary","Heading1")
    line(p["name"])
    line("Recorded measurements","Heading2")
    for v in rows:
        line(f"{v['day']}   /   {v['kg']} kg   /   {v['cm']} cm")
    line("Discuss with your care team","Heading2")
    for text in guidance:
        line(text)
    for plan in plans:
        if not plan["completed"]:
            line(plan["due"]+" · "+plan["plan"])
    line("Education only. Seek clinical review for growth concerns. WHO infant and young child feeding guidance.")
    doc.build(parts)
    buf.seek(0)
    return buf
