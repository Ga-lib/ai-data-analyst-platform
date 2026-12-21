import io
import json
import re
from html import escape

import matplotlib

matplotlib.use("Agg")  # no display needed on a server
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SEVERITY_COLORS = {"info": "#2563eb", "warning": "#d97706", "critical": "#dc2626"}
MAX_CHARTS_IN_REPORT = 6


# The built-in PDF fonts only know basic Latin characters. AI text often has
# fancy dashes, arrows and math symbols, which would show up as black squares.
_CHAR_MAP = {
    "\u2011": "-", "\u2010": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2248": "~", "\u2194": "<->", "\u2192": "->", "\u2190": "<-", "\u2265": ">=", "\u2264": "<=",
    "\u00d7": "x", "\u202f": " ", "\u00a0": " ", "\u2009": " ", "\u200b": "",
}


def _p(text) -> str:
    """Makes AI/user text safe for the PDF: no broken markup, no unsupported characters."""
    value = str(text if text is not None else "")
    for bad, good in _CHAR_MAP.items():
        value = value.replace(bad, good)
    value = value.encode("cp1252", errors="replace").decode("cp1252")
    value = escape(value)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)  # **bold** from the AI -> real bold


def _render_chart(spec: dict) -> io.BytesIO | None:
    data = spec.get("data") or []
    if not data:
        return None

    fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=110)
    kind = spec.get("chart_type")
    try:
        if kind == "histogram":
            ax.bar([d["bin"] for d in data], [d["count"] for d in data], color="#2563eb")
            ax.tick_params(axis="x", rotation=45, labelsize=7)
        elif kind == "bar":
            ax.bar([d["label"] for d in data], [d["count"] for d in data], color="#2563eb")
            ax.tick_params(axis="x", rotation=30, labelsize=8)
        elif kind == "scatter":
            ax.scatter([d["x"] for d in data], [d["y"] for d in data], color="#2563eb", s=18)
        elif kind == "line":
            ax.plot([d["date"] for d in data], [d["value"] for d in data], color="#2563eb", marker="o", markersize=3)
            ax.tick_params(axis="x", rotation=45, labelsize=7)
            if len(data) > 12:
                ax.set_xticks(range(0, len(data), max(1, len(data) // 8)))
        else:
            return None

        ax.set_title(spec.get("title", ""), fontsize=10)
        ax.set_xlabel(spec.get("x_label", ""), fontsize=8)
        ax.set_ylabel(spec.get("y_label", ""), fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        buf.seek(0)
        return buf
    finally:
        plt.close(fig)


def build_report_pdf(analysis: dict, dataset_name: str) -> bytes:
    """Builds the PDF report for one saved analysis and returns the file bytes."""
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=22, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor("#111827"), spaceBefore=14)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10, leading=14)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.grey)

    stats = analysis.get("eda_stats")
    if stats is None and analysis.get("eda_stats_json"):
        stats = json.loads(analysis["eda_stats_json"])
    anomalies = analysis.get("anomalies")
    forecast = analysis.get("forecast")

    story = [
        Paragraph("Data Analysis Report", h1),
        Paragraph(f"Dataset: {_p(dataset_name)}", body),
        Paragraph(f"Generated: {_p(str(analysis.get('completed_at') or analysis.get('created_at'))[:19])} UTC", small),
        Spacer(1, 6),
    ]

    if analysis.get("understanding_summary"):
        story += [Paragraph("Dataset overview", h2), Paragraph(_p(analysis["understanding_summary"]), body)]

    if analysis.get("insights"):
        story.append(Paragraph("Key insights", h2))
        for item in analysis["insights"]:
            color = SEVERITY_COLORS.get(item.get("severity"), "#2563eb")
            story.append(Paragraph(
                f'<font color="{color}"><b>[{_p(item.get("severity", "info")).upper()}]</b></font> '
                f'<b>{_p(item.get("title"))}</b><br/>{_p(item.get("description"))}',
                body,
            ))
            story.append(Spacer(1, 5))

    if analysis.get("eda_summary"):
        story += [Paragraph("Statistical summary", h2), Paragraph(_p(analysis["eda_summary"]), body)]

    numeric = (stats or {}).get("numerical_summary")
    if isinstance(numeric, dict) and numeric:
        header = ["Column", "Mean", "Median", "Min", "Max"]
        rows = [header]
        for col, s in numeric.items():
            rows.append([_p(col)] + [str(s.get(k, "")) for k in ("mean", "median", "min", "max")])
        table = Table(rows, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        story += [Spacer(1, 6), table]

    if anomalies is not None or analysis.get("anomaly_summary"):
        story.append(Paragraph("Anomalies", h2))
        if analysis.get("anomaly_summary"):
            story.append(Paragraph(_p(analysis["anomaly_summary"]), body))
        for o in (anomalies or {}).get("outliers", []):
            ex = ", ".join(f'row {e["row_index"]}: {e["value"]}' for e in o["examples"][:5])
            story.append(Paragraph(
                f'&bull; <b>{_p(o["column"])}</b>: {o["count"]} outlier(s), normal range '
                f'{o["normal_range"][0]} to {o["normal_range"][1]}. {_p(ex)}', body))

    if forecast and forecast.get("possible"):
        story.append(Paragraph("Forecast", h2))
        if analysis.get("forecast_summary"):
            story.append(Paragraph(_p(analysis["forecast_summary"]), body))
        for f in forecast["forecasts"]:
            story.append(Spacer(1, 6))
            story.append(Paragraph(
                f'<b>{_p(f["column"])}</b> ({_p(f["frequency"])}ly, {_p(f["method"])}): '
                f'expected change {f["change_percent"]}% ({_p(f["direction"])})', body))
            rows = [["Period", "Forecast", "Lower", "Upper"]]
            for pt in f["forecast"][:6]:
                rows.append([pt["date"], str(pt["value"]), str(pt["lower"]), str(pt["upper"])])
            table = Table(rows, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]))
            story += [Spacer(1, 3), table]

    charts = analysis.get("charts") or []
    rendered = []
    for spec in charts[:MAX_CHARTS_IN_REPORT]:
        png = _render_chart(spec)
        if png:
            rendered.append(png)
    if rendered:
        story.append(Paragraph("Charts", h2))
        for png in rendered:
            story += [Image(png, width=15 * cm, height=7.5 * cm), Spacer(1, 8)]

    if analysis.get("cleaning_recommendations"):
        story.append(Paragraph("Data cleaning recommendations", h2))
        for rec in analysis["cleaning_recommendations"]:
            story.append(Paragraph(f"&bull; {_p(rec)}", body))

    if analysis.get("errors"):
        story += [Paragraph("Notes", h2), Paragraph("Some steps did not finish: " + _p("; ".join(analysis["errors"])), small)]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm, title="Data Analysis Report")
    doc.build(story)
    return buffer.getvalue()
import io
import json
import re
from html import escape

import matplotlib

matplotlib.use("Agg")  # no display needed on a server
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SEVERITY_COLORS = {"info": "#2563eb", "warning": "#d97706", "critical": "#dc2626"}
MAX_CHARTS_IN_REPORT = 6


# The built-in PDF fonts only know basic Latin characters. AI text often has
# fancy dashes, arrows and math symbols, which would show up as black squares.
_CHAR_MAP = {
    "\u2011": "-", "\u2010": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2248": "~", "\u2194": "<->", "\u2192": "->", "\u2190": "<-", "\u2265": ">=", "\u2264": "<=",
    "\u00d7": "x", "\u202f": " ", "\u00a0": " ", "\u2009": " ", "\u200b": "",
}


def _p(text) -> str:
    """Makes AI/user text safe for the PDF: no broken markup, no unsupported characters."""
    value = str(text if text is not None else "")
    for bad, good in _CHAR_MAP.items():
        value = value.replace(bad, good)
    value = value.encode("cp1252", errors="replace").decode("cp1252")
    value = escape(value)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)  # **bold** from the AI -> real bold


def _render_chart(spec: dict) -> io.BytesIO | None:
    data = spec.get("data") or []
    if not data:
        return None

    fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=110)
    kind = spec.get("chart_type")
    try:
        if kind == "histogram":
            ax.bar([d["bin"] for d in data], [d["count"] for d in data], color="#2563eb")
            ax.tick_params(axis="x", rotation=45, labelsize=7)
        elif kind == "bar":
            ax.bar([d["label"] for d in data], [d["count"] for d in data], color="#2563eb")
            ax.tick_params(axis="x", rotation=30, labelsize=8)
        elif kind == "scatter":
            ax.scatter([d["x"] for d in data], [d["y"] for d in data], color="#2563eb", s=18)
        elif kind == "line":
            ax.plot([d["date"] for d in data], [d["value"] for d in data], color="#2563eb", marker="o", markersize=3)
            ax.tick_params(axis="x", rotation=45, labelsize=7)
            if len(data) > 12:
                ax.set_xticks(range(0, len(data), max(1, len(data) // 8)))
        else:
            return None

        ax.set_title(spec.get("title", ""), fontsize=10)
        ax.set_xlabel(spec.get("x_label", ""), fontsize=8)
        ax.set_ylabel(spec.get("y_label", ""), fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        buf.seek(0)
        return buf
    finally:
        plt.close(fig)


def build_report_pdf(analysis: dict, dataset_name: str) -> bytes:
    """Builds the PDF report for one saved analysis and returns the file bytes."""
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=22, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor("#111827"), spaceBefore=14)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10, leading=14)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.grey)

    stats = analysis.get("eda_stats")
    if stats is None and analysis.get("eda_stats_json"):
        stats = json.loads(analysis["eda_stats_json"])
    anomalies = analysis.get("anomalies")

    story = [
        Paragraph("Data Analysis Report", h1),
        Paragraph(f"Dataset: {_p(dataset_name)}", body),
        Paragraph(f"Generated: {_p(str(analysis.get('completed_at') or analysis.get('created_at'))[:19])} UTC", small),
        Spacer(1, 6),
    ]

    if analysis.get("understanding_summary"):
        story += [Paragraph("Dataset overview", h2), Paragraph(_p(analysis["understanding_summary"]), body)]

    if analysis.get("insights"):
        story.append(Paragraph("Key insights", h2))
        for item in analysis["insights"]:
            color = SEVERITY_COLORS.get(item.get("severity"), "#2563eb")
            story.append(Paragraph(
                f'<font color="{color}"><b>[{_p(item.get("severity", "info")).upper()}]</b></font> '
                f'<b>{_p(item.get("title"))}</b><br/>{_p(item.get("description"))}',
                body,
            ))
            story.append(Spacer(1, 5))

    if analysis.get("eda_summary"):
        story += [Paragraph("Statistical summary", h2), Paragraph(_p(analysis["eda_summary"]), body)]

    numeric = (stats or {}).get("numerical_summary")
    if isinstance(numeric, dict) and numeric:
        header = ["Column", "Mean", "Median", "Min", "Max"]
        rows = [header]
        for col, s in numeric.items():
            rows.append([_p(col)] + [str(s.get(k, "")) for k in ("mean", "median", "min", "max")])
        table = Table(rows, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        story += [Spacer(1, 6), table]

    if anomalies is not None or analysis.get("anomaly_summary"):
        story.append(Paragraph("Anomalies", h2))
        if analysis.get("anomaly_summary"):
            story.append(Paragraph(_p(analysis["anomaly_summary"]), body))
        for o in (anomalies or {}).get("outliers", []):
            ex = ", ".join(f'row {e["row_index"]}: {e["value"]}' for e in o["examples"][:5])
            story.append(Paragraph(
                f'&bull; <b>{_p(o["column"])}</b>: {o["count"]} outlier(s), normal range '
                f'{o["normal_range"][0]} to {o["normal_range"][1]}. {_p(ex)}', body))

    charts = analysis.get("charts") or []
    rendered = []
    for spec in charts[:MAX_CHARTS_IN_REPORT]:
        png = _render_chart(spec)
        if png:
            rendered.append(png)
    if rendered:
        story.append(Paragraph("Charts", h2))
        for png in rendered:
            story += [Image(png, width=15 * cm, height=7.5 * cm), Spacer(1, 8)]

    if analysis.get("cleaning_recommendations"):
        story.append(Paragraph("Data cleaning recommendations", h2))
        for rec in analysis["cleaning_recommendations"]:
            story.append(Paragraph(f"&bull; {_p(rec)}", body))

    if analysis.get("errors"):
        story += [Paragraph("Notes", h2), Paragraph("Some steps did not finish: " + _p("; ".join(analysis["errors"])), small)]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm, title="Data Analysis Report")
    doc.build(story)
    return buffer.getvalue()
