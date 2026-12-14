"""Agregações, estoque baixo e detecção de vendas fora do padrão."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from statistics import median

from .models import (
    Alert,
    CategorySummary,
    DaySummary,
    InvalidRecord,
    ProductSummary,
    ReportData,
    SaleRecord,
)


def _money(value: Decimal) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def analyze(
    records: list[SaleRecord],
    invalid_records: list[InvalidRecord] | None = None,
    low_stock_threshold: int = 5,
    anomaly_factor: float = 2.0,
) -> ReportData:
    invalid_records = invalid_records or []
    total_revenue = sum((r.revenue for r in records), Decimal("0"))
    total_items = sum(r.quantity for r in records)
    average_ticket = (
        (total_revenue / len(records)).quantize(Decimal("0.01"))
        if records
        else Decimal("0.00")
    )

    # Produto: soma vendas; o estoque considerado é o da ocorrência mais
    # recente do SKU (o CSV traz o saldo atual em cada linha).
    product_acc: dict[str, dict] = {}
    for record in records:
        acc = product_acc.setdefault(
            record.sku,
            {
                "product": record.product,
                "category": record.category,
                "quantity": 0,
                "revenue": Decimal("0"),
                "stock": record.current_stock,
                "last_date": record.sale_date,
            },
        )
        acc["quantity"] += record.quantity
        acc["revenue"] += record.revenue
        if record.sale_date >= acc["last_date"]:
            acc["last_date"] = record.sale_date
            acc["stock"] = record.current_stock
            acc["product"] = record.product
            acc["category"] = record.category

    products = sorted(
        (
            ProductSummary(
                sku=sku,
                product=acc["product"],
                category=acc["category"],
                quantity_sold=acc["quantity"],
                revenue=acc["revenue"],
                current_stock=acc["stock"],
                last_sale_date=acc["last_date"],
            )
            for sku, acc in product_acc.items()
        ),
        key=lambda p: p.revenue,
        reverse=True,
    )
    low_stock = [p for p in products if p.current_stock <= low_stock_threshold]

    category_acc: dict[str, dict] = defaultdict(
        lambda: {"quantity": 0, "revenue": Decimal("0")}
    )
    day_acc: dict = defaultdict(
        lambda: {"orders": 0, "quantity": 0, "revenue": Decimal("0")}
    )
    for record in records:
        category_acc[record.category]["quantity"] += record.quantity
        category_acc[record.category]["revenue"] += record.revenue
        day_acc[record.sale_date]["orders"] += 1
        day_acc[record.sale_date]["quantity"] += record.quantity
        day_acc[record.sale_date]["revenue"] += record.revenue

    categories = sorted(
        (
            CategorySummary(category=name, quantity_sold=acc["quantity"], revenue=acc["revenue"])
            for name, acc in category_acc.items()
        ),
        key=lambda c: c.revenue,
        reverse=True,
    )
    days = [
        DaySummary(day=day, orders=acc["orders"], quantity_sold=acc["quantity"], revenue=acc["revenue"])
        for day, acc in sorted(day_acc.items())
    ]

    alerts: list[Alert] = []
    for product in low_stock:
        alerts.append(
            Alert(
                kind="estoque_baixo",
                message=(
                    f"{product.product} ({product.sku}) com estoque "
                    f"{product.current_stock} (limite: {low_stock_threshold})."
                ),
                reference=product.sku,
            )
        )

    # Vendas fora do padrão: receita do dia muito acima/abaixo da mediana
    # dos dias do período. A mediana é usada por ser menos sensível ao
    # próprio dia atípico do que a média.
    if len(days) >= 3:
        median_revenue = median([float(d.revenue) for d in days])
        if median_revenue > 0:
            for day in days:
                revenue = float(day.revenue)
                if revenue >= median_revenue * anomaly_factor:
                    alerts.append(
                        Alert(
                            kind="venda_atipica_alta",
                            message=(
                                f"Receita de {day.day.strftime('%d/%m/%Y')} foi "
                                f"{_money(day.revenue)}, pelo menos {anomaly_factor:g}x "
                                f"a mediana diária ({_money(Decimal(str(median_revenue)))})."
                            ),
                            reference=day.day.isoformat(),
                        )
                    )
                elif revenue <= median_revenue / anomaly_factor:
                    alerts.append(
                        Alert(
                            kind="venda_atipica_baixa",
                            message=(
                                f"Receita de {day.day.strftime('%d/%m/%Y')} foi "
                                f"{_money(day.revenue)}, no máximo 1/{anomaly_factor:g} "
                                f"da mediana diária ({_money(Decimal(str(median_revenue)))})."
                            ),
                            reference=day.day.isoformat(),
                        )
                    )

    if invalid_records:
        alerts.append(
            Alert(
                kind="registros_invalidos",
                message=f"{len(invalid_records)} registro(s) inválido(s) ignorado(s) na leitura.",
            )
        )

    dates = [r.sale_date for r in records]
    return ReportData(
        total_revenue=total_revenue,
        total_items=total_items,
        total_records=len(records),
        average_ticket=average_ticket,
        products=products,
        categories=categories,
        days=days,
        low_stock=low_stock,
        alerts=alerts,
        invalid_records=invalid_records,
        period_start=min(dates) if dates else None,
        period_end=max(dates) if dates else None,
    )
