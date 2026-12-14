"""Geração dos relatórios em Excel (.xlsx), HTML e CSV."""

from __future__ import annotations

import csv
import html
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .models import ReportData

BRL_FORMAT = 'R$ #,##0.00'


def _brl(value: Decimal) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _period(report: ReportData) -> str:
    if report.period_start and report.period_end:
        return (
            f"{report.period_start.strftime('%d/%m/%Y')} a "
            f"{report.period_end.strftime('%d/%m/%Y')}"
        )
    return "sem registros válidos"


def write_xlsx(report: ReportData, path: Path) -> Path:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError(
            "openpyxl não instalado: rode 'pip install -r requirements.txt' "
            "ou gere o relatório em HTML/CSV."
        ) from exc

    workbook = Workbook()
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F4E79")
    title_font = Font(bold=True, size=14)

    def add_sheet(title, headers, rows, money_columns=(), widths=None):
        sheet = workbook.create_sheet(title)
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = header_font
            cell.fill = header_fill
        for row in rows:
            sheet.append(row)
        for column in money_columns:
            for cell in sheet[column][1:]:
                cell.number_format = BRL_FORMAT
        sheet.freeze_panes = "A2"
        if rows:
            sheet.auto_filter.ref = sheet.dimensions
        for index, width in enumerate(widths or [18] * len(headers), start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        return sheet

    summary = workbook.active
    summary.title = "Resumo"
    summary["A1"] = "Relatório de vendas e estoque"
    summary["A1"].font = title_font
    summary_rows = [
        ("Período", _period(report)),
        ("Receita total", float(report.total_revenue)),
        ("Itens vendidos", report.total_items),
        ("Registros de venda", report.total_records),
        ("Ticket médio por registro", float(report.average_ticket)),
        ("Produtos com estoque baixo", len(report.low_stock)),
        ("Alertas", len(report.alerts)),
        ("Registros inválidos ignorados", len(report.invalid_records)),
        ("Gerado em", datetime.now().strftime("%d/%m/%Y %H:%M")),
    ]
    for row in summary_rows:
        summary.append(list(row))
    summary.column_dimensions["A"].width = 34
    summary.column_dimensions["B"].width = 28
    for cell in ("B3", "B6"):
        summary[cell].number_format = BRL_FORMAT
    for row in summary.iter_rows(min_row=2, max_row=1 + len(summary_rows), max_col=1):
        row[0].font = Font(bold=True)

    add_sheet(
        "Vendas por produto",
        ["SKU", "Produto", "Categoria", "Qtd. vendida", "Receita", "Estoque atual", "Última venda"],
        [
            [p.sku, p.product, p.category, p.quantity_sold, float(p.revenue), p.current_stock, p.last_sale_date.strftime("%d/%m/%Y")]
            for p in report.products
        ],
        money_columns=("E",),
        widths=[14, 32, 18, 14, 16, 14, 14],
    )
    add_sheet(
        "Por categoria",
        ["Categoria", "Qtd. vendida", "Receita"],
        [[c.category, c.quantity_sold, float(c.revenue)] for c in report.categories],
        money_columns=("C",),
        widths=[24, 16, 18],
    )
    add_sheet(
        "Por dia",
        ["Data", "Registros", "Itens vendidos", "Receita"],
        [[d.day.strftime("%d/%m/%Y"), d.orders, d.quantity_sold, float(d.revenue)] for d in report.days],
        money_columns=("D",),
        widths=[14, 14, 16, 18],
    )
    add_sheet(
        "Estoque baixo",
        ["SKU", "Produto", "Categoria", "Estoque atual", "Qtd. vendida no período"],
        [[p.sku, p.product, p.category, p.current_stock, p.quantity_sold] for p in report.low_stock],
        widths=[14, 32, 18, 14, 24],
    )
    add_sheet(
        "Alertas",
        ["Tipo", "Mensagem", "Referência"],
        [[a.kind, a.message, a.reference] for a in report.alerts],
        widths=[24, 90, 18],
    )
    add_sheet(
        "Registros inválidos",
        ["Linha", "Motivo", "Conteúdo original"],
        [
            [item.line, item.reason, "; ".join(f"{k}={v}" for k, v in item.raw.items())]
            for item in report.invalid_records
        ],
        widths=[10, 50, 80],
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path


def write_html(report: ReportData, path: Path) -> Path:
    def table(headers, rows):
        head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in row) + "</tr>"
            for row in rows
        )
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    alerts = "".join(f"<li>{html.escape(a.message)}</li>" for a in report.alerts) or "<li>Nenhum alerta.</li>"
    content = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Relatório de vendas e estoque</title>
<style>
body {{ font-family: Arial, Helvetica, sans-serif; margin: 2rem; color: #1a1a1a; }}
h1 {{ color: #1F4E79; }} table {{ border-collapse: collapse; margin: 1rem 0 2rem; }}
th, td {{ border: 1px solid #ccc; padding: .45rem .7rem; text-align: left; }}
th {{ background: #1F4E79; color: #fff; }} tr:nth-child(even) {{ background: #f2f6fa; }}
.cards {{ display: flex; gap: 1rem; flex-wrap: wrap; }}
.card {{ background: #f2f6fa; border-radius: 8px; padding: 1rem 1.4rem; }}
.card strong {{ display: block; font-size: 1.4rem; color: #1F4E79; }}
</style>
</head>
<body>
<h1>Relatório de vendas e estoque</h1>
<p>Período: {_period(report)} · Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}</p>
<div class="cards">
  <div class="card">Receita total<strong>{_brl(report.total_revenue)}</strong></div>
  <div class="card">Itens vendidos<strong>{report.total_items}</strong></div>
  <div class="card">Ticket médio<strong>{_brl(report.average_ticket)}</strong></div>
  <div class="card">Estoque baixo<strong>{len(report.low_stock)} produto(s)</strong></div>
</div>
<h2>Alertas</h2><ul>{alerts}</ul>
<h2>Vendas por produto</h2>
{table(["SKU", "Produto", "Categoria", "Qtd.", "Receita", "Estoque"],
       [[p.sku, p.product, p.category, p.quantity_sold, _brl(p.revenue), p.current_stock] for p in report.products])}
<h2>Por categoria</h2>
{table(["Categoria", "Qtd.", "Receita"],
       [[c.category, c.quantity_sold, _brl(c.revenue)] for c in report.categories])}
<h2>Por dia</h2>
{table(["Data", "Registros", "Itens", "Receita"],
       [[d.day.strftime('%d/%m/%Y'), d.orders, d.quantity_sold, _brl(d.revenue)] for d in report.days])}
</body>
</html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_csv(report: ReportData, path: Path) -> Path:
    """CSV consolidado por produto, fácil de abrir no Excel/LibreOffice."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["sku", "produto", "categoria", "quantidade_vendida", "receita", "estoque_atual", "ultima_venda"])
        for product in report.products:
            writer.writerow(
                [
                    product.sku,
                    product.product,
                    product.category,
                    product.quantity_sold,
                    f"{product.revenue:.2f}".replace(".", ","),
                    product.current_stock,
                    product.last_sale_date.strftime("%d/%m/%Y"),
                ]
            )
    return path


WRITERS = {"xlsx": write_xlsx, "html": write_html, "csv": write_csv}
