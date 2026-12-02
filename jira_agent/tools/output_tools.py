"""Diagramme und Datei-Exporte. Ergebnisse liegen nur im Speicher des Nutzers und laufen ab.

Die Daten holt das Tool selbst (JQL bzw. hochgeladene Tabelle) – das Modell kann keine Zahlen erfinden.
Rückgabe enthält "markdown" (Bild bzw. Download-Link), das der Agent unverändert ausgibt.
"""
from __future__ import annotations

import csv
import io
import re
import math
import threading
from typing import Literal

from jira_agent import CFG
from jira_agent.tools import ToolContext, tool
from jira_agent.tools.jira_tools import export_issues

_EXPORT_ROWS = int(CFG["data"]["export_row_limit"])
_MAX_POINTS = 50
_CHART_LOCK = threading.RLock()
_NAME_RE = re.compile(r"[^A-Za-z0-9_\-]+")


def _safe_name(name: str, ext: str) -> str:
    base = _NAME_RE.sub("_", name or "").strip("_")[:60] or "export"
    return f"{base}.{ext}"


def _num(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def chart_from_result(files, res: dict, chart_type: str, x: str, y: str, title: str = "") -> dict:
    """Shared renderer; Matplotlib is serialized and every figure is closed on failure."""
    cols = res["columns"]
    if x not in cols or y not in cols:
        raise ValueError(f"Columns {x!r}/{y!r} not in the result. Available: {cols}")
    xi, yi = cols.index(x), cols.index(y)
    points = [(row[xi], _num(row[yi])) for row in res["rows"] if _num(row[yi]) is not None]
    ignored = len(res["rows"])-len(points)
    if not points:
        raise ValueError(f"Column {y!r} contains no finite numbers.")
    cut = len(points) > _MAX_POINTS
    points = points[:_MAX_POINTS]
    labels, values = [str(p[0]) for p in points], [p[1] for p in points]
    with _CHART_LOCK:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=120)
        try:
            if chart_type == "bar": ax.bar(labels,values)
            elif chart_type == "line": ax.plot(labels,values,marker="o")
            elif chart_type == "scatter":
                xs = [_num(p[0]) for p in points]
                if any(v is None for v in xs):
                    raise ValueError(f"For scatter, {x!r} must be numeric.")
                ax.scatter(xs,values)
            elif chart_type == "pie":
                if any(v < 0 for v in values) or sum(values) <= 0:
                    raise ValueError("Pie charts require nonnegative values and a positive sum.")
                ax.pie(values,labels=labels,autopct="%1.0f%%")
            else: raise ValueError("chart_type must be bar, line, pie or scatter.")
            ax.set_title(title or f"{y} by {x}")
            if chart_type != "pie":
                ax.set_xlabel(x); ax.set_ylabel(y)
                if chart_type in ("bar","line"):
                    plt.setp(ax.get_xticklabels(),rotation=45,ha="right")
            fig.tight_layout()
            buf=io.BytesIO(); fig.savefig(buf,format="png")
        finally:
            plt.close(fig)
    url=files.put(_safe_name(title or "chart","png"),"image/png",buf.getvalue())
    return {"markdown":f"![{title or 'Chart'}]({url})","punkte":len(points),
            "gekuerzt":cut or bool(res.get("truncated")),"ausgelassene_werte":ignored}


@tool(needs=["jira", "files"])
def export_file(ctx: ToolContext, query: str, format: Literal["csv", "xlsx"], filename: str = "",
                start_at: int = 0) -> dict:
    """Exports Jira issues as a CSV or Excel file for download, across all result pages up to the configured
    export limit.

    query: JQL
    format: file format
    filename: file name without extension
    start_at: zero-based result position; use next_start_at for additional files"""
    res = export_issues(ctx.jira, query, _EXPORT_ROWS, start_at)
    columns = ["key", "summary", "status", "priority", "components", "assignee", "updated"]
    rows = [[", ".join(i[c]) if isinstance(i.get(c), list) else i.get(c) for c in columns] for i in res["issues"]]
    result = export_result(ctx.files, columns, rows, format, filename or "export_jql")
    return {**result, "truncated": bool(res.get("truncated")),
            **{k: res.get(k) for k in ("total", "start_at", "next_start_at", "warning", "query", "snapshot")}}


def export_result(files, columns: list, rows: list, format: str, filename: str) -> dict:
    """Create download files from actual results, shared by Jira/upload tools."""
    if format == "csv":
        text = io.StringIO()
        writer = csv.writer(text, delimiter=";")   # Semikolon: öffnet sich in deutschem Excel korrekt
        def csv_value(value):
            if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
                return "'"+value
            return value
        writer.writerow([csv_value(v) for v in columns])
        writer.writerows([csv_value(v) for v in row] for row in rows)
        data, mime = text.getvalue().encode("utf-8-sig"), "text/csv"
    elif format == "xlsx":
        from openpyxl import Workbook
        from openpyxl.cell import WriteOnlyCell

        wb = Workbook(write_only=True)
        ws = wb.create_sheet("Data")
        def cells(row):
            result=[]
            for value in row:
                cell=WriteOnlyCell(ws,value="" if value is None else value)
                if isinstance(value,str): cell.data_type="s"
                result.append(cell)
            return result
        ws.append(cells(columns))
        for row in rows:
            ws.append(cells(row))
        buf = io.BytesIO()
        wb.save(buf)
        data = buf.getvalue()
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise ValueError("format must be csv or xlsx.")

    name = _safe_name(filename, format)
    url = files.put(name, mime, data)
    return {"markdown": f"[Download {name}]({url})", "zeilen": len(rows),
            "hint": "Text cells remain text; CSV formula prefixes are escaped with a leading apostrophe."}
