"""Modelos de dados usados pela automação."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class SaleRecord:
    """Uma linha válida de venda/estoque vinda do CSV ou do SQLite."""

    sale_date: date
    product: str
    sku: str
    category: str
    quantity: int
    unit_price: Decimal
    current_stock: int
    source_line: int | None = None

    @property
    def revenue(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass(frozen=True)
class InvalidRecord:
    """Registro rejeitado na validação, com o motivo em português."""

    line: int | None
    reason: str
    raw: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ProductSummary:
    sku: str
    product: str
    category: str
    quantity_sold: int
    revenue: Decimal
    current_stock: int
    last_sale_date: date


@dataclass(frozen=True)
class CategorySummary:
    category: str
    quantity_sold: int
    revenue: Decimal


@dataclass(frozen=True)
class DaySummary:
    day: date
    orders: int
    quantity_sold: int
    revenue: Decimal


@dataclass(frozen=True)
class Alert:
    kind: str
    message: str
    reference: str = ""


@dataclass(frozen=True)
class ReportData:
    total_revenue: Decimal
    total_items: int
    total_records: int
    average_ticket: Decimal
    products: list[ProductSummary]
    categories: list[CategorySummary]
    days: list[DaySummary]
    low_stock: list[ProductSummary]
    alerts: list[Alert]
    invalid_records: list[InvalidRecord]
    period_start: date | None
    period_end: date | None
